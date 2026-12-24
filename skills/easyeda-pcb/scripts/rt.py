"""Hand routing and offline checks. Nothing in here chooses a path: every track, via and copper area is written by hand in
routes/<block>.py, this file only draws it, measures it and says what is wrong before anything touches the board.

  rt.py check [--board] [block ...]              spacing, edge, holes, open nets, corners     (--board: check the copper that is on the board now)
  rt.py neck  [--board] [W] [NET ...]            places where a net hangs on copper narrower than W mm (EasyEDA's DRC does not see these)
  rt.py img   [--board] out.png x0 y0 x1 y1 [L1,L4] [block]      picture of a region, block highlighted
  rt.py parts [REF ...]                          outside size of every part, and all parts whose outlines overlap (for the placement; the DRC is silent about it)
  rt.py spot W H X Y [R] [top|bottom] [tall H]   free places for a part or test pad of W x H mm (its outline) within R mm of (X, Y), nearest first; with routes/ the drawn copper counts;
                                                 "tall 3.2" = only where the case and the thing under the board leave that height (needs `fit3d.py room`)
  rt.py stitch [pitch]                           free spots for plane-net vias, as b.V(...) lines to review and paste
Before anything is routed, img and check take the live board by themselves. routes/ORDER lists the block files. A block file:
  from rt import Block, P
  def build():
      b = Block(); b.T('SDA', 'L4', 0.15, [P('U1', 5), (12.0, 30.2), P('R3', 1)]); b.V('SDA', 14.0, 31.0); return b"""
import importlib, json, math, os, sys
from collections import defaultdict
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
if __name__ == '__main__': sys.modules['rt'] = sys.modules['__main__']      # block files import this same module
_B = None
ACUTE = []        # collected, so that one run names all of them


def board():
    global _B
    if _B is None: _B = pcblib.Board()
    return _B


def P(ref, num, dx=0.0, dy=0.0):
    """centre of a pad, plus an offset"""
    if (ref, str(num)) not in board().by:
        there = [n for r, n in board().by if r == ref]; sys.exit('routes/ asks for pad %s of %s: %s' % (num, ref, 'this part has the pads ' + ', '.join(there) if there else 'this part is not on the board. New in the schematic? `epcb.py import`, then `place` (auto.py go does both)'))
    p = board().by[(ref, str(num))][5]; return (round(p[4] + dx, 4), round(p[5] + dy, 4))


def chamfer(pts, cmax):
    """cut every turn sharper than 45 degrees into two 45-degree bends"""
    pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-6]; out = pts[:1]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        lu, lv = math.dist(a, b), math.dist(b, c); cs = ((b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])) / lu / lv; ang = math.degrees(math.acos(max(-1, min(1, cs))))
        if ang <= 46: out.append(b); continue
        if ang > 91: ACUTE.append('acute turn (%.0f deg) at (%.2f, %.2f)' % (ang, *b)); out.append(b); continue
        k = min(cmax, .45 * lu, .45 * lv); out += [(round(b[0] + (a[0] - b[0]) / lu * k, 4), round(b[1] + (a[1] - b[1]) / lu * k, 4)), (round(b[0] + (c[0] - b[0]) / lv * k, 4), round(b[1] + (c[1] - b[1]) / lv * k, 4))]
    return out + pts[-1:]


class Block:
    def __init__(self, name=''): self.name, self.items = name, []

    def T(self, net, layer, w, pts, chamfer=True):
        """track; turns above 45 degrees are chamfered (chamfer=<mm> for a smaller cut near pads, False for none)"""
        q = [tuple(map(float, p)) for p in pts]; n = len(ACUTE); q = globals()['chamfer'](q, 1.0 if chamfer is True else float(chamfer)) if chamfer else q; ACUTE[n:] = ['%s %s: %s' % (net, layer, m) for m in ACUTE[n:]]
        self.items += [('T', net, board().ids[layer], float(w), a, b) for a, b in zip(q, q[1:])]

    def V(self, net, x, y, kind='sig'):
        h, d = board().rules['via'][kind] if isinstance(kind, str) else kind; self.items.append(('V', net, 0, d, (float(x), float(y)), h))

    def vgrid(self, net, x0, y0, nx, ny, pitch, kind='pwr'):
        for i in range(nx):
            for j in range(ny): self.V(net, x0 + i * pitch, y0 + j * pitch, kind)

    def F(self, net, layer, poly):
        """solid copper polygon; it does NOT keep away from other nets by itself"""
        self.items.append(('F', net, board().ids[layer], 0, [tuple(map(float, p)) for p in poly], None))

    def Pour(self, net, layer, poly, prio=5, name=None):
        """copper area that clears other nets by itself; lower prio is filled first"""
        self.items.append(('P', net, board().ids[layer], prio, [tuple(map(float, p)) for p in poly], name or '%s_%s' % (net, layer)))

    def Mask(self, layer, poly):
        """opening in the solder mask over copper of ONE net: for shielding tape, a gasket, a heat pad, more solder on a high-current area"""
        self.items.append(('M', '', board().ids[layer], 0, [tuple(map(float, p)) for p in poly], None))

    def TP(self, net, x, y, d=1.0, layer=None):
        self.items.append(('D', net, board().ids[layer] if layer else 2, float(d), (float(x), float(y)), None))


