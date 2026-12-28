"""Where does the current really come back? Solves the way there AND back of a current loop on the real copper (or on a draft that is not in EasyEDA yet): inductance, loop area,
voltage spike, distance between the two ways, missing ground vias, detours round slots. The solver is "Return Path" (PEEC), https://github.com/d4sync/return_current_sim, run without a browser.

  return_path.py                     all loops of loops.json on the exported Gerber files (after `epcb.py gerber`)
  return_path.py NAME ...            only loops whose name begins like this
  return_path.py draft FILE.json     the same on a draft: {"w","h","layers","plane","items":[...], "loops":[...]}; see draft() in js/return_path.ts and files.md
  return_path.py seen NAME "text"    what you saw on the picture and what follows from it, kept in loops.json
  return_path.py doc                 docs/return-path.md with every picture, its numbers and what was seen: the record for the owner
  return_path.py where               which simulator is used

loops.json: {"gnd": ["GND"], "loops": [{"name": "buck in", "tr": 5e-9, "f0": 5e5, "amps": 3, "from": ["U4.@VIN", "U4.@GND"], "sink": true,
             "through": [["C10", "VIN", "GND", {"C": 1e-7, "ESR": 0.015, "ESL": 5e-10}]], "max_nH": 1.5, "max_mm2": 6}, …]}
  from: the pads where the current changes (a pad "U4.7", or "U4.@NET" = all pads of U4 on that net); "sink": true when the part draws the current in at the first one (chip input, switch).
  through: the parts that close the loop: capacitor {"C","ESR","ESL"}, resistor or load {"R"}, anything else as short {"R": 0.001}. The view frequency is that of the edge, 1/(pi tr), at most 300 MHz.
  "f": 0 = direct current: resistance and voltage drop of the way there and back at "amps", and the narrowest place. The loop is then closed by the load, {"R": 1}, not by a capacitor. "max_mV": limit of the drop.
Results: build/return/<loop>.png (orange = there, blue = back) and build/return/loops.json. Calculated, quasi-static, without cables and case: good for comparing two layouts, no EMC proof."""
import json, math, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
HERE = os.path.dirname(os.path.abspath(__file__))


def simulator():
    """folder of the simulator: RETURN_SIM, pcb.json "return_sim", or the usual places"""
    c = [os.environ.get('RETURN_SIM')]
    try: c.append(pcblib.config().get('return_sim'))
    except SystemExit: pass
    h = os.path.expanduser('~'); c += [os.path.join(h, d, 'return_current_sim') for d in ('Downloads', '', 'Documents', 'src')]
    for d in c:
        if d and os.path.exists(os.path.join(d, 'src', 'solver', 'simulate.ts')) and os.path.exists(os.path.join(d, 'node_modules')): return d.replace('\\', '/')
    sys.exit('simulator not found. Once: git clone https://github.com/d4sync/return_current_sim.git, `npm install` in it, then set RETURN_SIM or "return_sim" in pcb.json to its folder')


def bundle():
    """one plain JavaScript file from the solver; made again when the simulator or our entry file is newer. Nothing is written into the simulator's folder."""
    s = simulator(); src = os.path.join(HERE, 'js', 'return_path.ts'); d = pcblib.path('build', 'return', '_tool', 'entry.ts'); o = os.path.join(os.path.dirname(d), 'solver.mjs')
    new = max([os.path.getmtime(src)] + [os.path.getmtime(os.path.join(r, f)) for r, _, F in os.walk(os.path.join(s, 'src')) for f in F])
    if os.path.exists(o) and os.path.getmtime(o) > new and open(d, encoding='utf-8').read().find(s + '/src') > 0: return o
    open(d, 'w', encoding='utf-8').write(open(src, encoding='utf-8').read().replace('@SIM@', s)); exe = os.path.join(s, 'node_modules', 'rolldown', 'bin', 'cli.mjs')
    p = subprocess.run(['node', exe, d, '--file', o, '--format', 'esm', '--platform', 'node'], capture_output=True, text=True, encoding='utf-8', errors='replace', cwd=s)
    if p.returncode or not os.path.exists(o): sys.exit('the solver could not be bundled:\n' + (p.stderr or p.stdout)[-1500:])
    return o


