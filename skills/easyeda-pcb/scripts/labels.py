"""Designators on the silkscreen: readable, next to their own part, not on pads, parts, holes or each other. Do this LAST, after the layout is finished.
Only the label texts move. Outlines of footprints are never touched.

  labels.py texts texts.json board name, polarity, names of test pads: [["text", x, y, height, rotation, "top"], ...]  front-view mm, centre of the text, height 0.7 or more.
                             Replaces the texts of the last call, leaves all others alone. Do it before `plan`: the labels keep away from these texts
  labels.py check            list every bad label
  labels.py plan             work out a place for every label (integer optimisation) -> build/labels_plan.json and a picture build/labels.png
  labels.py apply [--hide]   move the labels on the board (the old places are kept in build/labels_before.json), then check again; --hide = make the labels
                             without room invisible instead of leaving them on pads (name them in the handoff)
  labels.py hide R19 C5      make single labels invisible, when the picture shows that they cannot be read
  labels.py restore          put them back to the places before the FIRST apply"""
import json, math, os, sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
from shapely.geometry import Point, box
G = .1; WIDE = {'1': .40, 'I': .40}


def gap(a, b): return math.hypot(max(0, a[0] - b[2], b[0] - a[2]), max(0, a[1] - b[3], b[1] - a[3]))
def width(t, h): return h * sum(WIDE.get(c, .66) for c in t)


def load():
    import epcb
    epcb.js('open_pcb'); L = epcb.js('labels', {}, 300); B = pcblib.Board(); body = {c[0]: (c[5], c[6], c[7], c[8]) for c in B.d['comp']}; side = {c[0]: c[1] for c in B.d['comp']}; return epcb, L, B, body, side


def check(L, B, body, side):
    bad = defaultdict(list); lab = [l for l in L['label'] if l['vis']]; hid = [l['des'] for l in L['label'] if not l['vis']]; shape = B.outline.difference(B.cuts).buffer(-.2); holes = [Point(p[5][4], p[5][5]).buffer(.4) for p in B.pads if p[3] == 12]
    for i, l in enumerate(lab):
        b, d, s = l['bb'], l['des'], 1 if l['layer'] == 3 else 2; q = box(*b)
        for p in B.pads:
            if s in B.layers_of(p[3]) and p[4].distance(q) < .05: bad[d].append('on pad %s.%s' % (p[0], p[1])); break
        for e, r in body.items():
            if e != d and side[e] == s and gap(b, r) <= 0 and min(b[2], r[2]) - max(b[0], r[0]) > .1 and min(b[3], r[3]) - max(b[1], r[1]) > .1: bad[d].append('on part ' + e); break
        for m in lab[i + 1:]:
            if m['layer'] == l['layer'] and gap(b, m['bb']) < .05: bad[d].append('touches label ' + m['des'])
        if not shape.contains(q): bad[d].append('over the edge or a cut-out')
        if side.get(d) != s: bad[d].append('on the other side of the board')
        if l['h'] < .69: bad[d].append('only %.2f mm high' % l['h'])
        v = [r for r in B.d['via'] if q.distance(Point(r[2], r[3])) < .05]
        if v: bad[d].append('a via hole at (%.1f, %.1f) cuts its letters' % (v[0][2], v[0][3]))
        c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) * 2; near = min((gap(c, r), e) for e, r in body.items() if side[e] == s)
        if d in body and near[1] != d and near[0] < gap(c, body[d]) - .2: bad[d].append('reads like the label of ' + near[1])
        if d in body and gap(b, body[d]) > 2.5: bad[d].append('%.1f mm away from its part' % gap(b, body[d]))
    print('labels %d, hidden %d %s, with a problem %d' % (len(lab), len(hid), hid[:20] if hid else '', len(bad))); [print('  %-6s %s' % (d, '; '.join(v))) for d, v in sorted(bad.items())[:80]]; return len(bad)