def block(n):
    try: b = importlib.import_module(n).build()
    except KeyError as e:
        if str(e).strip("'") in ('L%d' % i for i in range(1, 33)): sys.exit('routes/%s.py draws on layer %s, but this board has %s (build/board.json). Change "layers" in setup.json and run `epcb.py setup`, or change the route' % (n, e, ', '.join(board().names[i] for i in board().layer_ids)))
        raise
    b.name = n; return b


def load_blocks():
    d = pcblib.path('routes', 'ORDER'); sys.path.insert(0, os.path.dirname(d)); out = []
    if not os.path.exists(d): sys.exit('no routes/ORDER (use --board to check the copper that is on the board)')
    for n in [l.strip() for l in open(d, encoding='utf-8') if l.strip() and l[0] != '#']: out.append(block(n))
    if ACUTE: sys.exit('\n'.join(ACUTE))
    return out


def shape(it):
    k = it[0]
    if k == 'T': return LineString([it[4], it[5]]).buffer(it[3] / 2, 8) if it[4] != it[5] else Point(it[4]).buffer(it[3] / 2, 8)
    if k in 'VD': return Point(it[4]).buffer(it[3] / 2, 16)
    return it[4] if hasattr(it[4], 'geom_type') else Polygon(it[4]).buffer(0)


def say(it, B):
    if it[0] == 'T': return 'track %s %s w%.2f (%.2f,%.2f)-(%.2f,%.2f)' % (it[1], B.names[it[2]], it[3], *it[4], *it[5])
    if it[0] in 'VD': return '%s %s (%.2f,%.2f)' % ('via' if it[0] == 'V' else 'test pad', it[1], *it[4])
    c = shape(it).bounds; return '%s %s %s in (%.1f,%.1f)-(%.1f,%.1f)' % ('fill' if it[0] == 'F' else 'pour', it[1], B.names[it[2]], *c)


