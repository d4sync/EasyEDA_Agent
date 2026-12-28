"""Placement drafts: move parts, draw trial copper by hand, look at it, check it and merge blocks, all without EasyEDA. Nothing in here chooses a place or a path.

  draft.py start NAME [FROM]                 new draft from the board as it is now (or from another draft)
  draft.py tiles NAME [MM]                   clean pictures of the whole draft, one per MM x MM (18), left = top copper, right = bottom copper seen through the board: made for LOOKING
  draft.py look NAME out.png x0 y0 x1 y1     the same for one place
  draft.py view3d NAME out.png x0 y0 x1 y1 [TILT] [TURN]      the real bodies (build/3d, from `epcb.py step`) put where the draft wants them; TILT 0 = straight down, 45 = from the front edge
  draft.py check NAME                        what a picture cannot prove: overlaps, tight parts, edge, wrong nets touching, corners, open nets, plane pads without a via,
                                             via holes that swallow solder, copper round fiducials, rows of vias that cut the planes
  draft.py merge OUT BLOCK ...               one draft from the blocks of drafts/blocks.json, says which block moved a foreign part
  draft.py loops NAME [LOOP ...]             current loops of loops.json on the draft's copper (return_path.py)

NAME is a folder in drafts/, "." is the live board (last `epcb.py dump`). A draft holds
  placement.json  [["U1", x, y, rotation, "top"], ...]                          parts that are missing stay where the board has them; the final one goes to `epcb.py place`
  copper.json     {"items": [["track", net, "L1", width, [[x, y], ...]], ["via", net, x, y, hole, diameter], ["area", net, "L4", [[x, y], ...]]]}
drafts/blocks.json   {"POWER": ["U1", "L1", "C1"], ...}      drafts/shared.json   copper that several blocks use, same form as copper.json: blocks see it, nobody owns it
drafts/heights.json  {"U1": 1.2}   optional, tall parts get a darker body"""
import json, math, os, re, sys, zlib
from collections import defaultdict
from shapely import STRtree, affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib

FID = re.compile(r'^(FID|FM)\d*', re.I)
FREE = re.compile(r'^(J|CN|FPC|USB|SW|H|MH|TP|FID|FM)\d', re.I)         # parts that may hang over the edge or carry no spacing rule of their own


def load(*p, default=None):
    f = pcblib.path('drafts', *p); return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else default


def save(v, *p):
    f = pcblib.path('drafts', *p); os.makedirs(os.path.dirname(f), exist_ok=True); rows = v if isinstance(v, list) else v['items']; body = ',\n '.join(json.dumps(r, ensure_ascii=False) for r in rows)
    open(f, 'w', encoding='utf-8').write('[' + body + ']' if isinstance(v, list) else '{"items": [' + body + ']}')


def known(name):
    if name != '.' and not os.path.isdir(pcblib.path('drafts', name)): sys.exit('there is no draft "%s" in drafts/. `draft.py start %s` makes one' % (name, name))
    return name


