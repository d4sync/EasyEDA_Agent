"""Current, voltage drop and copper loss on the real copper: all layers and every plated hole form one resistor network per net (DC).

  flow.py [scenario ...]        solve scenarios of sim.json -> table, build/sim/flow_<scenario>.npz (used by heat.py and overlay.py)
  flow.py net 5V 3.0 L1.2 J4.1 J4.3        quick look: 3 A from pad L1.2 to pads J4.1 and J4.3 in equal shares
sim.json: {"flow": {"full_load": [{"net": "5V", "amps": 3, "from": {"L1.2": 1}, "to": {"J4.1": 0.5, "J4.3": 0.5}}, {"net": "GND", ...}]}}
Always add the return path (GND) as well. Limits used in the table: 0.3 mm hole 1.0 A, 0.2 mm hole 0.7 A."""
import contextlib, io, json, math, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, scipy.sparse as sp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copper, pcblib
RHO, WALL = 1.72e-8 * (1 + .00393 * 50), 18e-6                       # copper at 70 C, ohm m; plating of a hole
SLOW = []


def solver(A):
    """conjugate gradients with multigrid if pyamg is there, otherwise a direct solution, or for very large nets an incomplete factorisation (slow).
    Every solution is put back into the equations: a solver that stopped too early must never pass as a result."""
    try:
        import pyamg
        m = pyamg.ruge_stuben_solver(A.tocsr(), max_coarse=400); f = lambda b: m.solve(b, tol=1e-9, accel='cg', maxiter=300)
    except ImportError:
        from scipy.sparse.linalg import LinearOperator, cg, spilu, splu
        if A.shape[0] < 500000: f = splu(A.tocsc(), permc_spec='MMD_AT_PLUS_A', diag_pivot_thresh=0, options=dict(SymmetricMode=True)).solve
        else:
            if not SLOW: SLOW.append(1); print('note: pyamg is not installed, this large net may take minutes (pip install pyamg)', file=sys.stderr)
            q = spilu(A.tocsc(), drop_tol=1e-4, fill_factor=12); M = LinearOperator(A.shape, q.solve); f = lambda b: cg(A, b, rtol=1e-9, M=M, maxiter=4000)[0]

    def checked(b):
        x = f(b); err = np.abs(A @ x - b).sum() / max(np.abs(b).sum(), 1e-30)
        if not err < 1e-3: sys.exit('the equations were not solved (error %.1g): install pyamg or use a coarser grid; there is NO result' % err)
        return x
    return checked


