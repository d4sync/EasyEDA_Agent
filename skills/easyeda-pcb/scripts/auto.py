"""The workflow as a program. It knows every stage from the idea to the order files, sees from the files and the board which stage is done, open or out of date,
runs everything a script can do by itself and stops where somebody has to think, draw or look. Run it again after each piece of work until it says FINISHED.

  auto.py                        where are we? every step with the reason why it is open
  auto.py go                     run all automatic steps that are due, stop at the first one that needs you (exit code 3) or that failed (exit code 1)
  auto.py accept NAME "reason"   answer a "look" of a check or leave a step out, with the reason; it holds until that result changes. Kept in docs/accepted.md
  auto.py begin "what I change"  before any change of a finished stage: backup of the sources and of the EasyEDA project, plus the present net list and board
  auto.py diff [backup]          what is really different since then: parts, values, nets, places, copper. Everything you did not intend is a mistake
  auto.py restore BACKUP [file ...]     put source files back (the present ones are backed up first); lists the backups without an argument
  auto.py release [REV] [--draft]       collect the files for the order in release/<REV>_<date>/ with checksums; refuses while a step is open or a file is older than the board

A folder with pages/ or a spec.md is a new design: all steps. A folder without them is somebody else's board: only reading, checking and reporting, nothing on it is changed
("mode": "design" or "audit" in pcb.json decides otherwise). The playbooks for the usual requests are in references/scenarios.md."""
import contextlib, glob, hashlib, io, json, math, os, re, shutil, subprocess, sys, time
from collections import Counter, defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look, pcblib
HARD = ('schematic', 'import', 'setup', 'place', 'netcheck', 'check', 'push', 'drc', 'dump', 'gerber', 'gerber_net', 'netlist', 'routes')      # facts, not opinions: these can only be repaired
SOURCES = ('pcb.json', 'spec.md', 'HANDOFF.md', 'placement.json', 'setup.json', 'sim.json', 'fit*.json', 'parts.json', 'texts.json', 'pages/*.py', 'routes/*', 'docs/*.md')
KEY = lambda s: [(0, int(t), '') if t.isdigit() else (1, 0, t) for t in re.findall(r'\d+|\D+', str(s))]


# ---------------------------------------------------------------- what the folder and the board say
def have(*p): return os.path.exists(os.path.join(pcblib.root(), *p))
def text(*p): return open(os.path.join(pcblib.root(), *p), encoding='utf-8', errors='replace').read() if have(*p) else ''
def data(*p, default=None): return json.loads(text(*p)) if have(*p) else default
def files(*pat): return sorted(f for p in pat for f in glob.glob(os.path.join(pcblib.root(), *p.split('/'))) if os.path.isfile(f))
def digest(*x): return hashlib.sha1('\n'.join(map(str, x)).encode()).hexdigest()[:10]
def of(*pat): return digest(*[os.path.basename(f) + open(f, encoding='utf-8', errors='replace').read().replace('\r', '') for f in files(*pat)])


class Now:
    """everything that is asked more than once, read once per round"""
    def __init__(self):
        self.B = pcblib.Board() if have('build', 'board.json') and data('build', 'board.json')['comp'] else None; self.conf = pcblib.config(); self.done = data('build', 'auto.json', default={}); self.err = ''; self._pics = None
        self.board = look.state(self.B) if self.B else '-'; self.parts = look.parts_state() if self.B else '-'; self.pages = {}
        if have('pages'):
            import sch_build
            for f in files('pages/*.py'):
                try:
                    with contextlib.redirect_stdout(io.StringIO()): self.pages[os.path.basename(f)[:-3]] = sch_build.load(os.path.basename(f)[:-3])
                except (Exception, SystemExit) as e: self.err += '%s: %s ' % (os.path.basename(f), e)
        self.refs = {p['ref']: p for P in self.pages.values() for p in P['parts']}; self.accepted = defaultdict(set)
        for l in text('docs', 'accepted.md').splitlines():
            c = [q.strip() for q in l.strip().strip('|').split('|')]
            if len(c) >= 4 and re.match(r'\d{4}-', c[0]): self.accepted[c[1]].add(c[2])

    def pictures(self):
        if self._pics is None: self._pics = look.status()
        return self._pics


def leftovers(f):
    """template lines nobody has filled in"""
    t = text(*f.split('/')); return [l.strip()[:60] for l in t.splitlines() if '<<' in l or re.search(r'<name[^>]*>|`<name>`', l) or re.fullmatch(r'\s*(?:\d+\.|-)\s*', l)] if t else ['missing']


