#!/usr/bin/env python3
'''
(12/17 restart) OFFLINE REPLAY of every race HOLD in the car logs through the restart relocalization (utils/relocalize
GlobalSearch + Relocator, the code the node runs) with the recorded scans, wheel speed and the logged crash-place anchors.

    python3 tools/restart_replay.py LOGDIR [...] [--cfg name=k=v,k=v ...] [--k 10] [--csv out.csv]

Per hold and config: the node's hold loop (agent_node.raceStep / raceSearch) is emulated scan by scan:
  - the carried test (scan_moved vs the crash scan > 0.5 -> Relocator.reset, as the node does),
  - Relocator.still on every scan, a search started whenever due and none running (next_window() decides window / full),
  - the search result arrives after K x its PC time (car CPU; K is calibrated so the 53 window pass ~ the logged car time),
  - a go = an accepted pose of the current standing, hold >= race_min_hold (2 s), in-place rules (race_retry_s 8 s).
The replay can only run until the logged restart (afterwards the car drives on the logged commands): no accept by then
= 'later than the car' (>).
TRUTH: the PF pose 2.5 .. 4 s after the logged restart while valid, carried back to the put-down by the wheel odometry
(yaw x 0.72, the node's odom_yaw_fit), then refined by a window search (1 m, all headings) on the put-down scan.
The best refined place must lie within 0.6 m / 25 deg of the odometry estimate, else truth = '?'.
'''
import argparse
import csv
import os
import re
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src', 'f1tenth'))
from utils.localizer import wrap                      # noqa: E402
from utils.localizer_pf import ParticleLocalizer      # noqa: E402
from utils.race_mode import scan_moved                # noqa: E402
from utils.relocalize import GlobalSearch, Relocator  # noqa: E402

MAP = os.path.join(REPO, 'maps/run_1216_1335')
DET = {}
COURSES = os.path.join(REPO, 'src/f1tenth/installation/maps_real')
LOG_RE = re.compile(r'\[(?:INFO|WARN|ERROR)\] \[(\d+\.\d+)\] \[agent_node\]: (.*)')


def kv(txt):
    out = {}
    for x in str(txt or '').split(','):
        if '=' in x:
            k, v = x.split('=', 1)
            out[k.strip()] = float(v)
    return out


# configs: Relocator / GlobalSearch overrides (race_reloc strings of the node configs)
CFGS = {
    'c53': '',
    'v17b': 'crash_relax_s=2.0,crash_loose_s=8.0,last_window=1,crash_head=1.309,win_yaw_max=1.484,win_top=8,win_iters=6,'
            'win_per_full=4,win_rev=3,crash_loose_behind=0.15',
}
CFGS['rs'] = CFGS['v17b'] + ',pt=1,pt_rmax=2.5,pt_grow_s=1.5'
CFGS['rsw'] = CFGS['rs'] + ',pt_weak_s=2.5'
RETRY_CLEAR = {'rs': 3.0, 'rsw': 3.0}          # node race_retry_clear_s of the config (in-place retry when the front is clear)


def front_clear(r, ang, L_=0.30, half=0.18, laser_x=0.13):
    '''agent_node.raceFrontClear: no return in the box ahead of the bumper'''
    x0 = 0.36 - laser_x
    ok = np.isfinite(r) & (r > 0.05)
    x, y = r * np.cos(ang), r * np.sin(ang)
    return not bool((ok & (x > x0 - 0.02) & (x < x0 + L_) & (np.abs(y) <= half)).any())


def load_log(d):
    R = list(csv.DictReader(open(os.path.join(d, 'driving.csv'))))
    col = lambda k: np.array([float(x[k]) if x.get(k) not in ('', None) else np.nan for x in R])   # noqa: E731
    D = dict(t=col('t'), v=np.nan_to_num(col('odom_speed')), lx=col('loc_x'), ly=col('loc_y'), lyaw=col('loc_yaw'),
             lval=np.nan_to_num(col('loc_valid')), ox=col('x'), oy=col('y'), oyaw=col('yaw'), mode=[x['mode'] for x in R])
    z = np.load(os.path.join(d, 'scan.npz'))
    S = np.where(np.isfinite(z['ranges']), z['ranges'], np.inf).astype(np.float64)
    ang = float(z['angle_min']) + float(z['angle_increment']) * np.arange(S.shape[1])
    off = float(np.median(z['stamp'] - z['t']))       # ROS time - log t
    return D, S, z['t'], ang, off


