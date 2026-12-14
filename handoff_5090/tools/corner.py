'''Corner-by-corner time loss: every lap of a session cut by race-line arc position, corners = stretches where the line's plan
speed is < 4 m/s. Per corner: real time vs plan time, min speed, time below 1.5 m/s, entry (plan 4 m/s -> apex) and exit
(apex -> plan 4 m/s) times, exit yaw rate vs kinematic v tan(steer)/L (rotation), throttle delay at exit.'''
import sys, os, numpy as np, pandas as pd
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))   # (5090) checkout of branch claude/1205-car-next (car logs + maps)
L_WB = 0.33


def load(run, course):
    z = np.load(f'{CN}/src/f1tenth/installation/maps_real/{course}.npz', allow_pickle=True)
    P = z['raceline'].astype(float); vp = z['raceline_v'].astype(float); n = len(P)
    ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; L = Ls[-1]
    d = pd.read_csv(f'{CN}/logs/run_{run}_extracted/driving.csv')
    a = d[d['mode'].astype(str).str.contains('auto', na=False)].reset_index(drop=True)
    ok = (a.loc_valid > 0).values & np.isfinite(a.loc_x.values)
    x, y = a.loc_x.values, a.loc_y.values
    idx = []
    for k in range(len(a)):
        if not ok[k]:
            idx.append(idx[-1] if idx else 0); continue
        if not idx:
            idx.append(int(np.argmin((P[:, 0] - x[k]) ** 2 + (P[:, 1] - y[k]) ** 2))); continue
        w = (idx[-1] + np.arange(-10, 60)) % n
        idx.append(int(w[np.argmin((P[w, 0] - x[k]) ** 2 + (P[w, 1] - y[k]) ** 2)]))
    sc = np.unwrap(Ls[np.array(idx)] / L * 2 * np.pi) * L / (2 * np.pi)
    return a, sc, P, vp, Ls, L


def corners(vp, Ls, thr=4.0):
    low = vp < thr
    out = []
    i = 0
    n = len(vp)
    start = int(np.argmax(~low))       # begin scanning at a fast point
    k = 0
    while k < n:
        j = (start + k) % n
        if low[j]:
            k0 = k
            while k < n and low[(start + k) % n]:
                k += 1
            a_, b_ = (start + k0) % n, (start + k - 1) % n
            out.append((Ls[a_], Ls[b_] if b_ >= a_ else Ls[b_] + Ls[-1], float(vp[[(start + q) % n for q in range(k0, k)]].min())))
        k += 1
    return out


def plan_time(vp, Ls, s0, s1):
    L = Ls[-1]
    ss = np.arange(s0, s1, 0.02)
    v = np.interp(ss % L, Ls[:-1], vp)
    return float(np.sum(0.02 / np.maximum(v, 0.3)))


def analyse(run, course, label):
    a, sc, P, vp, Ls, L = load(run, course)
    t = a.t.values; v = a.odom_speed.values; cm = a.cmd_speed.values; st = a.cmd_steer.values
    yaw = np.unwrap(a.loc_yaw.values)
    yi = lambda tq: np.interp(tq, t, yaw)
    r = (yi(t + 0.1) - yi(t - 0.1)) / 0.2
    C = corners(vp, Ls)
    rows = []
    k0 = int(np.ceil(sc[0] / L)) + 0
    for lap in range(k0, int(sc[-1] // L)):
        for ci, (s0, s1, vmin_plan) in enumerate(C):
            A0, A1 = lap * L + s0, lap * L + s1
            if A1 > sc[-1] or A0 < sc[0]:
                continue
            ta, tb = np.interp(A0, sc, t), np.interp(A1, sc, t)
            m = (t >= ta) & (t <= tb)
            if m.sum() < 5:
                continue
            kmin = np.flatnonzero(m)[np.argmin(v[m])]
            t_apex = t[kmin]
            below = np.sum(np.diff(t[m]) * (v[m][:-1] < 1.5))
            # exit: apex -> corner end; throttle delay: time from apex until odom rises 0.5 m/s above the min
            ex = (t >= t_apex) & (t <= tb)
            rise = np.flatnonzero(v[ex] > v[kmin] + 0.5)
            t_rise = (t[ex][rise[0]] - t_apex) if len(rise) else np.nan
            # rotation at exit: measured yaw rate / kinematic yaw rate while the steering is past half lock
            kin = v * np.tan(np.clip(st, -0.46, 0.46)) / L_WB
            q = ex & (np.abs(st) > 0.2) & (v > 1.0)
            rot = np.median(r[q] / kin[q]) if q.sum() > 3 else np.nan
            rows.append((ci, tb - ta, plan_time(vp, Ls, s0, s1), v[m].min(), below, t_apex - ta, tb - t_apex, t_rise, rot))
    R = np.array(rows)
    print(f'== {label} ({run}): {len(C)} corners (plan v < 4 m/s), laps {len(set(R[:, 0])) and int(len(R) / len(C))}')
    tot_r, tot_p = 0, 0
    for ci, (s0, s1, vmp) in enumerate(C):
        Q = R[R[:, 0] == ci]
        if not len(Q):
            continue
        med = np.median(Q, 0)
        tot_r += med[1]; tot_p += med[2]
        print(f'  corner {ci} (s {s0:4.1f}-{s1:4.1f} m, plan min {vmp:.2f}): real {med[1]:.2f} s vs plan {med[2]:.2f} (+{med[1] - med[2]:.2f}) | '
              f'min v {med[3]:.2f} | <1.5 m/s {med[4]:.2f} s | entry {med[5]:.2f} s, exit {med[6]:.2f} s | '
              f'pull-away delay {med[7]:.2f} s | yaw/kinematic at exit {med[8]:.2f}')
    print(f'  corners total: real {tot_r:.2f} s vs plan {tot_p:.2f} s (+{tot_r - tot_p:.2f} s per lap)')


if __name__ == '__main__':
    for spec in sys.argv[1:]:
        run, course, label = spec.split(':')
        analyse(run, course, label)
