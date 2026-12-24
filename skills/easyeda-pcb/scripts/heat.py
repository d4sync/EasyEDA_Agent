"""Board temperature in 3-D on the real copper, with the losses of the parts (sim.json) and of the copper (flow.py). Calculated, never measured.

  heat.py [case ...] [--grid 0.5]      steady state of the cases in sim.json -> table, build/sim/heat_<case>.npz (overlay.py draws it)
  heat.py step <case> [--from 0.3]     warming up over time after the load jumps from 30 % to 100 %
sim.json: "heat": {
  "parts": {"U1": {"W": 0.42, "psi_jb": 25, "tc": 0.003, "share": {"9": 0.8}, "max": 125, "rated_W": 0.25}},
  "cases": {"bench": {"air": 25}, "closed": {"flow": "full_load", "box_mm": [90, 150, 25], "room": 25, "extra_W": 5, "top_gap": 1.2}}}
parts   W = loss at 25 C junction temperature, take it from the curves of the datasheet; tc = growth per K (copper and MOSFET about 0.0038)
        psi_jb = junction to board in K/W (datasheet; guess when missing: QFN with pad 10, SOT-23 50, SOIC 35, 0805 40); share = part of the heat per pad
        max = highest chip temperature allowed; rated_W = highest dissipation of this package from the table of absolute maximum ratings (25 C air), derated to 0 W at max.
        Without thermal data a small package can look cool here and still be far above its rating: always look it up
cases   air = temperature of the air around the board. Or box_mm + room: a closed plastic case whose inside temperature is calculated,
        wall_k/wall_mm (default 0.2/2), air_lps = litres per second blown through, extra_W = other heat in the case (battery, computer module)
        top_gap / bottom_gap (mm) = still air between that side and a cover, display or battery at temperature top_T / bottom_T
        W = {"U1": 0.2} = other part losses in this case only
        flow = scenario of flow.py whose copper loss is added; scale = factor on all part losses; film = factor on convection (0.7 pessimistic)"""
import json, math, os, sys, time
import numpy as np, scipy.sparse as sp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copper, flow, pcblib
from scipy import ndimage as ndi
KCU, KX, KZ = 385., .8, .3                                             # W/mK: copper, FR4 along and through the board


