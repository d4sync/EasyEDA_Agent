"""Draws simulation results on the real 3D photo of the board, so that a person can see where the heat and the current are.

  overlay.py heat <case> [top|bottom] [x0 y0 x1 y1]        temperature with the chip temperatures as labels
  overlay.py flow <scenario> [top|bottom] [x0 y0 x1 y1]    current density of the outer layer on that side
Needs `epcb.py photo top` (or bottom) and heat.py / flow.py before. Output: build/sim/heat_<case>_<side>.png, flow_<scenario>_<side>.png"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
from PIL import Image
from scipy import ndimage as ndi
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, Normalize
INK, MUTED = '#0b0b0b', '#52514e'


def photo(side):
    f = pcblib.path('build', 'shots', 'photo_%s.png' % side)
    if not os.path.exists(f): sys.exit('no picture of this side: run `epcb.py photo %s`' % side)
    return np.asarray(Image.open(f).convert('RGB')).astype(float) / 255, json.load(open(f[:-4] + '.json'))


def onto(a, g, X0, Y0, m, shape):
    """grid (cell g, corner X0, Y0) -> pixels of the photo"""
    px = m['px']; h, w = shape; x = m['x0'] + (np.arange(w) + .5) / px; y = m['y0'] + (np.arange(h) + .5) / px; q = ndi.map_coordinates(a, np.meshgrid((y - Y0) / g - .5, (x - X0) / g - .5, indexing='ij'), order=1, mode='nearest'); return q[:, ::-1] if m['mirror'] else q


def frame(I, m, win, title, cm, norm, label, ticks=None):
    x0, x1 = (m['x1'], m['x0']) if m['mirror'] else (m['x0'], m['x1']); W = (win[2] - win[0]) if win else abs(x1 - x0); H = (win[3] - win[1]) if win else m['y1'] - m['y0']; fw = min(15, max(7.5, 12 * (W / H) ** .5)); f, ax = plt.subplots(figsize=(fw + 1.2, fw * H / W + .7), constrained_layout=True); ax.imshow(I, extent=(x0, x1, m['y1'], m['y0']), interpolation='lanczos')
    ax.set_xlim(*((win[2], win[0]) if m['mirror'] else (win[0], win[2])) if win else (x0, x1)); ax.set_ylim(*((win[3], win[1]) if win else (m['y1'], m['y0']))); ax.tick_params(length=2, labelsize=8, colors=MUTED); [s.set_visible(False) for s in ax.spines.values()]; ax.set_title(title, loc='left', fontsize=12, color=INK)
    cb = f.colorbar(plt.cm.ScalarMappable(norm, cm), ax=ax, fraction=.035, pad=.015, ticks=ticks); cb.set_label(label, color=MUTED); cb.outline.set_visible(False); cb.ax.tick_params(length=0, colors=MUTED)
    if ticks: cb.ax.set_yticklabels(['%g' % t for t in ticks])
    return f, ax


def main(a):
    if len(a) < 2 or a[0] not in ('heat', 'flow'): return print(__doc__)
    kind, name = a[:2]; side = a[2] if len(a) > 2 and a[2] in ('top', 'bottom') else 'top'; win = tuple(map(float, a[-4:])) if len(a) >= 6 else None; I, m = photo(side); lum = I @ [.3, .59, .11]; f = pcblib.path('build', 'sim', '%s_%s.npz' % (kind, name)); out = f[:-4] + '_%s%s.png' % (side, '_zoom' if win else '')
    if not os.path.exists(f): sys.exit('no result %s: run %s.py %s' % (f, kind, name))
    z = np.load(f, allow_pickle=True); B = pcblib.Board(); y, x = np.mgrid[0:lum.shape[0], 0:lum.shape[1]]; dark = lum < .02; lab, n = ndi.label(dark); rim = set(np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])) - {0}; bg = np.isin(lab, list(rim)) if rim else np.zeros_like(dark)
    if kind == 'heat':
        t = z['t'][0 if side == 'top' else -1]; b = z['board']; i = ndi.distance_transform_edt(~b, return_distances=False, return_indices=True); T = onto(t[tuple(i)], float(z['g']), float(z['X0']), float(z['Y0']), m, lum.shape); R = json.loads(str(z['parts'])); here = {c[0] for c in B.d['comp'] if (c[1] == 1) == (side == 'top')}; box = {}
        for p in B.pads: q = box.setdefault(p[0], [9e9, 9e9, -9e9, -9e9]); g = p[4].bounds; q[:] = [min(q[0], g[0]), min(q[1], g[1]), max(q[2], g[2]), max(q[3], g[3])]
        px = lambda X: ((m['x1'] - X) if m['mirror'] else (X - m['x0'])) * m['px']
        for d, (tj, tb, w) in R.items():
            if d in here: b = box[d]; u = sorted((px(b[0]), px(b[2]))); s = T[int((b[1] - m['y0']) * m['px']):int((b[3] - m['y0']) * m['px']), int(u[0]):int(u[1])]; np.maximum(s, tj, out=s)
        # the scale starts at the coldest spot: a board that lies against a cooler cover can be colder than the air
        vals = [v[0] for d, v in R.items() if d in here] + [float(T.max())]; low = min(float(z['air']), float(np.min(T[~bg]))); norm = Normalize(np.floor(low / 5) * 5, max(np.ceil(max(vals) / 10) * 10, low + 15)); C = plt.cm.inferno(norm(T))[..., :3]; J = np.clip(C * (.50 + .62 * lum)[..., None] + .1 * (lum[..., None] > .75), 0, 1); J[bg] = 1
        fg, ax = frame(J, m, win, '%s, seen from the %s: calculated, not measured (air %.0f °C)' % (name, side, float(z['air'])), plt.cm.inferno, norm, '°C (labels: inside the chip)'); used = []
        for d, (tj, tb, w) in sorted(R.items(), key=lambda q: -q[1][0]):
            if d not in here: continue
            b = box[d]; X, Y = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
            if win and not (win[0] < X < win[2] and win[1] < Y < win[3]): continue
            oy = -26 if not any(abs(X - u) < 8 and abs(Y - v) < 5 for u, v in used) else 26; used.append((X, Y)); ax.annotate('%s  %.0f °C' % (d, tj), (X, Y), xytext=(20, oy), textcoords='offset points', fontsize=9.5, color=INK, bbox=dict(fc='white', ec='#c3c2b7', lw=.6, boxstyle='round,pad=.22', alpha=.94), arrowprops=dict(arrowstyle='-', color='white', lw=1.2))
    else:
        l = 0 if side == 'top' else -1; J_ = z['J'][l].astype(float); hi = max(5., float(np.ceil(J_.max()))); lo = .02 if hi < 6 else .1; q = onto(J_, .1, float(z['X0']), float(z['Y0']), m, lum.shape); norm = LogNorm(lo, hi); C = plt.cm.inferno(norm(np.clip(q, lo * 1.001, hi)))[..., :3]; al = np.clip((np.log10(np.maximum(q, 1e-4)) - np.log10(lo * .6)) / .8, 0, 1)[..., None] * .93; J = lum[..., None] * np.array([.42, .46, .55]) * (1 - al) + C * al; J[bg] = 1
        frame(J, m, win, '%s, copper on the %s: direct current, calculated' % (name, side), plt.cm.inferno, norm, 'A per mm of copper width', [t for t in (.03, .1, .3, 1, 3, 10, 30) if lo <= t <= hi])
    plt.savefig(out, dpi=110); import look; look.remember(out, None, None, 'sim.json'); print(out); print('NOW OPEN this picture and look at it before you decide anything (references/power-heat.md)')


if __name__ == '__main__': main(sys.argv[1:])
