"""A team of reviewers that checks the board and attacks each other's findings, over as many rounds as it takes. This script organises it: who gets which task,
who really looked at the pictures, which finding is still open, whether the next round is needed. The reviewers are agents you start (or you in several roles).

  review.py                    where are we, what comes next
  review.py kinds              the kinds of rounds and the reviewers there are (templates/reviewers.json; a reviewers.json in the project replaces it)
  review.py start KIND [reviewer ...] [--areas name x0 y0 x1 y1 ...]
                               new round: folder with pictures, files, BRIEF.md and one task_<reviewer>.md for each. Then start all reviewers at once
  review.py fight              all reports are there: refuses reports without looked-at pictures, puts all findings in one list and gives every reviewer the
                               findings of the others to attack: fight_<reviewer>.md
  review.py decide             counts the votes and writes DECISIONS.md, one line per finding. You recalculate, decide and repair, the majority does not decide
  review.py close              checks that nothing was forgotten, adds the round to docs/review.md and says whether another round is needed
How much is enough: "review" in pcb.json = "small" (one round over the whole board, more if it found something) or "product" (whole + attack + blind: batteries, power, sale).
The end is reached when the kinds of the level were held, the last round found nothing important any more and the board has not changed since."""
import glob, hashlib, json, os, re, subprocess, sys, time
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look, pcblib
TEAM = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates', 'reviewers.json'); SEV = ('BLOCKER', 'MAJOR', 'MINOR')
base = lambda: os.path.join(pcblib.root(), 'build', 'review'); fw = lambda p: p.replace(os.sep, '/')


PLACE = re.compile(r'\(\s*-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?\s*\)')
WALK = '''Then the part that matters most, under the heading `## Layout walk`: at least %d places of the physical board, the ones that matter most for your question, each judged on its close-up picture (close/, img/) and on the numbers in measured.txt. Good places too, with the reason. A script counts the rows; no "|" inside a cell.

## Layout walk
| place | copper: loop, width, vias, detours | return path, EMI, EMC | current, voltage, heat | position: neighbours, height, plug, hand | verdict |
|---|---|---|---|---|---|
| U1 (12.3, 4.5) top | ... | ... | ... | ... | good or bad because ... |

'''


def team():
    own = os.path.join(pcblib.root(), 'reviewers.json'); T = json.load(open(TEAM, encoding='utf-8'))
    if os.path.exists(own): O = json.load(open(own, encoding='utf-8')); [T[k].update(O.get(k, {})) for k in T]
    return T


def rounds():
    R = [json.load(open(f, encoding='utf-8')) for f in glob.glob(os.path.join(base(), 'r*', 'round.json'))]; return sorted(R, key=lambda r: r['n'])


