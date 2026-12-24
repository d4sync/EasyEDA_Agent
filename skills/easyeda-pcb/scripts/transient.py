"""Behaviour over time: load steps, radio bursts, hot plugging, charging with a temperature stop. flow.py and heat.py only know the steady state.
A simple network calculated from datasheet values: good for "does the supply dip below the limit" and "how long, how hot". It is no SPICE and no measurement.

  transient.py [name]     runs "time" and "charge" of sim.json, draws build/sim/time_<name>.png. OPEN the pictures.
sim.json:
 "time": {"radio": {"end": 0.012, "source": {"CELL": 3.5},          fixed voltages; "try" repeats the run with other values: "try": {"CELL": [3.8, 3.5]}
   "caps": {"VSYS": 6.5e-6, "3V3": 24e-6},                          capacitance of every node AFTER the loss by DC voltage (often half of the printed value)
   "links": [["CELL", "VSYS", 0.47]],                               ohms between two nodes: cell, plug, switch, fuse, copper from flow.py; a 4th number = inductance in H (cable: 1e-6 per m)
   "regulators": [{"in": "VSYS", "out": "3V3", "v": 3.3, "r": 0.52, "max": 0.61, "tau": 8e-6}],     r = drop-out voltage / current; max = lowest current limit;
                                                                    tau = reaction time, from the load-transient figure of the datasheet (a good LDO 1 to 5e-6): a guess of 2e-5 shows an overshoot that does not exist; "eff": 0.9 = switching regulator (input power = output power / 0.9)
   "loads": {"3V3": {"base": 0.1, "pulses": [[0.382, 0.002, 0.004, 0.006]]}},         pulses: [A, start, length, period], period 0 = once
   "start": {"VSYS": 0}, "min": {"3V3": 3.0}, "max": {"VSYS": 5.5}}}    start: node voltage at the beginning (default: settled); min / max: the limits to check
 "charge": {"closed": {"mAh": 250, "A": 0.16, "cells": 1, "vin": 5, "eff": 0, "other_W": 0.1, "room": 30, "K_per_W": 64, "tau_s": 1000, "stop_C": 51, "go_C": 48}}
   eff 0 = linear charger; K_per_W and tau_s = warming at the temperature sensor (from heat.py: (T - room) / W; `heat.py step`)"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcblib
COL = ['#1d4ed8', '#c2410c', '#0f766e', '#7c3aed', '#a16207']
OCV = np.array([[0, 3.0], [.05, 3.45], [.1, 3.6], [.2, 3.70], [.4, 3.78], [.6, 3.90], [.8, 4.03], [.9, 4.10], [1, 4.20]])      # usual lithium cell at rest


def load(d, t):
    return d.get('base', 0) + sum(a for a, s, n, p in d.get('pulses', []) if t >= s and ((t - s) % p if p else t - s) < n)


def run(c, src):
    from scipy.integrate import solve_ivp
    N = list(c['caps']); K = [(l[0], l[1], float(l[2]), float(l[3]) if len(l) > 3 else 0.) for l in c.get('links', [])]; G = c.get('regulators', []); ind = [i for i, l in enumerate(K) if l[3]]; known = set(N) | set(src)
    for n in [x for l in K for x in l[:2]] + [g[k] for g in G for k in ('in', 'out')] + list(c.get('loads', {})): n in known or sys.exit('node %s has no capacitance in "caps" and is no source' % n)
    C = np.array([c['caps'][n] for n in N]); ix = {n: i for i, n in enumerate(N)}; m = len(N)

    def f(t, y, still=False):
        v = lambda n: src[n] if n in src else y[ix[n]]; I = np.zeros(m); dL = np.zeros(len(ind)); dG = np.zeros(len(G))
        def into(n, i):
            if n in ix: I[ix[n]] += i
        for k, (a, b, r, l) in enumerate(K):
            if l and not still: j = ind.index(k); i = y[m + j]; dL[j] = (v(a) - v(b) - r * i) / l
            else: i = (v(a) - v(b)) / max(r, 1e-6)
            into(a, -i); into(b, i)
        for j, g in enumerate(G):
            q = y[m + len(ind) + j]; e = g.get('eff'); room = 1e9 if e else max(0., (v(g['in']) - v(g['out'])) / max(g.get('r', .1), 1e-6)); i = min(max(q, 0.), room, g.get('max', 1e9)) if v(g['in']) > .5 else 0.
            into(g['out'], i); into(g['in'], -(i * max(v(g['out']), 0) / e / max(v(g['in']), .5) if e else i)); want = min(max((g['v'] - v(g['out'])) * 200 * g.get('max', 1), 0), g.get('max', 1e9)); dG[j] = (want - q) / g.get('tau', 1e-5)
        for n, d in c.get('loads', {}).items():
            i = load(d, 0 if still else t); into(n, -i * min(1., max(0., v(n) / .5)))
        return np.concatenate([I / C, dL, dG])
    y0 = np.zeros(m + len(ind) + len(G)); y0[:m] = [c.get('start', {}).get(n, next((g['v'] for g in G if g['out'] == n), max(src.values()))) for n in N]
    if 'start' not in c:                                              # let it settle with the base load, coils as plain wires
        y0 = solve_ivp(lambda t, y: f(t, y, True), (0, 200 * max(C) + .02), y0, method='LSODA', rtol=1e-5, atol=1e-7).y[:, -1]
        for j, k in enumerate(ind): a, b, r, l = K[k]; y0[m + j] = ((src[a] if a in src else y0[ix[a]]) - (src[b] if b in src else y0[ix[b]])) / max(r, 1e-6)
    end = float(c['end']); cut = {0., end} | {t for d in c.get('loads', {}).values() for a, s, n, p in d.get('pulses', []) for k in range(int((end - s) / p) + 1 if p else 1) for t in (s + k * (p or 0), s + k * (p or 0) + n) if 0 < t < end}; cut = sorted(cut); TT, Y = [], []
    for a, b in zip(cut, cut[1:]):                                    # every step of a load starts a new piece, or the solver could jump over it
        e = (b - a) * 1e-9; s = solve_ivp(f, (a + e, b - e), y0, method='LSODA', rtol=1e-6, atol=1e-8, max_step=(b - a) / 60, t_eval=np.unique(np.concatenate([a + e + np.geomspace(1e-7, 1, 160) * (b - a - 2 * e), np.linspace(a + e, b - e, 160)]).clip(a + e, b - e)))
        if not s.success: sys.exit('the calculation stopped: ' + s.message)
        y0 = s.y[:, -1]; TT.append(s.t); Y.append(s.y)
    Y = np.concatenate(Y, 1); return np.concatenate(TT), {n: Y[ix[n]] for n in N}


def axes(k, h):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(k, 1, figsize=(10, h), sharex=True, squeeze=False); ax = ax[:, 0]
    for a in ax: a.grid(color='#d9dee3', lw=.7); [a.spines[s].set_visible(False) for s in ('top', 'right')]
    return plt, fig, ax


def save(plt, fig, name):
    import look
    f = pcblib.path('build', 'sim', 'time_%s.png' % name); fig.tight_layout(); fig.savefig(f, dpi=110); plt.close(fig); look.remember(f, None, None, 'sim.json'); print('  ', f)


def network(name, c):
    V = [dict(c['source'])]
    for k, L in c.get('try', {}).items(): V = [{**v, k: x} for v in V for x in L]
    N = list(c['caps']); plt, fig, ax = axes(len(N) + 1, 2.6 * len(N) + 2); bad = 0; print('## ' + name)
    for s, col in zip(V, COL * 9):
        t, y = run(c, s); tag = ', '.join('%s %.2f V' % q for q in s.items() if q[0] in c.get('try', s)); r = []
        for n, a in zip(N, ax):
            lo, hi = float(y[n].min()), float(y[n].max()); w = c.get('min', {}).get(n, -1e9), c.get('max', {}).get(n, 1e9); out = lo < w[0] or hi > w[1]; bad += out; lim = [('%s %.2f' % (k, c[k][n])) for k in ('min', 'max') if n in c.get(k, {})]; r.append('%s %.2f to %.2f V (%s)%s' % (n, lo, hi, 'limit ' + ', '.join(lim) + ('' if len(lim) == 2 or 'max' in lim[0] and n not in [g['out'] for g in c.get('regulators', [])] else ', NO %s given' % ('max' if 'min' in lim[0] else 'min')) if lim else 'NO LIMIT given', '  OUTSIDE THE LIMIT' if out else '')); a.plot(t * 1e3, y[n], color=col, lw=1.6, label='%s: %.2f to %.2f V' % (tag, lo, hi))
        print('   %-24s %s' % (tag, ' | '.join(r)))
    for n, a in zip(N, ax):
        for w in ('min', 'max'):
            if n in c.get(w, {}): a.axhline(c[w][n], color='#1f2933', ls='--', lw=1); a.annotate('limit %.2f V' % c[w][n], (0, c[w][n]), xytext=(3, 3), textcoords='offset points', fontsize=8)
        a.set_title(n, loc='left', fontsize=11, weight='bold'); a.set_ylabel('V'); a.legend(frameon=False, fontsize=8, loc='best')
    for (n, d), col in zip(c.get('loads', {}).items(), COL): ax[-1].plot(t * 1e3, [load(d, q) for q in t], color=col, lw=1.3, label='from ' + n)
    ax[-1].set_title('load', loc='left', fontsize=11, weight='bold'); ax[-1].set_ylabel('A'); ax[-1].set_xlabel('ms, calculated from datasheet values, not measured'); c.get('loads') and ax[-1].legend(frameon=False, fontsize=8); save(plt, fig, name); return bad


def charge(name, c):
    cap, icc, k, vin, e = c['mAh'] / 1000, c['A'], c.get('cells', 1), c['vin'], c.get('eff', 0); q, T, on, dt, O, t = .02 * cap, c['room'], True, 2., [], 0.; pause = 0
    while t < 12 * 3600:
        v0 = float(np.interp(q / cap, OCV[:, 0], OCV[:, 1])); was = on; on = T < (c.get('stop_C', 999) if on else c.get('go_C', 999)); pause += was and not on; i = (min(.1 * icc if v0 < 3.0 else icc, max(0, (4.2 - v0) / c.get('ohm', .25)))) if on else 0.; O.append((t / 60, i, q / cap * 100, T))
        if on and v0 > 4.15 and i < .1 * icc: break
        vb = k * (v0 + i * .2); P = i * ((vin - vb) if not e else vb * (1 / e - 1)) + c.get('other_W', 0); T += dt / c['tau_s'] * (c['room'] + c['K_per_W'] * P - T); q += i * dt / 3600; t += dt
    O = np.array(O); full = O[-1, 0] < 719; plt, fig, ax = axes(3, 8)
    for a, j, n, u in zip(ax, (1, 2, 3), ('charge current', 'charge of the battery', 'temperature at the sensor'), ('A', '%', '°C')): a.plot(O[:, 0], O[:, j], color=COL[j - 1], lw=1.7); a.set_title(n, loc='left', fontsize=11, weight='bold'); a.set_ylabel(u)
    [ax[2].axhline(c[w], color='#1f2933', ls='--', lw=1) for w in ('stop_C', 'go_C') if w in c]; ax[2].set_xlabel('minutes, calculated, not measured'); print('## %s: %s, hottest %.0f C at the sensor, %d pauses, charging %.0f %% of the time' % (name, 'full after %.0f min' % O[-1, 0] if full else 'NOT FULL after 12 h', O[:, 3].max(), pause, 100 * np.mean(O[:, 1] > 0))); save(plt, fig, name); return not full


def main(a):
    if a and a[0] in ('-h', '--help'): return print(__doc__)
    f = os.path.join(pcblib.root(), 'sim.json'); S = json.load(open(f, encoding='utf-8')) if os.path.exists(f) else {}; J = [(network, n, c) for n, c in S.get('time', {}).items()] + [(charge, n, c) for n, c in S.get('charge', {}).items()]; J = [j for j in J if not a or j[1] in a]
    if not J: sys.exit('nothing to do: no "time" or "charge" in sim.json, see transient.py -h')
    bad = sum(int(g(n, c)) for g, n, c in J); print('%d outside a limit. Calculated from datasheet values, not measured. Is each "max" really the absolute maximum of the weakest part on that net (datasheet page)? NOW OPEN the pictures and look at them.' % bad); return bad


if __name__ == '__main__': sys.exit(bool(main(sys.argv[1:])))
