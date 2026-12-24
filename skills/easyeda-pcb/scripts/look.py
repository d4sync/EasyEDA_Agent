"""Which real pictures of this board still have to be opened and judged? Checks prove rules, only a look shows whether the layout is good.
Every topic counts: schematic, placement, routing on every layer, current, heat, behaviour over time, mechanical fit.

  look.py                       what is still open: no picture yet / the board has changed there since / nobody wrote down what they saw
  look.py make [topic ...]      take the missing and outdated pictures (EasyEDA pictures, heat and current drawings, fit pictures); topic = first word(s), e.g. placement
  look.py note <picture> "what I saw -> what I decided"      after you have OPENED the picture; goes to docs/looked.md
  look.py note notes.json       the same for several pictures: {"L1_0_0_30_24.png": "text", ...}, one text per picture, each about that picture
A note belongs to the state of the board in the picture. Change copper or parts there, and the picture and the note are out of date: look again.
Write what can be seen and where: "VBUS area narrows to about 1 mm at (12,8) -> widened to 2.5 mm", not "looks good"."""
import glob, hashlib, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
OUTER, WORDS = (30., 24.), 6


def state(B, box=None, layer=None):
    """fingerprint of the copper and the parts in a region (all of the board without a box)"""
    from shapely.geometry import LineString, Point, box as rect
    v = rect(*box) if box else None; out = []
    for t in B.copper():
        if layer and t[0] != 'V' and B.names[t[2]] != layer: continue
        g = LineString([t[4], t[5]]) if t[0] == 'T' else Point(t[4]) if t[0] == 'V' else t[4]
        if v is None or g.intersects(v): out.append((t[0], t[1] or '', t[2], round(float(t[3] or 0), 3), [round(q, 2) for q in g.bounds], round(g.length, 1)))
    out += [(c[0], c[1], round(c[2], 2), round(c[3], 2), c[4], c[9]) for c in B.d['comp'] if v is None or v.intersects(Point(c[2], c[3]).buffer(1))]
    return hashlib.sha1(json.dumps(sorted(map(str, out))).encode()).hexdigest()[:10]


def sig(*files):
    """fingerprint of input files: other numbers in sim.json or fit.json make a new picture necessary"""
    t = b''.join(open(os.path.join(pcblib.root(), f), 'rb').read().replace(b'\r', b'') for f in files if os.path.exists(os.path.join(pcblib.root(), f))); return '-' + hashlib.sha1(t).hexdigest()[:6]


def index(): f = pcblib.path('build', 'pictures.json'); return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}


def forget(start):
    """pictures that no longer show the truth, for example photos after the silkscreen was changed"""
    I = index(); J = {k: v for k, v in I.items() if not k.startswith(start)}; json.dump(J, open(pcblib.path('build', 'pictures.json'), 'w', encoding='utf-8'), indent=0)
    if start == 'photo_': json.dump({'silkscreen changed': time.strftime('%Y-%m-%d %H:%M:%S')}, open(pcblib.path('build', 'silk.json'), 'w'))      # the parts are the same, yet the photo has to be judged again


def remember(file, box=None, layer=None, *files):
    """called by every tool that makes a picture of the board"""
    try: I = index(); I[os.path.basename(file)] = [state(pcblib.Board(), box, layer) + (sig(*files) if files else ''), time.strftime('%Y-%m-%d %H:%M')]; json.dump(I, open(pcblib.path('build', 'pictures.json'), 'w', encoding='utf-8'), indent=0)
    except Exception as e: print('note: the picture was not registered (%s)' % e, file=sys.stderr)


def room_state(B, fit): return 'r' + hashlib.sha1(repr([round(v, 1) for v in B.outline.bounds] + [round(B.outline.area, 1), len(B.holes)]).encode()).hexdigest()[:7] + sig(fit)


def remember_room(file, fit):
    """height that is left for parts: depends on the outline and on what lies around the board, not on the parts"""
    I = index(); I[os.path.basename(file)] = [room_state(pcblib.Board(), fit), time.strftime('%Y-%m-%d %H:%M')]; json.dump(I, open(pcblib.path('build', 'pictures.json'), 'w', encoding='utf-8'), indent=0)


