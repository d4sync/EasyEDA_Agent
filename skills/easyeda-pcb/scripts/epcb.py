"""Everything that talks to EasyEDA Pro (through its easyeda-pro CLI). Run it in the PCB project folder.

  init [name]            find the open session (or the one whose project name contains <name>) and write pcb.json
  new <NAME> [about]     create a local project (schematic + PCB), open it in a visible window and write pcb.json
  setup [setup.json]     board shape, holes, cut-outs, keep-outs, layer count, design rules, net classes, pairs (see templates/setup.json); run it again after a change
  open <file.eprj3>      open a project in a visible window, then init
  up                     after a break or a restart: find the window of this project again, or open the project
  js <file.js> [json|@file]   run a snippet; args are in __CLI__.args, config values are added as project, pcb, schematic
  part C1234 ... | part -s words     look parts up in the library (LCSC number, name, footprint)
  find [--stock] [-n 4] "words" "words" ...     many searches in one call, a line per search; --stock asks LCSC as well. For the parts of a whole block at once
  pins C1234 ...         symbol pins (number, name) and footprint pads of library parts, read this before writing a schematic page
  compat                 is this EasyEDA version the one the tools were tested with, and does every function they use still exist
  api [Class [method]] | api -s words      EasyEDA API reference, short form
  dump                   read the whole board into build/board.json (all offline tools use it)
  swap R17=C326733 C57=no C57=yes ...     other part number on the finished schematic, or not fitted / fitted; the part keeps its place, wires and copper.
                         Change pages/*.py as well (`sch_build.py update` does both)
  import                 take schematic changes into the PCB, list added and removed parts
  place <file.json>      [[ref, x, y, rotation, "top"|"bottom"], ...] in mm; designator texts keep their place
  netcheck               schematic page files (pages/*.py) against the pads on the board
  plan                   what a push would delete and create (reads the board, changes nothing)
  push                   make the board's copper equal to routes/, reload, compare again, run DRC, save
  drc                    reload the board and run EasyEDA's DRC
  extras [ibom]          build/fab/: IPC-D-356 net list; with `ibom` also the interactive BOM, a page for soldering and repair (about 60 MB)
  stackup                the physical layers as EasyEDA has them, compared with "stackup" in pcb.json
  mark x y [radius] | mark off     a ring on the canvas, to show the owner a place in the open window; nothing is written into the board
  gerber                 export Gerbers to build/gerber/
  shot [L4,L1] [x0 y0 x1 y1]     real pictures of the layers to build/shots/: the whole board, or one region with a mm scale
  shot3d out.png [x y scale [top|bottom]]     3D view, straight down on a point in mm
  photo top|bottom       straight 3D picture of a whole side, to scale (background for overlay.py)
  step [file]            3D model of the board to build/3d/board.step (for fit3d.py)
  netlist                build/netlist.json and a readable build/netlist.txt from the schematic
  save                   save the PCB"""
import base64, glob, io, json, math, os, re, subprocess, sys, tempfile, time, zipfile
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass


def cli(*a, timeout=120, again=False):
    exe = 'easyeda-pro'
    p = subprocess.run([exe, *a] if os.name != 'nt' else ['cmd', '/c', exe, *a], capture_output=True, timeout=timeout); t = p.stdout.decode('utf-8', 'replace')
    try: d, _ = json.JSONDecoder().raw_decode(t[t.index('{'):])
    except ValueError:
        if a[0] in ('session', 'doc') and not again: time.sleep(2); return cli(*a, timeout=timeout, again=True)       # only questions, nothing was changed: ask once more
        sys.exit('easyeda-pro gave no JSON: %s\nThe client was busy, or this call was cut off from outside (a short time limit around it?). It is not known how much of it ran: look at the state before you repeat it.' % (t + p.stderr.decode('utf-8', 'replace'))[:600])
    return d


def cfg():
    import pcblib; return pcblib.config()


def js(name, args=None, timeout=300, conf=None):
    """run a snippet with its arguments written into the file: no command-line length limit. Raises on any failure."""
    c = conf or cfg()
    if not c.get('session'): sys.exit('no EasyEDA window belongs to this folder yet: `epcb.py new NAME`, `epcb.py open FILE` or `epcb.py init NAME`')
    f = name if os.path.exists(name) else os.path.join(HERE, 'js', name + '.js')
    a = {'project': c.get('project'), 'pcb': c.get('pcb'), 'schematic': c.get('schematic'), **(args or {})}; src = open(f, encoding='utf-8').read().replace('__CLI__.args', 'ARGS__')
    fd, tmp = tempfile.mkstemp('.js'); os.close(fd); open(tmp, 'w', encoding='utf-8').write('const ARGS__ = %s;\n%s' % (json.dumps(a), src))
    try: d = cli('invoke', '--session', str(c['session']), '--code-file', tmp, '--timeout', str(int(timeout * 1000)), timeout=timeout + 30)
    finally: os.unlink(tmp)
    if not d.get('ok') and (d.get('error') or {}).get('code') == 'SESSION_NOT_FOUND' and conf is None:       # EasyEDA was restarted: nothing has run yet, so find the project again and repeat once
        up(); return js(name, args, timeout, cfg())
    if not d.get('ok'):
        e = d.get('error') or {}; sys.exit('%s failed: %s %s%s' % (os.path.basename(f), e.get('code'), str(e.get('message'))[:600], '\nsession gone? open the project and run `epcb.py init`' if 'SESSION' in str(e.get('code')) else ''))
    return d.get('value')


