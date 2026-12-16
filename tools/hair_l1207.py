#!/usr/bin/env python3
'''(12/16 sim calibration) hairpin + S section metrics in Final1216L_l1207 WORLD coordinates, for car logs and agent_sim_h2h npz traces.

Every pose (car: particle-filter /loc_pose at its scan stamp; sim: true CG) is projected on the l1207 race line, so a run on another line
(cx178: its s 17.3 = l1207 s 17.748) is timed on the same physical gates.

    python tools/hair_l1207.py 2018 2046 out/a/*.npz ...     (numbers = logs/run_1216_<n>_extracted)

Per flying pass through s 4 -> 17.3 (speed at s 4 > 3.5 m/s): sectors s4-8.6 / 8.6-11 / 11-17.3 and the contiguous s4-17.3, flying lap
(s 0 -> s 0, < 13 s), hairpin vmin (s 8-10; wheel / body speed), speed command at s 9.2, hairpin RE-BRAKE (r185 definition: an interior
peak of the filtered speed command in s 7-9.6 with prominence >= 0.25 m/s; the drop after it), low-speed brake events (simhair.py).
'''
import glob
import os
import sys

import numpy as np
from scipy.signal import find_peaks
from scipy.spatial import cKDTree

LINE = '/home/daehyeok/projects/ad_carnext/src/f1tenth/installation/maps_real/Final1216L_l1207.npz'
LOGS = '/home/daehyeok/projects/ad_carnext/logs'
LOGS2 = '/tmp/claude-1000/s/822700645467/scratchpad/cal/logs'   # (12/16 21:20 runs, not in the ad_carnext checkout)
COLS = ('t x y v s gap o_v o_x o_y cmd_v cmd_steer mode v_cap act_before act_after trk_vs trk_gap opp_id n_tracks contact '
        'laps trk_d o_d ego_d yaw vo delta nx ny nyaw').split()
C = {k: i for i, k in enumerate(COLS)}

_A = np.load(LINE, allow_pickle=True)
_rl = _A['raceline'].astype(float)
_S0 = np.r_[0, np.cumsum(np.hypot(*np.diff(_rl, axis=0).T))]
_L = float(_S0[-1] + np.hypot(*(_rl[0] - _rl[-1])))
# dense (1 cm) resampling for the projection
_sd = np.arange(0.0, _S0[-1], 0.01)
_P = np.c_[np.interp(_sd, _S0, _rl[:, 0]), np.interp(_sd, _S0, _rl[:, 1])]
_T = cKDTree(_P)


def lateral(x, y, s):
    '''signed offset from the l1207 line [m], + left'''
    i = np.clip(np.searchsorted(_sd, s), 1, len(_sd) - 1)
    tx = _P[i] - _P[i - 1]
    tx /= np.linalg.norm(tx, axis=1)[:, None]
    return (x - _P[i, 0]) * (-tx[:, 1]) + (y - _P[i, 1]) * tx[:, 0]


def proj(x, y, win=1.5):
    '''progress along the line, continuous: each point takes the nearest line point within +-win m (mod L) of the previous
    point's progress (the S complex folds the line close to itself: a global nearest point jumps between branches)'''
    d, j = _T.query(np.c_[x, y], k=60)
    s = np.empty(len(x))
    prev = None
    for i in range(len(x)):
        c = _sd[j[i]]
        if prev is not None:
            ds = (c - prev + _L / 2) % _L - _L / 2
            ok = np.abs(ds) <= win
            if ok.any():
                s[i] = c[ok][0]
                prev = s[i]
                continue
        s[i] = c[0]
        prev = s[i]
    return s


def passes(t, s, keep_ok=None):
    '''unwrapped monotone progress -> list of (t(s) interpolator, i0, i1) per flying section pass, plus lap times'''
    su = s.copy()
    jumps = np.diff(s)
    su[1:] += np.cumsum(np.where(jumps < -_L / 2, _L, np.where(jumps > _L / 2, -_L, 0.0)))
    su = np.maximum.accumulate(su)
    out, laps = [], []
    k0, k1 = int(np.ceil(su[0] / _L)), int(np.floor(su[-1] / _L))
    for k in range(k0, k1 + 1):
        a, b = k * _L + 4.0, k * _L + 17.3
        if su[0] <= a - 1.0 and su[-1] >= b:
            m = (su[:-1] >= a - 1.0) & (su[:-1] <= b)
            if np.diff(su)[m].max(initial=0.0) < 1.0:          # no pose jump / respawn inside the section
                out.append((k * _L, su))
        if su[0] <= k * _L and su[-1] >= (k + 1) * _L:
            ta, tb = np.interp([k * _L, (k + 1) * _L], su, t)
            if tb - ta < 13.0:
                laps.append(tb - ta)
    return out, laps


def section(t, su, base, vw, vb, cmd, d=None):
    g = lambda x: float(np.interp(base + x, su, t))
    t4, t86, t11, t173 = g(4.0), g(8.6), g(11.0), g(17.3)
    sl = su - base
    m = (sl > 8.0) & (sl < 10.0)
    w = (sl >= 7.0) & (sl <= 9.6)
    r = dict(A=t86 - t4, B=t11 - t86, Cc=t173 - t11, S=t173 - t4, v4=float(np.interp(base + 4.0, su, vw)),
             vmin_w=float(vw[m].min()) if m.any() else np.nan, vmin_b=float(vb[m].min()) if m.any() and vb is not None else np.nan,
             cmd92=float(np.interp(base + 9.2, su, cmd)))
    c = cmd[w]
    rb, drop = 0, 0.0
    if len(c) > 4:
        pk, pr = find_peaks(c, prominence=0.25)
        for p, q in zip(pk, pr['prominences']):
            if 0 < p < len(c) - 1:
                d_ = float(c[p] - c[p:].min())
                if d_ >= 0.25:
                    rb, drop = 1, max(drop, d_)
    r.update(rebrake=rb, rb_drop=drop)
    if d is not None:
        for q in (6.7, 9.2, 10.5, 14.5):
            r[f'd{q}'] = float(np.interp(base + q, su, d))
    return r


