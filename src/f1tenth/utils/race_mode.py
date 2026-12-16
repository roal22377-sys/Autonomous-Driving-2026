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
    CFG = dict(win_s=0.4, wheel_v=0.35, scan_frac=0.4, hold_s=0.5, cmd_v=0.5, block_s=1.0, block_frac=0.1)

    def __init__(self, **cfg):
        self.c = dict(self.CFG, **{k: v for k, v in cfg.items() if k in self.CFG})
        self.reset()

    def reset(self):
        self.scans = deque()            # (t, ranges[::4])
        self.vs = deque()               # (t, |v|)
        self.a_since, self.b_since = None, None
        self.moved = 1.0

    def update(self, t, ranges, v, cmd):
        '''-> None or the reason ('wheels spin, scan frozen' / 'command but no motion')'''
        c = self.c
        r = np.asarray(ranges, float)[::4]
        self.scans.append((t, r))
        self.vs.append((t, abs(float(v))))
        while self.scans and t - self.scans[0][0] > c['win_s'] + 0.3:
            self.scans.popleft()
        while self.vs and t - self.vs[0][0] > c['win_s']:
            self.vs.popleft()
        old = None
        for ts, rs in self.scans:            # the newest scan at least win_s old
            if t - ts >= c['win_s']:
                old = rs
            else:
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
