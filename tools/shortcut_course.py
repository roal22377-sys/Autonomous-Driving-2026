#!/usr/bin/env python3
'''
(12/16 night) SHORTCUT course on the walls of a NEW map: keeps the shortcut race line (Final1215S_l1207: line, plan speeds,
centerline, widths) and rebuilds only the occupancy (walls) from the given map with tools/map_to_track.py's corridor logic
(the loop blocked as for Final1215S). The node uses the occupancy for the passage controller's scan-to-map alignment and the
H2H wall test, the simulator as its world. The map must be in the same frame as the 12/15 map (all 12/15-12/16 maps are:
same origin, the long line Final1216L_l1207 = Final1215L_l1207).

    python tools/shortcut_course.py maps/run_1216_1335 src/f1tenth/installation/maps_real/Final1216S_l1207.npz

Race day: run it on the morning map (map_dir of the race config), then re-check the line's wall clearance it prints
(passage s 28-34 must stay >= 0.25 m centre-to-wall; less -> the passage walls moved: do not race the shortcut).
'''
import os
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, 'tools'), os.path.join(REPO, 'src/f1tenth'), os.path.join(REPO, 'src/f1tenth/installation')]
import map_to_track as M   # noqa: E402

LINE = os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1215S_l1207.npz')
BLOCKS = [(-3.5, 1.5, -1.2, 3.5), (-3.0, -1.6, 0.8, 0.8)]      # the loop (race_day/Final1215S/track.log)


def main():
    mapdir, out = sys.argv[1], sys.argv[2]
    S = dict(np.load(LINE))
    free, res, org = M.read_map(mapdir)
    if not (np.allclose(org, S['origin'][:2]) and abs(res - float(S['resolution'])) < 1e-9):
        raise SystemExit(f'[error] map origin {org} / resolution {res} differ from the line\'s frame {S["origin"][:2]}: not the same map frame')
    path = S['raceline'].astype(float)
    occ, _, _, _ = M.build(free, res, org, np.vstack([path, path, path[:5]]), 2.5, 0.3, BLOCKS)
    old = S['occupancy']
    S['occupancy'] = occ
    np.savez_compressed(out, **S)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    ij = np.floor((path - org) / res).astype(int)
    for name, o in (('old (12/15) walls', old), ('new walls', occ)):
        d = (distance_transform_edt(o > 128) * res)[ij[:, 1], ij[:, 0]]
        m = (s > 28.0) & (s < 34.0)
        print(f'[course] {name}: line centre-to-wall min {d.min():.3f} m (s {s[d.argmin()]:.1f}), passage s 28-34 min {d[m].min():.3f} m '
              f'(s {s[m][d[m].argmin()]:.1f})')
    print(f'[course] wrote {out}: free cells {int((occ > 0).sum())} (old {int((old > 0).sum())}), changed {int(((occ > 0) != (old > 0)).sum())}')


if __name__ == '__main__':
    main()