def parse_holds(d, off):
    '''HOLD / RESTART / LAST-RESORT lines of agent_node.log (log t)'''
    holds = []
    for ln in open(os.path.join(d, 'agent_node.log'), errors='replace'):
        m = LOG_RE.search(ln)
        if not m:
            continue
        t, txt = float(m.group(1)) - off, m.group(2)
        h = re.match(r'\[race\] HOLD (\d+): (.*?) -> speed 0', txt)
        if h:
            anc = [tuple(float(q) for q in p) for p in re.findall(r'\((-?\d+\.\d+), (-?\d+\.\d+)\)', txt.split('crash place')[-1])] \
                if 'crash place' in txt else []
            ext = re.search(r'\.\. \+(\d+\.\d+) m', txt)
            holds.append(dict(n=int(h.group(1)), t=t, why=h.group(2), anchors=anc,
                              extra=max(float(ext.group(1)) - 0.5, 0.0) if ext else 0.0, go=None, go_txt=''))
            continue
        r = re.match(r'\[race\] RESTART (\d+) after (\d+\.\d+) s.*?pose x (-?\d+\.\d+) y (-?\d+\.\d+) yaw (-?\d+) deg.*?, (\d+) searches, (.*?) tier.*standing (\d+\.\d+) s', txt)
        if r and holds and holds[-1]['go'] is None:
            holds[-1].update(go=t, go_pose=(float(r.group(3)), float(r.group(4)), np.radians(float(r.group(5)))),
                             go_n=int(r.group(6)), go_tier=r.group(7), go_txt=txt)
    return holds


def interp_pose(D, t):
    k = int(np.clip(np.searchsorted(D['t'], t), 1, len(D['t']) - 1))
    return k


def odom_rel(D, k0, k1, yaw_gain=0.72):
    '''motion k0 -> k1 in the k0 body frame from the wheel odometry (yaw scaled as the node's odom_yaw_fit)'''
    x0, y0, a0 = D['ox'][k0], D['oy'][k0], D['oyaw'][k0]
    x1, y1, a1 = D['ox'][k1], D['oy'][k1], D['oyaw'][k1]
    # integrate the path with the corrected yaw
    ks = np.arange(k0, k1 + 1)
    xs, ys, ya = D['ox'][ks], D['oy'][ks], np.unwrap(D['oyaw'][ks])
    ok = np.isfinite(xs) & np.isfinite(ys) & np.isfinite(ya)
    xs, ys, ya = xs[ok], ys[ok], ya[ok]
    if len(xs) < 2:
        return None
    px, py, pa = 0.0, 0.0, 0.0
    for i in range(1, len(xs)):
        dx, dy = xs[i] - xs[i - 1], ys[i] - ys[i - 1]
        c, s = np.cos(ya[i - 1]), np.sin(ya[i - 1])
        fx, fy = c * dx + s * dy, -s * dx + c * dy            # body-frame step
        px += np.cos(pa) * fx - np.sin(pa) * fy
        py += np.sin(pa) * fx + np.cos(pa) * fy
        pa += yaw_gain * (ya[i] - ya[i - 1])
    return px, py, pa


def truth_at(i, S, ang, gs_truth, centre, cache):
    '''reference pose of scan i: the best place of a wide search (radius 3 m around centre, EVERY heading, 24 ICP seeds,
    10 iterations) -> (pose, share, lead) ; lead < 0.15 or share < 0.8 = ambiguous (shown as ?)'''
    if i in cache:
        return cache[i]
    hy = gs_truth.search(S[i], ang, window=(centre[0], centre[1], 3.0))
    if not hy:
        cache[i] = (None, 0.0, 0.0)
    else:
        cache[i] = (np.asarray(hy[0]['pose'], float), float(hy[0]['share']), float(gs_truth.lead(hy)))
    return cache[i]


def pose_err(p, tr):
    return float(np.hypot(*(np.asarray(p[:2]) - tr[:2]))), float(np.degrees(abs(wrap(p[2] - tr[2]))))


