"""Does the board fit on, under or inside something else? Real clearances between two STEP models: this board and a computer module, a case, a cooler.

  fit3d.py setup                    once per computer: the CAD library for reading STEP models
  fit3d.py look other.step          size and biggest parts of the other model, to find out how it lies in its own coordinates
  fit3d.py                          clearance of every part, from fit.json -> table, build/3d/fit_map.png (height left over every place) and
                                    build/3d/fit_parts.png (the other thing seen from above with this board's parts drawn where they will sit)
  fit3d.py room                     BEFORE the placement: how tall may a part be at each place, below the case and beside the thing the board is mounted on?
                                    all fit*.json files -> build/3d/<fit>_room.png, one per side; needs only the outline of the board, not its parts
  fit3d.py room x0 y0 x1 y1         the same for one place, as numbers (`rt.py spot W H X Y tall 3.2` lists only places with that height)
  fit3d.py map                      only draw fit_parts.png again, after a change of "turn", "labels", "highlight" or "title"
  fit3d.py pic                      pictures of both together: build/3d/fit_<view>.png and the sections asked for in fit.json
Before: `epcb.py step` (writes build/3d/board.step). fit.json:
  {"other": "../models/pi5.step",      model of the thing the board is mounted on, any number of files as a list
   "axes": ["-x", "-y", "z"],          which axis of the other model points along the board's right, up and up-from-the-other-thing (see `look`)
   "origin": [85.0, 56.0, 1.4],        point of the other model, in its own coordinates, that is placed at "at"
   "at": [0.5, 0.5],                   the same point on this board in front-view mm (x right, y down), for example the centre of the same screw hole
   "gap": 15.4,                        distance from that point's height to the face of this board which looks at the other thing
   "face": "bottom",                   side of this board that looks at the other thing
   "min": 0.5,                         clearance you want
   "ignore": ["J4", "BOARD"],          what touches on purpose: the plug between both; "BOARD" when the bare board itself rests on the other thing
   "sections": [["x", 8.0], ["y", 30.0]],   cuts for the pictures, board coordinates
   "turn": 180, "labels": [["Fan", 43, 35]], "highlight": ["U8", "Q3"], "title": "..."}      for fit_parts.png: turn the picture like your photo, names of places, parts to stress
A model that lies differently from the rest gets its own place: "other": [{"file": "a.step", "axes": [...], "origin": [...], "only": "regular expression for names"}, ...].
An .npz made by step2mesh.py is accepted instead of a .step. No model of a battery, display or case? Describe it with boxes from its datasheet drawing:
  {"boxes": [["Battery", x0, y0, x1, y1, z0, z1], ...]}   x, y = this board's front-view mm, z = height above the reference height
Parts of this board without a 3D model are named, because nobody checks them. Add them from their datasheet: "own": [["J2", x0, y0, x1, y1, 3.6]]   front-view mm,
height above the top side, negative = below the bottom side.
Several neighbours (display in front, battery behind)? One file per side: fit3d.py -c fit_back.json [map|pic]; the pictures are then called fit_back_parts.png and so on.
Needs a second Python environment because the CAD library is big (about 600 MB): `fit3d.py setup` makes it once, in the folder .easyeda-pcb/cad of your home directory, and every
project finds it there. Another place: "cad_python": "<path to that python>" in fit.json, or the variable EPCB_CAD_PYTHON."""
import json, math, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
G = .1


class pcblib:                                                 # the CAD environment needs no shapely
    @staticmethod
    def root():
        d = os.getcwd()
        while not os.path.exists(os.path.join(d, 'pcb.json')):
            if os.path.dirname(d) == d: sys.exit('no pcb.json here or above')
            d = os.path.dirname(d)
        return d

    @staticmethod
    def path(*p): q = os.path.join(pcblib.root(), *p); os.makedirs(os.path.dirname(q), exist_ok=True); return q


TAG = 'fit'                                                             # name of the .json with the neighbour, and first part of the picture names
BOX = ((0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5))


def converted(cfg):
    """is every STEP file already translated? Then no CAD library is needed"""
    d = os.path.join(pcblib.root(), 'build', '3d'); new = lambda s, n: os.path.exists(n) and (not os.path.exists(s) or os.path.getmtime(n) > os.path.getmtime(s))
    L = cfg.get('other') or []; F = [f['file'] if isinstance(f, dict) else f for f in (L if isinstance(L, list) else [L]) if not (isinstance(f, dict) and 'boxes' in f)]
    return new(os.path.join(d, 'board.step'), os.path.join(d, 'board.npz')) and all(f.endswith('.npz') or new(os.path.join(pcblib.root(), f), os.path.join(d, os.path.splitext(os.path.basename(f))[0] + '.npz')) for f in F)


def cad_python(cfg=None):
    """the Python that has the CAD library: variable, fit.json, or the place where `setup` puts it"""
    home = os.path.join(os.path.expanduser('~'), '.easyeda-pcb', 'cad', *(('Scripts', 'python.exe') if os.name == 'nt' else ('bin', 'python')))
    return next((p for p in (os.environ.get('EPCB_CAD_PYTHON'), (cfg or {}).get('cad_python'), home) if p and os.path.exists(p)), None)


