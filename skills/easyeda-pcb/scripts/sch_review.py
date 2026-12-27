"""A second pair of eyes on the circuit: EasyEDA's own rule check for schematics on the net list of this project.

  sch_review.py            run it on build/netlist.json (make that with `epcb.py netlist`) and print what it found
  sch_review.py report     the same, and the path of the HTML report
It uses the skill easyeda-schematic-review of the maker of EasyEDA (Apache-2.0, https://github.com/easyeda/easyeda-schematic-review-skill), installed beside this
skill, and Node. Nothing leaves this computer. Without them the check is left out and says so.
It knows names and connections: lone pins, missing pull-ups, decoupling, boot and enable pins, CC resistors, two outputs on one rail. It does NOT know values or
datasheets: on a real board it missed a boost converter whose divider gave 2.5 V instead of 15 V. So it comes on top of reading the datasheets, never instead of it."""
import json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
SKILL = os.environ.get('SCHEMATIC_REVIEW_SKILL') or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'easyeda-schematic-review')
if not os.path.isdir(SKILL): SKILL = os.path.join(os.path.expanduser('~'), '.claude', 'skills', 'easyeda-schematic-review')


def installed(): return os.path.exists(os.path.join(SKILL, 'scripts', 'review.mjs')) and bool(shutil.which('node'))


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    tool = os.path.join(SKILL, 'scripts', 'review.mjs'); node = shutil.which('node'); src = pcblib.path('build', 'netlist.json')
    if not os.path.exists(tool) or not node: print('left out: %s not installed (see `sch_review.py -h`)' % ('Node is' if os.path.exists(tool) else 'the skill easyeda-schematic-review is')); return 0
    if not os.path.exists(src): sys.exit('run `epcb.py netlist` first')
    out = pcblib.path('build', 'sch_review', 'x')[:-2]; run = os.path.join(out, 'run'); net = os.path.join(out, 'board.enet'); shutil.copy2(src, net); shutil.rmtree(run, ignore_errors=True)      # our own folder below build/
    p = subprocess.run([node, tool, 'run', '--source', 'file', '--netlist', net, '--mode', 'standard', '--no-ai', '--lang', 'en', '--no-screenshots', '--out', run], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=120)
    f = os.path.join(run, 'findings.final.json')
    if not os.path.exists(f): sys.exit('the review gave no result: ' + (p.stdout + p.stderr)[-500:])
    d = json.load(open(f, encoding='utf-8')); F = sorted(d['findings'] if isinstance(d, dict) else d, key=lambda q: (str(q.get('severity')), str(q.get('ruleId')), str(q.get('title')))); n = {}
    for q in F:
        s = str(q.get('severity')); n[s] = n.get(s, 0) + 1; e = [x for x in q.get('evidence') or [] if isinstance(x, dict)]; at = sorted({('%s.%s' % (x['designator'], x['pin']) if x.get('pin') else x['designator']) for x in e if x.get('designator')} | {y for x in e for y in x.get('pins') or [] if isinstance(y, str)})
        if s != 'P3': print('%s %s  %s%s' % (s, q.get('ruleId'), q.get('title'), '  (%s)' % ' '.join(at[:6]) if at else ''))
    print('%d findings: %s. Repair each one or say why it is right; names mislead it (an SPI line called SDA is no I2C)' % (len(F), ', '.join('%d %s' % (v, k) for k, v in sorted(n.items())) or 'none') if F else '0 findings of the rule check')
    if a[:1] == ['report']: print(os.path.join(run, 'report.html'))
    return any(k in n for k in ('P0', 'P1', 'P2'))


if __name__ == '__main__': sys.exit(int(bool(main(sys.argv[1:]))))
