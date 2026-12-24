"""Do the tools still work? Runs all offline tools on the small finished board in templates/smoke, without EasyEDA, in about a minute.
Half of the tests are boards with a fault put in on purpose: a check that does not find it is worse than no check.
Use it after installing, after changing a script, and after an update of Python or one of its packages. EasyEDA itself: `epcb.py compat` and templates/smoke/README.md.

  selftest.py            all tests; the last line says how many passed
  selftest.py -k         keep the temporary folder, to look at the pictures"""
import json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); SMOKE = os.path.join(HERE, '..', 'templates', 'smoke')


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
    p = subprocess.run([sys.executable, os.path.join(HERE, c[0]), *c[1:]], cwd=d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300, env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '2'}); return p.returncode, p.stdout + p.stderr


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    top = tempfile.mkdtemp(prefix='epcb_selftest_'); t0 = time.time(); good = project(top, 'good'); T = []
    def test(name, d, cmd, want, code=None): T.append((name, d, cmd, want, code))
    def broken(name, change, cmd, want): test('finds: ' + name, project(top, re.sub(r'\W+', '_', name), change), cmd, want, 'bad')
    test('routes against the rules', good, ['rt.py', 'check'], r'0 errors, \d+ nets checked, 0 open', 0)
    test('copper on the board', good, ['rt.py', 'check', '--board'], r'0 errors, \d+ nets checked, 0 open', 0)
    test('narrow necks', good, ['rt.py', 'neck'], r'neck below 0\.12 mm: 0', 0)
    test('sizes and overlapping parts', good, ['rt.py', 'parts'], r'9 parts, 0 overlapping', 0)
    test('ground via proposals', good, ['rt.py', 'stitch', '8'], r'.', 0)
    test('picture of a region', good, ['rt.py', 'img', 'build/region.png', '0', '0', '40', '30', 'L1'], r'', 0)
    test('Gerbers against the net list', good, ['gerber_check.py', '.'], r'', 0)
    test('facts', good, ['board_check.py'], r'', 0)
    test('making and soldering', good, ['dfm.py'], r'', 0)
    test('EMC rules', good, ['emc_check.py', '--all'], r'', None)
    test('impedance', good, ['impedance.py', '--h'], r'', None)
    test('mechanical fit', good, ['fit3d.py'], r'fit_parts\.png', 0)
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
    broken('a battery that is too high', js('fit.json', lambda j: j['other'][0]['boxes'][0].__setitem__(6, 7.5)), ['fit3d.py'], r'HITS')
    broken('a part without a 3D model', js(P, lambda j: j['pad'].append(['J9', *j['pad'][0][1:]])), ['fit3d.py', 'heights'], r'NOT CHECKED, no 3D model: .*J9')
    broken('a supply that dips', js('sim.json', lambda j: j['time']['load_step']['regulators'][0].__setitem__('max', .1)), ['transient.py', 'load_step'], r'OUTSIDE THE LIMIT')
    test('finds: a slanted track', project(top, 'slanted', edit(os.path.join('routes', 'b01_usb.py'), lambda t: t.replace('(11.25, 10.9)', '(11.25, 11.6)'))), ['rt.py', 'check'], r'off the 45-degree grid', None)
    broken('a note without content', None, ['look.py', 'note', 'fit_map.png', 'ok'], r'1 refused')
    ok = 0; skip = 0
    def one(t):
        name, d, cmd, want, code = t; c, out = run(d, *cmd); trace = 'Traceback' in out; fine = not trace and re.search(want, out, re.M) is not None and (code is None or (c != 0 if code == 'bad' else c == code)); return name, fine, c, out
    with ThreadPoolExecutor(3) as ex: R = list(ex.map(one, T))
    c, out = run(good, 'flow.py'); R.append(('current and voltage drop', c == 0 and 'copper loss' in out, c, out)); c, out = run(good, 'heat.py'); m = re.findall(r'heat in ([\d.]+) W, out ([\d.]+) W', out); R.append(('temperature, heat in = heat out', c == 0 and bool(m) and all(abs(float(u) - float(v)) < .03 for u, v in m), c, out))
    for w in (['flow', 'full'], ['heat', 'bench']): c, out = run(good, 'overlay.py', *w, 'top'); R.append(('drawn on the real picture: ' + w[0], c == 0 and os.path.exists(os.path.join(good, 'build', 'sim', '%s_%s_top.png' % tuple(w))), c, out))
    for name, fine, c, out in R: ok += fine; print('%-6s %s' % ('ok' if fine else 'FAILED', name)); print('' if fine else '       exit code %s\n       ' % c + '\n       '.join(out.strip().splitlines()[-6:]) + '\n', end='')
    if '-k' in a: print(top)
    else: shutil.rmtree(top, ignore_errors=True)
    print('%d of %d tests passed, %.0f s' % (ok, len(R), time.time() - t0)); return ok != len(R)


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