def setup():
    """makes the environment once; can be repeated"""
    if cad_python(): print('there already: ' + cad_python())
    else:
        d = os.path.join(os.path.expanduser('~'), '.easyeda-pcb', 'cad'); print('making %s, about 600 MB, a few minutes' % d, flush=True)
        if subprocess.run([sys.executable, '-m', 'venv', d]).returncode: sys.exit('the environment could not be made')
    p = cad_python(); q = lambda *c, **k: subprocess.run([p, *c], **k).returncode
    if q('-c', 'import OCP, vtk, numpy, PIL', stderr=subprocess.DEVNULL) and q('-m', 'pip', 'install', '--disable-pip-version-check', '-q', 'cadquery-ocp', 'vtk', 'numpy', 'pillow'): sys.exit('the CAD library could not be installed, see the message above')
    if q('-c', 'import OCP, vtk, numpy, PIL'): sys.exit('installed, but it does not start, see the message above')
    print('the collision check is ready: ' + p); return 0


def again(cfg, a):
    """run in the CAD environment if this one has no CAD library"""
    if not a and cfg and converted(cfg): return None
    try: import OCP; return None                              # noqa
    except ImportError: pass
    py = cad_python(cfg)
    if not py or os.environ.get('EPCB_CAD'): sys.exit('no CAD library here, so nothing was measured. Run `fit3d.py setup` once')
    return subprocess.run([py, os.path.abspath(__file__), *sys.argv[1:]], env={**os.environ, 'EPCB_CAD': '1'}).returncode


def meshes(cfg):
    import numpy as np; from step2mesh import convert
    own = pcblib.path('build', '3d', 'board.step')
    if os.path.exists(own): convert(own, own[:-5] + '.npz')
    elif not os.path.exists(own[:-5] + '.npz'): sys.exit('run `epcb.py step` first')
    b = own_boxes(cfg, dict(np.load(own[:-5] + '.npz'))); L = cfg['other'] if isinstance(cfg['other'], list) else [cfg['other']]; O = []
    import re
    for f in L:
        if isinstance(f, dict) and 'boxes' in f:
            V, N, RGB = [], [], []; m = cfg.get('face', 'bottom') != 'bottom'; ax, ay = cfg['at']; TONE = [(150, 160, 170), (176, 186, 196), (120, 132, 146), (196, 190, 176)]
            for i, (nm, x0, y0, x1, y1, z0, z1) in enumerate(f['boxes']):
                x0, x1 = sorted((ax - x0, ax - x1) if m else (x0 - ax, x1 - ax)); y0, y1 = sorted((ay - y0, ay - y1)); c = np.array([[x, y, z] for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], np.float32)
                V += [c[list(t)] for t in BOX]; N.append(nm); RGB += [TONE[i % 4]] * 12
            O.append((np.array(V), np.array(RGB, np.uint8), np.arange(0, len(V) + 1, 12), np.array(N))); continue
        f = f if isinstance(f, dict) else {'file': f}; axes = f.get('axes', cfg['axes']); o = f.get('origin', cfg['origin']); s = [-1 if a[0] == '-' else 1 for a in axes]; k = ['xyz'.index(a[-1]) for a in axes]; src = os.path.join(pcblib.root(), f['file']); d = src
        if not src.endswith('.npz'): d = pcblib.path('build', '3d', os.path.splitext(os.path.basename(src))[0] + '.npz'); convert(src, d)
        z = np.load(d); T, C, off, N = z['tri'], z['rgb'], z['off'], z['names']
        if f.get('only'):
            w = [i for i, n in enumerate(N) if re.search(f['only'], str(n))]
            if not w: sys.exit('no part of %s matches "%s"' % (f['file'], f['only']))
            m = [np.arange(off[i], off[i + 1]) for i in w]; T, C, off, N = T[np.concatenate(m)], C[np.concatenate(m)], np.cumsum([0] + [len(q) for q in m]), N[w]
        if np.linalg.det(np.array([[s[r] * (c == k[r]) for c in range(3)] for r in range(3)])) < 0: sys.exit('"axes" %s describe a mirrored model: one of the three directions is wrong' % axes)
        O.append((np.stack([s[i] * (T[..., k[i]] - o[k[i]]) for i in range(3)], -1), C, off, N))
    n = np.cumsum([0] + [len(q[0]) for q in O]); return b, (np.concatenate([q[0] for q in O]), np.concatenate([q[1] for q in O]), np.concatenate([q[2][:-1] + n[i] for i, q in enumerate(O)] + [[n[-1]]]).astype(int), np.concatenate([q[3] for q in O]))


