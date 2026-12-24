"""Files for ordering and building, made from the live board. Needs `epcb.py dump` and `epcb.py netlist`.

  fab.py bom            build/fab/bom.csv in the form JLCPCB reads (Comment, Designator, Footprint, LCSC), with a list of parts without a code
  fab.py pos            build/fab/positions.csv in the form JLCPCB reads (Designator, Mid X, Mid Y, Layer, Rotation)
  fab.py pdf            build/fab/assembly.pdf: where every part goes, one page per schematic page, pin 1 in red, seen as you see it while soldering
  fab.py points a.md    checks every "(x, y)" measuring point in a document against the real pads: a wrong point sends a probe to the wrong net
  fab.py all            bom, pos and pdf
The Gerber zip comes from `epcb.py gerber`. Uploading and paying is always left to the person who owns the board."""
import csv, glob, importlib.util, json, math, os, re, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
KEY = lambda s: [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.findall(r'\d+|\D+', s)]


def parts():
    f = pcblib.path('build', 'netlist.json')
    if not os.path.exists(f): sys.exit('run `epcb.py netlist` first')
    return {c['props']['Designator']: c['props'] for c in json.load(open(f, encoding='utf-8'))['components'].values() if c['props'].get('Designator')}


def bom():
    g = defaultdict(list); P = parts(); off = []
    for d, p in P.items(): (off if p.get('Add into BOM') == 'no' else g[(p.get('Supplier Part') or '', p.get('Value') or p.get('Manufacturer Part') or '')]).append(d)
    f = pcblib.path('build', 'fab', 'bom.csv')
    with open(f, 'w', encoding='utf-8-sig', newline='') as h:
        w = csv.writer(h); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Quantity', 'Manufacturer Part'])
        for (c, v), D in sorted(g.items(), key=lambda t: KEY(sorted(t[1], key=KEY)[0])): D.sort(key=KEY); p = P[D[0]]; w.writerow([v, ','.join(D), p.get('Supplier Footprint') or p.get('Footprint') or '', c, len(D), p.get('Manufacturer Part') or ''])
    print(f, '%d lines, %d parts; without a code: %s; not fitted: %s' % (len(g), sum(map(len, g.values())), [D for (c, v), D in g.items() if not c] or 'none', sorted(off, key=KEY) or 'none'))


def pos():
    import epcb
    epcb.js('open_pcb'); T = [r.split('\t') for r in epcb.js('pickplace').lstrip('\ufeff').splitlines() if r.strip()]; q = lambda s: s.strip().strip('"'); H = [q(h) for h in T[0]]; ix = lambda *n: next((H.index(k) for k in n if k in H), None); c = [ix('Designator'), ix('Mid X', 'Center-X(mm)'), ix('Mid Y', 'Center-Y(mm)'), ix('Layer'), ix('Rotation')]
    if None in c: sys.exit('the export has other columns than expected (EasyEDA update?): %s' % H)
    f = pcblib.path('build', 'fab', 'positions.csv')
    with open(f, 'w', encoding='utf-8', newline='') as h:
        w = csv.writer(h); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for r in T[1:]: v = [q(r[k]) for k in c]; w.writerow([v[0], v[1], v[2], 'Top' if v[3].upper().startswith('T') else 'Bottom', v[4]])
    print(f, '%d parts. Compare pin 1 of every chip in the preview of the factory before you order.' % (len(T) - 1))


def pages():
    out = {}
    def walk(o, f):
        if isinstance(o, dict):
            for k in ('des', 'ref', 'designator'):
                if isinstance(o.get(k), str): out[o[k]] = f
            for v in o.values(): walk(v, f)
        elif isinstance(o, (list, tuple)):
            for v in o: walk(v, f)
    for f in sorted(glob.glob(os.path.join(pcblib.root(), 'pages', '*.py'))):
        n = os.path.basename(f)[:-3]
        try: s = importlib.util.spec_from_file_location('page_' + n, f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); walk(m.PAGE, m.PAGE.get('name', n) if isinstance(m.PAGE, dict) else n)
        except Exception as e: print('page', n, 'not read:', e)
    return out


def cathodes():
    """{(part, pin)} of diodes and LEDs: pin 1 is the cathode in one library and the anode in the next, so the drawing names it"""
    f = pcblib.path('build', 'netlist.json'); o = set()
    for c in json.load(open(f, encoding='utf-8'))['components'].values() if os.path.exists(f) else ():
        d = str(c['props'].get('Designator') or ''); q = c.get('pinInfoMap') or {}
        if re.match(r'(D|LED|ZD)\d', d): o |= {(d, str(k)) for k, v in q.items() if str(v.get('name', '')).upper() in ('K', 'C', 'CATHODE', '-')}
    return o


