#!/usr/bin/env python3
'''
(12/17 P44) Offline replay of the race START GATE on a car log (ctl_*.csv per-scan PF diagnostics + odom.csv + scan.npz +
agent_node.log), as logged vs with the standing age exception (loc_still_m) honoured by the gate (locFresh 'age_still').

Per ctl tick: fresh = PF valid (pf_valid 1) and age <= max(loc_max_age, race_start_gate_age) -- or, NEW, the standing exception:
the PF result is <= loc_still_age old, the wheel odometry moved <= loc_still_m and <= 3 deg since its scan, the scan changed by
<= loc_still_scan (scan_moved) since that scan and the result explains >= loc_still_expl of it.
The gate (race_start_gate s) is open at a tick when the fresh run (no stale tick, no tick gap > 0.3 s) lasted >= race_start_gate s.
At each keyboard `r` (release line in the log): gate hold = first open tick at/after the release that stays open launch_s more.
Also counts the standing loss episodes (invalid runs) before the release = how often race_lost_stand / the grid prior fired.

usage: python tools/start_gate_replay.py logs/run_1217_0534_extracted [...] [--gate 1.0 --gate_age 0.35 --still_m 0.03]
'''
import argparse
import csv
import glob
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src/f1tenth'))
from utils.race_mode import scan_moved    # noqa: E402


def load(run):
    ctl = sorted(glob.glob(os.path.join(run, 'ctl_*.csv')))[0]
    rows = list(csv.DictReader(open(ctl)))
    T = np.array([float(r['t']) for r in rows])
    age = np.array([float(r['pf_age'] or 'nan') * 1e-3 for r in rows])
    val = np.array([int(float(r['pf_valid'] or 0)) for r in rows])
    ex = np.array([float(r['pf_expl'] or 'nan') for r in rows])
    why = [r['pf_why'] for r in rows]
    od = list(csv.DictReader(open(os.path.join(run, 'odom.csv'))))
    ot = np.array([float(r['header.stamp']) for r in od])
    ox = np.array([float(r['pose.pose.position.x']) for r in od])
    oy = np.array([float(r['pose.pose.position.y']) for r in od])
    oyaw = np.unwrap(np.array([2 * np.arctan2(float(r['pose.pose.orientation.z']), float(r['pose.pose.orientation.w'])) for r in od]))
    ov = np.array([float(r['twist.twist.linear.x']) for r in od])
    z = np.load(os.path.join(run, 'scan.npz'))
    rel = []
    for ln in open(os.path.join(run, 'agent_node.log')):
        m = re.search(r'\[(\d+\.\d+)\] \[agent_node\]: \[launch\] release \'([^\']+)\'', ln)
        if m:
            rel.append((float(m.group(1)), m.group(2)))
    wh = [float(m.group(1)) for m in re.finditer(r'wheels moving \+(\d+) ms after the release', open(os.path.join(run, 'agent_node.log')).read())]
    return dict(T=T, age=age, val=val, ex=ex, why=why, ot=ot, ox=ox, oy=oy, oyaw=oyaw, ov=ov, st=z['stamp'], R=z['ranges'], rel=rel, wh=wh)


def fresh_ticks(D, a):
    T, age, val, ex = D['T'], D['age'], D['val'], D['ex']
    lim = min(a.max_age, a.gate_age) if a.gate_age > 0 else a.max_age     # the preview itself is invalid past loc_max_age
    old = (val == 1) & (age <= lim)
    new = old.copy()
    still = np.zeros(len(T), bool)
    for i in np.nonzero((val == 1) & ~old)[0]:
        if a.still_m <= 0 or not np.isfinite(age[i]) or age[i] > a.still_age or not (ex[i] >= a.still_expl):
            continue
        t1, t0 = T[i], T[i] - age[i]
        dx = np.interp(t1, D['ot'], D['ox']) - np.interp(t0, D['ot'], D['ox'])
        dy = np.interp(t1, D['ot'], D['oy']) - np.interp(t0, D['ot'], D['oy'])
        dyaw = abs(np.interp(t1, D['ot'], D['oyaw']) - np.interp(t0, D['ot'], D['oyaw']))
        if np.hypot(dx, dy) > a.still_m or dyaw > np.radians(3.0):
            continue
        j0 = int(np.argmin(np.abs(D['st'] - t0)))
        j1 = int(np.argmin(np.abs(D['st'] - t1)))
        if abs(D['st'][j0] - t0) > 0.03 or abs(D['st'][j1] - t1) > 0.03:
            continue
        if scan_moved(D['R'][j0], D['R'][j1]) <= a.still_scan:
            still[i] = new[i] = True
    return old, new, still


