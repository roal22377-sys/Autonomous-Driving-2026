#!/usr/bin/env python3
'''
Summary of agent_node's head-to-head log (h2h_mode shadow / active, h2h_log CSV; docs/H2H_CAR_1210.md):

    python3 tools/h2h_shadow_report.py logs/h2h_1210_150312.csv [more.csv ...] [--zones 3]

Per file: scans, localized share, laps (race-line s wraps), detections, tracks, modes, GB -> TRAIL / -> OT
triggers (per lap; on clean laps without an opponent every trigger is a false one: T0 / T2 gate 0 per lap), rows
with a trailing cap, how often the cap was applied (active), step times of detect / plan, the scan-to-map alignment,
and the places where clusters passed the filters (0.5 m bins in the map frame, counted once per lap). With --zones N:
spots seen in at least N laps are printed as `detect: ignore:` entries for the h2h_cfg yaml (persistent map
differences such as moved barriers; re-mapping the course is the better fix).
'''
import argparse

import numpy as np
import pandas as pd


def report(path, zones):
    d = pd.read_csv(path)
    v = d[d['valid'] == 1]
    print(f'== {path}')
    if not len(v):
        print('   no localized rows')
        return
    s = v['ego_s'].values
    lap = np.r_[0, np.cumsum(np.diff(s) < -10.0)]
    laps = int(lap[-1])
    modes = v['mode'].fillna('')
    prev = modes.shift()
    trail = (modes == 'TRAIL') & (prev == 'GB')
    ot = (modes == 'OT') & (prev != 'OT')
    dur = float(v['t'].iloc[-1] - v['t'].iloc[0])
    print(f'   {len(d)} rows, localized {len(v) / len(d) * 100:.1f}%, {dur:.0f} s, ~{laps} laps, moving (> 0.5 m/s) '
          f'{(v["ego_v"] > 0.5).mean() * 100:.0f}%')
    print(f'   detection frames with an obstacle {(v["n_obs"] > 0).sum()} ({(v["n_obs"] > 0).mean() * 100:.2f}%), '
          f'rows with a confirmed obstacle {v["opp_id"].notna().sum()}')
    print(f'   modes {modes.value_counts().to_dict()}; GB->TRAIL {int(trail.sum())} ({trail.sum() / max(laps, 1):.2f} '
          f'per lap), ->OT {int(ot.sum())}; rows with a cap {int(v["v_cap"].notna().sum())}, '
          f'cap applied {int(v["applied"].fillna(0).sum())}')
    for _, r in v[trail | ot].head(20).iterrows():
        print(f'     t {r.t:.2f} {r["mode"]} ego s {r.ego_s:.1f} ({r.pose_x:.2f}, {r.pose_y:.2f}) v {r.ego_v:.1f} | '
              f'obstacle {r.opp_kind} s {r.opp_s:.2f} d {r.opp_d:+.2f} size {r.opp_size:.2f} gap {r.gap:.2f} '
              f'vs {r.opp_vs:.2f} seen {r.opp_visible}')
    dm, sm = v['det_ms'].dropna(), v['step_ms'].dropna()
    print(f'   detect {dm.median():.2f} ms median, p99 {dm.quantile(.99):.2f}, max {dm.max():.2f}; plan step '
          f'{sm.median():.3f} ms median, p99 {sm.quantile(.99):.3f}, max {sm.max():.2f}; detection age median '
          f'{v["det_age"].median() * 1e3:.0f} ms')
    if 'align_ok' in v:
        print(f'   scan-to-map alignment used {v["align_ok"].mean() * 100:.1f}%, |dyaw| median '
              f'{np.degrees(v["align_dth"].abs().median()):.2f} deg p99 {np.degrees(v["align_dth"].abs().quantile(.99)):.2f}, '
              f'|dxy| p99 {np.hypot(v["align_dx"], v["align_dy"]).quantile(.99):.3f} m')
    spots = {}
    for (_, r), lp in zip(v.iterrows(), lap):
        if not isinstance(r.cand, str):
            continue
        for e in r.cand.split(';'):
            x, y, n, sz, edt, why = e.split(':')
            if why == 'ok':
                k = (round(float(x) * 2) / 2, round(float(y) * 2) / 2)
                spots.setdefault(k, set()).add(int(lp))
    if spots:
        top = sorted(spots.items(), key=lambda kv: -len(kv[1]))
        print('   clusters passing the filters (0.5 m bins, laps seen): '
              + ', '.join(f'({x:.1f}, {y:.1f}) {len(ls)}' for (x, y), ls in top[:12]))
        if zones:
            z = [(x, y) for (x, y), ls in top if len(ls) >= zones]
            if z:
                print('   h2h_cfg yaml:\n     detect:\n       ignore: [' + ', '.join(f'[{x:.2f}, {y:.2f}, 0.40]' for x, y in z) + ']')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('csv', nargs='+')
    ap.add_argument('--zones', type=int, default=0, help='print ignore zones for spots seen in at least this many laps')
    a = ap.parse_args()
    for p in a.csv:
        report(p, a.zones)


if __name__ == '__main__':
    main()
