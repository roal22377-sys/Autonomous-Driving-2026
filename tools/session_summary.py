#!/usr/bin/env python3
'''(12/13) one line per car session: laps cut at the race-line start, the standing-start 5-lap total (qualifying format:
from the first autonomous motion until the car has driven 5 race-line lengths), battery start / end / min, VESC faults,
FET / motor temperature, localization validity.

usage:  python3 tools/session_summary.py <course.npz> logs/run_1213_*_extracted [...]
        (course: the race line the car drove, e.g. src/f1tenth/installation/maps_real/Qualify1211_l1207.npz)
Arc position = the localization pose projected onto the race line (local window, unwrapped). The loc pose jitters a few
cm, which is harmless for lap times (0.01 s) but not for speed / acceleration (use odom for those).
'''
import os
import sys
import numpy as np
import pandas as pd


def arc(P, Ls, x, y):
    n = len(P)
    i0 = int(np.argmin((P[:, 0] - x[0]) ** 2 + (P[:, 1] - y[0]) ** 2))
    idx = [i0]
    for a, b in zip(x[1:], y[1:]):
        w = (idx[-1] + np.arange(-10, 60)) % n
        idx.append(int(w[np.argmin((P[w, 0] - a) ** 2 + (P[w, 1] - b) ** 2)]))
    L = Ls[-1]
    s = Ls[np.array(idx)]
    return np.unwrap(s / L * 2 * np.pi) * L / (2 * np.pi)


def main():
    course, logs = sys.argv[1], sys.argv[2:]
    z = np.load(course, allow_pickle=True)
    P = z['raceline'].astype(float)
    ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1)
    Ls = np.r_[0, np.cumsum(ds)]
    L = Ls[-1]
    print(f'race line {L:.2f} m ({os.path.basename(course)})')
    for lg in logs:
        name = os.path.basename(lg.rstrip('/')).replace('_extracted', '')
        try:
            d0 = pd.read_csv(f'{lg}/driving.csv')
        except FileNotFoundError:
            print(f'{name}: no driving.csv')
            continue
        auto = d0['mode'].astype(str).str.contains('auto', na=False)
        d = d0[auto & (d0.loc_valid > 0)].dropna(subset=['loc_x']).reset_index(drop=True)
        if len(d) < 50:
            print(f'{name}: no autonomous driving with localization')
            continue
        t, x, y = d.t.values, d.loc_x.values, d.loc_y.values
        sc = arc(P, Ls, x, y)
        laps = [float(np.interp((k + 1) * L, sc, t) - np.interp(k * L, sc, t))
                for k in range(int(np.ceil(sc[0] / L)), int(sc[-1] // L))]
        moving = np.flatnonzero(d.odom_speed.values > 0.3)
        five = None
        if len(moving):
            t_go, s_go = t[moving[0]], sc[moving[0]]
            if sc[-1] >= s_go + 5 * L:
                five = float(np.interp(s_go + 5 * L, sc, t) - t_go)
        b = d0.battery_v.dropna()
        b = b[b > 5]
        try:
            sn = pd.read_csv(f'{lg}/sensors_core.csv', usecols=['t', 'state.fault_code', 'state.temp_fet', 'state.temp_motor'])
            fc = sn['state.fault_code'].fillna(0).values
            faults = int(np.sum((fc[1:] != 0) & (fc[:-1] == 0)))
            tf, tm = sn['state.temp_fet'].max(), sn['state.temp_motor'].max()
            temp = f'FET {tf:.0f} C, motor {tm:.0f} C' if (tf > 0 or tm > 0) else 'temperature not reported'
        except (FileNotFoundError, ValueError):
            faults, temp = None, 'n/a'
        valid = 100.0 * (d0[auto].loc_valid > 0).mean()
        lt = np.array(laps)
        fly = lt[1:] if len(lt) > 1 else lt
        print(f'{name}: {len(laps)} laps {np.round(lt, 2).tolist()}')
        print(f'   flying laps mean {fly.mean():.2f} s, best {fly.min():.2f} s, sd {fly.std():.2f} | standing-start 5 laps '
              f'{"%.2f s" % five if five else "n/a (< 5 laps)"} | battery {b.iloc[0]:.2f} -> {b.iloc[-1]:.2f} V '
              f'(min {b.min():.2f}) | VESC faults {faults} | {temp} | loc valid {valid:.1f} %')
        if len(lt) >= 8:
            h = len(lt) // 2
            print(f'   first half mean {lt[1:h].mean():.2f} s vs second half {lt[h:].mean():.2f} s (fade over the run)')


if __name__ == '__main__':
    main()
