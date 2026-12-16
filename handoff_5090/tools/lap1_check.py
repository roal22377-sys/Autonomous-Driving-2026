#!/usr/bin/env python3
'''(5090 12/17 05:05, NEWS 04:30 acceptance) from lap5_traj_lock dumps: LAP 1 (standing start) vs flying laps 2-5 in the hairpin entry s 6-8 (mean speed and
min body clearance) and the last corner s 41-48 body clearance (min / p1 / median of the per-pass minima, cm).   python lap1_check.py <course.npz> dump.npz'''
import sys
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates
d = np.load(sys.argv[1], allow_pickle=True); rl = d['raceline'].astype(float); res = float(d['resolution']); ox, oy = d['origin'][:2]
dt = distance_transform_edt(d['occupancy'] > 0.5) * res
s = np.r_[0, np.cumsum(np.hypot(*(np.roll(rl, -1, 0) - rl).T))[:-1]]
FU = np.array([0.29, 0.29, 0.0, 0.0, -0.31, -0.31, 0.29, -0.31]); FV = np.array([-0.15, 0.15, -0.15, 0.15, -0.15, 0.15, 0.0, 0.0])
g = lambda x, y: map_coordinates(dt, [(y - oy) / res - .5, (x - ox) / res - .5], order=1)   # noqa: E731
v1, vf, c1, cf, last = [], [], [], [], []
tr = np.load(sys.argv[2])['tr']
for e in range(tr.shape[1]):
    q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
    if len(q) < 200:
        continue
    x, y, v = q[:, 0].astype(float), q[:, 1].astype(float), q[:, 2].astype(float)
    si = s[np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1)]
    lap = np.cumsum(np.r_[0, np.diff(si) < -20])
    i2 = np.minimum(np.arange(len(x)) + 2, len(x) - 1); i0 = np.maximum(np.arange(len(x)) - 2, 0)
    yaw = np.arctan2(y[i2] - y[i0], x[i2] - x[i0]); c, sn = np.cos(yaw), np.sin(yaw)
    gb = g((x[:, None] + c[:, None] * FU - sn[:, None] * FV).ravel(), (y[:, None] + sn[:, None] * FU + c[:, None] * FV).ravel()).reshape(len(x), 8).min(1)
    for l in range(lap.max() + 1):
        z = (lap == l) & (si >= 6.0) & (si < 8.0); z5 = (lap == l) & (si >= 5.0) & (si < 8.0)
        if z.sum() > 3:
            (v1 if l == 0 else vf).append(v[z].mean())
            (c1 if l == 0 else cf).append(100 * gb[z5].min())
        zl = (lap == l) & (si >= 41.0) & (si < 48.0)
        if zl.sum() > 3:
            last.append(100 * gb[zl].min())
v1, vf, c1, cf, last = (np.array(a) for a in (v1, vf, c1, cf, last))
print(f'lap 1 (standing) s 6-8: mean speed med {np.median(v1):.2f} vs flying {np.median(vf):.2f} m/s (delta {np.median(v1) - np.median(vf):+.2f}); '
      f'body clearance s 5-8 lap 1 min / p10 / med {c1.min():.1f} / {np.percentile(c1, 10):.1f} / {np.median(c1):.1f} cm vs flying {cf.min():.1f} / {np.percentile(cf, 10):.1f} / '
      f'{np.median(cf):.1f} | last corner s 41-48 body min / p1 / med {last.min():.1f} / {np.percentile(last, 1):.1f} / {np.median(last):.1f} cm')