def start_gate(r, ang, pose, det, scm=1.6, cdeg=20.0, match=0.6, obj_d=0.3, laser_x=0.13, align=False):
    '''agent_node start-clear gate (H2H on, detections ignored) at a standing scan with the accepted pose ->
    'clear' / 'wall?' (a return 0.15-0.3 m off a mapped wall: start_clear_max) / 'OBJECT' (> 0.3 m: race_start_obj_max)'''
    cm = det.cmap
    r = np.asarray(r, float)
    u = np.isfinite(r[::8]) & (r[::8] > 0.3) & (r[::8] < 8.0) & (np.abs(ang[::8]) > np.radians(25.0))
    qx = pose[0] + laser_x * np.cos(pose[2]) + r[::8][u] * np.cos(pose[2] + ang[::8][u])
    qy = pose[1] + laser_x * np.sin(pose[2]) + r[::8][u] * np.sin(pose[2] + ang[::8][u])
    if not (u.sum() >= 20 and np.mean(np.abs(cm.signed(qx, qy)[0]) < 0.15) >= match):
        near = np.sum((np.abs(ang) <= np.radians(10.0)) & np.isfinite(r) & (r > 0.05) & (r < 0.45)) >= 5
        return 'nomatch+near' if near else 'nomatch'
    ok = (np.abs(ang) <= np.radians(cdeg)) & np.isfinite(r) & (r > 0.05) & (r < scm)
    if not ok.any():
        return 'clear'
    lx, ly, yaw = pose[0] + laser_x * np.cos(pose[2]), pose[1] + laser_x * np.sin(pose[2]), pose[2]
    if align:
        ma = np.isfinite(r) & (r > 0.1) & (r < float(det.cfg.get('align_r', 8.0)))
        ia = np.flatnonzero(ma)[::4]
        T, aok = det._align(r[ia] * np.cos(ang[ia]), r[ia] * np.sin(ang[ia]), lx, ly, yaw)
        if aok:
            lx, ly, yaw = lx + float(T[0]), ly + float(T[1]), yaw + float(T[2])
    d = cm.dist(lx + r[ok] * np.cos(yaw + ang[ok]), ly + r[ok] * np.sin(yaw + ang[ok]))
    if int(np.sum(d > obj_d)) >= 3:
        return 'OBJECT'
    if int(np.sum(d > 0.15)) >= 3:
        return 'wall?'
    return 'clear'


def replay(h, D, S, ts, ang, gs, ov, K, t_end, min_hold=2.0, retry_s=8.0, retry_clear=0.0):
    rel = Relocator(gs, **ov)
    now = [h['t']]
    rel.clock = lambda: now[0]
    anchors = [np.array(a) for a in h['anchors']]
    prior = anchors[0] if anchors else None
    rel.reset(prior=prior, prior_extra=h['extra'], anchors=anchors)
    rel.carried = False
    i0 = int(np.searchsorted(ts, h['t'], side='left'))
    crash = S[i0]
    carried = False
    busy = None                     # (t_done, hyps, t_scan, op, local, ms)
    acc, acc_t = None, None
    n = 0
    why_in_place = h['why'].startswith(('wheels', 'driving', 'pushing'))
    for i in range(i0, len(ts)):
        t = float(ts[i])
        if t > t_end:
            break
        now[0] = t
        r = S[i]
        k = interp_pose(D, t)
        v = float(D['v'][k])
        if not carried and scan_moved(crash, r) > 0.5:
            carried = True
            rel.reset(prior=rel.prior, prior_extra=rel.prior_rad - rel.c['prior_r'], anchors=anchors)
            rel.carried = True
            acc = None
        standing = rel.still(t, r, v, ang)
        if standing <= 0.0:
            acc = None
        if busy is not None and t >= busy[0]:
            _, hyps, t_scan, op, local, ms = busy
            busy = None
            pose = rel.add(t, hyps, t_scan, open_share=op, local=local, ms=ms)
            if os.environ.get('RR_DBG'):
                lv = rel.last or {}
                b = lv.get('best') or {}
                bp = b.get('pose')
                print(f"    {t - h['t']:5.2f} st {(t_scan - rel.still_since) if rel.still_since else -1:4.1f} {lv.get('kind')} {lv.get('why')} "
                      + (f"best ({bp[0]:.2f},{bp[1]:.2f},{np.degrees(bp[2]):.0f}) s {gs.course_s(bp):.1f} sh {b['share']:.2f} th {b['through']:.2f} "
                         f"err {b['err']:.2f} sc {b['score']:.2f}" if bp is not None else '') + (' ACCEPT' if pose is not None else ''))
            if pose is not None and rel.still_since is not None and t_scan >= rel.still_since:
                acc, acc_t = np.asarray(pose, float), t_scan
        if busy is None and rel.due(t):
            win = rel.next_window()
            op = rel.open_share(r)
            c0 = time.perf_counter()
            hyps = gs.search(r, ang, window=win) if op >= rel.c['open_min'] else []
            pc = time.perf_counter() - c0
            n += 1
            busy = (t + K * pc, hyps, t, op, win is not None, 1e3 * K * pc)
        if acc is not None and (rel.still_since is None or acc_t < rel.still_since):
            acc = None
        if acc is None or t - h['t'] < min_hold:
            continue
        if not carried and why_in_place and t - h['t'] < retry_s:
            if not (retry_clear > 0 and t - h['t'] >= retry_clear and h['why'].startswith('driving') and front_clear(r, ang)):
                continue
        return dict(t_go=t - h['t'], pose=acc, tier=(rel.last or {}).get('tier', '-'), n=n, i_acc=int(np.searchsorted(ts, acc_t)),
                    t_put=(rel.still_since - h['t']) if rel.still_since is not None else None,
                    stand=(t - rel.still_since) if rel.still_since is not None else float('nan'), still_since=rel.still_since)
    return dict(t_go=None, pose=None, tier='-', n=n, last=(rel.last or {}).get('why', '-'), crash=getattr(rel, 'crash_last', '-'),
                still_since=rel.still_since)


