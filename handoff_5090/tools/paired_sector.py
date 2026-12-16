#!/usr/bin/env python3
'''(5090 12/17 06:50, NEWS 06:24 ask 3) PAIRED sector time A vs B from two lap5_traj_lock dumps made with the same seed / config (same env index = same
episode draw): per (env, lap) where both cars complete the sector, dt = A - B.  Prints n, median / mean dt, share of pairs where A is faster, and bootstrap
95 % CI of the mean.   python paired_sector.py <l1207 course.npz> A.npz B.npz [s0 s1] [skip_lap1]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
s0, s1 = (float(sys.argv[4]), float(sys.argv[5])) if len(sys.argv) > 5 else (4.8, 16.9)
skip1 = len(sys.argv) > 6 and sys.argv[6] == '1'


def secs(path):
    D = np.load(path); tr = D['tr']; o = {}
    for e in range(tr.shape[1]):
        q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
        if len(q) < 50:
            continue
        x, y, el = q[:, 0].astype(float), q[:, 1].astype(float), q[:, 3].astype(float)
        j = np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1); si = srl[j]
        lap = np.cumsum(np.r_[0, np.diff(si) < -20])
        for l in range(lap[-1] + 1):
            z = np.nonzero((lap == l) & (si >= s0) & (si < s1))[0]
            if len(z) > 3 and si[z].min() < s0 + 0.4 and si[z].max() > s1 - 0.4:
                o[(e, l)] = el[z[-1]] - el[z[0]]
    return o


A, B = secs(sys.argv[2]), secs(sys.argv[3])
keys = sorted(k for k in set(A) & set(B) if not (skip1 and k[1] == 0))
d = np.array([A[k] - B[k] for k in keys])
rng = np.random.default_rng(0)
bs = np.array([rng.choice(d, len(d)).mean() for _ in range(2000)])
print(f's {s0}-{s1}{" (laps 2+)" if skip1 else ""}: pairs {len(d)} | A med {np.median([A[k] for k in keys]):.3f} B med {np.median([B[k] for k in keys]):.3f} | '
      f'dt A-B median {np.median(d):+.3f} mean {d.mean():+.3f} (95% CI {np.percentile(bs, 2.5):+.3f} .. {np.percentile(bs, 97.5):+.3f}) | A faster in '
      f'{(d < 0).mean() * 100:.0f} %')