# ---------------------------------------------------------------- the steps. need(n) -> what is still missing (empty = done); cmd = what a script can do about it; key(n) = the state its result belongs to
class Step:
    def __init__(self, name, what, need=None, cmd=(), key=None, how='', mode='design audit'): self.name, self.what, self._need, self.cmd, self.key, self.how, self.mode = name, what, need, cmd, key, how, mode

    def need(self, n):
        if self._need:
            r = self._need(n); return [] if r and self.name not in HARD and digest(*r) in n.accepted[self.name] else r
        d = n.done.get(self.name); k = self.key(n)
        if not d or d['key'] != k: return ['not done yet' if not d else 'something it depends on has changed']
        return [] if d['ok'] or (self.name not in HARD and digest(d['key'], d['last']) in n.accepted[self.name]) else [d['last']]


def spec(n):
    t = text('spec.md')
    if not t: return ['no spec.md: copy templates/spec.md and fill it in with the owner']
    r = ['still from the template: ' + l for l in leftovers('spec.md')[:4]]; return r + (['no rail in the table of rails (name, volts, amperes)'] if not re.search(r'^\|[^|]*\w[^|]*\|[^|]*\|[^|]*\d', t, re.M) else [])


def facts(n):
    s = text('spec.md'); ic = {p['lcsc']: r for r, p in n.refs.items() if re.match(r'U\d', r) and p.get('lcsc')}; miss = ['%s (%s)' % (r, c) for c, r in ic.items() if c not in s]
    return (['no line in spec.md with the facts from the datasheet of ' + ', '.join(sorted(miss, key=KEY))] if miss else []) + ([] if not ic or files('docs/datasheets/*.pdf') else ['no datasheet in docs/datasheets'])


def lone(n):
    d = data('build', 'netlist.json')
    if not d: return ['no net list']
    N = defaultdict(list); [N[i.get('net')].append('%s.%s' % (c['props'].get('Designator'), k)) for c in d['components'].values() for k, i in c['pinInfoMap'].items() if i.get('net')]
    return ['%s has only one pin (%s)' % (k, v[0]) for k, v in sorted(N.items()) if len(v) == 1]


def placement(n):
    if not have('placement.json'): return ['no placement.json']
    P = {r[0] for r in data('placement.json')}; a, b = sorted(set(n.refs) - P, key=KEY), sorted(P - set(n.refs), key=KEY); return ['without a place: ' + ', '.join(a[:30])] * bool(a) + ['placed, but not in the schematic: ' + ', '.join(b[:30])] * bool(b)


def placed(n):
    if not n.B: return ['the board is not read yet']
    C = {c[0]: c for c in n.B.d['comp']}; r = []
    for d, x, y, a, s, *_ in data('placement.json'):
        c = C.get(d)
        if not c or math.dist(c[2:4], (x, y)) > .02 or abs((c[4] - a + 180) % 360 - 180) > .1 or c[1] != (2 if s == 'bottom' else 1): r.append(d)
    return ['not at its place on the board: ' + ', '.join(r[:20])] if r else []


def pushed(n):
    import epcb
    if not n.B or not have('build', 'pushed.json'): return ['the copper of routes/ is not on the board yet']
    d, a, kept = epcb.plan(n.B.d); k = ['%d %s to %s' % (len(v), t, w) for m, w in ((a, 'create'), (d, 'delete')) for t, v in m.items() if v]; return ['board and routes/ differ: ' + ', '.join(k)] if k else []


def drc(n):
    d = data('build', 'drc_state.json')
    if not d or d['state'] != n.board: return ['no DRC for the present board']
    return ['%d errors, %d of them unconnected (build/drc.json)' % (d['errors'], d['open'])] if d['errors'] else []


def sim(n):
    s = data('sim.json')
    if not s: return ['no sim.json: describe the real currents, losses and cases (templates/sim.json, references/power-heat.md)']
    return ['sim.json has no "%s"' % k for k in ('flow', 'heat') if not s.get(k)] + ([] if s.get('time') or s.get('charge') else ['sim.json has no "time": largest load step, hot plugging, charging'])


def judged(*topics):
    def f(n): return ['%s build/%s' % (s, p.replace(os.sep, '/')) for t, p, now, how, s in n.pictures() if s != 'ok' and (not topics or t.startswith(topics))] if n.B else ['the board is not read yet']
    return f


def machine(*topics):
    """pictures that a script can make: only the ones nobody made yet or that are too old"""
    def f(n):
        if not n.B: return ['the board is not read yet']
        return ['%s build/%s' % (s, p.replace(os.sep, '/')) for t, p, now, how, s in n.pictures() if s in ('NO PICTURE', 'OUTDATED') and isinstance(how, list) and (not topics or t.startswith(topics))]
    return f


