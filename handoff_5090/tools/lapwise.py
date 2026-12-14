'''(5090) Lap-by-lap hairpin times (fade, P7) and braking onset before C0 / C1 (P2) from lap5_traj(_lock).py dumps.
Corners as in segs_sim.py (tools/corner.py on the course race line). Per lap 1..5: median corner time and median min speed over
trials. Braking onset: for every pass, the last speed peak before the corner start; onset = where the speed has fallen 0.15 m/s
below that peak; reported as metres before the corner start, with the peak speed (matched-speed comparison).
usage: COURSE=Qualify1214_l1207 python lapwise.py dump_0.npz [...]'''
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corner import corners
z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'carset', 'maps_real',
                         os.environ.get('COURSE', 'Qualify1214_l1207') + '.npz'), allow_pickle=True)
P = z['raceline'].astype(float); vp = z['raceline_v'].astype(float); n = len(P)
ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; L = Ls[-1]
C = corners(vp, Ls)
for f in sys.argv[1:]:
    D = np.load(f); tr = D['tr']; dt = float(D['dt'])
    T = {}; M = {}; ON = {k: [] for k in range(len(C))}
    for e in range(tr.shape[1]):
        x, y, v, el, dn = tr[:, e, :5].T; m = dn < 0.5; x, y, v = x[m], y[m], v[m]
        if len(x) < 50: continue
        idx = [int(np.argmin((P[:, 0] - x[0]) ** 2 + (P[:, 1] - y[0]) ** 2))]
        for a, b in zip(x[1:], y[1:]):
            w = (idx[-1] + np.arange(-10, 60)) % n; idx.append(int(w[np.argmin((P[w, 0] - a) ** 2 + (P[w, 1] - b) ** 2)]))
        sc = np.unwrap(Ls[np.array(idx)] / L * 2 * np.pi) * L / (2 * np.pi); t = np.arange(len(x)) * dt
        lap0 = int(np.floor(sc[0] / L))
        for lap in range(lap0, int(sc[-1] // L) + 1):
            for k, (s0, s1, _) in enumerate(C):
                A0, A1 = lap * L + s0, lap * L + s1
                if A0 < sc[0] or A1 > sc[-1]: continue
                ta, tb = np.interp(A0, sc, t), np.interp(A1, sc, t); mm = (t >= ta) & (t <= tb)
                if mm.sum() < 2: continue
                ln = lap - lap0 + (1 if s0 >= sc[0] - lap0 * L else 0)
                T.setdefault((k, ln), []).append(tb - ta); M.setdefault((k, ln), []).append(v[mm].min())
                # braking onset before the corner start (look back 12 m)
                bm = (sc >= A0 - 12.0) & (sc <= A0)
                if bm.sum() > 5:
                    vb, sb = v[bm], sc[bm]; ip = int(np.argmax(vb)); vpk = vb[ip]
                    after = np.flatnonzero(vb[ip:] < vpk - 0.15)
                    if len(after): ON[k].append((A0 - sb[ip + after[0]], vpk))
    print(f'== {os.path.basename(f)}')
    for k in range(len(C)):
        laps = sorted(l for (kk, l) in T if kk == k and 1 <= l <= 5)
        print(f'  C{k} time per lap ' + ' '.join(f'L{l} {np.median(T[(k, l)]):.2f}' for l in laps)
              + ' | min v ' + ' '.join(f'{np.median(M[(k, l)]):.2f}' for l in laps))
    for k in (0, 1):
        if ON[k]:
            a = np.array(ON[k]); print(f'  C{k} braking onset {np.median(a[:, 0]):.2f} m before the corner start at peak {np.median(a[:, 1]):.2f} m/s (n {len(a)})')