def job(lo):
    """our short way of writing a loop -> the solver's"""
    f = lambda v: v if isinstance(v, list) else [v]; a, b = lo['from']; tr = lo.get('tr', 5e-9); P = [dict(id=f(a)[0].split('.')[0], a=f(a), b=f(b), model='SRC', dir=-1 if lo.get('sink') else 1, params=dict(I=lo.get('amps', 1), F0=lo.get('f0', 5e5), TR=tr, DUTY=.5, LPIN=lo.get('pin_nH', .5) * 1e-9, RPIN=1e-3))]
    for ref, x, y, z in lo['through']:
        pad = lambda n: ['%s.%s' % (ref, n) if re.fullmatch(r'#.*', str(n)) is None and not str(n).startswith('@') and str(n).isdigit() else '%s.@%s' % (ref, str(n).lstrip('@'))]
        P.append(dict(id=ref, a=pad(x), b=pad(y), model='RLC' if 'C' in z else 'RL', params=dict(C=z['C'], ESR=z.get('ESR', .01), ESL=z.get('ESL', 5e-10)) if 'C' in z else dict(R=z.get('R', 1e-3), L=z.get('L', 0))))
    return dict(name=lo['name'], f=lo.get('f', min(3e8, 1 / math.pi / tr)), quality=lo.get('quality', 1 if lo.get('f', 1) else 2), region=lo.get('region', 'auto'), parts=P)


def unique(loops):
    """two loops whose names give the same file name would overwrite each other's job while both are running: number them, in place"""
    seen = {}
    for l in loops:
        k = re.sub(r'\W+', '_', l['name']).lower(); seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1: l['name'] = '%s (%d)' % (l['name'], seen[k])
    return loops


