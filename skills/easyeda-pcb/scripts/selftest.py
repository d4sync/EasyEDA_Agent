"""Do the tools still work? Runs all offline tools on the small finished board in templates/smoke, without EasyEDA, in about a minute.
Half of the tests are boards or reviews with a fault put in on purpose: a check that does not find it is worse than no check.
Use it after installing, after changing a script, and after an update of Python or one of its packages. EasyEDA itself: `epcb.py compat` and templates/smoke/README.md.

  selftest.py            all tests; the last line says how many passed
  selftest.py -k         keep the temporary folder, to look at the pictures"""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SMOKE = os.path.join(HERE, '..', 'templates', 'smoke')


STACK = """import sys; sys.path.insert(0, %r); import epcb, copper
def v(s): L = [x for i, c in enumerate(s['cu']) for x in ([('copper', c)] + ([('dielectric', s['die'][i])] if i < len(s['die']) else []))]; return {'unit': 'mil', 'layers': [{'kind': k, 'thickness': t / .0254} for k, t in L]}
S = copper.STACKS; w = S['JLC04161H-7628']; print('same=%%s thin=%%s two=%%s' %% (epcb.stack_diff(v(w), w), epcb.stack_diff(v(S['JLC04161H-3313']), w), epcb.stack_diff(v(S['2L-1.6']), w)))""" % HERE


def project(top, name, change=None):
    d = os.path.join(top, name); shutil.copytree(SMOKE, d, ignore=shutil.ignore_patterns('finished', '__pycache__')); shutil.copytree(os.path.join(SMOKE, 'finished'), os.path.join(d, 'build')); shutil.move(os.path.join(d, 'build', 'pcb.json'), os.path.join(d, 'pcb.json')); g = os.path.join(d, 'build', 'gerber')
    shutil.unpack_archive(os.path.join(g, 'gerber.zip'), os.path.join(g, 'x'))
    if change: change(d)
    return d


def edit(path, f):
    def go(d): p = os.path.join(d, path); s = open(p, encoding='utf-8').read(); t = f(s); assert t != s, 'the fault could not be put into ' + path; open(p, 'w', encoding='utf-8').write(t)
    return go


def js(path, f):
    def go(s): j = json.loads(s); f(j); return json.dumps(j)
    return edit(path, go)