def first_still(D, ts, t0, t1):
    '''put-down estimate: the last time in (t0, t1) the scan stopped changing for good (for the table only)'''
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('logs', nargs='+')
    ap.add_argument('--cfg', nargs='*', default=[], help="name=race_reloc string ('c53' and 'v17b' built in); name only = built-in")
    ap.add_argument('--k', type=float, default=22.0, help='car / PC search time factor (0 = calibrate on c53 window passes: 780 ms)')
    ap.add_argument('--csv', default='')
    ap.add_argument('--holds', default='', help='only these log:hold pairs, e.g. 0358:2,0358:4')
    a = ap.parse_args()
    cfgs = {}
    for x in (a.cfg or ['c53', 'v17b']):
        if '=' in x.split(',')[0] and x.split('=', 1)[0] in CFGS and '=' not in x.split('=', 1)[1][:1]:
            pass
        name, _, s = x.partition(':')
        cfgs[name] = kv(CFGS.get(name, '') if not s else s)
    L = ParticleLocalizer(MAP, laser_x=0.13)
    gss = {}

    def gs_for(course, ov):
        key = (course, tuple(sorted((k, v) for k, v in ov.items() if k in GlobalSearch.CFG)))
        if key not in gss:
            gss[key] = GlobalSearch(L, np.load(os.path.join(COURSES, course + '.npz'))['centerline'], **ov)
        return gss[key]
    K = a.k
    rows = []
    for d in a.logs:
        d = d.rstrip('/')
        run = re.search(r'run_(\d+_\d+)', d).group(1)
        import json
        course = json.load(open(os.path.join(d, 'run_meta.json'))).get('course', 'Final1216L_l1207')
        D, S, ts, ang, off = load_log(d)
        holds = parse_holds(d, off)
        for h in holds:
            if not h['anchors']:             # older logs: the node's anchor = the last valid PF pose before the hold
                k = interp_pose(D, h['t'])
                j = np.where((D['lval'][:k] > 0.5) & np.isfinite(D['lx'][:k]))[0]
                if len(j):
                    h['anchors'] = [(float(D['lx'][j[-1]]), float(D['ly'][j[-1]]))]
                    h['anchor_from_log'] = False
        gs_t = gs_for(course, dict(win_yaw_max=np.pi, win_top=24, win_iters=10))
        if course not in DET:
            from utils.h2h.detect import CourseMap, Detector
            DET[course] = Detector(CourseMap(os.path.join(COURSES, course + '.npz')), 0.13, {'align_iters': 4})
        for h in holds:
            tag = f'{run[-4:]}:{h["n"]}'
            if a.holds and tag not in a.holds.split(','):
                continue
            if not K:
                g0 = gs_for(course, {})
                i0 = int(np.searchsorted(ts, h['t']))
                rel0 = Relocator(g0)
                rel0.reset(prior=h['anchors'][0] if h['anchors'] else None, anchors=[np.array(q) for q in h['anchors']])
                w = rel0.crash_window()
                c0 = time.perf_counter()
                for _ in range(3):
                    g0.search(S[i0 + 5], ang, window=w)
                K = 0.78 / ((time.perf_counter() - c0) / 3)
                print(f'# K = {K:.1f} (c53 window pass on this PC -> 780 ms on the car)', flush=True)
            # replay until the logged go (or 40 s / the end of the standing for holds ended by hand)
            t_end = h['go'] if h['go'] is not None else h['t'] + 40.0
            if h['go'] is None:
                k0 = interp_pose(D, h['t'])
                mv = np.where((np.arange(len(D['t'])) > k0) & (np.abs(D['v']) > 0.5) & (D['t'] > h['t'] + 1.0))[0]
                if len(mv):
                    t_end = min(t_end, float(D['t'][mv[0]]))
            centre = np.asarray(h['go_pose'][:2]) if h['go'] is not None else np.asarray(h['anchors'][0] if h['anchors'] else (0, 0))
            cache = {}
            ig = int(np.searchsorted(ts, t_end)) - 3
            tr, tr_sh, tr_ld = truth_at(ig, S, ang, gs_t, centre, cache)
            row = dict(hold=tag, why=h['why'][:28], car_go=(h['go'] - h['t']) if h['go'] else None,
                       car_tier=h.get('go_tier', '-'), car_n=h.get('go_n'), truth=tr, truth_why=f'share {tr_sh:.2f} lead {tr_ld:.2f}',
                       amb=(tr_ld < 0.15 or tr_sh < 0.8))
            if h['go'] is not None and tr is not None:
                row['car_err'] = pose_err(h['go_pose'], tr)
            for name, ov in cfgs.items():
                gs = gs_for(course, ov)
                res = replay(h, D, S, ts, ang, gs, ov, K, t_end, retry_clear=RETRY_CLEAR.get(name, 0.0))
                if res['pose'] is not None:
                    ig_ = int(np.searchsorted(ts, h['t'] + res['t_go']))
                    res['gate'] = start_gate(S[ig_], ang, res['pose'], DET[course]) + '/' + \
                        start_gate(S[ig_], ang, res['pose'], DET[course], align=True)
                    ia = res['i_acc'] if scan_moved(S[res['i_acc']], S[ig]) > 0.3 else ig   # same standing as the go: its reference
                    tq, sq, lq = truth_at(ia, S, ang, gs_t, centre, cache)
                    if tq is not None:
                        res['err'] = pose_err(res['pose'], tq)
                        res['amb'] = lq < 0.15 or sq < 0.8
                row[name] = res
            rows.append(row)
            show(row, cfgs)
    if a.csv:
        with open(a.csv, 'w') as f:
            w = csv.writer(f)
            w.writerow(['hold', 'why', 'car_go', 'car_tier', 'car_err_m', 'car_err_deg'] + sum(
                [[f'{n}_go', f'{n}_tier', f'{n}_err_m', f'{n}_err_deg', f'{n}_n'] for n in cfgs], []))
            for r in rows:
                ce = r.get('car_err') or (np.nan, np.nan)
                line = [r['hold'], r['why'], r['car_go'], r['car_tier'], ce[0], ce[1]]
                for n in cfgs:
                    q = r[n]
                    e = q.get('err') or (np.nan, np.nan)
                    line += [q['t_go'], q['tier'], e[0], e[1], q['n']]
                w.writerow(line)