def plan(L, B, body, side):
    from scipy import sparse as sp
    from scipy.optimize import Bounds, LinearConstraint, milp
    x0, y0, x1, y1 = B.outline.bounds; W, H = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1; out = {}; miss = []
    sl = lambda r, g=0: (slice(max(0, int((r[1] - g - y0) / G)), max(0, int(math.ceil((r[3] + g - y0) / G)))), slice(max(0, int((r[0] - g - x0) / G)), max(0, int(math.ceil((r[2] + g - x0) / G)))))
    import shapely
    yy, xx = np.mgrid[0:H, 0:W]; inside = shapely.contains_xy(B.outline.difference(B.cuts).buffer(-.35), xx * G + x0, yy * G + y0)
    for s, layer in ((1, 3), (2, 4)):
        lab = [l for l in L['label'] if side.get(l['des']) == s]
        if not lab: continue
        hard = ~inside; vias = np.zeros((H, W), int)
        for d, r in body.items():
            if side[d] == s: hard[sl(r, .05)] = True
        for p in B.pads:
            if s in B.layers_of(p[3]): hard[sl(p[4].bounds, .15)] = True
        for t in L['text']:
            if t['layer'] == layer and t['bb']: hard[sl(t['bb'], .15)] = True
        for r in B.d['via']: vias[sl((r[2] - .1, r[3] - .1, r[2] + .1, r[3] + .1))] = 1
        I = lambda m: np.pad(np.cumsum(np.cumsum(m.astype(np.int64), 0), 1), ((1, 0), (1, 0))); ih, iv = I(hard), I(vias); S = lambda i, r: (lambda a, b: i[min(H, a.stop), min(W, b.stop)] - i[min(H, a.start), min(W, b.stop)] - i[min(H, a.stop), min(W, b.start)] + i[min(H, a.start), min(W, b.start)])(*sl(r)); C = []
        for n, l in enumerate(lab):
            b = body[l['des']]; cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; near = [r for d, r in body.items() if d != l['des'] and side[d] == s and gap(b, r) < 6]; K = []
            for h in (1.0, .8, .7):
                for rot in (0, 90):
                    w = width(l['des'], h); u, v = (w, h) if rot == 0 else (h, w)
                    for o in 'NSEW':
                        span = (b[2] - b[0] + u) / 2 - .3 if o in 'NS' else (b[3] - b[1] + v) / 2 - .3; k = int(span / .3)
                        for g in (.1, .25, .5, .8, 1.2, 1.8, 2.4):
                            for i in range(-k, k + 1):
                                f = i * .3; x, y = {'N': (cx + f, b[1] - g - v / 2), 'S': (cx + f, b[3] + g + v / 2), 'E': (b[2] + g + u / 2, cy + f), 'W': (b[0] - g - u / 2, cy + f)}[o]; r = (x - u / 2, y - v / 2, x + u / 2, y + v / 2)
                                if r[0] < x0 or r[1] < y0 or r[2] > x1 or r[3] > y1 or S(ih, r): continue
                                c = 2.2 * g + .6 * abs(f) + {1.0: 0, .8: .9, .7: 2.2}[h] + (.5 if rot else 0) + 1.5 * min(4, S(iv, r) / 4); own = gap((x, y, x, y), b); oth = min([gap((x, y, x, y), q) for q in near] + [9])
                                if oth < own - .2: continue                             # clearly nearer to another part: worse than no label
                                if oth < own + .15: c += 3 + 4 * (own + .15 - oth)          # a reader would take it for the neighbour's label
                                K.append((c, n, round(x, 3), round(y, 3), rot, h, r))
            C += sorted(K)[:60]
        nv, N = len(C), len(lab); cost = [c[0] for c in C] + [80.] * N; R, Q, V, lo, hi = [], [], [], [], []; row = 0; by = defaultdict(list); [by[c[1]].append(k) for k, c in enumerate(C)]
        for n in range(N): R += [row] * (len(by[n]) + 1); Q += by[n] + [nv + n]; V += [1] * (len(by[n]) + 1); lo.append(1); hi.append(1); row += 1
        cell = defaultdict(set)
        for k, c in enumerate(C):
            r = c[6]
            for i in range(int((r[0] - .08) / .2), int((r[2] + .08) / .2) + 1):
                for j in range(int((r[1] - .08) / .2), int((r[3] + .08) / .2) + 1): cell[i, j].add(k)
        for q in {frozenset(q) for q in cell.values() if len({C[k][1] for k in q}) > 1}: R += [row] * len(q); Q += list(q); V += [1] * len(q); lo.append(-np.inf); hi.append(1); row += 1
        z = milp(cost, constraints=LinearConstraint(sp.csr_matrix((V, (R, Q)), (row, nv + N)), lo, hi), integrality=np.ones(nv + N), bounds=Bounds(0, 1), options={'time_limit': 40, 'mip_rel_gap': .01})
        if z.x is None: sys.exit('no solution: ' + z.message)
        for k, c in enumerate(C):
            if z.x[k] > .5: l = lab[c[1]]; out[l['id']] = [l['des'], *c[2:6], c[6], s]
        miss += [lab[n]['des'] for n in range(N) if z.x[nv + n] > .5]
    json.dump(out, open(pcblib.path('build', 'labels_plan.json'), 'w')); print('planned %d labels; no room for: %s' % (len(out), miss or 'none'))
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    f, ax = plt.subplots(1, len(set(side.values())), figsize=(9 * len(set(side.values())), 9 * H / W + .5), squeeze=False, constrained_layout=True)
    for a, s in zip(ax[0], sorted(set(side.values()))):
        a.set_title('top' if s == 1 else 'bottom, seen through the board', loc='left'); a.plot(*B.outline.exterior.xy, color='#888')
        for d, r in body.items():
            if side[d] == s: a.add_patch(plt.Rectangle((r[0], r[1]), r[2] - r[0], r[3] - r[1], fc='#e7e5dc', ec='#a5a396', lw=.6))
        for v in out.values():
            if v[6] == s: r = v[5]; a.add_patch(plt.Rectangle((r[0], r[1]), r[2] - r[0], r[3] - r[1], fc='#2a78d6', alpha=.25)); a.text(v[1], v[2], v[0], rotation=v[3], ha='center', va='center', fontsize=7); q = body[v[0]]; a.plot([v[1], (q[0] + q[2]) / 2], [v[2], (q[1] + q[3]) / 2], color='#2a78d6', lw=.5)
        a.set_aspect('equal'); a.invert_yaxis(); a.axis('off')
    f.savefig(pcblib.path('build', 'labels.png'), dpi=130); print(pcblib.path('build', 'labels.png'), 'look at it before `labels.py apply`')


