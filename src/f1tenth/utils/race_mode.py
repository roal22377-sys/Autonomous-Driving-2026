'''
    Race mode (12/16, docs/CAR_RUNS_1216_DAY.md P9): after the start nobody may touch a key. After a crash the marshals lift
    the car and put it back by hand; it must restart by itself.

    StuckDetector: the car is stuck when, for `hold_s`,
      (a) the wheels turn (mean |odom v| over `win_s` > wheel_v) but the scan hardly changes (share of beams that moved
          more than 3 cm + 1 % of the range between scans win_s apart < scan_frac), or
      (b) the command asks to drive (>= cmd_v) while the wheels stand (|v| < 0.2) and the scan is still, for block_s.
    Car logs 12/16 (tools/race_mode_eval.py): every crash of 1320 / 1328 / 1331 / 1342 / 1404 / 1422 / 1449 shows (a)
    (wheels spinning at 0.6-1.2 m/s against the wall at 10-30 A, scan frozen), 0.5-1.4 s after the contact; the ~30 clean
    laps of 1335 / 1422 / 1449 (standing starts, VESC cut-outs, hard braking, wall scrapes where the car kept rolling) have
    none: the closest was a standing start with wheel spin (1335 77.0 s: 30 A, odom 1.5 m/s, scan share < 0.4 for 0.2 s;
    hold_s is 0.5 s). A light touch is no crash: as long as the car keeps moving the scan keeps changing.
'''
from collections import deque

import numpy as np


class StuckDetector:
    CFG = dict(win_s=0.4, wheel_v=0.35, scan_frac=0.4, hold_s=0.5, cmd_v=0.5, block_s=1.0, block_frac=0.1,
               # (12/17 h2h-verify, car 0139 run 56: after a restart the car pushed the S1 wall at 30 A, wheels 1.15 m/s, command 2.5-4.9
               # for 0.9 s until the stuck test fired with a VESC fault) PUSHING A WALL: command - wheel >= push_gap [m/s], wheel 0.3 ..
               # push_v, a return closer than the node's push range (near=True) and the scan moved < push_frac over push_win s, for push_s s.
               # push_gap 0 = off
               push_gap=0.0, push_v=1.6, push_frac=0.4, push_win=0.2, push_s=0.25,
               # (12/17 P48, car 0853: 3 false 'wheels turn, the scan is frozen' holds on the top straight trailing the real opponent at
               # 1.1-2.2 m/s, 13 s lost; scan share moved 0.17-0.27 < scan_frac 0.4 -- side beams on the parallel walls and the opponent
               # moving with us do not change) NEAR-WALL GATE (near_r > 0; 0 = old): (a) fires as before only with a return closer than
               # near_r m in the front +-100 deg (the node's `front`; every real stuck of 12/16-17 had one at 0.05-0.33 m; 0853: 0.63-0.79)
               # and wheels <= wheel_vmax (real stucks: 0.6-1.7 m/s at 30 A); with nothing near (stuck on a low obstacle the LiDAR does
               # not see: 0240 t145-193, nearest 0.7-1.5 m, share 0.00) it needs the scan frozen against the scan free_dist m of WHEEL
               # travel ago (share < free_frac). Offline over 68 logs of 12/16-17: every real stuck fires at the same time, 0853 0 holds
               near_r=0.0, wheel_vmax=0.0, free_frac=0.06, free_dist=0.5, free_tmax=2.0)

    def __init__(self, **cfg):
        self.c = dict(self.CFG, **{k: v for k, v in cfg.items() if k in self.CFG})
        self.reset()

    def reset(self):
        self.scans = deque()            # (t, ranges[::4], wheel distance so far)
        self.vs = deque()               # (t, |v|)
        self.a_since, self.b_since, self.c_since = None, None, None
        self.moved = 1.0
        self.moved_d = None             # (12/17 P48) share moved against the scan free_dist m of wheel travel ago (None = not enough)
        self.dist, self.t_last = 0.0, None

    def update(self, t, ranges, v, cmd, near=False, front=None):
        '''-> None or the reason ('wheels spin, scan frozen' / 'command but no motion' / 'pushing a wall'); front: the nearest
        return [m] in the front +-100 deg (outside the own-car sector), None = unknown (the near-wall gate then acts as before)'''
        c = self.c
        r = np.asarray(ranges, float)[::4]
        if self.t_last is not None:
            self.dist += abs(float(v)) * min(max(t - self.t_last, 0.0), 0.2)
        self.t_last = t
        self.scans.append((t, r, self.dist))
        self.vs.append((t, abs(float(v))))
        keep_ = max(c['win_s'] + 0.3, c['free_tmax'] if c['near_r'] > 0 else 0.0)
        while self.scans and t - self.scans[0][0] > keep_:
            self.scans.popleft()
        while self.vs and t - self.vs[0][0] > c['win_s']:
            self.vs.popleft()
        if c['push_gap'] > 0:
            pc = False
            if near and float(cmd) - abs(float(v)) >= c['push_gap'] and 0.3 < abs(float(v)) < c['push_v']:
                o2 = None
                for ts, rs, _ in self.scans:
                    if t - ts >= c['push_win']:
                        o2 = rs
                    else:
                        break
                if o2 is not None and len(o2) == len(r):
                    q2 = np.isfinite(r) & np.isfinite(o2) & (r < 8) & (o2 < 8) & (r > 0.05) & (o2 > 0.05)
                    pc = q2.sum() >= 30 and float((np.abs(r - o2)[q2] > 0.03 + 0.01 * r[q2]).mean()) < c['push_frac']
            self.c_since = (self.c_since if self.c_since is not None else t) if pc else None
            if self.c_since is not None and t - self.c_since >= c['push_s']:
                return 'pushing a wall (command above the wheels, scan still, wall next to us)'
        old, old_d = None, None
        for ts, rs, ds in self.scans:        # the newest scan at least win_s old / at least free_dist m of wheel travel back
            if t - ts >= c['win_s']:
                old = rs
            if self.dist - ds >= c['free_dist']:
                old_d = rs
            if t - ts < c['win_s'] and self.dist - ds < c['free_dist']:
                break
        if old is None or len(old) != len(r):
            self.a_since = self.b_since = None
            return None
        q = np.isfinite(r) & np.isfinite(old) & (r < 8) & (old < 8) & (r > 0.05) & (old > 0.05)
        if q.sum() < 30:
            self.a_since = self.b_since = None
            return None
        self.moved = moved = float((np.abs(r - old)[q] > 0.03 + 0.01 * r[q]).mean())
        vm = float(np.mean([x for _, x in self.vs]))
        a = vm > c['wheel_v'] and moved < c['scan_frac'] and abs(float(v)) > 0.3
        if c['near_r'] > 0 and a:
            if c['wheel_vmax'] > 0 and abs(float(v)) > c['wheel_vmax']:
                a = False
            elif front is not None and float(front) >= c['near_r']:
                # nothing near: only a scan frozen over free_dist m of wheel travel (a car that moves changes it)
                self.moved_d = md = None
                if old_d is not None and len(old_d) == len(r):
                    qd = np.isfinite(r) & np.isfinite(old_d) & (r < 8) & (old_d < 8) & (r > 0.05) & (old_d > 0.05)
                    if qd.sum() >= 30:
                        self.moved_d = md = float((np.abs(r - old_d)[qd] > 0.03 + 0.01 * r[qd]).mean())
                a = md is not None and md < c['free_frac']
        b = float(cmd) >= c['cmd_v'] and abs(float(v)) < 0.2 and moved < c['block_frac']
        self.a_since = (self.a_since if self.a_since is not None else t) if a else None
        self.b_since = (self.b_since if self.b_since is not None else t) if b else None
        if self.a_since is not None and t - self.a_since >= c['hold_s']:
            return 'wheels turn, the scan is frozen'
        if self.b_since is not None and t - self.b_since >= c['block_s']:
            return 'driving command, no motion'
        return None