def car_run(n):
    import pandas as pd
    D = f'{LOGS}/run_1216_{n}_extracted'
    if not os.path.isdir(D):
        D = f'{LOGS2}/run_1216_{n}_extracted'
    od = pd.read_csv(f'{D}/odom.csv')
    off = float(np.median(od['header.stamp'] - od['t']))
    lp = pd.read_csv(f'{D}/loc_pose.csv')
    tp = lp['header.stamp'].values - off
    x, y = lp['pose.position.x'].values, lp['pose.position.y'].values
    o = np.argsort(tp)
    tp, x, y = tp[o], x[o], y[o]
    dv = pd.read_csv(f'{D}/driving.csv')
    dv = dv[dv['mode'] == 'auto']
    dr = pd.read_csv(f'{D}/drive.csv')
    # body speed from the pose over +-0.1 s (projected progress is too step-like on a curve: use the xy path)
    vb = np.full(len(tp), np.nan)
    for i in range(len(tp)):
        j0, j1 = np.searchsorted(tp, tp[i] - 0.1), np.searchsorted(tp, tp[i] + 0.1) - 1
        if j1 > j0 and tp[j1] - tp[j0] > 0.1:
            seg = np.hypot(np.diff(x[j0:j1 + 1]), np.diff(y[j0:j1 + 1])).sum()
            vb[i] = seg / (tp[j1] - tp[j0])
    vw = np.interp(tp, od['t'].values, od['twist.twist.linear.x'].values)
    cmd = np.interp(tp, dr['t'].values, dr['drive.speed'].values)
    # keep auto stretches only
    ta = dv['t'].values
    auto = np.zeros(len(tp), bool)
    if len(ta):
        gaps = np.nonzero(np.diff(ta) > 0.5)[0]
        starts, ends = np.r_[ta[0], ta[gaps + 1]], np.r_[ta[gaps], ta[-1]]
        for a_, b_ in zip(starts, ends):
            auto |= (tp >= a_) & (tp <= b_)
    s = proj(x, y)
    dd = lateral(x, y, s)
    res, laps = [], []
    # split on non-auto gaps
    idx = np.nonzero(auto)[0]
    if len(idx) == 0:
        return res, laps
    br = np.nonzero(np.diff(idx) > 1)[0]
    for seg in np.split(idx, br + 1):
        if len(seg) < 20:
            continue
        sl = slice(seg[0], seg[-1] + 1)
        ps, lp_ = passes(tp[sl], s[sl])
        laps += lp_
        for base, su in ps:
            r = section(tp[sl], su, base, vw[sl], vb[sl], cmd[sl], dd[sl])
            if r['v4'] > 3.5 and r['S'] < 6.0:
                res.append(r)
    return res, laps


def sim_file(f):
    z = np.load(f, allow_pickle=True)
    res, laps = [], []
    for k in z.keys():
        T = z[k]
        if T.ndim != 2 or len(T) < 50:
            continue
        t, x, y = T[:, 0], T[:, 1], T[:, 2]
        s = proj(x, y)
        vb = T[:, C['v']]
        vw = T[:, C['vo']] if T.shape[1] > C['vo'] else vb
        cmd = T[:, C['cmd_v']]
        dd = lateral(x, y, s)
        ps, lp_ = passes(t, s)
        laps += lp_
        for base, su in ps:
            r = section(t, su, base, vw, vb, cmd, dd)
            if r['v4'] > 3.5 and r['S'] < 6.0:
                res.append(r)
    return res, laps


def report(name, res, laps):
    if not res:
        print(f'{name:28s} no flying sections')
        return
    a = {k: np.array([r[k] for r in res]) for k in res[0]}
    med = lambda k: np.nanmedian(a[k])
    print(f'{name:28s} n {len(res):2d} lap {np.median(laps) if laps else np.nan:5.2f} ({len(laps):2d}) | s4-8.6 {med("A"):.3f} 8.6-11 {med("B"):.3f} '
          f'11-17.3 {med("Cc"):.3f} | s4-17.3 {med("S"):.3f} (mean {np.mean(a["S"]):.3f}) | vmin w {med("vmin_w"):.2f} b {med("vmin_b"):.2f} | '
          f'cmd@9.2 {med("cmd92"):.2f} | rebrake {int(a["rebrake"].sum())}/{len(res)} drop {np.median(a["rb_drop"][a["rebrake"] > 0]) if a["rebrake"].any() else 0:.2f}'
          + (' | d ' + ' '.join(f'{med(k):+.2f}' for k in ('d6.7', 'd9.2', 'd10.5', 'd14.5')) if 'd6.7' in a else ''))


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        if arg.isdigit():
            report(f'car {arg}', *car_run(arg))
        else:
            for f in sorted(glob.glob(arg)):
                report(os.path.basename(os.path.dirname(f)) + '/' + os.path.basename(f)[:-4], *sim_file(f))
