"""Can the factory make it and can a person solder it? Reads the Gerber files: smallest gaps, solder mask bridges between pads, paste on big pads,
silkscreen ink on solder, copper of parts close to the board edge, copper and parts under screw heads, fiducials. usage: dfm.py   (after `epcb.py dump` and `epcb.py gerber`)"""
import glob, math, os, sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copper, pcblib
from scipy import ndimage as ndi


def exact(fn, x, y, g=.01, half=.6):
    """smallest gap between two pieces of copper round one place, measured again on a fine grid"""
    n = int(2 * half / g); lab, k = ndi.label(copper.draw(fn, x - half, y - half, n, n, g)); m = slice(n // 4, 3 * n // 4); best = 9.
    for i in np.unique(lab[m, m]):
        if i: d = ndi.distance_transform_edt(lab != i)[m, m] * g; q = lab[m, m]; q = d[(q > 0) & (q != i)]; best = min(best, float(q.min()) if q.size else 9.)
    return best


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    C = copper.Copper(); B = C.B; D = pcblib.path('build', 'gerber', 'x'); G = C.G; bad = 0; R = B.rules
    def art(ext):
        f = glob.glob(os.path.join(D, '*.' + ext)); return copper.draw(f[0], C.X0, C.Y0, C.nx * 2, C.ny * 2, G / 2) if f else np.zeros((C.ny * 2, C.nx * 2), bool)
    print('1. SMALLEST GAPS between nets (found on a 0.05 mm grid, which shows up to 0.04 too little; the ones below the rule are measured again to 0.01; the JLCPCB minimum is 0.09 for 4 layers, 0.10 for 2; plan 0.15)')
    for l, name in enumerate(C.layers):
        o = C.own[l]; best = {}
        for sy in range(0, 5):
            for sx in range(-4, 5):
                v = math.hypot(sy, sx) * G
                if v > .201 or (sy == 0 and sx <= 0): continue                 # each pair of neighbours once
                h, w = o.shape; p = o[:h - sy, max(0, -sx):w - max(0, sx)]; q = o[sy:, max(0, sx):w - max(0, -sx)]; y, x = np.where((p > 0) & (q > 0) & (p != q)); lo, hi = np.minimum(p[y, x], q[y, x]).astype(int), np.maximum(p[y, x], q[y, x]).astype(int)
                for k in np.unique(lo * 40000 + hi, return_index=True)[1]:
                    u = (int(lo[k]), int(hi[k]))
                    if v < best.get(u, (9,))[0]: best[u] = (v, (x[k] + max(0, -sx)) * G + C.X0, y[k] * G + C.Y0)
        s = sorted(best.items(), key=lambda t: t[1][0])[:5]
        s = sorted(((u, (min(exact(C.files[l], v[1], v[2]), 9.) if v[0] < R['clearance'] else v[0], v[1], v[2])) for i, (u, v) in enumerate(s)), key=lambda t: t[1][0]); s = [(u, v) for u, v in s if v[0] < 9]; bad += any(v[0] < .095 for _, v in s); print('  %-3s %s' % (name, ', '.join('%s/%s %.2f at (%.1f,%.1f)' % (C.nets[u[0]], C.nets[u[1]], *v) for u, v in s) or 'all above 0.2 mm'))
    P = defaultdict(list); [P[p[0]].append(p) for p in B.pads if p[0]]; dam = {}
    for d, L in P.items():
        for i, p in enumerate(L):
            for q in L[i + 1:]:
                if p[3] == q[3] and p[2] != q[2]: g = p[4].distance(q[4]); dam[d] = min(dam.get(d, 9), g)
    s = sorted((g, d) for d, g in dam.items() if g < .2); print('2. MASK BRIDGE between neighbouring pads of one part (below 0.10 mm of mask the bridge breaks; mask opens 0.05 per side):', ', '.join('%s %.2f' % (d, g - .1) for g, d in s) or 'all fine')
    print('3. PASTE ON BIG PADS (50 to 80 % is right; more lets the part float), vias in the pad carry heat to the planes')
    for side, ext in ((1, 'GTP'), (2, 'GBP')):
        im = art(ext)
        for d, L in P.items():
            for p in L:
                if p[3] != side or p[4].area < 4 or min(p[4].bounds[2] - p[4].bounds[0], p[4].bounds[3] - p[4].bounds[1]) < 1.5: continue
                x0, y0, x1, y1 = p[4].bounds; w = im[int((y0 - C.Y0) / G * 2):int((y1 - C.Y0) / G * 2), int((x0 - C.X0) / G * 2):int((x1 - C.X0) / G * 2)]; nv = sum(p[4].contains(pcblib.Point(r[2], r[3])) for r in B.d['via'])
                if len(L) > 4: print('  %s.%s %.1f x %.1f mm: paste %.0f %%, %d vias%s' % (d, p[1], x1 - x0, y1 - y0, 100 * w.mean(), nv, '   NO HEAT PATH' if p[2] == R['plane_net'] and not nv and min(x1 - x0, y1 - y0) > 1.8 else ''))
    ink = []
    for side, m, k in ((1, 'GTS', 'GTO'), (2, 'GBS', 'GBO')):
        t = art(m) & art(k); lab, n = ndi.label(ndi.binary_dilation(t, iterations=4)); area = ndi.sum(t, lab, range(1, n + 1)) * (G / 2) ** 2 if n else []
        for i, c in enumerate(ndi.center_of_mass(t, lab, range(1, n + 1)) if n else []):
            if area[i] > .01: x, y = c[1] * G / 2 + C.X0, c[0] * G / 2 + C.Y0; q = min((p for p in B.pads if side in B.layers_of(p[3])), key=lambda p: p[4].distance(pcblib.Point(x, y)), default=None); ink.append('%s.%s (%.1f,%.1f) %.2f mm2' % (q[0], q[1], x, y, area[i]) if q else '(%.1f,%.1f)' % (x, y))
    print('4. SILKSCREEN INK ON SOLDER PADS (the factory cuts it off, but labels become unreadable):', ink[:12] or 'none')
    ex = B.outline.difference(B.cuts); near = sorted((round(ex.boundary.distance(p[4]), 2), '%s.%s' % (p[0], p[1])) for p in B.pads if p[0] and ex.boundary.distance(p[4]) < R['edge'] and not (p[3] == 12 and ex.boundary.distance(p[4]) == 0)); bad += len(near); print('5. PADS CLOSER THAN %.2f mm TO AN EDGE OR A CUT-OUT:' % R['edge'], near[:10] or 'none')
    parts = {c[0]: (c[5], c[6], c[7], c[8], c[1]) for c in B.d['comp']}; side = {s for *_, s in parts.values()}; fid = [d for d in parts if str(d).upper().startswith(('FID', 'MK'))]; print('6. FIDUCIALS: %s%s' % (fid or 'none', '' if fid else ' (needed only when a machine places the parts and the factory does not add its own)')); bodies, among = [], []
    from shapely.geometry import MultiPoint
    H = {d: MultiPoint([c for p in L for c in p[4].exterior.coords]).convex_hull for d, L in P.items()}; K = sorted(H)
    for i, d in enumerate(K):
        for e in K[i + 1:]:
            if d not in parts or e not in parts or parts[d][4] != parts[e][4] or H[d].distance(H[e]) >= .15: continue
            g = min(p[4].distance(q[4]) for p in P[d] for q in P[e]); (bodies if g < .15 or min(H[d].area, H[e].area) * 4 > max(H[d].area, H[e].area) else among).append('%s/%s %.2f' % (d, e, g))
    bad += len(bodies); print('7. PARTS CLOSER THAN 0.15 mm (pad to pad):', bodies[:20] or 'none', '' if not among else '; small parts between the pins of a big one, check the body of the big one in 3D: %s' % among)
    screws = []; many = {d: len(L) for d, L in P.items()}
    for x, y, r, plated, net, what in B.holes:                                    # screw holes: free pads or parts with a single pad; an M2, M2.5, M3 head is about 1.8 times as wide as its hole
        d = what.split('.')[0]
        if not .95 <= r <= 2.8 or many.get(d, 0) > 1: continue
        (j0, i0), (j1, i1) = C.ij(x - 1.8 * r, y - 1.8 * r), C.ij(x + 1.8 * r, y + 1.8 * r); i0, j0 = max(0, i0), max(0, j0)
        for l in (0, len(C.layers) - 1):
            o = C.own[l][j0:j1 + 1, i0:i1 + 1]; jj, ii = np.mgrid[j0:j0 + o.shape[0], i0:i0 + o.shape[1]]; u = np.hypot((ii + .5) * G + C.X0 - x, (jj + .5) * G + C.Y0 - y); m = (o > 0) & (u < 1.8 * r)
            for k in np.unique(o[m]):
                if not (plated and C.nets[int(k)] == net): screws.append('hole (%.1f, %.1f) %s: %s from %.2f mm, head reaches %.2f' % (x, y, C.layers[l], C.nets[int(k)], u[m & (o == k)].min(), 1.8 * r))
        near = [q for q, L in P.items() if q != d and q in parts and min(p[4].distance(pcblib.Point(x, y)) for p in L) < 1.8 * r + .3]
        if near: screws.append('hole (%.1f, %.1f): pads of %s under or beside the head' % (x, y, ', '.join(near)))
    bad += len(screws); print('8. COPPER UNDER SCREW HEADS (only solder mask between: a metal screw cuts through; keep-out circle in setup.json, or a nylon washer):', screws[:12] or 'none')
    nan = [os.path.basename(f) for f in glob.glob(os.path.join(D, '*')) if os.path.isfile(f) and b'NaN' in open(f, 'rb').read()]; bad += len(nan); print('9. BROKEN NUMBERS in the exported files:', nan or 'none'); print('problems:', bad); return bad


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
