#!/usr/bin/env python3
'''
(12/17) race walls put back by hand a few cm off, the node keeps its old map: copies of the course npz with single wall pieces moved
smoothly (the simulator's world only, SIM_TRACK). Grid refined 5 cm -> 1 cm, so 5 / 10 / 15 cm are exact and the ends taper (0.4 m).

  python tools/wall_shift_track.py OUT_DIR
Sets (s = race-line station, side +1 = left; clearance of the race line to that wall today):
  A  the wall nearest to the line in each region: hairpin exit right 9.6-11.2, S right 11.8-13.0, loop entry left 31.9-33.1, loop left 36.4-37.6
  B  the other side there: hairpin apex left 8.2-9.4, S left 13.0-14.3, loop entry right 28.8-30.4, loop left 39.2-40.4
  D  the tightest straights of the course: left 0.5-1.9 (0.28 m), right 17.2-19.2 (0.34 m)
  R  the other right walls the real car passes closely: s 20.8-22.4, 26.8-28.2
  L1 / L2 / H  one place each: loop left 39.0-40.5 (smallest real LiDAR gap: < 10 cm in 36 % of the car's passes), loop left 36.4-37.6,
     hairpin exit + S right
  in 05 / 10 / 15 cm toward the line;  Aout15 = set A 15 cm AWAY (the real move of 12/17 02:36 -> 06:10 was 15 cm outward at s 36.5-37.4)
'''
import os
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deform_track import Course                       # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACK = os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz')
UP = 5
SETS = {'A': [(9.6, 11.2, -1), (11.8, 13.0, -1), (31.9, 33.1, 1), (36.4, 37.6, 1)],
        'B': [(8.2, 9.4, 1), (13.0, 14.3, 1), (28.8, 30.4, -1), (39.2, 40.4, 1)],
        'D': [(0.5, 1.9, 1), (17.2, 19.2, -1)],
        'L1': [(39.0, 40.5, 1)], 'L2': [(36.4, 37.6, 1)], 'H': [(9.6, 11.2, -1), (11.8, 13.0, -1)], 'R': [(20.8, 22.4, -1), (26.8, 28.2, -1)]}


def profile(s, s0, s1, seed):
    '''0 .. 1 along the piece: cosine ends (0.4 m), +-15 % slow ripple inside'''
    rng = np.random.default_rng(seed)
    u = np.clip(np.minimum(s - s0, s1 - s) / 0.4, 0.0, 1.0)
    a, b = rng.uniform(0, 2 * np.pi, 2)
    rip = 0.5 * (np.sin(2 * np.pi * (s - s0) / 1.3 + a) + np.sin(2 * np.pi * (s - s0) / 0.8 + b))
    return np.where((s >= s0) & (s <= s1), 0.5 * (1 - np.cos(np.pi * u)) * (0.925 + 0.075 * rip), 0.0)


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    C = Course(TRACK)
    C.occ = np.kron(C.occ, np.ones((UP, UP), np.uint8))
    C.res /= UP
    C.z['resolution'] = np.float64(C.res)
    H, W = C.occ.shape
    jj, ii = np.meshgrid(np.arange(W), np.arange(H))
    S, D, _ = C.proj(C.org[0] + (jj + 0.5) * C.res, C.org[1] + (ii + 0.5) * C.res)
    free = C.occ > 128
    din, dout = distance_transform_edt(free) * C.res, distance_transform_edt(~free) * C.res      # free -> wall / wall -> free [m]
    jobs = [('base', None, 0.0)] + [(f'{k}in{cm:02d}', k, cm / 100.0) for k in SETS for cm in (5, 10, 15)] + [('Aout15', 'A', -0.15)]
    for name, k, sh in jobs:
        f, txt = free.copy(), []
        for n, (s0, s1, side) in enumerate(SETS.get(k, [])):
            dl = abs(sh) * profile(S, s0, s1, 100 * ord(k[0]) + 10 * len(k) + n + (int(k[1]) if len(k) > 1 else 0))
            near = (np.sign(D) == side) & (np.abs(D) < 1.6) & (dl > 0)
            m = near & (free & (din <= dl) if sh > 0 else ~free & (dout <= dl))
            f[m] = sh < 0
            txt.append(f's {s0}-{s1} {"left" if side > 0 else "right"} max {dl[near].max() * 100:.0f} cm, {int(m.sum())} cells')
        C.save(np.where(f, 255, 0), os.path.join(out, f'{name}.npz'), name)
        print(name, '|', '; '.join(txt), flush=True)


if __name__ == '__main__':
    main()
