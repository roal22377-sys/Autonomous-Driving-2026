#!/usr/bin/env python3
'''
(12/16 night) HYBRID shortcut line: the LONG race line everywhere except the passage, where the shortcut line is spliced in.
The model (trained on the long line) then sees exactly its long-route line in the hairpin / S complex; only the passage window
(driven by the passage controller anyway) differs. Walls / centerline / widths are taken from the shortcut course npz.

    python tools/shortcut_line.py LONG.npz SHORT.npz OUT.npz [--cut 27.4,27.0,33.64,41.3]

--cut = long s where the line leaves the long line, shortcut s where it joins the shortcut line, shortcut s where it leaves it,
long s where it rejoins the long line (defaults: Final1216L_l1207 / Final1215S_l1207, joints 5 / 3 cm apart). The result starts at
the long line's s 0 (start line); its s equals the long line's up to the first cut. Joints are smoothed over +-0.6 m.
'''
import argparse
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, 'src/f1tenth')]
from utils.raceline import resample_closed   # noqa: E402


def s_of(xy):
    return np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('long')
    ap.add_argument('short')
    ap.add_argument('out')
    ap.add_argument('--cut', default='27.4,27.0,33.64,41.3')
    a = ap.parse_args()
    lA, sA, sB, lB = (float(q) for q in a.cut.split(','))
    Lz, S = np.load(a.long), dict(np.load(a.short))
    rl, rs = Lz['raceline'].astype(float), S['raceline'].astype(float)
    sl, ss = s_of(rl), s_of(rs)
    p_start, p_pass, p_end = rl[sl < lA], rs[(ss >= sA) & (ss < sB)], rl[sl >= lB]
    xy = np.vstack([p_start, p_pass, p_end])
    gaps = np.linalg.norm(np.diff(np.vstack([xy, xy[:1]]), axis=0), axis=1)
    xy, _ = resample_closed(xy, 0.1)
    J = [int(np.argmin(np.linalg.norm(xy - p, axis=1))) for p in (p_start[-1], p_pass[0], p_pass[-1], p_end[0])]
    n = len(xy)
    for _ in range(3):
        sm = xy.copy()
        for j in J:
            for d in range(-6, 7):
                i = (j + d) % n
                sm[i] = xy[[(i + q) % n for q in range(-2, 3)]].mean(0)
        xy = sm
    xy, Ln = resample_closed(xy, 0.1)
    dl, il = cKDTree(Lz['raceline']).query(xy)
    ds_, is_ = cKDTree(S['raceline']).query(xy)
    S['raceline'] = xy.astype(np.float32)
    S['raceline_v'] = np.where(dl <= ds_, Lz['raceline_v'][il], S['raceline_v'][is_]).astype(np.float32)   # reference only (the node plans its own)
    S['raceline_source'] = np.array('hybrid_long_short')
    np.savez_compressed(a.out, **S)
    s = s_of(xy)
    k_pass = [float(s[np.argmin(np.linalg.norm(xy - p, axis=1))]) for p in (p_pass[0], p_pass[-1])]
    print(f'[line] {a.out}: length {Ln:.2f} m ({len(xy)} pts), largest joint gap before smoothing {gaps.max():.3f} m, '
          f'shortcut part at s {k_pass[0]:.2f}-{k_pass[1]:.2f}')


if __name__ == '__main__':
    main()
