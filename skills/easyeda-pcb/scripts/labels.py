"""Designators on the silkscreen: readable, next to their own part, not on pads, parts, holes or each other. Do this LAST, after the layout is finished.
Only the label texts move. Outlines of footprints are never touched.

  labels.py texts texts.json board name, polarity, names of test pads: [["text", x, y, height, rotation, "top"], ...]  front-view mm, centre of the text, height 0.7 or more.
                             Replaces the texts of the last call, leaves all others alone. Do it before `plan`: the labels keep away from these texts
  labels.py check            list every bad label
  labels.py plan --doc       the tidy way for a dense board: one letter size (1.0 mm), two directions; small R, C, FB, TH only straight beside their part, and a row of
                             them has all its labels or none; every other label is meant for the document layer (see apply --doc)
                             Your own taste comes last, in labels.json of the project: {"fixed": {"R711": [x, y, rot]}, "doc": ["C305"]} (centre of the label, mm)
  labels.py plan             work out a place for every label (integer optimisation) -> build/labels_plan.json and a picture build/labels.png
  labels.py apply [--hide]   move the labels on the board (the old places are kept in build/labels_before.json), then check again; --hide = make the labels
                             without room invisible instead of leaving them on pads (name them in the handoff)
  labels.py apply --doc      the labels without room go to the document layer (13), small, on the middle of their part: not printed, still there for you
  labels.py hide R19 C5      make single labels invisible, when the picture shows that they cannot be read
  labels.py restore          put them back to the places before the FIRST apply"""
import json, math, os, re, sys
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
from shapely.geometry import LineString, Point, box
G = .1; WIDE = {'1': .40, 'I': .40}; SMALL = re.compile(r'(R|C|FB|TH|RN|TP)\d'); DOCH = {False: (1.0,), True: (1.0,)}      # letter heights the tidy plan may use: main parts, small parts. One size looks calm, and 1.0 mm is what the factory promises to print clearly


def gap(a, b): return math.hypot(max(0, a[0] - b[2], b[0] - a[2]), max(0, a[1] - b[3], b[1] - a[3]))
def drawn(L, layer):
    """lines and arcs that lie on the silkscreen by themselves, as shapes"""
    out = []
    for i, x1, y1, x2, y2, w, a in L.get('line', []):
        if i != layer: continue
        P = [(x1, y1), (x2, y2)]; d = math.dist(*P)
        if a and d: t = math.radians(a); h = d / 2 / math.tan(t / 2); mx, my = (x1 + x2) / 2, (y1 + y2) / 2; ux, uy = (x2 - x1) / d, (y2 - y1) / d; cx, cy = mx + uy * h, my - ux * h; q = math.atan2(y1 - cy, x1 - cx); R = math.dist((cx, cy), P[0]); n = max(4, int(abs(a) / 6)); P = [(cx + R * math.cos(q - t * k / n), cy + R * math.sin(q - t * k / n)) for k in range(n + 1)]
        out.append(LineString(P).buffer(max(w, .1) / 2))
    return out


def width(t, h): return h * sum(WIDE.get(c, .66) for c in t)


def load():
    import epcb
    epcb.js('open_pcb'); L = epcb.js('labels', {}, 300); B = pcblib.Board(); body = {c[0]: (c[5], c[6], c[7], c[8]) for c in B.d['comp']}; side = {c[0]: c[1] for c in B.d['comp']}; return epcb, L, B, body, side


def check(L, B, body, side):
    bad = defaultdict(list); lines = {1: drawn(L, 3), 2: drawn(L, 4)}; lab = [l for l in L['label'] if l['vis'] and l['layer'] in (3, 4)]; hid = [l['des'] for l in L['label'] if not l['vis']]; doc = [l['des'] for l in L['label'] if l['vis'] and l['layer'] not in (3, 4)]; shape = B.outline.difference(B.cuts).buffer(-.2); holes = [Point(p[5][4], p[5][5]).buffer(.4) for p in B.pads if p[3] == 12]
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
        if any(q.distance(g) < .08 for g in lines[s]): bad[d].append('a line of the silkscreen runs through it')
        if v: bad[d].append('a via hole at (%.1f, %.1f) cuts its letters' % (v[0][2], v[0][3]))
        c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2) * 2; near = min([(gap(c, r), e) for e, r in body.items() if side[e] == s] + [(99, '')])
        if d in body and near[1] != d and near[0] < gap(c, body[d]) - .2: bad[d].append('reads like the label of ' + near[1])
        if d in body and gap(b, body[d]) > 2.5: bad[d].append('%.1f mm away from its part' % gap(b, body[d]))
    print('labels %d, on the document layer %d, hidden %d %s, with a problem %d' % (len(lab), len(doc), len(hid), hid[:20] if hid else '', len(bad))); [print('  %-6s %s' % (d, '; '.join(v))) for d, v in sorted(bad.items())[:80]]; return len(bad)


