#!/usr/bin/env python3
'''
Variants of a mapped real course (e.g. the qualifying course) for training: the same layout with the walls moved a
little, the way barriers get pushed by cars and are set up slightly differently on the day.
    python3 tools/real_variants.py src/f1tenth/installation/maps_real/Qualify1202.npz --n 40 --out DIR [--seed 0]
        [--shift 0.05 0.15] [--width 0.05] [--corr 1.0 3.0] [--min_half 0.45]
Per variant (random, smooth along the course):
  - every wall point moves by up to --shift [m] (a smooth displacement field, correlation length --corr [m]),
  - the corridor gets locally narrower or wider by up to --width [m] per side (threshold of the wall distance),
  - same topology as the source (the islands the course goes around stay, nothing merges), connected corridor,
    half width (left + right) >= --min_half everywhere, else the variant is redrawn.
Centerline re-centered between the new walls, widths and race line as tools/map_to_track.py (both directions).
Then give them the min-lap-time race line: tools/mintime_raceline.py DIR/*.npz --out DIR2 ... (CAR_PLAN_1202.md).
Output names: <source name>v<NN>.npz / <source name>v<NN>_rev.npz, plus DIR/variants.png (overview).
'''
import argparse
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import map_to_track as M      # noqa: E402  (same folder; sets the src/f1tenth path too)


def smooth_field(rng, shape, sigma_px):
    # (12/14 fix) normalise by the 99th percentile, not the single maximum: with the max, typical values were ~0.1-0.3, the
    # wall shift stayed < 0.5 px almost everywhere and the nearest-neighbour remap returned the SOURCE walls unchanged
    # (all Qualify1202 / Qualify1213 variants before 12/14 had identical walls; only the centerline / line changed)
    # also mode 'wrap': with 'nearest' the replicated edges dominate the variance and the interior field is tiny
    f = ndimage.gaussian_filter(rng.standard_normal(shape), sigma_px, mode='wrap')
    return np.clip(f / max(2.5 * f.std(), 1e-9), -1.0, 1.0)      # typical |f| ~0.3, |f| = 1 at ~2.5 sigma


def islands(free):
    lab, n = ndimage.label(~free)          # wall components: the outside + the islands
    return n


