"""The copper the factory will really make: every layer is drawn from the exported Gerber files, each piece gets its net from the board dump.
All simulations and EMC checks work on this picture, not on the design files. Units mm, front view, x right, y down.

  copper.py            build it (after `epcb.py dump` and `epcb.py gerber`) and print the copper share of each layer
  copper.py img out.png L1 [x0 y0 x1 y1]     net-coloured picture of one layer, useful for inner layers"""
import glob, json, math, os, re, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
SS = 2                                            # the drawing raster is finer than the result by this factor

# outer copper, inner copper, dielectric between the copper layers (mm), relative permittivity. JLCPCB values read in 12/2026; check them before you order.
STACKS = {'JLC04161H-3313': dict(cu=[.035, .0152, .0152, .035], die=[.0994, 1.265, .0994], er=[4.1, 4.6, 4.1]), 'JLC04161H-7628': dict(cu=[.035, .0152, .0152, .035], die=[.2104, 1.065, .2104], er=[4.4, 4.6, 4.4]),
          '2L-1.6': dict(cu=[.035, .035], die=[1.5], er=[4.5]), '2L-1.0': dict(cu=[.035, .035], die=[.9], er=[4.5]), '2L-0.8': dict(cu=[.035, .035], die=[.7], er=[4.5])}


def stack(n):
    """stack-up of this project: pcb.json "stackup" = a name from STACKS, or {"cu": [...], "die": [...], "er": [...]}"""
    s = pcblib.config().get('stackup') or ('2L-1.6' if n == 2 else 'JLC04161H-3313'); s = STACKS[s] if isinstance(s, str) else s
    if len(s['cu']) != n: sys.exit('the stack-up in pcb.json has %d copper layers, the board has %d' % (len(s['cu']), n))
    return s


def _arc(a, b, c, cw):
    r = math.dist(a, c); t0 = math.atan2(a[1] - c[1], a[0] - c[0]); t1 = math.atan2(b[1] - c[1], b[0] - c[0]); d = (t0 - t1) % (2 * math.pi) if cw else (t1 - t0) % (2 * math.pi); d = d or 2 * math.pi; n = max(2, int(d / .1)); s = -1 if cw else 1
    return [(c[0] + r * math.cos(t0 + s * d * i / n), c[1] + r * math.sin(t0 + s * d * i / n)) for i in range(1, n)] + [b]


def draw(fn, X0, Y0, w, h, g):
    """raster of one Gerber file, cell g, upper left corner (X0, Y0) in front-view mm"""
    s = open(fn, encoding='utf-8').read(); q = re.search(r'%FS\w*X(\d)(\d)', s); DV = 10 ** int(q[2]) * (1 if '%MOMM' in s else 1 / 25.4); mac, ap = {}, {}
    for m in re.finditer(r'%AM(\w+)\*([^%]*)%', s):
        if m[2].startswith('4,'): v = [float(t) for t in m[2].split('*')[0].split(',')[3:-1]]; mac[m[1]] = list(zip(v[0::2], v[1::2]))
    for m in re.finditer(r'%ADD(\d+)([A-Za-z]\w*),?([^*]*)\*%', s): ap[int(m[1])] = (m[2], [float(t) for t in m[3].split('X') if t])
    im = Image.new('1', (w, h)); dr = ImageDraw.Draw(im); px = lambda p: ((p[0] - X0) / g - .5, (-p[1] - Y0) / g - .5)

    def disc(p, r, f): x, y = px(p); dr.ellipse([x - r / g, y - r / g, x + r / g, y + r / g], fill=f)
    def poly(P, f): dr.polygon([px(q) for q in P], fill=f)
    def line(a, b, wd, f):
        L = math.dist(a, b); r = wd / 2; disc(a, r, f); disc(b, r, f)
        if L: nx, ny = -(b[1] - a[1]) / L * r, (b[0] - a[0]) / L * r; poly([(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)], f)
    def flash(p, a, f):
        k, v = a; box = lambda hx, hy: poly([(p[0] - hx, p[1] - hy), (p[0] + hx, p[1] - hy), (p[0] + hx, p[1] + hy), (p[0] - hx, p[1] + hy)], f)
        if k == 'C': disc(p, v[0] / 2, f)
        elif k == 'R': box(v[0] / 2, v[1] / 2)
        elif k == 'O': r = min(v[:2]) / 2; line((p[0] - v[0] / 2 + r, p[1] - v[1] / 2 + r), (p[0] + v[0] / 2 - r, p[1] + v[1] / 2 - r), 2 * r, f)
        elif k == 'Rect' and len(v) > 2: c, z = math.cos(math.radians(v[2])), math.sin(math.radians(v[2])); poly([(p[0] + x * c - y * z, p[1] + x * z + y * c) for x, y in ((-v[0] / 2, -v[1] / 2), (v[0] / 2, -v[1] / 2), (v[0] / 2, v[1] / 2), (-v[0] / 2, v[1] / 2))], f)      # rotated pad: macro 21,1,w,h,0,0,angle
        elif k in mac: poly([(p[0] + x, p[1] + y) for x, y in mac[k]], f)
        elif k == 'RoundRect':
            r = v[0] / 2; hx, hy = max(abs(v[1]), abs(v[3])), max(abs(v[2]), abs(v[4])); box(hx + r, hy); box(hx, hy + r); [disc((p[0] + a * hx, p[1] + b * hy), r, f) for a in (-1, 1) for b in (-1, 1)]
        else: raise SystemExit('aperture type %s in %s is not known to this script' % (k, os.path.basename(fn)))
    cur = (0, 0); d = None; reg = False; path = []; mode = '1'; f = 1
    for t in re.sub(r'%([^%]*)%', lambda m: '@' + m[1] if m[1].startswith('LP') else '', s).replace('\n', '').replace('\r', '').split('*'):
        if t.startswith('@LP'): f = 1 if t[3] == 'D' else 0; continue
        if not t or t.startswith('G04'): continue
        if t == 'G36': reg = True; path = []; continue
        if t == 'G37':
            if len(path) > 2: poly(path, f)
            reg = False; path = []; continue
        m = re.match(r'^(?:G54)?D(\d\d+)$', t)
        if m: d = int(m[1]); continue
        m = re.match(r'^(?:G0?([123]))?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?(?:D0?([123]))?$', t)
        if not m: continue
        if m[1]: mode = m[1]
        if m[6] is None: continue
        p = (int(m[2]) / DV if m[2] else cur[0], int(m[3]) / DV if m[3] else cur[1]); pts = [p]
        if mode != '1' and m[6] == '1': pts = _arc(cur, p, (cur[0] + int(m[4] or 0) / DV, cur[1] + int(m[5] or 0) / DV), mode == '2')
        if reg:
            if m[6] == '2':
                if len(path) > 2: poly(path, f)
                path = [p]
            else: path += pts
        elif m[6] == '1':
            q = cur
            for e in pts: line(q, e, ap[d][1][0], f); q = e
        elif m[6] == '3': flash(p, ap[d], f)
        cur = p
    return np.array(im)