class Copper:
    """every piece of copper per layer: (net, shape, kind, text, block). Pours are cut back from foreign copper like EasyEDA does."""
    def __init__(self, items, B):
        self.B, self.L, self.vias, self.items = B, {l: [] for l in B.layer_ids}, [], [i for i in items if i[1][0] != 'M']; self.masks = [i for i in items if i[1][0] == 'M']; items = self.items; R = B.rules
        for ref, num, net, L, g, row in B.pads:
            for l in B.layers_of(L): self.L[l].append((net, g, 'pad', '%s.%s' % (ref, num) if ref else 'pad ' + num, ref))
        pours = []
        for bn, it in items:
            if it[0] == 'P': pours.append((bn, it)); continue
            g = shape(it)
            for l in (B.layer_ids if it[0] == 'V' else [it[2]]): self.L[l].append((it[1], g, {'T': 'track', 'V': 'via', 'F': 'fill', 'D': 'pad'}[it[0]], say(it, B), bn))
            if it[0] == 'V': self.vias.append((it[1], *it[4], it[5] / 2, say(it, B), bn))
        inner = B.outline.buffer(-R['pour_edge']).difference(B.cuts.buffer(R['cut'])); nopour = lambda l: unary_union([g for L, g, no, nm in B.regions if 7 in no and l in B.layers_of(L)])
        for bn, it in sorted(pours, key=lambda t: t[1][3]):
            l, net, g = it[2], it[1], shape(it).intersection(inner).difference(nopour(it[2])); f = [s for s in self.L[l] if s[0] != net]
            if f: t = STRtree([s[1] for s in f]); g = g.difference(unary_union([f[i][1].buffer(R['pour_clearance'], 4) for i in t.query(g.buffer(.5))]))
            own = [s[1] for s in self.L[l] if s[0] == net]; t = STRtree(own) if own else None
            for q in getattr(g.buffer(-.05).buffer(.05, 4), 'geoms', [g.buffer(-.05).buffer(.05, 4)]):      # islands without a pad or via are dropped by EasyEDA
                if t is not None and not q.is_empty and len(t.query(q, 'intersects')): self.L[l].append((net, q, 'pour', say(it, B), bn))

    def sizes(self, scope):
        """track widths and vias against the net classes of setup.json, as EasyEDA's DRC does"""
        f = os.path.join(pcblib.root(), 'setup.json'); out = []
        if not os.path.exists(f): return out
        for name, k in json.load(open(f, encoding='utf-8')).get('classes', {}).items():
            w, v = k.get('width'), k.get('via')
            for bn, it in self.items:
                if it[1] not in k['nets'] or (scope and bn not in scope): continue
                if it[0] == 'T' and w and not w[0] - .004 < it[3] < w[-1] + .004: out.append('width %.2f, class %s wants %.2f to %.2f: %s' % (it[3], name, w[0], w[-1], say(it, self.B)))
                if it[0] == 'V' and v and (it[5] < v[0] - .004 or it[3] < v[1] - .004): out.append('via %.2f/%.2f, class %s wants at least %.2f/%.2f: %s' % (it[5], it[3], name, v[0], v[1], say(it, self.B)))
        return out

    def spacing(self, scope):
        B, R, out = self.B, self.B.rules, []; pairs = {frozenset(p[1:]) for p in B.d.get('pairs', [])}; done = set()
        for l, S in self.L.items():
            S = [s for s in S if s[2] != 'pour']      # pours keep their own distance
            big = max([R['clearance'], R['track_track']] + [max(r.get('track', 0), r.get('other', 0)) for r in R['net_rules']]); t = STRtree([s[1] for s in S])
            for i, (net, g, k, txt, bn) in enumerate(S):
                if k == 'pad' and not bn == '' and txt.count('.') and scope: continue
                for j in t.query(g, 'dwithin', big):
                    n2, g2, k2, t2, b2 = S[j]
                    if j == i or (net == n2 and net) or (k == k2 == 'pad' and (bn == b2 or not (net and n2))) or (scope and bn not in scope): continue
                    key = frozenset((txt, t2))
                    if key in done: continue
                    need = pcblib.spacing(R, net, n2, k == k2 == 'track', pairs); d = g.distance(g2)
                    if d < need - 0.004: done.add(key); c = g.buffer(need).intersection(g2.buffer(need)).centroid; out.append('gap %.3f < %.3f on %s: %s | %s at (%.2f,%.2f)' % (d, need, B.names[l], txt, t2, c.x, c.y))
            rim = B.outline.exterior if B.outline.geom_type == 'Polygon' else B.outline.boundary
            for net, g, k, txt, bn in S:
                if k == 'pad' or (scope and bn not in scope) or (k == 'via' and l != B.layer_ids[0]): continue
                if g.distance(rim) < R['edge'] - .004 or not B.outline.contains(g): out.append('%.2f from the board edge: %s' % (g.distance(rim), txt))
                if not B.cuts.is_empty and g.distance(B.cuts) < R['cut'] - .004: out.append('%.2f from a slot or unplated hole: %s' % (g.distance(B.cuts), txt))
        for bn, it in self.items:
            if it[0] == 'P' or (scope and bn not in scope): continue
            for L, g, no, nm in B.regions:
                if (6 if it[0] == 'F' else 5) in no and (it[0] in 'VD' or it[2] in B.layers_of(L)) and shape(it).intersection(g).area > 1e-4: out.append('inside keep-out %s: %s' % (nm or L, say(it, B)))
        for bn, it in self.masks:
            g = shape(it); under = {s[0] or 'copper without a net' for s in self.L[it[2]] if s[1].intersection(g).area > 1e-3}
            if len(under) != 1: out.append('mask opening on %s in (%.1f,%.1f)-(%.1f,%.1f) shows %s, it must lie over one net' % (B.names[it[2]], *g.bounds, ' and '.join(sorted(under)) or 'no copper'))
        H = [(x, y, r, 'hole ' + w, None) for x, y, r, pl, n, w in B.holes] + [(v[1], v[2], v[3], v[4], v[5]) for v in self.vias]; t = STRtree([Point(h[0], h[1]) for h in H])
        for i, h in enumerate(H):
            for j in t.query(Point(h[0], h[1]), 'dwithin', 2 + h[2]) if h[4] is not None else []:
                o = H[j]; d = math.dist(h[:2], o[:2]) - h[2] - o[2]
                if (j < i or o[4] is None) and d < R['hole_hole'] - .004 and not (scope and h[4] not in scope and o[4] not in scope): out.append('hole to hole %.2f: %s | %s' % (d, h[3], o[3]))
        return out

    def groups(self, net, w=0):
        """pads of a net, grouped by the copper that joins them; with w only copper at least w wide counts"""
        B = self.B; comps, par = [], []
        for l, S in self.L.items():
            own = [s[1] for s in S if s[0] == net]
            if not own: continue
            u = unary_union(own); u = u.buffer(-(w / 2 - .002), 4) if w else u.buffer(.001, 2)
            comps += [(l, q) for q in getattr(u, 'geoms', [u]) if not q.is_empty]
        par = list(range(len(comps))); f = lambda i: i if par[i] == i else f(par[i]); T = {}
        for l in self.L: idx = [i for i, c in enumerate(comps) if c[0] == l]; T[l] = (idx, STRtree([comps[i][1] for i in idx])) if idx else ([], None)

        def hit(l, g):
            idx, t = T[l]
            if not idx: return None
            c = [idx[k] for k in t.query(g, 'intersects')]; return max(c, key=lambda i: comps[i][1].intersection(g).area) if len(c) > 1 else c[0] if c else None

        def join(ls, g):
            h = [i for i in (hit(l, g) for l in ls) if i is not None]
            for i in h[1:]: par[f(i)] = f(h[0])
            return h[0] if h else None
        for v in self.vias:
            if v[0] == net: join(B.layer_ids, Point(v[1], v[2]).buffer(v[3] + .05))
        test = [('', 'test pad (%.2f,%.2f)' % it[4], net, it[2], shape(it), [0, 0, 0, 0, *it[4]]) for bn, it in self.items if it[0] == 'D' and it[1] == net]
        P_ = [(p, join(B.layers_of(p[3]), p[4])) for p in B.pads + test if p[2] == net]; G = defaultdict(list)
        for p, i in P_: G[f(i) if i is not None else ('none', p[0], p[1])].append(('%s.%s' % (p[0], p[1]) if p[0] else p[1], p[5][4], p[5][5]))
        return sorted(G.values(), key=len, reverse=True), [q for i, (l, q) in enumerate(comps)], f

    def skew(self):
        """length difference of each differential pair over all its tracks"""
        out = []
        for name, p, n in self.B.d.get('pairs', []):
            a, b = [sum(math.dist(it[4], it[5]) for bn, it in self.items if it[0] == 'T' and it[1] == q) for q in (p, n)]
            if a and b: out.append((name, a, b, abs(a - b) <= self.B.rules['pair_skew'] + .001))
        return out

    def nets(self): return sorted({p[2] for p in self.B.pads if p[2]})

    def slanted(self):
        """tracks and straight edges of copper areas that are not at a multiple of 45 degrees. The chamfer of a short jog is left alone"""
        out = []
        def look(kind, net, l, a, c, low):
            d = math.dist(a, c); g = math.degrees(math.atan2(c[1] - a[1], c[0] - a[0])) % 45; g = min(g, 45 - g)
            if d > low and d * math.sin(math.radians(g)) > .05: out.append('%.0f degrees off the 45-degree grid: %s %s %s (%.2f,%.2f)-(%.2f,%.2f)' % (g, kind, net, self.B.names.get(l, l), *a, *c))
        for bn, it in self.items:
            if it[0] == 'T': look('track', it[1], it[2], it[4], it[5], .1)
            elif it[0] in ('P', 'F') and hasattr(it[4], 'exterior'):
                q = list(it[4].exterior.coords)
                for i, (a, c) in enumerate(zip(q, q[1:])):
                    if math.dist(a, c) > .8: look('area', it[1], it[2], a, c, .8)
        return out

    def corners(self):
        """track joints sharper than 90 degrees, and plain 90-degree corners away from pads and vias"""
        ends = defaultdict(list); out = []
        for bn, it in self.items:
            if it[0] == 'T' and math.dist(it[4], it[5]) > .02: [ends[(it[1], it[2], round(a[0], 2), round(a[1], 2))].append(math.atan2(b[1] - a[1], b[0] - a[0])) for a, b in ((it[4], it[5]), (it[5], it[4]))]
        solid = {l: STRtree([s[1] for s in S if s[2] != 'track'] or [Point(-99, -99)]) for l, S in self.L.items()}
        for (net, l, x, y), a in ends.items():
            if len(a) == 2 and not len(solid[l].query(Point(x, y), 'intersects')):
                d = abs(math.degrees(a[0] - a[1])) % 360; d = min(d, 360 - d)
                if 5 < d < 100: out.append('%.0f-degree corner: %s %s (%.2f,%.2f)' % (d, net, self.B.names[l], x, y))
        return out