def solve(base, loops, out, jobs=4):
    """every loop in its own process, at most `jobs` at once: a loop needs a few seconds and up to some hundred MB"""
    tool = bundle(); os.makedirs(out, exist_ok=True); unique(loops)
    def one(lo):
        n = re.sub(r'\W+', '_', lo['name']); i, o = os.path.join(out, n + '.job.json'), os.path.join(out, n + '.out.json'); json.dump({**base, 'loops': [job(lo)]}, open(i, 'w', encoding='utf-8'))
        if os.path.exists(o): os.remove(o)
        p = subprocess.run(['node', '--max-old-space-size=3000', tool, i, o], capture_output=True, text=True, encoding='utf-8', errors='replace')
        if not os.path.exists(o): return {'name': lo['name'], 'error': (p.stderr or p.stdout)[-600:]}
        d = json.load(open(o, encoding='utf-8')); return {**d['loops'][0], 'board': {k: d[k] for k in ('warnings', 'nets', 'pads', 'stack')}}
    with ThreadPoolExecutor(min(jobs, max(1, (os.cpu_count() or 2) // 2))) as ex: return list(ex.map(one, loops))


def picture(r, items, f, title=''):
    """items: [(polygon points, colour)] below the current lines"""
    from PIL import Image, ImageDraw, ImageFont
    X = [v for l in r['lines'] for v in l['x']]; Y = [v for l in r['lines'] for v in l['y']]
    if not X: return
    m = max(1.5, .15 * max(max(X) - min(X), max(Y) - min(Y))); x0, x1, y0, y1 = min(X) - m, max(X) + m, min(Y) - m, max(Y) + m; s = min(1400 / (x1 - x0), 1300 / (y1 - y0), 120); W, H = int((x1 - x0) * s), int((y1 - y0) * s) + 46
    im = Image.new('RGB', (max(W, 760), H), (24, 28, 34)); g = ImageDraw.Draw(im, 'RGBA'); P = lambda x, y: ((x - x0) * s, (y - y0) * s + 46)
    for q, c in items: g.polygon([P(*t) for t in q], fill=c)
    for l in sorted(r['lines'], key=lambda l: l['role'][0] if l['role'] else 0, reverse=True):
        p = [P(x, y) for x, y in zip(l['x'], l['y'])]
        for i in range(len(p) - 1): g.line([p[i], p[i + 1]], fill={0: (255, 150, 40, 210), 1: (70, 160, 255, 170), 3: (255, 255, 255, 230)}.get(l['role'][i], (170, 170, 170, 120)), width=2)
    try: F = ImageFont.truetype('arial.ttf', 17)
    except OSError: F = ImageFont.load_default()
    for i, q in enumerate([q for q in r['findings'] if q.get('x') is not None][:6]): c = P(q['x'], q['y']); g.ellipse([c[0] - 11, c[1] - 11, c[0] + 11, c[1] + 11], outline=(255, 70, 70, 255), width=3); g.text((c[0] + 13, c[1] - 9), str(i + 1), fill=(255, 120, 120, 255), font=F)
    g.text((8, 4), title or r['name'], fill=(255, 255, 255, 255), font=F); g.text((8, 24), 'orange = there, blue = back, white = through a part;  ' + ('DC %.2f mOhm there and back' % (r['R'] * 1e3) if r['f'] == 0 else 'L %.2f nH (possible %.2f)  loop %.1f mm2' % (r['L'] * 1e9, r['Lideal'] * 1e9, r['area'])), fill=(200, 210, 220, 255), font=F); im.save(f)


def report(R, loops, out, items, mark=None):
    bad = 0; W = {l['name']: l for l in loops}; print('%-22s %7s %8s %7s %8s %8s %7s' % ('loop', 'L nH', 'possible', 'mm2', 'there', 'back mm', 'spike V'))
    for r in R:
        w = W[r['name']]
        if 'error' in r: bad += 1; print('%-22s NOT CALCULATED: %s' % (r['name'], r['error'])); continue
        dc = r['f'] == 0; mv = r['R'] * w.get('amps', 1) * 1e3; over = [t for t, v, m in (('L', r['L'] * 1e9, w.get('max_nH')), ('area', r['area'], w.get('max_mm2')), ('drop', mv, w.get('max_mV'))) if m and v > m and (dc == (t == 'drop'))] + ['solution not exact (%.0f %%)' % (r['residual'] * 100)] * (r['residual'] > .02); bad += bool(over)
        if dc: print('%-22s DC: %.2f mOhm there and back, %.0f mV at %g A, %.2f W in the copper %s' % (r['name'][:22], r['R'] * 1e3, mv, w.get('amps', 1), r['R'] * w.get('amps', 1) ** 2, 'TOO LARGE: drop' if over else ''))
        else: print('%-22s %7.2f %8.2f %7.1f %8.1f %8.1f %7.2f %s' % (r['name'][:22], r['L'] * 1e9, r['Lideal'] * 1e9, r['area'], r['lenFwd'], r['lenRet'], r['spike'], 'TOO LARGE: ' + ', '.join(over) if over else ''))
        k = 0
        for q in r['findings']:
            at = '' if q.get('x') is None else ' at %.1f,%.1f L%d' % (q['x'], q['y'], q.get('layer', 0) + 1); k += q.get('x') is not None
            if q['sev'] != 'info': print('      %s%s%s' % ('(%d) ' % k if at else '', q['title'], at))
        f = os.path.join(out, re.sub(r'\W+', '_', r['name']) + '.png'); picture(r, items, f); print('      ', f)
    q = os.path.join(out, 'loops.json'); new = [{**{k: v for k, v in r.items() if k != 'lines'}, 'mark': mark} for r in R]; was = json.load(open(q, encoding='utf-8')) if mark and os.path.exists(q) else []
    json.dump([r for r in was if r.get('mark') == mark and r['name'] not in W] + new, open(q, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); return bad          # other loops of the same Gerber files stay


def record(a, out):
    """number and eye side by side: a loop without a sentence about its picture is shown as not looked at; a sentence about older numbers as out of date"""
    import shutil
    f = pcblib.path('loops.json'); c = json.load(open(f, encoding='utf-8')); q = os.path.join(out, 'loops.json'); R = {r['name']: r for r in json.load(open(q, encoding='utf-8'))} if os.path.exists(q) else {}
    if a[0] == 'seen':
        l = [l for l in c['loops'] if l['name'] == a[1]]
        if not l or a[1] not in R or 'error' in R[a[1]]: sys.exit('no calculated loop "%s"' % a[1])
        l[0]['seen'] = [' '.join(a[2:]), round(R[a[1]]['L'] * 1e9, 2)]; json.dump(c, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); return print('noted')
    d = pcblib.path('docs', 'return-path', 'x')[:-2]; os.makedirs(d, exist_ok=True); T = ['# Current loops: the way there and back', '', 'Orange = there, blue = back, white = through a part, red circle = place the solver complains about. Calculated on the exported copper (quasi-static PEEC, github.com/d4sync/return_current_sim), not measured.', '']; todo = 0
    for l in c['loops']:
        r = R.get(l['name']); T += ['## ' + l['name'], '']
        if not r or 'error' in r: T += ['NOT CALCULATED: ' + (r or {}).get('error', 'run return_path.py'), '']; todo += 1; continue
        n = re.sub(r'\W+', '_', l['name']) + '.png'; shutil.copy(os.path.join(out, n), os.path.join(d, n)); L = r['L'] * 1e9; s = l.get('seen'); old = s and abs(s[1] - L) > .05 * max(L, .2); todo += not s or bool(old)
        T += ['![%s](return-path/%s)' % (l['name'], n), ''] + (['- Direct current: %.2f mOhm there and back, %.0f mV at %g A, limit %s mV' % (r['R'] * 1e3, r['R'] * l.get('amps', 1) * 1e3, l.get('amps', 1), l.get('max_mV', 'none set'))] if r['f'] == 0 else ['- Inductance %.2f nH (possible %.2f), limit %s' % (L, r['Lideal'] * 1e9, l.get('max_nH', 'none set')), '- Loop area %.1f mm2, limit %s' % (r['area'], l.get('max_mm2', 'none set')), '- Way there %.1f mm, way back %.1f mm, spike %.2f V at %g A in %g ns' % (r['lenFwd'], r['lenRet'], r['spike'], l.get('amps', 1), l.get('tr', 5e-9) * 1e9)])
        T += ['- Solver: ' + q['title'] + ('' if q.get('x') is None else ' (%.1f, %.1f)' % (q['x'], q['y'])) for q in r['findings'] if q['sev'] != 'info'] + ['- **Seen:** ' + ('NOT LOOKED AT YET' if not s else s[0] + (' (OUT OF DATE: written at %.2f nH)' % s[1] if old else '')), '']
    p = pcblib.path('docs', 'return-path.md'); open(p, 'w', encoding='utf-8').write('\n'.join(T)); print(p, '| %d loops, %d without a valid look' % (len(c['loops']), todo)); sys.exit(1 if todo else 0)


def stack(n):
    import copper; s = copper.stack(n); return {'copper': s['cu'], 'dielectric': [{'h': h, 'er': e} for h, e in zip(s['die'], s['er'])]}


def draft(d, out, jobs=4):
    """d: {"w", "h", "layers", "plane", "items", "loops", "stack"?}; the corner of the draft is 0,0, y down. Used by other scripts too."""
    n = d['layers']; box = lambda x, y, w, h: [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]; it = []
    for q in d['items']:
        if q[0] == 'area' and q[2] in (0, n - 1): it.append((q[3], (120, 90, 40, 110)))
        if q[0] == 'pad': it.append((box(*q[5:9]), (200, 160, 80, 150)))
        if q[0] == 'track': it += [(_wide(a, b, q[3]), (130, 95, 40, 130)) for a, b in zip(q[4], q[4][1:])]
        if q[0] == 'clear' and q[1] == 1: it.append((q[2], (0, 0, 0, 255)))
        if q[0] == 'via': it.append((box(q[2], q[3], .3, .3), (230, 230, 230, 200)))
    R = solve({'draft': {k: d[k] for k in ('w', 'h', 'layers', 'plane', 'items')}, 'gnd': d.get('gnd', [d['plane']]), 'stack': d.get('stack') or stack(n)}, d['loops'], out, jobs); return R, report(R, d['loops'], out, it)


def _wide(a, b, w):
    l = math.dist(a, b) or 1; u, v = (b[1] - a[1]) / l * w / 2, -(b[0] - a[0]) / l * w / 2; return [(a[0] + u, a[1] + v), (b[0] + u, b[1] + v), (b[0] - u, b[1] - v), (a[0] - u, a[1] - v)]


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'where': return print(simulator(), '\n' + bundle())
    out = pcblib.path('build', 'return', 'x')[:-2]
    if a and a[0] == 'draft': d = json.load(open(a[1], encoding='utf-8')); sys.exit(1 if draft(d, os.path.join(out, 'draft'))[1] else 0)
    if a and a[0] in ('seen', 'doc'): return record(a, out)
    f = pcblib.path('loops.json'); z = pcblib.path('build', 'gerber', 'gerber.zip')
    if not os.path.exists(f): sys.exit('no loops.json: write down the loops that count, see `return_path.py -h`')
    if not os.path.exists(z): sys.exit('no Gerber files: run `epcb.py gerber` first')
    c = json.load(open(f, encoding='utf-8')); L = [l for l in c['loops'] if not a or any(l['name'].lower().startswith(x.lower()) for x in a)]; B = pcblib.Board(); names = [B.names[i] for i in B.layer_ids]
    if os.path.getmtime(z) < os.path.getmtime(B.file): print('NOTE: the Gerber files are older than the board dump')
    it = [(list(q[4].exterior.coords), (200, 160, 80, 120)) for q in B.pads if q[4].geom_type == 'Polygon'] + [(_wide(q[4], q[5], q[3]), (130, 95, 40, 110)) for q in B.copper() if q[0] == 'T' and q[2] in (1, 2)]
    sys.exit(1 if report(solve({'zip': z, 'gnd': c.get('gnd', ['GND']), 'stack': stack(len(names))}, L, out), L, out, it, os.path.getmtime(z)) else 0)


if __name__ == '__main__': main(sys.argv[1:])
