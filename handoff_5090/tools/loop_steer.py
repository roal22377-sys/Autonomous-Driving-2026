#!/usr/bin/env python3
'''(5090 12/17 06:40, NEWS 06:24 / Codex r199) car-likeness screen from lap5_traj_lock dumps (same seeds): mean steering angle (state, rad) and speed in the
loop s 33-35.5 and the loop entry s 29-32 over flying laps, per checkpoint, and the difference to the reference dump (675@50M).
r199 rule: reject mean loop steering > 675 + 0.030 rad or loop-entry speed > 675 + 0.10 m/s.   python loop_steer.py <course.npz> REF.npz dump.npz [...]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]


def stats(f):
    tr = np.load(f)['tr']; st_l, ve, vl = [], [], []
    for e in range(tr.shape[1]):
        q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
        if len(q) < 200:
            continue
        s = srl[np.argmin((q[:, 0, None] - rl[None, :, 0]) ** 2 + (q[:, 1, None] - rl[None, :, 1]) ** 2, 1)]
        lap = np.cumsum(np.r_[0, np.diff(s) < -20])
        m = (lap >= 1)
        z = m & (s >= 33.0) & (s < 35.5); z2 = m & (s >= 29.0) & (s < 32.0)
        if z.sum():
            st_l.append(q[z, 5].mean()); vl.append(q[z, 2].mean())
        if z2.sum():
            ve.append(q[z2, 2].mean())
    return np.mean(st_l), np.mean(ve), np.mean(vl)


r = stats(sys.argv[2])
print(f'ref {sys.argv[2].split("/")[-1][:16]}: loop steer {r[0]:.3f} rad, entry v {r[1]:.2f}, loop v {r[2]:.2f}')
for f in sys.argv[3:]:
    a = stats(f)
    ok = (a[0] - r[0] <= 0.030) and (a[1] - r[1] <= 0.10)
    print(f'{f.split("/")[-1][:16]:16s} loop steer {a[0]:.3f} ({a[0] - r[0]:+.3f}) | entry v {a[1]:.2f} ({a[1] - r[1]:+.2f}) | loop v {a[2]:.2f} ({a[2] - r[2]:+.2f}) | r199 {"PASS" if ok else "FAIL"}')