def own_boxes(cfg, b):
    """parts of this board that have no 3D model: boxes from fit.json "own", and a warning for the ones that are still missing"""
    import numpy as np
    S = [i for i in range(len(b['names'])) if b['off'][i + 1] > b['off'][i]]; B = [b['tri'][b['off'][i]:b['off'][i + 1]].reshape(-1, 3) for i in S]; q = max(B, key=lambda p: np.ptp(p[:, :2], axis=0).prod()); lo, hi = float(q[:, 2].min()), float(q[:, 2].max()); T, C, off, N = [b['tri']], [b['rgb']], list(b['off']), list(map(str, b['names']))
    for nm, x0, y0, x1, y1, h in cfg.get('own', []):
        z0, z1 = (hi, hi + h) if h > 0 else (lo + h, lo); c = np.array([[x, y, z] for z in (z0, z1) for y in (-y1, -y0) for x in (x0, x1)], np.float32)
        T.append(np.array([c[list(t)] for t in BOX], b['tri'].dtype)); C.append(np.full((12, 3), (205, 190, 150), b['rgb'].dtype)); off.append(off[-1] + 12); N.append(nm)
    f = os.path.join(pcblib.root(), 'build', 'board.json'); have = {n.split('/')[-1].split('=>')[0].split('-')[0] for n in N}
    miss = sorted({str(p[0]) for p in json.load(open(f, encoding='utf-8'))['pad'] if p[0] and not str(p[0]).startswith('TP')} - have) if os.path.exists(f) else []
    cfg['_miss'] = miss
    if miss: print('NOT CHECKED, no 3D model: %s. Add them with their height to "own".' % ', '.join(miss))
    return {**b, 'tri': np.concatenate(T), 'rgb': np.concatenate(C), 'off': np.array(off), 'names': np.array(N)}


def frame(cfg, b, o):
    """both models in one frame: X right, Y up, Z away from the other thing; Z = 0 is the reference height of the other thing. A board that looks down with its
    top side is turned over, as you would do by hand (left and right change places)."""
    import numpy as np
    B = b['tri'].astype(np.float32).copy(); names = b['names']; body = max((i for i in range(len(names)) if b['off'][i + 1] > b['off'][i]), key=lambda i: np.ptp(b['tri'][b['off'][i]:b['off'][i + 1]].reshape(-1, 3)[:, :2], axis=0).prod()); q = b['tri'][b['off'][body]:b['off'][body + 1]].reshape(-1, 3); lo, hi = float(q[:, 2].min()), float(q[:, 2].max()); ax, ay = cfg['at']; down = cfg.get('face', 'bottom')
    if down == 'bottom': B[..., 2] += cfg['gap'] - lo; off = (ax, -ay)
    else: B[..., 0] *= -1; B[..., 2] = cfg['gap'] + hi - B[..., 2]; off = (-ax, -ay)
    T = o[0] + np.array([off[0], off[1], 0], np.float32); return B, T.astype(np.float32), body, hi - lo


