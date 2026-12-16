#!/usr/bin/env python3
'''
(12/17 P45) Offline replay of the LOST HOLD (lost_hold_win, agent_node.lostHold) on car logs (ctl_*.csv per-scan PF diagnostics +
loc_pose.csv for the race-line s), as configured in 65 / b66b (win 4.5:8.0, lost_hold_age 0.25, lost_hold_t 0.3) vs the
stale-but-good exception (NEW: a tick that is not fresh only because the PF result is old -- pf_why 'age', PF valid, age <= stale,
explained >= expl -- counts as fresh).
Input command u = the logged sent command (the hold itself is only a ceiling: it never raises a command); the replay reports per run
how many ticks the hold would cut, the summed cut [m/s * s ~ metres] and, per hold episode, s / reason / cut.
usage: python tools/lost_hold_replay.py logs/run_1217_0610_extracted ... [--stale 0.4 --expl 0.8]
'''
import argparse
import csv
import glob
import os

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S_OFF = 0.3     # the node's preview s (hint) trails the nearest race-line point of the logged pose by ~0-0.4 m (0610: 6.2 vs 6.4, 7.7 vs 8.1)


def rl():
    z = np.load(os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz'))
    l = np.asarray(z['raceline'], float)[:, :2]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(l, axis=0).T))]
    return l, s


def load(run, L):
    rows = list(csv.DictReader(open(sorted(glob.glob(os.path.join(run, 'ctl_*.csv')))[0])))
    lp = {}
    for r in csv.DictReader(open(os.path.join(run, 'loc_pose.csv'))):
        lp[round(float(r['header.stamp']), 3)] = (float(r['pose.position.x']), float(r['pose.position.y']))
    l, sl = L
    out = []
    last_xy = None
    for r in rows:
        t = float(r['t'])
        xy = lp.get(round(t, 3), last_xy)
        last_xy = xy
        if xy is None:
            continue
        i = int(np.argmin((l[:, 0] - xy[0]) ** 2 + (l[:, 1] - xy[1]) ** 2))
        f = lambda k: float(r[k]) if r[k] not in ('', None) else float('nan')    # noqa: E731
        out.append((t, float(sl[i]) - S_OFF, r['pf_why'], f('pf_valid'), f('pf_age') * 1e-3, f('pf_expl'), f('sent'), f('wheel')))
    return out


def replay(T, a, new):
    win = [tuple(float(q) for q in w.split(':')) for w in a.win.split(',')]
    h0, ref, ref_t, ceil = None, None, -1e9, None
    cut, n, eps, cur = 0.0, 0, [], None
    prev_t = None
    for (t, s, why, val, age, ex, u, wh) in T:
        dt = 0.025 if prev_t is None else min(max(t - prev_t, 0.0), 0.1)
        prev_t = t
        ok = why == ''
        if not ok and new and why == 'age' and val == 1 and np.isfinite(age) and age <= a.stale and ex >= a.expl:
            ok = True
        h0 = (h0 if h0 is not None else t) if ok else None
        settled = ok and t - h0 >= a.t
        in_w = any(w0 <= s <= w1 for w0, w1 in win)
        if settled or ref is None or t - ref_t > 2.0 or not in_w:
            ceil = None
            if settled:
                ref, ref_t = u, t
            if cur is not None:
                eps.append(cur)
                cur = None
            continue
        if ceil is None:
            ceil = ref
        if u > ceil + 1e-3:
            c = u - ceil
            cut += c * dt
            n += 1
            if cur is None:
                cur = dict(s=s, why=why, n=0, max=0.0, t=t)
            cur['n'] += 1
            cur['max'] = max(cur['max'], c)
            u_out = ceil
        else:
            u_out = u
        ceil = min(ceil, u_out)
    if cur is not None:
        eps.append(cur)
    return n, cut, eps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--win', default='4.5:8.0')
    ap.add_argument('--t', type=float, default=0.3)
    ap.add_argument('--stale', type=float, default=0.40)
    ap.add_argument('--expl', type=float, default=0.80)
    ap.add_argument('--s_off', type=float, default=S_OFF)
    ap.add_argument('-v', action='store_true', help='print every not-fresh tick in the windows')
    a = ap.parse_args()
    globals()['S_OFF'] = a.s_off
    L = rl()
    print(f"{'run':9s} | ticks in window: not fresh (age / other) | OLD: cut ticks, sum cut, episodes | NEW: cut ticks, sum cut, episodes")
    for run in a.runs:
        T = load(run, L)
        name = os.path.basename(run.rstrip('/')).replace('run_', '').replace('_extracted', '')
        win = [tuple(float(q) for q in w.split(':')) for w in a.win.split(',')]
        inw = [x for x in T if any(w0 <= x[1] <= w1 for w0, w1 in win) and x[7] > 0.5]
        nf = [x for x in inw if x[2] != '']
        n_age = sum(1 for x in nf if x[2] == 'age')
        oth = sorted({x[2] for x in nf if x[2] != 'age'})
        r_old, r_new = replay(T, a, False), replay(T, a, True)
        if a.v:
            for x in nf:
                print(f"     not fresh t {x[0] - T[0][0]:6.1f} s {x[1]:5.2f} why {x[2]:6s} valid {x[3]:.0f} age {x[4]:.3f} expl {x[5]:.2f} wheel {x[7]:.2f}")
        print(f"{name:9s} | {len(inw):5d}: {len(nf):3d} ({n_age} / {len(nf) - n_age} {','.join(oth)}) | "
              f"{r_old[0]:3d} {r_old[1]:6.3f} {len(r_old[2]):2d} | {r_new[0]:3d} {r_new[1]:6.3f} {len(r_new[2]):2d}")
        for tag, r in (('old', r_old), ('new', r_new)):
            for e in r[2]:
                print(f"     {tag} s {e['s']:5.2f} why {e['why'] or 'settling':9s} ticks {e['n']:2d} max cut {e['max']:.2f} m/s (t {e['t'] - T[0][0]:6.1f})")


if __name__ == '__main__':
    main()
