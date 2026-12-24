"""Is this computer ready? Checks Python packages, the EasyEDA Pro command line, open windows and the version the tools were tested with. Changes nothing."""
import importlib.util, os, shutil, sys


def main():
    bad = 0; print('Python', sys.version.split()[0], sys.executable)
    for m, why, need in (('numpy', 'everything', 1), ('scipy', 'simulation', 1), ('shapely', 'geometry', 1), ('PIL', 'pictures', 1), ('matplotlib', 'result pictures', 1), ('pymupdf', 'datasheets', 1), ('pyamg', 'makes current and heat simulation several times faster', 0)):
        ok = importlib.util.find_spec(m) is not None; bad += need and not ok; print('  %-11s %s' % (m, 'ok' if ok else ('MISSING, needed for %s: pip install -r requirements.txt' if need else 'not installed (optional): %s') % why))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import fit3d; c = fit3d.cad_python(); print('  %-11s %s' % ('CAD library', 'ok, ' + c if c else 'not installed (needed for "does it fit on, under, into" with STEP models): `fit3d.py setup`, about 600 MB'))
    exe = shutil.which('easyeda-pro')
    if not exe: print('easyeda-pro is not on the PATH: install EasyEDA Pro 4.x (https://easyeda.com/page/download), start it once, open a new terminal'); return 1
    import epcb
    try: S = [s for s in epcb.cli('session', 'list', timeout=60).get('value') or [] if s.get('status') == 'alive']; print('EasyEDA Pro answers, %d open windows: %s' % (len(S), ', '.join('%s (opened by %s)' % (os.path.basename(str(s.get('path') or 'start page')), {'cli': 'a script', 'user': 'the user'}.get(s.get('origin'), s.get('origin'))) for s in S) or '-'))
    except Exception as e: print('EasyEDA Pro does not answer:', e); return 1
    print('next: open or create a project, then `epcb.py compat` compares this EasyEDA version with the one the tools were tested with.'); return bad


if __name__ == '__main__': sys.exit(bool(main()))
