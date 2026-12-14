'''Lap split into segments (corners = plan v < 4 m/s, straights between). Per segment: real time vs plan time, entry v,
min v, exit v, time below 2 m/s. Laps 2..(2+N) of a session (lap 1 = standing start).'''
import sys, numpy as np
sys.path.insert(0, '/tmp/claude-1000/s/822700645467/scratchpad')
from corner import load, corners, plan_time
course = 'Qualify1213_l1207'
N = int(sys.argv[2]) if len(sys.argv) > 2 else 5
for run in sys.argv[1].split(','):
    a, sc, P, vp, Ls, L = load(run, course)
    t = a.t.values; v = a.odom_speed.values; cm = a.agent_speed.values
    C = corners(vp, Ls)
    # segments: corner k, then straight to corner k+1
    segs = []
    for k, (s0, s1, vm) in enumerate(C):
        segs.append((f'C{k}', s0, s1, vm))
        n0 = C[(k + 1) % len(C)][0] + (L if k + 1 == len(C) else 0)
        segs.append((f'S{k}', s1, n0, None))
    laps = list(range(int(np.ceil(sc[0] / L)) + 1, int(sc[-1] // L)))[:N]
    R = {}
    for lap in laps:
        for nm, s0, s1, vm in segs:
            A0, A1 = lap * L + s0, lap * L + s1
            if A1 > sc[-1]: continue
            ta, tb = np.interp(A0, sc, t), np.interp(A1, sc, t)
            m = (t >= ta) & (t <= tb)
            if m.sum() < 3: continue
            dt = np.r_[np.diff(t[m]), 0]
            R.setdefault(nm, []).append((tb - ta, plan_time(vp, Ls, s0, s1), np.interp(ta, t, v), v[m].min(), np.interp(tb, t, v),
                                         np.sum(dt[v[m] < 2.0]), cm[m].min(), v[m].max()))
    print(f'== {run} laps {laps[0]}-{laps[-1]} (median)')
    tot = [0, 0]
    for nm, s0, s1, vm in segs:
        if nm not in R: continue
        q = np.median(np.array(R[nm]), 0); tot[0] += q[0]; tot[1] += q[1]
        extra = f'plan min {vm:.2f}' if vm is not None else f'max v {q[7]:.2f}'
        print(f'  {nm:3s} s {s0:5.1f}-{s1:5.1f} ({s1 - s0:4.1f} m, {extra}): real {q[0]:.2f} plan {q[1]:.2f} (+{q[0] - q[1]:.2f}) | v in {q[2]:.2f} min {q[3]:.2f} out {q[4]:.2f} | <2 m/s {q[5]:.2f} s | model min cmd {q[6]:.2f}')
    print(f'  lap: real {tot[0]:.2f} plan {tot[1]:.2f} (+{tot[0] - tot[1]:.2f})')