class Draft:
    """parts: ref -> (x, y, rotation, layer id, body). pads: (ref, number, net, layer names, shape, plated through). copper: (kind, net, layer name or None for a via, shape, item)"""
    def __init__(self, name):
        self.name = known(name); self.B = B = pcblib.Board(); self.plane = B.rules['plane_net']; self.layers = [B.names[i] for i in B.layer_ids]; self.outer = (self.layers[0], self.layers[-1])
        rows = {r[0]: r for r in (load(name, 'placement.json', default=[]) if name != '.' else [])}; self.parts, self.pads, self.copper = {}, [], []; there = {c[0] for c in B.d['comp']}; own = defaultdict(list); cuts = [pcblib.eda_poly(f[3]) for f in B.d['fill'] if f[2] == 12]
        for p in B.pads: own[p[0]].append(p)
        for r in sorted(set(rows) - there): print('note: %s is in the draft but not on the board' % r)
        for c in B.d['comp']:
            r = rows.get(c[0]) or [c[0], c[2], c[3], c[4]]
            if len(r) > 4 and (r[4] == 'bottom') != (c[1] == 2): sys.exit('%s changes the side of the board: do that in EasyEDA first, then `epcb.py dump`' % c[0])
            put = lambda g, c=c, r=r: affinity.translate(affinity.rotate(affinity.translate(g, -c[2], -c[3]), c[4] - r[3], origin=(0, 0)), r[1], r[2])
            P = own.pop(c[0], []); body = box(*c[5:9]) if c[5] is not None else unary_union([p[4] for p in P]).envelope
            self.parts[c[0]] = (r[1], r[2], r[3], c[1], put(body))
            self.pads += [(p[0], p[1], p[2], [B.names[i] for i in B.layers_of(p[3])], put(p[4]), p[3] == 12) for p in P]
            cuts += [put(q) for q in pcblib.footprint_cuts({**B.d, 'comp': [c]}) + [Point(h[0], h[1]).buffer(h[2]) for h in B.holes if not h[3] and h[5].startswith(c[0] + '.')]]          # pegs and openings travel with their part
        self.pads += [(p[0], p[1], p[2], [B.names[i] for i in B.layers_of(p[3])], p[4], p[3] == 12) for L in own.values() for p in L]
        cuts += [Point(h[0], h[1]).buffer(h[2]) for h in B.holes if not h[3] and h[5].split('.')[0] not in there]; self.cuts = unary_union(cuts)
        if name == '.':
            for k, net, L, w, a, b in B.copper():
                if k == 'T': self.copper.append(('track', net, B.names[L], LineString([a, b]).buffer(w / 2), ['track', net, B.names[L], w, [list(a), list(b)]]))
                elif k == 'V': self.copper.append(('via', net, None, Point(a).buffer(w / 2), ['via', net, a[0], a[1], b, w]))
                elif L in B.names: self.copper.append(('pour' if k == 'P' else 'area', net, B.names[L], a, None))
        else:
            seen = set()
            for q in (load('shared.json', default={'items': []})['items'] + load(name, 'copper.json', default={'items': []})['items']):
                if json.dumps(q) in seen: continue
                seen.add(json.dumps(q))
                if q[0] == 'track': self.copper.append(('track', q[1], q[2], LineString(q[4]).buffer(q[3] / 2), q))
                elif q[0] == 'via': self.copper.append(('via', q[1], None, Point(q[2:4]).buffer(q[5] / 2), q))
                elif q[0] == 'area': self.copper.append(('area', q[1], q[2], Polygon(q[3]).buffer(0), q))
                else: sys.exit('copper.json: "%s" is not track, via or area' % q[0])
                if q[0] != 'via' and q[2] not in self.layers: sys.exit('copper.json: %s has no layer %s' % (q[1], q[2]))
        self.nets = {p[2] for p in self.pads if p[2]}
        for n in sorted({q[1] for q in self.copper} - self.nets): print('note: copper on net %s, which no pad has' % n)


# ---------------------------------------------------------------- pictures to look at
def colour(net, plane): h = zlib.crc32(net.encode()); return (165, 165, 160) if net == plane else tuple(80 + (h >> k & 127) for k in (0, 8, 16))


