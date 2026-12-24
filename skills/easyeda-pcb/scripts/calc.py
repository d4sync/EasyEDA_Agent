"""Small calculations a board needs, so that no value is guessed. Every line prints the formula's limits; check against the datasheet.

  calc.py track <A> [--dt 10] [--oz 1] [--inner]       track width for a current (IPC-2221, on the safe side)
  calc.py via <A> [--hole 0.3]                         number of vias, resistance, warming
  calc.py divider <Vref> <Rtop> <Rbottom> [--tol 1] [--ref 1.5]     output of a feedback divider: lowest, nominal, highest
  calc.py ldo <Vin> <Vout> <A> [--theta 150] [--ta 45]              loss and chip temperature of a linear regulator
  calc.py buck <Vin> <Vout> <L uH> <kHz> <A>           ripple, peak current, duty of a step-down converter
  calc.py boost <Vin> <Vout> <L uH> <kHz> <A>          the same for step-up; the input current is what the coil sees
  calc.py xtal <CL pF> [--stray 3]                     load capacitors of a crystal
  calc.py i2c <pF> [--khz 400] [--v 3.3]               pull-up range
  calc.py rc <ohm> <farad>                             time constant, corner frequency (accepts 10k, 100n)
  calc.py led <Vsupply> <Vf> <mA>                      series resistor and its loss
  calc.py edge <ns> [--er 3.2]                         length above which a track with this rise time needs controlled impedance
  calc.py emission <MHz> <ns> <length mm> <height mm> [--v 3.3] [--r 33] [--pf 15]      clock line: radiated field against FCC B / CISPR 32 B at 3 m
  calc.py battery <Wh> <W> [--eta 0.85]                run time"""
import math, sys


def num(s):
    k = {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'm': 1e-3, 'k': 1e3, 'M': 1e6}; return float(s[:-1]) * k[s[-1]] if s[-1] in k else float(s)


