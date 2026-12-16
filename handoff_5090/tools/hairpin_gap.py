#!/usr/bin/env python3
'''(5090 12/16 17:25, NEWS 17:10) HAIRPIN wall gap from lap5_traj_lock dumps (TRAJ_DUMP=...): per pass (trial x lap) through a race-line arc window
(default s 8-10 = hairpin, NEWS 17:10 "no wall < 5 cm at s 8-10"), the smallest BODY gap = distance from the car's footprint (the sim's 8 footprint
points, length_f 0.19 + overhang 0.10 in front, 0.31 behind, half width 0.15; heading from the path) to the nearest wall cell, and the CENTRE
gap (cargap.py convention, car centre to wall). Prints min / p1 / p10 / median of the per-pass minimum in cm and how many passes go below --thr.
    python hairpin_gap.py <maps_real/Final1215L_l1207.npz> dump_*.npz [--win 8,10] [--thr 5]'''
import argparse
import numpy as np
from scipy.ndimage import distance_transform_edt, map_coordinates

ap = argparse.ArgumentParser(); ap.add_argument('track'); ap.add_argument('dumps', nargs='+')
ap.add_argument('--win', default='8,10'); ap.add_argument('--thr', type=float, default=5.0)
a = ap.parse_args(); w0, w1 = (float(q) for q in a.win.split(','))
d = np.load(a.track, allow_pickle=True); rl = d['raceline'].astype(float); res = float(d['resolution']); ox, oy = d['origin'][:2]
dt = distance_transform_edt(d['occupancy'] > 0.5) * res
s = np.r_[0, np.cumsum(np.hypot(*(np.roll(rl, -1, 0) - rl).T))[:-1]]
FU = np.array([0.29, 0.29, 0.0, 0.0, -0.31, -0.31, 0.29, -0.31]); FV = np.array([-0.15, 0.15, -0.15, 0.15, -0.15, 0.15, 0.0, 0.0])
g = lambda x, y: map_coordinates(dt, [(y - oy) / res - .5, (x - ox) / res - .5], order=1)   # noqa: E731
body, cent = [], []
hs_t, rb_all, rb_610, vmin = [], [], [], []      # (18:35, NEWS 18:25 / 18:35 P24) hairpin + S metrics
for f in a.dumps:
    D = np.load(f); tr = D['tr']; k3 = max(1, int(round(0.3 / float(D['dt'])))) if 'dt' in D.files else 15
    for e in range(tr.shape[1]):
        q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
        if len(q) < 200:
            continue
        x, y = q[:, 0].astype(float), q[:, 1].astype(float)
        si = s[np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1)]
        lap = np.cumsum(np.r_[0, np.diff(si) < -20])
        i2 = np.minimum(np.arange(len(x)) + 2, len(x) - 1); i0 = np.maximum(np.arange(len(x)) - 2, 0)
        yaw = np.arctan2(y[i2] - y[i0], x[i2] - x[i0]); c, sn = np.cos(yaw), np.sin(yaw)
        px = x[:, None] + c[:, None] * FU[None] - sn[:, None] * FV[None]; py = y[:, None] + sn[:, None] * FU[None] + c[:, None] * FV[None]
        gb = g(px.ravel(), py.ravel()).reshape(px.shape).min(1); gc = g(x, y)
        for l in range(0, lap[-1] + 1):
            z = (lap == l) & (si >= w0) & (si < w1)
            if z.sum() > 3:
                body.append(100 * gb[z].min()); cent.append(100 * gc[z].min())
            zh = (lap == l) & (si >= 4.0) & (si < 17.3)
            if zh.sum() > 10 and si[zh].min() < 4.5 and si[zh].max() > 16.8:
                ii = np.nonzero(zh)[0]
                hs_t.append(float(q[ii[-1], 3] - q[ii[0], 3]))
                z8 = (lap == l) & (si >= 8.0) & (si < 10.0)
                if z8.sum() > 0:
                    vmin.append(float(q[z8, 2].min()))
                if q.shape[1] >= 9:                     # re-brake = speed command falls >= 1 m/s within 0.3 s while below 5.5 m/s
                    cmd = 4.25 + 3.75 * q[:, 8].astype(float)
                    for zz, out in ((zh, rb_all), ((lap == l) & (si >= 6.0) & (si < 10.0), rb_610)):
                        jj = np.nonzero(zz)[0]; nrb = 0; t = 0
                        while t < len(jj):
                            i_ = jj[t]; j_ = min(i_ + k3, len(cmd) - 1)
                            if cmd[i_] < 5.5 and cmd[i_] - cmd[i_:j_ + 1].min() >= 1.0:
                                nrb += 1; t += k3
                            else:
                                t += 1
                        out.append(nrb)
body, cent = np.array(body), np.array(cent)
if len(body) == 0:
    print(f'hairpin s {w0:g}-{w1:g}: no passes'); raise SystemExit
pc = lambda v: ' / '.join('%.1f' % x for x in [v.min(), *np.percentile(v, [1, 10, 50])])   # noqa: E731
print(f'hairpin s {w0:g}-{w1:g}: body gap min/p1/p10/med {pc(body)} cm, passes < {a.thr:g} cm {int((body < a.thr).sum())}/{len(body)} | '
      f'centre gap {pc(cent)} cm' + (f' | P24 s 4-17.3 med {np.median(hs_t):.2f} s (n {len(hs_t)}), re-brakes/lap {np.mean(rb_all):.2f} (s 6-10 {np.mean(rb_610):.2f}), '
                                     f'vmin s 8-10 med {np.median(vmin):.2f} m/s' if hs_t and rb_all else ''), flush=True)
