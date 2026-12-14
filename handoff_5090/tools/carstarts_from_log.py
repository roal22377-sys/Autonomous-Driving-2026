'''(5090) Car apex states (x, y, yaw, v, delta, corner) from a Qualify1214 run log, same format as data/carstarts_q14_2103.npz:
for every pass near the C0 / C1 / C3 apex (within 1.2 m of PLACES), the states at the minimum-speed sample and +-0.1 / 0.2 s.
delta = commanded steering (cmd_steer), as in the 2103 file. usage: CARNEXT=... python carstarts_from_log.py 2126 out.npz'''
import os, sys, json, numpy as np, pandas as pd
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext')); run, out = sys.argv[1], sys.argv[2]
PL = json.loads(os.environ.get('PLACES14', '{"C0": [9.03, 3.94], "C1": [-8.56, 4.32], "C3": [-8.26, -0.16]}'))
d = pd.read_csv(f'{CN}/logs/run_1214_{run}_extracted/driving.csv')
a = d[d['mode'].astype(str).str.contains('auto', na=False) & (d.loc_valid > 0)].dropna(subset=['loc_x']).reset_index(drop=True)
t, x, y, yaw, v, st = (a[c].values for c in ('t', 'loc_x', 'loc_y', 'loc_yaw', 'odom_speed', 'cmd_steer'))
R = {k: [] for k in ('x', 'y', 'yaw', 'v', 'delta', 'corner')}
for ci, (name, pl) in enumerate(PL.items()):
    near = np.flatnonzero(np.hypot(x - pl[0], y - pl[1]) < 1.2)
    for p in (np.split(near, np.flatnonzero(np.diff(near) > 20) + 1) if len(near) else []):
        if len(p) < 5: continue
        k = p[np.argmin(v[p])]
        for off in (-0.2, -0.1, 0.0, 0.1, 0.2):
            j = int(np.argmin(np.abs(t - (t[k] + off))))
            for kk, val in zip(('x', 'y', 'yaw', 'v', 'delta', 'corner'), (x[j], y[j], yaw[j], v[j], np.clip(st[j], -0.5, 0.5), ci)):
                R[kk].append(val)
np.savez(out, **{k: np.array(vv, dtype=float) for k, vv in R.items()})
print(out, len(R['x']), 'states; per corner', {n: int(np.sum(np.array(R['corner']) == i)) for i, n in enumerate(PL)}, 'v median', np.round(np.median(R['v']), 2))