def tasks():
    """[(topic, picture path below build/, state now, how to make it)]"""
    B = pcblib.Board(); R = pcblib.root(); here = lambda *p: os.path.exists(os.path.join(R, *p)); x0, y0, x1, y1 = B.outline.bounds; T = []; whole = state(B) + sig('sim.json'); num = lambda v: float('%.1f' % v)
    for f in sorted(glob.glob(os.path.join(R, 'build', 'sch', '*.png'))): T.append(('schematic', os.path.relpath(f, os.path.join(R, 'build')), hashlib.sha1(open(f, 'rb').read()).hexdigest()[:10], None))
    if not T: T.append(('schematic', os.path.join('sch', '(all pages).png'), '-', '`sch_build.py png <title of the page>`'))
    parts = hashlib.sha1(json.dumps(sorted(map(str, ([c[0], c[1], round(c[2], 2), round(c[3], 2), c[4]] for c in B.d['comp'])))).encode()).hexdigest()[:10]
    for s in ('top', 'bottom'): T.append(('placement, 3D', os.path.join('shots', 'photo_%s.png' % s), parts + (sig('build/silk.json') if here('build', 'silk.json') else ''), ['photo', s]))
    nx, ny = max(1, math.ceil((x1 - x0) / OUTER[0])), max(1, math.ceil((y1 - y0) / OUTER[1])); w, h = (x1 - x0) / nx, (y1 - y0) / ny; names = [B.names[l] for l in B.layer_ids]
    for l in (names[0], names[-1]):
        for j in range(ny):
            for i in range(nx): b = (num(x0 + i * w - .5), num(y0 + j * h - .5), num(x0 + (i + 1) * w + .5), num(y0 + (j + 1) * h + .5)); T.append(('routing ' + l, os.path.join('shots', '%s_%g_%g_%g_%g.png' % (l, *b)), state(B, b, l), ['shot', l] + ['%g' % v for v in b]))
    for l in names[1:-1]: T.append(('inner layer ' + l, os.path.join('shots', l + '_full.png'), state(B, None, l), ['shot', l]))
    side = 'bottom' if sum(c[1] == 2 for c in B.d['comp']) * 2 > len(B.d['comp']) else 'top'; sim = json.load(open(os.path.join(R, 'sim.json'), encoding='utf-8')) if here('sim.json') else {}
    for k, d in (('flow', sim.get('flow') or {}), ('heat', (sim.get('heat') or {}).get('cases') or {})):
        for n in d: T.append(({'flow': 'current', 'heat': 'heat'}[k], os.path.join('sim', '%s_%s_%s.png' % (k, n, side)), whole, [k, n, side]))
    for n in [*(sim.get('time') or {}), *(sim.get('charge') or {})]: T.append(('behaviour over time', os.path.join('sim', 'time_%s.png' % n), whole, ['time', n]))
    if not sim: T.append(('current and heat', os.path.join('sim', '(none).png'), '-', 'write sim.json (templates/sim.json), then `flow.py`, `heat.py`, `overlay.py`'))
    fits = sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(R, 'fit*.json')))                    # one file per side of the board
    for c in fits: T += [('mechanical fit', os.path.join('3d', c + f), parts + sig(c + '.json'), ['fit', c]) for f in ('_parts.png', '_map.png')]
    for c in fits: T.append(('room for parts', os.path.join('3d', c + '_room.png'), room_state(B, c + '.json'), ['room']))
    if not fits: T.append(('mechanical fit', os.path.join('3d', '(none).png'), '-', 'write fit.json: what lies above, below and beside this board? boxes are enough (mechanics.md)'))
    return T


def notes():
    f = os.path.join(pcblib.root(), 'docs', 'looked.md'); N = {}
    if os.path.exists(f):
        for l in open(f, encoding='utf-8'):
            c = [q.strip() for q in l.strip().strip('|').split('|')]
            if len(c) >= 4 and c[1].endswith('.png'): N[c[1]] = c[2]
    return N


def status():
    I, N, out = index(), notes(), []
    for topic, f, now, how in tasks():
        n = os.path.basename(f); there = os.path.exists(pcblib.path('build', f)); was = now if topic == 'schematic' else {'placement, 3D': I.get(n + '#parts', [None])[0], 'mechanical fit': I.get(n + '#parts', [None])[0]}.get(topic, I.get(n, [None])[0])
        out.append((topic, f, now, how, 'NO PICTURE' if not there or now == '-' else 'OUTDATED' if was != now else 'NOT LOOKED AT' if N.get(n) != now else 'ok'))
    return out


def parts_state():
    B = pcblib.Board(); return hashlib.sha1(json.dumps(sorted(map(str, ([c[0], c[1], round(c[2], 2), round(c[3], 2), c[4]] for c in B.d['comp'])))).encode()).hexdigest()[:10]


def remember_parts(file, *files):
    """for pictures in which only the places of the parts matter"""
    try: I = index(); f = [q for q in files if q != 'build/silk.json' or os.path.exists(pcblib.path('build', 'silk.json'))]; I[os.path.basename(file) + '#parts'] = [parts_state() + (sig(*f) if f else ''), time.strftime('%Y-%m-%d %H:%M')]; json.dump(I, open(pcblib.path('build', 'pictures.json'), 'w', encoding='utf-8'), indent=0)
    except Exception as e: print('note: the picture was not registered (%s)' % e, file=sys.stderr)


def background(*sides):
    """heat, current and close-ups are drawn on the photo: it has to show the present copper, not that of the day the parts were placed"""
    import epcb
    for s in sides:
        n = 'photo_%s.png' % s
        if not os.path.exists(pcblib.path('build', 'shots', n)) or index().get(n + '#copper', [None])[0] != state(pcblib.Board()): epcb.photo(s)


