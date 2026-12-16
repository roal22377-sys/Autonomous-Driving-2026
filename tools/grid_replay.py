#!/usr/bin/env python3
'''
(12/17 grid prior) OFFLINE REPLAY of the grid start in car logs: from the first scan until the car first drives (|v| >= 1),
the node's raceGridStep is emulated scan by scan with the recorded scans / wheel speed: Relocator.still, a carry = the
standing ends while the wheels stand, a grid-prior pass (utils/relocalize, race_grid spots) whenever due (race_grid_every)
and none running; its result arrives after K x its PC time (K = 22: the car's 780 ms crash-window pass).
Every accept is listed with the time since the first scan and since the standing began, and its error against the
reference = the best place of a wide search (3 m, every heading) of the same scan.

    python3 tools/grid_replay.py LOGDIR [...] [--grid '0.6,0.0;26.4,0.0'] [--reloc 'pt=1,...'] [--k 22]
'''
import argparse
import json
import os
import re
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src', 'f1tenth'))
sys.path.insert(0, os.path.join(REPO, 'tools'))
from restart_replay import COURSES, MAP, interp_pose, kv, load_log, pose_err, truth_at   # noqa: E402
from utils.localizer import wrap                      # noqa: E402
from utils.localizer_pf import ParticleLocalizer      # noqa: E402
from utils.relocalize import GlobalSearch, Relocator  # noqa: E402

NODE_DEFAULT = 'pt=1,pt_r=1.0,pt_rmax=1.5,pt_head=0.6,pt_head_max=0.8,pt_grow_s=1.0,pt_full_s=1e9,pt_still=0.3'
RS_GS = os.environ.get('GRID_GS', 'win_top=16,win_iters=10')   # the node's race_grid_gs


def spots_xy(gs, txt):
    out = []
    for it in txt.split(';'):
        if it.strip().lower() == 'auto':
            continue
        s_, d_ = (float(q) for q in it.split(','))
        i = int(np.searchsorted(gs.cl_s, s_ % gs.cl_L, side='right') - 1) % len(gs.cl)
        h = float(gs.cl_h[i])
        out.append((float(gs.cl[i, 0] - d_ * np.sin(h)), float(gs.cl[i, 1] + d_ * np.cos(h))))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('logs', nargs='+')
    ap.add_argument('--grid', default='0.6,0.1;27.5,-0.15')
    ap.add_argument('--reloc', default=NODE_DEFAULT)
    ap.add_argument('--every', type=float, default=0.3)
    ap.add_argument('--k', type=float, default=22.0)
    a = ap.parse_args()
    L = ParticleLocalizer(MAP, laser_x=0.13)
    for d in a.logs:
        d = d.rstrip('/')
        run = re.search(r'run_(\d+_\d+)', d).group(1)
        course = json.load(open(os.path.join(d, 'run_meta.json'))).get('course', 'Final1216L_l1207')
        cl = np.load(os.path.join(COURSES, course + '.npz'))['centerline']
        gs = GlobalSearch(L, cl, **kv(RS_GS))
        gs_t = GlobalSearch(L, cl, win_yaw_max=np.pi, win_top=24, win_iters=10)
        D, S, ts, ang, off = load_log(d)
        sp = spots_xy(gs, a.grid)
        ov = kv(a.reloc)
        ov['every'] = a.every
        rel = Relocator(gs, **ov)
        rel.grid = sp
        rel.reset(anchors=[np.asarray(q) for q in sp])
        now = [0.0]
        rel.clock = lambda: now[0]
        mv = np.where(np.abs(D['v']) >= 1.0)[0]
        t_drive = float(D['t'][mv[0]]) if len(mv) else float(ts[-1])
        t0 = float(ts[0])
        print(f'== {run}: first scan t {t0:.1f}, first drive t {t_drive:.1f} ({t_drive - t0:.1f} s later)', flush=True)
        busy, acc_last, carried, cache = None, None, False, {}
        for i in range(len(ts)):
            t = float(ts[i])
            if t >= t_drive:
                break
            now[0] = t
            r = S[i]
            v = float(D['v'][interp_pose(D, t)])
            was = rel.still_since
            st = rel.still(t, r, v, ang)
            if was is not None and rel.still_since is None and abs(v) < 0.3:
                if not carried:
                    print(f'   {t - t0:6.1f} s  carried / moved (scan changed, wheels still)', flush=True)
                carried = True
            if busy is not None and t >= busy[0]:
                pose = rel.add(t, busy[1], busy[2], open_share=busy[3], local=True)
                busy = None
                if os.environ.get('GR_DBG') and int(t * 2) != int(getattr(rel, '_dbg_t', -1) * 2):
                    rel._dbg_t = t
                    b = (rel.last or {}).get('best') or {}
                    bp = b.get('pose')
                    print(f"     {t - t0:6.1f} st {(t - rel.still_since) if rel.still_since else -1:5.1f} {(rel.last or {}).get('why')} "
                          + (f"({bp[0]:.2f},{bp[1]:.2f},{np.degrees(bp[2]):.0f}) sh {b['share']:.2f} th {b['through']:.2f} err {b['err']:.2f} sc {b['score']:.2f}" if bp is not None else ''))
                if pose is not None and rel.still_since is not None:
                    key = (round(rel.still_since, 2),)
                    if acc_last != key:
                        acc_last = key
                        tr, sh, ld = truth_at(i, S, ang, gs_t, pose[:2], cache)
                        e = pose_err(pose, tr) if tr is not None else (np.nan, np.nan)
                        print(f'   {t - t0:6.1f} s  ACCEPT ({t - rel.still_since:.1f} s after the standing began, {rel.n_search} passes, '
                              f"{(rel.last or {}).get('tier')}) x {pose[0]:.2f} y {pose[1]:.2f} yaw {np.degrees(pose[2]):.0f}, "
                              f's {gs.course_s(pose):.1f}; ref err {e[0]:.2f} m / {e[1]:.0f} deg (ref ({tr[0]:.2f},{tr[1]:.2f},{np.degrees(tr[2]):.0f}) share {sh:.2f} lead {ld:.2f})', flush=True)
                        carried = False
            if busy is None and rel.due(t) and acc_last != (round(rel.still_since, 2),):
                w = rel.next_window()
                op = rel.open_share(r)
                c0 = time.perf_counter()
                hy = gs.search(r, ang, window=w) if op >= rel.c['open_min'] else []
                busy = (t + a.k * (time.perf_counter() - c0), hy, t, op)
        if acc_last is None:
            print(f"   no accept before the first drive (last: {(rel.last or {}).get('why')})", flush=True)


if __name__ == '__main__':
    main()
