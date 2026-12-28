"""Shared part of the easyeda-pcb tools: project config, board dump, geometry. Units mm, front view, x right, y DOWN.

A project is a folder with pcb.json (made by `epcb.py init`). The tools look for it in the current folder and above.
build/board.json is the board as EasyEDA has it (`epcb.py dump`)."""
import json, math, os, re, sys
from collections import defaultdict
from shapely import affinity, set_precision
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union

DEFAULT_RULES = {
    'track_track': 0.10, 'clearance': 0.15, 'edge': 0.30, 'cut': 0.30, 'hole_hole': 0.25, 'pour_clearance': 0.254, 'pour_edge': 0.50,
    'pair_skew': 0.15, 'neck': 0.12, 'via': {'sig': [0.20, 0.45], 'pwr': [0.30, 0.60]}, 'plane_net': 'GND',
    'fab_via': {'min_hole': 0.20, 'min_pad': 0.45},      # JLCPCB multilayer without extra charge (12/2026); 2-layer: 0.30 hole, pad > 0.40
    'net_rules': []}                                     # [{"match": "^USB", "track": 0.3, "other": 0.2}] : wider spacing for some nets


def root():
    d = os.getcwd()
    while not os.path.exists(os.path.join(d, 'pcb.json')):
        n = os.path.dirname(d)
        if n == d: sys.exit('no pcb.json here or above: run `epcb.py init` in the project folder first')
        d = n
    return d


def config():
    c = json.load(open(os.path.join(root(), 'pcb.json'), encoding='utf-8')); c['rules'] = {**DEFAULT_RULES, **c.get('rules', {})}; return c


def path(*p):
    q = os.path.join(root(), *p); os.makedirs(os.path.dirname(q), exist_ok=True); return q


def eda_points(p, step=10):
    """EasyEDA polygon array (mil, y up) -> closed list of mm points (y down), arcs cut every `step` degrees"""
    K = 0.0254
    if p[0] == 'R':
        x, y, w, h = p[1:5]; rot = p[5] if len(p) > 5 else 0; r = min(p[6] if len(p) > 6 else 0, w / 2, h / 2)
        g = box(x + r, y - h + r, x + w - r, y - r).buffer(r, 16) if r and w > 2 * r and h > 2 * r else box(x, y - h, x + w, y) if not r else LineString([(x + r, y - r), (x + w - r, y - h + r)]).buffer(r, 16)
        if rot: g = affinity.rotate(g, rot, origin=(x, y))
        return [(a * K, -b * K) for a, b in g.exterior.coords]
    if p[0] == 'CIRCLE':
        return [(a * K, -b * K) for a, b in Point(p[1], p[2]).buffer(p[3], 32).exterior.coords]
    out, i, mode, cur = [], 0, 'L', None
    while i < len(p):
        if isinstance(p[i], str): mode = p[i]; i += 1; continue
        if mode in ('ARC', 'CARC'):
            th = math.radians(p[i]); ex, ey = p[i + 1], p[i + 2]; i += 3; sx, sy = cur; ch = math.hypot(ex - sx, ey - sy)
            if ch < 1e-6 or abs(math.sin(th / 2)) < 1e-9: cur = (ex, ey); continue
            d = ch / 2 / math.tan(th / 2); cx = (sx + ex) / 2 - d * (ey - sy) / ch; cy = (sy + ey) / 2 + d * (ex - sx) / ch
            a0 = math.atan2(sy - cy, sx - cx); R = math.hypot(sx - cx, sy - cy); n = max(2, int(abs(math.degrees(th)) / step))
            out += [(cx + R * math.cos(a0 + th * k / n), cy + R * math.sin(a0 + th * k / n)) for k in range(1, n + 1)]; cur = (ex, ey)
        else: cur = (p[i], p[i + 1]); i += 2; out.append(cur)
    return [(a * K, -b * K) for a, b in out]


def eda_poly(p):
    """one polygon, or several (first solid, the rest holes)"""
    parts = p if p and isinstance(p[0], list) else [p]; g = Polygon(eda_points(parts[0])).buffer(0)
    for q in parts[1:]: g = g.difference(Polygon(eda_points(q)).buffer(0))
    return g


def outline(d):
    """board shape from the outline layer: polylines, or loose lines and arcs that close; an area inside another one is an opening"""
    P = [eda_points(o) for o in d['outline']]; shut = lambda q: len(q) > 3 and math.dist(q[0], q[-1]) < .01                                     # an outline drawn by hand is often a chain of open pieces
    L = [Polygon(q).buffer(0) for q in P if shut(q) or (len(P) == 1 and len(q) > 2)]; seg = [LineString(q) for q in P if not shut(q) and len(P) > 1 and len(q) > 1]
    seg += [LineString([r[3:5], r[5:7]]) for r in d['line'] if r[2] == 11 and r[3:5] != r[5:7]]
    for r in d['arc']:
        if r[2] == 11: seg.append(LineString([r[3:5]] + [(x, y) for x, y in eda_points([r[3] / .0254, -r[4] / .0254, 'ARC', r[8], r[5] / .0254, -r[6] / .0254])[1:]]))
    if seg: L += [Polygon(q.exterior) for q in polygonize(set_precision(unary_union(seg), .002))]
    g = None
    for q in sorted((q for q in L if not q.is_empty), key=lambda q: -q.area): g = q if g is None else g.difference(q) if g.buffer(.01).contains(q) else g.union(q)
    return g


