#!/usr/bin/env python3
'''(5090 12/17 00:20, NEWS 02:20 edge-case list) where do the runs of an h2h_trace_probe.py trace end in a wall / contact (race-line s of l1207, time,
speed, lateral offset, time since a scenario release)?   python crash_where.py <course.npz> trace.npz [label]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
z = np.load(sys.argv[2]); dt = float(z['dt'])
live, te, succ, ct = z['live'] > .5, z['te'] > .5, z['succ'] > .5, z['contact'] > .5
out = []
for e in range(live.shape[1]):
    t = np.nonzero(te[:, e] & live[:, e])[0]
    if not len(t):
        continue
    t = t[0]
    if succ[t, e]:
        continue
    x, y = z['x'][t, e], z['y'][t, e]; s = srl[np.argmin((rl[:, 0] - x) ** 2 + (rl[:, 1] - y) ** 2)]
    kind = 'CONTACT' if ct[t, e] else 'wall'
    sr = float(z['srel'][t, e]) if 'srel' in z.files else -1
    vmax = float(z['v'][max(0, t - 8):t + 1, e].max())
    out.append(f'{kind} s {s:.1f} t {t * dt:.1f}s v {vmax:.1f} ey {z["ey"][t, e]:+.2f}' + (f' rel {sr:.1f}s' if sr >= 0 else ''))
lab = sys.argv[3] if len(sys.argv) > 3 else sys.argv[2]
print(f'{lab}: {len(out)} ends: ' + ' | '.join(out))
