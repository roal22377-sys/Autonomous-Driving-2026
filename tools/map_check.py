#!/usr/bin/env python3
'''
(12/17 P45) Does the map still match the track? Per car log: every 2nd scan with a valid /loc_pose (same stamp), the scan points
(< 8 m, laser 0.13 m ahead of base_link) are put on the map with that pose and their distance to the nearest map wall point is taken.
  per sector (centerline s bins) and standing / driving: on-map share (d < 0.10 m), point-to-map distance p50 / p90 [m]
  OFF-MAP hot spots: 0.25 m cells where points with d > 0.25 m were seen in >= 20 % of the scans that looked at the cell
  (= something not on the map: moved cones, boxes, people, a shifted board), with the course s / d (left of the centerline)
  H2H ghosts: the opponent positions of trail_only / new rows (h2h_*.csv) for comparison
usage: python tools/map_check.py logs/run_1217_0454_extracted logs/run_1217_0610_extracted ... [--map maps/run_1216_1335]
'''
import argparse
import csv
import glob
import os
import sys
from collections import defaultdict

import numpy as np
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src/f1tenth'))
from utils.localizer import read_map    # noqa: E402

CELL = 0.25


def course(path):
    z = np.load(path)
    cl = np.asarray(z['centerline'], float)[:, :2]
    seg = np.roll(cl, -1, 0) - cl
    L = np.sqrt((seg ** 2).sum(1))
    s = np.concatenate([[0.0], np.cumsum(L)])[:-1]
    return cl, seg, L, s, float(L.sum())


def sd(C, xy):
    cl, seg, L, s, Lt = C
    tr = cKDTree(cl)
    _, i = tr.query(xy)
    i = np.atleast_1d(i)
    d0 = xy - cl[i]
    w = np.clip((d0 * seg[i]).sum(1) / np.maximum(L[i] ** 2, 1e-9), 0, 1)
    h = np.arctan2(seg[i, 1], seg[i, 0])
    dd = -np.sin(h) * d0[:, 0] + np.cos(h) * d0[:, 1]
    return (s[i] + w * L[i]) % Lt, dd


