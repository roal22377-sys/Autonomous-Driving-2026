#!/usr/bin/env python3
'''(5090 12/17 05:20, NEWS 05:05 job 1) hairpin signature of a lap5_traj_lock dump (flying laps 2-5) vs the car 53 table (NEWS 04:45):
bin times (0.8 m bins s 5.6-6.4 / 6.4-7.2 / 8.0-8.8 / 8.8-9.6 / 9.6-10.4, medians) and v / d / steer at s 8.0 8.4 8.8 9.2 9.6 10.0.
    python job1_fit.py <l1207 course.npz> dump.npz [label]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
tx = np.gradient(rl[:, 0]); ty = np.gradient(rl[:, 1]); nn = np.hypot(tx, ty); nx, ny = -ty / nn, tx / nn
BINS = [(5.6, 6.4), (6.4, 7.2), (8.0, 8.8), (8.8, 9.6), (9.6, 10.4)]; PTS = [8.0, 8.4, 8.8, 9.2, 9.6, 10.0]
CAR = dict(bins=[0.206, 0.235, 0.354, 0.541, 0.264], v=[2.35, 2.12, 1.70, 1.52, 2.22, 2.78], d=[-0.01, -0.02, 0.04, -0.03, -0.04, -0.09], st=[0.50, 0.50, 0.50, 0.31, -0.24, -0.49])
D = np.load(sys.argv[2]); tr = D['tr']
bt = {b: [] for b in BINS}; pv = {p: [] for p in PTS}; pd = {p: [] for p in PTS}; ps = {p: [] for p in PTS}
for e in range(tr.shape[1]):
    q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
    if len(q) < 200:
        continue
    x, y, v, t, st = (q[:, i].astype(float) for i in (0, 1, 2, 3, 5))
    i = np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1)
    s = srl[i]; d = (x - rl[i, 0]) * nx[i] + (y - rl[i, 1]) * ny[i]
    lap = np.cumsum(np.r_[0, np.diff(s) < -20])
    for l in range(1, min(lap.max(), 4) + 1):
        m = lap == l
        for b in BINS:
            z = np.nonzero(m & (s >= b[0]) & (s < b[1]))[0]
            if len(z) > 2 and s[z].min() < b[0] + 0.1 and s[z].max() > b[1] - 0.1:
                bt[b].append(t[z[-1]] - t[z[0]] + (t[1] - t[0]))
        for p in PTS:
            z = np.nonzero(m & (np.abs(s - p) < 0.1))[0]
            if len(z):
                pv[p].append(v[z].mean()); pd[p].append(d[z].mean()); ps[p].append(st[z].mean())
lab = sys.argv[3] if len(sys.argv) > 3 else ''
b_ = [np.median(bt[b]) if bt[b] else np.nan for b in BINS]
err = np.nansum(np.abs(np.array(b_) - CAR['bins']))
print(f'{lab:16s} bins ' + ' '.join(f'{x:.3f}' for x in b_) + f' (car ' + ' '.join(f'{x:.3f}' for x in CAR['bins']) + f') |sum err| {err:.3f} | v ' +
      ' '.join(f'{np.median(pv[p]):.2f}' for p in PTS) + ' | d ' + ' '.join(f'{np.median(pd[p]):+.2f}' for p in PTS) + ' | steer ' +
      ' '.join(f'{np.median(ps[p]):+.2f}' for p in PTS))