def answers(n):
    d = data('build', 'audit', 'result.json'); r = [] if d else ['no audit yet']
    for c in (d or {'checks': []})['checks']:
        if c['name'] in ('pictures', 'labels') or c['word'] == 'ok' or (c['name'] not in HARD and c['key'] in n.accepted[c['name']]): continue
        r.append('%s says "%s": %s  (build/audit/%s.txt)' % (c['name'], c['word'], c['last'][:110], c['name']))
    return r


def layout(): import layout as m; return m
def documents(n): return ['%s: %s' % (f, ', '.join(l[:2])) for f in ('docs/bringup.md', 'docs/ordering.md', 'HANDOFF.md') for l in [leftovers(f)] if l]
def nets_told(n): return [] if n.conf.get('power_nets') and n.conf.get('fast_nets') is not None else ['pcb.json: fill in "power_nets" and "fast_nets" (an empty list says there are none)']
def report(n): return [] if len(text('docs', 'report.md').split()) > 80 else ['no docs/report.md: findings sorted by damage, with place, evidence and the smallest fix']
def reviewed(n): import review; return review.need('main') if n.B else ['the board is not read yet']
def last_look(n): import review; return review.need('final') if n.B else ['the board is not read yet']
def exists(*pat): return lambda n: [] if files(*pat) else ['missing: ' + ' or '.join(pat)]