COL = ['#e03030', '#d9a400', '#2a9d3a', '#2f6fe0', '#a040c0', '#20a0a0', '#c06020', '#7080a0']


def render(cu, out, reg, layers, hi=None):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; import numpy as np
    from matplotlib.path import Path; from matplotlib.patches import PathPatch
    B = cu.B; x0, y0, x1, y1 = reg; W = 15; fig, ax = plt.subplots(figsize=(W, W * (y1 - y0) / (x1 - x0))); ax.set_facecolor('#111'); view = Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]).buffer(1); names = B.names

    def put(g, z, **k):
        for q in getattr(g, 'geoms', [g]):
            if q.is_empty or q.geom_type != 'Polygon' or not q.intersects(view): continue
            V, C = [], []
            for r in [q.exterior, *q.interiors]: c = list(r.coords); V += c; C += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
            ax.add_patch(PathPatch(Path(V, C), zorder=z, **k))
    put(B.outline, 0, fc='#1e2a1e', ec='#aaa', lw=.8); put(B.cuts, 8, fc='#000', ec='#888', lw=.4); order = [n for n in names.values() if n in layers]; order.sort(key=lambda n: (n == layers[-1], n))
    for z, n in enumerate(order):
        c = COL[int(n[1:]) - 1] if len(names) != 4 or int(n[1:]) < 5 else '#888'
        for net, g, k, txt, bn in cu.L[B.ids[n]]:
            if k != 'pad' and k != 'via': put(g, 1 + z + {'pour': 0, 'fill': .2, 'track': .4}[k], fc=c, ec='none', alpha={'pour': .4, 'fill': .6, 'track': .9}[k] * (1 if hi in (None, bn) else .35))
    small = x1 - x0 <= 45; seen = {}
    for ref, num, net, L, g, p in B.pads:
        if not g.intersects(view): continue
        put(g, 10, fc='#c8c8c8' if L == 12 else '#9fb8e8' if L == 2 else '#f0b0a0', ec='#fff', lw=.3, alpha=.75); b = g.bounds
        if small: ax.text(p[4], p[5], '%s\n%s' % (num, (net or '-')[:10]), fontsize=3.2 if x1 - x0 > 20 else 5, ha='center', va='center', zorder=14, clip_on=True)
        s = seen.setdefault(ref or num, [99999, 99999]); s[0] = min(s[0], b[0]); s[1] = min(s[1], b[1])
    for r, (x, y) in seen.items(): ax.text(x, y - .12, r, fontsize=6 if small else 4.5, color='#ff0', zorder=15, clip_on=True)
    for net, x, y, r, txt, bn in cu.vias:
        if view.contains(Point(x, y)): put(Point(x, y).buffer(r * 2), 11, fc='#2c2' if net == B.rules['plane_net'] else '#ddd', ec='k', lw=.2); put(Point(x, y).buffer(r), 12, fc='#000')
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect('equal'); st = 1 if small else 5
    ax.set_xticks(np.arange(math.ceil(x0), x1 + .01, st)); ax.set_yticks(np.arange(math.ceil(y0), y1 + .01, st)); ax.tick_params(labelsize=5); ax.grid(color='#555', lw=.3, alpha=.6); ax.set_title(', '.join('%s %s' % (n, 'on top' if n == order[-1] else 'below') for n in order), fontsize=8)
    fig.savefig(out, dpi=170, bbox_inches='tight'); plt.close(fig)