def save(r): json.dump(r, open(os.path.join(base(), 'r%d' % r['n'], 'round.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
def folder(r): return os.path.join(base(), 'r%d' % r['n'])
def read(*p): p = os.path.join(*p); return open(p, encoding='utf-8', errors='replace').read() if os.path.exists(p) else ''
def cells(l): return [c.strip().replace('**', '') for c in l.strip().strip('|').split('|')]
def prefix(name): return re.sub(r'[^A-Z]', '', name.upper())[:8]


def findings(r, kind=''):
    """[(id, who, severity, topic, place, finding, fix)] from the tables of all reports"""
    out = []; seen = set()
    for w in r['team']:
        for l in read(folder(r), kind + w + '.md').splitlines():
            c = cells(l)
            if l.strip().startswith('|') and len(c) >= 6 and re.match(r'[A-Z]+-\d+$', c[0]) and c[1].upper() in SEV:
                i = c[0] if c[0] not in seen else '%s-%s' % (prefix(w), c[0]); seen.add(i); out.append((i, w, c[1].upper(), *c[2:5], ' / '.join(c[5:])))
    return out


def votes(r):
    V = {}
    for w in r['team']:
        for l in read(folder(r), 'fight_%s_answer.md' % w).splitlines():
            c = cells(l)
            if l.strip().startswith('|') and len(c) >= 3 and c[1].upper() in ('AGREE', 'CHANGE', 'REJECT'): V.setdefault(c[0], []).append((w, c[1].upper(), c[2]))
    return V


def blind_spots(r):
    """{reviewer: what is wrong with the list of pictures}"""
    d = folder(r); P = sorted(os.path.basename(f) for q in ('img', 'close', 'sim', 'fit') for f in glob.glob(os.path.join(d, q, '*.png'))); out = {}
    for w in r['team']:
        t = read(d, 'w_' + w, 'looked.md'); L = {}
        for p in P:
            l = next((l for l in t.splitlines() if p in l), None)
            if l: L[p] = re.sub(r'\W+', ' ', l.replace(p, '')).strip()
        thin = [p for p, l in L.items() if len(l.split()) < 6]; copy = [l for l, n in Counter(L.values()).items() if n > 1 and l]; miss = [p for p in P if p not in L]
        walk = [l for l in read(d, w + '.md').partition('## Layout walk')[2].partition('\n## ')[0].splitlines() if l.strip().startswith('|') and PLACE.search(l) and len(l.split()) > 14]; want = r.get('walk', 0)
        if not t: out[w] = 'no w_%s/looked.md' % w
        elif r['pictures'] == 'all' and miss: out[w] = '%d of %d pictures not opened: %s' % (len(miss), len(P), ', '.join(miss[:6]))
        elif len(walk) < want: out[w] = 'the layout walk has %d places with coordinates and a verdict, %d are asked for: the physical board is the subject, not the net list' % (len(walk), want)
        elif not L and P: out[w] = 'no picture named in looked.md'
        elif thin or copy: out[w] = 'says nothing about: %s' % ', '.join((thin or [p for p, l in L.items() if l in copy])[:6])
    return out


def decisions(r):
    D = {}
    for l in read(folder(r), 'DECISIONS.md').splitlines():
        c = cells(l)
        if l.strip().startswith('|') and len(c) >= 8 and re.match(r'[A-Z]+(-[A-Z]+)?-\d+$', c[0]): D[c[0]] = dict(zip(('id', 'who', 'severity', 'finding', 'votes', 'decision', 'reason', 'done'), c))
    return D


def undecided(r):
    out = []; D = decisions(r)
    for i, d in D.items():
        w = d['decision'].upper()
        same = re.match(r'SAME (\S+)$', w)
        if same:
            if same.group(1) == i or same.group(1) not in D or D[same.group(1)]['decision'].upper().startswith('SAME'): out.append('%s: "SAME" must name another finding that has its own decision' % i)
        elif w not in ('ACCEPTED', 'REJECTED', 'LATER', 'OWNER'): out.append('%s: no decision (ACCEPTED, REJECTED, LATER, OWNER, or SAME <ID> for a double)' % i)
        elif len(d['reason'].split()) < 5: out.append('%s: the reason is missing' % i)
        elif w == 'ACCEPTED' and len(d['done'].split()) < 3: out.append('%s: accepted, but not said what was changed and how it was checked' % i)
        elif w == 'LATER' and d['severity'] == 'BLOCKER': out.append('%s: a BLOCKER cannot wait' % i)
    return out


def important(r): return [i for i, d in decisions(r).items() if d['decision'].upper() == 'ACCEPTED' and d['severity'] in SEV[:2]]


def need(part='all'):
    """what is still missing before the review is finished, first line = next step. 'main' = the big rounds, 'final' = the last look at changes, labels, documents and order files"""
    R = rounds(); L = team()['level'].get(pcblib.config().get('review', 'small'), ['whole'])
    if R and not R[-1].get('closed') and (part == 'all' or (R[-1]['kind'] == 'final') == (part == 'final')):
        r = R[-1]; d = folder(r); n = 'r%d (%s)' % (r['n'], r['kind']); b = [l for l in read(d, 'BRIEF.md').splitlines() if '<<' in l]
        if b: return ['%s: fill in %d lines marked << >> in %s/BRIEF.md' % (n, len(b), fw(d))]
        miss = [w for w in r['team'] if not read(d, w + '.md')]
        if miss: return ['%s: start the reviewers, all at once: %s' % (n, ', '.join('%s/task_%s.md' % (fw(d), w) for w in miss))]
        if r['fight'] and not any(os.path.exists(os.path.join(d, 'fight_%s.md' % w)) for w in r['team']) and not decisions(r): return ['%s: all reports are in: `review.py fight`' % n]
        miss = [w for w in r['team'] if os.path.exists(os.path.join(d, 'fight_%s.md' % w)) and not read(d, 'fight_%s_answer.md' % w)]
        if miss: return ['%s: let the same reviewers answer: %s' % (n, ', '.join('%s/fight_%s.md' % (fw(d), w) for w in miss))]
        if not os.path.exists(os.path.join(d, 'DECISIONS.md')): return ['%s: `review.py decide`' % n]
        u = undecided(r); return ['%s: %s' % (n, q) for q in u] or ['%s: `review.py close`' % n]
    if part == 'final' and not R: return ['first the big rounds']
    held = {r['kind'] for r in R}; todo = [k for k in L if k not in held and not (k == 'whole' and 'blocks' in held and False)]
    if not R and len(pcblib.Board().d['comp']) > 150 and 'blocks' not in held: return ['no review yet: `review.py start blocks` (large board), then ' + ', '.join(todo)]
    if part == 'main' and not todo and (not R or R[-1].get('closed') or R[-1]['kind'] == 'final') or R and not R[-1].get('closed'): return [] if part != 'final' else ['round r%d (%s) is open' % (R[-1]['n'], R[-1]['kind'])]
    if todo: return ['`review.py start %s`: %s' % (todo[0], team()['kinds'][todo[0]]['what'])] + ['then ' + k for k in todo[1:]]
    now = look.state(pcblib.Board())
    if important(R[-1]) or R[-1]['closed_state'] != now: return ['%s: finish silkscreen and documents (`auto.py go`), then `review.py start final`' % ('the last round led to important changes' if important(R[-1]) else 'the board has changed since the last round')]
    return []


def layers(d):
    """{file: fingerprint} of the Gerber and drill files without comments and dates: shows also a moved label, which no list of parts and tracks contains"""
    return {n: hashlib.sha1(b'\n'.join(l.strip() for l in open(os.path.join(d, n), 'rb') if not l.startswith((b'G04', b';')))).hexdigest()[:10] for n in sorted(os.listdir(d)) if re.search(r'\.(G\w\w?|DRL)$', n, re.I) and 'Drawing' not in n} if os.path.isdir(d) else {}


def start(a):
    import auto, contextlib, layout, review_pack
    T = team(); k = a[0]; areas = a[a.index('--areas') + 1:] if '--areas' in a else []; who = (a[1:a.index('--areas')] if '--areas' in a else a[1:]) or T['kinds'].get(k, {}).get('team')
    if k not in T['kinds']: sys.exit('unknown kind %s: %s' % (k, ', '.join(T['kinds'])))
    bad = [w for w in who if w not in T['roles']]; R = rounds()
    if bad: sys.exit('unknown reviewer %s. There are: %s. Your own ones go into reviewers.json of the project' % (bad, ', '.join(T['roles'])))
    if R and not R[-1].get('closed'): sys.exit('round r%d is not closed: %s' % (R[-1]['n'], need()[0]))
    K = T['kinds'][k]; n = max([r['n'] for r in R] + [int(m.group(1)) for m in (re.match(r'r(\d+)$', os.path.basename(f)) for f in glob.glob(os.path.join(base(), 'r*'))) if m] or [0]) + 1; old = read(folder(R[-1]), 'BRIEF.md').splitlines() if R else []
    r = {'n': n, 'kind': k, 'team': who, 'fight': K['fight'] and len(who) > 1, 'pictures': K['pictures'], 'blind': bool(K.get('blind')), 'walk': min(8, len(layout.parts(pcblib.Board()))) if K['pictures'] == 'all' else 0, 'state': look.state(pcblib.Board()), 'started': time.strftime('%Y-%m-%d %H:%M'), 'files': auto.filestate(pcblib.root())}
    if subprocess.run([sys.executable, os.path.join(HERE, 'epcb.py'), 'gerber'], cwd=pcblib.root(), stdout=subprocess.DEVNULL).returncode: print('note: no new Gerbers (EasyEDA closed?), the pack has the old ones: labels may be out of date')
    d = review_pack.pack('r%d' % n, areas); r['layers'] = layers(os.path.join(d, 'gerber'))
    if not r['blind'] and os.path.exists(pcblib.path('docs', 'review.md')): import shutil; shutil.copy(pcblib.path('docs', 'review.md'), os.path.join(d, 'docs'))      # the blind ones must not know what others decided
    if subprocess.run([sys.executable, os.path.join(HERE, 'fab.py'), 'all'], cwd=pcblib.root(), stdout=subprocess.DEVNULL).returncode: print('note: `fab.py all` reported a fault, look at it')
    if os.path.isdir(pcblib.path('build', 'fab')): import shutil; shutil.copytree(pcblib.path('build', 'fab'), os.path.join(d, 'order'), dirs_exist_ok=True)      # BOM, positions, assembly drawing
    rule = K['what'][0].upper() + K['what'][1:] + '. '
    if r['blind']: rule += '**You are blind on purpose:** do not open docs/review.md, docs/accepted.md, HANDOFF.md or any other folder under build/review. First write your own suspicions into w_<you>/notes.md, only then read the documents and drop what is a documented limit.'
    elif R: rule += 'Earlier rounds are summed up in docs/review.md: do not repeat what is decided there without NEW evidence. That earlier teams found nothing is a claim to break, not a proof.'
    if R:
        with open(os.path.join(d, 'changes.txt'), 'w', encoding='utf-8') as f, contextlib.redirect_stdout(f): print('since round r%d (%s)' % (R[-1]['n'], R[-1].get('closed', ''))); auto.compare(os.path.join(folder(R[-1]), 'netlist.json'), pcblib.path('build', 'netlist.json'), os.path.join(folder(R[-1]), 'board.json'), pcblib.path('build', 'board.json'), R[-1].get('files'), r['files'])
        with open(os.path.join(d, 'changes.txt'), 'a', encoding='utf-8') as f:
            q = R[-1].get('layers') or {}; f.write('Factory files that differ from the last round: %s\n' % (', '.join(k for k in sorted(set(q) | set(r['layers'])) if q.get(k) != r['layers'].get(k)) or 'none') if q else 'Factory files of the last round: not recorded\n')
    B = read(d, 'BRIEF.md').replace('@KIND@', rule).splitlines(); took = 0
    for i, l in enumerate(B):                                                       # what you have written into the last brief is still true most of the time
        if '<<' in l:
            p = l.split('<<')[0]; o = next((q for q in old if p.strip() and q.startswith(p) and '<<' not in q), None)
            if o: B[i] = o; took += 1
    open(os.path.join(d, 'BRIEF.md'), 'w', encoding='utf-8').write('\n'.join(B) + '\n')
    for w in who:
        os.makedirs(os.path.join(d, 'w_' + w), exist_ok=True); q = T['roles'][w]
        open(os.path.join(d, 'task_%s.md' % w), 'w', encoding='utf-8').write('''# Task of reviewer "%s", round r%d
You are: %s.
Read %s/BRIEF.md first and keep all its rules. Your private folder is %s/w_%s, your report %s/%s.md.

**Your question:** %s

1. Open the pictures in img/, close/, sim/ and fit/ yourself%s. One line for each into w_%s/looked.md: `file name: what you see there and what follows from it`. It is checked by a script: a missing file, an empty phrase or the same sentence twice sends your report back.
2. Check, calculate, read the datasheets. Read coordinates from the files, never estimate them from a picture.
3. Write the report, under 900 words. All findings go into ONE table of exactly this form, no "|" inside a cell. A finding you would not defend against an expert does not belong there. No findings is a valid result.

| ID | severity | topic | place | finding with evidence | fix and its side effects |
|---|---|---|---|---|---|
| %s-1 | BLOCKER, MAJOR or MINOR | power | U1.3 (12.3, 4.5) L1 | what is wrong, number, picture or datasheet page | exact change, checked how |

%sThen: two lines about the schematic at most, unless your question is about it; your single worst worry; what you could not check. Return the same text as your answer.
''' % (w, n, q['who'], fw(d), fw(d), w, fw(d), w, q['task'], ' (all of them)' if r['pictures'] == 'all' else ' (at least all that belong to your question)', w, prefix(w), WALK % r['walk'] if r['walk'] else ''))
    save(r); print('round r%d, %s: %d reviewers. %s' % (n, k, len(who), 'Lines taken over from the last brief: %d, read them again.' % took if took else '')); return status()


def fight():
    r = rounds()[-1] if rounds() else sys.exit('no round: `review.py start whole`'); d = folder(r); miss = [w for w in r['team'] if not read(d, w + '.md')]; bs = blind_spots(r)
    if r.get('closed'): sys.exit('round r%d is closed' % r['n'])
    if miss: sys.exit('reports missing: %s' % ', '.join(miss))
    if bs: sys.exit('send these reports back, the pictures were not really looked at:\n' + '\n'.join('  %s: %s' % q for q in bs.items()))
    F = findings(r)
    if F and all(re.search('schem|circuit|part', f[3], re.I) for f in F): print('NOTE: not one finding about copper, return path, heat, current or position. Is the layout really that good, or did everybody read the net list? Look at the close-ups yourself.')
    if not F: print('%d reports, not a single finding in their tables. Read the reports: is it really so, or did they not keep to the form?' % len(r['team'])); return decide()
    if not r['fight']: print('a round without a debate'); return decide()
    row = lambda f: '| %s | %s | %s | %s | %s | %s |' % (f[0], *f[2:]); hard = [f for f in F if f[2] != 'MINOR'] or F
    for k, w in enumerate(r['team']):
        O = [f for f in F if f[1] != w]; mine = [f for f in F if f[1] == w]; H = [f for f in hard if f[1] != w]; n = len(r['team']) - 1; target = [f[0] for i, f in enumerate(H) if i % n == k % n] or [f[0] for f in H[:1]]; others = [q for q in r['team'] if q != w]
        open(os.path.join(d, 'fight_%s.md' % w), 'w', encoding='utf-8').write('''# The fight, round r%d: reviewer "%s"
All rules of BRIEF.md stay. Now read the reports of the others: %s. These are their findings:

| ID | severity | topic | place | finding | fix |
|---|---|---|---|---|---|
%s

1. Answer **each** of them. AGREE, CHANGE (right, but another fix, severity or number) or REJECT, always with YOUR OWN evidence: a number you calculated, a line of a datasheet, a picture you opened for this question. "I agree with X" does not count.
2. Your special targets: **%s**. Do your honest best to prove these wrong: wrong place? datasheet of a similar part? limits that cannot come together? already covered? does the fix make something else worse, is there room for it?
3. Your own findings (%s) are under attack by the others right now. Withdraw what you can no longer defend, sharpen the rest.
4. Take two things that others called good, outside your own trade, and try to break them. What you find is a new finding: same table as in your first report, numbers %s-%d and up.

Write %s/fight_%s_answer.md, under 700 words, and return the same text. The votes in exactly this form, no "|" inside a cell:

| ID | vote | evidence |
|---|---|---|
| %s | AGREE, CHANGE or REJECT | ... |

End with a ranked list of all findings, yours included: MUST DO / WORTH IT / DO NOT.
''' % (r['n'], w, ', '.join(q + '.md' for q in others), '\n'.join(map(row, O)) or '| (none) | | | | | |', ', '.join(target) or 'none', ', '.join(f[0] for f in mine) or 'none', prefix(w), len(mine) + 1, fw(d), w, O[0][0] if O else 'X-1'))
    print('%d findings: %s. Merge doubles and recalculate the numbers that decide something before you go on.' % (len(F), ', '.join('%d %s' % (n, s) for s, n in sorted(Counter(f[2] for f in F).items())))); return status()


def decide():
    r = rounds()[-1] if rounds() else sys.exit('no round'); d = folder(r); f = os.path.join(d, 'DECISIONS.md')
    if r.get('closed'): sys.exit('round r%d is closed' % r['n'])
    miss = [w for w in r['team'] if os.path.exists(os.path.join(d, 'fight_%s.md' % w)) and not read(d, 'fight_%s_answer.md' % w)]
    if miss: sys.exit('answers missing: ' + ', '.join(miss))
    if decisions(r): sys.exit('%s has decisions already, go on there' % fw(f))
    F = findings(r); have = {q[0] for q in F}; new = [q for q in findings(r, 'fight_') if False]
    for w in r['team']:                                                              # findings that came up during the fight
        for l in read(d, 'fight_%s_answer.md' % w).splitlines():
            c = cells(l)
            if l.strip().startswith('|') and len(c) >= 6 and re.match(r'[A-Z]+-\d+$', c[0]) and c[1].upper() in SEV and c[0] not in have: have.add(c[0]); new.append((c[0], w, c[1].upper(), *c[2:5], ' / '.join(c[5:])))
    V = votes(r); L = ['# Decisions of round r%d (%s), %s, %s' % (r['n'], r['kind'], pcblib.config().get('name'), time.strftime('%Y-%m-%d')), '', 'You decide, not the majority: one against four is right when the one has the datasheet page. Recalculate each number and open the picture of each place yourself.', 'Decision: ACCEPTED, REJECTED, LATER, OWNER (only the owner can decide), or SAME <ID> when another line says the same (no reason needed there). Reason: one sentence. Done: what was changed and how it was checked. Everything is calculated, not measured, unless a line says so.', '', '| ID | who | severity | finding and fix | votes | decision | reason | done |', '|---|---|---|---|---|---|---|---|']
    for q in sorted(F + new, key=lambda q: SEV.index(q[2])): v = V.get(q[0], []); L.append('| %s | %s | %s | %s: %s -> %s | %s |  |  |  |' % (q[0], q[1], q[2], q[4], q[5], q[6], '; '.join('%s %s: %s' % (w, k, e) for w, k, e in v) or ('nobody answered' if r['fight'] else '-')))
    lone = [q[0] for q in F if r['fight'] and not V.get(q[0])]
    L += ['', 'Mistakes the lead made or caught:', '', 'Open points only a lab or a built board can answer:', '']; open(f, 'w', encoding='utf-8').write('\n'.join(L)); print('%s: %d findings, %d new from the fight%s' % (fw(f), len(F) + len(new), len(new), '; nobody voted on ' + ', '.join(lone) if lone else '')); return status()


def close():
    r = rounds()[-1] if rounds() else sys.exit('no round'); u = undecided(r) if os.path.exists(os.path.join(folder(r), 'DECISIONS.md')) else ['`review.py decide` first']
    if r.get('closed'): sys.exit('round r%d is closed already' % r['n'])
    if u: sys.exit('not finished:\n  ' + '\n  '.join(u))
    D = decisions(r); r['closed'] = time.strftime('%Y-%m-%d %H:%M'); r['closed_state'] = look.state(pcblib.Board()); f = pcblib.path('docs', 'review.md'); C = Counter(d['decision'].upper() for d in D.values()); new = not os.path.exists(f)
    if important(r) and r['closed_state'] == r['state']: print('note: important findings were accepted, but parts and copper are the same as before. Right only if the repair was in values, documents or firmware rules.')
    with open(f, 'a', encoding='utf-8', newline='\n') as o:
        if new: o.write('# Review rounds\n\nWritten by `review.py close`. The full reports are in build/review/.\n')
        o.write('\n## r%d: %s, %s\n\nReviewers: %s. %d findings: %s.\n\n| ID | severity | finding | decision | reason | done |\n|---|---|---|---|---|---|\n' % (r['n'], r['kind'], r['closed'], ', '.join(r['team']), len(D), ', '.join('%d %s' % (n, k.lower()) for k, n in C.items()) or 'none')); [o.write('| %s | %s | %s | %s | %s | %s |\n' % (d['id'], d['severity'], d['finding'], d['decision'], d['reason'], d['done'])) for d in D.values()]
    save(r); print('round r%d closed: %s' % (r['n'], ', '.join('%d %s' % (n, k.lower()) for k, n in C.items()) or 'no findings')); return status()


def status():
    for r in rounds(): D = decisions(r); print('r%-2d %-7s %s  %s  %d findings%s' % (r['n'], r['kind'], r.get('closed') or 'open since ' + r['started'], ', '.join(r['team']), len(D) or len(findings(r)), ', %d important ones accepted' % len(important(r)) if important(r) else ''))
    m = need(); print('next: ' + '\n      '.join(m[:12]) if m else 'the review is finished for the present board: the last round found nothing important any more'); return 3 if m else 0


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    c = a[0] if a else 'status'
    if c == 'kinds':
        T = team(); [print('%-7s %s\n        when: %s\n        reviewers: %s%s' % (k, v['what'], v['when'], ', '.join(v['team']), ' (more: %s)' % ', '.join(v['more']) if v.get('more') else '')) for k, v in T['kinds'].items()]; return print('\n'.join('%-13s %s' % (k, v['who']) for k, v in T['roles'].items()))
    if c == 'start' and len(a) > 1: return start(a[1:])
    if c in ('status', 'fight', 'decide', 'close'): return {'status': status, 'fight': fight, 'decide': decide, 'close': close}[c]()
    sys.exit(__doc__)


if __name__ == '__main__': sys.exit(main(sys.argv[1:]) or 0)