class Model:
    def __init__(s, C, g):
        s.C = C; K = round(g / C.G); s.g = g = K * C.G; s.n = n = len(C.layers); s.ny, s.nx = C.ny // K, C.nx // K; H, W = s.ny * K, s.nx * K; s.A = A = (g * 1e-3) ** 2; N = s.ny * s.nx; I = s.I = np.arange(n * N).reshape(n, s.ny, s.nx)
        from PIL import Image, ImageDraw
        im = Image.new('1', (s.nx, s.ny)); dr = ImageDraw.Draw(im); px = lambda c: [((x - C.X0) / g - .5, (y - C.Y0) / g - .5) for x, y in c]; sh = C.B.outline.difference(C.B.cuts)
        for q in getattr(sh, 'geoms', [sh]): dr.polygon(px(q.exterior.coords), fill=1); [dr.polygon(px(r.coords), fill=0) for r in q.interiors]
        s.board = np.array(im); T = [t * 1e-3 for t in C.stack['cu']]; die = [d * 1e-3 for d in C.stack['die']]; fr = np.zeros(n)
        for i, d in enumerate(die): fr[i] += d / 2; fr[i + 1] += d / 2
        f = np.array([(C.own[l][:H, :W] > 0).reshape(s.ny, K, s.nx, K).mean((1, 3)) for l in range(n)]); r, c, v = [], [], []; no = ~s.board

        def link(a, b, w): r.append(np.ravel(a)); c.append(np.ravel(b)); v.append(np.ravel(w))
        for l in range(n):
            q = np.where(no, 1e-9, KCU * T[l] * f[l] ** 1.2 + KX * fr[l]); i = I[l]
            for a, b, x, y in ((i[:, :-1], i[:, 1:], q[:, :-1], q[:, 1:]), (i[:-1], i[1:], q[:-1], q[1:])): link(a, b, 2 * x * y / (x + y))
        for l in range(n - 1): link(I[l], I[l + 1], np.where(no, 1e-12, KZ * A / die[l]))
        for p0, p1, d, plated in C.drill:
            if not plated: continue
            i, j = int(((p0[1] + p1[1]) / 2 - C.Y0) / g), int(((p0[0] + p1[0]) / 2 - C.X0) / g); ar = math.pi * (d * 1e-3 + 18e-6) * 18e-6; m = max(1, round(d / g)); k = range(-(m // 2), m // 2 + 1)
            for a in k:
                for b in k:
                    y, x = min(s.ny - 1, max(0, i + a)), min(s.nx - 1, max(0, j + b))
                    for l in range(n - 1): link(I[l][y, x], I[l + 1][y, x], KCU * ar / die[l] / len(k) ** 2)
        r, c, v = map(np.concatenate, (r, c, v)); L = sp.coo_matrix((v, (r, c)), (n * N, n * N)).tocsr(); L = L + L.T; s.L = (sp.diags(np.asarray(L.sum(1)).ravel()) - L).tocsr()
        s.cap = np.array([(3.45e6 * T[l] * f[l] + 1.9e6 * fr[l]) * A for l in range(n)]); s.pads = {}
        for p in C.B.pads: s.pads.setdefault(p[0], []).append(p)

    def cells(s, p): x0, y0, x1, y1 = p[4].bounds; C = s.C; return slice(int((y0 - C.Y0) / s.g), int((y1 - C.Y0) / s.g) + 1), slice(int((x0 - C.X0) / s.g), int((x1 - C.X0) / s.g) + 1)
    def layer(s, p): return 0 if p[3] in (1, 12) else s.n - 1

    def heat_in(s, P, parts):
        q = np.zeros((s.n, s.ny, s.nx))
        for d, w in P.items():
            if d not in s.pads: sys.exit('sim.json: no part %s on the board' % d)
            S = {str(k): v for k, v in parts[d].get('share', {}).items()}; miss = set(S) - {str(p[1]) for p in s.pads[d]}
            if miss: sys.exit('sim.json: %s has no pad %s' % (d, sorted(miss)))
            rest = [p for p in s.pads[d] if str(p[1]) not in S]; ar = sum(p[4].area for p in rest) or 1; left = 1 - sum(S.values()); num = {}
            for p in s.pads[d]: num[str(p[1])] = num.get(str(p[1]), 0) + 1
            for p in s.pads[d]: k = str(p[1]); z = q[s.layer(p)][s.cells(p)]; z += w * (S[k] / num[k] if k in S else left * p[4].area / ar) / z.size
        return q

    def copper_loss(s, name):
        if not name: return 0.
        f = pcblib.path('build', 'sim', 'flow_%s.npz' % name)
        if not os.path.exists(f): sys.exit('run `flow.py %s` first' % name)
        P = np.load(f)['P'].astype(float); k = s.g / .2
        if abs(k - round(k)) > 1e-6: sys.exit('--grid must be 0.2, 0.4, 0.6 ... when a flow scenario is used')
        q = np.stack([flow.to_grid(x, .2, s.g, (s.ny, s.nx), 'sum') for x in P]); q[:, ~s.board] = 0; return q

    def borders(s, t, e):
        """h (W/m2K) and h*T of both sides: natural convection plus radiation, or a still air gap to a cover"""
        hh, rhs = np.zeros_like(t), np.zeros_like(t); Lc = max(.02, math.sqrt(s.board.sum() * s.A))
        for side, l in (('top', 0), ('bottom', s.n - 1)):
            tb = t[l]; gap = e.get(side + '_gap'); cov = e.get(side + '_T', e['wall'] if gap else e['air'])
            if gap: h = .028 / (gap * 1e-3) + .8 * 5.67e-8 * ((tb + 273) ** 2 + (cov + 273) ** 2) * (tb + cov + 546); q = h * cov
            else: hc = e.get('film', 1.) * 1.2 * (np.maximum(abs(tb - e['air']), 1) / Lc) ** .25 + e.get('fan', 0); hr = .85 * 5.67e-8 * ((tb + 273) ** 2 + (e['wall'] + 273) ** 2) * (tb + e['wall'] + 546); h = hc + hr; q = hc * e['air'] + hr * e['wall']
            hh[l] += np.where(s.board, h * s.A, 1e-9); rhs[l] += np.where(s.board, q * s.A, 1e-9 * e['air'])
        for l in range(1, s.n - 1): hh[l][~s.board] = 1e-9; rhs[l][~s.board] = 1e-9 * e['air']
        return hh, rhs

    def losses(s, parts, Tj, k): return {d: k * p['W'] * (1 + p.get('tc', 0) * (Tj.get(d, 60) - 25)) for d, p in parts.items()}

    def report(s, t, P, parts):
        """Tj = hottest board spot 1 mm outside the pads + psi_JB * P"""
        o = {}
        for d, w in P.items():
            b = np.array([p[4].bounds for p in s.pads[d]]); C = s.C; y0, y1 = [int((v - C.Y0) / s.g) for v in (b[:, 1].min() - 1, b[:, 3].max() + 1)]; x0, x1 = [int((v - C.X0) / s.g) for v in (b[:, 0].min() - 1, b[:, 2].max() + 1)]; y0, x0 = max(0, y0), max(0, x0); y1, x1 = min(y1, s.ny - 1), min(x1, s.nx - 1)
            a = np.where(s.board, t[s.layer(s.pads[d][0])], -99); ring = np.r_[a[y0, x0:x1 + 1], a[y1, x0:x1 + 1], a[y0:y1 + 1, x0], a[y0:y1 + 1, x1]]; tb = float(a[y0:y1 + 1, x0:x1 + 1].max()); o[d] = (max(tb, float(ring.max()) + parts[d].get('psi_jb', 30) * w), tb, w)
        return o


def closed_case(e, inside):
    """temperature of the air in a closed plastic box: wall area with inner film, wall and outer film in series, plus the air that is blown through"""
    a, b, c = [v * 1e-3 for v in e['box_mm']]; S = 2 * (a * b + b * c + a * c); G = S / (1 / 9 + e.get('wall_mm', 2) * 1e-3 / e.get('wall_k', .2) + 1 / 10) + 1.16 * 1.007 * e.get('air_lps', 0); return e['room'] + inside / G


def steady(m, case, parts, k=1.):
    e = dict(case); e.setdefault('air', e.get('room', 25) + 10); e.setdefault('wall', e['air']); qc = m.copper_loss(e.get('flow')); t = np.full((m.n, m.ny, m.nx), e['air'] + 10.); Tj = {}
    for it in range(20):
        P = m.losses(parts, Tj, k * e.get('scale', 1)); hh, rhs = m.borders(t, e); W = m.heat_in(P, parts) + qc * k * k; x = flow.solver((m.L + sp.diags(hh.ravel())).tocsr())((W + rhs).ravel()).reshape(t.shape); d = abs(x - t).max(); t = x; r = m.report(t, P, parts); Tj = {n: v[0] for n, v in r.items()}
        if 'box_mm' in e:
            a = closed_case(e, W.sum() + e.get('extra_W', 0)); d = max(d, abs(a - e['air'])); e['air'] = a; e['wall'] = e['room'] + .55 * (a - e['room'])
        if d < .1 and it > 1: break
        if t.max() > 400: sys.exit('no stable temperature: the losses grow faster than the board can cool')
    hh, rhs = m.borders(t, e); out = float((hh * t - rhs).sum()); W = float(np.sum(W))
    if abs(out - W) > .03 * W + .01: sys.exit('heat in %.2f W but out %.2f W: the calculation did not settle, there is NO result' % (W, out))
    return t, r, e, W, out


def show(name, m, t, r, e, W, out, parts):
    b = m.board; print('## %s: heat in %.2f W, out %.2f W | air %.0f C | board hottest %.0f, mean %.0f C' % (name, W, out, e['air'], t[:, b].max(), t[:, b].mean())); bad = 0
    for d, (tj, tb, w) in sorted(r.items(), key=lambda q: -q[1][0]): lim = parts[d].get('max', 125); rated = parts[d].get('rated_W'); room = rated * min(1, max(0, (lim - e['air']) / (lim - 25))) if rated else 1e9; bad += tj > lim or w > room; print('   %-6s chip %5.0f C  board under it %5.0f C  %.2f W  limit %d%s%s' % (d, tj, tb, w, lim, '  TOO HOT' if tj > lim else '  only %.0f K left' % (lim - tj) if tj > lim - 20 else '', '  ABOVE THE RATING of the package: %.2f W at %.0f C air' % (room, e['air']) if w > room else ''))
    none = [d for d in r if not parts[d].get('rated_W')]; none and print('   not compared with the rating of the package (rated_W is missing in sim.json): ' + ', '.join(none))
    return bad


def main(a):
    if not a or a[0] in ('-h', '--help'):
        if a: return print(__doc__)
    g = float(a.pop(a.index('--grid') + 1)) if '--grid' in a else .4; a = [x for x in a if x != '--grid']; frm = float(a.pop(a.index('--from') + 1)) if '--from' in a else .3; a = [x for x in a if x != '--from']; H = flow.conf()['heat']; parts = H['parts']; C = copper.Copper(); m = Model(C, g); bad = 0; t0 = time.time()
    if a and a[0] == 'step':
        case = dict(H['cases'][a[1]]); t, r, e, W, out = steady(m, case, parts, 1.); e.pop('box_mm', None); hot = {d: v[0] for d, v in r.items()}; t, r, e2, *_ = steady(m, {**e}, parts, frm); Tj = {d: v[0] for d, v in r.items()}; qc = m.copper_loss(e.get('flow')); names = sorted(hot, key=lambda d: -hot[d])[:6]; clock = 0; print('time    ' + ' '.join('%7s' % d for d in names)); rec = [[0] + [round(Tj[d], 1) for d in names]]
        for dt in [1] * 3 + [3] * 4 + [15] * 5 + [60] * 6 + [240] * 6:
            P = m.losses(parts, Tj, e.get('scale', 1)); hh, rhs = m.borders(t, e); cc = m.cap / dt; t = flow.solver((m.L + sp.diags((hh + cc).ravel())).tocsr())((m.heat_in(P, parts) + qc + rhs + cc * t).ravel()).reshape(t.shape); clock += dt; Tj = {d: v[0] for d, v in m.report(t, P, parts).items()}; rec.append([clock] + [round(Tj[d], 1) for d in names])
        for q in rec[::3] + rec[-1:]: print('%5d s ' % q[0] + ' '.join('%7.0f' % v for v in q[1:]))
        json.dump({'names': names, 'rows': rec, 'final': hot}, open(pcblib.path('build', 'sim', 'step_%s.json' % a[1]), 'w')); return 0
    for n in a or H['cases']:
        case = dict(H['cases'][n]); own = case.pop('W', {}); pp = {d: {**p, 'W': own.get(d, p['W'])} for d, p in parts.items()}
        t, r, e, W, out = steady(m, case, pp); bad += show(n, m, t, r, e, W, out, pp); f = pcblib.path('build', 'sim', 'heat_%s.npz' % n); np.savez_compressed(f, t=t.astype(np.float32), board=m.board, g=m.g, X0=C.X0, Y0=C.Y0, air=e['air'], parts=json.dumps(r)); print('   %.0f s -> %s' % (time.time() - t0, f))
    print('Estimate from datasheet losses, not a measurement. Say so when you report it.'); return bad > 0


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
