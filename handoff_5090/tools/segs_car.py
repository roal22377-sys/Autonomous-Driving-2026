'''(5090, 12/15 11:40) Car section times with the SAME segmentation as segs_sim_course.py (corners from tools/corner.py on the race
line): per section median over full laps 2.. of the auto run: time, speed in / min / out, seconds below 2 m/s, max speed.
usage: CARNEXT=... COURSE=Qualify1214_l1207 python segs_car.py RUN [RUN ...]   (RUN = 2236 -> logs/run_1214_2236_extracted)'''
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corner import corners, plan_time
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))
z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'carset', 'maps_real', os.environ.get('COURSE', 'Qualify1214_l1207') + '.npz'), allow_pickle=True)
P = z['raceline'].astype(float); vp = z['raceline_v'].astype(float); n = len(P)
ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; L = Ls[-1]
C = corners(vp, Ls); segs = []
for k, (s0, s1, vm) in enumerate(C):
    segs.append((f'C{k}', s0, s1)); segs.append((f'S{k}', s1, C[(k + 1) % len(C)][0] + (L if k + 1 == len(C) else 0)))
for run in sys.argv[1:]:
    d = pd.read_csv(f'{CN}/logs/run_{run if "_" in run else "1214_" + run}_extracted/driving.csv')
    d = d[d['mode'].astype(str).str.contains('auto', na=False) & (d.loc_valid > 0)].dropna(subset=['loc_x']).reset_index(drop=True)
    t, x, y, v = d.t.values - d.t.values[0], d.loc_x.values, d.loc_y.values, d.odom_speed.values
    idx = [int(np.argmin((P[:, 0] - x[0]) ** 2 + (P[:, 1] - y[0]) ** 2))]
    for a, b in zip(x[1:], y[1:]):
        w = (idx[-1] + np.arange(-10, 60)) % n; idx.append(int(w[np.argmin((P[w, 0] - a) ** 2 + (P[w, 1] - b) ** 2)]))
    sc = np.unwrap(Ls[np.array(idx)] / L * 2 * np.pi) * L / (2 * np.pi)
    sc = np.maximum.accumulate(sc)
    R = {}
    for lap in range(int(np.ceil(sc[0] / L)) + 1, int(sc[-1] // L)):
        for nm, s0, s1 in segs:
            A0, A1 = lap * L + s0, lap * L + s1
            if A1 > sc[-1]: continue
            ta, tb = np.interp(A0, sc, t), np.interp(A1, sc, t); mm = (t >= ta) & (t <= tb)
            if mm.sum() < 2: continue
            dtm = np.median(np.diff(t))
            R.setdefault(nm, []).append((tb - ta, plan_time(vp, Ls, s0, s1), np.interp(ta, t, v), v[mm].min(), np.interp(tb, t, v), np.sum(mm & (v < float(os.environ.get('VTH', '2.0')))) * dtm, v[mm].max()))
    print(f'== car run {run} ({len(R.get("C0", []))} laps)'); tot = [0, 0]
    for nm, s0, s1 in segs:
        if nm not in R: continue
        q = np.median(np.array(R[nm]), 0); tot[0] += q[0]; tot[1] += q[1]
        print(f'  {nm:3s} car {q[0]:.2f} plan {q[1]:.2f} (+{q[0] - q[1]:.2f}) | v in {q[2]:.2f} min {q[3]:.2f} out {q[4]:.2f} | <2 m/s {q[5]:.2f} s | max {q[6]:.2f}')
    print(f'  lap: car {tot[0]:.2f} plan {tot[1]:.2f}')