def variant(z, rng, a):
    occ = z['occupancy']
    res, org = float(z['resolution']), np.asarray(z['origin'], float)[:2]
    free0 = occ > 127
    H, W = free0.shape
    n_isl = islands(free0)
    c0 = np.asarray(z['centerline'], float)
    for attempt in range(30):
        A = rng.uniform(*a.shift)
        L = rng.uniform(*a.corr) / res
        dx, dy = smooth_field(rng, (H, W), L) * A / res, smooth_field(rng, (H, W), L) * A / res
        yy, xx = np.mgrid[0:H, 0:W].astype(float)
        free = ndimage.map_coordinates(free0.astype(np.float32), [yy - dy, xx - dx], order=1, mode='constant') > 0.5
        t = smooth_field(rng, (H, W), L) * rng.uniform(0.0, a.width)
        din = ndimage.distance_transform_edt(free) * res
        dout = ndimage.distance_transform_edt(~free) * res
        free = (free & (din > np.maximum(t, 0))) | (~free & (dout < np.maximum(-t, 0)))
        free[0, :] = free[-1, :] = False
        free[:, 0] = free[:, -1] = False
        # moved centerline: a point p of the source lands near p + d(p)
        ij = np.clip(np.floor((c0 - org) / res).astype(int), 0, [W - 1, H - 1])
        c = c0 + np.column_stack([dx[ij[:, 1], ij[:, 0]], dy[ij[:, 1], ij[:, 0]]]) * res
        lab, _ = ndimage.label(free)
        pij = np.clip(np.floor((c - org) / res).astype(int), 0, [W - 1, H - 1])
        seeds = lab[pij[:, 1], pij[:, 0]]
        if (seeds == 0).mean() > 0.02:
            continue
        free = lab == np.bincount(seeds[seeds > 0]).argmax()
        if islands(free) != n_isl:
            continue
        for _ in range(3):
            n = M.normals(c)
            dl, dr = M.cast(free, res, org, c, n, a.max_half), M.cast(free, res, org, c, -n, a.max_half)
            c = M.closed_resample(M.smooth_closed(c + n * ((dl - dr) / 2.0)[:, None], 15), 0.1)
        n = M.normals(c)
        wl, wr = M.cast(free, res, org, c, n, a.max_half), M.cast(free, res, org, c, -n, a.max_half)
        k = int(1.5 / 0.1) | 1
        med = lambda w: ndimage.median_filter(w, size=k, mode='wrap')
        wl, wr = np.minimum(wl, med(wl) + 0.2), np.minimum(wr, med(wr) + 0.2)
        if (wl + wr).min() < 2 * a.min_half:
            continue
        o = np.where(free, 255, 0).astype(np.uint8)
        return o, res, org, c, wl, wr, A, L * res, attempt
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('course', help='forward course file (<name>.npz from map_to_track.py)')
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--shift', type=float, nargs=2, default=(0.05, 0.15), help='[m] wall displacement amplitude range')
    ap.add_argument('--width', type=float, default=0.05, help='[m] max local narrowing / widening per side')
    ap.add_argument('--corr', type=float, nargs=2, default=(1.0, 3.0), help='[m] correlation length range')
    ap.add_argument('--min_half', type=float, default=0.45, help='[m] min half width (left+right)/2 of a variant')
    ap.add_argument('--max_half', type=float, default=2.5)
    a = ap.parse_args()
    z = np.load(a.course, allow_pickle=True)
    base = str(z['name']).replace('_rev', '')
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)
    made = []
    for i in range(a.n):
        v = variant(z, rng, a)
        if v is None:
            print(f'[skip] variant {i}: no valid draw in 30 tries')
            continue
        occ, res, org, c, wl, wr, A, L, tries = v
        name = f'{base}v{i:02d}'
        for rev in (False, True):
            cc, l, r = (c[::-1].copy(), wr[::-1].copy(), wl[::-1].copy()) if rev else (c, wl, wr)
            rl = M.race_line(cc, l, r)
            M.save(a.out, name + ('_rev' if rev else ''), base, rev, occ, res, org, cc, l, r, rl)
        made.append((name, occ, c))
        print(f'[variant] {name}: shift {A * 100:.0f} cm, corr {L:.1f} m, half width {((wl + wr) / 2).min():.2f}-'
              f'{((wl + wr) / 2).max():.2f} m (source {((z["w_left"] + z["w_right"]) / 2).min():.2f}-'
              f'{((z["w_left"] + z["w_right"]) / 2).max():.2f}), redraws {tries}', flush=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    k = min(len(made), 8)
    fig, axs = plt.subplots(2, 4, figsize=(20, 9))
    res, org = float(z['resolution']), np.asarray(z['origin'], float)
    H, W = z['occupancy'].shape
    ext = [org[0], org[0] + W * res, org[1], org[1] + H * res]
    for ax, (name, occ, c) in zip(axs.ravel(), made[:k]):
        ax.imshow(z['occupancy'] > 127, origin='lower', extent=ext, cmap='Greys_r', alpha=0.5)
        ax.contour(np.linspace(ext[0], ext[1], W), np.linspace(ext[2], ext[3], H), occ > 127, levels=[0.5], colors='r', linewidths=0.6)
        ax.plot(*c.T, 'b-', lw=0.5)
        ax.set_title(f'{name} (red: new walls, grey: source)', fontsize=9)
        ax.set_aspect('equal')
    plt.savefig(f'{a.out}/variants.png', dpi=80, bbox_inches='tight')
    print(f'[done] {len(made)} variants x 2 directions in {a.out}; overview {a.out}/variants.png')


if __name__ == '__main__':
    main()
