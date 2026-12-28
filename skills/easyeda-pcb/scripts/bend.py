"""How far does the board bend under a finger, and where would a ceramic capacitor crack? For choosing screws, ribs and stand-offs BEFORE the routing.
Reads bend.json, the outline and openings of the board and the places of the parts (live board or a draft).

  bend.py               every row of "supports", live board
  bend.py DRAFT         the same with the placement drafts/DRAFT

bend.json:  {"supports": {"the module's four posts": [[3.5, 3.5], [56.5, 3.5], ...], "plus two screws below": [...]},
             "press": [[x, y], ...]   where a key, a plug or a finger pushes; without it every 10 mm of the board
             "force": 10, "finger": 6, "thickness": 1.6}      newton, side of the pressed square in mm, mm

A thin elastic plate (Kirchhoff, 12-parameter rectangle elements), FR4 as one material with 22 GPa. A support holds the board in both directions and does not give way: a rib that only
pushes from one side holds less. Strain is that of the bare surface; the solder joint of a capacitor sees a part of it. Usual limits are 500 (large parts) to 1000 microstrain.
CALCULATED, not measured. The pictures build/bend/*.png show the worst strain of every place over all presses."""
import json, math, os, sys
import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu
import pcblib

POW = [(0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3), (3, 1), (1, 3)]


def mono(x, y, i, j):                                             # the polynomial terms, differentiated i times in x and j times in y
    d = lambda p, n: math.prod(range(p - n + 1, p + 1)) if p >= n else 0
    return np.array([d(p, i) * d(q, j) * (x ** (p - i) if p >= i else 0) * (y ** (q - j) if q >= j else 0) for p, q in POW], float)