D = 'design'
STEPS = [
    Step('spec', 'what the board is', spec, how='workflow.md 1', mode=D),
    Step('pages', 'schematic pages as code', lambda n: [n.err] if n.err else [] if n.refs else ['no pages/*.py'], how='schematic.md, blocks.md', mode=D),
    Step('facts', 'datasheet facts of every chip', facts, how='datasheets.md', mode=D),
    Step('schematic', 'pages in EasyEDA, schematic check, net list', cmd=(['sch_build.py', 'update'], ['sch_build.py', 'drc'], ['epcb.py', 'netlist']), key=lambda n: of('pages/*.py', 'parts.json') + str(n.conf.get('power_nets')), mode=D),
    Step('lone', 'nets with a single pin', lone, how='schematic.md: a typing error or a forgotten connection? If it is wanted, accept it', mode=D),
    Step('circuit rules', "the EasyEDA maker's own check of the circuit", cmd=(['sch_review.py'],), key=lambda n: of('pages/*.py', 'parts.json'), how='schematic.md: repair each finding, or accept with the reason', mode=D),
    Step('stock', 'can the parts be bought', cmd=(['parts.py', 'bom'],), key=lambda n: of('pages/*.py', 'parts.json') + time.strftime('%Y-%W'), how='datasheets.md: choose another part, or accept with the reason', mode=D),
    Step('import', 'parts and nets on the board', cmd=(['epcb.py', 'import'],), key=lambda n: of('pages/*.py', 'parts.json'), mode=D),
    Step('setup.json', 'outline, layers, rules', exists('setup.json'), how='files.md, jlcpcb.md, templates/setup.json', mode=D),
    Step('setup', 'outline, layers, rules on the board', cmd=(['epcb.py', 'setup', 'setup.json'],), key=lambda n: of('setup.json') + digest(*sorted({p[2] for p in n.B.pads} if n.B else [])), mode=D),
    Step('schematic pictures', 'open every page and judge it', judged('schematic'), how='open them, then `look.py note`', mode=D),
    Step('fit.json', 'the case and what lies above, below, beside the board', exists('fit*.json'), how='mechanics.md: boxes are enough. Before the placement, because it decides the placement. Accept only when really nothing is near'),
    Step('room', 'how tall may a part be, and where', machine('room for parts'), cmd=(['look.py', 'make', 'room for parts'],), how='read build/auto_last.txt. Needs the CAD environment of `fit3d.py -h`', mode=D),
    Step('room judged', 'where do tall parts, plugs, hands have space', judged('room for parts'), how='mechanics.md: open build/3d/fit*_room.png, decide where the tall parts go, then `look.py note`', mode=D),
    Step('placement.json', 'a place for every part', placement, how='routing.md, Placement', mode=D),
    Step('place', 'parts at their places', placed, cmd=(['epcb.py', 'place', 'placement.json'],), mode=D),
    Step('netcheck', 'every pad has the net of the pages', cmd=(['epcb.py', 'netcheck'],), key=lambda n: of('pages/*.py') + n.board, mode=D),
    Step('overlaps', 'no two parts on one place', cmd=(['rt.py', 'parts'],), key=lambda n: n.parts, how='move the parts; an L-shaped neighbour may be accepted after a look', mode=D),
    Step('placement pictures', 'photos and fit pictures', machine('placement', 'mechanical'), cmd=(['look.py', 'make', 'placement', 'mechanical'],), how='read build/auto_last.txt. The fit pictures need the CAD environment of `fit3d.py -h`'),
    Step('placement judged', 'open them and judge the placement', judged('placement', 'mechanical'), how='routing.md, mechanics.md; then `look.py note`'),
    Step('routes', 'copper written by hand', exists('routes/ORDER'), how='routing.md: block by block, look after each one', mode=D),
    Step('check', 'design rules and open nets of routes/', cmd=(['rt.py', 'check'],), key=lambda n: of('routes/*') + n.parts + str(n.conf['rules']), how='routing.md: go on routing', mode=D),
    Step('push', 'copper on the board', pushed, cmd=(['epcb.py', 'push'],), mode=D),
    Step('drc', "EasyEDA's own rule check", drc, cmd=(['epcb.py', 'dump'], ['epcb.py', 'drc'])),
    Step('nets', 'which nets carry power, which are fast', nets_told, how='files.md, pcb.json'),
    Step('sim.json', 'currents, losses, cases', sim, how='power-heat.md'),
    Step('pictures', 'routing, current, heat, behaviour over time', machine(), cmd=(['look.py', 'make'],)),
    Step('judged', 'open every picture and judge it', judged(), how='routing.md, power-heat.md; improve the copper or write `look.py note`'),
    Step('close-ups', 'every chip, plug, coil on a real picture', lambda n: ['%s: no picture of the present copper' % r[0] for r in layout().pictures(layout().rows(n.B))] if n.B else ['the board is not read yet'], cmd=(['layout.py', 'shots'],)),
    Step('layout walk', 'loops, return, EMC, heat, place, part by part', lambda n: layout().need(n.B) if n.B else ['the board is not read yet'], how='routing.md "The layout walk": open build/layout/*.png, repair what you would not defend, then `layout.py judge file.json`'),
    Step('audit', 'all checks on the board as it is now', cmd=(['audit.py'],), key=lambda n: n.board + of('sim.json', 'fit*.json') + str(data('build', 'silk.json')) + str(n.conf['rules']) + str(n.conf.get('fast_nets')) + str(n.conf.get('esd')), how='read build/audit/SUMMARY.md'),
    Step('answers', 'every "look" of the audit repaired or explained', answers, how='go to the place in a picture, then repair it or `auto.py accept <check> "reason"`'),
    Step('review', 'somebody tried to prove you wrong', reviewed, how='review-team.md, `review.py`. No agents allowed? Take the roles yourself, one after the other', mode=D),
    Step('silkscreen', 'labels readable and beside their part', cmd=(['labels.py', 'check'],), key=lambda n: n.board + of('texts.json') + str(data('build', 'silk.json')), how='`labels.py texts / plan / apply --hide`, last of all; then new photos', mode=D),
    Step('documents', 'first power-up, order, hand-over', documents, how='templates/bringup.md, ordering.md, HANDOFF.md, firmware-rules.md', mode=D),
    Step('points', 'measuring points of the documents hit the right pads', cmd=(['fab.py', 'points', 'docs/bringup.md'],), key=lambda n: n.board + of('docs/bringup.md'), mode=D),
    Step('last look', 'changes, labels, documents, files for the order', last_look, how='review-team.md: `review.py`, a round `final` when anything has changed since the last one', mode=D),
    Step('report', 'findings for the owner', report, how='review-board.md 5', mode='audit')]


def mode(n): return n.conf.get('mode') or ('design' if have('pages') or have('spec.md') or have('routes') else 'audit')


def status(n, quiet=False):
    """[(step, missing)] of all steps in this mode"""
    R = []
    for s in STEPS:
        if mode(n) in s.mode:
            try: R.append((s, s.need(n)))
            except SystemExit as e: R.append((s, [str(e)[:200]]))
    if not quiet:
        first = next((s for s, m in R if m), None); print('%s, %s: %d of %d steps done' % (n.conf.get('name'), 'new design' if mode(n) == 'design' else 'check of an existing board', sum(not m for s, m in R), len(R)))
        for s, m in R: print('%-3s %-19s %-52s %s' % ('ok' if not m else '>>' if s is first else '..', s.name, s.what, ('' if s.cmd else 'YOU: ') + m[0][:150] + (' (+%d)' % (len(m) - 1) if len(m) > 1 else '') if m else ''))
    return R


def log(line): open(pcblib.path('build', 'auto.log'), 'a', encoding='utf-8').write(time.strftime('%Y-%m-%d %H:%M:%S ') + line + '\n')


