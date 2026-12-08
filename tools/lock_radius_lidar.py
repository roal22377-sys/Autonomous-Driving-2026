'''Full-lock turning radius WITHOUT the localization: scan-to-scan ICP rotation (LiDAR only) between consecutive scans
while the steering command has been held at full lock >= 0.4 s. Radius = ICP translation / ICP rotation (LiDAR mount path).
usage: cd logs; python ../tools/lock_radius_lidar.py 1204_2001,1204_2304 1208_1601   (runs as in logs/run_<RUN>_extracted)
12/08: localization-based radii are biased in hairpins (noisy pose); use this LiDAR-only measure.'''
import sys, numpy as np, pandas as pd
from scipy.spatial import cKDTree

def pts(r, a0, da):
    a = a0 + da * np.arange(r.size)
    m = np.isfinite(r) & (r > 0.1) & (r < 8.0)
    p = np.stack([r[m] * np.cos(a[m]), r[m] * np.sin(a[m])], 1)
    return p[::2]

def icp(P, Q, it=25):
    '''align P (scan k+1) to Q (scan k): returns (theta, t) with Q ~ R P + t'''
    tree = cKDTree(Q); R = np.eye(2); t = np.zeros(2)
    for _ in range(it):
        X = P @ R.T + t
        d, j = tree.query(X)
        m = d < max(0.15, np.percentile(d, 80))
        A, B = X[m], Q[j[m]]
        ca, cb = A.mean(0), B.mean(0)
        H = (A - ca).T @ (B - cb)
        U, S, Vt = np.linalg.svd(H)
        Rd = Vt.T @ U.T
        if np.linalg.det(Rd) < 0: Vt[1] *= -1; Rd = Vt.T @ U.T
        td = cb - Rd @ ca
        R, t = Rd @ R, Rd @ t + td
        if np.linalg.norm(td) < 1e-4 and abs(np.arctan2(Rd[1, 0], Rd[0, 0])) < 1e-5: break
    return np.arctan2(R[1, 0], R[0, 0]), t

for grp in sys.argv[1:]:
    res = {1: [], -1: []}
    for r in grp.split(','):
        d = pd.read_csv(f'run_{r}_extracted/driving.csv')
        d = d[d['mode'].astype(str).str.contains('auto', na=False)]
        t, st, v = d.t.values, d.cmd_steer.values, d.odom_speed.values
        lock = np.where(st > 0.49, 1, np.where(st < -0.49, -1, 0))
        held = np.zeros(len(t))
        for i in range(1, len(t)):
            held[i] = held[i-1] + (t[i]-t[i-1]) if (lock[i] != 0 and lock[i] == lock[i-1]) else 0.0
        z = np.load(f'run_{r}_extracted/scan.npz')
        ts, rg, a0, da = z['t'], z['ranges'], float(z['angle_min']), float(z['angle_increment'])
        k = np.searchsorted(t, ts)
        k = np.clip(k, 1, len(t) - 1)
        for i in range(len(ts) - 1):
            j = k[i]
            if lock[j] == 0 or held[j] < 0.4 or not (1.2 <= v[j] < 2.8): continue
            j2 = k[i + 1]
            if lock[j2] != lock[j]: continue
            dt = ts[i + 1] - ts[i]
            if not (0.015 < dt < 0.04): continue
            th, tr = icp(pts(rg[i + 1], a0, da), pts(rg[i], a0, da))
            if abs(th) < 1e-3: continue
            res[lock[j]].append((v[j], np.hypot(*tr) / dt, th / dt, np.hypot(*tr) / abs(th)))
    out = []
    for s in (1, -1):
        A = np.array(res[s])
        if len(A) == 0: continue
        sign_ok = np.mean(np.sign(A[:, 2]) == s)
        parts = []
        for lo, hi in ((1.2, 1.6), (1.6, 2.0), (2.0, 2.4), (2.4, 2.8)):
            q = A[(A[:, 0] >= lo) & (A[:, 0] < hi)]
            if len(q) > 10: parts.append(f'{lo}-{hi}: R {np.median(q[:, 3]):.2f} m (v_icp {np.median(q[:, 1]):.2f}, n {len(q)})')
        out.append(f'{"left" if s == 1 else "right"} (yaw sign ok {sign_ok*100:.0f}%): ' + ' | '.join(parts))
    print(grp); [print('   ' + o) for o in out]
