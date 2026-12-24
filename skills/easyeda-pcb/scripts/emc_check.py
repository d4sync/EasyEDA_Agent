"""Return paths and EMC geometry on the real copper: ground under fast tracks, ground via beside every layer change, via fence along the board edge,
order of the ESD protection. These are the points where boards fail a radiation test; a rule check does not see them.

  emc_check.py [--all]          --all also prints the nets that are fine
pcb.json (optional): "fast_nets": ["^USB", "CLK"]  regular expressions; without it the script guesses from the names and lists what it took
                     "esd": [{"net": "USB_DP", "connector": "J1.A6", "clamp": "D1.1", "chip": "U1.12"}]"""
import heapq, math, os, re, sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copper, pcblib
GUESS = r'USB|D[PM]$|D[+-]$|CLK|CK$|SCK|SCLK|MOSI|MISO|SDIO|SD_|QSPI|SPI|DPI|RGB|LCD_|HDMI|TMDS|LVDS|MIPI|DSI|CSI|PCIE|ETH|RMII|RGMII|TX[PN]|RX[PN]|XTAL|XIN|XOUT|OSC|ANT|RF|^SW|_SW$|_LX|LX$|PH$|BCLK|MCLK|I2S'


def length(B, net, a, b):
    """shortest way along tracks, arcs and vias between two pads of a net"""
    E = defaultdict(list); add = lambda p, q, d: (E[p].append((q, d)), E[q].append((p, d))); key = lambda x, y, l: (round(x, 2), round(y, 2), l); P = [p for p in B.pads if p[2] == net]; pts = defaultdict(set); seg = [(r[2], r[3], r[4], r[5], r[6]) for r in B.d['line'] + B.d['arc'] if r[1] == net and r[2] in B.names]
    for l, *q in seg: pts[l] |= {tuple(q[:2]), tuple(q[2:])}
    for r in B.d['via']:
        if r[1] == net:
            for l in B.layer_ids: pts[l].add((r[2], r[3]))
            for l, m in zip(B.layer_ids, B.layer_ids[1:]): add(key(r[2], r[3], l), key(r[2], r[3], m), .5)
    for l, x0, y0, x1, y1 in seg:
        L = math.hypot(x1 - x0, y1 - y0) or 1e-6; on = sorted((t, x, y) for x, y in pts[l] for t in [((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / L / L] if -.02 <= t <= 1.02 and math.hypot(x0 + t * (x1 - x0) - x, y0 + t * (y1 - y0) - y) < .12)
        for p, q in zip(on, on[1:]): add(key(*p[1:], l), key(*q[1:], l), abs(q[0] - p[0]) * L)
    for i, p in enumerate(P):
        for l in B.layers_of(p[3]):
            g = p[4].buffer(.05); c = p[4].centroid
            for x, y in pts[l]:
                if g.contains(pcblib.Point(x, y)): add(('pad', i), key(x, y, l), math.hypot(x - c.x, y - c.y))
    idx = lambda s: [i for i, p in enumerate(P) if '%s.%s' % (p[0], p[1]) == s]; end = {('pad', i) for i in idx(b)}; H = [(0., ('pad', i)) for i in idx(a)]; D = {u: 0. for _, u in H}
    if not H or not end: sys.exit('pcb.json esd: %s or %s is not a pad of %s' % (a, b, net))
    H = [(d, i, u) for i, (d, u) in enumerate(H)]; n = len(H)
    while H:
        d, _, u = heapq.heappop(H)
        if u in end: return d
        for v, w in E[u]:
            if d + w < D.get(v, 9e9): D[v] = d + w; n += 1; heapq.heappush(H, (d + w, n, v))
    p, q = [min((B_ for B_ in P if '%s.%s' % (B_[0], B_[1]) == s), key=lambda t: 0) for s in (a, b)]; return -p[4].centroid.distance(q[4].centroid)            # joined by a copper area: straight distance, marked by the minus sign


FAR = 15.                                                    # mm through the copper; a strip that long without a via rings from about 2 GHz on and passes on what the track beside it radiates


def far_from_via(C, gid, seeds):
    """ground areas on the two outer layers: longest way through the copper to the next ground via -> [(mm, x, y, layer)] worst place of each region beyond FAR"""
    from scipy import ndimage as ndi
    k = 5; g = C.G * k; ny, nx = C.ny // k, C.nx // k; out = []; cross = ndi.generate_binary_structure(2, 1); square = np.ones((3, 3), bool)
    for l in (0, len(C.layers) - 1):
        M = (C.own[l][:ny * k, :nx * k] == gid).reshape(ny, k, nx, k).mean((1, 3)) >= .4; D = np.full(M.shape, np.inf); S = np.zeros_like(M)
        for x, y in seeds:
            i, j = int((y - C.Y0) / g), int((x - C.X0) / g)
            if 1 <= i < ny - 1 and 1 <= j < nx - 1: S[i - 1:i + 2, j - 1:j + 2] = True
        S &= M; D[S] = 0; t = 0
        while True:                                                                  # a wave that runs through the copper only; cross and square in turn = nearly round
            t += 1; N = ndi.binary_dilation(S, square if t % 2 else cross) & M & ~S
            if not N.any() and not (ndi.binary_dilation(S, square) & M & ~S).any(): break
            D[N] = t * g * 1.17; S |= N
        lab, n = ndi.label(M & (D > FAR), square)
        for i in range(1, n + 1):
            q = np.where((lab == i) & np.isfinite(D), D, -1); a, b = np.unravel_index(q.argmax(), q.shape); area = (lab == i).sum() * g * g
            if q[a, b] > 0: out.append((q[a, b], (b + .5) * g + C.X0, (a + .5) * g + C.Y0, C.layers[l], area))
            elif area > 1: a, b = np.argwhere(lab == i)[0]; out.append((np.inf, (b + .5) * g + C.X0, (a + .5) * g + C.Y0, C.layers[l], area))
    return sorted(out, reverse=True)


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    C = copper.Copper(); B = C.B; cfg = pcblib.config(); g = B.rules['plane_net']; gid = C.nets.index(g) if g in C.nets else -1; n = len(C.layers); bad = 0; pat = cfg.get('fast_nets'); rx = re.compile('|'.join(pat) if pat else GUESS, re.I); pair = {x for p in B.d['pairs'] for x in p[1:]}; F = [x for x in C.nets if x and x != g and (x in pair or rx.search(x))]
    print('fast nets (%s): %s' % ('from pcb.json' if pat else 'GUESSED from the names, set "fast_nets" in pcb.json', ' '.join(F) or 'none')); V = defaultdict(list); [V[r[1]].append((r[2], r[3])) for r in B.d['via']]; gv = np.array(V[g] + [(p[5][4], p[5][5]) for p in B.pads if p[3] == 12 and p[2] == g] or [(1e4, 1e4)])
    print('\n1. GROUND UNDER FAST TRACKS (the return current has to make a detour there; under 1 mm is harmless)')
    for x in F:
        ln = defaultdict(float); miss = []
        for r in B.d['line']:
            if r[1] != x or r[2] not in B.names: continue
            l = B.layer_ids.index(r[2]); d = math.dist(r[3:5], r[5:7]); ln[C.layers[l]] += d; k = max(1, int(d / .05)); ref = [q for q in (l - 1, l + 1) if 0 <= q < n]
            for t in range(k): px, py = r[3] + (r[5] - r[3]) * (t + .5) / k, r[4] + (r[6] - r[4]) * (t + .5) / k; i, j = C.ij(px, py); miss += [] if any(C.own[q][i, j] == gid for q in ref) else [(px, py, d / k, l)]
        own = V[x] + [(p[5][4], p[5][5]) for p in B.pads if p[2] == x and p[3] == 12]; cl = []
        for px, py, d, l in miss:
            if any(math.hypot(px - u, py - v) < .5 for u, v in own): continue             # the opening around its own via or pin
            for c in cl:
                if math.hypot(c[4] - px, c[5] - py) < .6 and c[3] == l: c[2] += d; c[4], c[5] = px, py; break
            else: cl.append([px, py, d, l, px, py])
        cl = [c for c in cl if c[2] > .3]; tot = sum(ln.values()); bad += any(c[2] > 1 for c in cl)
        if cl or '--all' in a: print('  %-14s %5.1f mm (%s)  %s' % (x, tot, ' '.join('%s %.1f' % t for t in ln.items()), '; '.join('NO GROUND for %.1f mm on %s from (%.1f,%.1f)' % (c[2], C.layers[c[3]], c[0], c[1]) for c in cl) or 'ok'))
    print('\n2. GROUND VIA BESIDE A LAYER CHANGE (within 1.5 mm; the return current changes the plane there too)')
    for x in F:
        far = [(float(np.hypot(gv[:, 0] - u, gv[:, 1] - v).min()), u, v) for u, v in V[x]]; w = [t for t in far if t[0] > 1.5]; bad += bool(w)
        if w or ('--all' in a and far): print('  %-14s %d vias, %s' % (x, len(far), ' '.join('%.1f mm at (%.1f,%.1f)' % t for t in w) or 'all have one, farthest %.1f mm' % max(far)[0]))
        if len(far) > 2 and x in pair: print('  %-14s NOTE %d vias on a differential pair' % (x, len(far)))
    print('\n2b. GROUND AREAS ON THE OUTER LAYERS FAR FROM A GROUND VIA (over %g mm through the copper; typical after a track was moved and cut the area in two)' % FAR); far = far_from_via(C, gid, gv); bad += len(far)
    for d, x, y, l, m in far[:12]: print('  %s (%.1f, %.1f): %s, %.0f mm2  add a via there: `rt.py stitch`' % (l, x, y, 'no via at all in this piece' if d == np.inf else '%.0f mm to the next one' % d, m))
    if not far: print('  none')
    ring = B.outline.exterior; s = sorted(ring.project(pcblib.Point(*p)) for p in gv if ring.distance(pcblib.Point(*p)) < 3); print('\n3. GROUND VIAS ALONG THE EDGE (gap under 7 mm keeps the edge quiet up to about 1 GHz)')
    if s:
        gap = sorted(((b - q, q) for q, b in zip(s, s[1:] + [s[0] + ring.length])), reverse=True); at = lambda d: ring.interpolate(d % ring.length); print('  %d vias; biggest gaps: %s' % (len(s), ', '.join('%.1f mm from (%.0f,%.0f) to (%.0f,%.0f)' % (d, at(q).x, at(q).y, at(q + d).x, at(q + d).y) for d, q in gap[:5])))
    else: print('  no ground via within 3 mm of the edge')
    print('\n4. FLOATING COPPER: %s' % (C.loose or 'none')); bad += bool(C.loose)
    if cfg.get('esd'):
        print('\n5. ESD ORDER (the pulse must meet the clamp before the chip)')
        for e in cfg['esd']:
            a1, a2 = length(B, e['net'], e['connector'], e['clamp']), length(B, e['net'], e['connector'], e['chip']); cl = e['clamp'].split('.')[0]; gp = [p[4].centroid for p in B.pads if p[0] == cl and p[2] == g]; gd = min([float(np.hypot(gv[:, 0] - q.x, gv[:, 1] - q.y).min()) for q in gp] or [9]); ok = abs(a1) < abs(a2); area = min(a1, a2) < 0; a1, a2 = abs(a1), abs(a2); bad += not ok or gd > 1.5
            print('  %-12s connector to clamp %.1f mm, to chip %.1f mm  %s; clamp ground via %.1f mm away%s' % (e['net'], a1, a2, ('ok' if ok else 'WRONG ORDER') + (' (through a copper area, straight distance)' if area else ''), gd, '' if gd <= 1.5 else '  TOO FAR'))
    else: print('\n5. ESD ORDER: not checked, add "esd" to pcb.json')
    print('\npoints to look at: %d. Look at each place in a real picture before you change anything.' % bad); return bad


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
