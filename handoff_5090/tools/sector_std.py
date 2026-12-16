#!/usr/bin/env python3
'''(5090 12/17 07:55, NEWS 07:47 r200 Q3) per-sector CONSISTENCY from lap5_traj_lock dumps, in the car's r200 sectors (race-line s on l1207):
str 0-4.8 / HPbrk 4.8-7 / HPin 7-10 / S1 10-12.6 / S2 12.6-17.3 / strt2 17.3-29 / loopin 29-33 / loop 33-41.6 / last 41.6-end, plus HP-S2 4.8-17.3
and loop29 29-41.6.  Flying laps only (lap >= 2 of the run, i.e. after the first full pass).  Per sector: best / median / mean / std over all
(run, lap) passes, the mean of the per-run std over its laps (within-run consistency, like one car session), p90 - p10, and
best-sector sum vs median lap (the car's 9.17 vs 10.0 metric).   python sector_std.py <l1207 course.npz> dump.npz [label] [...]'''
import sys
import numpy as np
rl = np.load(sys.argv[1], allow_pickle=True)['raceline'].astype(float)
srl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[rl, rl[:1]], axis=0), axis=1))][:-1]
L = srl[-1] + np.linalg.norm(rl[0] - rl[-1])
SEC = [('str', 0.0, 4.8), ('HPbrk', 4.8, 7.0), ('HPin', 7.0, 10.0), ('S1', 10.0, 12.6), ('S2', 12.6, 17.3), ('strt2', 17.3, 29.0),
       ('loopin', 29.0, 33.0), ('loop', 33.0, 41.6), ('last', 41.6, L - 0.05)]
EXTRA = [('HP-S2', 4.8, 17.3), ('loop29', 29.0, 41.6)]


def passes(path):
    D = np.load(path); tr = D['tr']; o = {}
    for e in range(tr.shape[1]):
        q = tr[:, e]; k = np.nonzero(q[:, 4] > .5)[0]; q = q[:k[0] if len(k) else len(q)]
        if len(q) < 50:
            continue
        x, y, el = q[:, 0].astype(float), q[:, 1].astype(float), q[:, 3].astype(float)
        j = np.argmin((x[:, None] - rl[None, :, 0]) ** 2 + (y[:, None] - rl[None, :, 1]) ** 2, 1); si = srl[j]
        lap = np.cumsum(np.r_[0, np.diff(si) < -20])
        for l in range(1, lap[-1] + 1):            # lap index 0 = the partial / standing pass
            for nm, a, b in SEC + EXTRA:
                z = np.nonzero((lap == l) & (si >= a) & (si < b))[0]
                if len(z) > 3 and si[z].min() < a + 0.4 and si[z].max() > b - 0.4:
                    o.setdefault(nm, {}).setdefault(e, []).append(el[z[-1]] - el[z[0]])
    return o


args = sys.argv[2:]
while args:
    path = args.pop(0); lab = args.pop(0) if args and not args[0].endswith('.npz') else path.split('/')[-1]
    o = passes(path); print(f'== {lab}')
    print(f'  {"sector":7s} {"p10":>6s} {"med":>6s} {"mean":>6s} {"sigma":>6s} {"run-std":>7s} {"p90-p10":>7s}  n   (sigma = (p84-p16)/2; glitch passes outside 0.5-2x median dropped)')
    rb = {}; rm = {}
    for nm, a, b in SEC + EXTRA:
        d = o.get(nm, {})
        if not d:
            continue
        med = np.median(np.concatenate([np.array(x) for x in d.values()]))
        d = {e: [t for t in x if 0.5 * med < t < 2 * med] for e, x in d.items()}; d = {e: x for e, x in d.items() if x}
        v = np.concatenate([np.array(x) for x in d.values()])
        rs = np.median([np.std(x) for x in d.values() if len(x) > 1])
        if (nm, a, b) in SEC:
            for e, x in d.items():
                rb.setdefault(e, {})[nm] = min(x); rm.setdefault(e, {})[nm] = float(np.median(x))
        q = np.percentile(v, [10, 16, 50, 84, 90])
        print(f'  {nm:7s} {q[0]:6.3f} {q[2]:6.3f} {v.mean():6.3f} {(q[3] - q[1]) / 2:6.3f} {rs:7.3f} {q[4] - q[0]:7.3f}  {len(v)}')
    ok = [e for e in rb if len(rb[e]) == len(SEC)]
    bs = np.array([sum(rb[e].values()) for e in ok]); ms = np.array([sum(rm[e].values()) for e in ok])
    print(f'  per run (4 flying laps): best-sector sum median {np.median(bs):.2f} s vs median-lap {np.median(ms):.2f} s -> consistency gap {np.median(ms - bs):.2f} s '
          f'(car 755, ~14 laps: 9.17 vs ~10.0 = 0.8 s)')