def pdf():
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    B = pcblib.Board(); V = parts(); K = cathodes(); page = pages(); side = {c[0]: c[1] for c in B.d['comp']}; P = defaultdict(list); [P[p[0]].append(p) for p in B.pads if p[0]]; x0, y0, x1, y1 = B.outline.bounds; W, H = x1 - x0, y1 - y0; f = pcblib.path('build', 'fab', 'assembly.pdf'); n = 0
    with PdfPages(f) as out:
        for s in (1, 2):
            G = defaultdict(list); [G[page.get(d, 'all parts')].append(d) for d in P if side.get(d) == s]
            for t, D in sorted(G.items()):
                fig, ax = plt.subplots(figsize=(11.7, min(16.5, 11 * H / W + 1)), constrained_layout=True); mx = (lambda x: x0 + x1 - x) if s == 2 else (lambda x: x)
                for g in [B.outline.exterior] + list(B.outline.interiors) + [q.exterior for q in getattr(B.cuts, 'geoms', [B.cuts]) if not q.is_empty]: X, Y = g.xy; ax.plot([mx(x) for x in X], Y, color='#777', lw=.8)
                for d in P:
                    if side.get(d) != s: continue
                    on = d in D; no = V.get(d, {}).get('Add into BOM') == 'no'
                    for p in P[d]: X, Y = p[4].exterior.xy; ax.fill([mx(x) for x in X], Y, color=('#e34948' if str(p[1]) in ('1', 'A1') and len(P[d]) > 1 else '#ecc868') if on and not no else '#ececec', lw=0)
                    if not on: continue
                    for p in P[d]:
                        if (d, str(p[1])) in K: ax.text(mx(p[4].centroid.x), p[4].centroid.y, 'K', fontsize=max(5, min(12, 560 / max(W, H))), ha='center', va='center', weight='bold', color='black')
                    n += 1; X0, Y0, X1, Y1 = min(p[4].bounds[0] for p in P[d]), min(p[4].bounds[1] for p in P[d]), max(p[4].bounds[2] for p in P[d]), max(p[4].bounds[3] for p in P[d]); v = str(V.get(d, {}).get('Value') or ''); ax.text(mx((X0 + X1) / 2), (Y0 + Y1) / 2, d + ('\nNOT FITTED' if no else '\n' + v if v and d[0] in 'RCL' else ''), fontsize=max(4, min(9, 420 / max(W, H))), ha='center', va='center', rotation=90 if Y1 - Y0 > 1.2 * (X1 - X0) and len(P[d]) < 4 else 0, weight='bold', color='#101030')
                ax.set_title('%s side, %s (%d parts), seen from the %s. Red pad = pin 1, K = cathode' % ('Top' if s == 1 else 'Bottom', t, len(D), 'front' if s == 1 else 'back'), loc='left', fontsize=11); ax.set_aspect('equal'); ax.axis('off'); ax.set_xlim(x0 - 2, x1 + 2); ax.set_ylim(y1 + 2, y0 - 2); out.savefig(fig); plt.close(fig)
    print(f, n, 'parts')


def points(files):
    B = pcblib.Board(); bad = tot = 0
    for f in files:
        for n, l in enumerate(open(f, encoding='utf-8'), 1):
            for m in re.finditer(r'\((\d+\.\d+), ?(\d+\.\d+)\)', l):
                q = pcblib.Point(float(m[1]), float(m[2])); hit = [p for p in B.pads if p[4].distance(q) < .25]; tot += 1; w = re.search(r'\b([A-Z]{1,3}\d+)(?:\.(\w+)| pin (\w+))?$', l[max(0, m.start() - 40):m.start()].rstrip()); ok = bool(hit) and (not w or any((p[0] or p[1]) == w[1] and (not (w[2] or w[3]) or str(p[1]) == (w[2] or w[3])) for p in hit))
                if not hit and not (w and (w[2] or w[3])): ok = any((c[0] == w[1] if w else re.search(r'\b%s\b' % re.escape(c[0]), l)) and math.dist(c[2:4], (q.x, q.y)) < .5 for c in B.d['comp'] if c[0])      # "look at U2 (x, y)": the part itself, no probe
                if not ok: bad += 1; print('BAD %s:%d (%s, %s) here: %s' % (os.path.basename(f), n, m[1], m[2], ' '.join('%s.%s=%s' % p[:3] for p in hit[:3]) or 'no pad'), '| text says ' + w[0] if w else '')
    print('points %d, doubtful %d' % (tot, bad)); return bad


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    if a[0] == 'points': return points(a[1:])
    for k, g in (('bom', bom), ('pos', pos), ('pdf', pdf)):
        if a[0] in (k, 'all'): g()


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