def look(D, out, reg, wide=980, high=1150):
    """bodies, real pad shapes and copper, the two outer layers side by side. Names only on parts and on big areas: a crowded picture is not looked at."""
    from PIL import Image, ImageDraw, ImageFont
    x0, y0, x1, y1 = reg; s = min(wide / (x1 - x0), high / (y1 - y0), 64); W, H = round((x1 - x0) * s), round((y1 - y0) * s); view = box(*reg); tall = load('heights.json', default={}); sheet = Image.new('RGB', (2 * W + 12, H), 'white')
    P = lambda c: [((x - x0) * s, (y - y0) * s) for x, y in c]; font = lambda n: ImageFont.load_default(n)

    def fill(im, g, c, line=None):
        for q in getattr(g, 'geoms', [g]):
            if q.geom_type != 'Polygon' or q.is_empty or not q.intersects(view): continue
            if q.interiors:
                m = Image.new('L', im.size, 0); e = ImageDraw.Draw(m); e.polygon(P(q.exterior.coords), fill=c[3] if len(c) > 3 else 255); [e.polygon(P(i.coords), fill=0) for i in q.interiors]; im.paste(Image.new('RGB', im.size, c[:3]), (0, 0), m)
            else: ImageDraw.Draw(im, 'RGBA').polygon(P(q.exterior.coords), fill=c, outline=line)
    for side, l in enumerate(D.outer):
        im = Image.new('RGB', (W, H), (200, 205, 215)); names = []; fill(im, D.B.outline, (246, 246, 240))
        for k, net, L, g, q in D.copper:
            if L != l or k == 'track' or not g.intersects(view): continue
            fill(im, g, colour(net, D.plane) + ((60,) if k == 'pour' else (150,)))
            c = g.intersection(view)
            if c.area > 3 and k != 'pour': names.append((net, c.representative_point()))
        for k, net, L, g, q in D.copper:
            if k == 'track' and L == l: fill(im, g, colour(net, D.plane) + (255,))
        fill(im, D.cuts, (25, 25, 25))
        for r, n, net, L, g, through in D.pads: fill(im, g, ((70, 70, 70, 255) if net == D.plane else (196, 70, 60, 255)) if l in L else (0, 0, 0, 18))
        for k, net, L, g, q in D.copper:
            if k == 'via' and g.intersects(view): fill(im, g, (40, 40, 40) if net == D.plane else (240, 170, 20)); fill(im, Point(q[2:4]).buffer(q[4] / 2), (255, 255, 255))
        for r, (x, y, a, lay, g) in D.parts.items():
            if not g.intersects(view): continue
            here = (lay == 1) == (side == 0); fill(im, g, (40, 90, 170, int(20 + 17 * min(4, tall.get(r, 1.5)))) if here else (0, 0, 0, 0), (0, 60, 150, 255) if here else (0, 0, 0, 60))
            if not here: continue
            b = g.bounds; w, h = (b[2] - b[0]) * s, (b[3] - b[1]) * s; n = int(max(10, min(24, max(w, h) / (len(r) * .62), max(min(w, h) * .9, 11)))); f = font(n); t = Image.new('RGBA', (int(f.getlength(r)) + 8, n + 8)); ImageDraw.Draw(t).text((4, 1), r, font=f, fill=(0, 0, 60), stroke_width=2, stroke_fill=(255, 255, 255, 235))
            t = t.rotate(90, expand=True) if h > w * 1.3 else t; (cx, cy), = P([((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)]); im.paste(t, (int(cx - t.width / 2), int(cy - t.height / 2)), t)
        d = ImageDraw.Draw(im)
        for n, c in names: d.text(P(c.coords)[0], n, font=font(15), fill=(90, 0, 90), anchor='mm', stroke_width=2, stroke_fill='white')
        d.text((6, 4), l, font=font(20), fill=(200, 0, 0)); d.text((6, H - 18), 'x %.1f..%.1f  y %.1f..%.1f' % (x0, x1, y0, y1), font=font(12), fill=(90, 90, 90), stroke_width=2, stroke_fill='white'); sheet.paste(im, (side * (W + 12), 0))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); sheet.save(out); return out


def tiles(D, mm=18.):
    x0, y0, x1, y1 = D.B.outline.bounds; nx, ny = max(1, math.ceil((x1 - x0) / mm)), max(1, math.ceil((y1 - y0) / mm)); w, h = (x1 - x0) / nx, (y1 - y0) / ny; n = 0; out = pcblib.path('build', 'draft', D.name.replace('.', 'live'))
    things = [p[4] for p in D.parts.values()] + [q[3] for q in D.copper if q[0] != 'pour']; tree = STRtree(things) if things else None
    if os.path.isdir(out): [os.remove(os.path.join(out, f)) for f in os.listdir(out) if re.fullmatch(r'tile_\d+_\d+\.png', f)]
    for j in range(ny):
        for i in range(nx):
            b = (x0 + i * w - 1, y0 + j * h - 1, x0 + (i + 1) * w + 1, y0 + (j + 1) * h + 1)
            if tree is not None and len(tree.query(box(*b), predicate='intersects')): n += 1; print(look(D, os.path.join(out, 'tile_%d_%d.png' % (j + 1, i + 1)), b))
    print('%d pictures. Open every one, and write one line per picture into the looking log BEFORE you measure anything: what you see, the ugly things too, and what you change because of it.' % n); return n