def solve(C, net, amps, src, snk, g=None, lost=None):
    """src, snk: {pad: share} or [pad, ...]. Returns drop, loss, via currents, current density J (A per mm of width) and loss P (W per cell) per layer.
    lost: (x, y) of a via that is left out, as if its plating were broken"""
    if net not in C.nets: sys.exit('no copper with net %s' % net)
    norm = lambda d: {k: v / sum(d.values()) for k, v in d.items()} if isinstance(d, dict) else {k: 1 / len(d) for k in d}; src, snk = norm(src), norm(snk); n = len(C.layers); nid = C.nets.index(net); T = [t * 1e-3 for t in C.stack['cu']]
    full = [C.own[l] == nid for l in range(n)]; g = g or (.05 if sum(int(f.sum()) for f in full) < 200000 else .1 if sum(int(f.sum()) for f in full) < 1200000 else .2); k = max(1, round(g / C.G)); g = k * C.G; h, w = C.ny // k * k, C.nx // k * k
    f = [x[:h, :w].reshape(h // k, k, w // k, k).mean((1, 3)) for x in full]; M = [x >= .3 for x in f]; off = np.cumsum([0] + [int(m.sum()) for m in M]); N = off[-1]; idx = []
    for m, o in zip(M, off): q = -np.ones(m.shape, np.int64); q[m] = np.arange(int(m.sum())) + o; idx.append(q)
    r, c, v = [], [], []
    for l in range(n):
        for a, b in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
            p, q, fa, fb = idx[l][a], idx[l][b], f[l][a], f[l][b]; ok = (p >= 0) & (q >= 0); r.append(p[ok]); c.append(q[ok]); v.append(T[l] / RHO * 2 * fa[ok] * fb[ok] / (fa[ok] + fb[ok]))
    nn, vr = N, []
    for p0, p1, d, plated in C.drill:
        if not plated: continue
        x, y = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        if lost and math.dist((x, y), lost) < .02: continue
        rr = d / 2 + .06; nodes = []
        for l in range(n):
            s = set()
            for t in range(16):
                i, j = int((y - C.Y0 + rr * math.sin(t * math.pi / 8)) / g), int((x - C.X0 + rr * math.cos(t * math.pi / 8)) / g)
                if 0 <= i < M[l].shape[0] and 0 <= j < M[l].shape[1] and idx[l][i, j] >= 0: s.add(int(idx[l][i, j]))
            nodes.append(sorted(s))
        if sum(map(bool, nodes)) < 2: continue
        area = math.pi * (d * 1e-3 + WALL) * WALL; last = None; seg = []; ids = [None] * n
        for l in range(n):
            if not nodes[l]: continue
            ids[l] = nn; nn += 1; r.append(np.array(nodes[l])); c.append(np.full(len(nodes[l]), ids[l])); v.append(np.full(len(nodes[l]), 2e4))
            if last is not None: L = sum(C.stack['die'][last:l]) * 1e-3; G_ = area / RHO / L; r.append(np.array([ids[last]])); c.append(np.array([ids[l]])); v.append(np.array([G_])); seg.append((ids[last], ids[l], G_))
            last = l
        vr.append((x, y, d, seg))
    A = sp.coo_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(c))), (nn, nn)).tocsr(); A = A + A.T; cl = sp.csgraph.connected_components(A, directed=False)[1]

    def cells(name):
        out = []
        for p in C.pads_of(name):
            if p[2] != net: sys.exit('pad %s belongs to net %s, not %s' % (name, p[2] or '-', net))
            x0, y0, x1, y1 = p[4].bounds
            for l in ([0, n - 1] if p[3] == 12 else [C.B.layer_ids.index(p[3])]): q = idx[l][int((y0 - C.Y0) / g):int(math.ceil((y1 - C.Y0) / g)), int((x0 - C.X0) / g):int(math.ceil((x1 - C.X0) / g))]; out.append(q[q >= 0])
        return np.concatenate(out)
    b = np.zeros(nn); ps = {}
    for D, s in ((src, 1), (snk, -1)):
        for name, share in D.items(): q = cells(name); ps[name] = q; b[q] += s * amps * share / max(1, len(q))
    k0 = cl[ps[next(iter(src))][0]]; bad = [p for p, q in ps.items() if not len(q) or (cl[q] != k0).all()]
    if bad: sys.exit('%s: not joined to %s by copper: %s' % (net, next(iter(src)), bad))
    keep = np.where(cl == k0)[0]; A = A[keep][:, keep]; b = b[keep]; b -= b.mean(); u = solver((sp.diags(np.asarray(A.sum(1)).ravel() + 1e-7) - A).tocsr())(b); U = np.full(nn, np.nan); U[keep] = u
    pv = {p: float(np.nanmean(U[q])) for p, q in ps.items()}; ref = sum(pv[p] * s for p, s in src.items()); J, P = [], []
    for l in range(n):
        V = np.full(M[l].shape, np.nan); V[M[l]] = U[off[l]:off[l + 1]]; gx, gy = np.nan_to_num(np.diff(V, axis=1)), np.nan_to_num(np.diff(V, axis=0)); jx, jy = np.zeros(V.shape), np.zeros(V.shape)
        jx[:, 1:] += gx / 2; jx[:, :-1] += gx / 2; jy[1:] += gy / 2; jy[:-1] += gy / 2; K = np.hypot(jx, jy) / (g * 1e-3) * T[l] / RHO / 1e3; J.append(K); P.append(np.where(M[l], (K * 1e3) ** 2 * RHO / T[l] * (g * 1e-3) ** 2, 0))
    vc = sorted(((max(abs(U[a] - U[z]) * G_ for a, z, G_ in seg), x, y, d) for x, y, d, seg in vr if seg and np.isfinite(U[seg[0][0]])), reverse=True)
    return dict(net=net, amps=amps, drop={p: (ref - pv[p]) * 1e3 for p in snk}, loss=float(b @ u), vias=vc, J=J, P=P, g=g, M=M, wmin=None)


def peaks(C, R, k=3):
    """busiest spots per layer, away from the pads where the current enters"""
    out = []
    for l in range(len(C.layers)):
        K = R['J'][l]; got = []
        for t in np.argsort(K.ravel())[::-1][:6000]:
            i, j = divmod(int(t), K.shape[1]); x, y = j * R['g'] + C.X0, i * R['g'] + C.Y0
            if K.ravel()[t] < .5: break
            if all(math.dist((x, y), q[1:]) > 1.5 for q in got): got.append((float(K.ravel()[t]), x, y))
            if len(got) == k: break
        if got: out.append('%s %s' % (C.layers[l], ', '.join('%.1f at (%.1f,%.1f)' % q for q in got)))
    return out


