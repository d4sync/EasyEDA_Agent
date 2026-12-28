"""Reflections on a single-ended digital line: when is a track a transmission line, what does the receiver see, which series resistor is right.

  reflect.py len 1.6 [--delay 6.04] [L1 L2 ...]    rise time in ns (10-90 %): wavelength / 20 in mm at 0.35 / rise time; lengths in mm are judged against it
  reflect.py [line.json]                           runs every case, prints a table, draws build/sim/line_<name>.png. OPEN the pictures.
line.json: {"name": {"v": 3.3, "MHz": 30, "tr": [1.6, 3],                      supply, clock, 10-90 % rise times in ns of the UNLOADED driver
   "driver": {"typ": [42, 28], "strong": [32, 20]},                            output resistance [high, low] in ohm = voltage drop / current from the V_OH, I_OH and V_OL, I_OL lines
   "path": [["line", 50, 40, 6.0], ["R", "RS"], ["line", 64, 45, 6.04], ["L", 2], ["C", 1], ["line", 90, 40, 5.5]],
                          from the driver to the receiver: line = ohm, mm, ps per mm (impedance.py); R = series ohm or "RS" = tried value; L = series nH; C = pF to ground
   "load": {"pF": 8, "ohm": 0}, "rs": [0, 22, 33],                             input capacitance behind a series resistance (chip on glass has some)
   "max": 0.3, "vil": 0.3, "vih": 0.7, "slowest": 15}}                         allowed volts above the supply and below ground; input levels as a share of v; longest edge in ns
Steady state of a clock, linear driver, lossless lines, no clamp diodes: a real pin clamps earlier. The rise time decides; most datasheets do not give it: calculate a fast and a slow case.
Rules: length of the WHOLE path counts (other board, plug, cable, not only your track); the resistor belongs at the driver, value = line - driver; at the receiver it does little; a lower drive setting does the same without a part."""
import json, os, sys
import numpy as np


def spectrum(v, f, tr, N):
    """trapezoid with 50 % duty, corners rounded: 10-90 % time = tr"""
    t = np.arange(N) / N / f; T = 1 / f; r = tr / .8; p = np.interp(t, [0, r, T / 2, T / 2 + r, T], [0, 1, 1, 0, 0]) * v
    return t, np.fft.rfft(p)


def answer(c, tr, rd, rs, N=4096):
    """voltage at the receiver; the driver changes its resistance between high and low, so each edge is taken from its own run"""
    f0 = c['MHz'] * 1e6; t, S = spectrum(c['v'], f0, tr * 1e-9, N); w = 2 * np.pi * f0 * np.arange(len(S)); out = []
    for r0 in rd:
        A, B, C, D = np.ones_like(w, complex), np.full_like(w, r0, complex), np.zeros_like(w, complex), np.ones_like(w, complex)      # driver as source with resistance
        def chain(a, b, cc, d): return A * a + B * cc, A * b + B * d, C * a + D * cc, C * b + D * d
        for p in c['path']:
            if p[0] == 'line': th = 1j * w * p[2] * p[3] * 1e-12; m = np.cosh(th), p[1] * np.sinh(th), np.sinh(th) / p[1], np.cosh(th)
            elif p[0] == 'R': m = 1, rs if p[1] == 'RS' else p[1], 0, 1
            elif p[0] == 'L': m = 1, 1j * w * p[1] * 1e-9, 0, 1
            elif p[0] == 'C': m = 1, 0, 1j * w * p[1] * 1e-12, 1
            else: sys.exit('unknown piece of the path: %s' % p[0])
            A, B, C, D = chain(*m)
        ro = c['load'].get('ohm', 0); cl = c['load']['pF'] * 1e-12; Y = 1j * w * cl / (1 + 1j * w * cl * ro); out.append(np.fft.irfft(S / (A + B * Y) / (1 + 1j * w * cl * ro), N))
    h = N // 2; k = int(N * .02); q = np.r_[np.roll(out[0], k)[:h], np.roll(out[1], k)[h:]] if len(out) > 1 else out[0]
    return t * 1e9, q, out