def texts(file):
    import epcb
    T = [(list(q) + [1.0, 0, 'top'][len(q) - 3:])[:6] for q in json.load(open(file, encoding='utf-8'))]; f = pcblib.path('build', 'texts_ids.json'); old = json.load(open(f)) if os.path.exists(f) else []
    epcb.js('open_pcb'); o = epcb.js('texts', {'remove': old, 'add': T}, 300); json.dump([q[0] for q in o['out']], open(f, 'w')); B = pcblib.Board(); shape = B.outline.difference(B.cuts).buffer(-.2); n = len(o['bad'])
    for i, (id, t, side, b) in enumerate(o['out']):
        s = 1 if side == 'top' else 2; q = box(*b); on = [p[0] + '.' + p[1] if p[0] else str(p[2]) for p in B.pads if s in B.layers_of(p[3]) and p[4].distance(q) < .05]; hit = [v[1] for v in o['out'][i + 1:] if v[2] == side and box(*v[3]).intersects(q)]
        via = [(r[2], r[3]) for r in B.d['via'] if q.distance(Point(r[2], r[3])) < .05]
        if via: print('  note: "%s" lies over the via hole at (%.1f, %.1f)' % (t, *via[0]))
        if on or hit or not shape.contains(q): n += 1; print('  "%s" %s%s%s' % (t, 'on pad %s ' % on if on else '', 'on text %s ' % hit if hit else '', '' if shape.contains(q) else 'over the edge or a cut-out'))
    print('%d texts written, %d old ones removed, %d with a problem %s' % (len(o['out']), o['removed'], n, o['bad'] or '')); return n


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    if a[0] in ('texts', 'hide', 'apply', 'restore'): import look; look.forget('photo_')            # the photos show the old silkscreen
    if a[0] == 'texts': return texts(a[1])
    epcb, L, B, body, side = load(); old = pcblib.path('build', 'labels_before.json')
    if a[0] == 'check': return check(L, B, body, side)
    if a[0] == 'plan': return plan(L, B, body, side)
    if a[0] == 'hide': print(epcb.js('labels', {'restore': [{**l, 'vis': False} for l in L['label'] if l['des'] in a[1:]]}, 300)); return check(epcb.js('labels', {}, 300), B, body, side)
    if a[0] == 'apply':
        P = json.load(open(pcblib.path('build', 'labels_plan.json')))
        if not os.path.exists(old): json.dump(L['label'], open(old, 'w'))
        print(epcb.js('labels', {'set': [[i, v[1], v[2], v[3], v[4]] for i, v in P.items()]}, 600)); none = [l for l in L['label'] if l['id'] not in P and l['vis']]
        if none and '--hide' in a: epcb.js('labels', {'restore': [{**l, 'vis': False} for l in none]}, 300); print('hidden, because there is no room beside the part:', [l['des'] for l in none])
        return check(epcb.js('labels', {}, 300), B, body, side)
    if a[0] == 'restore': print(epcb.js('labels', {'restore': json.load(open(old))}, 600)); os.remove(old); return 0


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
