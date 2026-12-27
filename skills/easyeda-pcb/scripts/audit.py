"""Checks a finished board from every side with one command. Works on a board made with these tools and on any other EasyEDA Pro board.

  audit.py              read the board from EasyEDA (dump, DRC, Gerber, net list), then run every offline check at the same time
  audit.py --offline    only the offline checks, on the files that are already in build/
Result: build/audit/SUMMARY.md and one text file per check. A board of somebody else: open it in EasyEDA Pro, make an empty folder, `epcb.py init <part of its name>`
there, set "power_nets", "fast_nets", "esd" in pcb.json, then run this. Nothing on the board is changed.
Optional files make more checks possible: sim.json (current, heat), fit.json (mechanical fit). Limits are in pcb.json "rules": never loosen them to get a pass."""
import glob, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pcblib


def run(name, cmd, limit=600):
    t = time.time(); env = {**os.environ, 'PYTHONUTF8': '1', 'OMP_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2'}
    try: p = subprocess.run([sys.executable, os.path.join(HERE, cmd[0]), *cmd[1:]], cwd=pcblib.root(), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=limit, env=env); code, text, out = p.returncode, p.stdout + p.stderr, p.stdout if p.returncode in (0, 1) and p.stdout.strip() else p.stderr
    except subprocess.TimeoutExpired: code, text = 99, 'stopped after %d s' % limit; out = text
    err = [l for l in (p.stderr if code != 99 else text).splitlines() if l.strip() and not l.startswith('note')]; dead = code != 0 and bool(err)      # a message on stderr means: the check itself stopped
    L = err if dead else [l for l in out.splitlines() if l.strip()]; word = 'ok' if not code else 'NO RESULT' if dead else 'look'
    open(pcblib.path('build', 'audit', name + '.txt'), 'w', encoding='utf-8').write(text); print('%-10s %-9s %3.0f s' % (name, word, time.time() - t), flush=True); return name, word, ' '.join(cmd), (L[-1] if L else 'no output')[:200]


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    R = []; here = lambda *p: os.path.exists(os.path.join(pcblib.root(), *p))
    if '--offline' not in a:                                      # EasyEDA handles one request at a time
        for n, c in (('dump', ['dump']), ('drc', ['drc']), ('gerber', ['gerber']), ('netlist', ['netlist'])): R.append(run(n, ['epcb.py', *c], 900))
        if R[0][1] != 'ok': sys.exit('could not read the board: see build/audit/dump.txt')
        R.append(run('labels', ['labels.py', 'check']))
    import copper; copper.Copper()                                # once, the other checks then read it from the cache
    J = [('gerber_net', ['gerber_check.py', '.']), ('copper', ['copper.py']), ('facts', ['board_check.py']), ('neck', ['rt.py', 'neck'] + ([] if here('routes', 'ORDER') else ['--board'])), ('emc', ['emc_check.py', '--all']), ('dfm', ['dfm.py']), ('pictures', ['look.py'])]
    if here('routes', 'ORDER'): J.append(('routes', ['rt.py', 'check']))
    if here('build', 'netlist.json'): J += [('stock', ['parts.py', 'bom']), ('circuit', ['sch_review.py'])]
    sim = json.load(open(os.path.join(pcblib.root(), 'sim.json'), encoding='utf-8')) if here('sim.json') else {}
    if sim.get('flow'): J.append(('current', ['flow.py']))
    if sim.get('time') or sim.get('charge'): J.append(('time', ['transient.py']))
    fits = sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(pcblib.root(), 'fit*.json')))      # one file per side of the board
    if here('build', '3d', 'board.step') or here('build', '3d', 'board.npz'): J += [(c, ['fit3d.py', '-c', c + '.json']) for c in fits]
    with ThreadPoolExecutor(3) as ex: R += list(ex.map(lambda j: run(*j), J))
    if sim.get('heat'): R.append(run('heat', ['heat.py']))            # uses the copper losses of `current`
    S = ['# Audit of %s, %s' % (pcblib.config().get('name'), time.strftime('%Y-%m-%d %H:%M')), '', '| check | result | last line | details |', '|---|---|---|---|'] + ['| %s | %s | %s | build/audit/%s.txt |' % (n, 'ok' if c == 'ok' else '**%s**' % c, t.replace('|', '/'), n) for n, c, _, t in R]; extra = [l.strip() for q in ('emc', 'facts', 'fit') if here('build', 'audit', q + '.txt') for l in open(os.path.join(pcblib.root(), 'build', 'audit', q + '.txt'), encoding='utf-8') if 'not checked' in l.lower() or 'GUESSED' in l]; todo = [k for k, f in (('current and heat: sim.json is missing', 'sim.json'), ('mechanical fit: fit.json is missing', fits[0] + '.json' if fits else 'fit.json')) if not here(f)]
    pics = [os.path.join('build', *q) for q in [('3d', c + s) for c in fits for s in ('_parts.png', '_map.png')] if here('build', *q)] + ['`overlay.py %s` for the picture of %s "%s"' % (k + ' ' + n, {'heat': 'the temperature', 'flow': 'the current'}[k], n) for k, d in (('heat', (sim.get('heat') or {}).get('cases', {})), ('flow', sim.get('flow') or {})) for n in d]
    if pics: S += ['', 'Open these pictures and decide from them, not from the table alone: ' + '; '.join(pics) + '.']
    S += ['', 'Not checked: ' + ('; '.join(todo + extra) or 'nothing was left out') + '. A script cannot judge the circuit itself, the placement or the look of the copper: read the net list against the datasheets, look at real pictures of every area on every layer (`epcb.py shot`), then let a review team argue about it (references/review-team.md).', '', '"look" means: open the text file and judge every line. It is a finding only after you have seen the place in a picture. "NO RESULT" means: the check itself stopped, so nothing is known about this point until it runs.']; f = pcblib.path('build', 'audit', 'SUMMARY.md'); open(f, 'w', encoding='utf-8').write('\n'.join(S) + '\n'); print('\n'.join(S))
    seen = lambda n: hashlib.sha1(re.sub(r'\d+(\.\d+)? s\b', '', (lambda t: t.strip().splitlines()[-1] if n == 'stock' and t.strip() else t)(open(pcblib.path('build', 'audit', n + '.txt'), encoding='utf-8').read())).encode()).hexdigest()[:10]      # the same finding keeps its key, so an answer to it stays valid
    json.dump({'checks': [{'name': n, 'word': c, 'last': t, 'key': seen(n)} for n, c, _, t in R]}, open(pcblib.path('build', 'audit', 'result.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False); return sum(c != 'ok' for _, c, *_ in R)


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
