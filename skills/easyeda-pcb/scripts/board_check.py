"""Quick facts about the copper that is on the board (build/board.json): differential pairs, drill sizes that cost extra, vias in pads, doubled tracks.
usage: board_check.py"""
import math, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import epcb, pcblib
from shapely.geometry import Point
B = pcblib.Board(); R, d = B.rules, B.d; bad = 0; T = defaultdict(list); V = defaultdict(list); LN = defaultdict(Counter)
for r in d['line']:
    if r[2] in B.names: T[r[1]].append(r); LN[r[1]][B.names[r[2]]] += math.dist(r[3:5], r[5:7])
for r in d['arc']:
    if r[2] in B.names: c = math.dist(r[3:5], r[5:7]); a = math.radians(abs(r[8] or 0)); LN[r[1]][B.names[r[2]]] += c if a < .01 else c / 2 / math.sin(a / 2) * a
for r in d['via']: V[r[1]].append(r)
print('PAIRS (limit %.2f mm)' % R['pair_skew'], '' if d['pairs'] else ': none defined in EasyEDA; define them so that its DRC checks them too')
for name, p, n in d['pairs']:
    a, b = sum(LN[p].values()), sum(LN[n].values()); ok = abs(a - b) <= R['pair_skew']; bad += not ok
    print('  %-10s %8.3f %8.3f  skew %+.3f mm  vias %d/%d  %s  %s' % (name, a, b, a - b, len(V[p]), len(V[n]), ' '.join('%s %.1f/%.1f' % (l, LN[p][l], LN[n][l]) for l in sorted(set(LN[p]) | set(LN[n]))), 'ok' if ok else 'TOO LONG'))
F = R['fab_via']; C = Counter((r[4], r[5]) for r in d['via']); print('VIAS (hole/pad mm)')
for (h, p), n in sorted(C.items()):
    small = h < F['min_hole'] - .004 or p < F['min_pad'] - .004; bad += small; print('  %.2f/%.2f  %d%s' % (h, p, n, '   EXTRA CHARGE or refused by the fab rule %s' % F if small else ''))
th = Counter()
for ref, num, net, L, g, row in B.pads:
    if L == 12 or not ref: continue
    x0, y0, x1, y1 = g.bounds
    for r in d['via']:
        if x0 - .3 < r[2] < x1 + .3 and y0 - .3 < r[3] < y1 + .3 and g.distance(Point(r[2], r[3])) < r[4] / 2 - .002:
            if min(x1 - x0, y1 - y0) > 1.6 and r[1] == net: th[ref] += 1
            else: bad += 1; print('  drill in a small pad (solder runs away): %s.%s via (%.2f,%.2f)' % (ref, num, r[2], r[3]))
if th: print('  vias in thermal pads:', dict(th))
G = defaultdict(list); n = 0
for r in d['line']:
    if r[2] in B.names: G[r[1], r[2]].append(r)
for k, L in G.items():
    live = list(L)
    for r in sorted(L, key=lambda r: math.dist(r[3:5], r[5:7])):
        if epcb.covered(r[3:8], [o[3:8] for o in live if o is not r]): live.remove(r); n += 1; print('  doubled track %s %s (%.2f,%.2f)-(%.2f,%.2f)' % (k[0], B.names[k[1]], *r[3:7]))
print('doubled tracks', n, '| problems', bad + n); sys.exit(bool(bad + n))
