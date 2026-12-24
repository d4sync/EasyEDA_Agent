"""The layout walk: placement and copper of every chip, plug, coil, transistor and crystal, judged one by one on real close-up pictures.
Rule checks say that a layout is allowed, this says whether it is good. The schematic is only the order; the copper is what gets built.

  layout.py                    measures each part on the board: capacitor distance, copper and vias, return path, current, temperature, height above or below it;
                               updates docs/layout.md, says which judgements are missing
  layout.py shots [ref ...]    real pictures: one per part, build/layout/<ref>.png = top copper | bottom copper | 3D photo of the same place
  layout.py judge U1 "text"    after you have OPENED the picture; also `judge file.json` with {"U1": "text", ...}
A judgement names what is good or bad about loop, return path and EMC, width, vias, heat, neighbours, room for hand and plug, with at least one place "(x, y)", and what follows from it.
It belongs to the copper in the picture: when copper or parts change within 3 mm, that part (and only that one) has to be judged again."""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import look, pcblib
ROUND, WORDS = 3., 12
FILE = ('docs', 'layout.md')


def parts(B):
    """[component] worth a look of its own"""
    n = {}
    for p in B.pads: n[p[0]] = n.get(p[0], 0) + 1
    big = lambda r: re.match(r'(U|IC|J|CN|USB|L|Q|Y|X|T|K|M)\d', r) or n.get(r, 0) >= 4 and not re.match(r'(R|C|RN|TP|MH|H|SW|S|D|LED)\d', r)
    return sorted((c for c in B.d['comp'] if big(c[0])), key=lambda c: (re.sub(r'\d', '', c[0]), int(re.sub(r'\D', '', c[0]) or 0)))


def region(B, c): x0, y0, x1, y1 = B.outline.bounds; f = lambda v: float('%.1f' % v); return (f(max(c[5] - ROUND, x0 - 2)), f(max(c[6] - ROUND, y0 - 2)), f(min(c[7] + ROUND, x1 + 2)), f(min(c[8] + ROUND, y1 + 2)))


def measure(B, c, cfg):
    """facts from the copper, no verdict"""
    from shapely.geometry import LineString, Point, box
    from shapely.ops import unary_union
    ref = c[0]; mine = [p for p in B.pads if p[0] == ref and p[2]]; ground = {cfg['rules'].get('plane_net', 'GND'), *(cfg.get('ground_nets') or [])}; power = [n for n in dict.fromkeys(p[2] for p in mine) if n in (cfg.get('power_nets') or [])]; fast = [n for n in dict.fromkeys(p[2] for p in mine) if n in (cfg.get('fast_nets') or [])]
    cu = B.copper(); vias = [(t[1], Point(t[4]), t[4]) for t in cu if t[0] == 'V']; out = []; caps = {}
    for p in B.pads:
        if re.match(r'C\d', p[0] or ''): caps.setdefault(p[0], []).append(p)
    for n in power:
        P = unary_union([p[4] for p in mine if p[2] == n]); L = {p[3] for p in mine if p[2] == n}; near = sorted((P.distance(q[4]), k) for k, Q in caps.items() if any(q[2] in ground for q in Q) for q in Q if q[2] == n)
        w = [t[3] for t in cu if t[0] == 'T' and t[1] == n and (12 in L or t[2] in L) and LineString([t[4], t[5]]).buffer(.01).intersects(P)]; area = any(t[0] in 'FP' and t[1] == n and (12 in L or t[2] in L) and t[4].intersects(P) for t in cu); nv = sum(v[0] == n and P.distance(v[1]) < 2 for v in vias)
        out.append('%s: %s, %s%s, %d vias within 2 mm' % (n, 'capacitor %s %.1f mm away' % (near[0][1], near[0][0]) if near and near[0][0] < 15 else 'NO capacitor within 15 mm', 'area' if area else 'no area', ', tracks %s mm' % '/'.join('%g' % q for q in sorted(set(round(float(q), 2) for q in w))) if w else '', nv))
    G = [p for p in mine if p[2] in ground]
    if G: far = [p[1] for p in G if p[3] != 12 and not any(v[0] == p[2] and p[4].distance(v[1]) < 1.5 for v in vias)]; out.append('ground: %d pads, %d vias within 1.5 mm%s' % (len(G), sum(v[0] in ground and min(p[4].distance(v[1]) for p in G) < 1.5 for v in vias), ', NONE at pad ' + ', '.join(far[:6]) if far else ''))
    for n in fast:
        V = [v for v in vias if v[0] == n]; bad = [v[2] for v in V if not any(g[0] in ground and g[1].distance(v[1]) < 1.5 for g in vias)]; out.append('%s: %.1f mm, %d layer changes%s' % (n, sum(LineString([t[4], t[5]]).length for t in cu if t[0] == 'T' and t[1] == n), len(V), ', NO ground via beside ' + ', '.join('(%.1f, %.1f)' % v for v in bad[:3]) if bad else ''))
    r = box(*region(B, c)); hole = [(t[1], v) for t in cu if t[0] in 'FP' and t[1] in (cfg.get('power_nets') or []) for v in vias if v[0] != t[1] and v[1].within(r) and v[1].within(t[4])]
    if hole: out.append('foreign vias in the power area %s: %s' % (hole[0][0], ', '.join('%s (%.1f, %.1f)' % (v[0], *v[2]) for q, v in hole[:4])))
    out += simulated(B, c, mine); close = sorted((box(*c[5:9]).distance(box(*d[5:9])), d[0]) for d in B.d['comp'] if d[0] != ref and d[1] == c[1]); out.append('nearest neighbours: ' + ', '.join('%s %.1f mm' % (d, q) for q, d in close[:3])); return '; '.join(out)