def rise(a_per_mm, t=.035):
    """rough warming of a 5 mm wide outer track with this current density, IPC-2221"""
    I = a_per_mm * 5; return (I / (.048 * (5 * t / 6.4516e-4) ** .725)) ** (1 / .44)


def report(C, R, again=None):
    lim = lambda d: 1.0 if d >= .28 else .7; hot = [v for v in R['vias'] if v[0] > lim(v[3])]
    print('%-10s %5.2f A  loss %6.1f mW  drop %s' % (R['net'], R['amps'], R['loss'] * 1e3, ', '.join('%s %.1f mV' % t for t in sorted(R['drop'].items(), key=lambda t: -t[1])[:5])))
    if R['vias']: print('           busiest vias: %s%s' % (', '.join('%.2f A d%.1f (%.1f,%.1f)' % (i, d, x, y) for i, x, y, d in R['vias'][:3]), '   TOO MUCH in %d' % len(hot) if hot else ''))
    if again and R['vias'] and R['vias'][0][0] > .4 * lim(R['vias'][0][3]) and len([v for v in R['vias'] if v[0] > .02]) > 1:
        w = R['vias'][0]
        try: q = again((w[1], w[2])); m = q['vias'][0]; two = m[0] > 2 * lim(m[3]); hot += [m] * two; print('           if that via breaks: next one carries %.2f A at (%.1f,%.1f), drop %.1f mV%s' % (m[0], m[1], m[2], max(q['drop'].values()), '   ONE BAD VIA OVERLOADS THE REST' if two else ''))
        except SystemExit: hot.append(w); print('           if that via breaks the connection is lost: ADD A SECOND ONE')
    print('           densest copper, A per mm of width: ' + ' | '.join(peaks(C, R))); return bool(hot)


def to_grid(x, g, G, shape, how):
    """cells of g mm -> cells of G mm (G = whole multiple of g, or g a multiple of G)"""
    if g > G + 1e-9: k = round(g / G); x = np.repeat(np.repeat(x, k, 0), k, 1) / (k * k if how == 'sum' else 1)
    elif G > g + 1e-9: k = round(G / g); h, w = x.shape[0] // k * k, x.shape[1] // k * k; q = x[:h, :w].reshape(h // k, k, w // k, k); x = q.sum((1, 3)) if how == 'sum' else q.max((1, 3))
    o = np.zeros(shape); a, b = min(shape[0], x.shape[0]), min(shape[1], x.shape[1]); o[:a, :b] = x[:a, :b]; return o


_C = None


def one(j):
    global _C
    _C = _C or copper.Copper(); f = lambda v=None: solve(_C, j['net'], j['amps'], j['from'], j['to'], lost=v); R = f(); b = io.StringIO()
    with contextlib.redirect_stdout(b): bad = report(_C, R, f)
    return R, bad, b.getvalue()


def scenario(C, name, S):
    shape = (C.ny * C.G, C.nx * C.G); s1, s2 = [tuple(int(round(v / q)) for v in shape) for q in (.1, .2)]; J = np.zeros((len(C.layers),) + s1, np.float32); P = np.zeros((len(C.layers),) + s2, np.float32); bad = 0; t = time.time(); print('## ' + name)
    pool = ProcessPoolExecutor(3) if len(S) > 3 else None
    for R, b, text in (pool.map if pool else map)(one, S):
        bad += b; print(text, end='', flush=True)
        for l in range(len(C.layers)): J[l] = np.maximum(J[l], to_grid(R['J'][l], R['g'], .1, s1, 'max')); P[l] += to_grid(R['P'][l], R['g'], .2, s2, 'sum')
    if pool: pool.shutdown()
    f = pcblib.path('build', 'sim', 'flow_%s.npz' % name); np.savez_compressed(f, J=J, P=P, X0=C.X0, Y0=C.Y0, G=C.G); print('copper loss %.0f mW, %.0f s -> %s' % (P.sum() * 1e3, time.time() - t, f)); return bad


def conf():
    f = os.path.join(pcblib.root(), 'sim.json')
    if not os.path.exists(f): sys.exit('no sim.json in the project folder, see templates/sim.json')
    return json.load(open(f, encoding='utf-8'))


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'net': C = copper.Copper(); f = lambda v=None: solve(C, a[1], float(a[2]), [a[3]], a[4:], lost=v); return report(C, f(), f)
    S = conf()['flow']; C = copper.Copper(); return sum(scenario(C, n, S[n]) for n in (a or S)) > 0


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
