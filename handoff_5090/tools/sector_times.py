#!/usr/bin/env python3
'''(5090 12/16 22:40, NEWS 22:00 slot 1) sector times in FIXED l1207 coordinates from lap5_traj_lock dumps: s 4-8.6 / 8.6-11 (hairpin exit, the sector that
separates the lines on the car) / 11-17.3 / total 4-17.3, medians over complete passes; + loop s 30-37 min signed offset (outside = negative for the left loop)
and runs finished.   python sector_times.py <l1207 course.npz> dump.npz [label]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
tx = np.gradient(rl[:, 0]); ty = np.gradient(rl[:, 1]); n = np.hypot(tx, ty); nx, ny = -ty / n, tx / n
D = np.load(sys.argv[2]); tr = D['tr']; ok = D['ok']
W = [(4.0, 8.6), (8.6, 11.0), (11.0, 17.3), (4.0, 17.3), (4.8, 16.9)]
out = {w: [] for w in W}; loop = []
for e in range(tr.shape[1]):
    q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
    if len(q) < 50:
        continue
    x, y, el = q[:, 0].astype(float), q[:, 1].astype(float), q[:, 3].astype(float)
    j = np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1); si = srl[j]
    d = (x - rl[j, 0]) * nx[j] + (y - rl[j, 1]) * ny[j]
    lap = np.cumsum(np.r_[0, np.diff(si) < -20])
    for l in range(lap[-1] + 1):
        for w in W:
            z = np.nonzero((lap == l) & (si >= w[0]) & (si < w[1]))[0]
            if len(z) > 3 and si[z].min() < w[0] + 0.4 and si[z].max() > w[1] - 0.4:
                out[w].append(el[z[-1]] - el[z[0]])
        z = (lap == l) & (si >= 30) & (si < 37)
        if z.sum() > 3:
            loop.append(d[z].min())
lab = sys.argv[3] if len(sys.argv) > 3 else sys.argv[2]
print(f'{lab}: finished {int(ok.sum())}/{len(ok)} | ' + ' | '.join(f's {a:g}-{b:g} {np.median(out[(a, b)]):.3f}' if out[(a, b)] else f's {a:g}-{b:g} -' for a, b in W)
      + (f' | loop s 30-37 min offset med {np.median(loop) * 100:+.0f} p10 {np.percentile(loop, 10) * 100:+.0f} cm' if loop else ''))