def gate(T, ok, tr, a):
    '''hold [s] after the release tr: first tick >= tr where the fresh run >= a.gate and stays fresh a.launch_s more'''
    h0, t_prev, run_ok = None, None, []
    for i in range(len(T)):
        if t_prev is not None and T[i] - t_prev > 0.3:
            h0 = None
        t_prev = T[i]
        h0 = (h0 if h0 is not None else T[i]) if ok[i] else None
        run_ok.append(h0 is not None and T[i] - h0 >= a.gate)
    run_ok = np.array(run_ok)
    for i in np.nonzero((T >= tr) & run_ok)[0]:
        j = np.nonzero((T > T[i]) & (T <= T[i] + a.launch_s))[0]
        if np.all(ok[j]) and (len(j) == 0 or np.all(np.diff(T[np.r_[i, j]]) <= 0.3)):
            return T[i] - tr
    return float('nan')


def episodes(T, ok, t_end, t_start):
    m = (T >= t_start) & (T < t_end)
    b = ~ok[m]
    return int(np.sum(b[1:] & ~b[:-1]) + (1 if len(b) and b[0] else 0)), int(b.sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--gate', type=float, default=1.0)
    ap.add_argument('--gate_age', type=float, default=0.35)
    ap.add_argument('--max_age', type=float, default=0.25)
    ap.add_argument('--still_m', type=float, default=0.03)
    ap.add_argument('--still_age', type=float, default=1.0)
    ap.add_argument('--still_scan', type=float, default=0.12)
    ap.add_argument('--still_expl', type=float, default=0.75)
    ap.add_argument('--launch_s', type=float, default=0.3)
    ap.add_argument('--pre', type=float, default=20.0, help='standing window before the first release for the loss count [s]')
    a = ap.parse_args()
    print(f"{'run':10s} {'release':>9s} {'car wheels':>10s} | {'hold old':>8s} {'hold new':>8s} | ticks stale old/new (still ok) "
          f"| loss episodes {a.pre:.0f} s before r old/new")
    for run in a.runs:
        D = load(run)
        old, new, still = fresh_ticks(D, a)
        name = os.path.basename(run.rstrip('/')).replace('run_', '').replace('_extracted', '')
        for k, (tr, lab) in enumerate(D['rel'][:1]):
            # ticks before the first drive only (standing start): up to the first |v| > 0.5 after the release
            mv = D['ot'][(D['ot'] > tr) & (np.abs(D['ov']) > 0.5)]
            t_end = float(mv[0]) if len(mv) else tr + 10
            sel = D['T'] <= t_end + 2.0
            h_old = gate(D['T'][sel], old[sel], tr, a)
            h_new = gate(D['T'][sel], new[sel], tr, a)
            w_ = D['T'] < tr
            e_old = episodes(D['T'], old, tr, tr - a.pre)
            e_new = episodes(D['T'], new, tr, tr - a.pre)
            wh = f"+{D['wh'][k] / 1e3:.2f} s" if k < len(D['wh']) else '-'
            print(f"{name:10s} {lab:>9s} {wh:>10s} | {h_old:7.2f}s {h_new:7.2f}s | {int((~old & w_).sum()):4d}/{int((~new & w_).sum()):4d} "
                  f"({int((still & w_).sum())}) | {e_old[0]}/{e_new[0]} ({e_old[1]}/{e_new[1]} ticks)")


if __name__ == '__main__':
    main()
