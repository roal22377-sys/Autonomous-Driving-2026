#!/usr/bin/env python3
'''(5090 12/17 01:20, NEWS 01:35) share of ZONE steps (race-line s 4.8-16.9 of l1207) whose speed command the car node's VESC shaper changes,
replayed offline on lap5_traj_lock dumps (column 2 = wheel speed after the step, column 7 = raw policy speed action; same rule as tools/h2h_scen.py
shape=1: below 4.5 m/s a brake start holds cmd >= max(w - 0.7, prev - 0.3) for 0.3 s, then falls at <= 9 / 3 / 2 m/s^2 (w >= 3 / >= 1 / < 1);
re-arm when cmd > prev + 0.15; cmd > w + 0.1 passes). Changed = |shaped - cmd| > 0.02 m/s. Also counts drive -> brake reversals below 4 m/s
(cmd < w - 0.7 within 0.3 s after a drive command cmd > w + 0.1).
    python shaper_zone.py <l1207 course.npz> dump.npz [--vmax 8.0 --vmin 0.5]'''
import argparse
import numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('course'); ap.add_argument('dump')
ap.add_argument('--vmax', type=float, default=8.0); ap.add_argument('--vmin', type=float, default=0.5); ap.add_argument('--win', default='4.8,16.9')
a = ap.parse_args(); z0, z1 = (float(q) for q in a.win.split(','))
rl = np.load(a.course, allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
D = np.load(a.dump); tr = D['tr']; dt = float(D['dt']) if 'dt' in D.files else 0.02
mid, half = (a.vmax + a.vmin) / 2, (a.vmax - a.vmin) / 2
nz = nzc = nlow = nlowc = nrev = nzt = 0
for e in range(tr.shape[1]):
    q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
    if len(q) < 50:
        continue
    si = srl[np.argmin((q[:, 0, None] - rl[None, :, 0]) ** 2 + (q[:, 1, None] - rl[None, :, 1]) ** 2, 1)]
    on, t, prev, drv = False, 0.0, float(q[0, 2]), 9.0
    for i in range(1, len(q)):
        w = float(q[i - 1, 2]); cmd = mid + half * float(np.clip(q[i, 7], -1, 1))
        low = w < 4.5
        rearm = on and cmd > prev + 0.15
        on = on and not rearm and low
        start = low and not on and cmd < w - 0.05
        on = on or start
        t = 0.0 if start else t + dt
        sh = cmd
        if on and t < 0.3:
            sh = max(sh, max(w - 0.7, prev - 0.3))
        elif on:
            rate = 9.0 if w >= 3.0 else (3.0 if w >= 1.0 else 2.0)
            sh = max(sh, prev - rate * dt)
        up = cmd > w + 0.1
        if up:
            sh = cmd; on = False
        if not low:
            sh = cmd; on = False
        drv = 0.0 if (up and w < 4.0) else drv + dt
        rev = drv < 0.3 and cmd < w - 0.7 and w < 4.0
        prev = sh
        ch = abs(sh - cmd) > 0.02
        inz = z0 <= si[i] < z1
        if q.shape[1] >= 10:            # (01:45) car-parity shaper (h2h_scen shape=2): the in-sim lift column replaces the replay
            ch = float(q[i, 9]) > 0.02
            low = 0.15 <= w < 4.5
        nz += inz; nzc += inz and ch; nlow += low; nlowc += low and ch; nrev += rev and inz
        nzt += inz
print(f'shaper (offline replay): zone s {z0:g}-{z1:g} steps changed {100.0 * nzc / max(nz, 1):.2f} % ({nzc}/{nz}) | all steps < 4.5 m/s changed '
      f'{100.0 * nlowc / max(nlow, 1):.2f} % | drive->brake reversals in the zone {nrev} ({1000.0 * nrev / max(nzt, 1):.1f} per 1000 zone steps)')