def simulated(B, c, mine):
    """current density, temperature and height at this part, from the last flow.py, heat.py and fit3d.py"""
    import glob
    import numpy as np
    out = []; x0, y0, x1, y1 = c[5] - .5, c[6] - .5, c[7] + .5, c[8] + .5; cut = lambda a, X, Y, g: a[..., max(0, int((y0 - Y) / g)):int((y1 - Y) / g) + 1, max(0, int((x0 - X) / g)):int((x1 - X) / g) + 1]; pick = lambda q: sorted(glob.glob(os.path.join(pcblib.root(), 'build', *q))); name = lambda f, k: os.path.basename(f)[len(k):-4]
    F = []; H = []
    for f in pick(('sim', 'flow_*.npz')):
        z = np.load(f)
        if 'G' in z.files: j = cut(z['J'], float(z['X0']), float(z['Y0']), float(z['G'])); j.size and F.append((float(j.max()), name(f, 'flow_')))
    for f in pick(('sim', 'heat_*.npz')):
        z = np.load(f); t = cut(z['t'], float(z['X0']), float(z['Y0']), float(z['g'])); P = json.loads(str(z['parts'])); t.size and H.append((float(t.max()), P.get(c[0], [None])[0], name(f, 'heat_')))
    if F and max(F)[0] > .05: out.append('current up to %.1f A per mm (%s)' % max(F))
    if H: h = max(H, key=lambda q: q[0]); out.append('board %.0f C%s (%s, calculated)' % (h[0], ', chip %.0f C' % h[1] if h[1] else '', h[2]))
    for f in pick(('3d', '*_data.npz')):
        near = {p[0]: p[1] for p in json.loads(str(np.load(f)['parts']))}.get(c[0])
        if near is not None and near < 90: out.append('%.1f mm to what lies over it (%s)' % (near, os.path.basename(f)[:-9]))
    return out


def written():
    f = pcblib.path(*FILE); W = {}
    if os.path.exists(f):
        for l in open(f, encoding='utf-8'):
            k = [q.strip() for q in l.strip().strip('|').split('|')]
            if len(k) >= 5 and re.match(r'[A-Z]+\d+$', k[0]): W[k[0]] = (k[3], k[4])
    return W


def rows(B=None):
    """[(ref, component, region, state, valid judgement or '', old judgement)]"""
    B = B or pcblib.Board(); W = written(); R = []
    for c in parts(B): b = region(B, c); s = look.state(B, b); o = W.get(c[0], ('', '')); ok = o[0] == s and o[1] and not o[1].startswith('(before:'); R.append((c[0], c, b, s, o[1] if ok else '', '' if ok else re.sub(r'^\(before: (.*)\)$', r'\1', o[1])))
    return R


def save(R, B):
    cfg = pcblib.config(); f = pcblib.path(*FILE)
    with open(f, 'w', encoding='utf-8', newline='\n') as o:
        o.write('# Layout walk\n\nWritten by `layout.py`. Every line was judged on the real picture build/layout/<part>.png. An empty or "(before: ...)" judgement is missing: the copper there is new. Distances from edge to edge, calculated on the board.\n\n| part | place | measured on the copper | state | judged |\n|---|---|---|---|---|\n')
        for ref, c, b, s, t, old in R: o.write('| %s | (%.1f, %.1f) %s | %s | %s | %s |\n' % (ref, c[2], c[3], 'bottom' if c[1] == 2 else 'top', measure(B, c, cfg).replace('|', '/'), s, t or ('(before: %s)' % old if old else '')))