def execute(s):
    """run the commands of a step, remember for which state the result holds"""
    out, code, t0 = [], 0, time.time()
    for c in s.cmd:
        print('== %s: %s' % (s.name, ' '.join(c)), flush=True)
        p = subprocess.Popen([sys.executable, os.path.join(HERE, c[0]), *c[1:]], cwd=pcblib.root(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONUTF8': '1'})
        L = [l.rstrip() for l in p.stdout]; code = p.wait(); out += L; print('\n'.join('   ' + l[:220] for l in (L if len(L) < 14 else L[:4] + ['...  %d lines, all in build/auto_last.txt' % len(L)] + L[-8:])), flush=True)
        if code: break
    open(pcblib.path('build', 'auto_last.txt'), 'w', encoding='utf-8').write('\n'.join(out)); last = ' / '.join([l.strip() for l in out if l.strip()][-2:])[:300]; n = Now()
    if s.key:
        ok = not code or s.name == 'audit'                      # the audit always counts as run; its findings are answered in the next step
        n.done[s.name] = {'key': s.key(n), 'ok': ok, 'last': last, 'when': time.strftime('%Y-%m-%d %H:%M')}; json.dump(n.done, open(pcblib.path('build', 'auto.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    log('%s %s, %.0f s: %s' % (s.name, 'ok' if not code else 'exit %d' % code, time.time() - t0, last[:160])); return code


def go():
    ran = Counter()
    if have('build', 'board.json') and mode(Now()) == 'design' and have('build', 'pushed.json'): subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'dump'], cwd=pcblib.root(), stdout=subprocess.DEVNULL)      # the owner may have changed something in EasyEDA
    elif not have('build', 'board.json') and mode(Now()) == 'audit': subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'dump'], cwd=pcblib.root())
    while True:
        n = Now(); R = status(n, True); s, m = next(((s, m) for s, m in R if m), (None, None))
        if s is None: print('FINISHED: all %d steps are done for the present state of the board. %s' % (len(R), 'Next: `auto.py release`' if mode(n) == 'design' else 'Next: give the owner docs/report.md')); return 0
        if s.cmd and ran[s.name] < 2 and not (s.key and ran[s.name]):          # a step with a result is not repeated: the same input gives the same answer
            ran[s.name] += 1; code = execute(s)
            if not code or s.name in ('audit', 'pictures', 'placement pictures', 'drc'): continue
            n = Now(); m = s.need(n)
            if not m: continue
        print('\n%s: %s\n%s\nHow: %s' % ('STOPPED at ' + s.name if s.cmd else 'YOUR TURN, ' + s.name, s.what, '\n'.join('  - ' + q[:400] for q in m[:14]) + ('\n  ... %d more' % (len(m) - 14) if len(m) > 14 else ''), s.how or 'read build/auto_last.txt, repair the cause')); print('Then `auto.py go` again.'); return 1 if s.cmd else 3


def accept(name, why):
    n = Now(); s = next((s for s in STEPS if s.name == name), None); c = next((c for c in (data('build', 'audit', 'result.json') or {'checks': []})['checks'] if c['name'] == name), None)
    if name in HARD: sys.exit('%s is a fact, not an opinion: it can only be repaired' % name)
    if len(why.split()) < 5: sys.exit('say why this is all right, so that the owner or the next session can judge it')
    if c and c['word'] != 'ok': k = c['key']
    elif s: m = s.need(n); d = n.done.get(name); k = None if not m else digest(*s._need(n)) if s._need else digest(d['key'], d['last']) if d and d['key'] == s.key(n) else sys.exit('run it first: `auto.py go`')
    else: sys.exit('no such step or check: %s' % name)
    if k is None: return print('nothing to accept, %s is done' % name)
    new = not have('docs', 'accepted.md')
    with open(pcblib.path('docs', 'accepted.md'), 'a', encoding='utf-8', newline='\n') as f: f.write(('# Accepted on purpose\n\nWritten by `auto.py accept`. Each line holds for one result only; when the result changes the question comes back.\n\n| when | what | result | reason |\n|---|---|---|---|\n' if new else '') + '| %s | %s | %s | %s |\n' % (time.strftime('%Y-%m-%d %H:%M'), name, k, ' '.join(why.split()).replace('|', '/')))
    log('accepted %s: %s' % (name, why[:150])); print('accepted: %s' % name)


# ---------------------------------------------------------------- changes: before, after, back
def backup(note):
    subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'up'], cwd=pcblib.root(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)      # finds the window and the file again
    d = os.path.join(pcblib.root(), 'backup', time.strftime('%Y%m%d_%H%M%S_') + (re.sub(r'\W+', '_', note)[:40].strip('_') or 'backup'))
    for f in files(*SOURCES, 'build/board.json', 'build/netlist.json', 'build/netlist.txt', 'build/pushed.json', 'build/pins.json', 'build/sch/ids.json', 'build/sch/built.json', 'build/setup_last.json'): t = os.path.join(d, os.path.relpath(f, pcblib.root())); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(f, t)
    open(os.path.join(d, 'NOTE.txt'), 'w', encoding='utf-8').write(note + '\n'); src = pcblib.config().get('file')
    if src and os.path.exists(src):
        try: import epcb; epcb.js('save')
        except SystemExit as e: print('note: EasyEDA did not save (%s); the copy holds the last saved state' % str(e)[:120])
        w = os.path.dirname(src); own = os.path.basename(w).lower() == os.path.splitext(os.path.basename(src))[0].lower()      # a project folder of its own, or a single file among others
        shutil.copytree(w, os.path.join(d, 'easyeda', os.path.basename(w))) if own else (os.makedirs(os.path.join(d, 'easyeda')), shutil.copy2(src, os.path.join(d, 'easyeda')))
    else:                                                                   # a project without a file of its own on this disk: let EasyEDA export it
        try:
            import epcb; name, b = epcb.grab('project', pcblib.config().get('name') or 'project') or sys.exit('EasyEDA gave no file'); e = os.path.join(d, 'easyeda'); os.makedirs(e, exist_ok=True)
            n = re.sub(r'[^\w.-]+', '_', name or 'project'); n += '' if n.lower().endswith('.epro2') else '.epro2'; open(os.path.join(e, n), 'wb').write(b); print('project exported to the backup: %s, %d KB' % (n, len(b) // 1024))
        except (SystemExit, Exception) as x: print('WARNING: the EasyEDA project itself is NOT in this backup, only the sources are (%s)' % str(x)[:160])
    return d


def begin(what):
    subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'dump'], cwd=pcblib.root()); subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'netlist'], cwd=pcblib.root())
    d = backup(what); log('begin: ' + what); print('%s\nNow change the source files. Then `auto.py go`, and `auto.py diff` to see that nothing else changed.' % d)


