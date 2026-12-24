"""Schematic pages from readable Python files. pages/<name>.py holds PAGE = {'page': title, 'parts': [...], 'texts': [...]}.

  sch_build.py <name> [...]     build (or rebuild) pages: every pin gets a short wire with its net name, GND and power nets get flags;
                                then draws build/sch/<title>.png. Any pin that is not mentioned is an error, so nothing is forgotten.
  sch_build.py png <title>      picture only
  sch_build.py drc              EasyEDA's schematic check
Page files:  from sch_build import part, res, cap
  part('U1', 'C12345', x, y, {'#1': 'VIN', 'EN': 'PWR_EN', 'NC': 'NC'})   pins by number ('#1') or by name; net 'NC' = not connected
  res('R1', '10k', x, y, 'VIN', 'PWR_EN')    cap('C1', '100n', x, y, 'VIN')     upright, top net first; caps go to GND
Values come from the tables below plus parts.json in the project: {"R": {"4.99k": "C..."}, "C": {...}}. Units 0.01 inch; keep x, y on multiples of 10."""
import base64, glob, importlib.util, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import epcb, pcblib
if __name__ == '__main__': sys.modules['sch_build'] = sys.modules['__main__']
# 0603 1 % resistors and ceramic capacitors, LCSC numbers checked against the EasyEDA library in 12/2026
R = {'0R': 'C21189', '1R': 'C22936', '0.22R': 'C20686', '5.1R': 'C25197', '10R': 'C22859', '22R': 'C23345', '27R': 'C25190', '33R': 'C23140', '100R': 'C22775', '200R': 'C8218', '330R': 'C23138', '470R': 'C23179', '1k': 'C21190', '1.5k': 'C22843',
     '2k': 'C22975', '2.2k': 'C4190', '3.3k': 'C22978', '4.7k': 'C23162', '5.1k': 'C23186', '6.8k': 'C23212', '8.2k': 'C25981', '9.1k': 'C23260', '10k': 'C25804', '15k': 'C22809', '18k': 'C25810', '20k': 'C4184', '22k': 'C31850', '24k': 'C23352',
     '33k': 'C4216', '47k': 'C25819', '56k': 'C23206', '75k': 'C23242', '100k': 'C25803', '150k': 'C22807', '200k': 'C25811', '470k': 'C23178'}
C = {'10p': 'C91367', '12p': 'C38523', '15p': 'C1644', '22p': 'C1653', '100p': 'C14858', '1n': 'C1588', '2.2n': 'C16033', '3.3n': 'C1613', '4.7n': 'C1621', '10n': 'C1589', '22n': 'C21122', '47n': 'C1622', '100n': 'C14663',
     '1u': 'C29936', '2.2u': 'C57895', '4.7u': 'C69335', '10u': 'C92487', '10u25': 'C15850', '22u25': 'C86816', '1u50': 'C28323', '100u10': 'C23742'}


def _lcsc(kind, val):
    f = os.path.join(pcblib.root(), 'parts.json'); own = json.load(open(f, encoding='utf-8')).get(kind, {}) if os.path.exists(f) else {}; n = own.get(val) or {'R': R, 'C': C}[kind].get(val)
    if not n: sys.exit('no LCSC number for %s %s: find one with `epcb.py part -s ...`, check it, add it to parts.json' % (kind, val))
    return n


def part(ref, lcsc, x, y, pins, rot=0, **k): return {'ref': ref, 'lcsc': lcsc, 'x': x, 'y': y, 'rot': rot, 'pins': pins, **k}
def res(ref, val, x, y, a, b, rot=90, kind='R'): return part(ref, _lcsc(kind, val), x, y, {'#2': a, '#1': b} if rot == 90 else {'#1': a, '#2': b}, rot)
def cap(ref, val, x, y, a, b='GND', rot=90): return res(ref, val, x, y, a, b, rot, 'C')


def load(name):
    f = os.path.join(pcblib.root(), 'pages', name + '.py'); s = importlib.util.spec_from_file_location('page_' + name, f); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m.PAGE


def png(page):
    f = pcblib.path('build', 'sch', page + '.png'); d = base64.b64decode(epcb.js('sch_png', {'page': page}))
    if d[:2] == b'PK':
        import io, zipfile
        z = zipfile.ZipFile(io.BytesIO(d)); n = [n for n in z.namelist() if page in n] or z.namelist()[:1]; d = z.read(n[0])
    open(f, 'wb').write(d); print(f)


def main(a):
    if not a or a[0] in ('-h', '--help'): return print(__doc__)
    if a[0] == 'png': return png(a[1])
    if a[0] == 'drc':
        G = {}
        for e in epcb.js('sch_drc') or []: G.setdefault((e.get('type'), e.get('rule')), []).extend(str(p.get('name')) for p in e.get('primitives') or [{}])
        for (t, r), n in sorted(G.items(), key=lambda q: str(q[0])): print('%s %s x%d: %s%s' % (t, r, len(n), ', '.join(n[:20]), ' ...' if len(n) > 20 else ''))
        bad = sum(len(n) for (t, r), n in G.items() if t != 'warn'); print('schematic DRC: %d errors, %d warnings' % (bad, sum(map(len, G.values())) - bad)); return bad > 0
    everything = {os.path.basename(f)[:-3]: load(os.path.basename(f)[:-3]) for f in glob.glob(os.path.join(pcblib.root(), 'pages', '*.py'))}; refs = [p['ref'] for P in everything.values() for p in P['parts']]
    dup = {r for r in refs if refs.count(r) > 1}
    if dup: sys.exit('the same designator is used twice: %s' % sorted(dup))
    c = pcblib.config(); fi, fp = pcblib.path('build', 'sch', 'ids.json'), pcblib.path('build', 'pins.json'); ids = json.load(open(fi)) if os.path.exists(fi) else {}; pins = json.load(open(fp, encoding='utf-8')) if os.path.exists(fp) else {}; err = 0
    for n in a:
        P = everything[n]; v = epcb.js('sch_page', {'P': P, 'power': c.get('power_nets', []), 'ground': [c['rules']['plane_net']] + c.get('ground_nets', []), 'old': ids.get(P['page']), 'fresh': not ids}, 900)
        ids[P['page']] = v['created']; json.dump(ids, open(fi, 'w')); pins = {**{k: x for k, x in pins.items() if k in refs}, **v['pinNets']}; json.dump(pins, open(fp, 'w', encoding='utf-8')); err += len(v['errs']) + len(v['notRemoved'])
        print(P['page'], {k: len(x) for k, x in v['created'].items()}, 'ERRORS:\n  ' + '\n  '.join(v['errs']) if v['errs'] else 'no errors', 'could not remove %s' % v['notRemoved'] if v['notRemoved'] else ''); png(P['page'])
    return err > 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