def plan(L, B, body, side, doc=False):
    from scipy import sparse as sp
    from scipy.optimize import Bounds, LinearConstraint, milp
    x0, y0, x1, y1 = B.outline.bounds; W, H = int((x1 - x0) / G) + 1, int((y1 - y0) / G) + 1; out = {}; miss = []
    sl = lambda r, g=0: (slice(max(0, int((r[1] - g - y0) / G)), max(0, int(math.ceil((r[3] + g - y0) / G)))), slice(max(0, int((r[0] - g - x0) / G)), max(0, int(math.ceil((r[2] + g - x0) / G)))))
    import shapely
    yy, xx = np.mgrid[0:H, 0:W]; inside = shapely.contains_xy(B.outline.difference(B.cuts).buffer(-.35), xx * G + x0, yy * G + y0)
    f = pcblib.path('labels.json'); own_ = json.load(open(f, encoding='utf-8')) if doc and os.path.exists(f) else {}; fixed, away = own_.get('fixed', {}), set(own_.get('doc', []))
    for s, layer in ((1, 3), (2, 4)):
        lab = [l for l in L['label'] if side.get(l['des']) == s and (not doc or l['layer'] in (3, 4) and l['vis'])]
        put = [l for l in lab if l['des'] in fixed]; miss += [l['des'] for l in lab if l['des'] in away]; lab = [l for l in lab if l['des'] not in fixed and l['des'] not in away]
        if not lab and not put: continue
        hard = ~inside; vias = np.zeros((H, W), int)
        for d, r in body.items():
            if side[d] == s: hard[sl(r, .05)] = True
        for p in B.pads:
            if s in B.layers_of(p[3]): hard[sl(p[4].bounds, .15)] = True
        for t in L['text']:
            if t['layer'] == layer and t['bb']: hard[sl(t['bb'], .15)] = True
        for q in drawn(L, layer):                                        # an outline drawn on the silkscreen
            for i in range(int(q.length / 2 / .1) + 1 if q.length else 0): e = q.exterior.interpolate(min(i * .1, q.length)); hard[sl((e.x, e.y, e.x, e.y), .12)] = True
            for i in range(int(q.length / 2 / .1), int(q.length / .1) + 1): e = q.exterior.interpolate(min(i * .1, q.length)); hard[sl((e.x, e.y, e.x, e.y), .12)] = True
        for l in put:                                                    # places given by hand are obstacles for all others
            x, y, rot = fixed[l['des']]; w = width(l['des'], DOCH[False][0]); u, v = (w, DOCH[False][0]) if rot == 0 else (DOCH[False][0], w); q = (x - u / 2, y - v / 2, x + u / 2, y + v / 2); out[l['id']] = [l['des'], x, y, rot, DOCH[False][0], q, s]; hard[sl(q, .12)] = True
        for r in B.d['via']: vias[sl((r[2] - .1, r[3] - .1, r[2] + .1, r[3] + .1))] = 1
        I = lambda m: np.pad(np.cumsum(np.cumsum(m.astype(np.int64), 0), 1), ((1, 0), (1, 0))); ih, iv = I(hard), I(vias); S = lambda i, r: (lambda a, b: i[min(H, a.stop), min(W, b.stop)] - i[min(H, a.start), min(W, b.stop)] - i[min(H, a.stop), min(W, b.start)] + i[min(H, a.start), min(W, b.start)])(*sl(r)); C = []
        for n, l in enumerate(lab):
            b = body[l['des']]; cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; near = [r for d, r in body.items() if d != l['des'] and side[d] == s and gap(b, r) < 6]; K = []; low = doc and bool(SMALL.match(l['des']))
            for h in DOCH[low] if doc else (1.0, .8, .7):
                for rot in (0, 90):
                    w = width(l['des'], h); u, v = (w, h) if rot == 0 else (h, w)
                    for o in 'NSEW':
                        span = (b[2] - b[0] + u) / 2 - .3 if o in 'NS' else (b[3] - b[1] + v) / 2 - .3; k = int(span / .3)
                        for g in (.12, .2, .3) if low else (.12, .25, .5, .8, 1.2, 1.8) if doc else (.1, .25, .5, .8, 1.2, 1.8, 2.4):
                            for i in (0,) if low else range(-k, k + 1):
                                f = i * .3; x, y = {'N': (cx + f, b[1] - g - v / 2), 'S': (cx + f, b[3] + g + v / 2), 'E': (b[2] + g + u / 2, cy + f), 'W': (b[0] - g - u / 2, cy + f)}[o]; r = (x - u / 2, y - v / 2, x + u / 2, y + v / 2)
                                if r[0] < x0 or r[1] < y0 or r[2] > x1 or r[3] > y1 or S(ih, r): continue
                                if low and S(iv, r): continue
                                c = 2.2 * g + (1.2 if doc else .6) * abs(f) + {1.0: 0, .8: .9, .7: 2.2}[h] + (.5 if rot else 0) + (4 if doc else 1.5) * min(4, S(iv, r) / 4) + (2.5 if doc and not low and any(gap(r, q) < .3 and (q[2] - q[0]) * (q[3] - q[1]) < 8 for q in near) else 0); own = gap((x, y, x, y), b); oth = min([gap((x, y, x, y), q) for q in near] + [9])
                                if low and oth < own + .1: continue
                                if oth < own - .2: continue                             # clearly nearer to another part: worse than no label
                                if oth < own + .15: c += 3 + 4 * (own + .15 - oth)          # a reader would take it for the neighbour's label
                                K.append((c, n, round(x, 3), round(y, 3), rot, h, r))
            C += sorted(K)[:60]
        nv, N = len(C), len(lab); cost = [c[0] for c in C] + [9. if doc and SMALL.match(l['des']) else 80. for l in lab]; R, Q, V, lo, hi = [], [], [], [], []; row = 0; by = defaultdict(list); [by[c[1]].append(k) for k, c in enumerate(C)]
        for n in range(N): R += [row] * (len(by[n]) + 1); Q += by[n] + [nv + n]; V += [1] * (len(by[n]) + 1); lo.append(1); hi.append(1); row += 1
        cell = defaultdict(set); m = .12 if doc else .08
        for k, c in enumerate(C):
            r = c[6]
            for i in range(int((r[0] - m) / .2), int((r[2] + m) / .2) + 1):
                for j in range(int((r[1] - m) / .2), int((r[3] + m) / .2) + 1): cell[i, j].add(k)
        for q in {frozenset(q) for q in cell.values() if len({C[k][1] for k in q}) > 1}: R += [row] * len(q); Q += list(q); V += [1] * len(q); lo.append(-np.inf); hi.append(1); row += 1
        z = milp(cost, constraints=LinearConstraint(sp.csr_matrix((V, (R, Q)), (row, nv + N)), lo, hi), integrality=np.ones(nv + N), bounds=Bounds(0, 1), options={'time_limit': 40, 'mip_rel_gap': .01})
        if z.x is None: sys.exit('no solution: ' + z.message)
        for k, c in enumerate(C):
            if z.x[k] > .5: l = lab[c[1]]; out[l['id']] = [l['des'], *c[2:6], c[6], s]
        miss += [lab[n]['des'] for n in range(N) if z.x[nv + n] > .5]
        if doc:                                                          # a row or stack of small parts carries all its labels or none: one label among bare neighbours looks like chance and is read wrongly
            area = lambda d: (body[d][2] - body[d][0]) * (body[d][3] - body[d][1]); mine = {l['des'] for l in lab if SMALL.match(l['des']) and 1}; has = {v[0] for v in out.values()}; bare = {d for d in body if SMALL.match(d) and d not in has}; todo = list(bare)
            while todo:
                d = todo.pop()
                for e in mine - bare:
                    if gap(body[e], body[d]) < .35 and area(d) > .6 * area(e): bare.add(e); todo.append(e); miss.append(e); [out.pop(i) for i in [i for i, v in out.items() if v[0] == e]]
    json.dump(out, open(pcblib.path('build', 'labels_plan.json'), 'w')); print('planned %d labels; no room for: %s' % (len(out), miss or 'none'))
    picture(out, B, body, side); print(pcblib.path('build', 'labels.png'), 'look at it before `labels.py apply`')


