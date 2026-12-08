#!/usr/bin/env python3
'''
Compare two maps of the same course (tools/map_offline.py output): where did the walls move? (race day 12/15)

    python3 tools/map_diff.py OLD_MAP_DIR NEW_MAP_DIR [--course NEW_COURSE.npz | --old_course OLD_COURSE.npz]
                              [--out diff.png] [--json diff.json]

The two maps have different frames (each starts where its mapping drive started), so the new map is first aligned to
the old one: rotation search (1 deg) x FFT cross-correlation of the wall images (10 cm), then finer (0.25 deg, 5 cm),
then trimmed point-to-point ICP. After that, every wall cell of one map is compared with the nearest wall cell of
the other:
  - "added":   new wall cells farther than --thr from any old wall (a wall that is new or moved into the corridor)
  - "removed": old wall cells farther than --thr from any new wall (a wall that is gone or moved away)
Only cells within --near metres of the course centerline count (with --course; people, chairs and rooms outside the
course do not matter). Changed cells are grouped into clusters; each is listed with its position in both frames.

Reading: matched share >= ~90 % within 10 cm and no cluster bigger than ~0.5 m = the same course (the localization
works on either map). Clusters along the corridor = walls moved: use the new map (the old one will mislead the
localization there).
'''
import argparse
import json
import os
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src/f1tenth'))


def rot(th):
    c, s = np.cos(th), np.sin(th)
    return np.array([[c, -s], [s, c]])


def raster(pts, half, res):
    n = int(np.ceil(2 * half / res))
    img = np.zeros((n, n))
    ij = np.floor((pts + half) / res).astype(int)
    ok = (ij >= 0).all(1) & (ij < n).all(1)
    np.add.at(img, (ij[ok, 1], ij[ok, 0]), 1.0)
    return np.minimum(img, 1.0)


def score_field(pts, half, res, sigma):
    from scipy.ndimage import distance_transform_edt
    img = raster(pts, half, res)
    d = distance_transform_edt(img == 0) * res
    return np.exp(-0.5 * (d / sigma) ** 2)


def search(old_c, new_c, half, res, sigma, angles):
    '''best (angle, shift) of new_c (centred) onto old_c (centred) by FFT cross-correlation per angle'''
    F = np.fft.rfft2(score_field(old_c, half, res, sigma))
    n = int(np.ceil(2 * half / res))
    best = (-np.inf, 0.0, np.zeros(2))
    for th in angles:
        R = raster(new_c @ rot(th).T, half, res)
        c = np.fft.irfft2(F * np.conj(np.fft.rfft2(R)), s=(n, n))
        k = int(np.argmax(c))
        iy, ix = divmod(k, n)
        sh = np.array([ix if ix < n // 2 else ix - n, iy if iy < n // 2 else iy - n], float) * res
        if c.flat[k] > best[0]:
            best = (float(c.flat[k]), float(th), sh)
    return best


def icp(src, tgt, th, t, iters=30, d0=0.3, d1=0.08):
    from scipy.spatial import cKDTree
    tree = cKDTree(tgt)
    for i in range(iters):
        dmax = d0 + (d1 - d0) * i / max(iters - 1, 1)
        p = src @ rot(th).T + t
        d, j = tree.query(p, distance_upper_bound=dmax)
        ok = np.isfinite(d)
        if ok.sum() < 50:
            break
        a, b = p[ok], tgt[j[ok]]
        ma, mb = a.mean(0), b.mean(0)
        H = (a - ma).T @ (b - mb)
        dth = float(np.arctan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1]))
        th += dth
        t = rot(dth) @ (t - ma) + mb      # p' = R(dth)(p - ma) + mb applied on top of the current transform
    return th, t


def align(old, new):
    '''transform (th, t) with old ~ R(th) new + t'''
    co, cn = old.mean(0), new.mean(0)
    oc, nc = old - co, new - cn
    half = float(max(np.abs(oc).max(), np.abs(nc).max())) + 2.0
    s, th, sh = search(oc, nc, half, 0.10, 0.20, np.radians(np.arange(0.0, 360.0, 1.0)))
    s, th, sh2 = search(oc - sh, nc, half, 0.05, 0.10, th + np.radians(np.arange(-1.5, 1.51, 0.25)))
    sh = sh + sh2
    t = co + sh - rot(th) @ cn
    th, t = icp(new, old, th, t)
    return th, t


