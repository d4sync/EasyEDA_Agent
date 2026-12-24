"""Prepares a review round for a team of agents: one folder with everything they need, so that nobody has to touch EasyEDA.

  review_pack.py <round name> [area name x0 y0 x1 y1 ...]     e.g.  review_pack.py r1 charger 10 5 40 30  usb 0 30 25 50
Normally `review.py start` calls this. By itself it is useful to give the folder to somebody outside.
Makes build/review/<round>/: BRIEF.md (fill in the marked lines), netlist.txt, netlist.json, documents, board.json, gerber/, audit/, sim/ and img/ with real
pictures of every area on every layer. Without areas the board is cut into tiles of about 40 mm. Then follow references/review-team.md."""
import glob, math, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import epcb, pcblib


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    pack(a[0], a[1:])


def pack(name, areas=()):
    a = [name, *areas]; R = os.path.dirname(pcblib.path('build', 'review', a[0], 'x')); B = pcblib.Board(); x0, y0, x1, y1 = B.outline.bounds; A = [(a[i], *map(float, a[i + 1:i + 5])) for i in range(1, len(a) - 4, 5)]
    if os.path.exists(os.path.join(R, 'BRIEF.md')): sys.exit(R + ' already exists: take a new round name, old rounds are the record')
    if not A: nx, ny = max(1, math.ceil((x1 - x0) / 40)), max(1, math.ceil((y1 - y0) / 40)); w, h = (x1 - x0) / nx, (y1 - y0) / ny; A = [('tile_%s%d' % ('ABCDEFGH'[i], j + 1), x0 + i * w - 1, y0 + j * h - 1, x0 + (i + 1) * w + 1, y0 + (j + 1) * h + 1) for i in range(nx) for j in range(ny)]
    os.makedirs(os.path.join(R, 'img')); L = [B.names[i] for i in B.layer_ids]
    for n, *b in A:
        epcb.shot([','.join(L)] + ['%.2f' % v for v in b])
        for l in L: shutil.move(pcblib.path('build', 'shots', '%s_%g_%g_%g_%g.png' % (l, *[float('%.2f' % v) for v in b])), os.path.join(R, 'img', '%s_%s.png' % (n, l)))
    for f in ('netlist.txt', 'netlist.json', 'board.json'):
        if os.path.exists(pcblib.path('build', f)): shutil.copy(pcblib.path('build', f), R)
    os.makedirs(os.path.join(R, 'docs')); src = [f for q in ('spec.md', 'sim.json', 'fit*.json', os.path.join('docs', '*.md'), os.path.join('docs', 'datasheets', '*.*')) for f in glob.glob(os.path.join(pcblib.root(), q))]
    for f in src:
        if os.path.basename(f) not in ('looked.md', 'accepted.md', 'review.md', 'layout.md'): shutil.copy(f, os.path.join(R, 'docs'))      # what others saw, accepted or decided shall not lead the reviewers
    for d, s in (('gerber', ('build', 'gerber', 'x')), ('audit', ('build', 'audit')), ('sim', ('build', 'sim')), ('fit', ('build', '3d')), ('close', ('build', 'layout'))):
        if os.path.isdir(os.path.join(pcblib.root(), *s)): shutil.copytree(os.path.join(pcblib.root(), *s), os.path.join(R, d), ignore=shutil.ignore_patterns('*.npz', '*.step'))
    import layout
    with open(os.path.join(R, 'measured.txt'), 'w', encoding='utf-8') as o: o.write('Measured on the copper by layout.py, no verdict. Distances from edge to edge.\n\n' + '\n'.join('%s (%.1f, %.1f) %s: %s' % (c[0], c[2], c[3], 'bottom' if c[1] == 2 else 'top', layout.measure(B, c, pcblib.config())) for c in layout.parts(B)) + '\n')
    T = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates'); fill = {'@NAME@': str(pcblib.config().get('name')), '@DATE@': time.strftime('%Y-%m-%d'), '@ROUND@': a[0], '@SIZE@': '%.0f x %.0f mm' % (x1 - x0, y1 - y0), '@LAYERS@': '%d layers' % len(L), '@PARTS@': str(len(B.d['comp'])), '@AREAS@': '; '.join('%s %.0f,%.0f,%.0f,%.0f' % t for t in A), '@FOLDER@': R.replace('\\', '/'), '@SCRIPTS@': os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')}
    for f in ('BRIEF.md',):
        t = open(os.path.join(T, f), encoding='utf-8').read()
        for k, v in fill.items(): t = t.replace(k, v)
        open(os.path.join(R, f), 'w', encoding='utf-8').write(t)
    print(R, '%d areas, %d pictures. Fill in the lines marked with << >> in BRIEF.md, then start the reviewers.' % (len(A), len(glob.glob(os.path.join(R, 'img', '*.png'))))); return R


if __name__ == '__main__': main(sys.argv[1:])