def heights(T, X0, Y0, W, H, sign):
    """highest (+1) or lowest (-1) point over every 0.1 mm cell"""
    import numpy as np
    M = np.full((H, W), -np.inf, np.float32); e = np.maximum.reduce([np.linalg.norm(T[:, i] - T[:, (i + 1) % 3], axis=1) for i in range(3)]); k = np.minimum(2 ** np.ceil(np.log2(np.clip(np.ceil(e / G), 1, 1024))).astype(int), 1024)
    for n in np.unique(k):
        q = T[k == n]; i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1)); m = i + j <= n; a, b = (i[m] / n).astype(np.float32), (j[m] / n).astype(np.float32); st = max(1, 3000000 // len(a))
        for s in range(0, len(q), st):
            t = q[s:s + st]; P = (t[:, None, 0] * (1 - a - b)[None, :, None] + t[:, None, 1] * a[None, :, None] + t[:, None, 2] * b[None, :, None]).reshape(-1, 3); x, y = ((P[:, 0] - X0) / G).astype(int), ((P[:, 1] - Y0) / G).astype(int); ok = (x >= 0) & (x < W) & (y >= 0) & (y < H); np.maximum.at(M, (y[ok], x[ok]), sign * P[ok, 2])
    return sign * M


def spread(M, r):
    """every cell takes the highest value within r cells (numpy only: the CAD environment may have nothing else)"""
    import numpy as np
    P = np.pad(M, r, constant_values=-np.inf); out = np.full_like(M, -np.inf); h, w = M.shape
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j <= r * r: out = np.maximum(out, np.nan_to_num(P[r + i:r + i + h, r + j:r + j + w], nan=-np.inf))
    return out


def settings(f):
    """fit.json, checked: one missing number would otherwise end in the middle of the measurement"""
    if not os.path.exists(f): return {}
    n = os.path.basename(f)
    try: c = json.load(open(f, encoding='utf-8'))
    except ValueError as e: sys.exit('%s is not valid JSON: %s' % (n, e))
    num = lambda v, k: isinstance(v, list) and len(v) == k and all(isinstance(q, (int, float)) for q in v); bad = []
    if not c.get('other'): bad.append('"other": what lies around the board, a list of models and boxes')
    L = c.get('other') or []; D = os.path.join(pcblib.root(), 'build', '3d')
    for o in L if isinstance(L, list) else [L]:
        o = o if isinstance(o, dict) else {'file': o}
        for b in o.get('boxes', []):
            if len(b) != 7 or not num(b[1:], 6) or b[1] >= b[3] or b[2] >= b[4] or b[5] >= b[6]: bad.append('box %s: ["name", x0, y0, x1, y1, z0, z1], each second value larger than the first' % b)
        m = o.get('file')
        if m and not (num(o.get('origin', c.get('origin')), 3) and len(o.get('axes', c.get('axes')) or ()) == 3): bad.append('"origin": 3 numbers and "axes": 3 names for %s' % m)
        if m and not any(os.path.exists(q) for q in (os.path.join(pcblib.root(), m), os.path.join(D, os.path.splitext(os.path.basename(m))[0] + '.npz'))): bad.append('model %s: no such file' % m)
    if not num(c.get('at'), 2): bad.append('"at": 2 numbers')
    if not isinstance(c.get('gap'), (int, float)): bad.append('"gap": distance between the reference height and this board in mm')
    if bad: sys.exit('NOT MEASURED, %s needs: ' % n + '; '.join(bad))
    return c


def fresh(name, since):
    """a measurement that broke off must not be followed by a picture of the old numbers"""
    f = os.path.join(pcblib.root(), 'build', '3d', name + '_data.npz')
    if not os.path.exists(f) or os.path.getmtime(f) < since - 1: sys.exit('NOT MEASURED: %s.json gave no new result, the message above says why. Every older fit picture is out of date' % name)


def clear(cfg):
    import numpy as np
    from PIL import Image, ImageDraw
    b, o = meshes(cfg); B, T, body, th = frame(cfg, b, o); q = B[b['off'][body]:b['off'][body + 1]].reshape(-1, 3); X0, Y0 = q[:, 0].min() - 3, q[:, 1].min() - 3; W, H = int((q[:, 0].max() + 3 - X0) / G), int((q[:, 1].max() + 3 - Y0) / G); top = heights(T, X0, Y0, W, H, 1); beside = []; wide = spread(top, max(0, round(cfg.get('min', .5) / G) - 1)); R = []; keep = np.ones(len(B), bool); mirror = cfg.get('face', 'bottom') != 'bottom'
    for i, n in enumerate(b['names']):
        s = slice(b['off'][i], b['off'][i + 1]); des = 'BOARD' if i == body else str(n).split('/')[-1].split('=>')[0].split('-')[0]
        if s.stop == s.start or des in cfg.get('ignore', []): keep[s] = i == body; continue
        lo = heights(B[s], X0, Y0, W, H, -1); d = np.where(np.isfinite(lo) & np.isfinite(top), lo - top, np.inf); k = np.unravel_index(np.argmin(d), d.shape)
        s2 = np.where(np.isfinite(lo) & np.isfinite(wide), lo - wide, np.inf); k2 = np.unravel_index(np.argmin(s2), s2.shape)
        if s2[k2] < -.02 and d[k] >= -.02: x = k2[1] * G + X0; beside.append((des, -x if mirror else x, -(k2[0] * G + Y0)))
        if np.isfinite(d[k]): x, y = k[1] * G + X0, k[0] * G + Y0; R.append((float(d[k]), des, float(top[k]), -x if mirror else x, -y))
    if cfg.get('ignore'): print('NOT CHECKED because of "ignore": %s. Right only for what touches on purpose; add its plug or cable as a box under "other" and look at its height yourself' % ', '.join(cfg['ignore']))
    R.sort(); want = cfg.get('min', .5); print('clearance to the other model, smallest first (gap %.2f mm, wanted %.2f mm)' % (cfg['gap'], want)); bad = [r for r in R if r[0] < want - .005]
    for d, n, h, x, y in R[:max(12, len(bad))]: print('  %-8s %6.2f mm  above something %.2f mm high, at (%.1f, %.1f)%s' % (n, d, h, x, y, '   TOUCHES, only right if they shall rest on each other (then put "%s" into "ignore")' % n if abs(d) < .02 else '   HITS' if d < 0 else '   TOO CLOSE' if d < want - .005 else ''))
    for n, x, y in beside: print('  %-8s TOO CLOSE SIDEWAYS: something as high as this part stands less than %.2f mm beside it, at (%.1f, %.1f)' % (n, want, x, y))
    low = heights(B[keep], X0, Y0, W, H, -1); d = np.where(np.isfinite(low) & np.isfinite(top), low - top, np.nan); im = np.full((H, W, 3), 245, np.uint8); im[np.isfinite(low)] = (205, 225, 205); im[np.isfinite(d)] = (150, 200, 150); im[d < 3] = (250, 215, 120); im[d < want - .005] = (240, 140, 60); im[d < -.02] = (200, 20, 30); im = Image.fromarray(im[::-1]).resize((W, H)); g = ImageDraw.Draw(im)
    for r in bad[:20]: x = ((-r[3] if mirror else r[3]) - X0) / G; y = H - (-r[4] - Y0) / G; g.ellipse([x - 14, y - 14, x + 14, y + 14], outline=(0, 0, 0), width=3); g.text((x + 17, y - 6), '%s %.2f' % (r[1], r[0]), fill=(0, 0, 0))
    P = []; near = {n: d for d, n, *_ in reversed(R)}
    for i, n in enumerate(b['names']):
        q = B[b['off'][i]:b['off'][i + 1]].reshape(-1, 3); des = str(n).split('/')[-1].split('=>')[0].split('-')[0]
        if i != body and len(q) and des and q[:, 2].min() < cfg['gap'] - .05: P.append((des, near.get(des, 99.), *map(float, (q[:, 0].min(), q[:, 1].min(), q[:, 0].max(), q[:, 1].max()))))
    face = heights(B[b['off'][body]:b['off'][body + 1]], X0, Y0, W, H, 1); np.savez_compressed(pcblib.path('build', '3d', TAG + '_data.npz'), top=top, board=np.isfinite(face), X0=X0, Y0=Y0, mirror=mirror, parts=json.dumps(P), gap=cfg['gap'], want=want, face=cfg.get('face', 'bottom'))
    f = pcblib.path('build', '3d', TAG + '_map.png'); im.save(f); print(f, '(red hits, orange below the wanted clearance, yellow below 3 mm, green free%s)' % (', board turned over: left and right are exchanged against the front view' if mirror else '')); print('parts below the wanted clearance:', sorted({r[1] for r in bad} | {q[0] for q in beside}) or 'none'); return len(bad) + len(beside) + len(cfg.get('_miss', []))


def rooms():
    """[(name, side, X0, Y0, mirror, height that is left for a part in every cell)] from the last measurement of each fit*.json"""
    import glob
    import numpy as np
    out = []
    for f in sorted(glob.glob(os.path.join(pcblib.root(), 'build', '3d', 'fit*_data.npz'))):
        z = np.load(f); n = os.path.basename(f)[:-9]
        if 'gap' in z.files and os.path.exists(os.path.join(pcblib.root(), n + '.json')): t = z['top']; out.append((n, str(z['face']), float(z['X0']), float(z['Y0']), bool(z['mirror']), np.where(np.isfinite(t), float(z['gap']) - t - float(z['want']), np.inf), z['board']))
    return out


def room_at(side, x0, y0, x1, y1, R=None):
    """height that is left over a rectangle in front-view mm on "top" or "bottom"; inf = nothing described there"""
    h = float('inf')
    for n, face, X0, Y0, mirror, M, _ in rooms() if R is None else R:
        if face != side: continue
        a, b = sorted((-x0, -x1) if mirror else (x0, x1)); c, d = sorted((-y0, -y1)); q = M[max(0, int((c - Y0) / G)):max(0, int((d - Y0) / G) + 1), max(0, int((a - X0) / G)):max(0, int((b - X0) / G) + 1)]
        if q.size: h = min(h, float(q.min()))
    return h


def room_map():
    """how tall may a part be, drawn over the outline in front-view coordinates, as placement.json uses them"""
    import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap; from matplotlib.patches import Patch
    R = rooms(); B = [-1e9, 0, .6, 1.2, 2, 3.5, 6, 1e8]; T = ['nothing fits', 'up to 0.6 mm: bare copper', 'up to 1.2 mm: small resistors, capacitors', 'up to 2 mm: chips, flat coils', 'up to 3.5 mm: plugs, coils', 'up to 6 mm', 'more than 6 mm or free']; C = ['#c81e2c', '#0b3b75', '#2a62a8', '#5c8fce', '#93b8e4', '#c6dbf4', '#eef4fb']
    import look
    f = os.path.join(pcblib.root(), 'build', 'board.json'); comp = json.load(open(f, encoding='utf-8')).get('comp', []) if os.path.exists(f) else []
    for n, face, X0, Y0, mirror, M, board in R:
        M, board = M[::-1], board[::-1]; H, W = M.shape; y0 = -(Y0 + H * G); x0 = X0
        if mirror: M, board, x0 = M[:, ::-1], board[:, ::-1], -(X0 + W * G)
        E = (x0, x0 + W * G, y0 + H * G, y0); q = np.where(board, np.minimum(M, 1e7), np.nan); fig, a = plt.subplots(figsize=(13, 13 * H / W + 1.6), dpi=110); a.imshow(q, extent=E, cmap=ListedColormap(C), norm=BoundaryNorm(B, len(C)), interpolation='nearest'); a.contour(np.linspace(E[0], E[1], W), np.linspace(E[3], E[2], H), board, [.5], colors='#111111', linewidths=1.6)
        ys, xs = np.where(board); st = max(4, round(max(np.ptp(xs), np.ptp(ys)) * G / 14)); k = int(st / G)
        for i in range(ys.min(), ys.max(), k):
            for j in range(xs.min(), xs.max(), k):
                c = q[i:i + k, j:j + k]
                if np.isfinite(c).mean() > .5: v = float(np.nanmin(c)); a.text(x0 + (j + min(k, c.shape[1]) / 2) * G, y0 + (i + min(k, c.shape[0]) / 2) * G, 'x' if v <= 0 else 'free' if v > 50 else '%.1f' % v, ha='center', va='center', fontsize=9, color='white' if v <= 2 else '#111')
        for c in comp:
            if c[5] is not None and c[1] == (2 if face == 'bottom' else 1) and x0 < c[2] < E[1] and y0 < c[3] < E[2]: a.add_patch(plt.Rectangle((c[5], c[6]), c[7] - c[5], c[8] - c[6], fill=False, ec='#111', lw=.8, ls=':')); a.text(c[5], c[6], c[0], fontsize=7, va='bottom', color='#111')
        a.grid(color='#888', lw=.3, alpha=.6); a.set_xlabel('x in mm, seen from the front'); a.set_ylabel('y in mm'); a.set_title('Height left for parts on the %s side (%s.json), wanted clearance already taken off\neach number = lowest value in its square; dotted = parts as they stand now' % (face.upper(), n), loc='left', fontsize=13, weight='bold'); seen = np.unique(np.digitize(q[np.isfinite(q)], B) - 1)
        a.legend(handles=[Patch(fc=C[i], ec='#888', label=T[i]) for i in seen], loc='upper center', bbox_to_anchor=(.5, -.07), ncol=3, frameon=False, fontsize=11); f = pcblib.path('build', '3d', n + '_room.png'); fig.savefig(f, bbox_inches='tight'); plt.close(fig); look.remember_room(f, n + '.json'); print(f)
        v = q[np.isfinite(q)]; print('  %s side: %s' % (face, ', '.join('%s %.0f %%' % (T[i].split(':')[0], 100 * ((v >= B[i]) & (v < B[i + 1])).mean()) for i in seen)))
    if not R: sys.exit('nothing measured: write fit.json, then `epcb.py step`, `fit3d.py room`')
    print('NOW OPEN IT before you write placement.json: tall parts where it is light, nothing but copper where it is red. Then think of what is not in it: plugs going in, cables, fingers, screwdriver, air')


def parts_map(cfg):
    """the other thing from above as a relief, with this board's parts at their places"""
    f = pcblib.path('build', '3d', TAG + '_data.npz')
    if not os.path.exists(f): sys.exit('run `fit3d.py` first')
    import numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle; from matplotlib.lines import Line2D; from matplotlib.transforms import Affine2D
    from matplotlib.colors import LinearSegmentedColormap
    z = np.load(f); M = z['top'].astype(float); M[~np.isfinite(M)] = np.nan; X0, Y0, mirror = float(z['X0']), float(z['Y0']), bool(z['mirror']); H, W = M.shape; E = (X0, X0 + W * G, Y0, Y0 + H * G); lo, hi = np.nanpercentile(M, 2), np.nanmax(M); lo -= .3 * max(hi - lo, 1); F = np.nan_to_num(M, nan=lo - 1); gy, gx = np.gradient(np.clip(F, lo - 1, hi)); want = cfg.get('min', .5)
    turn = cfg.get('turn', 0) % 360; w, h = (W, H) if turn % 180 == 0 else (H, W); fig, a = plt.subplots(figsize=(13, 13 * h / w + 1.3), dpi=110); t = Affine2D().rotate_deg_around((E[0] + E[1]) / 2, (E[2] + E[3]) / 2, turn) + a.transData
    a.imshow(M, extent=E, origin='lower', cmap=LinearSegmentedColormap.from_list('g', ['#ffffff', '#e3e6e8', '#aab2b8', '#7d878f']), vmin=lo, vmax=hi, interpolation='nearest', transform=t); sh = np.clip(.6 * (gy - gx), -.5, .5); a.imshow(np.dstack([np.where(sh > 0, 1., 0.)] * 3 + [np.abs(sh) * np.isfinite(M)]), extent=E, origin='lower', interpolation='nearest', transform=t)
    a.contour(np.linspace(E[0], E[1], W), np.linspace(E[2], E[3], H), z['board'], [.5], colors='#111111', linewidths=1.4, transform=t); hl = set(cfg.get('highlight', [])); C = {'hit': '#c81e2c', 'near': '#d9730d', 'mark': '#1d4ed8', 'ok': '#0f766e'}; seen = set(); tx = []
    for d, c, x0, y0, x1, y1 in json.loads(str(z['parts'])):
        if d in cfg.get('ignore', []): k = 'ok'
        else: k = 'hit' if c < -.02 else 'near' if c < want - .005 else 'mark' if d in hl else 'ok'
        seen.add(k); a.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=C[k], ec='white', lw=.5, alpha=.88, transform=t)); s = min(x1 - x0, y1 - y0)
        if k in ('hit', 'near') or s > 3.5: tx.append((k not in ('hit', 'near'), -s, d if k in ('ok', 'mark') else '%s %.2f mm' % (d, c), (x0 + x1) / 2, (y0 + y1) / 2, k))
    R = Affine2D().rotate_deg_around((E[0] + E[1]) / 2, (E[2] + E[3]) / 2, turn); used = []; mm = (w * G) / 92.                       # text size in mm at this scale
    for _, _, s, x, y, k in sorted(tx)[:60]:
        x, y = R.transform((x, y)); wd = len(s) * .64 * mm + 1.; free = lambda u, v: all(abs(u - p) > (wd + q) / 2 or abs(v - r) > 1.9 * mm for p, r, q in used)
        if k in ('ok', 'mark'):
            if free(x, y): used.append((x, y, wd)); a.text(x, y, s, fontsize=9, ha='center', va='center', color='white')
            continue
        for e in (2.6, -2.6, 4.8, -4.8, 7., -7., 9.2, -9.2, 11.4, -11.4):                  # beside the part, so that the red spot stays visible
            if free(x, y + e * mm): break
        used.append((x, y + e * mm, wd)); a.plot([x, x], [y, y + e * mm], color=C[k], lw=1); a.text(x, y + e * mm, s, fontsize=9, ha='center', va='center', color='#111', bbox=dict(fc='white', ec=C[k], pad=1.5))
    for s, x, y in cfg.get('labels', []): x, y = R.transform((-x if mirror else x, -y)); a.text(x, y, s, fontsize=13, ha='center', va='center', weight='bold', color='#111', bbox=dict(fc='white', ec='none', alpha=.85, pad=2))
    q = R.transform([(E[0], E[2]), (E[1], E[2]), (E[0], E[3]), (E[1], E[3])]); a.set_xlim(q[:, 0].min(), q[:, 0].max()); a.set_ylim(q[:, 1].min(), q[:, 1].max()); a.set_aspect('equal'); a.axis('off'); P = [p for p in json.loads(str(z['parts'])) if p[0] not in cfg.get('ignore', []) and p[1] < 90]; m = min(P, key=lambda p: p[1]) if P else None
    a.set_title(cfg.get('title') or 'Parts of this board over the other model, seen from above' + ('\nthe board is turned over here: LEFT AND RIGHT ARE EXCHANGED against the front view' if mirror else '') + ('' if not m else '\nsmallest clearance %.2f mm at %s, calculated from the 3D models' % (m[1], m[0])), loc='left', fontsize=14, weight='bold')
    L = [Line2D([], [], marker='s', ls='', ms=11, color=C[k], label=n) for k, n in (('hit', 'hits'), ('near', 'closer than %.2f mm' % want), ('mark', 'highlighted'), ('ok', 'free')) if k in seen] + [Line2D([], [], color='#111111', label='edge of this board')]; a.legend(handles=L, loc='upper center', bbox_to_anchor=(.5, 0), ncol=5, frameon=False, fontsize=12)
    f = pcblib.path('build', '3d', TAG + '_parts.png'); fig.savefig(f, bbox_inches='tight'); plt.close(fig); import look; look.remember_parts(f, TAG + '.json'); look.remember_parts(TAG + '_map.png', TAG + '.json'); print(f); print('NOW OPEN IT AND LOOK AT IT before you decide anything: which parts stand over something high, which free area could take them, what about cables, screws and fingers? (references/mechanics.md)'); return 0