def view3d(D, out, reg, tilt=35., turn=0.):
    """top side only. The meshes come from the last STEP export: a part that was moved in EasyEDA since then needs a new one"""
    import numpy as np; from PIL import Image, ImageDraw, ImageFont
    f = pcblib.path('build', '3d', 'board.npz')
    if not os.path.exists(f): sys.exit('no 3D model of the board yet: `epcb.py step`, then `fit3d.py` once (or `step2mesh.py build/3d/board.step build/3d/board.npz`)')
    d = np.load(f, allow_pickle=True); T, off, rgb = d['tri'], d['off'], d['rgb']; home = {c[0]: c[2:5] for c in D.B.d['comp']}; top = float(T[off[0]:off[1]][:, :, 2].max()); x0, y0, x1, y1 = reg; s = min(1500 / (x1 - x0), 1300 / (y1 - y0), 60) * 2; t = math.radians(tilt); W, H = int((x1 - x0) * s), int((y1 - y0) * s)
    spin = lambda x, y, a: (x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a))          # y down, positive = against the clock

    def P(x, y, z): x, y = spin(np.asarray(x, float) - (x0 + x1) / 2, np.asarray(y, float) - (y0 + y1) / 2, math.radians(turn)); return np.stack([(x + (x1 - x0) / 2) * s, (y * math.cos(t) - z * math.sin(t) + (y1 - y0) / 2) * s], -1), z * math.cos(t) + y * math.sin(t)
    im = Image.new('RGB', (W, H), (18, 18, 18)); g = ImageDraw.Draw(im)
    def flat(q, c, z=0.):
        for p in getattr(q, 'geoms', [q]):
            if p.geom_type == 'Polygon' and not p.is_empty: e = np.array(p.exterior.coords); g.polygon([tuple(v) for v in P(e[:, 0], e[:, 1], z)[0]], fill=c)
    flat(D.B.outline, (20, 45, 70), -1.6); flat(D.B.outline, (32, 72, 120)); flat(D.cuts, (18, 18, 18)); [flat(p[4], (200, 150, 70)) for p in D.pads if D.outer[0] in p[3]]; A, C, high, missing = [], [], {}, set(D.parts)
    for i, n in enumerate(d['names']):
        r = re.split('[-=]>', str(n).split('/')[-1])[0]
        if r not in D.parts or r not in home: continue
        missing.discard(r); x, y, a, side, body = D.parts[r]
        if side != 1 or body.distance(box(*reg)) > 14: continue
        q = T[off[i]:off[i + 1]].astype(float); X, Y = spin(q[:, :, 0] - home[r][0], -q[:, :, 1] - home[r][1], math.radians(a - home[r][2])); z = q[:, :, 2] - top; high[r] = max(high.get(r, 0), float(z.max())); A.append(np.stack([X + x, Y + y, z], -1)); C.append(rgb[off[i]:off[i + 1]].astype(float))
    if A:
        A, C = np.concatenate(A), np.concatenate(C); k = A[:, :, 2].max(1) > 0; A, C = A[k], C[k]; p, z = P(A[:, :, 0], A[:, :, 1], A[:, :, 2]); n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; n *= np.where(n[:, 2:3] < 0, -1, 1)
        C = np.clip(C * (.42 + .62 * np.clip(n @ np.array([-.45, -.55, .70]), 0, 1))[:, None] + 8, 0, 255).astype(int); o = np.argsort(z.mean(1)); o = o[((p[:, :, 0].max(1) > 0) & (p[:, :, 0].min(1) < W) & (p[:, :, 1].max(1) > 0) & (p[:, :, 1].min(1) < H))[o]]
        for q, c in zip(p[o].reshape(-1, 6).tolist(), C[o].tolist()): g.polygon(q, fill=tuple(c))
    im = im.resize((W // 2, H // 2), Image.LANCZOS); g = ImageDraw.Draw(im); font = ImageFont.load_default(12)
    for r, (x, y, a, side, body) in D.parts.items():
        if side == 1 and body.intersects(box(*reg)): b = body.bounds; g.text(tuple(P((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, high.get(r, 0))[0] / 2), r, font=font, fill='white', stroke_width=2, stroke_fill='black', anchor='mm')
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); im.save(out); missing = sorted(r for r in missing if D.parts[r][3] == 1 and D.parts[r][4].intersects(box(*reg)))
    if missing: print('without a 3D model, only their pads are drawn: ' + ' '.join(missing))
    return out


# ---------------------------------------------------------------- what a picture cannot prove
def check(D):
    B = D.B; bad = []; hint = []; R = B.rules; pairs = {frozenset(p[1:3]) for p in B.d.get('pairs', []) if len(p) > 2}; at = lambda g: '(%.2f, %.2f)' % g.representative_point().coords[0]
    refs = [r for r in D.parts if not FID.match(r)]; small = lambda g: max(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1]) <= 2.2; solid = {}
    for p in D.pads: solid.setdefault(p[0], []).append(p[4])
    G = [D.parts[r][4] for r in refs]; T = STRtree(G) if G else None
    for i, r in enumerate(refs):
        a = D.parts[r]
        for j in T.query(a[4].buffer(.6)):
            if j <= i or D.parts[refs[j]][3] != a[3]: continue
            e = refs[j]; g = min((u.distance(v) for u in solid.get(r, []) for v in solid.get(e, [])), default=9); o = a[4].intersection(G[j]); q = o.bounds if not o.is_empty else (0, 0, 0, 0); need = .2 if small(a[4]) and small(G[j]) else .3
            if g < .15: bad.append('PADS of %s and %s are %.2f mm apart' % (r, e, g))
            elif min(q[2] - q[0], q[3] - q[1]) > .4: hint.append('outlines of %s and %s overlap by %.2f x %.2f mm, look at %s' % (r, e, q[2] - q[0], q[3] - q[1], at(o)))
            elif g < need: hint.append('%s and %s: pads only %.2f mm apart (%.2f is comfortable)' % (r, e, g, need))
        for p in solid.get(r, []):
            if not FREE.match(r) and (not B.outline.contains(p) or B.outline.exterior.distance(p) < .3 or D.cuts.distance(p) < .3): bad.append('%s: a pad is less than 0.3 mm from the edge or an opening, at %s' % (r, at(p))); break
    I = [(k, net, [L] if L else D.layers, g, '%s %s' % (k, net), q) for k, net, L, g, q in D.copper if k != 'pour'] + [('pad', n, L, g, '%s.%s' % (r, num), None) for r, num, n, L, g, t in D.pads]; S = [q[3] for q in I]; T = STRtree(S) if S else None
    for i, a in enumerate(I):                                       # different nets that touch
        if a[0] != 'pad' and a[0] != 'via' and a[3].distance(B.outline.exterior) < .2 or a[0] != 'pad' and a[3].distance(D.cuts) < .2: bad.append('%s is less than 0.2 mm from the edge or an opening, at %s' % (a[4], at(a[3])))
        for j in T.query(a[3].buffer(.6)):
            b = I[j]
            if j <= i or a[1] == b[1] or (a[0] == b[0] == 'pad') or not set(a[2]) & set(b[2]): continue
            need = pcblib.spacing(R, a[1] or '', b[1] or '', a[0] == b[0] == 'track', pairs) if R.get('net_rules') is not None else R['clearance']; g = a[3].distance(b[3])
            if g < min(need, R['clearance']) - .002: bad.append('%s and %s: %.2f mm apart, %.2f needed, at %s' % (a[4], b[4], g, R['clearance'], at(a[3].buffer(.3).intersection(b[3].buffer(.3)))))
    for k, net, L, g, q in D.copper:
        if k == 'track' and D.name != '.':
            for a, b in zip(q[4], q[4][1:]):
                t = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 45
                if math.dist(a, b) > .3 and min(t, 45 - t) > .6: hint.append('%s: a piece from (%.2f, %.2f) to (%.2f, %.2f) is not at 0, 45 or 90 degrees' % (net, *a, *b))
    by = defaultdict(list); drawn = 0; openn = []                    # nets in one piece
    for q in I + [(k, n, [L], g, '', None) for k, n, L, g, _ in D.copper if k == 'pour']: by[q[1]].append(q)
    for net in sorted(D.nets - {D.plane}):
        L = by[net]; P = [i for i, q in enumerate(L) if q[0] == 'pad']
        if len(P) < 2: continue
        up = list(range(len(L)))
        def top(i):
            while up[i] != i: up[i] = up[up[i]]; i = up[i]
            return i
        t = STRtree([q[3] for q in L])
        for i, q in enumerate(L):
            for j in t.query(q[3], predicate='intersects'):
                if set(q[2]) & set(L[j][2]): up[top(j)] = top(i)
        n = len({top(i) for i in P}); drawn += n == 1
        if n > 1: openn.append('%s (%d pieces)' % (net, n))
    V = [(net, q) for k, net, L, g, q in D.copper if k == 'via']; vp = [Point(q[2:4]) for n, q in V if n == D.plane]; far = []
    for r, num, net, L, g, through in D.pads:                       # plane pads, solder thieves
        if net == D.plane and not through and min((g.distance(p) for p in vp), default=99) > 1.5: far.append('%s.%s' % (r, num))
        b = g.bounds
        if min(b[2] - b[0], b[3] - b[1]) > 1.4 or through: continue
        for n, q in V:
            if abs(q[2] - (b[0] + b[2]) / 2) > 4 or abs(q[3] - (b[1] + b[3]) / 2) > 4: continue
            e = g.distance(Point(q[2:4])) - q[4] / 2
            if e < .1: (bad if e < 0 else hint).append('the hole of a via (%s) at (%.2f, %.2f) is %s of %s.%s: the solder runs into it' % (n, q[2], q[3], 'inside the pad' if e < 0 else '%.2f mm from the pad' % e, r, num))
    for r, (x, y, a, lay, g) in D.parts.items():                    # the machine finds a fiducial by the bare ring round it
        if FID.match(r):
            for k, net, L, q, _ in D.copper:
                e = q.distance(Point(x, y))
                if k != 'pour' and (L is None or L == D.outer[lay == 2]) and e < 1: bad.append('%s: copper of %s only %.2f mm from its centre, 1.0 must be free' % (r, net, e))
    if len(D.layers) > 2:                                            # holes in the planes that grow together
        u = unary_union([Point(q[2:4]).buffer(q[5] / 2 + R['clearance']) for n, q in V if n != D.plane])
        for g in getattr(u, 'geoms', [u]):
            if g.is_empty: continue
            c = list(g.minimum_rotated_rectangle.exterior.coords); w = sorted((math.dist(c[0], c[1]), math.dist(c[1], c[2])))
            if w[1] > 3 and w[1] > 2 * w[0]: hint.append('a row of vias cuts a slot of %.1f x %.1f mm into every plane at %s: leave a bridge in the middle or put a %s via beside it if fast or large currents cross there' % (w[1], w[0], at(g), D.plane))
    for t in bad: print('ERROR  ' + t)
    for t in hint: print('look   ' + t)
    if far: print('look   %s pads without a via within 1.5 mm: %s' % (D.plane, ' '.join(far)))
    if openn: print('open   ' + ', '.join(openn))
    print('%s: %d parts, %d errors, %d to look at, %d of %d nets in one piece. No error does not mean good: `draft.py tiles %s`, and look.' % (D.name, len(D.parts), len(bad), len(hint) + bool(far), drawn, drawn + len(openn), D.name)); return len(bad)


# ---------------------------------------------------------------- blocks and loops
def rows_of(D): return [[r, round(x, 4), round(y, 4), round(a, 2) % 360, 'bottom' if l == 2 else 'top'] for r, (x, y, a, l, g) in D.parts.items()]


def start(name, src='.'):
    if name == '.' or os.path.exists(pcblib.path('drafts', name, 'placement.json')): sys.exit('drafts/%s exists already, nothing was changed' % name)
    D = Draft(src); shared = {json.dumps(q) for q in load('shared.json', default={'items': []})['items']}; save(rows_of(D), name, 'placement.json'); save({'items': [q[4] for q in D.copper if q[4] and json.dumps(q[4]) not in shared]}, name, 'copper.json')
    print('drafts/%s: %d parts, %d pieces of copper%s' % (name, len(D.parts), sum(q[4] is not None for q in D.copper), '' if all(q[4] for q in D.copper) else '; filled areas and pours of the live board are not taken over, draw the areas you need'))


def merge(out, names):
    K = load('blocks.json') or sys.exit('drafts/blocks.json is missing: {"BLOCK": ["U1", ...]}'); names = names or list(K); base = Draft('.'); pos = {r[0]: r for r in rows_of(base)}; items = []; seen = {json.dumps(q) for q in load('shared.json', default={'items': []})['items']}; owner = {}
    if out in K: sys.exit('"%s" is a block: merge into a folder of another name' % out)
    for n in names:
        if n not in K: sys.exit('%s is not in drafts/blocks.json' % n)
        for r in K[n]:
            if r in owner: sys.exit('%s belongs to %s and to %s' % (r, owner[r], n))
            owner[r] = n
    for n in names:
        known(n); mine = {r[0]: r for r in load(n, 'placement.json', default=[])}; pos.update({r: mine[r] for r in K[n] if r in mine})
        alien = [r for r, v in mine.items() if r not in K[n] and r in base.parts and (math.dist(v[1:3], base.parts[r][:2]) > .005 or abs((v[3] - base.parts[r][2] + 180) % 360 - 180) > .1)]
        if alien: print('%s also moved parts of other blocks, not taken: %s' % (n, ' '.join(sorted(alien))))
        for q in load(n, 'copper.json', default={'items': []})['items']:
            if json.dumps(q) not in seen: seen.add(json.dumps(q)); items.append(q)
    save(list(pos.values()), out, 'placement.json'); save({'items': items}, out, 'copper.json'); left = sorted(set(pos) - set(owner))
    print('drafts/%s: %d blocks, %d pieces of copper%s\nNow `draft.py check %s` and `draft.py tiles %s`: the borders between the blocks are new, nobody has seen them.' % (out, len(names), len(items), '; in no block: ' + ' '.join(left) if left else '', out, out))


def loops(D, want):
    import return_path as rp
    c = json.load(open(pcblib.path('loops.json'), encoding='utf-8')); x0, y0, x1, y1 = D.B.outline.bounds; n = len(D.layers); f = lambda v: v if isinstance(v, list) else [v]; bad = 0; at = lambda g: [[x - x0, y - y0] for x, y in g.exterior.coords[:-1]]
    for l in [l for l in c['loops'] if not want or any(l['name'].lower().startswith(w.lower()) for w in want)]:
        ends = [s for e in l['from'] for s in f(e)] + ['%s.@%s' % (t[0], k) for t in l['through'] for k in t[1:3]]; N = {D.plane}
        for s in ends: r, p = s.split('.', 1); N |= {q[2] for q in D.pads if q[0] == r and (q[2] == p[1:] if p[0] == '@' else q[1] == p)}
        it = [['area', D.plane, k, at(D.B.outline.buffer(-.3))] for k in range(1, n - 1)] + [['clear', k, at(q)] for k in range(1, n - 1) for q in getattr(D.cuts, 'geoms', [D.cuts]) if not q.is_empty]
        for r, num, net, L, g, t in D.pads:
            if net not in N: continue
            b = g.bounds; w, h = b[2] - b[0], b[3] - b[1]; c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2); side = 'top' if D.outer[0] in L else 'bottom'
            if g.geom_type == 'Polygon' and g.area < .97 * w * h: it.append(['area', net, 0 if side == 'top' else n - 1, at(g.simplify(.01))]); q = g.representative_point(); c = (q.x, q.y); w = h = min(.25, w, h)          # its true shape: a box would widen an L-shaped power pad
            it.append(['pad', r, num, net, side, c[0] - x0, c[1] - y0, w, h])
            if t: d = min(b[2] - b[0], b[3] - b[1]); it.append(['via', net, (b[0] + b[2]) / 2 - x0, (b[1] + b[3]) / 2 - y0, .6 * d, d])
        for k, net, L, g, q in D.copper:
            if net not in N or q is None: continue
            it.append(['via', net, q[2] - x0, q[3] - y0, q[4], q[5]] if k == 'via' else ['track', net, D.layers.index(L), q[3], [[x - x0, y - y0] for x, y in q[4]]] if k == 'track' else ['area', net, D.layers.index(L), at(g)])
        bad += rp.draft({'w': x1 - x0, 'h': y1 - y0, 'layers': n, 'plane': D.plane, 'items': it, 'loops': [l]}, pcblib.path('build', 'draft', D.name.replace('.', 'live'), 'loops'), 1)[1]
    return bad


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    c, a = a[0], a[1:]
    if not a: sys.exit('which draft? `draft.py -h`')
    if c == 'start': return start(*a[:2])
    if c == 'merge': return merge(a[0], a[1:])
    D = Draft(a[0])
    if c == 'tiles': tiles(D, float(a[1]) if len(a) > 1 else 18.)
    elif c == 'look' and len(a) == 6: print(look(D, a[1], tuple(map(float, a[2:6]))))
    elif c == 'view3d' and len(a) >= 6: print(view3d(D, a[1], tuple(map(float, a[2:6])), *map(float, a[6:8])))
    elif c == 'check': return check(D) > 0
    elif c == 'loops': return loops(D, a[1:]) > 0
    else: sys.exit('unknown: see `draft.py -h`')


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