def init(want=None, file=None):
    S = [s for s in cli('session', 'list')['value'] if s['status'] == 'alive']; hit = []
    for s in S:
        if file and os.path.normcase(os.path.abspath(s.get('path') or '')) != os.path.normcase(os.path.abspath(file)): continue
        d = cli('invoke', '--session', s['sessionId'], '--code-file', os.path.join(HERE, 'js', 'info.js')); v = d.get('value')
        if d.get('ok') and v and (not want or want.lower() in v['name'].lower()): hit.append((s, v))
    if len(hit) != 1: sys.exit('%d open projects match%s: %s' % (len(hit), ' "%s"' % want if want else '', [(v['name'], s['path']) for s, v in hit] or 'open one with `epcb.py open <file.eprj3>`'))
    s, v = hit[0]; old = json.load(open('pcb.json', encoding='utf-8')) if os.path.exists('pcb.json') else {}
    if old.get('project') not in (None, v['project']): sys.exit('pcb.json here belongs to another project (%s); use a different folder' % old.get('name'))
    pcbs = [p[0] for p in v['pcbs']]; sch = [p[1] for p in v['schematics']]
    c = {'rules': {}, 'power_nets': [], **old, 'name': v['name'], 'project': v['project'], 'pcb': old.get('pcb') if old.get('pcb') in pcbs else pcbs[0] if pcbs else None, 'schematic': old.get('schematic') if old.get('schematic') in sch else sch[0] if sch else None, 'session': s['sessionId'], 'file': (s.get('path') or '').replace('\\', '/')}
    json.dump(c, open('pcb.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False); print('pcb.json: %s, session %s, PCBs %s, schematics %s' % (c['name'], c['session'], [p[1] for p in v['pcbs']], sch))


def up():
    c = cfg(); f = c.get('file'); S = [s for s in cli('session', 'list')['value'] if s['status'] == 'alive']; norm = lambda p: os.path.normcase(os.path.abspath(p or ''))
    w = next((s for s in S if s['sessionId'] == c.get('session')), None)
    if w:
        if not f and w.get('path'): import pcblib; q = os.path.join(pcblib.root(), 'pcb.json'); raw = json.load(open(q, encoding='utf-8')); raw['file'] = w['path'].replace('\\', '/'); json.dump(raw, open(q, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        return print('the window of %s is open' % c.get('name'))
    if f and os.path.exists(f): return open_file(f)                         # uses an open window if there is one
    init(c.get('name'))


def loaded(session, seconds=40):
    """wait until the project in a new window has its schematic and board"""
    for _ in range(seconds):
        time.sleep(1); d = cli('invoke', '--session', session, '--code-file', os.path.join(HERE, 'js', 'info.js')); v = d.get('value') or {}
        if d.get('ok') and v.get('pcbs') and v['schematics']: return True
    return False


def open_file(f, more=()):
    f = os.path.abspath(f); same = lambda s: s['status'] == 'alive' and os.path.normcase(os.path.abspath(s.get('path') or '')) == os.path.normcase(f)
    if not os.path.exists(f): sys.exit('no such file: ' + f)
    if not any(same(s) for s in cli('session', 'list')['value']):                       # already open: use that window
        d = cli('open', '--path', f, *more)
        if not d.get('ok'): sys.exit('EasyEDA did not open the file: %s' % json.dumps(d.get('error'))[:400])
        if not loaded(d['value']['sessionId']): print('note: this project has no schematic or no PCB yet, or it is still loading')
    init(file=f)


def new(name, about=''):
    if os.path.exists('pcb.json'): sys.exit('this folder already has a pcb.json')
    s = cli('open')['value']['sessionId']; time.sleep(3); v = js('new_project', {'name': name, 'about': about}, conf={'session': s}); cli('session', 'close', '--session', s, '--destroy')      # an empty window of our own, only used to create the project
    f = next((g for d in v['folders'] for g in glob.glob(os.path.join(d, name, name + '.eprj3')) + glob.glob(os.path.join(d, name + '.eprj3'))), None)
    if not f: sys.exit('project created (%s) but its file was not found in %s' % (v['project'], v['folders']))
    print(f); s = cli('open', '--path', f)['value']['sessionId']
    if not loaded(s, 30): js('first_board', {}, conf={'session': s})       # EasyEDA adds an empty schematic and PCB by itself when a new project is opened
    init(name)


def setup(file):
    import pcblib
    c = json.load(open(file, encoding='utf-8')); K = 1 / .0254; f = pcblib.path('build', 'setup_last.json'); b = dump(True); last = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}; pc = json.load(open(pcblib.path('pcb.json'), encoding='utf-8'))
    twice = [k for k, v in Counter(p[0] for p in c.get('pairs', [])).items() if v > 1]
    if twice: sys.exit('every pair in "pairs" needs its own name, used more than once: %s' % ', '.join(twice))
    def src(o):
        if 'rect' in o: x0, y0, x1, y1 = o['rect']; return ['R', x0 * K, -y0 * K, (x1 - x0) * K, (y1 - y0) * K, 0, o.get('r', 0) * K]
        if 'circle' in o: x, y, r = o['circle']; return ['CIRCLE', x * K, -y * K, r * K]
        q = o['points']; return [q[0][0] * K, -q[0][1] * K, 'L'] + [v for x, y in q[1:] + q[:1] for v in (x * K, -y * K)]
    D = defaultdict(list); A = {'del': D, 'layers': c.get('layers', 2)}; n = A['layers']; box = lambda s: pcblib.eda_poly(s).bounds; near = lambda s, M: any(max(abs(u - v) for u, v in zip(box(s), m)) < .06 for m in M)
    if c.get('outline'):
        A['outline'] = [src(c['outline'])]; mine = [box(s) for s in last.get('outline', [])]; other = [r[0] for r in b['line'] + b['arc'] if r[2] == 11]
        old = [i for i, s in zip(b['outline_id'], b['outline']) if near(s, mine)]
        if len(old) < len(b['outline']) or other: sys.exit('the board has an outline that this tool did not draw; delete it in EasyEDA first or leave "outline" out of ' + file)
        D['poly'] = old
    names = {h[0] for h in c.get('holes', [])} | set(last.get('holes', [])); D['pad'] = [p[14] for p in b['pad'] if not p[0] and p[1] in names]
    A['holes'] = [[m, x * K, -y * K, h * K, d * K, net, d > h + .01] for m, x, y, h, d, net in c.get('holes', [])]
    A['cuts'] = [src(o) for o in c.get('cuts', [])]; mine = [box(s) for s in last.get('cuts', [])]; D['fill'] = [r[0] for r in b['fill'] if r[2] == 12 and near(r[3], mine)]
    mine = [box(s) for s in last.get('keepouts', [])]; D['region'] = [r[0] for r in b['region'] if near(r[2], mine)]; ids = {'L1': 1, 'L%d' % n: 2, 'all': 12, **{'L%d' % (i + 2): 15 + i for i in range(n - 2)}}; NO = {'part': 2, 'track': 5, 'fill': 6, 'pour': 7}
    A['keepouts'] = [[k['name'], ids[l], src(k), [NO[t] for t in k['no']]] for k in c.get('keepouts', []) for l in k.get('layers', ['all'])]
    R = {**({'via': {'sig': [.30, .60], 'pwr': [.40, .80]}, 'fab_via': {'min_hole': .30, 'min_pad': .50}, 'track_track': .15} if n == 2 else {}), **pc.get('rules', {}), **c.get('rules', {})}; full = {**pcblib.DEFAULT_RULES, **R}
    cls = c.get('classes', {}); full['net_rules'] = R['net_rules'] = [{'match': '^(%s)$' % '|'.join(map(re.escape, v['nets'])), 'track': v.get('track_gap', 0), 'other': v.get('other_gap', 0)} for v in cls.values() if v.get('track_gap') or v.get('other_gap')]
    A['rules'] = {k: full[k] for k in ('track_track', 'clearance', 'edge', 'pour_edge', 'hole_hole')} | {'preset': 'JLCPCB Capability(%s Layers Board)' % ('Two' if n == 2 else 'Multiple'), 'track_min': full.get('track_min', .10 if n > 2 else .127), 'track': full.get('track', .15 if n > 2 else .2), 'via': full['via']['sig']}
    A.update(classes=cls, pairs=c.get('pairs', []), pair={'tolerance': full['pair_skew'], **c['pair']} if c.get('pair') else None)
    done = {'outline': A.get('outline', []), 'cuts': A['cuts'], 'holes': [h[0] for h in A['holes']], 'keepouts': [k[2] for k in A['keepouts']]}
    json.dump({k: done[k] + last.get(k, []) for k in done}, open(f, 'w', encoding='utf-8'))      # remember old and new until it is finished, so an interrupted run can be repeated
    v = js('setup', A, 300); print(json.dumps(v, ensure_ascii=False)); pc['rules'] = R; json.dump(pc, open(pcblib.path('pcb.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    if v['err']: sys.exit('set-up is not complete, see err above')
    json.dump(done, open(f, 'w', encoding='utf-8')); js('reopen'); dump()


def dump(quiet=False):
    import pcblib
    js('open_pcb'); v = js('dump'); f = pcblib.path('build', 'board.json'); json.dump(v, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
    if not quiet: print('board.json:', ', '.join('%d %s' % (len(v[k]), k) for k in ('comp', 'pad', 'line', 'arc', 'via', 'fill', 'pour')))
    return v


# ---------------------------------------------------------------- copper: compare the design with the board by geometry (EasyEDA renames and splits tracks, so ids are useless)
def covered(seg, others, tol=.015):
    """is the segment (x1,y1,x2,y2,w) lying completely on other segments that are at least as wide"""
    x1, y1, x2, y2, w = seg; L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-3: return any(min(math.dist((x1, y1), o[:2]), math.dist((x1, y1), o[2:4])) < tol for o in others)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L; iv = []
    for a, b, c, d, ow in others:
        if ow < w - .006: continue
        p, q = (a - x1) * ux + (b - y1) * uy, (c - x1) * ux + (d - y1) * uy
        if abs((b - y1) * ux - (a - x1) * uy) < tol and abs((d - y1) * ux - (c - x1) * uy) < tol: iv.append((min(p, q), max(p, q)))
    e = 0
    for lo, hi in sorted(iv):
        if lo > e + tol: break
        e = max(e, hi)
    return e >= L - tol and (L > tol or any(lo <= tol and hi >= L - tol for lo, hi in iv))      # a crumb shorter than tol needs a real cover, or the owner's tiny pieces would be deleted


def key(q): return tuple(sorted({(round(x, 2) + 0., round(y, 2) + 0.) for x, y in q}))


def same(a, b): return len(a) == len(b) and all(math.dist(p, q) < .03 for p, q in zip(a, b))


def design():
    import rt
    rt._B = None                                             # pads may have moved since the last call
    d = {k: [] for k in ('line', 'via', 'fill', 'pour', 'pad', 'mask')}; R = cfg()['rules']
    for b in rt.load_blocks():
        for k, net, L, w, g, x in b.items:
            if k == 'T': d['line'].append([net, L, *g, *x, w])
            elif k == 'V': d['via'].append([net, *g, x, w])
            elif k == 'F': d['fill'].append([net, L, [list(p) for p in g]])
            elif k == 'P': d['pour'].append([net, L, [list(p) for p in g], w, x, R['pour_clearance']])
            elif k == 'D': d['pad'].append([net, L, *g, w])
            elif k == 'M': d['mask'].append([{1: 5, 2: 6}[L], [list(p) for p in g]])
    for p in d['pour']: p[3] = 1 + sorted({q[3] for q in d['pour'] if q[1] == p[1]}).index(p[3])
    return d


def plan(board):
    """(delete, add, kept): only copper that an earlier push of this project created is ever deleted; everything else is reported and kept"""
    import pcblib
    D = design(); f = pcblib.path('build', 'pushed.json'); old = json.load(open(f)) if os.path.exists(f) else {k: [] for k in D}; dele, add, kept = defaultdict(list), defaultdict(list), []
    seg = lambda rows: [r[2:7] for r in rows]; G, O, N = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in D['line']: G[r[0], r[1]].append(r)
    for r in old['line']: O[r[0], r[1]].append(r)
    copper = {l[0] for l in board['layers']}
    for i, net, L, *s in board['line']:
        if L not in copper: continue
        if covered(s, [r[2:7] for r in G[net, L] if abs(r[6] - s[4]) < .006]): N[net, L].append((i, s))
        elif covered(s, seg(O[net, L])): dele['line'].append(i)
        else: kept.append('track %s layer %s (%.2f,%.2f)-(%.2f,%.2f)' % (net, L, *s[:4]))
    for k, L in N.items():                                              # pieces lying on top of other pieces: they add length in the pair check
        live = dict(L)
        for i, s in sorted(L, key=lambda t: math.hypot(t[1][2] - t[1][0], t[1][3] - t[1][1])):
            if covered(s, [o for j, o in live.items() if j != i]): del live[i]; dele['line'].append(i)
        add['line'] += [r for r in G[k] if not covered(r[2:7], live.values())]
    add['line'] += [r for k, R in G.items() if k not in N for r in R]
    vm = lambda a, b: a[0] == b[0] and math.dist(a[1:3], b[1:3]) < .02 and abs(a[3] - b[3]) < .01 and abs(a[4] - b[4]) < .01; seen = set(); cell = defaultdict(list); ocell = defaultdict(list)
    for n, v in enumerate(D['via']): cell[v[0], round(v[1]), round(v[2])].append(n)
    for v in old['via']: ocell[v[0], round(v[1]), round(v[2])].append(v)
    at = lambda c, v: [q for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in c.get((v[0], round(v[1]) + dx, round(v[2]) + dy), [])]
    for i, *v in board['via']:
        n = next((n for n in at(cell, v) if vm(D['via'][n], v)), None)
        if n is not None and n not in seen: seen.add(n)
        elif n is not None or any(vm(o, v) for o in at(ocell, v)): dele['via'].append(i)
        else: kept.append('via %s (%.2f,%.2f)' % tuple(v[:3]))
    done = [D['via'][n] for n in seen]; add['via'] = [v for n, v in enumerate(D['via']) if n not in seen and not any(vm(v, o) for o in [D['via'][m] for m in at(cell, v) if m in seen])]
    rank = lambda row: 1 + sorted({q[4] for q in board['pour'] if q[2] == row[2]}).index(row[4])      # the order counts, EasyEDA chooses the numbers itself
    for k in ('fill', 'pour'):
        left = [(r, key(r[2])) for r in D[k]]; prev = [(r[0], r[1], key(r[2])) for r in old[k]]
        for row in board[k]:
            i, net, L, q = row[:4]
            if L not in copper: continue
            q = key(pcblib.eda_points(q[0] if q and isinstance(q[0], list) else q)); h = next((t for t in left if t[0][:2] == [net, L] and same(t[1], q) and (k == 'fill' or t[0][3] == rank(row))), None)
            if h: left.remove(h)
            elif any(o[:2] == (net, L) and same(o[2], q) for o in prev): dele[k].append(i)
            else: kept.append('%s %s layer %s near (%.1f,%.1f)' % (k, net, L, *q[0]))
        add[k] = [t[0] for t in left]
    left = [(r, key(r[1])) for r in D['mask']]; prev = [(r[0], key(r[1])) for r in old.get('mask', [])]                       # openings in the solder mask
    for i, net, L, q, *_ in board['fill']:
        if L not in (5, 6): continue
        q = key(pcblib.eda_points(q[0] if q and isinstance(q[0], list) else q)); h = next((t for t in left if t[0][0] == L and same(t[1], q)), None)
        if h: left.remove(h)
        elif any(o[0] == L and same(o[1], q) for o in prev): dele['mask'].append(i)
        else: kept.append('mask opening %s near (%.1f,%.1f)' % ('top' if L == 5 else 'bottom', *q[0]))
    add['mask'] = [t[0] for t in left]; left = list(D['pad'])
    for p in board['pad']:
        if p[0]: continue
        pm = lambda r: r[0] == p[2] and r[1] == p[3] and math.dist(r[2:4], p[4:6]) < .02; h = next((r for r in left if pm(r)), None)
        if h: left.remove(h)
        elif any(pm(r) for r in old['pad']): dele['pad'].append(p[14])
    add['pad'] = left; return dele, add, kept


def show(p):
    dele, add, kept = p; print('delete', {k: len(v) for k, v in dele.items() if v} or 'nothing', '| create', {k: len(v) for k, v in add.items() if v} or 'nothing')
    if kept: print('%d pieces of copper on the board are not in routes/ and were not made by this tool, they stay: %s' % (len(kept), '; '.join(kept[:8])))


def push():
    import pcblib, rt
    R = rt.main(['check'])
    if R: sys.exit('the design has errors (above): nothing was pushed')
    D = design(); f = pcblib.path('build', 'pushed.json'); b = dump(True)
    for n in range(3):
        dele, add, kept = p = plan(b); show(p)
        if not any(map(any, (dele.values(), add.values()))): break
        old = json.load(open(f)) if os.path.exists(f) else {k: [] for k in D}                 # remember old and new until the board is clean, so an interrupted push can still be tidied
        json.dump({k: old.get(k, []) + [r for r in D[k] if r not in old.get(k, [])] for k in D}, open(f, 'w'))
        r = js('apply', {'del': dele, 'add': add, 'rebuild': bool(dele or add)}, 900); print('applied', r['n'], 'errors', r['nerr'], r['err'] or '')
        js('reopen'); b = dump(True)
    else: sys.exit('the board still differs from routes/ after 3 rounds, see above')
    json.dump(D, open(f, 'w')); print('board copper = routes/'); n = js('no_paste')
    if n: print('stencil openings removed from %d test pads' % n); js('reopen'); dump(True)
    drc(False)


def drc(reload=True):
    if reload: js('reopen')
    js('open_pcb'); V = js('drc', timeout=600); E = V['errors']; G = defaultdict(list); import pcblib
    if not V['whole']: sys.exit('DRC: EasyEDA could not finish the check (%s). That is NOT a pass: reload the board and run it again.' % V['note'])
    json.dump(E, open(pcblib.path('build', 'drc.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if os.path.exists(pcblib.path('build', 'board.json')): import look; json.dump({'state': look.state(pcblib.Board()), 'errors': len(E), 'open': sum(e[0] == 'Connection Error' for e in E), 'when': time.strftime('%Y-%m-%d %H:%M')}, open(pcblib.path('build', 'drc_state.json'), 'w'))
    for e in E: G[e[0], e[1], str(e[4])].append(e)
    print('DRC: %d errors, %d of them unconnected' % (len(E), sum(e[0] == 'Connection Error' for e in E)))
    for k, L in sorted(G.items(), key=lambda t: -len(t[1])): print('%4d  %s' % (len(L), ' / '.join(k))); [print('        ', e[2], '|', e[3], e[5], e[6] or '') for e in L[:12]]


def gerber():
    import pcblib, shutil
    js('open_pcb'); z = zipfile.ZipFile(io.BytesIO(base64.b64decode(js('gerber')))); d = pcblib.path('build', 'gerber', 'x'); shutil.rmtree(d, ignore_errors=True); os.makedirs(d); z.extractall(d); open(pcblib.path('build', 'gerber', 'gerber.zip'), 'wb').write(z.fp.getvalue()); print(d, len(z.namelist()), 'files')


def layer_images(n, views, ratio):
    """real canvas pictures of layer n, one per centre (mm); ratio 10 = 1 px per mil, 20 = 2"""
    import pcblib; from PIL import Image
    i = pcblib.Board().ids[n]; vis = {1: [1, 3, 11, 12, 13], 2: [2, 4, 11, 12, 13]}.get(i, [i, 11, 12]); v = js('shot', {'views': [[str(k), x, y, ratio] for k, (x, y) in enumerate(views)], 'layers': vis, 'act': i}); return [Image.open(io.BytesIO(base64.b64decode(v[str(k)]))).convert('RGB') for k in range(len(views))]


CANVAS = []                                                              # pixel size of the drawing area, asked once per run


def mm_scale(J, x0, y0, x1, y1, px):
    from PIL import ImageDraw
    q = ImageDraw.Draw(J); step = 1 if x1 - x0 <= 32 else 5
    for x in range(math.ceil(x0), int(x1) + 1):
        if x % step == 0: q.line([((x - x0) * px, 0), ((x - x0) * px, 9)], fill='white'); q.text(((x - x0) * px + 2, 8), str(x), fill='yellow')
    for y in range(math.ceil(y0), int(y1) + 1):
        if y % step == 0: q.line([(0, (y - y0) * px), (9, (y - y0) * px)], fill='white'); q.text((11, (y - y0) * px - 5), str(y), fill='yellow')


def shot(a, tiles=()):
    """whole board, or an exact region with a mm scale; seen from the front, so text on the bottom side is mirrored"""
    import look, pcblib; from PIL import Image
    B = pcblib.Board(); L = a.pop(0).split(',') if a and a[0][0] == 'L' else [B.names[2], B.names[1]]; d = os.path.dirname(pcblib.path('build', 'shots', 'x')); box = tuple(map(float, a[:4])) if len(a) >= 4 else None; js('open_pcb')
    x0, y0, x1, y1 = box or B.outline.buffer(1).bounds; ratio = 20 if box and (x1 - x0) * (y1 - y0) <= 700 else 10; px = ratio / 10 / .0254; cx, cy = 20, 18              # the rulers of the canvas cover the first pixels
    for n in L:
        if not CANVAS: CANVAS.extend(layer_images(n, [((x0 + x1) / 2, (y0 + y1) / 2)], ratio)[0].size)
        w, h = CANVAS; tw, th = (w - 2 * cx) / px, (h - 2 * cy) / px; nx, ny = max(1, math.ceil((x1 - x0) / tw)), max(1, math.ceil((y1 - y0) / th)); V = [(x0 + tw * (i + .5), y0 + th * (j + .5)) for i in range(nx) for j in range(ny)]
        J = Image.new('RGB', (round((x1 - x0) * px), round((y1 - y0) * px))); I = layer_images(n, V, ratio)
        for (x, y), t in zip(V, I): hw, hh = tw * px / 2, th * px / 2; J.paste(t.crop((round(w / 2 - hw), round(h / 2 - hh), round(w / 2 + hw), round(h / 2 + hh))), (round((x - x0) * px - hw), round((y - y0) * px - hh)))
        for b in tiles:                                                  # pieces of the whole picture, each with its own scale
            f = os.path.join(d, '%s_%g_%g_%g_%g.png' % (n, *b)); t = J.crop([round(v * px) for v in (b[0] - x0, b[1] - y0, b[2] - x0, b[3] - y0)]); mm_scale(t, *b, px); t.save(f); look.remember(f, b, n)
        mm_scale(J, x0, y0, x1, y1, px)
        if box: f = os.path.join(d, '%s_%g_%g_%g_%g.png' % (n, *box)); J.save(f); look.remember(f, box, n); print(f, J.size, '<- open it and look'); continue
        T = 1400; cols, rows = max(1, math.ceil(J.width / T)), max(1, math.ceil(J.height / T)); J.save(os.path.join(d, n + '_full.png')); look.remember(n + '_full.png', None, n); print(os.path.join(d, n + '_full.png'), J.size)
        if cols * rows > 1:                                              # pieces that can be read without shrinking
            for c in range(cols):
                for r in range(rows): f = os.path.join(d, '%s_c%d_r%d.png' % (n, c, r)); J.crop((c * J.width // cols, r * J.height // rows, (c + 1) * J.width // cols, (r + 1) * J.height // rows)).save(f); print('  ', f, 'x %.0f-%.0f y %.0f-%.0f mm' % (x0 + c * J.width / cols / px, x0 + (c + 1) * J.width / cols / px, y0 + r * J.height / rows / px, y0 + (r + 1) * J.height / rows / px))


def camera(x, y, scale, side):
    K = 1 / .0254; z = 900 if side == 'top' else -900; return {'position': {'x': x * K, 'y': -y * K, 'z': z}, 'target': {'x': x * K, 'y': -y * K, 'z': 0}, 'up': {'x': 0, 'y': 1, 'z': 0}, 'isOrth': True, 'scale': scale}


def shot3d(a):
    v = js('shot3d', {'cameras': [camera(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.4, a[4] if len(a) > 4 else 'bottom') if len(a) >= 3 else None]}, 120)[0]; open(a[0], 'wb').write(base64.b64decode(v)); print(a[0])


def photo(side, px=20):
    """straight-down 3D picture of one side at px pixels per mm, to scale: build/shots/photo_<side>.png and .json. overlay.py draws heat and current on it.
    The scale of the 3D view is measured on the picture itself: two views that differ by a known distance."""
    import pcblib, numpy as np; from PIL import Image
    B = pcblib.Board(); x0, y0, x1, y1 = B.outline.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; get = lambda C: [Image.open(io.BytesIO(base64.b64decode(v))).convert('RGB') for v in js('shot3d', {'cameras': C}, 300)]
    def edges(im): a = np.asarray(im).astype(int); bg = a[3, 3]; m = abs(a - bg).sum(2) > 24; c = np.where(m.mean(0) > .02)[0]; r = np.where(m.mean(1) > .02)[0]; return c.min(), c.max() + 1, r.min(), r.max() + 1
    z = .5; im = get([camera(cx, cy, z, side)])[0]; W, H = im.size; l, r, t, b = edges(im)
    while (l <= 1 or r >= W - 1 or t <= 1 or b >= H - 1) and z > .05: z *= .6; im = get([camera(cx, cy, z, side)])[0]; l, r, t, b = edges(im)
    k = (b - t) / (y1 - y0) / z; k = min(k, (r - l) / (x1 - x0) / z)                     # px per mm at scale 1, first from the outline (connectors may stick out, so it is checked below)
    want = max(z, min(px / k, 4.)); s = k * want; nx, ny = math.ceil((x1 - x0 + 2) / (W * .8 / s)), math.ceil((y1 - y0 + 2) / (H * .8 / s)); P = [(cx + (i - (nx - 1) / 2) * W * .8 / s, cy + (j - (ny - 1) / 2) * H * .8 / s) for j in range(ny) for i in range(nx)]
    I = get([camera(x, y, want, side) for x, y in P]); m = -1 if side == 'bottom' else 1                 # the bottom is seen mirrored: x runs to the left
    if len(P) > 1:                                                       # exact scale: shift between two neighbouring views
        A, Bm = [np.asarray(q.convert('L')).astype(float) for q in (I[0], I[1])]; dx = (P[1][0] - P[0][0]) * m; best = (9e9, s)
        if nx > 1:
            for q in np.arange(s * .9, s * 1.1, .02):
                n = int(round(abs(dx) * q)); u, v = (A[:, n:], Bm[:, :W - n]) if dx > 0 else (A[:, :W - n], Bm[:, n:]); e = abs(u - v)[::3, ::3].mean(); best = min(best, (e, q))
        else:
            for q in np.arange(s * .9, s * 1.1, .02): n = int(round((P[1][1] - P[0][1]) * q)); e = abs(A[n:] - Bm[:H - n])[::3, ::3].mean(); best = min(best, (e, q))
        s = best[1]
    O = Image.new('RGB', (round((x1 - x0 + 2) * px), round((y1 - y0 + 2) * px)), 'white')
    for (x, y), im in zip(P, I):
        w, h = round(W * px / s), round(H * px / s); q = im.resize((w, h), Image.LANCZOS); ox = (x - x0 + 1) if m > 0 else (x1 + 1 - x); O.paste(q, (round(ox * px - w / 2), round((y - y0 + 1) * px - h / 2)))
    f = pcblib.path('build', 'shots', 'photo_%s.png' % side); O.save(f); json.dump({'px': px, 'x0': x0 - 1, 'y0': y0 - 1, 'x1': x1 + 1, 'y1': y1 + 1, 'mirror': m < 0}, open(f[:-4] + '.json', 'w')); import look; look.remember_parts(f, 'build/silk.json'); look.remember(f[:-4] + '.png#copper'); print(f, O.size, '%d views, %.2f px/mm' % (len(P), s))


def step(out=None):
    import pcblib
    out = out or pcblib.path('build', '3d', 'board.step'); js('open_pcb'); n = js('step', {'make': True}, 600)['size']; f = open(out, 'wb'); o = 0
    while o < n: f.write(base64.b64decode(js('step', {'o': o, 'n': 6000000}, 120))); o += 6000000
    f.close(); print(out, '%.1f MB' % (n / 1e6))


def netlist():
    """build/netlist.json and a readable build/netlist.txt: every part with value, codes, position and pins, then every net"""
    import pcblib
    n = json.loads(js('netlist')); json.dump(n, open(pcblib.path('build', 'netlist.json'), 'w', encoding='utf-8'), ensure_ascii=False); P = {c[0]: c for c in pcblib.Board().d['comp']} if os.path.exists(pcblib.path('build', 'board.json')) else {}; key = lambda s: [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.findall(r'\d+|\D+', s)]; L, N = [], defaultdict(list); C = {c['props'].get('Designator'): c for c in n['components'].values()}
    for d in sorted((d for d in C if d), key=key):
        p, q, s = C[d]['props'], P.get(d), []
        for k, i in sorted(C[d]['pinInfoMap'].items(), key=lambda t: key(t[0])): net = i.get('net') or 'NC'; nm = i.get('name') or ''; s.append('%s%s=%s' % (k, '' if nm in ('', k) else '(%s)' % nm, net)); N[net].append('%s.%s' % (d, k))
        L.append(' | '.join([d, str(p.get('Value') or ''), str(p.get('Manufacturer Part') or ''), str(p.get('Supplier Part') or ''), 'NOT FITTED' if p.get('Add into BOM') == 'no' else 'fitted', '%.2f,%.2f %s' % (q[2], q[3], 'top' if q[1] == 1 else 'bottom') if q else 'not on the board', ' '.join(s)]))
    open(pcblib.path('build', 'netlist.txt'), 'w', encoding='utf-8', newline='\n').write('# PARTS: designator | value | maker part | LCSC | fitted | position mm | pins\n' + '\n'.join(L) + '\n\n# NETS: net | pins\n' + '\n'.join('%s | %s' % (k, ' '.join(sorted(v, key=key))) for k, v in sorted(N.items())) + '\n'); print('build/netlist.txt: %d parts, %d nets' % (len(L), len(N)))
    lone = [k for k, v in N.items() if len(v) == 1 and k != 'NC']
    if lone: print('nets with a single pin (a forgotten connection or a typing error?):', lone)


def place(file):
    P = [list(r) for r in json.load(open(file, encoding='utf-8'))]; bad = [r for r in P if r[4] not in ('top', 'bottom')]
    if bad: sys.exit('side must be "top" or "bottom": %s' % bad[:3])
    js('open_pcb'); keep = js('silk', {'mode': 'dump'}); was = {c[0]: c for c in dump(True)['comp']}; print(js('place', {'place': P}, 600)); now = {r[0]: r for r in P}
    same_ = {d: v for d, v in keep.items() if d not in now or (d in was and math.dist(was[d][2:4], now[d][1:3]) < .01 and abs(was[d][4] - now[d][3]) % 360 < .1)}      # texts of parts that did not move go back
    print('designators put back:', js('silk', {'mode': 'restore', 'd': same_})); js('reopen'); b = dump(True); out = [c[0] for c in b['comp'] if c[0] not in now]
    if out: print('on the board but not in the placement file:', out[:30])


def api(a):
    if a and a[0] == '-s': return print(json.dumps(cli('doc', 'api', '--search', ' '.join(a[1:]))['value'], ensure_ascii=False, indent=1)[:5000])
    d = cli('doc', 'api', *(['--class-name', a[0]] if a else []), *(['--method-name', a[1]] if len(a) > 1 else [])); v = d.get('value')
    if not d.get('ok'): sys.exit(str(d.get('error'))[:500])
    if len(a) == 1:
        print(v.get('callPath')); [print('  ', m['name'], '-', m.get('comment', '')) for m in v.get('methods', [])]
    elif len(a) == 2:
        print('%s(%s) -> %s' % (a[1], ', '.join('%s%s: %s' % (p['name'], '' if p.get('required') else '?', p['type']) for p in v.get('params', [])), (v.get('returns') or {}).get('type'))); print((v.get('remarks') or '')[:1500])
    else: print(json.dumps(v, ensure_ascii=False)[:5000])


TESTED = '4.1.140'          # EasyEDA Pro version these tools were last run with; change it after a full run with a newer one


def compat():
    """EasyEDA changes often. Compare the version, then ask the running client whether each function used in js/*.js exists."""
    t = subprocess.run(['cmd', '/c', 'easyeda-pro', '--help'] if os.name == 'nt' else ['easyeda-pro', '--help'], capture_output=True, timeout=60).stdout.decode('utf-8', 'replace'); m = re.search(r'(\d+\.\d+\.\d+)', t); now = m[1] if m else '?'; use = defaultdict(list)
    for f in sorted(glob.glob(os.path.join(HERE, 'js', '*.js'))):
        src = open(f, encoding='utf-8').read(); al = dict(re.findall(r'\b(\w+) = eda\.([a-z]+_\w+)(?![\w.(])', src))      # short names such as E = eda.dmt_EditorControl
        for c, k in re.findall(r'\beda\.([a-z]+_\w+)\.(\w+)\(', src) + [(al[a], k) for a, k in re.findall(r'\b(\w+)\.(\w+)\(', src) if a in al]: use['%s.%s' % (c, k)].append(os.path.basename(f))
    v = js('compat', {'names': sorted(use)}); print('EasyEDA %s, tools tested with %s%s' % (now, TESTED, '' if now == TESTED else '  -> DIFFERENT: try each step on a scratch project first (references/easyeda-updates.md)')); print('%d functions checked, %d missing' % (v['checked'], len(v['missing'])))
    for n in v['missing']: print('  MISSING %s, used in %s. Look for its new name: epcb.py api -s %s' % (n, ', '.join(sorted(set(use[n]))), n.split('.')[1]))
    return bool(v['missing'])


def swap(a, page=None):
    """part numbers and fitted / not fitted on the finished schematic. Only for a new part with the same footprint and the same pins: everything else needs a new page and a new layout"""
    import pcblib, sch_build
    where = {}; J = []
    for f in sorted(glob.glob(os.path.join(pcblib.root(), 'pages', '*.py'))): P = sch_build.load(os.path.basename(f)[:-3]); where.update({p['ref']: (P['page'], os.path.basename(f), p) for p in P['parts']})
    for q in a:
        r, v = q.split('='); w = where.get(r)
        if not w and not page: sys.exit('%s is in no pages/*.py' % r)
        J.append([page or w[0], r, v]); have = (w[2].get('lcsc') if v[0] == 'C' else 'no' if w[2].get('fit') is False else 'yes') if w else v
        if have != v: print('note: pages/%s still says %s for %s: change it, or the next build of the page brings it back' % (w[1], have, r))
    R = js('swap', {'list': J}, 300); [print('  '.join(str(x) for x in r)) for r in R]; bad = [r for r in R if r[1] != 'ok']
    fb = pcblib.path('build', 'sch', 'built.json'); B = json.load(open(fb, encoding='utf-8')) if os.path.exists(fb) else {}; good = {r[0] for r in R if r[1] == 'ok'}
    for pg, ref, v in J:                                                            # what stands in EasyEDA now, so that `sch_build.py update` compares with the truth
        for p in (B.get(pg) or {'parts': []})['parts']:
            if p['ref'] == ref and ref in good: p.update({'lcsc': v} if v[0] == 'C' else {'fit': v == 'yes'})
    json.dump(B, open(fb, 'w', encoding='utf-8'), ensure_ascii=False)
    if not bad: print('then `epcb.py import` and `epcb.py netlist`')
    return bool(bad)


def pins(ids):
    for k, v in js('pins', {'ids': ids}).items():
        if not v: print(k, 'not in the library'); continue
        print('%s %s, footprint %s%s%s' % (k, v['name'], v['footprint'], ', ' + v['cls'] if v.get('cls') else '', '' if v.get('model') else ', NO 3D model')); print('  pins:', ' '.join('%s=%s' % (a, b) if a != b else a for a, b in sorted(v['pins'], key=lambda p: (len(p[0]), p[0]))) or 'none found'); print('  pads (number x y w h, mm):', ' | '.join('%s %.2f %.2f %.2fx%.2f' % tuple(p[:5]) for p in v['pads'][:80]))


def find(a):
    a = list(a); n = 4; stock = '--stock' in a; a = [x for x in a if x != '--stock']
    if '-n' in a: i = a.index('-n'); n = int(a[i + 1]); del a[i:i + 2]
    if not a: sys.exit('say what to look for: epcb.py find --stock "AO3400" "10uF 0805 25V"')
    R = js('find', {'q': a, 'n': 12 if stock else n}); S = {}
    if stock:
        import parts; from concurrent.futures import ThreadPoolExecutor
        ids = sorted({r[0] for L in R.values() if isinstance(L, list) for r in L})
        with ThreadPoolExecutor(4) as ex: S = dict(zip(ids, ex.map(parts.info, ids)))
    for q in a:
        L = R.get(q); print('== %s%s' % (q, '' if L else ': nothing with an LCSC number, try other words' if L == [] else ''))
        if isinstance(L, str): print('   search failed:', L); continue
        if not stock: [print('  ', '%-10s %-28s %s' % (c, name[:28], fp)) for c, name, fp in L or []]; continue
        sold = sorted((r for r in L or [] if S[r[0]]), key=lambda r: -(S[r[0]].get('stockNumber') or 0)); lost = sum(S[r[0]] is None for r in L or [])
        for c, name, fp in sold[:n]: print('  ', '%s [%s]' % (parts.row(c, S[c])[:112], fp[:34]))
        if L: print('   (%d found, %d of them sold at LCSC%s)' % (len(L), len(sold), ', %d WITHOUT AN ANSWER: ask again' % lost if lost else ''))


def grab(kind, name):
    """a file that EasyEDA makes: (name, bytes), or None when it makes none"""
    import base64; f = js('file', {'make': kind, 'name': name}, timeout=120)
    if not f: return None
    step = 3 << 20; b = b''.join(base64.b64decode(js('file', {'from': i, 'len': step})) for i in range(0, f['size'], step)); js('file', {'done': True})
    if len(b) != f['size']: sys.exit('%s: %d of %d bytes arrived' % (f['name'], len(b), f['size']))
    return f['name'], b


def extras(a=()):
    import pcblib; js('open_pcb')
    for k, e in (('ipc356', '.ipc'), ('ibom', '.html'))[:2 if 'ibom' in a else 1]:
        f = grab(k, 'board')
        if not f: print('%s: EasyEDA gave none' % k); continue
        p = pcblib.path('build', 'fab', k + (os.path.splitext(f[0])[1] or e)); open(p, 'wb').write(f[1]); print(p, '%d KB' % (len(f[1]) // 1024))


def stack_diff(v, want):
    """what differs between EasyEDA's stack-up and the one the calculations use: a list of sentences"""
    k = {'mil': .0254, 'mm': 1, 'inch': 25.4}[v.get('unit') or 'mil']; cu = [l['thickness'] * k for l in v['layers'] if l['kind'] == 'copper']; die = [l['thickness'] * k for l in v['layers'] if l['kind'] == 'dielectric']
    if len(cu) != len(want['cu']) or len(die) != len(want['die']): return ['EasyEDA has %d copper layers, the calculation %d' % (len(cu), len(want['cu']))]
    return ['%s %d: EasyEDA %.3f mm, calculation %.3f mm' % (w, i + 1, a, b) for w, A, B in (('insulation', die, want['die']), ('copper', cu, want['cu'])) for i, (a, b) in enumerate(zip(A, B)) if abs(a - b) > max(.1 * b, .004)]


def stackup():
    import copper, pcblib; js('open_pcb'); v = js('stackup'); k = {'mil': .0254, 'mm': 1, 'inch': 25.4}[v.get('unit') or 'mil']; L = [l for l in v['layers'] if l['kind'] in ('copper', 'dielectric')]
    for l in L: print('   %-12s %6.4f mm  %s%s' % (l['layerName'], l['thickness'] * k, l.get('material') or '', '  er %.2f' % l['permittivity'] if l.get('permittivity') else ''))
    D = stack_diff(v, copper.stack(sum(l['kind'] == 'copper' for l in L))); name = pcblib.config().get('stackup') or 'the default of pcb.json'
    print('same as %s' % name if not D else 'DIFFERENT from %s, which impedance, current and heat are calculated with:\n   %s\nChoose the stack-up in EasyEDA (Layer Manager, physical stacking) or correct pcb.json; order the same one' % (name, '\n   '.join(D))); return bool(D)


def netcheck():
    import pcblib, sch_build
    pads = {(p[0], p[1]): p for p in pcblib.Board().d['pad']}; names = json.load(open(pcblib.path('build', 'pins.json'), encoding='utf-8')) if os.path.exists(pcblib.path('build', 'pins.json')) else {}; bad = n = 0; refs = set()
    for f in sorted(glob.glob(os.path.join(pcblib.root(), 'pages', '*.py'))):
        for p in sch_build.load(os.path.basename(f)[:-3])['parts']:
            refs.add(p['ref'])
            for num, net in names.get(p['ref'], {}).items():
                q = pads.get((p['ref'], num)); n += 1
                if q is None: bad += 1; print('no pad on the board: %s.%s' % (p['ref'], num))
                elif q[2] != ('' if net == 'NC' else net) and not (net == 'NC' and q[2].startswith('$')): bad += 1; print('%s.%s: pages say %s, board has %s' % (p['ref'], num, net, q[2] or 'nothing'))
    low = defaultdict(set); [low[(p[2] or '').upper()].add(p[2] or '') for p in pads.values()]                  # the schematic joins nets that differ only in letter case, the board keeps them apart: parts without supply
    for v in low.values():
        if len(v) > 1: bad += 1; print('names differ only in letter case, NOT connected on the board: %s' % ' / '.join(sorted(v)))
    nl = pcblib.path('build', 'netlist.json')
    if os.path.exists(nl):                                                                                       # also the pages that were drawn by hand
        for c in json.load(open(nl, encoding='utf-8'))['components'].values():
            r = c['props'].get('Designator')
            for num, i in c['pinInfoMap'].items():
                q, net = pads.get((r, num)), i.get('net') or ''
                if q and r not in refs and net and not net.startswith('$') and q[2] != net: bad += 1; print('%s.%s: schematic says %s, board has %s' % (r, num, net, q[2] or 'nothing'))
    miss = refs - {k[0] for k in pads}; print('%d pins compared, %d wrong%s' % (n, bad, ', parts not on the board: %s' % sorted(miss) if miss else '')); return bad


if __name__ == '__main__':
    a = sys.argv[1:]; c = a.pop(0) if a else ''
    if c in ('', '-h', '--help') or a[:1] in (['-h'], ['--help']): print(__doc__ if c in ('', '-h', '--help') else '\n'.join(l for l in __doc__.splitlines() if l.strip().split(' ')[0].split('/')[0] == c) or __doc__)
    elif c == 'init': init(*a[:1])
    elif c == 'up': up()
    elif c == 'swap': sys.exit(swap(a))
    elif c == 'open': open_file(a[0], a[1:])
    elif c == 'new': new(a[0], ' '.join(a[1:]))
    elif c == 'setup': setup(a[0] if a else 'setup.json')
    elif c == 'js': print(json.dumps(js(a[0], json.loads(open(a[1][1:], encoding='utf-8').read() if a[1][0] == '@' else a[1]) if len(a) > 1 else None), ensure_ascii=False, indent=1))
    elif c == 'part':
        x = js('part', {'q': ' '.join(a[1:])} if a[0] == '-s' else {'ids': a}); print('\n'.join(' | '.join(str(y[k]) for k in ('lcsc', 'name', 'mpn', 'footprint', 'about')) for y in x) or 'nothing found' + ('' if a[0] == '-s' else ': without -s only LCSC numbers (C12345) are looked up; for words `epcb.py part -s <words>`'))
    elif c == 'pins': pins(a)
    elif c == 'find': find(a)
    elif c == 'extras': extras(a)
    elif c == 'stackup': sys.exit(int(stackup()))
    elif c == 'mark': js('open_pcb'); print('marked' if a and a[0] != 'off' else 'marks taken away', js('mark', {'x': float(a[0]), 'y': float(a[1]), 'r': float(a[2]) if len(a) > 2 else 3} if a and a[0] != 'off' else {}) or '')
    elif c == 'compat': sys.exit(compat())
    elif c == 'api': api(a)
    elif c == 'dump': dump()
    elif c == 'import': js('open_pcb'); print(js('import_changes', timeout=600)); js('reopen'); dump()
    elif c == 'place': place(a[0])
    elif c == 'netcheck': sys.exit(bool(netcheck()))
    elif c == 'plan': show(plan(dump(True)))
    elif c == 'push': push()
    elif c == 'drc': drc()
    elif c == 'gerber': gerber()
    elif c == 'shot': shot(a)
    elif c == 'shot3d': shot3d(a)
    elif c == 'photo': photo(a[0] if a else 'top')
    elif c == 'step': step(*a[:1])
    elif c == 'netlist': netlist()
    elif c == 'save': js('save'); print('saved')
    else: sys.exit('unknown command %s\n%s' % (c, __doc__))
