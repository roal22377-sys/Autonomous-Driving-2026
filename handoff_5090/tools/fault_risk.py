'''(5090, 12/15 13:35) FAULT-RISK + C0-ENTRY diagnostic (NEWS 13:15 / 13:22) from lap5_traj_lock dumps that carry the raw policy actions
(TR cols 7 = steer action, 8 = speed action; speed command = 4.25 + 3.75 a). Per hairpin entry (C0 / C1 / C3, laps 2..):
  - DROP: the largest fall of the speed COMMAND within 0.2 s while the car is at 2.5 < v < 3.5 m/s (above the car's slew_low_v 2.5, so
    nothing limits the step; the 1305 fault: 2.93 -> 1.12 m/s in 0.2 s at v 3.4 -> 2.8). Reported: median and p90 over passes and the
    share of passes with a drop > 1.0 / > 1.5 m/s.
  - C0 turn-in: speed when the wheel first reaches 90 % of full lock on the C0 entry, and how far (race-line arc) before the C0 corner
    start that happens (negative = after the start). 1311 crash: full lock only at 2.65 m/s.
usage: COURSE=Qualify1214_l1207 python fault_risk.py dump_0.npz [...]'''
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corner import corners
z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'carset', 'maps_real', os.environ.get('COURSE', 'Qualify1214_l1207') + '.npz'), allow_pickle=True)
P = z['raceline'].astype(float); vp = z['raceline_v'].astype(float); n = len(P)
ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; L = Ls[-1]
C = corners(vp, Ls)
CIS = (0, 1, 3) if len(C) == 4 else tuple(range(len(C)))   # Qualify1214: the 3 left hairpins; other courses (Final1215S: 3 corners): every corner
for f in sys.argv[1:]:
    D = np.load(f); tr = D['tr']; dt = float(D['dt'])
    if tr.shape[2] < 9:
        print(f'{os.path.basename(f)}: no action columns (old dump)'); continue
    k2 = max(1, int(round(0.2 / dt)))
    drops = {ci: [] for ci in CIS}; vlock, dlock = [], []
    for e in range(tr.shape[1]):
        x, y, v, el, dn, st, lk, a0, a1 = tr[:, e].T; m = dn < 0.5
        x, y, v, st, lk, a1 = x[m], y[m], v[m], st[m], lk[m], a1[m]
        if len(x) < 50: continue
        cmd = 4.25 + 3.75 * a1
        idx = [int(np.argmin((P[:, 0] - x[0]) ** 2 + (P[:, 1] - y[0]) ** 2))]
        for a, b in zip(x[1:], y[1:]):
            w = (idx[-1] + np.arange(-10, 60)) % n; idx.append(int(w[np.argmin((P[w, 0] - a) ** 2 + (P[w, 1] - b) ** 2)]))
        sc = np.maximum.accumulate(np.unwrap(Ls[np.array(idx)] / L * 2 * np.pi) * L / (2 * np.pi))
        for lap in range(int(np.ceil(sc[0] / L)) + 1, int(sc[-1] // L) + 1):
            for ci in CIS:
                s0, s1, _ = C[ci]; A0 = lap * L + s0
                if A0 > sc[-1]: continue
                w = np.flatnonzero((sc >= A0 - 6.0) & (sc <= A0 + 1.0))       # entry window: 6 m before to 1 m after the corner start
                if len(w) < k2 + 2: continue
                best = 0.0
                for i in w:
                    if 2.5 < v[i] < 3.5 and i + k2 < len(cmd):
                        best = max(best, cmd[i] - cmd[i:i + k2 + 1].min())
                drops[ci].append(best)
                if ci == 0:
                    w2 = np.flatnonzero((sc >= A0 - 6.0) & (sc <= A0 + 4.0))
                    full = w2[np.abs(st[w2]) >= 0.9 * lk[w2]]
                    if len(full):
                        vlock.append(v[full[0]]); dlock.append(A0 - sc[full[0]])
    cells = []
    for ci in CIS:
        d = np.array(drops[ci])
        if len(d):
            cells.append(f'C{ci} drop med {np.median(d):.2f} p90 {np.percentile(d, 90):.2f} m/s, >1.0 {100 * np.mean(d > 1.0):.0f} % >1.5 {100 * np.mean(d > 1.5):.0f} % (n {len(d)})')
    print(f'{os.path.basename(f)}: ' + ' | '.join(cells) + (f' | C0 full lock at v {np.median(vlock):.2f} m/s (p90 {np.percentile(vlock, 90):.2f}), {np.median(dlock):+.2f} m before C0 start' if vlock else ''))