def picture(out, B, body, side):
    """the plan at true scale, 24 px per mm: pads, part outlines, vias, letters in the size they will have"""
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.textpath import TextPath; from matplotlib.patches import PathPatch; from matplotlib.transforms import Affine2D
    x0, y0, x1, y1 = B.outline.buffer(1).bounds
    for s in sorted(set(side.values())):
        f = plt.figure(figsize=((x1 - x0) / 10, (y1 - y0) / 10)); a = f.add_axes([0, 0, 1, 1]); a.set_xlim(x0, x1); a.set_ylim(y1, y0); a.axis('off'); a.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fc='#0d5c36'))
        for g in [B.outline.exterior] + [q.exterior for q in getattr(B.cuts, 'geoms', [B.cuts]) if hasattr(q, 'exterior')]: a.plot(*g.xy, color='#000', lw=1.5)
        for d, r in body.items():
            if side[d] == s: a.add_patch(plt.Rectangle((r[0], r[1]), r[2] - r[0], r[3] - r[1], fc='none', ec='#8fbf9f', lw=.8))
        for p in B.pads:
            if s in B.layers_of(p[3]):
                for q in getattr(p[4], 'geoms', [p[4]]): a.fill(*q.exterior.xy, color='#d8b24a', lw=0)
        for v in B.d['via']: a.add_patch(plt.Circle((v[2], v[3]), v[5] / 2, color='#3f8a5f', lw=0))
        for v in out.values():
            if v[6] != s: continue
            r = v[5]; t = TextPath((0, 0), v[0], size=1); e = t.get_extents(); w, h = (r[2] - r[0], r[3] - r[1]) if v[3] == 0 else (r[3] - r[1], r[2] - r[0]); k = Affine2D().translate(-(e.x0 + e.x1) / 2, -(e.y0 + e.y1) / 2).scale(w * .94 / e.width, -h / e.height).rotate_deg(-v[3]).translate((r[0] + r[2]) / 2, (r[1] + r[3]) / 2); a.add_patch(PathPatch(t, transform=k + a.transData, fc='white', lw=0))
        f.savefig(pcblib.path('build', 'labels%s.png' % ('' if s == 1 else '_bottom')), dpi=240); plt.close(f)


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
    if a[0] == 'plan': return plan(L, B, body, side, '--doc' in a)
    if a[0] == 'hide': print(epcb.js('labels', {'restore': [{**l, 'vis': False} for l in L['label'] if l['des'] in a[1:]]}, 300)); return check(epcb.js('labels', {}, 300), B, body, side)
    if a[0] == 'apply':
        P = json.load(open(pcblib.path('build', 'labels_plan.json')))
        if not os.path.exists(old): json.dump(L['label'], open(old, 'w'))
        now = {l['id']: l for l in L['label']}; same = lambda l, v: l and l['layer'] == 2 + v[6] and l['vis'] and l['al'] == 5 and abs(l['h'] - v[4]) < .01 and abs(l['x'] - v[1]) < .01 and abs(l['y'] - v[2]) < .01 and abs((l['rot'] or 0) - v[3]) % 360 < .1; todo = [[i, v[1], v[2], v[3], v[4]] for i, v in P.items() if not same(now.get(i), v)]
        print(epcb.js('labels', {'set': todo}, 600) if todo else 'every label is already in its place'); none = [l for l in L['label'] if l['id'] not in P and l['vis'] and l['layer'] in (3, 4)]
        if none and '--doc' in a:
            D = []
            for l in none: b = body[l['des']]; w, h = b[2] - b[0], b[3] - b[1]; D.append([l['id'], (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, 0 if w >= h else 90, round(min(.6, max(w, h) / width(l['des'], 1), min(w, h) * .8), 2)])
            print('to the document layer:', epcb.js('labels', {'doc': D}, 600)); return check(epcb.js('labels', {}, 300), B, body, side)
        if none and '--hide' in a: epcb.js('labels', {'restore': [{**l, 'vis': False} for l in none]}, 300); print('hidden, because there is no room beside the part:', [l['des'] for l in none])
        return check(epcb.js('labels', {}, 300), B, body, side)
    if a[0] == 'restore': print(epcb.js('labels', {'restore': json.load(open(old))}, 600)); os.remove(old); return 0


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