def run(d, *c):
    p = subprocess.run([sys.executable, c[0] if c[0] == '-c' else os.path.join(HERE, c[0]), *c[1:]], cwd=d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '2'}); return p.returncode, p.stdout + p.stderr


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    top = tempfile.mkdtemp(prefix='epcb_selftest_'); t0 = time.time(); good = project(top, 'good'); T = []
    def test(name, d, cmd, want, code=None): T.append((name, d, cmd, want, code))
    def broken(name, change, cmd, want): test('finds: ' + name, project(top, re.sub(r'\W+', '_', name), change), cmd, want, 'bad')
    test('routes against the rules', good, ['rt.py', 'check'], r'0 errors, \d+ nets checked, 0 open', 0)
    test('copper on the board', good, ['rt.py', 'check', '--board'], r'0 errors, \d+ nets checked, 0 open', 0)
    test('narrow necks', good, ['rt.py', 'neck'], r'neck below 0\.12 mm: 0', 0)
    test('sizes and overlapping parts', good, ['rt.py', 'parts'], r'10 parts, 0 overlapping', 0)
    test('ground via proposals', good, ['rt.py', 'stitch', '8'], r'.', 0)
    test('picture of a region', good, ['rt.py', 'img', 'build/region.png', '0', '0', '40', '30', 'L1'], r'', 0)
    test('Gerbers against the net list', good, ['gerber_check.py', '.'], r'', 0)
    test('facts', good, ['board_check.py'], r'', 0)
    test('making and soldering', good, ['dfm.py'], r'', 0)
    test('EMC rules', good, ['emc_check.py', '--all'], r'', None)
    test('impedance', good, ['impedance.py', '--h'], r'', None)
    test('mechanical fit', good, ['fit3d.py'], r'fit_parts\.png', 0)
    test('height that is left for parts', good, ['fit3d.py', 'room'], r'top side: [\s\S]*OPEN IT before', 0)
    low = lambda d: (js('fit.json', lambda j: j['other'][0]['boxes'].append(['Case lid', -1, -1, 41, 31, 6.6, 7.0]))(d), subprocess.run([sys.executable, os.path.join(HERE, 'fit3d.py'), 'room'], cwd=d, capture_output=True))
    lid = project(top, 'lid', low)
    test('finds: a coil under a low lid', lid, ['fit3d.py', 'room', '10', '10', '16', '16'], r'top +parts up to 0\.\d\d mm', 0)
    test('finds: no free place with enough height', lid, ['rt.py', 'spot', '5', '5', '20', '14', '12', 'top', 'tall', '4'], r'no room for 5\.0 x 5\.0 mm and 4\.0 mm height', None)
    broken('a rib of the case beside a part', js('fit.json', lambda j: j['other'][0]['boxes'].append(['Rib', 24.6, 18, 24.8, 22, 0, 9])), ['fit3d.py'], r'SIDEWAYS|HITS')
    broken('a fit file that cannot be measured', edit('fit.json', lambda t: t.replace('"at": [0, 0]', '"at": [0]')), ['fit3d.py'], r'NOT MEASURED|Error')
    test('part heights', good, ['fit3d.py', 'heights'], r'above the top', 0)
    test('load step and hot plugging', good, ['transient.py'], r'^0 outside a limit', 0)
    test('pictures to look at', good, ['look.py'], r'pictures looked at and judged', 1)
    P = os.path.join('build', 'board.json')
    def shift(j): l = next(r for r in j['line'] if r[1] == 'USB_DP' and abs(r[3] - r[5]) + abs(r[4] - r[6]) > 2); l[4] += .3; l[6] += .3
    broken('a track that moved 0.3 mm', js(P, shift), ['rt.py', 'check', '--board'], r'USB_DP')
    broken('a deleted track', js(P, lambda j: j['line'].__delitem__(slice(0, None))), ['rt.py', 'check', '--board'], r'OPEN')
    def pile(j): a, b = [next(c for c in j['comp'] if c[0] == r) for r in ('R1', 'C1')]; dx, dy = a[2] - b[2], a[3] - b[3]; b[2] += dx; b[3] += dy; b[5] += dx; b[7] += dx; b[6] += dy; b[8] += dy
    broken('two parts on one place', js(P, pile), ['rt.py', 'parts'], r'OVERLAP')
    def swap(j): next(p for p in j['pad'] if p[0] == 'R1' and p[2] == 'GND')[2] = 'VBUS'
    broken('a pad on the wrong net in the Gerbers', js(P, swap), ['gerber_check.py', '.'], r'VBUS')
    def head(d):                                                                      # the keep-out round MH2 forgotten: ground copper below the screw head
        g = os.path.join(d, 'build', 'gerber', 'x'); f = next(os.path.join(g, n) for n in os.listdir(g) if n.endswith('.GTL')); s = open(f, encoding='utf-8').read(); i = s.rindex('M02*')
        open(f, 'w', encoding='utf-8').write(s[:i] + '%ADD99C,0.4*%\nD99*\nX3300000Y-2500000D02*\nG01X3600000Y-2600000D01*\nM02*\n')
    broken('ground copper under a screw head', head, ['dfm.py'], r'hole \(36\.8, 26\.8\) L1: GND from')
    broken('a ground area that lost its vias', js(P, lambda j: j.__setitem__('via', [v for v in j['via'] if not (21 < v[2] < 22 and v[1] == 'GND')])), ['emc_check.py'], r'L1 \(2\d\.\d, 2\d\.\d\): \d\d mm to the next one')
    broken('a measuring point beside the pad', lambda d: (os.makedirs(os.path.join(d, 'docs'), exist_ok=True), open(os.path.join(d, 'docs', 'p.md'), 'w').write('look at U2 (12.0, 14.2), probe TP1 (28.5, 22.0), C1 pin 2 (13.6, 9.9)')), ['fab.py', 'points', 'docs/p.md'], r'C1[\s\S]*points 3, doubtful 1')
    broken('a battery that is too high', js('fit.json', lambda j: j['other'][0]['boxes'][0].__setitem__(6, 7.5)), ['fit3d.py'], r'HITS')
    broken('a part without a 3D model', js(P, lambda j: j['pad'].append(['J9', *j['pad'][0][1:]])), ['fit3d.py', 'heights'], r'NOT CHECKED, no 3D model: .*J9')
    broken('a supply that dips', js('sim.json', lambda j: j['time']['load_step']['regulators'][0].__setitem__('max', .1)), ['transient.py', 'load_step'], r'OUTSIDE THE LIMIT')
    test('finds: a slanted track', project(top, 'slanted', edit(os.path.join('routes', 'b01_usb.py'), lambda t: t.replace('(11.25, 10.75)', '(11.25, 11.6)'))), ['rt.py', 'check'], r'off the 45-degree grid', None)
    broken('a note without content', None, ['look.py', 'note', 'fit_map.png', 'ok'], r'1 refused')
    # workflow, changes, review rounds
    test('where are we', good, ['auto.py'], r'ok +spec[\s\S]*>> +facts', 3)
    test('finds: a design without a specification', project(top, 'no_spec', lambda d: os.remove(os.path.join(d, 'spec.md'))), ['auto.py'], r'>> +spec', 3)
    test('stack-up: EasyEDA against pcb.json', good, ['-c', STACK], r'same=\[\] thin=\[.*0\.099.*0\.210.*\] two=\[.*2 copper', 0)
    test('a fact cannot be accepted', good, ['auto.py', 'accept', 'drc', 'this is really not so bad at all'], r'only be repaired', 1)
    test('a release needs finished steps', project(top, 'release'), ['auto.py', 'release'], r'could not be read|not ready', 1)
    test('parts list', good, ['fab.py', 'bom'], r'bom\.csv 8 lines, 10 parts', 0)
    test('circuit rules of EasyEDA', good, ['sch_review.py'], r'findings|left out')
    import sch_review
    if sch_review.installed():
        def no_r1(j): k = next(k for k, c in j['components'].items() if c['props'].get('Designator') == 'R1'); del j['components'][k]
        broken('a missing resistor on USB-C', js('build/netlist.json', no_r1), ['sch_review.py'], r'P[012] .*CC1')
    test('assembly drawing', good, ['fab.py', 'pdf'], r'assembly\.pdf 10 parts', 0)
    test('free places', good, ['rt.py', 'spot', '1.2', '1.2', '24', '15'], r'places; copper', 0)
    test('no room for a big part', good, ['rt.py', 'spot', '30', '25', '20', '15', '2'], r'no room', 1)
    R90 = os.path.join('routes', 'b90_planes.py')
    broken('a mask opening over two nets', edit(R90, lambda t: t.replace('    return b', "    b.Mask('L1', [(10, 7), (20, 7), (20, 14), (10, 14)])\n    return b")), ['rt.py', 'check'], r'mask opening .* must lie over one net')
    broken('a small via in a power net', edit(os.path.join('routes', 'b02_power.py'), lambda t: t.replace("b.V('VBUS', 7.9, 16.4, 'pwr')", "b.V('VBUS', 7.9, 16.4)")), ['rt.py', 'check'], r'via 0\.20/0\.45, class PWR wants at least 0\.30/0\.60')
    broken('a route to a part that is not on the board yet', edit(R90, lambda t: t.replace('    return b', "    b.V('GND', *P('U9', 1))\n    return b").replace('import Block', 'import Block, P')), ['rt.py', 'check'], r'U9: this part is not on the board')
    broken('a test pad without a track', edit(R90, lambda t: t.replace('    return b', "    b.TP('CC2', 34, 12, 1.0, 'L1')\n    return b")), ['rt.py', 'check'], r'OPEN CC2.*test pad')
    def old(d):                                                                       # a backup in which R3 had another value and another place
        b = os.path.join(d, 'backup', '20260101_000000_before', 'build'); os.makedirs(b); [shutil.copy(os.path.join(d, 'build', f), b) for f in ('board.json', 'netlist.json')]
        f = os.path.join(b, 'netlist.json'); j = json.load(open(f, encoding='utf-8')); c = next(c for c in j['components'].values() if c['props']['Designator'] == 'R3'); c['props']['Value'] = '470'; json.dump(j, open(f, 'w', encoding='utf-8'))
        f = os.path.join(b, 'board.json'); j = json.load(open(f, encoding='utf-8')); c = next(c for c in j['comp'] if c[0] == 'R3'); c[2] += 2; j['region'].pop(); json.dump(j, open(f, 'w', encoding='utf-8'))
    test('what has changed since the backup', project(top, 'changed', old), ['auto.py', 'diff'], r'part  R3 +470[\s\S]*moved R3[\s\S]*new +keep-out[\s\S]*3 differences', 0)
    test('layout walk: what is measured', good, ['layout.py'], r'U1 +NO PICTURE[\s\S]*0 of \d+ parts judged', 1)
    broken('a layout judgement without a place', None, ['layout.py', 'judge', 'U1', 'the capacitor sits close to the chip and the copper is wide enough for everything here'], r'name at least one place')
    broken('a layout judgement without a picture', None, ['layout.py', 'judge', 'U1', 'C1 sits 2 mm from the input pin at (17.0, 11.0), the area is wide, ground vias beside it, nothing to change'], r'no picture of the present copper')
    def team(looked=True, vote=True, decide=None, walk=True):
        def go(d):
            r = os.path.join(d, 'build', 'review', 'r1'); w = lambda f, t: (os.makedirs(os.path.dirname(os.path.join(r, f)), exist_ok=True), open(os.path.join(r, f), 'w', encoding='utf-8').write(t))
            w('round.json', json.dumps({'n': 1, 'kind': 'whole', 'team': ['power', 'emclab'], 'fight': True, 'pictures': 'all', 'walk': 1, 'blind': False, 'state': '-', 'started': '2026-01-01 00:00'})); w('BRIEF.md', 'x'); w('img/A1_L1.png', ''); H = '| ID | severity | topic | place | finding | fix |\n|---|---|---|---|---|---|\n'
            W = '\n## Layout walk\n| place | copper | return, EMC | current, heat | position | verdict |\n|---|---|---|---|---|---|\n| U1 (18.5, 12.0) top | area at pin 3, C1 2 mm away | ground whole below | 0.2 A, 63 C | free on all sides | good, short loop |\n' if walk else ''; w('power.md', W + '\n## Findings\n' + H + '| POWER-1 | MAJOR | power | C1 (14.5, 11.5) L1 | one via for 0.5 A | add a second via |\n'); w('emclab.md', W + '\n## Findings\n' + H + '| EMCLAB-1 | MINOR | EMC | J1 | no clamp on CC1 | add D2 |\n')
            w('w_power/looked.md', '- A1_L1.png: VBUS leaves J1 at (7.9, 11.6) through one via only, second one needed\n'); looked and w('w_emclab/looked.md', '- A1_L1.png: CC1 runs from J1 to R1 without a clamp, 6 mm long, near the edge\n')
            if vote: w('fight_power.md', 'x'); w('fight_emclab.md', 'x'); w('fight_power_answer.md', '| ID | vote | evidence |\n|---|---|---|\n| EMCLAB-1 | REJECT | the pin stands 8 kV by itself, sheet page 5 |\n'); w('fight_emclab_answer.md', '| ID | vote | evidence |\n|---|---|---|\n| POWER-1 | AGREE | 0.7 A per via, one spare is missing |\n| EMCLAB-2 | MAJOR | EMC | J2 | no ground pin beside USB_DP | swap two pins |\n')
            if decide is not None: w('DECISIONS.md', '| ID | who | severity | finding and fix | votes | decision | reason | done |\n|---|---|---|---|---|---|---|---|\n| POWER-1 | power | MAJOR | one via | emclab AGREE | ACCEPTED | one via has no spare at all here | %s |\n' % decide)
        return go
    test('review: the fight is prepared', project(top, 'fight', team(vote=False)), ['review.py', 'fight'], r'2 findings: 1 MAJOR, 1 MINOR[\s\S]*fight_power\.md', 3)
    broken('a reviewer who did not open the pictures', team(looked=False, vote=False), ['review.py', 'fight'], r'emclab: no w_emclab/looked\.md')
    broken('a report that never looked at the layout', team(walk=False, vote=False), ['review.py', 'fight'], r'layout walk has 0 places')
    test('review: votes and new findings', project(top, 'decide', team()), ['review.py', 'decide'], r'3 findings, 1 new from the fight', 3)
    broken('an accepted finding without a repair', team(decide=''), ['review.py', 'close'], r'POWER-1: accepted, but not said')
    test('review: after a repair comes another round', project(top, 'close', team(decide='second via at 7.9 / 12.4, rt.py check and picture')), ['review.py', 'close'], r'1 important ones accepted[\s\S]*start final', 3)
    sim_there = subprocess.run([sys.executable, os.path.join(HERE, 'return_path.py'), 'where'], cwd=good, capture_output=True).returncode == 0
    if sim_there:                                                 # needs node and github.com/d4sync/return_current_sim
        def ground(slot):                                         # a track over a plane, once whole, once with a slot across the way back
            def go(d):
                it = [['area', 'GND', 1, [[.5, .5], [39.5, .5], [39.5, 29.5], [.5, 29.5]]], ['track', 'S', 0, .3, [[8, 15], [32, 15]]]] + ([['clear', 1, [[19.5, 3], [20.5, 3], [20.5, 29.6], [19.5, 29.6]]]] if slot else [])
                for r, x, g in (('U1', 8, 7), ('U2', 32, 33)): it += [['pad', r, '1', 'S', 'top', x, 15, .5, .5], ['pad', r, '2', 'GND', 'top', g, 15, .5, .5], ['via', 'GND', g, 15, .3, .6]]
                json.dump({'w': 40, 'h': 30, 'layers': 2, 'plane': 'GND', 'stack': {'copper': [.035, .035], 'dielectric': [{'h': .2, 'er': 4.4}]}, 'items': it, 'loops': [{'name': 'clock', 'tr': 2e-9, 'from': ['U1.1', 'U1.2'], 'through': [['U2', 'S', 'GND', {'R': 50}]], 'max_nH': 14}]}, open(os.path.join(d, 'draft.json'), 'w'))
            return go
        test('return current: whole plane', project(top, 'plane', ground(False)), ['return_path.py', 'draft', 'draft.json'], r'^clock +\d+\.\d+ .*\d *$', 0)
        broken('return current: a slot across the way back', ground(True), ['return_path.py', 'draft', 'draft.json'], r'^clock .*TOO LARGE: L[\s\S]*Dòng về đi vòng')
        def twice(d): ground(False)(d); f = os.path.join(d, 'draft.json'); j = json.load(open(f)); j['loops'] = [dict(j['loops'][0]) for _ in range(3)]; json.dump(j, open(f, 'w'))
        test('return current: loops with the same name', project(top, 'twice', twice), ['return_path.py', 'draft', 'draft.json'], r'^clock +\d[\s\S]*^clock \(2\) +\d[\s\S]*^clock \(3\) +\d', 0)
        def neck(d): ground(False)(d); f = os.path.join(d, 'draft.json'); j = json.load(open(f)); j['items'][1][3] = .15; j['loops'] = [dict(j['loops'][0], f=0, amps=3, max_mV=100, through=[['U2', 'S', 'GND', {'R': 1}]])]; json.dump(j, open(f, 'w'))
        broken('direct current: 3 A through a 0.15 mm track', neck, ['return_path.py', 'draft', 'draft.json'], r'DC: (\d+)\.\d+ mOhm.*TOO LARGE: drop')
    else: print('NOT TESTED: return_path.py, its simulator or node is not on this computer')
    def drafted(copper=(), move=None):                              # a draft of the finished board
        def go(d):
            P = json.load(open(os.path.join(d, 'placement.json'), encoding='utf-8')); [r.__setitem__(slice(1, 3), move[r[0]]) for r in P if r[0] in (move or {})]; os.makedirs(os.path.join(d, 'drafts', 'A'))
            for n, v in (('placement', P), ('copper', {'items': list(copper)})): json.dump(v, open(os.path.join(d, 'drafts', 'A', n + '.json'), 'w'))
            json.dump({'ONE': ['U1', 'C2'], 'TWO': ['J2']}, open(os.path.join(d, 'drafts', 'blocks.json'), 'w')); [shutil.copytree(os.path.join(d, 'drafts', 'A'), os.path.join(d, 'drafts', n)) for n in ('ONE', 'TWO')]
        return go
    test('draft: the live board is clean', project(top, 'dlive'), ['draft.py', 'check', '.'], r'^\.: 10 parts, 0 errors, 0 to look at, 7 of 7', 0)
    test('draft: pictures', project(top, 'dtiles', drafted()), ['draft.py', 'tiles', 'A'], r'^\d+ pictures\. Open every one', 0)
    test('draft: the real bodies in 3D', project(top, 'd3d', drafted(move={'U1': [19.5, 9.0]})), ['draft.py', 'view3d', 'A', 'v.png', '5', '0', '35', '25'], r'v\.png', 0)
    test('draft: two parts on one place', project(top, 'dpart', drafted(move={'R1': [10.5, 19.0]})), ['draft.py', 'check', 'A'], r'ERROR +PADS of R\d and R\d are 0\.00', 1)
    test('draft: a via hole in a pad', project(top, 'dvia', drafted([['via', 'VBUS', 13.6, 11.25, .3, .6]])), ['draft.py', 'check', 'A'], r'ERROR .*inside the pad of C1\.2', 1)
    test('draft: a track over a foreign pad', project(top, 'dshort', drafted([['track', '3V3', 'L1', .2, [[12.0, 11.25], [15.0, 11.25]]]])), ['draft.py', 'check', 'A'], r'ERROR +track 3V3 and C1\.2: 0\.00 mm apart', 1)
    test('draft: a row of vias cuts the planes', project(top, 'drow', drafted([['via', 'VBUS', 30 + .6 * i, 10, .3, .6] for i in range(6)])), ['draft.py', 'check', 'A'], r'look +a row of vias cuts a slot of 3\.9', 0)
    test('draft: openings travel with their part', project(top, 'dcut', drafted(move={'J1': [6.7, 14]})), ['-c', "import sys; sys.path.insert(0, r'%s'); import draft; from shapely import affinity; a, b = draft.Draft('.').cuts, draft.Draft('A').cuts; assert not a.is_empty; print('moved %%.2f' %% (b.bounds[0] - a.bounds[0]))" % HERE], r'^moved 3\.00', 0)
    test('draft: blocks become one, foreign parts are named', project(top, 'dmerge', lambda d: (drafted(move={'U1': [19.5, 7.0]})(d))), ['draft.py', 'merge', 'ALL', 'ONE', 'TWO'], r'^TWO also moved parts of other blocks, not taken: U1[\s\S]*2 blocks', 0)
    BEND = "import sys; sys.path.insert(0, r'%s'); import bend, shapely; P = bend.Plate(shapely.box(0, 0, 100, 100), nu=.3); P.hold([tuple(q) for q in P.nxy if min(q[0], q[1], 100 - q[0], 100 - q[1]) < .01]); w = P.press(50, 50, 10, 2)[0]; assert abs(w / (.0116 * 1e5 / (22000 * 1.6 ** 3 / 12 / .91)) - 1) < .02; print('plate %%.3f' %% w)" % HERE
    test('bending: a plate from the textbook', project(top, 'bplate'), ['-c', BEND], r'^plate 0\.14', 0)
    rows = {'four corners': [[3, 3], [37, 3], [3, 27], [37, 27]], 'one short side': [[2, 3], [2, 15], [5, 27]]}
    test('bending: a long free half is worse', project(top, 'bend', lambda d: json.dump({'supports': rows}, open(os.path.join(d, 'bend.json'), 'w'))), ['bend.py'], r'^ok +four corners[\s\S]*^(look|TOO MUCH) +one short side', None)
    test('bending: two supports are not enough', project(top, 'bend2', lambda d: json.dump({'supports': {'two': [[3, 3], [37, 27]]}}, open(os.path.join(d, 'bend.json'), 'w'))), ['bend.py'], r'at least three supports', 'bad')
    REFL = "import sys; sys.path.insert(0, r'%s'); import reflect as r; c = {'v': 1, 'MHz': 5, 'path': [['R', 'RS'], ['line', 75, 150, 6.667]], 'load': {'pF': .001}}; a = r.answer(c, .05, [25], 0, 2 ** 15)[2][0].max(); b = r.answer(c, .05, [25], 50, 2 ** 15)[2][0].max(); assert abs(a - 1.5) < .02 and abs(b - 1) < .01, (a, b); print('reflection %%.2f, matched %%.2f' %% (a, b))" % HERE
    test('reflections: 25 ohm into an open 75 ohm line', project(top, 'refl'), ['-c', REFL], r'^reflection 1\.5\d, matched 1\.00', 0)
    test('reflections: length against the wavelength', project(top, 'refl2'), ['reflect.py', 'len', '1.6', '--delay', '6.04', '80', '20'], r'1/20 = 37\.8 mm[\s\S]*80\.0 mm +TRANSMISSION LINE[\s\S]*20\.0 mm +short', 0)
    ok = 0; skip = 0
    def one(t):
        name, d, cmd, want, code = t; c, out = run(d, *cmd); trace = 'Traceback' in out; fine = not trace and re.search(want, out, re.M) is not None and (code is None or (c != 0 if code == 'bad' else c == code)); return name, fine, c, out
    def simulate():                                               # current, then heat, then pictures: one after the other, on a copy of its own, beside the other tests
        sim = project(top, 'sim'); R = []
        c, out = run(sim, 'flow.py'); R.append(('current and voltage drop', c == 0 and 'copper loss' in out, c, out)); c, out = run(sim, 'heat.py'); m = re.findall(r'heat in ([\d.]+) W, out ([\d.]+) W', out); R.append(('temperature, heat in = heat out', c == 0 and bool(m) and all(abs(float(u) - float(v)) < .03 for u, v in m), c, out))
        for w in (['flow', 'full'], ['heat', 'bench']): c, out = run(sim, 'overlay.py', *w, 'top'); R.append(('drawn on the real picture: ' + w[0], c == 0 and os.path.exists(os.path.join(sim, 'build', 'sim', '%s_%s_top.png' % tuple(w))), c, out))
        return R
    with ThreadPoolExecutor(4) as ex: S = ex.submit(simulate); R = list(ex.map(one, T)) + S.result()
    for name, fine, c, out in R: ok += fine; print('%-6s %s' % ('ok' if fine else 'FAILED', name)); print('' if fine else '       exit code %s\n       ' % c + '\n       '.join(out.strip().splitlines()[-6:]) + '\n', end='')
    if '-k' in a: print(top)
    else: shutil.rmtree(top, ignore_errors=True)
    print('%d of %d tests passed, %.0f s' % (ok, len(R), time.time() - t0)); return ok != len(R)


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
