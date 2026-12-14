'''Car-log check for the 5090 trainer (12/14): what tonight's / tomorrow's car sessions say about the sim settings.
usage: CARNEXT=~/ad_carnext python handoff_5090/tools/car_check.py 1214_2130 [1214_2145 ...] [--course Qualify1213_l1207]
(git -C $CARNEXT pull first: the team pushes logs as logs/run_MMDD_HHMM_extracted on branch claude/1205-car-next)
Prints per session: laps, sections vs plan (C0 S-hairpin after the main straight, C1 / C3 left hairpins, C2 right S),
braking (what the model asks vs what the wheels do), full-lock radius by side while braking / steady / accelerating,
time below 2 m/s, VESC faults. Compare with the reference numbers in PLAN_5090.md section 3 / docs/debate_1214.'''
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corner import load, corners, plan_time

ap = argparse.ArgumentParser()
ap.add_argument('runs', nargs='+'); ap.add_argument('--course', default='Qualify1213_l1207'); ap.add_argument('--laps', type=int, default=20)
a = ap.parse_args()
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))
for run in a.runs:
    try:
        A, sc, P, vp, Ls, L = load(run, a.course)
    except Exception as e:
        print(f'== {run}: cannot load ({e})'); continue
    t = A.t.values; v = A.odom_speed.values; g = A.agent_speed.values; st = A.cmd_steer.values
    yaw = np.unwrap(A.loc_yaw.values); r = (np.interp(t + 0.1, t, yaw) - np.interp(t - 0.1, t, yaw)) / 0.2
    ac = (np.interp(t + 0.1, t, v) - np.interp(t - 0.1, t, v)) / 0.2
    C = corners(vp, Ls)
    segs = []
    for k, (s0, s1, _) in enumerate(C):
        segs.append((f'C{k}', s0, s1)); segs.append((f'S{k}', s1, C[(k + 1) % len(C)][0] + (L if k + 1 == len(C) else 0)))
    laps = list(range(int(np.ceil(sc[0] / L)), int(sc[-1] // L)))[:a.laps]
    print(f'== {run} ({a.course}): {len(laps)} laps')
    rows = []
    for lap in laps:
        ta, tb = np.interp(lap * L, sc, t), np.interp((lap + 1) * L, sc, t)
        m = (t >= ta) & (t < tb); dt = np.r_[np.diff(t), 0]
        sec = []
        for nm, s0, s1 in segs:
            t0, t1 = np.interp(lap * L + s0, sc, t), np.interp(lap * L + s1, sc, t); sec.append(t1 - t0)
        rows.append([tb - ta] + sec + [np.sum(dt[m & (v < 2.0)])])
    R = np.array(rows)
    if R.ndim != 2 or len(R) == 0:
        print('  no complete lap (localized) in this session'); continue
    names = [s[0] for s in segs]
    plan = [plan_time(vp, Ls, s0, s1) for _, s0, s1 in segs]
    print('  lap times      ' + ' '.join(f'{x:.2f}' for x in R[:, 0]))
    print('  sections (median laps 2+; plan) ' + ' | '.join(f'{n} {np.median(R[1:, i + 1]) if len(R) > 1 else np.nan:.2f} ({p:.2f})' for i, (n, p) in enumerate(zip(names, plan))))
    print('  time < 2 m/s per lap  ' + ' '.join(f'{x:.1f}' for x in R[:, -1]))
    # braking from top speed: model request vs wheel decel
    tt = np.arange(t[0], t[-1], 0.02); V = np.interp(tt, t, v); G = np.interp(tt, t, g)
    ev = np.flatnonzero((V[:-1] >= 7.0) & (V[1:] < 7.0)); bk = []
    for i in ev:
        j0 = max(0, i - 60); s_ = j0 + np.argmax(G[j0:i + 40] < V[j0:i + 40] - 0.5)
        e_ = s_ + np.argmax(V[s_:] < 4.0); eg = s_ + np.argmax(G[s_:] < 4.0)
        if e_ > s_:
            bk.append(((V[s_] - V[e_]) / (tt[e_] - tt[s_]), (G[s_] - 4.0) / max(tt[eg] - tt[s_], 0.02)))
    if bk:
        B = np.array(bk); print(f'  braking from top speed ({len(B)}): wheels {np.median(B[:, 0]):.1f} m/s^2, model asks {np.median(B[:, 1]):.1f} m/s^2')
    held = np.ones(len(t), bool)
    for lag in (0.0, 0.1, 0.2, 0.25):
        held &= np.abs(np.interp(t - lag, t, st)) >= 0.45
    out = []
    for sgn, nm in ((1, 'L'), (-1, 'R')):
        base = held & (np.sign(st) == sgn) & (v > 1.6) & (v < 2.6) & (np.abs(r) > 0.3)
        q = [np.median(v[m_] / np.abs(r[m_])) if m_.sum() >= 5 else np.nan for m_ in (base & (ac < -1.0), base & (np.abs(ac) < 0.5), base & (ac > 0.8))]
        out.append(f'{nm} {q[0]:.2f}/{q[1]:.2f}/{q[2]:.2f}')
    print('  full-lock radius 1.6-2.6 m/s (brake/steady/accel) ' + ' | '.join(out))
    f = f'{CN}/logs/run_{run}_extracted/sensors_core.csv'
    if os.path.exists(f):
        s = pd.read_csv(f, usecols=['t', 'state.fault_code']); fc = s['state.fault_code'].fillna(0).values
        print(f'  VESC fault onsets: {int(np.sum((fc[1:] != 0) & (fc[:-1] == 0)))}')