def spot(cu, B, a):
    """where is room? Only a list to choose from: which place is right depends on what the part does"""
    side = 2 if 'bottom' in a else 1; tall = 0; free = None
    if 'tall' in a: import fit3d; k = a.index('tall'); tall = float(a[k + 1]); a = a[:k] + a[k + 2:]; free = fit3d.rooms() or sys.exit('height unknown: `fit3d.py room` first')
    w, h, x, y, *r = [float(v) for v in a if v not in ('top', 'bottom')]; r = r[0] if r else 8; R = B.rules; m = R['clearance']; near = Point(x, y).buffer(r + max(w, h)); from shapely.geometry import box
    no = [box(c[5], c[6], c[7], c[8]).buffer(.1) for c in B.d['comp'] if c[1] == side and c[5] is not None] + [g.buffer(m) for net, g, k, *_ in cu.L[side] if k != 'pour'] + [Point(q[0], q[1]).buffer(q[2] + .3) for q in B.holes] + [g for L, g, t, _ in B.regions if (2 in t or 5 in t) and side in B.layers_of(L)] + [B.cuts.buffer(R['cut'])]; no = unary_union([g for g in no if g.intersects(near)]); inside = B.outline.buffer(-R['edge']); found = []; n = int(r / .25)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            for turned in ((0, 1) if w != h else (0,)):
                p, q = x + i * .25, y + j * .25; u, v = (h, w) if turned else (w, h); g = box(p - u / 2, q - v / 2, p + u / 2, q + v / 2); d = math.dist((p, q), (x, y))
                if d <= r and inside.contains(g) and not g.intersects(no) and (free is None or fit3d.room_at('bottom' if side == 2 else 'top', *g.bounds, free) >= tall): found.append((d, p, q, turned))
    out = []
    for f in sorted(found):
        if all(math.dist(f[1:3], o[1:3]) > max(1., min(w, h)) for o in out): out.append(f)
    for d, p, q, turned in out[:10]: print('(%.2f, %.2f)%s  %.1f mm away' % (p, q, ' turned by 90' if turned else '', d))
    print('%d places; copper of any net counts as taken, pours give way. Look at the place in a picture before you use it' % len(out[:10]) if out else 'no room for %.1f x %.1f mm%s within %.1f mm: move the neighbours' % (w, h, ' and %.1f mm height' % tall if tall else '', r)); return not out


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    real = '--board' in a; a = [x for x in a if x != '--board']; B = board()
    if a[0] == 'parts':
        C = [c for c in B.d['comp'] if c[5] is not None]; n = 0; G = defaultdict(list); [G[q[0]].append(q[4]) for q in B.pads]
        for c in sorted(C, key=lambda c: -(c[7] - c[5]) * (c[8] - c[6])):
            if c[0] in a[1:] or len(a) == 1: print('%-6s %-6s %5.1f x %-5.1f mm  x %.1f..%.1f  y %.1f..%.1f  %s' % (c[0], 'bottom' if c[1] == 2 else 'top', c[7] - c[5], c[8] - c[6], c[5], c[7], c[6], c[8], c[11]))
        for i, c in enumerate(C):
            for e in C[i + 1:]:
                w, h = min(c[7], e[7]) - max(c[5], e[5]), min(c[8], e[8]) - max(c[6], e[6])
                if c[1] == e[1] and w > .05 and h > .05 and (len(a) == 1 or c[0] in a or e[0] in a): n += 1; g = min((u.distance(v) for u in G[c[0]] for v in G[e[0]]), default=9); print('OVERLAP %s / %s: %.2f x %.2f mm at (%.1f, %.1f), nearest pads %.2f mm apart%s' % (c[0], e[0], w, h, max(c[5], e[5]) + w / 2, max(c[6], e[6]) + h / 2, g, '   TOO CLOSE' if g < .2 else ''))
        print('%d parts, %d overlapping outlines (the box round pads and silkscreen; an L-shaped part may have a free corner, so look)' % (len(C), n)); return n > 0
    if not real and a[0] in ('img', 'check') and not os.path.exists(os.path.join(pcblib.root(), 'routes', 'ORDER')): real = True; print('nothing routed yet: this is the live board')
    blocks = [] if real else load_blocks()
    if not real and os.path.exists(pcblib.path('build', 'pushed.json')):                    # test pads of an earlier push are drawn from routes/, or a moved one counts twice
        old = json.load(open(pcblib.path('build', 'pushed.json'))).get('pad', []); B.pads = [p for p in B.pads if p[0] or not any(p[3] == o[1] and math.dist(p[5][4:6], o[2:4]) < .02 for o in old)]
    items = [('board', i) for i in B.copper()] if real else [(b.name, i) for b in blocks for i in b.items]; cu = Copper(items, B); cmd, a = a[0], a[1:]
    if cmd == 'check':
        bad = cu.spacing(set(a)) + cu.sizes(set(a)); scope = {i[1] for bn, i in items if bn in a} if a else set(cu.nets()); op = 0
        for n in sorted(scope):
            g = cu.groups(n)[0]
            if len(g) > 1: op += 1; print('OPEN %s: %s' % (n, ' | '.join(' '.join(t[0] for t in q[:6]) + (' +%d' % (len(q) - 6) if len(q) > 6 else '') for q in g[:8])))
        c = cu.corners() if real else []; sl = cu.slanted()
        for name, x, y, ok in cu.skew():
            if not ok: bad.append('pair %s: %.2f against %.2f mm, %.2f apart (limit %.2f)' % (name, x, y, abs(x - y), B.rules['pair_skew']))
        print('\n'.join(bad + c[:20] + ['look: ' + s for s in sl[:12]]) or 'spacing and pairs OK'); print('%d errors, %d nets checked, %d open%s%s' % (len(bad), len(scope), op, ', %d sharp corners' % len(c) if real else '', ', %d lines off 45 degrees' % len(sl) if sl else '')); return bool(bad or op)
    if cmd == 'neck':
        w = float(a.pop(0)) if a and a[0].replace('.', '').isdigit() else B.rules['neck']; n = 0
        for net in a or cu.nets():
            g0, g1 = cu.groups(net)[0], cu.groups(net, w)[0]
            if len(g1) > len(g0): n += 1; print('NECK < %.2f mm in %s: ' % (w, net) + ' | '.join(' '.join('%s(%.1f,%.1f)' % t for t in q[:4]) for q in g1[1:7]) + ' cut off from ' + g1[0][0][0])
        print('nets with a neck below %.2f mm: %d' % (w, n)); return n > 0
    if cmd == 'img': layers = a[5].split(',') if len(a) > 5 else [B.names[1], B.names[2]]; render(cu, a[0], tuple(map(float, a[1:5])), layers, a[6] if len(a) > 6 else None); return print(a[0])
    if cmd == 'spot': return spot(cu, B, a)
    if cmd == 'stitch':
        net, pitch = B.rules['plane_net'], float(a[0]) if a else 4.0; h, d = B.rules['via']['sig']; R = B.rules
        no = unary_union([s[1].buffer(d / 2 + max(R['clearance'], .2)) for S in cu.L.values() for s in S if s[0] != net and s[2] != 'pour'] + [s[1].buffer(d / 2 + .1) for S in cu.L.values() for s in S if s[2] == 'pad'] + [g.buffer(d / 2) for _, g, types, _ in B.regions if 5 in types or 7 in types] + [Point(x, y).buffer(r + h / 2 + R['hole_hole']) for x, y, r, *_ in B.holes] + [Point(v[1], v[2]).buffer(v[3] + h / 2 + R['hole_hole']) for v in cu.vias] + [B.cuts.buffer(R['cut'] + d / 2)])
        ok = B.outline.buffer(-R['edge'] - d / 2 - .2).difference(no); have = [Point(v[1], v[2]) for v in cu.vias if v[0] == net]; x0, y0, x1, y1 = B.outline.bounds; n = 0; y = y0 + pitch / 2
        while y < y1:
            x = x0 + pitch / 2
            while x < x1:
                q = Point(x, y); near = ok.intersection(q.buffer(pitch / 3))
                if not near.is_empty:
                    from shapely.ops import nearest_points
                    s = q if near.contains(q) else nearest_points(near.buffer(-.02) if not near.buffer(-.02).is_empty else near, q)[0]
                    if all(s.distance(v) > pitch * .7 for v in have): have.append(s); n += 1; print("    b.V('%s', %.2f, %.2f)" % (net, s.x, s.y))
                x += pitch
            y += pitch
        return print('# %d spots; check that each one joins a %s area on the outer layers' % (n, net))
    sys.exit('unknown command ' + cmd)


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