def pic(cfg):
    import numpy as np, vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    from PIL import Image
    b, o = meshes(cfg); B, T, body, th = frame(cfg, b, o); col = b['rgb'].copy(); col[b['off'][body]:b['off'][body + 1]] = (22, 92, 60)

    def actor(T, rgb, plane=None):
        n = len(T); p = vtk.vtkPoints(); p.SetData(numpy_to_vtk(T.reshape(-1, 3).astype(np.float32), deep=1)); ids = np.empty((n, 4), np.int64); ids[:, 0] = 3; ids[:, 1:] = np.arange(3 * n).reshape(-1, 3); c = vtk.vtkCellArray(); c.ImportLegacyFormat(numpy_to_vtkIdTypeArray(ids.ravel(), deep=1)); d = vtk.vtkPolyData(); d.SetPoints(p); d.SetPolys(c); a = numpy_to_vtk(rgb, deep=1); d.GetCellData().SetScalars(a)
        m = vtk.vtkPolyDataMapper(); m.SetInputData(d); m.SetColorModeToDirectScalars()
        if plane: m.AddClippingPlane(plane)
        q = vtk.vtkActor(); q.SetMapper(m); q.GetProperty().SetAmbient(.35); q.GetProperty().SetDiffuse(.7); return q

    def shot(name, frm, up, plane=None, par=None):
        r = vtk.vtkRenderer(); r.SetBackground(1, 1, 1); r.AddActor(actor(T, o[1], plane)); r.AddActor(actor(B, col, plane)); w = vtk.vtkRenderWindow(); w.SetOffScreenRendering(1); w.SetMultiSamples(8); w.SetSize(1800, 1100); w.AddRenderer(r)
        A = B.reshape(-1, 3); lo, hi = A.min(0), A.max(0); c = (lo + hi) / 2; L = float(np.linalg.norm(hi - lo)); k = r.GetActiveCamera(); k.SetFocalPoint(*map(float, c)); k.SetPosition(*[float(c[i] + frm[i] * L * 2.4) for i in range(3)]); k.SetViewUp(*up); k.SetViewAngle(28)
        if par: k.ParallelProjectionOn(); k.SetParallelScale(par)
        lt = vtk.vtkLightKit(); lt.AddLightsToRenderer(r); r.ResetCameraClippingRange(); w.Render(); g = vtk.vtkWindowToImageFilter(); g.SetInput(w); g.ReadFrontBufferOff(); g.Update(); v = g.GetOutput(); d = v.GetDimensions(); f = pcblib.path('build', '3d', '%s_%s.png' % (TAG, name)); Image.fromarray(vtk_to_numpy(v.GetPointData().GetScalars()).reshape(d[1], d[0], -1)[::-1, :, :3].copy()).save(f); print(f)
    shot('above', (-.6, -.55, .6), (0, 0, 1)); shot('below', (-.5, -.5, -.7), (0, 0, 1)); shot('side', (-1, 0, .06), (0, 0, 1)); m = cfg.get('face', 'bottom') != 'bottom'
    for ax, v in cfg.get('sections', []):
        p = vtk.vtkPlane(); x = -v if m and ax == 'x' else v if ax == 'x' else -v; p.SetOrigin(*((x, 0, 0) if ax == 'x' else (0, x, 0))); p.SetNormal(*((1, 0, 0) if ax == 'x' else (0, 1, 0))); A = B.reshape(-1, 3); w = np.ptp(A[:, 1] if ax == 'x' else A[:, 0]); shot('cut_%s%g' % (ax, v), (-1, 0, 0) if ax == 'x' else (0, -1, 0), (0, 0, 1), p, float(w) * .32)