def pictures(R):
    """parts whose close-up is missing or older than the copper"""
    I = look.index(); return [r for r in R if not os.path.exists(pcblib.path('build', 'layout', r[0] + '.png')) or I.get('layout/' + r[0], [None])[0] != r[3]]


def shots(refs=()):
    import epcb
    from PIL import Image, ImageDraw, ImageOps
    B = pcblib.Board(); R = [r for r in (rows(B) if refs else pictures(rows(B))) if not refs or r[0] in refs]; L = [B.names[1], B.names[2]]
    if not R: return print('all close-ups are up to date')
    look.background(*dict.fromkeys('bottom' if r[1][1] == 2 else 'top' for r in R))
    if len(R) < 3: [epcb.shot([l] + ['%g' % v for v in r[2]]) for l in L for r in R]
    else: [epcb.shot([l], [r[2] for r in R]) for l in L]
    I = look.index()
    for ref, c, b, s, *_ in R:
        T = [Image.open(pcblib.path('build', 'shots', '%s_%g_%g_%g_%g.png' % (l, *b))).convert('RGB') for l in L]; h = max(620, T[0].height); side = 'bottom' if c[1] == 2 else 'top'; f = pcblib.path('build', 'shots', 'photo_%s.png' % side)
        if os.path.exists(f):
            j = json.load(open(f[:-4] + '.json')); P = Image.open(f).convert('RGB'); P = ImageOps.mirror(P) if j['mirror'] else P; T.append(P.crop([round((v - o) * j['px']) for v, o in zip(b, (j['x0'], j['y0'], j['x0'], j['y0']))]))
        h = min(h, int(h * 2300 / max(1, sum(t.width * h / t.height for t in T)))); T = [t.resize((max(1, round(t.width * h / t.height)), h)) for t in T]; J = Image.new('RGB', (sum(t.width + 6 for t in T), h + 22), 'white'); x = 0
        for t, n in zip(T, ('%s  top copper %s' % (ref, L[0]), 'bottom copper %s, seen from the front' % L[1], 'photo of the %s side%s' % (side, ', mirrored to match' if side == 'bottom' else ''))): J.paste(t, (x, 22)); ImageDraw.Draw(J).text((x + 4, 5), n, fill=(0, 0, 0)); x += t.width + 6
        f = pcblib.path('build', 'layout', ref + '.png'); J.save(f); I = look.index(); I['layout/' + ref] = [s, time.strftime('%Y-%m-%d %H:%M')]; json.dump(I, open(pcblib.path('build', 'pictures.json'), 'w', encoding='utf-8'), indent=0); print(f, J.size, '<- open it and judge')


def fault(text):
    if len(text.split()) < WORDS: return 'say what is good or bad there and what follows from it, at least %d words' % WORDS
    if not re.search(r'\(\s*-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?\s*\)', text): return 'name at least one place as (x, y) in mm'


def judge(a):
    J = json.load(open(a[0], encoding='utf-8')) if len(a) == 1 else {a[0]: ' '.join(a[1:])}; B = pcblib.Board(); R = rows(B); old = {r[0] for r in pictures(R)}; seen = {r[4]: r[0] for r in R if r[4] and r[0] not in J}; bad = 0; new = {}
    for ref, t in J.items():
        t = ' '.join(str(t).split()).replace('|', '/'); why = 'no such chip, plug or coil on the board' if ref not in [r[0] for r in R] else fault(t) or ('no picture of the present copper: `layout.py shots`' if ref in old else None) or ('the same words as for %s' % seen[t] if t in seen else None)
        if why: print('%s: %s' % (ref, why)); bad += 1
        else: new[ref] = t; seen[t] = ref
    save([(*r[:4], new.get(r[0], r[4]), r[5]) for r in R], B); print('%d judged, %d refused' % (len(new), bad)); return bad


def need(B=None):
    return ['%s: %s' % (r[0], 'not judged' + (', the copper has changed since' if r[5] else '')) for r in rows(B) if not r[4]]


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'shots': return shots(a[1:])
    if a and a[0] == 'judge': return judge(a[1:])
    B = pcblib.Board(); R = rows(B); save(R, B); old = {r[0] for r in pictures(R)}; M = [r for r in R if not r[4]]
    for r in M: print('%-5s %s' % (r[0], 'NO PICTURE of the present copper' if r[0] in old else 'open build/layout/%s.png' % r[0]))
    print('%d of %d parts judged on their picture -> docs/layout.md%s' % (len(R) - len(M), len(R), '' if not M else '. `layout.py shots`, open them, `layout.py judge`')); return len(M)


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