def make(topics=()):
    """EasyEDA does one thing at a time; the calculations run beside it"""
    import subprocess, epcb
    here = os.path.dirname(os.path.abspath(__file__)); cmd = lambda *c: [sys.executable, os.path.join(here, c[0]), *c[1:]]; run = lambda *c: subprocess.run(cmd(*c), cwd=pcblib.root()).returncode
    todo = [(t, f, how, s) for t, f, now, how, s in status() if s in ('NO PICTURE', 'OUTDATED') and how and (not topics or t.startswith(tuple(topics)))]; [print('%s: %s' % (t, how)) for t, f, how, s in todo if isinstance(how, str)]; todo = [q for q in todo if isinstance(q[2], list)]
    sim = [q[2] for q in todo if q[2][0] in ('flow', 'heat')]; calc = None
    if sim:
        if run('epcb.py', 'gerber'): print('no Gerbers, so no current and heat pictures'); sim = []
        else: calc = subprocess.Popen(cmd('flow.py'), cwd=pcblib.root())
    for t, f, how, s in todo:
        if how[0] == 'photo': run('epcb.py', *how)
    if sim: background(*dict.fromkeys(q[2] for q in sim))
    for l in dict.fromkeys(q[2][1] for q in todo if q[2][0] == 'shot'):                 # many areas of one layer: one picture of the whole layer, cut into pieces
        b = [tuple(map(float, q[2][2:])) for q in todo if q[2][:2] == ['shot', l] and len(q[2]) > 2]
        if len(b) in (1, 2) and not any(q[2] == ['shot', l] for q in todo): [epcb.shot([l] + ['%g' % v for v in t]) for t in b]
        else: epcb.shot([l], b)
    for q in todo:
        if q[2][0] == 'time': run('transient.py', q[2][1])
    fit = list(dict.fromkeys(q[2][1] for q in todo if q[2][0] == 'fit'))
    room = any(q[2][0] == 'room' for q in todo)
    if fit or room: run('epcb.py', 'step')
    for c in fit: run('fit3d.py', '-c', c + '.json')
    if room: run('fit3d.py', 'room')
    if calc:
        t0 = os.path.getmtime(pcblib.path('build', 'gerber')) - 1; calc.wait()                     # exit code 1 can also mean "over the limit", and then the picture matters most
        if any(q[0] == 'heat' for q in sim): run('heat.py')
        for q in sim:
            f = pcblib.path('build', 'sim', '%s_%s.npz' % (q[0], q[1]))
            if os.path.exists(f) and os.path.getmtime(f) > t0: run('overlay.py', *q)
            else: print('%s %s: the calculation gave no result, no picture' % (q[0], q[1]))


def note(a):
    J = json.load(open(a[0], encoding='utf-8')) if len(a) == 1 else {a[0]: ' '.join(a[1:])}; S = {os.path.basename(f): (t, now, s) for t, f, now, how, s in status()}; bad = 0; f = pcblib.path('docs', 'looked.md'); L = []; texts = {}
    for n, text in J.items():
        n = os.path.basename(n); hit = [k for k in S if k == n] or [k for k in S if n in k]; text = ' '.join(str(text).split()).replace('|', '/')
        if len(hit) != 1: print('%s: %s' % (n, 'fits several pictures: %s' % hit[:6] if hit else 'not one of the pictures to look at (see `look.py`)')); bad += 1; continue
        t, now, s = S[hit[0]]
        if s in ('NO PICTURE', 'OUTDATED'): print('%s: %s, make a new one and open that' % (hit[0], s.lower())); bad += 1; continue
        if len(text.split()) < WORDS: print('%s: say what can be seen and what follows from it' % hit[0]); bad += 1; continue
        if text in texts: print('%s: the same words as for %s; each picture shows something else' % (hit[0], texts[text])); bad += 1; continue
        texts[text] = hit[0]; L.append('| %s | %s | %s | %s |' % (time.strftime('%Y-%m-%d %H:%M'), hit[0], now, text))
    if L:
        new = not os.path.exists(f)
        with open(f, 'a', encoding='utf-8', newline='\n') as o: o.write(('# What was seen in the pictures\n\nWritten by `look.py note`. The third column is the state of the board in the picture.\n\n| when | picture | state | seen -> decided |\n|---|---|---|---|\n' if new else '') + '\n'.join(L) + '\n')
    print('%d notes written, %d refused' % (len(L), bad)); return bad


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'make': make(a[1:])
    elif a and a[0] == 'note': return note(a[1:])
    S = status(); O = [s for s in S if s[4] != 'ok']; last = None
    for topic, f, now, how, s in O:
        if topic != last: print(topic); last = topic
        print('   %-14s build/%s%s' % (s, f.replace(os.sep, '/'), '   ' + how if isinstance(how, str) else ''))
    print('%d of %d pictures looked at and judged%s' % (len(S) - len(O), len(S), '' if not O else '. Open the others one by one, then `look.py note`')); return len(O)


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