def main(a):
    if len(a) < 2 or a[0] in ('-h', '--help'): return print(__doc__)
    o = {}; inner = '--inner' in a; a = [x for x in a if x != '--inner']
    for k in [x for x in a if x.startswith('--')]: i = a.index(k); o[k[2:]] = num(a[i + 1]); del a[i:i + 2]
    c, v = a[0], [num(x) for x in a[1:]]; g = lambda k, d: o.get(k, d)
    if c == 'track':
        dt, oz = g('dt', 10), g('oz', 1); A = (v[0] / ((.024 if inner else .048) * dt ** .44)) ** (1 / .725); w = A * 6.4516e-4 / (.035 * oz); R = 1.72e-8 * 1.12 / (w * 1e-3 * .035e-3 * oz); print('%.2f A, +%.0f K, %s, %.1f oz: %.2f mm wide. %.2f mohm per cm, %.1f mV per cm. A copper area on both sides with vias is better than one wide track.' % (v[0], dt, 'inner' if inner else 'outer', oz, w, R * 10, R * 10 * v[0]))
    elif c == 'via':
        h = g('hole', .3); A = math.pi * (h + .018) * .018; lim = 1.0 if h >= .28 else .7; n = max(1, math.ceil(v[0] / lim)); r = 1.72e-8 * 1.2 * 1.6e-3 / (A * 1e-6); I = v[0] / n; dt = (I / (.048 * (A / 6.4516e-4) ** .725)) ** (1 / .44); print('%.1f A through %.2f mm holes: at least %d vias (%.1f A each), take %d so that one bad via does not matter. %.2f mohm each, about +%.0f K. Current does not share equally: check with flow.py.' % (v[0], h, n, lim, max(2, math.ceil(n * 1.5)), r * 1e3, dt))
    elif c == 'divider':
        ref, t, b = v; T, r = g('tol', 1) / 100, g('ref', 1.5) / 100; f = lambda q, x, y: q * (1 + x / y); print('nominal %.3f V, worst case %.3f to %.3f V (resistors %.1f %%, reference %.1f %%), current %.1f uA' % (f(ref, t, b), f(ref * (1 - r), t * (1 - T), b * (1 + T)), f(ref * (1 + r), t * (1 + T), b * (1 - T)), T * 100, r * 100, ref / b * 1e6))
    elif c == 'ldo': P = (v[0] - v[1]) * v[2]; tj = g('ta', 45) + P * g('theta', 150); print('loss %.2f W, efficiency %.0f %%, chip %.0f C at %.0f C air%s' % (P, 100 * v[1] / v[0], tj, g('ta', 45), '   TOO HOT: use a switching regulator or a bigger package' if tj > 110 else ''))
    elif c == 'buck': D = v[1] / v[0]; r = v[1] * (1 - D) / (v[2] * 1e-6 * v[3] * 1e3); print('duty %.0f %%, ripple %.2f A (%.0f %% of the load; 20 to 40 %% is usual), coil peak %.2f A, input capacitor carries %.2f A rms' % (100 * D, r, 100 * r / v[4], v[4] + r / 2, v[4] * math.sqrt(D * (1 - D))))
    elif c == 'boost': D = 1 - v[0] / v[1]; Ii = v[4] * v[1] / v[0] / .9; r = v[0] * D / (v[2] * 1e-6 * v[3] * 1e3); print('duty %.0f %%, input current %.2f A at 90 %% efficiency, ripple %.2f A, coil and switch peak %.2f A' % (100 * D, Ii, r, Ii + r / 2))
    elif c == 'xtal': s = g('stray', 3); print('2 x %.0f pF (load %.1f pF, %.0f pF stray per side). Keep the drive level and the maximum series resistance of the chip in mind.' % (2 * (v[0] - s / 2), v[0], s))
    elif c == 'i2c': f, V = g('khz', 400), g('v', 3.3); tr = 1000 if f <= 100 else 300 if f <= 400 else 120; print('pull-up between %.0f and %.0f ohm (3 mA sink, rise time %d ns, %.0f pF)' % ((V - .4) / 3e-3, tr * 1e-9 / (.8473 * v[0] * 1e-12), tr, v[0]))
    elif c == 'rc': t = v[0] * v[1]; print('tau %.3g s, 95 %% after %.3g s, corner %.4g Hz' % (t, 3 * t, 1 / (2 * math.pi * t)))
    elif c == 'led': R = (v[0] - v[1]) / (v[2] * 1e-3); print('%.0f ohm, loss %.0f mW' % (R, (v[0] - v[1]) * v[2]))
    elif c == 'edge': e = g('er', 3.2); s = math.sqrt(e) / 299.792; print('%.0f mm (a sixth of the rise time at %.2f ps/mm). Rise time comes from the driver, not from the clock frequency.' % (v[0] / 6 / s, s * 1e3))
    elif c == 'emission':
        f0, tr, L, h = v[0] * 1e6, v[1] * 1e-9, v[2] * 1e-3, v[3] * 1e-3; V, R, C = g('v', 3.3), g('r', 33) + 25, g('pf', 15) * 1e-12; lim = lambda f: 40. if f < 88e6 else 43.5 if f < 216e6 else 46. if f < 960e6 else 54.; best = []
        for n in range(1, 200):
            f = n * f0
            if not 30e6 <= f <= 2e9: continue
            x = math.pi * f * tr; i = 2 * V / (n * math.pi) * (1 if n % 2 else .12) * abs(math.sin(x) / x) / abs(R + 1 / (2j * math.pi * f * C)); e = 2 * 1.316e-14 * f * f * L * h * i / 3 / math.sqrt(2); d = 20 * math.log10(max(e, 1e-12) / 1e-6); best.append((d - lim(f), f / 1e6, d, lim(f)))
        m, f, d, l = max(best); print('worst harmonic %.0f MHz: %.1f dBuV/m, limit %.1f, margin %.1f dB. First-order estimate, +-10 dB; cables and gaps in the ground radiate more than the track itself. Not a test result.' % (f, d, l, -m))
    elif c == 'battery': print('%.1f h' % (v[0] * g('eta', .85) / v[1]))
    else: print(__doc__)


if __name__ == '__main__': main(sys.argv[1:])