class Plate:
    def __init__(self, shape, t=1.6, E=22000., nu=.15, n=70):
        x0, y0, x1, y1 = shape.bounds; h = max(1., math.sqrt((x1 - x0) * (y1 - y0)) / n); nx, ny = max(2, round((x1 - x0) / h)), max(2, round((y1 - y0) / h)); a, b = (x1 - x0) / nx / 2, (y1 - y0) / ny / 2
        self.D = E * t ** 3 / 12 / (1 - nu ** 2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]]); self.t = t
        C = np.linalg.inv(np.vstack([r for x, y in ((-a, -b), (a, -b), (a, b), (-a, b)) for r in (mono(x, y, 0, 0), mono(x, y, 1, 0), mono(x, y, 0, 1))]))
        B = lambda x, y: -np.vstack([mono(x, y, 2, 0), mono(x, y, 0, 2), 2 * mono(x, y, 1, 1)]) @ C; g = ((-.6 ** .5, 5 / 9), (0, 8 / 9), (.6 ** .5, 5 / 9))
        KE = sum(u * v * a * b * B(p * a, q * b).T @ self.D @ B(p * a, q * b) for p, u in g for q, v in g); self.B0 = B(0, 0)
        cx, cy = np.meshgrid(x0 + a + 2 * a * np.arange(nx), y0 + b + 2 * b * np.arange(ny)); on = shapely.contains_xy(shape, cx, cy); J, I = np.nonzero(on); self.xy = np.stack([cx[on], cy[on]], 1); self.half = a, b
        node = lambda i, j: j * (nx + 1) + i; N = np.stack([node(I, J), node(I + 1, J), node(I + 1, J + 1), node(I, J + 1)], 1); self.dof = (3 * N[:, :, None] + np.arange(3)).reshape(len(N), 12); nd = 3 * (nx + 1) * (ny + 1)
        self.K = coo_matrix((np.tile(KE.ravel(), len(N)), (np.repeat(self.dof, 12, 1).ravel(), np.tile(self.dof, (1, 12)).ravel())), (nd, nd)).tocsc(); self.nodes = np.unique(N); self.nxy = np.stack([x0 + 2 * a * (self.nodes % (nx + 1)), y0 + 2 * b * (self.nodes // (nx + 1))], 1); self.nd = nd

    def hold(self, supports):
        q = np.array(supports, float); q = q - q.mean(0) if len(q) else q
        if len(q) < 3 or np.linalg.svd(q)[1][-1] < 1: sys.exit('at least three supports that do not stand in one line are needed')
        fix = {3 * self.nodes[np.argmin(((self.nxy - s) ** 2).sum(1))] for s in supports}; self.free = np.array([d for d in np.unique(self.dof) if d not in fix]); self.lu = splu(self.K[self.free][:, self.free].tocsc())

    def press(self, x, y, force=10., side=6.):
        """(largest deflection in mm, principal surface strain of every element in microstrain)"""
        k = np.nonzero((abs(self.xy - (x, y)) <= max(side / 2, max(self.half) * 1.01)).all(1))[0]
        if not len(k): return 0., np.zeros(len(self.xy))
        F = np.zeros(self.nd); np.add.at(F, self.dof[k][:, ::3].ravel(), force / len(k) / 4); u = np.zeros(self.nd); u[self.free] = self.lu.solve(F[self.free]); s = u[self.dof] @ self.B0.T * self.t / 2
        return abs(u[::3]).max(), (abs(s[:, 0] + s[:, 1]) / 2 + np.hypot((s[:, 0] - s[:, 1]) / 2, s[:, 2] / 2)) * 1e6


def picture(P, e, supports, caps, title, file):
    lo, hi = P.xy.min(0) - 3, P.xy.max(0) + 3; S = max(8., 900 / (hi[0] - lo[0])); im = Image.new('RGB', (int((hi[0] - lo[0]) * S), int((hi[1] - lo[1]) * S) + 30), (250, 250, 250)); d = ImageDraw.Draw(im); at = lambda x, y: ((x - lo[0]) * S, (y - lo[1]) * S + 30)
    ramp = [(0, (225, 238, 248)), (250, (120, 185, 225)), (500, (250, 215, 90)), (1000, (215, 50, 40)), (1e9, (110, 0, 30))]
    for (x, y), v in zip(P.xy, e):
        (v0, c0), (v1, c1) = next((p, q) for p, q in zip(ramp, ramp[1:]) if v <= q[0]); f = min(1, (v - v0) / min(v1 - v0, 1000)); a, b = P.half; d.rectangle([*at(x - a, y - b), *at(x + a, y + b)], fill=tuple(int(m + (n - m) * f) for m, n in zip(c0, c1)))
    for r, x, y in caps: a, b = at(x, y); d.rectangle([a - 3, b - 3, a + 3, b + 3], outline=(60, 60, 60))
    for x, y in supports: a, b = at(x, y); d.ellipse([a - 9, b - 9, a + 9, b + 9], fill=(20, 120, 40), outline=(255, 255, 255), width=2)
    f = ImageFont.load_default(15); d.text((6, 6), title + '   green = support, squares = capacitors, yellow = 500, red = 1000 microstrain', fill=(20, 20, 20), font=f); im.save(file)


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    import draft
    f = pcblib.path('bend.json')
    if not os.path.exists(f): sys.exit('no bend.json: see `bend.py -h`')
    c = json.load(open(f, encoding='utf-8')); D = draft.Draft(a[0] if a else '.'); shape = D.B.outline.difference(D.cuts); P = Plate(shape, c.get('thickness', 1.6)); caps = []; box = {}
    for p in D.pads: box.setdefault(p[0], []).append(p[4])
    caps = [(r, *shapely.union_all(g).centroid.coords[0]) for r, g in box.items() if r[:1] == 'C' and r[1:].isdigit()]; near = [int(np.argmin(((P.xy - q[1:]) ** 2).sum(1))) for q in caps]
    x0, y0, x1, y1 = shape.bounds; spots = c.get('press') or [(x, y) for x in np.arange(x0 + 5, x1, 10) for y in np.arange(y0 + 5, y1, 10) if shape.contains(shapely.Point(x, y))]; bad = 0
    for i, (name, sup) in enumerate(c['supports'].items()):
        P.hold(sup); R = [(*P.press(*s, c.get('force', 10), c.get('finger', 6)), s) for s in spots]; w, _, at = max(R, key=lambda r: r[0]); e = np.max([r[1] for r in R], 0); k = int(e.argmax()); top = max(zip(e[near], caps), default=(0, ('no capacitor', 0, 0))); bad += top[0] > 1000
        file = pcblib.path('build', 'bend', '%d.png' % (i + 1)); os.makedirs(os.path.dirname(file), exist_ok=True); picture(P, e, sup, caps, name, file)
        print('%-9s %-34s bends %.2f mm (pressed at %.0f, %.0f) | worst capacitor %s %.0f microstrain | worst place %.0f at (%.0f, %.0f) | %s' % ('TOO MUCH' if top[0] > 1000 else 'look' if top[0] > 500 else 'ok', name[:34], w, *at, top[1][0], top[0], e[k], *P.xy[k], file))
    print('calculated, supports taken as rigid; open the pictures'); return bad > 0


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