def clusters(pts, res=0.10, min_n=4):
    from scipy.ndimage import label, binary_dilation
    if len(pts) == 0:
        return []
    lo = pts.min(0) - 0.5
    ij = np.floor((pts - lo) / res).astype(int)
    img = np.zeros(ij.max(0)[::-1] + 2, bool)
    img[ij[:, 1], ij[:, 0]] = True
    lab, n = label(binary_dilation(img, iterations=2))
    out = []
    for k in range(1, n + 1):
        m = lab[ij[:, 1], ij[:, 0]] == k
        if m.sum() < min_n:
            continue
        q = pts[m]
        out.append(dict(n=int(m.sum()), center=q.mean(0), extent=float(np.linalg.norm(q.max(0) - q.min(0)))))
    return sorted(out, key=lambda c: -c['n'])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('old')
    ap.add_argument('new')
    ap.add_argument('--course', default=None, help='course .npz in the NEW map frame (only walls near it count)')
    ap.add_argument('--old_course', default=None, help='or a course .npz in the OLD map frame')
    ap.add_argument('--near', type=float, default=2.5, help='[m] wall cells within this of the centerline count')
    ap.add_argument('--thr', type=float, default=0.10, help='[m] a wall cell farther than this from the other map changed')
    ap.add_argument('--out', default=None, help='picture (default NEW/map_diff.png)')
    ap.add_argument('--json', default=None, help='numbers (default NEW/map_diff.json)')
    a = ap.parse_args()
    from scipy.spatial import cKDTree
    from utils.localizer import read_map
    old, res_o, _ = read_map(a.old)
    new, res_n, _ = read_map(a.new)
    th, t = align(old, new)
    new_o = new @ rot(th).T + t                       # new walls in the old frame
    cl = None
    if a.course:
        cl = np.asarray(np.load(a.course)['centerline'], float)[:, :2] @ rot(th).T + t
    elif a.old_course:
        cl = np.asarray(np.load(a.old_course)['centerline'], float)[:, :2]
    d_new, _ = cKDTree(old).query(new_o)
    d_old, _ = cKDTree(new_o).query(old)
    keep_n = np.ones(len(new_o), bool)
    keep_o = np.ones(len(old), bool)
    if cl is not None:
        tc = cKDTree(cl)
        keep_n = tc.query(new_o)[0] <= a.near
        keep_o = tc.query(old)[0] <= a.near
    added = new_o[keep_n & (d_new > a.thr)]
    removed = old[keep_o & (d_old > a.thr)]
    cl_add, cl_rem = clusters(added), clusters(removed)
    inv = lambda p: (np.asarray(p) - t) @ rot(th)      # old frame -> new frame
    stats = dict(
        transform_new_to_old=dict(yaw_deg=round(float(np.degrees(th)) % 360.0, 3), tx=round(float(t[0]), 3),
                                  ty=round(float(t[1]), 3)),
        cells_new=int(keep_n.sum()), cells_old=int(keep_o.sum()),
        new_within_5cm=round(float((d_new[keep_n] <= 0.05).mean()), 3),
        new_within_10cm=round(float((d_new[keep_n] <= 0.10).mean()), 3),
        old_within_10cm=round(float((d_old[keep_o] <= 0.10).mean()), 3),
        median_cm=round(float(np.median(d_new[keep_n])) * 100, 1),
        added=[dict(n=c['n'], size_m=round(c['extent'], 2), old_xy=np.round(c['center'], 2).tolist(),
                    new_xy=np.round(inv(c['center']), 2).tolist()) for c in cl_add],
        removed=[dict(n=c['n'], size_m=round(c['extent'], 2), old_xy=np.round(c['center'], 2).tolist(),
                      new_xy=np.round(inv(c['center']), 2).tolist()) for c in cl_rem])
    out = a.out or os.path.join(a.new, 'map_diff.png')
    js = a.json or os.path.join(a.new, 'map_diff.json')
    with open(js, 'w') as f:
        json.dump(stats, f, indent=1)
    print(f"aligned: new -> old yaw {stats['transform_new_to_old']['yaw_deg']:.2f} deg, "
          f"t ({t[0]:.2f}, {t[1]:.2f}) m")
    print(f"walls near the course: new cells within 5 / 10 cm of an old wall {stats['new_within_5cm'] * 100:.1f} / "
          f"{stats['new_within_10cm'] * 100:.1f} %, old within 10 cm of a new wall {stats['old_within_10cm'] * 100:.1f} %, "
          f"median {stats['median_cm']:.1f} cm")
    for kind, cs in (('added (new wall, not in the old map)', stats['added']),
                     ('removed (old wall, not in the new map)', stats['removed'])):
        big = [c for c in cs if c['n'] >= 6]
        print(f'{kind}: {len(big)} clusters of >= 6 cells' + (':' if big else ''))
        for c in big[:12]:
            print(f"   {c['n']:4d} cells, {c['size_m']:.2f} m long, old map ({c['old_xy'][0]:.2f}, {c['old_xy'][1]:.2f}) "
                  f"= new map ({c['new_xy'][0]:.2f}, {c['new_xy'][1]:.2f})")
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(16, 9))
    ax.scatter(old[:, 0], old[:, 1], s=1, c='0.75', label='old map walls')
    ok = d_new <= a.thr
    ax.scatter(new_o[ok, 0], new_o[ok, 1], s=1, c='k', label=f'new walls within {a.thr * 100:.0f} cm of old')
    if len(removed):
        ax.scatter(removed[:, 0], removed[:, 1], s=4, c='tab:blue', label='removed (old wall, not in new)')
    if len(added):
        ax.scatter(added[:, 0], added[:, 1], s=4, c='tab:red', label='added (new wall, not in old)')
    if cl is not None:
        ax.plot(*np.r_[cl, cl[:1]].T, '-', c='tab:green', lw=0.8, label='course centerline')
    for i, c in enumerate([c for c in cl_add if c['n'] >= 6][:12]):
        ax.annotate(f'A{i + 1}', c['center'], color='tab:red', fontsize=11, weight='bold')
    for i, c in enumerate([c for c in cl_rem if c['n'] >= 6][:12]):
        ax.annotate(f'R{i + 1}', c['center'], color='tab:blue', fontsize=11, weight='bold')
    ax.set_aspect('equal')
    ax.grid(alpha=0.3)
    ax.legend(loc='upper right', markerscale=4, fontsize=8)
    ax.set_title(f"{os.path.basename(os.path.normpath(a.new))} vs {os.path.basename(os.path.normpath(a.old))} "
                 f"(old frame): within 10 cm {stats['new_within_10cm'] * 100:.1f} %, median {stats['median_cm']:.1f} cm")
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    print(f'-> {out}, {js}')


if __name__ == '__main__':
    main()