def backups(): return sorted(d for d in glob.glob(os.path.join(pcblib.root(), 'backup', '*')) if os.path.isdir(d))


def pick(name=None):
    L = [d for d in backups() if not name or name in os.path.basename(d)]
    if not L: sys.exit('no backup' + (' with "%s" in its name' % name if name else ': `auto.py begin "what I change"` makes one'))
    return L[-1]


def circuit(f):
    P, N = {}, defaultdict(set)
    if not os.path.exists(f): return P, N
    for c in json.load(open(f, encoding='utf-8'))['components'].values():
        p = c['props']; d = p.get('Designator'); P[d] = (p.get('Value') or p.get('Manufacturer Part') or '', p.get('Supplier Part') or '', 'not fitted' if p.get('Add into BOM') == 'no' else 'fitted')
        for k, i in c['pinInfoMap'].items(): N[i.get('net') or 'NC'].add('%s.%s' % (d, k))
    return P, N


FILES = ('spec.md', 'placement.json', 'HANDOFF.md', 'setup.json', 'sim.json', 'fit*.json', 'docs/*.md')


def where(s):
    """box of an EasyEDA polygon in mm, front view"""
    try: b = pcblib.eda_poly(s).bounds; return '(%.2f, %.2f) to (%.2f, %.2f)' % b
    except Exception: return hashlib.sha1(json.dumps(s).encode()).hexdigest()[:8]


def filestate(d):
    """settings and documents of a project or of a backup: {file: fingerprint}, without the lists that the tools write themselves"""
    return {os.path.relpath(f, d).replace(os.sep, '/'): hashlib.sha1(open(f, 'rb').read().replace(b'\r', b'')).hexdigest()[:10] for g in FILES for f in glob.glob(os.path.join(d, *g.split('/'))) if os.path.basename(f) not in ('looked.md', 'layout.md', 'review.md')}