def run(path, tree, C, every=2, sec=6.0):
    z = np.load(os.path.join(path, 'scan.npz'))
    st, R = z['stamp'], z['ranges']
    a = float(z['angle_min']) + float(z['angle_increment']) * np.arange(R.shape[1])
    lp = {}
    for r in csv.DictReader(open(os.path.join(path, 'loc_pose.csv'))):
        if r['header.frame_id'] == 'map':
            lp[round(float(r['header.stamp']), 3)] = (float(r['pose.position.x']), float(r['pose.position.y']),
                                                     2 * np.arctan2(float(r['pose.orientation.z']), float(r['pose.orientation.w'])))
    od = list(csv.DictReader(open(os.path.join(path, 'odom.csv'))))
    ot = np.array([float(r['header.stamp']) for r in od])
    ov = np.array([float(r['twist.twist.linear.x']) for r in od])
    stats = defaultdict(list)                 # (sector, standing) -> per-scan (share, p50, p90)
    seen, off = defaultdict(int), defaultdict(int)
    n_used = n_lost = 0
    for k in range(0, len(st), every):
        p = lp.get(round(float(st[k]), 3))
        if p is None:
            n_lost += 1
            continue
        r = R[k]
        m = np.isfinite(r) & (r > 0.1) & (r < 8.0)
        if m.sum() < 100:
            continue
        lx, ly = 0.13 + r[m] * np.cos(a[m]), r[m] * np.sin(a[m])
        c, s_ = np.cos(p[2]), np.sin(p[2])
        P = np.c_[p[0] + c * lx - s_ * ly, p[1] + s_ * lx + c * ly]
        d, _ = tree.query(P)
        v = float(np.interp(st[k], ot, ov))
        stand = abs(v) < 0.1
        cs, _ = sd(C, np.array([[p[0], p[1]]]))
        key = (int(cs[0] // sec), stand)
        stats[key].append((float((d < 0.10).mean()), float(np.median(d)), float(np.percentile(d, 90))))
        cells = np.floor(P / CELL).astype(int)
        cu = {tuple(q) for q in cells}
        for q in cu:
            seen[q] += 1
        for q in {tuple(q) for q in cells[d > 0.25]}:
            off[q] += 1
        n_used += 1
    return stats, seen, off, n_used, n_lost


def ghosts(path):
    out = []
    for f in glob.glob(os.path.join(path, 'h2h_*.csv')):
        for r in csv.DictReader(open(f)):
            if r.get('reason') == 'trail_only' or r.get('opp_kind') == 'new':
                try:
                    out.append((float(r['opp_s']), float(r['opp_d']), float(r['ego_s']), r['opp_kind'], float(r['v_cap'] or 'nan')))
                except ValueError:
                    pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--map', default='maps/run_1216_1335')
    ap.add_argument('--course', default='src/f1tenth/tracks/Final1216L_l1207.npz')
    ap.add_argument('--sec', type=float, default=6.0)
    a = ap.parse_args()
    pts, res, org = read_map(os.path.join(REPO, a.map))
    tree = cKDTree(pts)
    cpath = a.course if os.path.isabs(a.course) else os.path.join(REPO, a.course)
    if not os.path.exists(cpath):
        cpath = glob.glob(os.path.join(REPO, '**', 'Final1216L_l1207.npz'), recursive=True)[0]
    C = course(cpath)
    res_all = {}
    for p in a.runs:
        name = os.path.basename(p.rstrip('/')).replace('run_', '').replace('_extracted', '')
        res_all[name] = run(p, tree, C, sec=a.sec) + (ghosts(p),)
        st, seen, off, nu, nl = res_all[name][:5]
        print(f'\n== {name}: {nu} scans used, {nl} without a valid pose (every 2nd scan)')
        print('  sector s [m]   | driving: scans on-map  d50   d90 | standing: scans on-map  d50   d90')
        for sc in range(int(np.ceil(C[4] / a.sec))):
            row = f'  {sc * a.sec:4.0f}-{(sc + 1) * a.sec:4.0f}     |'
            for stand in (False, True):
                v = np.array(st.get((sc, stand), [])).reshape(-1, 3)
                row += (f' {len(v):5d}  {np.median(v[:, 0]):5.3f} {np.median(v[:, 1]):5.3f} {np.median(v[:, 2]):5.3f} |' if len(v)
                        else '     -      -     -     - |')
            print(row)
    # off-map hot spots per run
    names = list(res_all)
    hot = {}
    for n in names:
        off, nu = res_all[n][2], max(res_all[n][3], 1)
        hot[n] = {q: 1000.0 * off[q] / nu for q in off}      # scans with off-map points in the cell per 1000 scans used
    allq = set().union(*[set(h) for h in hot.values()])
    rows = []
    for q in allq:
        fr = [hot[n].get(q, np.nan) for n in names]
        if np.nanmax(fr) >= 50:
            rows.append((q, fr))
    rows.sort(key=lambda t: -np.nanmax(t[1]))
    print(f'\nOFF-MAP cells (0.25 m): scans with points > 0.25 m off the map in the cell, per 1000 scans used (>= 50 in any run), top 40')
    print('   x      y      s     d   | ' + ' '.join(f'{n:>9s}' for n in names))
    xy = np.array([[(q[0] + 0.5) * CELL, (q[1] + 0.5) * CELL] for q, _ in rows[:40]]).reshape(-1, 2)
    if len(xy):
        S, D = sd(C, xy)
        for (q, fr), (x, y), s_, d_ in zip(rows[:40], xy, S, D):
            print(f' {x:6.2f} {y:6.2f} {s_:6.2f} {d_:+5.2f} | ' + ' '.join(f'{f:9.0f}' if np.isfinite(f) else '        -' for f in fr))
    # new in the later runs: hot (>= 0.3) in a later run, < 0.1 / unseen in the earliest
    if len(names) >= 2:
        print(f'\nNEW off-map cells: >= 50 / 1000 scans in {names[-2:]} and < 10 in {names[:-2]} (d: + left of the centerline)')
        new = [(q, fr) for q, fr in rows if all((np.isfinite(f) and f >= 50) for f in fr[-2:])
               and all((not np.isfinite(f) or f < 10) for f in fr[:-2])]
        xy = np.array([[(q[0] + 0.5) * CELL, (q[1] + 0.5) * CELL] for q, _ in new]).reshape(-1, 2)
        if len(xy):
            S, D = sd(C, xy)
            for (q, fr), (x, y), s_, d_ in sorted(zip(new, xy, S, D), key=lambda t: t[2]):
                print(f' {x:6.2f} {y:6.2f} s {s_:6.2f} d {d_:+5.2f} | ' + ' '.join(f'{f:5.0f}' if np.isfinite(f) else '    -' for f in fr))
        else:
            print('  none')
    for n in names:
        g = res_all[n][5]
        if g:
            G = np.array([(q[0], q[1], q[2], q[4]) for q in g])
            h, e = np.histogram(G[:, 0] % C[4], bins=np.arange(0, C[4] + 1, 1.0))
            top = np.argsort(-h)[:8]
            print(f'\nH2H ghost rows {n}: {len(g)}; opponent s (1 m bins, rows): ' +
                  ', '.join(f's {e[i]:.0f}-{e[i] + 1:.0f}: {h[i]} (d {np.nanmedian(G[(G[:, 0] >= e[i]) & (G[:, 0] < e[i] + 1), 1]):+.2f})'
                            for i in top if h[i] > 0))


if __name__ == '__main__':
    main()