def drills(folder):
    """[(start, end, diameter, plated)], start == end for round holes"""
    out = []
    for fn in glob.glob(os.path.join(folder, '*.DRL')):
        s = open(fn, encoding='utf-8').read(); k = 1 if 'METRIC' in s else 25.4; T, t = {}, None; plated = 'NPTH' not in os.path.basename(fn)
        for l in s.splitlines():
            m = re.match(r'^T(\d+)C([\d.]+)', l)
            if m: T[int(m[1])] = float(m[2]) * k; continue
            m = re.match(r'^T(\d+)\s*$', l)
            if m: t = T.get(int(m[1])); continue
            m = re.match(r'^X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?', l)
            if m: a = (float(m[1]) * k, -float(m[2]) * k); b = (float(m[3]) * k, -float(m[4]) * k) if m[3] else a; out.append((a, b, t, plated))
    return list(dict.fromkeys(out))


class Copper:
    def __init__(self, g=None):
        B = self.B = pcblib.Board(); D = pcblib.path('build', 'gerber', 'x'); n = len(B.layer_ids); self.G = g or .05; x0, y0, x1, y1 = B.outline.bounds
        F = self.files = [f for k in ('*.GTL', '*.G[0-9]*', '*.GBL') for f in sorted(glob.glob(os.path.join(D, k)), key=lambda f: int(re.sub(r'\D', '', f.rsplit('.', 1)[1]) or 0))]
        if len(F) != n: sys.exit('expected %d copper Gerber files in %s, found %d: run `epcb.py gerber`' % (n, D, len(F)))
        if min(map(os.path.getmtime, F)) < os.path.getmtime(B.file) - 900: print('WARNING: the Gerber files are older than the board dump', file=sys.stderr)
        self.X0, self.Y0 = math.floor(x0) - 1., math.floor(y0) - 1.; self.nx, self.ny = [int(round((math.ceil(b) + 1 - a) / self.G)) for a, b in ((self.X0, x1), (self.Y0, y1))]; self.layers = [B.names[i] for i in B.layer_ids]; self.stack = stack(n); self.drill = drills(D)
        cache = pcblib.path('build', 'copper_%g.npz' % self.G); stamp = [os.path.getmtime(f) for f in F + [B.file, os.path.abspath(__file__)]]
        if os.path.exists(cache):
            z = np.load(cache, allow_pickle=True)
            if list(z['stamp']) == stamp: self.own, self.nets, self.loose = z['own'], list(z['nets']), [tuple(t) for t in z['loose']]; self._pads(); return
        self.nets, ids = [''], {}; self.own = np.zeros((n, self.ny, self.nx), np.int16); self.loose = []

        def nid(t):
            if t not in ids: ids[t] = len(self.nets); self.nets.append(t)
            return ids[t]
        for l, f in enumerate(F):
            a = draw(f, self.X0, self.Y0, self.nx * SS, self.ny * SS, self.G / SS); cu = a.reshape(self.ny, SS, self.nx, SS).mean((1, 3)) >= .5; lab, k = ndi.label(cu); vote = {}; quiet = set()

            def seed(x, y, net, w=1):
                i, j = self.ij(x, y)
                if not (0 <= i < self.ny and 0 <= j < self.nx and lab[i, j]): return
                if not net: quiet.add(int(lab[i, j]))            # a pad that is not connected on purpose
                else: v = vote.setdefault(int(lab[i, j]), {}); v[net] = v.get(net, 0) + w
            L = B.layer_ids[l]
            for p in B.pads:
                if L in B.layers_of(p[3]): seed(p[5][4], p[5][5], p[2], 3); q = p[4].representative_point(); seed(q.x, q.y, p[2], 3)
            for _, net, x, y, h, dia in B.d['via']: [seed(x + (h + dia) / 4 * math.cos(t * math.pi / 4), y + (h + dia) / 4 * math.sin(t * math.pi / 4), net) for t in range(8)]
            for r in B.d['line']:
                if r[2] == L: [seed(r[3] + (r[5] - r[3]) * t, r[4] + (r[6] - r[4]) * t, r[1]) for t in (.1, .5, .9)]
            m = np.zeros(k + 1, np.int16)
            for i, v in vote.items(): m[i] = nid(max(v, key=v.get))
            self.own[l] = m[lab]; size = np.bincount(lab.ravel(), minlength=k + 1)
            for i in range(1, k + 1):
                if i not in vote and i not in quiet and size[i] * self.G ** 2 > .02: y, x = np.argwhere(lab == i)[0]; self.loose.append((self.layers[l], *(round(float(t), 2) for t in (x * self.G + self.X0, y * self.G + self.Y0, size[i] * self.G ** 2))))
        np.savez_compressed(cache, own=self.own, nets=np.array(self.nets, dtype=object), stamp=np.array(stamp), loose=np.array(self.loose, dtype=object)); self._pads()

    def _pads(self):
        self.pad = {}
        for p in self.B.pads: self.pad.setdefault('%s.%s' % (p[0], p[1]) if p[0] else p[1], []).append(p)       # several pads may share a number

    def ij(self, x, y): return int((y - self.Y0) / self.G), int((x - self.X0) / self.G)

    def pads_of(self, name):
        if name not in self.pad: sys.exit('no pad %s on the board. Pads of %s: %s' % (name, name.split('.')[0], ' '.join(k for k in self.pad if k.split('.')[0] == name.split('.')[0]) or 'none'))
        return self.pad[name]


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    C = Copper(); area = C.B.outline.area
    if a and a[0] == 'img':
        l = C.layers.index(a[2]); o = C.own[l]; r = list(map(float, a[3:7])) or [C.X0, C.Y0, C.X0 + C.nx * C.G, C.Y0 + C.ny * C.G]; (i0, j0), (i1, j1) = C.ij(r[0], r[1]), C.ij(r[2], r[3]); o = o[max(0, i0):i1, max(0, j0):j1]
        col = np.random.default_rng(3).integers(70, 255, (len(C.nets), 3)).astype(np.uint8); col[0] = 0; g = C.nets.index(C.B.rules['plane_net']) if C.B.rules['plane_net'] in C.nets else 0; col[g] = (40, 90, 50) if g else 0
        im = Image.fromarray(col[o]); z = max(1, 1400 // max(im.size)); im.resize((im.width * z, im.height * z), Image.NEAREST).save(a[1]); print(a[1], 'nets:', ', '.join(C.nets[k] for k in np.unique(o) if k)[:900]); return
    g = C.B.rules['plane_net']
    for l, n in enumerate(C.layers): m = C.own[l] > 0; print('%s copper %4.1f %% of the board, %s %4.1f %%, %d nets' % (n, 100 * m.sum() * C.G ** 2 / area, g, 100 * (C.own[l] == C.nets.index(g)).sum() * C.G ** 2 / area if g in C.nets else 0, len(np.unique(C.own[l])) - 1))
    print('%d holes, %d plated' % (len(C.drill), sum(h[3] for h in C.drill))); print('copper pieces without any net, (layer, x, y, mm2), they float and can radiate:', C.loose or 'none')


if __name__ == '__main__': main(sys.argv[1:])
