"""2-D field solver for tracks on the outer layers, with the ground copper beside the track and the solder mask (quasi-static, finite volumes).

  impedance.py se 0.15 [--gap 0.2]              one track 0.15 mm wide, ground copper 0.2 mm beside it -> ohm
  impedance.py pair 0.15 0.16 [--gap 0.25]      pair, width 0.15, spacing 0.16 -> differential and common-mode ohm
  impedance.py find se 50 [--gap 0.2]           width for 50 ohm;   find pair 90 --s 0.16 : width for 90 ohm at spacing 0.16
Uses the stack-up of pcb.json; --stack JLC04161H-7628 for another one. Compare with the maker's calculator before an order: a few ohm apart is normal,
and the factory promises 10 % only when you order controlled impedance."""
import math, os, sys
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copper


def lines(marks, fine, far, grow=1.25):
    """grid lines through all marks, fine near them, growing away from them"""
    out = set()
    for a, b in zip(marks, marks[1:]):
        L = b - a; s = min(fine, L / 4); left, right, p, q = [a], [b], a, b; sa = sb = s; fa, fb = a > marks[0] - 1e-12, True
        while q - p > sa + sb:
            p += sa; left.append(p); sa = min(sa * grow, far)
            if q - p > sa + sb: q -= sb; right.append(q); sb = min(sb * grow, far)
        out |= {round(v, 7) for v in left + right}
    return np.array(sorted(out))


def solve(w, s, gap, h, er, t=.035, mask=.02, em=3.8):
    """s None: single track. returns (Z0, eps_eff) or (Zdiff, Zcommon, eps_eff)"""
    side = max(12 * h, 6 * w, 1.2); e = w / 2 if s is None else s / 2 + w; X = sorted({0., e, *( [] if s is None else [s / 2]), *([] if gap is None else [e + gap]), e + side}); X = sorted({-x for x in X} | set(X)); f = min(.012, w / 8, (gap or 1) / 6, (s or 1) / 6)
    x = lines(X, f, side / 14); y = np.concatenate([lines([0, h], min(f, h / 14), h / 8), lines([h, h + mask, h + t, h + t + mask, h + side], min(f, .01), side / 14)[1:]]); nx, ny = len(x), len(y); xc, yc = (x[1:] + x[:-1]) / 2, (y[1:] + y[:-1]) / 2
    sig = np.zeros((ny, nx), int); met = (y >= h - 1e-9) & (y <= h + t + 1e-9)
    for a, b, k in ([(-w / 2, w / 2, 1)] if s is None else [(-s / 2 - w, -s / 2, 1), (s / 2, s / 2 + w, 2)]): sig[np.ix_(met, (x >= a - 1e-9) & (x <= b + 1e-9))] = k
    if gap is not None: sig[np.ix_(met, np.abs(x) >= e + gap - 1e-9)] = -1
    sig[0] = sig[-1] = -1; sig[:, 0] = sig[:, -1] = -1; eps = np.ones((ny - 1, nx - 1)); eps[yc < h] = er; cu = np.zeros_like(eps, bool); ym = (yc > h) & (yc < h + t)
    for a, b in ([(-w / 2, w / 2)] if s is None else [(-s / 2 - w, -s / 2), (s / 2, s / 2 + w)]) + ([(e + gap, 9e9), (-9e9, -e - gap)] if gap is not None else []): cu[np.ix_(ym, (xc > a) & (xc < b))] = True; eps[np.ix_((yc > h) & (yc < h + t + mask), (xc > a - mask) & (xc < b + mask))] = em
    eps[(yc > h) & (yc < h + mask)] = np.where(cu[(yc > h) & (yc < h + mask)], 1, em); I = np.arange(nx * ny).reshape(ny, nx); dx, dy = np.diff(x), np.diff(y)

    def cap(ep, V):
        E = np.pad(ep, 1, mode='edge'); DX, DY = np.pad(dx, 1), np.pad(dy, 1)
        gh = (E[1:, 1:-1] * DY[1:, None] + E[:-1, 1:-1] * DY[:-1, None]) / 2 / dx[None, :]; gv = (E[1:-1, 1:] * DX[None, 1:] + E[1:-1, :-1] * DX[None, :-1]) / 2 / dy[:, None]       # conductance of horizontal and vertical links
        r = np.r_[I[:, :-1].ravel(), I[:-1].ravel()]; c = np.r_[I[:, 1:].ravel(), I[1:].ravel()]; v = np.r_[gh.ravel(), gv.ravel()]; L = sp.coo_matrix((v, (r, c)), (nx * ny,) * 2).tocsr(); L = L + L.T; L = sp.diags(np.asarray(L.sum(1)).ravel()) - L; L = L.tocsr(); k = sig.ravel(); fx = k != 0; u = np.zeros(nx * ny); u[k == 1] = V[0]; u[k == 2] = V[1]; fr = ~fx; u[fr] = sl.spsolve(L[fr][:, fr].tocsc(), -(L[fr][:, fx] @ u[fx])); return float(u @ (L @ u)) * 8.854e-12
    c0 = 299792458.
    if s is None: C, C0 = cap(eps, (1, 0)), cap(np.ones_like(eps), (1, 0)); return 1 / (c0 * math.sqrt(C * C0)), C / C0
    z = []
    for V in ((1, -1), (1, 1)): C, C0 = cap(eps, V) / 2, cap(np.ones_like(eps), V) / 2; z.append((1 / (c0 * math.sqrt(C * C0)), C / C0))
    return 2 * z[0][0], z[1][0] / 2, z[0][1]


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    opt = {}
    for k in ('--gap', '--s', '--stack'):
        if k in a: i = a.index(k); opt[k] = a[i + 1]; del a[i:i + 2]
    gap = float(opt['--gap']) if '--gap' in opt else None; st = copper.STACKS[opt['--stack']] if '--stack' in opt else None
    if st is None:
        import pcblib
        st = copper.stack(len(pcblib.Board().layer_ids))
    h, er, t = st['die'][0], st['er'][0], st['cu'][0]; print('height to the reference plane %.4f mm, permittivity %.2f, copper %.3f mm' % (h, er, t))
    if a[0] == 'se': z, e = solve(float(a[1]), None, gap, h, er, t); print('single %.3f mm: %.1f ohm, eps_eff %.2f, delay %.2f ps/mm' % (float(a[1]), z, e, math.sqrt(e) / .299792458))
    elif a[0] == 'pair': d, c, e = solve(float(a[1]), float(a[2]), gap, h, er, t); print('pair %.3f / %.3f mm: %.1f ohm differential, %.1f ohm common, eps_eff %.2f' % (float(a[1]), float(a[2]), d, c, e))
    elif a[0] == 'find':
        s = float(opt.get('--s', .16)) if a[1] == 'pair' else None; want = float(a[2]); lo, hi = .05, max(4 * h, .6); Z = lambda w: solve(w, s, gap, h, er, t)[0]
        for _ in range(12):
            m = (lo + hi) / 2; lo, hi = (m, hi) if Z(m) > want else (lo, m)
        w = (lo + hi) / 2; print('%s %.0f ohm: width %.3f mm%s (check: %.1f ohm; +-0.02 mm etching gives %.1f to %.1f ohm)' % (a[1], want, w, ' at spacing %.3f' % s if s else '', Z(w), Z(w + .02), Z(max(.03, w - .02))))


if __name__ == '__main__': main(sys.argv[1:])