def part_heights(cfg):
    import numpy as np
    own = pcblib.path('build', '3d', 'board.step')
    if os.path.exists(own): from step2mesh import convert; convert(own, own[:-5] + '.npz')
    elif not os.path.exists(own[:-5] + '.npz'): sys.exit('run `epcb.py step` first')
    b = own_boxes(cfg, dict(np.load(own[:-5] + '.npz'))); Q = {}
    for i, n in enumerate(b['names']):
        q = b['tri'][b['off'][i]:b['off'][i + 1]].reshape(-1, 3)
        if len(q): Q.setdefault(str(n).split('/')[-1].split('=>')[0][-24:], []).append((q.min(0), q.max(0)))
    Q = {n: (np.min([u for u, _ in v], 0), np.max([w for _, w in v], 0)) for n, v in Q.items()}; body = max(Q, key=lambda n: float(np.prod(Q[n][1][:2] - Q[n][0][:2]))); lo, hi = Q[body][0][2], Q[body][1][2]; print('board %.2f mm thick' % (hi - lo))
    for n, (u, v) in sorted(Q.items(), key=lambda t: -max(t[1][1][2] - hi, lo - t[1][0][2])):
        if n != body: print('%-24s above the top %5.2f  below the bottom %5.2f mm   x %.1f..%.1f  y %.1f..%.1f' % (n, max(0, v[2] - hi), max(0, lo - u[2]), u[0], v[0], -v[1], -u[1]))
    return bool(cfg.get('_miss'))