def compare(na, nb, ba, bb, fa=None, fb=None):
    """two net lists, two board dumps, two filestates: old and new"""
    P, N = circuit(na); Q, M = circuit(nb); c = 0; short = lambda s: ' '.join(sorted(s, key=KEY)[:14]) + (' +%d' % (len(s) - 14) if len(s) > 14 else '')
    for r in sorted(set(P) | set(Q), key=KEY):
        if P.get(r) != Q.get(r): c += 1; print('part  %-6s %s -> %s' % (r, ', '.join(P[r]) if r in P else '(new)', ', '.join(Q[r]) if r in Q else '(gone)'))
    for k in sorted(set(N) | set(M), key=KEY):
        a, b = N.get(k, set()) - M.get(k, set()), M.get(k, set()) - N.get(k, set())
        if a or b: c += 1; print('net   %-14s%s%s' % (k, ' loses ' + short(a) if a else '', ' gets ' + short(b) if b else ''))
    if os.path.exists(ba) and os.path.exists(bb):
        A, B = [json.load(open(g, encoding='utf-8')) for g in (ba, bb)]; X, Y = [{q[0]: q for q in b['comp']} for b in (A, B)]
        for r in sorted(set(X) & set(Y), key=KEY):
            u, v = X[r], Y[r]
            if math.dist(u[2:4], v[2:4]) > .01 or abs((u[4] - v[4] + 180) % 360 - 180) > .1 or u[1] != v[1]: c += 1; print('moved %-6s (%.2f, %.2f) %g -> (%.2f, %.2f) %g%s' % (r, *u[2:5], *v[2:5], ' OTHER SIDE' if u[1] != v[1] else ''))
        def copper(b):
            o = defaultdict(lambda: [0., 0, 0])
            for l in b['line']: o[l[1]][0] += math.dist(l[3:5], l[5:7])
            for l in b['via']: o[l[1]][1] += 1
            for l in b['fill'] + b['pour']: o[l[1]][2] += 1
            return o
        U, V = copper(A), copper(B)
        for k in sorted(set(U) | set(V), key=KEY):
            if abs(U[k][0] - V[k][0]) > .05 or U[k][1:] != V[k][1:]: c += 1; print('copper %-14s tracks %.1f -> %.1f mm, vias %d -> %d, areas %d -> %d' % (k or '(no net)', U[k][0], V[k][0], U[k][1], V[k][1], U[k][2], V[k][2]))
        def forms(b):                                                                 # keep-outs, cut-outs, outline: without a net, yet they change the copper and the fit
            o = Counter()
            for r in b['region']: o['keep-out on %s' % {1: 'the top', 2: 'the bottom', 12: 'all layers'}.get(r[1], 'inner layer %s' % (r[1] - 13 if r[1] > 14 else r[1])), where(r[2])] += 1
            for f in b['fill']:
                if f[2] == 12 or 5 <= f[2] <= 8: o[{5: 'opening in the top mask', 6: 'opening in the bottom mask', 7: 'top paste', 8: 'bottom paste'}.get(f[2], 'cut-out'), where(f[3])] += 1
            for s in b.get('outline') or []: o['outline', where(s)] += 1
            return o
        U, V = forms(A), forms(B)
        for k in sorted(set(U) | set(V)):
            if U[k] != V[k]: c += 1; print('%-6s %s: %s' % ('new' if V[k] > U[k] else 'gone', *k))
    for f in sorted(set(fa) | set(fb)) if fa and fb else ():
        if fa.get(f) != fb.get(f): c += 1; print('file   %s %s' % (f, 'is new' if f not in fa else 'is gone' if f not in fb else 'changed'))
    print('%d differences. Each one must be a part of the change you wanted.' % c if c else 'nothing has changed')


def diff(name=None):
    d = pick(name); new = lambda f: os.path.join(pcblib.root(), 'build', f); print('since %s' % os.path.basename(d)); compare(os.path.join(d, 'build', 'netlist.json'), new('netlist.json'), os.path.join(d, 'build', 'board.json'), new('board.json'), filestate(d), filestate(pcblib.root()))


