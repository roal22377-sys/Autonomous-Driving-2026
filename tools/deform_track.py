#!/usr/bin/env python3
'''
(12/17) DEFORMED-TRACK VARIANTS for the robustness test (tools/deform_suite.sh): race-day walls / cones moved by other teams' crashes
after the morning remap. Only the simulator's world changes (the occupancy of a copy of the course npz); the node keeps its map
(map_dir / race_map_dir / course of the config). Line, widths, stations: unchanged.

  python tools/deform_track.py --track src/f1tenth/installation/maps_real/Final1216L_l1207.npz --pf-map maps/run_1216_1335 \
      --out /path/to/variants [--seed 1]

Variants (file name = <track>_<variant>.npz):
  base      the course as is (a copy)
  pfobj     + the objects of the morning PF map (LiDAR) that lie inside the course mask within 0.35 m of its edge (the cones /
            boards the LiDAR sees; the course mask does not have them: last corner inside 0.16-0.2 m inside the mask edge)
  wall05 / wall10 / wall20   pfobj + 4 random wall segments (0.5-1.5 m, either side) moved 5 / 10 / 20 cm into the track
  cones10   pfobj with its objects at the hairpin (s 6.5-10) and the last corner (s 41-48) moved 10 cm toward the race line
  panel     pfobj + one 1.2 m wall panel turned ~5 deg into the track (0 -> 10 cm along it)
The segments are drawn with --seed (same segments in wall05/10/20). A text file <out>/variants.txt lists what moved where.
'''
import argparse
import os

import numpy as np
from scipy.ndimage import distance_transform_edt, label
from scipy.spatial import cKDTree


def load_pgm(d):
    from PIL import Image
    import yaml
    y = yaml.safe_load(open(os.path.join(d, 'map.yaml')))
    im = np.array(Image.open(os.path.join(d, y['image'])))
    return im, np.asarray(y['origin'][:2], float), float(y['resolution'])


class Course:
    def __init__(self, path):
        self.z = dict(np.load(path, allow_pickle=True))
        self.occ = self.z['occupancy'].copy()                 # 255 = free (driveable), 0 = blocked; row = y index
        self.org, self.res = np.asarray(self.z['origin'][:2], float), float(self.z['resolution'])
        rl = self.z['raceline'].astype(float)
        self.rl = rl
        self.s_rl = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rl, axis=0), axis=1))]
        tg = np.gradient(rl, axis=0)
        self.tg = tg / np.linalg.norm(tg, axis=1)[:, None]
        self.T = cKDTree(rl)
        H, W = self.occ.shape
        jj, ii = np.meshgrid(np.arange(W), np.arange(H))
        self.cx, self.cy = self.org[0] + (jj + 0.5) * self.res, self.org[1] + (ii + 0.5) * self.res

    def proj(self, x, y):
        '''cell / point coordinates -> (s on the race line, d: + = left of the line, nearest line index)'''
        p = np.c_[np.ravel(x), np.ravel(y)]
        _, i = self.T.query(p)
        dv = p - self.rl[i]
        d = self.tg[i, 0] * dv[:, 1] - self.tg[i, 1] * dv[:, 0]
        return self.s_rl[i].reshape(np.shape(x)), d.reshape(np.shape(x)), i.reshape(np.shape(x))

    def save(self, occ, path, note):
        z = dict(self.z)
        z['occupancy'] = occ.astype(np.uint8)
        z['gen_sig'] = np.array(f'deform:{note}'[:60])
        np.savez(path, **z)