def show(r, cfgs):
    f = lambda x: '-' if x is None else f'{x:.1f}'          # noqa: E731
    ce = r.get('car_err')
    s = f"{r['hold']:8s} {r['why'][:22]:22s} car {f(r['car_go']):>5s}s {r['car_tier'][:12]:12s} " \
        + (f"{ce[0]:.2f}m/{ce[1]:.0f}d" if ce else 'err ?') + ' |'
    for n in cfgs:
        q = r[n]
        e = q.get('err')
        if q['t_go'] is None:
            s += f" {n}: > ({str(q.get('crash', ''))[:34]})"
        else:
            pd = q['t_go'] - q['t_put'] if q.get('t_put') is not None else float('nan')
            s += f" {n}: {q['t_go']:.1f}s (put+{pd:.1f}) {q['tier'][:10]} " + (f"{e[0]:.2f}m/{e[1]:.0f}d" + ('?' if q.get('amb') else '') if e else '?') \
                + f" gate {q.get('gate', '-')}"
        s += ' |'
    tr = r['truth']
    print(s + f"  ref {'-' if tr is None else f'({tr[0]:.2f},{tr[1]:.2f},{np.degrees(tr[2]):.0f})'} {r['truth_why']}", flush=True)


if __name__ == '__main__':
    main()
