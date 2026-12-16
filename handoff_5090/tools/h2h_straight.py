#!/usr/bin/env python3
'''(5090 12/16 20:40, NEWS 20:25) does the policy steer away from a car 3-8 m ahead on the STRAIGHT while trailing?
Input: two traces of h2h_trace_probe.py (same seeds): <tag>_opp.npz (opponent 3-8 m ahead on the line, 0.6-0.9 x plan) and <tag>_ctl.npz (no opponent).
On the long straight (race-line s 19-29 of the course npz, old-line coordinates) it compares, per step:
  |ey| (lateral offset from the race line), |policy steering action|, and the largest drift of ey within 0.4 s,
for steps with the opponent 3-8 m ahead (opp trace) vs all steps there (control).
    python h2h_straight.py <course.npz> <tag> [<dir>]'''
import os
import sys
import numpy as np

course, tag = sys.argv[1], sys.argv[2]
dd = sys.argv[3] if len(sys.argv) > 3 else '.'
rl = np.load(course, allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]


def load(kind):
    z = np.load(os.path.join(dd, f'{tag}_{kind}.npz'))
    x, y = z['x'], z['y']                                   # [T, N]
    k = np.argmin((x[..., None] - rl[None, None, :, 0]) ** 2 + (y[..., None] - rl[None, None, :, 1]) ** 2, -1)
    return z, srl[k], float(z['dt'])


out = []
for kind in ('opp', 'ctl'):
    z, s, dt = load(kind)
    live = z['live'] > 0.5
    st = (s >= 19.0) & (s < 29.0) & live
    if kind == 'opp':
        st &= (z['gap'] >= 3.0) & (z['gap'] <= 8.0)
    ey, a = np.abs(z['ey']), np.abs(z['act_steer'])
    w = max(1, int(round(0.4 / dt)))
    drift = np.zeros_like(ey)
    for t in range(len(ey) - w):
        drift[t] = np.abs(z['ey'][t + w] - z['ey'][t])
    m = st
    if m.sum() == 0:
        out.append(f'{kind}: no straight steps'); continue
    nrun = int(m.any(0).sum())
    big = (drift > 0.3) & m
    out.append(f'{kind}: {int(m.sum())} straight steps in {nrun} runs | |ey| p50 {np.percentile(ey[m], 50) * 100:.1f} p90 {np.percentile(ey[m], 90) * 100:.1f} '
               f'max {ey[m].max() * 100:.0f} cm | |steer action| p90 {np.percentile(a[m], 90):.2f} max {a[m].max():.2f} | ey drift in 0.4 s p99 '
               f'{np.percentile(drift[m], 99) * 100:.0f} cm, runs with a drift > 30 cm: {int(big.any(0).sum())}')
print(f'{tag}: ' + ' || '.join(out))
