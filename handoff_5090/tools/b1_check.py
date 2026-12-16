#!/usr/bin/env python3
'''(5090 12/16 21:25, NEWS 21:05 B1) loop behaviour after a race-mode hold / stop-and-go vs a clean pass, from h2h_trace_probe.py traces
(run through tools/h2h_scen.py with hold= / sg=; 'srel' = time since the release, -1 = none).
For every run: the FIRST pass through the loop (race-line s 30-41) after the release (control: the first loop pass after 15 s of driving):
min speed, max signed lateral offset ey (+ = left = the loop's inside), and whether the run crashed (wall) within 8 s after the release.
    python b1_check.py <course.npz> <trace.npz> [more traces ...]'''
import sys
import numpy as np

rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
for f in sys.argv[2:]:
    z = np.load(f); dt = float(z['dt'])
    x, y = z['x'], z['y']
    s = srl[np.argmin((x[..., None] - rl[None, None, :, 0]) ** 2 + (y[..., None] - rl[None, None, :, 1]) ** 2, -1)]
    live, te, succ, ct, srel, v, ey = (z[k] for k in ('live', 'te', 'succ', 'contact', 'srel', 'v', 'ey'))
    T, N = v.shape
    vmin, eymax, crash8, crash_loop, nrel = [], [], 0, 0, 0
    for e in range(N):
        rel = np.nonzero(srel[:, e] == 0)[0]
        t0 = rel[0] if len(rel) else int(15.0 / dt)
        if len(rel):
            nrel += 1
        lv = live[:, e] > 0.5
        wall = (te[:, e] > 0.5) & (succ[:, e] < 0.5) & (ct[:, e] < 0.5) & lv
        if len(rel) and wall[t0:t0 + int(8.0 / dt)].any():
            crash8 += 1
        idx = np.arange(t0, T)
        inl = idx[(s[t0:, e] >= 30.0) & (s[t0:, e] < 41.0) & lv[t0:]]
        if len(inl) == 0:
            continue
        # first contiguous pass
        br = np.nonzero(np.diff(inl) > 5)[0]
        p = inl[:br[0] + 1] if len(br) else inl
        vmin.append(v[p, e].min()); eymax.append(ey[p, e].max())
        if wall[p[0]:p[-1] + 2].any():
            crash_loop += 1
    vmin, eymax = np.array(vmin), np.array(eymax)
    print(f'{f.split("/")[-1]}: runs {N}, released {nrel}, loop passes {len(vmin)} | crash within 8 s of the release {crash8} | crash in that loop pass '
          f'{crash_loop} | loop vmin med {np.median(vmin):.2f} p10 {np.percentile(vmin, 10):.2f} m/s | max ey (+ inside) med {np.median(eymax) * 100:.0f} '
          f'p90 {np.percentile(eymax, 90) * 100:.0f} cm')