def in_s(s, a, b, L):
    a, b = a % L, b % L
    return (s >= a) & (s <= b) if a <= b else (s >= a) | (s <= b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--track', required=True)
    ap.add_argument('--pf-map', required=True, help='the node map_dir (its objects inside the course mask go into pfobj)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--n-seg', type=int, default=4)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    C = Course(a.track)
    L = float(C.s_rl[-1])
    name = os.path.splitext(os.path.basename(a.track))[0]
    free = C.occ > 0
    edge_d = distance_transform_edt(free) * C.res            # free cell -> nearest blocked cell [m]
    S, D, _ = C.proj(C.cx, C.cy)
    log = []

    # pfobj: PF-map objects inside the course mask near its edge
    im, mo, mr = load_pgm(a.pf_map)
    oc = np.argwhere(im < 100)
    px, py = mo[0] + (oc[:, 1] + 0.5) * mr, mo[1] + (im.shape[0] - 1 - oc[:, 0] + 0.5) * mr
    jx = np.floor((px - C.org[0]) / C.res).astype(int)
    iy = np.floor((py - C.org[1]) / C.res).astype(int)
    ok = (jx >= 0) & (jx < C.occ.shape[1]) & (iy >= 0) & (iy < C.occ.shape[0])
    jx, iy = jx[ok], iy[ok]
    keep = free[iy, jx] & (edge_d[iy, jx] <= 0.35)
    obj = np.zeros_like(free)
    obj[iy[keep], jx[keep]] = True
    occ_pf = C.occ.copy()
    occ_pf[obj] = 0
    lab, nlab = label(obj)
    log.append(f'pfobj: {int(obj.sum())} cells ({nlab} objects) of {a.pf_map} inside the course mask within 0.35 m of its edge')
    for k in range(1, nlab + 1):
        m = lab == k
        if m.sum() >= 5:                                      # (the 1-4 cell ones: today's walls a cell inside the course mask)
            log.append(f'   object {k}: s {np.median(S[m]):.1f}, d {np.median(D[m]):+.2f}, {int(m.sum())} cells')

    variants = {'base': C.occ.copy(), 'pfobj': occ_pf}

    # wall segments moved in (same segments for 5 / 10 / 20 cm)
    rng = np.random.default_rng(a.seed)
    free_pf = occ_pf > 0
    edge_pf = distance_transform_edt(free_pf) * C.res
    segs = []
    while len(segs) < a.n_seg:
        s0, ln, side = float(rng.uniform(0, L)), float(rng.uniform(0.5, 1.5)), int(rng.choice([-1, 1]))
        if any(abs(((s0 - q[0] + L / 2) % L) - L / 2) < 3.0 for q in segs):
            continue                                          # spread them out
        segs.append((s0, ln, side))
    for cm in (5, 10, 20):
        occ = occ_pf.copy()
        for s0, ln, side in segs:
            m = free_pf & in_s(S, s0, s0 + ln, L) & (np.sign(D) == side) & (edge_pf <= cm / 100.0)
            occ[m] = 0
        variants[f'wall{cm:02d}'] = occ
    log.append('wall05/10/20 segments (s start, length, side +1 = left): '
               + ', '.join(f'({s0:.1f}, {ln:.2f}, {side:+d})' for s0, ln, side in segs))

    # cones10: the hairpin / last-corner objects moved 10 cm toward the race line
    occ = occ_pf.copy()
    mv = obj & (in_s(S, 6.5, 10.0, L) | in_s(S, 41.0, 48.0, L))
    occ[mv] = 255
    iy_, jx_ = np.nonzero(mv)
    _, d_, i_ = C.proj(C.cx[iy_, jx_], C.cy[iy_, jx_])
    nrm = np.c_[-C.tg[i_, 1], C.tg[i_, 0]]                   # left normal of the line
    step = -np.sign(d_)[:, None] * nrm * 0.10                 # toward the line
    nx_ = np.floor((C.cx[iy_, jx_] + step[:, 0] - C.org[0]) / C.res).astype(int)
    ny_ = np.floor((C.cy[iy_, jx_] + step[:, 1] - C.org[1]) / C.res).astype(int)
    occ[ny_, nx_] = 0
    variants['cones10'] = occ
    log.append(f'cones10: {int(mv.sum())} object cells at s 6.5-10 / 41-48 moved 10 cm toward the line')

    # panel: one 1.2 m wall stretch turned in (0 -> 10 cm along it)
    s0, side = float(rng.uniform(0, L)), int(rng.choice([-1, 1]))
    occ = occ_pf.copy()
    sl = ((S - s0) % L)
    m = free_pf & (sl <= 1.2) & (np.sign(D) == side)
    lim = 0.10 * sl / 1.2
    occ[m & (edge_pf <= lim)] = 0
    variants['panel'] = occ
    log.append(f'panel: s {s0:.1f}-{(s0 + 1.2) % L:.1f}, side {side:+d}, 0 -> 10 cm')

    for k, occ in variants.items():
        p = os.path.join(a.out, f'{name}_{k}.npz')
        C.save(occ, p, k)
        lost = int(((C.occ > 0) & (occ == 0)).sum())
        log.append(f'{k}: {p} ({lost} free cells blocked vs the course)')
    open(os.path.join(a.out, 'variants.txt'), 'w').write('\n'.join(log) + '\n')
    print('\n'.join(log))


if __name__ == '__main__':
    main()
