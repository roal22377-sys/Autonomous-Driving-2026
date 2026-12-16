#!/usr/bin/env python3
'''
(12/16 race mode) Replay of car logs through the race-mode logic (utils/race_mode.StuckDetector, utils/relocalize): when
would the car have held, and when / where would it have found itself again while standing?

    python3 tools/race_reloc_replay.py logs/run_1216_1342_extracted [...] [--map maps/run_1215_2022]
        [--course src/f1tenth/installation/maps_real/Final1215L_l1207.npz] [--from_hold] [--every 0.25]

For every log: the stuck detector on the autonomous parts (mode auto), then from each HOLD on (or from the start with
--all) every standing scan is searched (as the node does, at most every `every` s of log time) and the accepted poses
are listed with the logged mode, the logged PF pose (valid or not) and the distance between them. CPU only, no ROS.
'''
import argparse
import csv
import os
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src', 'f1tenth'))
from utils.localizer import wrap                      # noqa: E402
from utils.localizer_pf import ParticleLocalizer      # noqa: E402
from utils.race_mode import StuckDetector             # noqa: E402
from utils.relocalize import GlobalSearch, Relocator  # noqa: E402


def load(d):
    R = list(csv.DictReader(open(os.path.join(d, 'driving.csv'))))
    g = lambda k: np.array([float(x[k]) if x.get(k) not in ('', None) else np.nan for x in R])
    z = np.load(os.path.join(d, 'scan.npz'))
    S = np.where(np.isfinite(z['ranges']), z['ranges'], np.inf).astype(np.float64)
    ang = float(z['angle_min']) + float(z['angle_increment']) * np.arange(S.shape[1])
    return R, g, S, z['t'], ang


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('logs', nargs='+')
    ap.add_argument('--map', default=os.path.join(REPO, 'maps/run_1215_2022'))
    ap.add_argument('--course', default=os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1215L_l1207.npz'))
    ap.add_argument('--all', action='store_true', help='search every standing stretch, not only after a hold')
    ap.add_argument('--every', type=float, default=0.05)
    ap.add_argument('--slow', type=float, default=1.0, help='a search takes slow x its time here (Jetson: ~3-4); the result '
                    'counts at the scan time + that, the next search starts after it')
    ap.add_argument('--set', nargs='*', default=[], help='Relocator / GlobalSearch overrides key=value')
    a = ap.parse_args()
    ov = {k: float(v) for k, v in (kv.split('=', 1) for kv in a.set)}
    L = ParticleLocalizer(a.map)
    gs = GlobalSearch(L, np.load(a.course)['centerline'], **ov)
    for d in a.logs:
        R, g, S, ts, ang = load(d)
        t, v, cmd = g('t'), np.nan_to_num(g('odom_speed')), np.nan_to_num(g('cmd_speed'))
        lx, ly, lyaw, lval = g('loc_x'), g('loc_y'), g('loc_yaw'), np.nan_to_num(g('loc_valid'))
        mode = [x['mode'] for x in R]
        det, rel = StuckDetector(), Relocator(gs, every=a.every, **ov)
        holding, hold_t, out, acc_last = a.all, None, [], None
        print(f'== {os.path.basename(d.rstrip("/"))}: {t[-1]:.0f} s, map {os.path.basename(a.map.rstrip("/"))}', flush=True)
        for k in range(len(t)):
            i = int(np.searchsorted(ts, t[k], side='right')) - 1
            if i < 0:
                continue
            r = S[i]
            if not holding:
                if mode[k] != 'auto':
                    det.reset()
                    continue
                why = det.update(t[k], r, v[k], cmd[k])
                if why:
                    holding, hold_t = True, t[k]
                    j = np.where((lval[:k] > 0.5) & np.isfinite(lx[:k]))[0]
                    rel.reset(prior=(lx[j[-1]], ly[j[-1]]) if len(j) else None)
                    print(f'  {t[k]:7.2f} HOLD ({why}); logged pose {lx[k]:.2f} {ly[k]:.2f} valid {int(lval[k])}', flush=True)
                continue
            if not a.all and mode[k] == 'auto' and k and mode[k - 1] != 'auto':
                holding, hold_t = False, None           # the team restarted by hand (s / click / r) in this practice log
                det.reset()
                print(f'  {t[k]:7.2f} (hold ended by hand: auto again)', flush=True)
                continue
            st = rel.still(t[k], r, v[k])
            if st <= 0:
                acc_last = None
            if rel.due(t[k]):
                op = rel.open_share(r)
                win = rel.next_window()
                c0 = time.perf_counter()
                hyps = gs.search(r, ang, window=win) if op >= rel.c['open_min'] else []
                dt = a.slow * (time.perf_counter() - c0)
                p = rel.add(t[k] + dt, hyps, t[k], open_share=op, local=win is not None, ms=1e3 * dt)
                if p is not None and (acc_last is None or np.hypot(*(p[:2] - acc_last[:2])) > 0.3):
                    acc_last = p
                    b = rel.last['best']
                    dd = np.hypot(p[0] - lx[k], p[1] - ly[k]) if np.isfinite(lx[k]) else np.nan
                    dh = np.degrees(abs(wrap(p[2] - lyaw[k]))) if np.isfinite(lyaw[k]) else np.nan
                    out.append((t[k], mode[k], p, b, lval[k], dd, dh))
                    print(f'  {t[k]:7.2f} ACCEPT x {p[0]:.2f} y {p[1]:.2f} yaw {np.degrees(p[2]):.0f} | share {b["share"]:.2f} lead {b["lead"]:.2f} '
                          f'res {b["res"] * 100:.1f} cm | standing {st:.1f} s, mode {mode[k]} | logged PF {lx[k]:.2f} {ly[k]:.2f} valid {int(lval[k])}: '
                          f'{dd:.2f} m {dh:.0f} deg | {rel.last.get("tier")} tier, {rel.n_search} searches'
                          + (f' | {t[k] + dt - hold_t:.1f} s after the hold' if hold_t is not None else ''), flush=True)
                    if not a.all:                 # as the node: back to driving; the next crash is a new hold
                        holding, hold_t = False, None
                        det.reset()
        n_s = rel.n_search
        print(f'  searches {n_s}, accepted poses {len(out)}', flush=True)


if __name__ == '__main__':
    main()