def restore(a):
    if not a:
        for d in backups(): print(os.path.basename(d), '|', open(os.path.join(d, 'NOTE.txt'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(d, 'NOTE.txt')) else '')
        return print('auto.py restore <name> [file ...]')
    d = pick(a[0]); want = [w.replace('\\', '/') for w in a[1:]]; safe = backup('before restore of ' + os.path.basename(d)); L = [f for f in sorted(glob.glob(os.path.join(d, '**', '*'), recursive=True)) if os.path.isfile(f)]; k = 0
    for f in L:
        r = os.path.relpath(f, d).replace(os.sep, '/')
        if r == 'NOTE.txt' or r.startswith(('easyeda/', 'build/')) or r == 'pcb.json' and 'pcb.json' not in want or (want and r not in want): continue
        t = os.path.join(pcblib.root(), *r.split('/')); os.makedirs(os.path.dirname(t), exist_ok=True); shutil.copy2(f, t); k += 1; print('  ', r)
    extra = [os.path.relpath(f, pcblib.root()) for f in files('pages/*.py', 'routes/*.py') if not os.path.exists(os.path.join(d, os.path.relpath(f, pcblib.root())))]
    print('%d files put back; the state before is in %s' % (k, os.path.basename(safe))); print('newer files that the backup does not know: %s' % extra if extra and not want else '', end='\n' if extra and not want else ''); print('Run `auto.py go`: it brings EasyEDA to these sources. The copy of the whole project is in %s, open it with `epcb.py open` only in another folder.' % os.path.join('backup', os.path.basename(d), 'easyeda'))


# ---------------------------------------------------------------- the files for the order
def release(a):
    draft = '--draft' in a; a = [x for x in a if x != '--draft']; n = Now(); run = lambda *c: subprocess.run([sys.executable, os.path.join(HERE, c[0]), *c[1:]], cwd=pcblib.root(), env={**os.environ, 'PYTHONUTF8': '1'}).returncode
    if run('epcb.py', 'dump'): sys.exit('the board could not be read')
    n = Now(); left = [(s, m) for s, m in status(n, True) if m]
    if left and not draft: sys.exit('not ready, %d steps are open: %s\n`auto.py go` leads through them; --draft makes a set that is marked as not checked' % (len(left), ', '.join(s.name for s, m in left)))
    for c in (['epcb.py', 'gerber'], ['epcb.py', 'netlist'], ['gerber_check.py', '.'], ['fab.py', 'all']):
        if run(*c) and not draft: sys.exit('%s found a fault: nothing was released' % ' '.join(c))
    run('epcb.py', 'extras')                                                 # nice to have: no reason to stop
    if Now().board != n.board: sys.exit('the board changed while the files were made, run it again')
    rev = re.sub(r'[^\w.-]', '_', a[0]) if a else 'V1'; base = os.path.join(pcblib.root(), 'release', '%s%s_%s' % ('DRAFT_' if draft else '', rev, time.strftime('%Y-%m-%d'))); d = base; k = 1
    while os.path.exists(d): k += 1; d = '%s_%d' % (base, k)
    os.makedirs(d)
    for f, t in [('build/gerber/gerber.zip', ''), ('build/fab/bom.csv', ''), ('build/fab/positions.csv', ''), ('build/fab/assembly.pdf', ''), ('build/fab/ipc356.356a', ''), ('build/netlist.txt', ''), ('build/audit/SUMMARY.md', 'audit.md'), ('build/shots/photo_top.png', ''), ('build/shots/photo_bottom.png', '')] + [('docs/' + os.path.basename(f), '') for f in files('docs/*.md') if os.path.basename(f) != 'looked.md']:
        if have(*f.split('/')): shutil.copy2(os.path.join(pcblib.root(), *f.split('/')), os.path.join(d, t or os.path.basename(f)))
    q = data('build', 'drc_state.json') or {}; L = ['%s %s, %s%s' % (n.conf.get('name'), rev, time.strftime('%Y-%m-%d %H:%M'), '   DRAFT, NOT CHECKED: ' + ', '.join(s.name for s, m in left) if left else ''), 'board state %s; DRC %s errors, %s unconnected' % (n.board, q.get('errors', '?') if q.get('state') == n.board else '? (another state)', q.get('open', '?')), 'All values in these files are calculated. Measured so far: see docs, nothing if it does not say so.', 'Order the file set of ONE release folder only. After any change of the board make a new release.', '']
    for f in sorted(os.listdir(d)): L.append('%s  %s' % (hashlib.sha256(open(os.path.join(d, f), 'rb').read()).hexdigest(), f))
    open(os.path.join(d, 'MANIFEST.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n'); json.dump({'state': n.board, 'folder': os.path.relpath(d, pcblib.root())}, open(pcblib.path('build', 'release.json'), 'w')); log('release ' + os.path.basename(d)); print('\n'.join(L[:3])); print(d, '%d files. Uploading and paying is left to the owner.' % len(os.listdir(d)))


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    c = a[0] if a else 'status'
    if c == 'status':
        n = Now(); R = status(n); r = data('build', 'release.json')
        if r and r['state'] != n.board: print('The files in %s are OLDER than the board: do not order them, make a new release.' % r['folder'])
        return 3 if any(m for s, m in R) else 0
    if c == 'go': return go()
    if c == 'accept' and len(a) > 2: return accept(a[1], ' '.join(a[2:]))
    if c == 'begin' and len(a) > 1: return begin(' '.join(a[1:]))
    if c == 'diff': return diff(*a[1:2])
    if c == 'restore': return restore(a[1:])
    if c == 'release': return release(a[1:])
    sys.exit(__doc__)


if __name__ == '__main__': sys.exit(main(sys.argv[1:]) or 0)
