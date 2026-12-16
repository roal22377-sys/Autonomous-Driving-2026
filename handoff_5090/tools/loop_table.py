#!/usr/bin/env python3
'''(5090 12/17 02:10, NEWS 02:15 r194 ask 1) car-style loop table from lap5_traj_lock dumps: per race-line s bin (l1207 coordinates, as the car's h2h csv
ego_s) the median signed lateral offset d (+ = left of the line; the loop is a left turn, so negative = wide) and speed v over laps 2-5 of every run,
plus the s 29-37.7 sector time median.   python loop_table.py <l1207 course.npz> dump.npz [label]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
tx = np.gradient(rl[:, 0]); ty = np.gradient(rl[:, 1]); nn = np.hypot(tx, ty); nx, ny = -ty / nn, tx / nn
BINS = [(29, 31), (31, 32), (32, 33), (33, 34), (34, 35.5), (35.5, 37.7)]
D = np.load(sys.argv[2]); tr = D['tr']
acc = {b: ([], []) for b in BINS}; sect = []; entry = []; lsteer = []; lentry = []
REF_STEER, REF_ENTRY = 0.345, 6.21   # (06:45, Codex r199 screen) 675@50M in this keeper-identical eval: mean steer s 33-35.5, mean speed s 29-32 (flying laps)
for e in range(tr.shape[1]):
    q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
    if len(q) < 200:
        continue
    x, y, v, t = q[:, 0].astype(float), q[:, 1].astype(float), q[:, 2].astype(float), q[:, 3].astype(float)
    i = np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1)
    s = srl[i]; d = (x - rl[i, 0]) * nx[i] + (y - rl[i, 1]) * ny[i]
    lap = np.cumsum(np.r_[0, np.diff(s) < -20])
    for l in range(1, lap.max() + 1):           # laps 2.. (lap index 0 = the standing start)
        if l > 4:
            break
        m = lap == l
        for b in BINS:
            z = m & (s >= b[0]) & (s < b[1])
            if z.sum() > 0:
                acc[b][0].append(np.median(d[z])); acc[b][1].append(np.median(v[z]))
        zs = m & (s >= 33.0) & (s < 35.5); ze = m & (s >= 29.0) & (s < 32.0)
        if zs.sum():
            lsteer.append(q[zs, 5].mean())
        if ze.sum():
            lentry.append(v[ze].mean())
        z = m & (s >= 29) & (s < 37.7)
        if z.sum() > 10 and s[z].min() < 29.3 and s[z].max() > 37.4:
            ii = np.nonzero(z)[0]; sect.append(t[ii[-1]] - t[ii[0]])
lab = sys.argv[3] if len(sys.argv) > 3 else sys.argv[2].split('/')[-1]
print(f'{lab}: ' + ' | '.join(f's {a:g}-{b:g} {np.median(acc[(a, b)][0]):+.2f} / {np.median(acc[(a, b)][1]):.2f}' for a, b in BINS)
      + f' | r199 steer {np.mean(lsteer) - REF_STEER:+.3f} entry {np.mean(lentry) - REF_ENTRY:+.2f} '
      + ('PASS' if (np.mean(lsteer) - REF_STEER <= 0.030 and np.mean(lentry) - REF_ENTRY <= 0.10) else 'FAIL')
      + f' | loop s 29-37.7 mean {np.mean(sect):.3f} med {np.median(sect):.3f} s (n {len(sect)})')
