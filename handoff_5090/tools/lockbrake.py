'''(5090) "low-speed brake events at lock per lap" (team NEWS 23:40 tie-breaker) from lap5_traj_lock.py dumps:
event = a run of steps with measured deceleration > 2 m/s^2 (0.1 s smoothed), |steering| >= 0.9 x the active lock, speed < 3 m/s.
usage: python lockbrake.py dump_0.npz [...]'''
import sys, numpy as np
for f in sys.argv[1:]:
    D = np.load(f); tr = D['tr']; dt = float(D['dt']); ev, laps = 0, 0.0
    for e in range(tr.shape[1]):
        x = tr[:, e]; m = x[:, 4] < 0.5; x = x[m]
        if len(x) < 10: continue
        v = x[:, 2]; k = max(1, int(round(0.1 / dt)))
        vs = np.convolve(v, np.ones(k) / k, mode='same'); acc = np.gradient(vs, dt)
        hit = (acc < -2.0) & (np.abs(x[:, 5]) >= 0.9 * x[:, 6]) & (v < 3.0)
        ev += int(np.sum(np.diff(np.r_[0, hit.astype(int)]) == 1))
        laps += x[-1, 3] / 15.0          # ~15 s per lap (5-lap runs)
    print(f'{f}: {ev} lock-braking events in ~{laps:.0f} laps -> {ev / max(laps, 1):.2f} per lap')