def footprint_cuts(d):
    """openings drawn inside footprints, put where the part sits. The orientation is taken from the part's own pads, so a wrong guess cannot slip through."""
    out, K = [], 0.0254
    for c in d['comp']:
        f = (d.get('fp') or {}).get(c[12] if len(c) > 12 else '')
        if not f: continue
        here = defaultdict(list); [here[p[1]].append((p[4], p[5])) for p in d['pad'] if p[0] == c[0]]; best = (9, None)
        for m in (1, -1):
            for r in (c[4], -c[4], 180 - c[4], 180 + c[4]):
                t = math.radians(r); put = lambda x, y, m=m, t=t: (c[2] + (m * x * math.cos(t) - y * math.sin(t)) * K, c[3] - (m * x * math.sin(t) + y * math.cos(t)) * K)
                e = max((min(math.dist(put(x, y), q) for q in here[n]) for n, x, y in f['pads'] if here.get(n)), default=9)
                if e < best[0]: best = (e, put)
        if best[0] > .1: print('note: the openings inside the footprint of %s could not be placed (%.2f mm off), check them by eye' % (c[0], best[0]), file=sys.stderr); continue
        for q in f['cut']: out.append(Polygon([best[1](x / K, -y / K) for x, y in eda_points(q)]).buffer(0))
    return out


def pad_shape(p):
    K = 0.0254; s, x, y, rot = p[11], p[4], p[5], p[12]
    k = s[0] if s else None; g = None
    if k in ('RECT', 'OVAL', 'ELLIPSE'):
        side = (p[8] - p[6], p[9] - p[7]); w, h = (v if v * K < min(side) / 4 and min(abs(v - q) for q in side) < .01 else v * K for v in s[1:3])      # some library pads come with one side in mm and the other in mil (USB-C shell pins)
        if k == 'RECT':
            r = min((s[3] if len(s) > 3 else 0) * K, w / 2 - 1e-4, h / 2 - 1e-4); g = box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r); g = g.buffer(r, 8) if r > 1e-3 else box(-w / 2, -h / 2, w / 2, h / 2)
        elif abs(w - h) < 1e-3: g = Point(0, 0).buffer(w / 2, 16)
        else: r = min(w, h) / 2; g = LineString([(-w / 2 + r, -h / 2 + r), (w / 2 - r, h / 2 - r)]).buffer(r, 16)
        g = affinity.translate(affinity.rotate(g, -rot, origin=(0, 0)), x, y)
    elif k == 'POLYGON': g = eda_poly(s[1])
    b = box(*p[6:10])
    if g is None or g.is_empty: return b
    return g


class Board:
    """the dump as shapes. pads: (ref, number, net, layer id or 12 for through, polygon, row)"""
    def __init__(self, file=None):
        self.file = file or path('build', 'board.json'); self.rules = config()['rules']
        if not os.path.exists(self.file): sys.exit('no board dump: run `epcb.py dump`')
        d = self.d = json.load(open(self.file, encoding='utf-8'))
        ids = sorted(l[0] for l in d['layers'] if l[0] > 2); self.layer_ids = [1] + ids + [2]        # top, inner..., bottom
        self.names = {i: 'L%d' % (n + 1) for n, i in enumerate(self.layer_ids)}; self.ids = {n: i for i, n in self.names.items()}
        self.pads = [(p[0], p[1], p[2], p[3], pad_shape(p), p) for p in d['pad']]; self.by = {(p[0] or p[1], p[1]): p for p in self.pads}
        self.outline = outline(d) or (box(*unary_union([p[4] for p in self.pads]).buffer(2).bounds) if self.pads else box(0, 0, 100, 100))          # no outline yet: box around the pads, or an empty board
        cuts = [eda_poly(f[3]) for f in d['fill'] if f[2] == 12]; self.holes = []                  # (x, y, r, plated, net, what)
        for ref, num, net, L, g, p in self.pads:
            if L != 12 or not p[10]: continue
            h = p[10]; w = h[1] * 0.0254; l = (h[2] if h[0] == 'SLOT' and len(h) > 2 else h[1]) * 0.0254
            self.holes.append((p[4], p[5], min(w, l) / 2, p[13], net, '%s.%s' % (ref, num)))
            if not p[13]: cuts.append(Point(p[4], p[5]).buffer(w / 2))
        self.cuts = unary_union(cuts + footprint_cuts(d))
        self.regions = [(r[1], eda_poly(r[2]), {int(x) for x in (r[3] if isinstance(r[3], list) else [r[3]]) if str(x).isdigit()}, r[4]) for r in d['region'] if r[2]]      # keep-outs: 2 part, 5 track, 6 fill, 7 pour

    def layers_of(self, L): return self.layer_ids if L == 12 else [L]

    def copper(self):
        """tracks, vias, fills, pours and free pads that are on the board, as design items (see rt.py)"""
        out = []; d = self.d
        for i, net, L, a, b, c, e, w in d['line']:
            if L in self.names: out.append(('T', net, L, w, (a, b), (c, e)))
        for i, net, x, y, h, dia in d['via']: out.append(('V', net, 0, dia, (x, y), h))
        for i, net, L, q in d['fill']:
            if L in self.names: out.append(('F', net, L, 0, eda_poly(q), None))
        for i, net, L, q, pr, name in d['pour']: out.append(('P', net, L, pr, eda_poly(q), name))
        return out


def spacing(rules, a, b, both_tracks, pairs):
    """required gap between two nets"""
    v = rules['track_track'] if both_tracks else rules['clearance']
    if frozenset((a, b)) in pairs: return v
    for r in rules['net_rules']:
        if re.search(r['match'], a) or re.search(r['match'], b): v = max(v, r.get('track' if both_tracks else 'other', 0))
    return v