def judge(c, t, out):
    v = c['v']; N = len(t); h = N // 2; hi, lo = out[0], out[-1]; over = max(hi.max() - v, 0); under = max(-lo.min(), 0); lim = [c.get('vil', .3) * v, c.get('vih', .7) * v]
    def edge(y, up):                                                 # time between the two input levels, and whether the signal turns round between them
        y = y if up else v - y; y = np.r_[y, y]; i = int(np.argmax((y[:-1] < lim[0]) & (y[1:] >= lim[0]))); j = i + int(np.argmax(y[i:] >= lim[1])); z = y[i:j + 1]; back = float((np.maximum.accumulate(z) - z).max()) if len(z) else 9
        after = y[j:j + int(h * .8)]; return (j - i) * (t[1] - t[0]), back, float(after.min() - lim[1])
    a, b = edge(hi, True), edge(lo, False); return over, under, max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2])


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    if a and a[0] == 'len':
        d = float(a[a.index('--delay') + 1]) if '--delay' in a else 6.0; L = [x for i, x in enumerate(a[2:], 2) if x != '--delay' and a[i - 1] != '--delay']; tr = float(a[1]); f = .35 / tr * 1e3; m = 1e6 / (f * d) / 20
        print('rise time %.2f ns -> %.0f MHz, wavelength %.0f mm, 1/20 = %.1f mm (delay %.2f ps/mm)' % (tr, f, m * 20, m, d))
        for x in L: print('  %6.1f mm  %s   needs a rise time of %.1f ns to be short' % (float(x), 'short' if float(x) <= m else 'TRANSMISSION LINE', float(x) * d * 20 * .35 / 1e3))
        return
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    J = json.load(open(a[0] if a else 'line.json', encoding='utf-8')); os.makedirs('build/sim', exist_ok=True); bad = 0
    for name, c in J.items():
        delay = sum(p[2] * p[3] for p in c['path'] if p[0] == 'line') / 1e3; D = c['driver']; RS = c.get('rs', [0]); print('%s: %.2f ns one way over the whole path' % (name, delay)); print('  driver     tr ns  series ohm   above V  below 0 V   edge ns   turns back V   margin V')
        fig, ax = plt.subplots(len(c['tr']), len(D), figsize=(6.2 * len(D), 3.1 * len(c['tr'])), squeeze=False, sharex=True, sharey=True)
        for i, tr in enumerate(c['tr']):
            for j, (dn, rd) in enumerate(D.items()):
                x = ax[i][j]
                for rs in RS:
                    t, y, out = answer(c, tr, rd, rs); o, u, e, back, mar = judge(c, t, out); w = [s for s, b in (('OVER', max(o, u) > c.get('max', .3)), ('NOT CLEAN', back > .02 or mar < 0), ('SLOW', e > c.get('slowest', 1e9))) if b]; bad += bool(w)
                    print('  %-9s %6.1f %8.0f %11.2f %9.2f %10.1f %11.2f %13.2f   %s' % (dn, tr, rs, o, u, e, back, mar, ' '.join(w) or 'ok')); x.plot(t, y, lw=1.8, label='%g ohm: %+.2f / -%.2f V' % (rs, o, u))
                for q in (c['v'] + c.get('max', .3), -c.get('max', .3)): x.axhline(q, color='#b91c1c', ls='--', lw=1)
                x.axhspan(c.get('vil', .3) * c['v'], c.get('vih', .7) * c['v'], color='#e5e7eb', zorder=0); x.set_title('driver %s (%s ohm), rise time %g ns' % (dn, '/'.join('%g' % q for q in rd), tr), fontsize=10); x.legend(fontsize=8, loc='center right'); x.grid(alpha=.3)
        for x in ax[-1]: x.set_xlabel('ns')
        fig.suptitle('%s: voltage at the receiver. Red = allowed limit, grey = undefined input level (calculated, not measured)' % name, fontsize=11); fig.tight_layout(); f = 'build/sim/line_%s.png' % name; fig.savefig(f, dpi=110); plt.close(fig); print('  -> ' + f)
    return bad


if __name__ == '__main__': sys.exit(1 if main(sys.argv[1:]) else 0)