def scan_moved(a, b, d=0.05):
    '''share of beams (every 4th, < 8 m) that differ by more than d + 1 % between two scans'''
    a, b = np.asarray(a, float)[::4], np.asarray(b, float)[::4]
    n = min(len(a), len(b))              # (12/17 Codex r191 5) 1081 vs 1080 beams: compare the common part (was a broadcast error)
    a, b = a[:n], b[:n]
    q = np.isfinite(a) & np.isfinite(b) & (a < 8) & (b < 8) & (a > 0.05) & (b > 0.05)
    if q.sum() < 30:
        return 1.0
    return float((np.abs(a - b)[q] > d + 0.01 * a[q]).mean())


if __name__ == '__main__':
    # (12/17 P48) self-test of the near-wall gate: python3 src/f1tenth/utils/race_mode.py
    def run_(cfg, front, v, scan_fn, n=80, dt=0.025):
        d = StuckDetector(**cfg)
        for k in range(n):
            why = d.update(k * dt, scan_fn(k), v, 3.0, False, front)
            if why:
                return round(k * dt, 2), why
        return None
    base = np.linspace(0.5, 6.0, 1080)
    frozen = lambda k: base                                   # nothing changes (parallel walls + a car moving with us / stuck)
    moving = lambda k: base + 0.025 * k * (np.arange(1080) % 3 == 0)   # a third of the beams change with the travel
    old, new = dict(), dict(near_r=0.4, wheel_vmax=2.5, free_frac=0.06, free_dist=0.5)
    res = {
        'trailing, nothing near (old fires)': (run_(old, 0.7, 1.1, frozen) is not None, True),
        'trailing, nothing near, 0.5 m of wheels, scan 1/3 changing': (run_(new, 0.7, 1.1, moving) is None, True),
        'stuck nose at a wall 0.08 m (new fires)': (run_(new, 0.08, 1.2, frozen) is not None, True),
        'stuck on a low obstacle, nothing near, scan frozen (new fires)': (run_(new, 1.4, 1.2, frozen) is not None, True),
        'wheels 3 m/s (> wheel_vmax), near a wall: no fire': (run_(new, 0.2, 3.0, frozen) is None, True),
        'front unknown (None) = old behaviour': (run_(new, None, 1.1, frozen) is not None, True),
    }
    bad = 0
    for k, (got, want) in res.items():
        print(('ok  ' if got == want else 'FAIL') + ' ' + k)
        bad += got != want
    print('ALL OK' if not bad else f'{bad} FAILED')