def main(a):
    global TAG
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'setup': return setup()
    if a and a[0] == '-c': TAG = os.path.splitext(os.path.basename(a[1]))[0]; a = a[2:]
    if a and a[0] == 'room':
        import glob, time
        if len(a) >= 5:
            q = [float(v) for v in a[1:5]]; R = rooms()
            if not R: sys.exit('nothing measured yet: `fit3d.py room`')
            for s in ('top', 'bottom'): h = room_at(s, *q, R); print('%-6s %s' % (s, 'nothing described above it' if h > 1e6 else 'NOTHING FITS (%.2f mm)' % h if h <= 0 else 'parts up to %.2f mm' % h))
            return 0
        F = sorted(glob.glob(os.path.join(pcblib.root(), 'fit*.json')))
        if not F: sys.exit('no fit.json: describe what lies above, below and beside the board (mechanics.md)')
        for f in F:                                         # measured already with this file and this board? then only draw
            d = os.path.join(pcblib.root(), 'build', '3d'); q = os.path.join(d, os.path.basename(f)[:-5] + '_data.npz'); src = [f] + [w for w in (os.path.join(d, 'board.step'), os.path.join(d, 'board.npz')) if os.path.exists(w)]
            if not os.path.exists(q) or os.path.getmtime(q) < max(map(os.path.getmtime, src)): t0 = time.time(); subprocess.run([sys.executable, os.path.abspath(__file__), '-c', os.path.basename(f)], stdout=subprocess.DEVNULL); fresh(os.path.basename(f)[:-5], t0)
        return room_map()
    f = os.path.join(pcblib.root(), TAG + '.json'); cfg = settings(f)
    if a and a[0] == 'map': return parts_map(cfg)
    if a and a[0] == 'heights' and converted({}): return part_heights(cfg)
    import time
    t0 = time.time(); code = again(cfg, a)
    if code is not None and not a: fresh(TAG, t0)
    if code is not None: return parts_map(cfg) or code if not a and code in (0, 1) else code      # the CAD environment did the measuring, the drawing is done here
    import numpy as np
    if a and a[0] == 'heights': return part_heights(cfg)
    if a and a[0] == 'look':
        from step2mesh import convert
        d = pcblib.path('build', '3d', os.path.splitext(os.path.basename(a[1]))[0] + '.npz'); convert(os.path.abspath(a[1]), d); z = np.load(d); R = []
        for i, n in enumerate(z['names']):
            q = z['tri'][z['off'][i]:z['off'][i + 1]].reshape(-1, 3)
            if len(q): R.append((float(np.prod(np.ptp(q, axis=0) + .1)), str(n)[-60:], q.min(0), q.max(0)))
        for v, n, lo, hi in sorted(R, key=lambda t: -t[0])[:25]: print('x %7.2f..%7.2f  y %7.2f..%7.2f  z %7.2f..%7.2f  %s' % (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], n))
        return 0
    if not cfg: sys.exit('no ' + TAG + '.json in the project folder, see templates/fit.json')
    if a and a[0] == 'pic': return pic(cfg)
    bad = clear(cfg)
    if not os.environ.get('EPCB_CAD'): parts_map(cfg)
    return bad


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
