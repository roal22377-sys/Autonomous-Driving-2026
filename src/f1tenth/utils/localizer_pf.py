'''
    Particle-filter localization (Monte Carlo localization) on the course map, a drop-in for
    utils/localizer.ScanLocalizer (same step / global_init / reset / valid interface; CarPreview picks it with
    loc_method 'pf').

    Adapted from ForzaETH SynPF (github.com/ForzaETH/particle_filter, src/synPF.py, MIT License,
    Copyright (c) 2024 ForzaETH, full text in src/f1tenth/third_party/ForzaETH_particle_filter_LICENSE; paper: "Robustness Evaluation of Localization Techniques for Autonomous Racing",
    arXiv 2401.07658), which builds on the MIT RACECAR particle filter:
      - the MCL loop: resample -> motion model -> sensor model -> weights, particles off the drivable area x0.01
      - the 'tum' motion model (TUM-improved diff-drive odometry model: the noise grows with the rotation and the
        travelled distance, so the cloud spreads along a straight where the wheels slip)
      - the beam sensor model (z_hit / z_short / z_max / z_rand table, squash factor)
    Changes for this car:
      - ray casting by a precomputed lookup table (range per free map cell x heading bin, numpy indexing) instead
        of range_libc: nothing to build on the Jetson; the table is cached next to the map (pf_glt_*.npz)
      - ROS-free (agent_node and tools/loc_eval_variants.py run the same code)
      - the wheel odometry's yaw is v*tan(steer)/L (no IMU): at speed the car turns less than that (12/02 understeer),
        so the rotation noise is larger than SynPF's default and partly scaled with the speed
      - resampling only when the effective sample size drops (low-variance / systematic)
      - lost: a share of the particles is redrawn along the course every scan (augmented MCL), so the filter
        finds the car again by itself; validity from the particle spread and the share of the scan on the map walls
      - start: the ICP start search of ScanLocalizer (fast, unambiguous starts) seeds the particles around the pose
      - optional ICP refinement of the particle mean (pf_refine) for cm-level poses
'''
import os
import time

import numpy as np
from scipy import ndimage

from utils.localizer import ScanLocalizer, wrap, compose, relative, transform


def read_grid(map_dir):
    '''map.yaml + map.pgm -> (free bool (H, W) row 0 = lowest y, resolution, origin xy)'''
    meta = {}
    for line in open(os.path.join(map_dir, 'map.yaml')):
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip()
    res = float(meta['resolution'])
    org = np.array([float(x) for x in meta['origin'].strip('[]').split(',')][:2])
    raw = open(os.path.join(map_dir, meta.get('image', 'map.pgm')), 'rb').read()
    hdr = raw.split(b'\n', 3)
    W, H = map(int, hdr[1].split())
    img = np.frombuffer(hdr[3][:W * H], np.uint8).reshape(H, W)[::-1]
    return img > 250, res, org


def build_glt(free, res, n_theta=180, max_range=10.0):
    '''range [cells, uint16] from every free cell along n_theta headings to the first non-free cell, by sphere
    tracing on the distance transform (each step jumps the distance to the nearest wall: ~10-40 steps per ray)'''
    H, W = free.shape
    dist = ndimage.distance_transform_edt(free)          # cells to the nearest non-free cell
    iy, ix = np.nonzero(free)
    max_c = max_range / res
    out = np.zeros((len(iy), n_theta), np.uint16)
    for k in range(n_theta):
        th = 2 * np.pi * k / n_theta
        c, s = np.cos(th), np.sin(th)
        t = np.zeros(len(iy))
        active = np.ones(len(iy), bool)
        for _ in range(200):
            if not active.any():
                break
            x = ix[active] + 0.5 + t[active] * c
            y = iy[active] + 0.5 + t[active] * s
            xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
            inside = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            d = np.zeros(len(xi))
            d[inside] = dist[yi[inside], xi[inside]]
            hit = (d < 1.0) | ~inside
            step = np.maximum(d - 0.5, 0.5)
            ta = t[active]
            ta = np.where(hit, ta, ta + step)
            t[active] = ta
            done = hit | (ta >= max_c)
            idx = np.nonzero(active)[0]
            active[idx[done]] = False
        out[:, k] = np.minimum(t, max_c).astype(np.uint16)
    return iy, ix, out


class ParticleLocalizer(ScanLocalizer):
    PF_DEFAULT = dict(
        n_particles=1500,
        n_beams=60,            # evenly over the 270 deg field (SynPF: 21 'boxed' beams of a corridor)
        n_theta=180,           # heading bins of the lookup table (2 deg)
        max_range=10.0,        # [m] UST-10LX
        z_hit=0.85, z_short=0.10, z_max=0.025, z_rand=0.025,   # SynPF pf2_params.yaml
        sigma_hit=0.10, lambda_short=0.25, squash=2.2,
        a1=0.6, a2=0.015, a3=0.25, a4=0.1, lam_thresh=0.1,     # 'tum' motion model (SynPF: 0.5, 0.015, 1.0, 0.1, 0.1). a3 0.5 -> 0.25 (12/05, tools/pf_offline_eval.py on 5 runs of 12/04 x 3 seeds: jumps 109 -> 45, stuck 67 -> 38, high-speed lag p10 0.78 -> 0.88; wheel speed agrees with the PF to 1 %)
        yaw_scale=(0.45, 1.1),  # odom yaw x U(...) per particle at speed: the car turns 1/1.8 of v tan(steer)/L (12/02)
        yaw_scale_v=1.5,        # [m/s] below this speed the odom yaw is used as is
        off_track=0.01,         # weight factor of particles on non-free cells
        ess_frac=0.5,           # resample when the effective sample size < this x N
        valid_xy=0.15,          # [m] particle std below this (and yaw std below valid_yaw) for a valid pose
        valid_yaw=0.12,         # [rad]
        valid_xy_icp=0.35,      # [m] looser spread limit when the ICP refinement of the mean matched
        explained_min=0.6,      # share of this scan within 10 cm of a map wall at the output pose (0.5 let a pose 2 m behind on a straight through, 12/02 logs; correct: 0.87-0.99)
        inject_lost=0.10,       # lost: share of particles redrawn along the course each scan
        inject_track=0.0,       # tracking: (off) share redrawn each scan
        pf_refine=True,         # ICP on the particle mean (cm accuracy); rejected if it moves > refine_max
        refine_max=0.3,         # [m]
        refine_iters=10,        # ICP iterations of the refinement (the particle mean is a warm start)
        pf_deskew=False,        # (12/04, off: offline no better, alone worse) beams moved to the mid-sweep car pose (motion from odom over the scan period):
                                # at 8 m/s the car moves 0.15 m during the 270 deg sweep; the filter lagged 10-21 %
                                # on the long straight (runs 1731 / 1838 / 1848)
        stuck_window=12,        # (12/04) odometry check over this many filter steps (~0.4 s): the pose moved less
        stuck_ratio=0.5,        # than this share of the odom path ...
        stuck_path=0.6,         # [m] ... while the odom path was at least this -> the filter is stuck (it held
                                # (13.8-14.0, -3.0) for 1.2-1.6 s while the car moved 2-3 m: 1731 / 1741 / 1838 / 1848
                                # crashes) -> dead-reckon from the pose at the window start with the odom and redraw
                                # the particles there. 0 = off
        stuck_test=True,        # (12/05) the stuck check compares the scan at the filter pose and at the dead-reckoned
                                # pose (beam model, stuck_beams beams, both refined by ICP) and moves only when the
                                # dead-reckoned one fits clearly better (stuck_margin). Off: always trust the odometry,
                                # which pushed correct poses forward when the wheels spun against a wall (1731 113.9 s)
        stuck_beams=180,
        stuck_yaw_scales=(1.0, 0.8, 0.6),
        stuck_margin=3.0,       # [squashed log-likelihood units] the dead-reckoned pose must win by this
        inject_odom=0.05,       # (12/05) share of particles redrawn each step around the pose dead-reckoned from
                                # stuck_window steps ago (a local second hypothesis the scan can pick). 0 = off
        confirm_path=1.0,       # (12/05) after a re-find: valid only once the odometry moved this far [m] with the
                                # re-found pose moving the same way (else lost again), and every scan explained
                                # >= confirm_explained. 0 = old behaviour (confirm_local scans only)
                                # 12/05 offline, 13 car logs x 5 seeds, Jetson timing (tools/pf_eval_gt.py, reference
                                # tools/pf_gt_reference.py): valid-but-> 1 m off 5.2 -> 2.1 %, > 0.5 m 6.3 -> 3.3 %,
                                # jumps 10.2 -> 4.3 per run, valid 93.3 -> 88.7 % (the drop is mostly run 1947, which
                                # started against a wall; its old 'valid' was 21 % wrong)
        confirm_explained=0.75,
        dir_prior=True,         # (12/07) particles facing against the driving direction of the course (heading more than
                                # acos(dir_cos) off the centerline direction at their cell) get dir_weight each step, and
                                # the lost-search draws only course-direction headings. 12/02-12/04 logs: the car faced
                                # against the course 0.7 % of the time, 54 % of the valid-but-> 1 m off poses did.
                                # 13 logs x 5 seeds: valid-but > 1 m off 1.62 -> 0.91 %, > 0.5 m 2.56 -> 1.84 %,
                                # valid 87.9 -> 89.1 % (weights 1e-1 / 1e-3 and dir_cos 0 were not better)
        dir_cos=-0.3, dir_weight=1e-2,
        ms_check=True,          # (12/07) multi-scan check: the scans of the last ms_back metres, placed behind the pose by
                                # the wheel odometry (its turn scaled by each of ms_scales, best kept), must lie on the map
                                # walls (share within ms_d >= ms_thr); ms_hold failed checks in a row -> lost. One scan
                                # fits a look-alike place (or a wall the car is stuck against) as well as the right
                                # one; the scans of the last metres (the corner before) do not. 13 logs x 5 seeds (after
                                # dir_prior): valid-but > 1 m off 0.91 -> 0.18 %, > 0.5 m 1.84 -> 0.58 %; moving > 1 m/s
                                # valid 97.4 -> 96.9 %, standing / stuck against a wall: wrong-valid 11.1 -> 1.6 % of the
                                # time (valid 85 -> 42 %). PC step +8 %. hold 3: more re-find cycles, worse
        ms_back=(0.6, 1.2, 1.8, 2.4), ms_scales=(1.0, 0.85, 0.7, 0.55), ms_d=0.25, ms_thr=0.6, ms_hold=8,
        ms_every=2, ms_max_t=4.0, ms_sub=2,
        gate=True,              # (12/13) continuity gate: while lost for less than gate_global_m of driving, the lost-search
                                # draws around the pose dead-reckoned from the last valid one (instead of the whole course)
                                # and a re-find farther than gate_xy + gate_xy_per_m x path (heading gate_yaw + ...) from it
                                # is refused. Run 1900 (12/11 map, walls moved): lost on the straight, the course-wide
                                # search found the 180 deg look-alike pose (the course is nearly point-symmetric, the
                                # mirror heads along the course too: dir_prior / confirm_path pass it) -> wall at 8.7 s
                                # Offline 1900 on the 12/11 map vs the new-map reference (3 seeds, car timing): valid and
                                # > 1 m off 5.1 -> 1.3 %, > 0.5 m 12.0 -> 6.7 %, jumps 2 -> 0 (the 5-8 m mirror poses gone);
                                # 12/11 logs 1329 / 1336 / 1342 / 1350 on their own map: identical (never lost)
        gate_xy=0.8, gate_xy_per_m=0.12, gate_yaw=0.5, gate_yaw_per_m=0.03, gate_global_m=15.0,
        gate_yaw_scale=0.78,    # dead reckoning above yaw_scale_v: the car turns ~0.78 of the odom yaw (yaw_scale range)
        offmap_mask=(),         # (12/17 P49, car 0811: 101 'localization lost' bursts with the opponent car close, 1 of 101 with an H2H
                                # target <= 6 m) (r_near, d_off, min_run, max_span, frac_max): scan points <= r_near m from the laser that
                                # are > d_off m from every map wall AND > d_off m in front of the map's wall along the beam at the
                                # pose predicted by the odometry, in runs of >= min_run beams spanning <= max_span m (object-sized,
                                # not a whole wall seen off by a pose error), are left out of the filter, ICP and the explained share;
                                # none when more than frac_max of the beams would go (a stale map / wrong prediction) or while lost.
                                # () = off
        seed=0)

    def __init__(self, map_dir, laser_x=0.13, **cfg):
        pf_cfg = {k: cfg.pop(k) for k in list(cfg) if k in self.PF_DEFAULT}
        cfg.setdefault('nn_grid', True)          # (12/05) grid lookup instead of the KD-tree in the ICP refinement
        super().__init__(map_dir, laser_x=laser_x, **cfg)
        self.pf = dict(self.PF_DEFAULT, **pf_cfg)
        self.rng = np.random.default_rng(self.pf['seed'])
        free, self.gres, self.gorg = read_grid(map_dir)
        self.free = free
        self._load_glt(map_dir)
        self._sensor_table()
        self.parts = None
        self.w = None
        self.pf_stats = dict(ms=[], stuck=0)
        self.stamp, self.last_stamp = None, None     # scan time, set by the caller (CarPreview.features) if known
        self.track = []                              # (odom, pose) of the last filter steps (stuck check)
        self.last_odom_prev = None
        self.rec = None                              # (odom, pose, path) at a re-find (confirm_path)
        self.cell_h, self.course_dir = None, 1       # set_course: centerline direction at every free cell (dir_prior)
        self.ms_hist, self.ms_path, self.ms_bad, self.ms_n = [], 0.0, 0, 0     # ms_check
        self.dr, self.lost_m = None, 0.0             # gate: dead-reckoned pose since the last valid one, path since then

    # ------------------------------------------------------------------ lookup table + sensor model
    def _load_glt(self, map_dir):
        p = self.pf
        H, W = self.free.shape
        # cached next to the map, keyed by the map's content (a git checkout changes file times, not contents)
        import hashlib
        key = hashlib.sha1(self.free.tobytes() + repr((self.gres, tuple(self.gorg))).encode()).hexdigest()[:16]
        cache = os.path.join(map_dir, f"pf_glt_{p['n_theta']}_{int(p['max_range'] * 100)}.npz")
        z = np.load(cache) if os.path.exists(cache) else None
        if z is not None and 'key' in z.files and str(z['key']) == key:
            iy, ix, tab = z['iy'], z['ix'], z['tab']
        else:
            iy, ix, tab = build_glt(self.free, self.gres, p['n_theta'], p['max_range'])
            try:
                np.savez_compressed(cache, iy=iy, ix=ix, tab=tab, key=key)
            except OSError:
                pass
        self.cell_index = -np.ones((H, W), np.int64)
        self.cell_index[iy, ix] = np.arange(len(iy))
        self.cell_iy, self.cell_ix = iy, ix
        self.glt = tab
        self.glt_flat = np.ascontiguousarray(tab).ravel()
        self.max_c = int(round(p['max_range'] / self.gres))

    def _sensor_table(self):
        '''P(observed range r | expected range d), both in cells, SynPF precompute_sensor_model (log, squashed)'''
        p = self.pf
        n = self.max_c + 1
        sh = p['sigma_hit'] / self.gres
        ls = p['lambda_short'] * self.gres          # per cell (SynPF divides lambda by the resolution: same here)
        r = np.arange(n)[:, None].astype(float)
        d = np.arange(n)[None, :].astype(float)
        gau = np.exp(-(r - d) ** 2 / (2 * sh * sh))
        gau /= gau.sum(axis=0, keepdims=True)
        short = np.where(r <= d, np.exp(-ls * r), 0.0)
        short /= np.maximum(short.sum(axis=0, keepdims=True), 1e-12)
        tab = p['z_hit'] * gau + p['z_short'] * short
        tab[n - 1, :] += p['z_max']
        tab[:n - 1, :] += p['z_rand'] / (n - 1)
        tab /= tab.sum(axis=0, keepdims=True)
        self.log_table = np.log(np.maximum(tab, 1e-12)) / p['squash']
        self.log_flat = np.ascontiguousarray(self.log_table).ravel()

    def _beams(self, ranges, angles, motion=None):
        '''motion: the car's (dx, dy, dyaw) over one scan period (25 ms) in its frame -> beams deskewed to mid-sweep'''
        n = self.pf['n_beams']
        a_all = np.asarray(angles, float)
        idx = np.linspace(0, len(a_all) - 1, n).round().astype(int)
        if getattr(self, '_drop_nan', False):    # (P49 offmap_mask) masked beams (NaN) leave the filter, not 'no return'
            idx = idx[~np.isnan(np.asarray(ranges, float)[idx])]
        r = np.asarray(ranges, float)[idx]
        a = a_all[idx]
        hit = np.isfinite(r) & (r > self.cfg['r_min']) & (r < self.pf['max_range'])
        r = np.where(hit, r, self.pf['max_range'])
        if motion is not None and self.pf['pf_deskew'] and np.any(np.abs(motion) > 1e-4):
            f = (a - a_all[0]) / max(a_all[-1] - a_all[0], 1e-6) * self.cfg['sweep_frac']   # beam time [periods]
            k = 0.5 * self.cfg['sweep_frac'] - f                                           # periods to mid-sweep
            x, y = self.laser_x + r * np.cos(a), r * np.sin(a)
            dx, dy, dth = k * motion[0], k * motion[1], k * motion[2]
            c, sn = np.cos(-dth), np.sin(-dth)
            x, y = c * x - sn * y - dx, sn * x + c * y - dy
            r2, a2 = np.hypot(x - self.laser_x, y), np.arctan2(y, x - self.laser_x)
            r, a = np.where(hit, r2, r), np.where(hit, a2, a)          # no-return beams keep their angle
        return np.minimum(np.rint(r / self.gres), self.max_c).astype(np.int64), a

    def _expected(self, parts, beam_angles):
        '''expected range [cells] of every beam from every particle (laser at laser_x ahead of base_link).
        (12/05) flat-index lookups into the table (np.take): same values as glt[cell, k], ~2x faster'''
        c, s = np.cos(parts[:, 2]), np.sin(parts[:, 2])
        lx = parts[:, 0] + self.laser_x * c
        ly = parts[:, 1] + self.laser_x * s
        ix = np.floor((lx - self.gorg[0]) / self.gres).astype(np.int64)
        iy = np.floor((ly - self.gorg[1]) / self.gres).astype(np.int64)
        H, W = self.free.shape
        ok = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        cell = np.full(len(parts), -1, np.int64)
        cell[ok] = self.cell_index[iy[ok], ix[ok]]
        nt = self.pf['n_theta']
        on = cell >= 0
        th = (parts[on, 2][:, None] + beam_angles[None, :]) % (2 * np.pi)
        k = np.rint(th / (2 * np.pi) * nt).astype(np.int64) % nt
        exp = np.zeros((len(parts), len(beam_angles)), np.int64)
        exp[on] = np.take(self.glt_flat, cell[on][:, None] * nt + k)
        return exp, on

    # ------------------------------------------------------------------ particle set
    def _spread(self, pose, n, sxy=0.15, syaw=0.12):
        out = np.empty((n, 3))
        out[:, 0] = pose[0] + self.rng.normal(0, sxy, n)
        out[:, 1] = pose[1] + self.rng.normal(0, sxy, n)
        out[:, 2] = wrap(pose[2] + self.rng.normal(0, syaw, n))
        return out

    def _course_draw(self, n):
        '''n poses along the course candidates (centerline, both headings), jittered'''
        c = self.candidates
        if c is None or not len(c):
            return None
        if self.pf['dir_prior'] and self.cell_h is not None:
            c = c[~self._against(c)]
            if not len(c):
                return None
        j = self.rng.integers(0, len(c), n)
        out = c[j].copy()
        out[:, 0] += self.rng.normal(0, 0.25, n)
        out[:, 1] += self.rng.normal(0, 0.25, n)
        out[:, 2] = wrap(out[:, 2] + self.rng.normal(0, 0.2, n))
        return out

    def set_course(self, centerline):
        '''centerline direction at every free map cell (nearest centerline point); course_dir +1 / -1 (CarPreview)
        says whether the car drives along the centerline or against it'''
        from scipy.spatial import cKDTree
        c = np.asarray(centerline, float)
        t = np.roll(c, -1, 0) - np.roll(c, 1, 0)
        hc = np.arctan2(t[:, 1], t[:, 0])
        xy = np.column_stack([self.gorg[0] + (self.cell_ix + 0.5) * self.gres,
                              self.gorg[1] + (self.cell_iy + 0.5) * self.gres])
        _, j = cKDTree(c).query(xy)
        self.cell_h = hc[j]

    def _against(self, poses):
        '''poses facing against the course's driving direction (False off the map's free cells)'''
        ix = np.floor((poses[:, 0] - self.gorg[0]) / self.gres).astype(np.int64)
        iy = np.floor((poses[:, 1] - self.gorg[1]) / self.gres).astype(np.int64)
        H, W = self.free.shape
        ok = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        cell = np.full(len(poses), -1, np.int64)
        cell[ok] = self.cell_index[iy[ok], ix[ok]]
        out = np.zeros(len(poses), bool)
        on = cell >= 0
        h = self.cell_h[cell[on]] + (0.0 if self.course_dir > 0 else np.pi)
        out[on] = np.cos(poses[on, 2] - h) < self.pf['dir_cos']
        return out

    def _ms_score(self, pose):
        '''multi-scan check: best (over the odom turn scales) share of the past scans' points near a map wall when
        they are placed behind pose by the odometry; None when the history is too short (slow / just started)'''
        p, H = self.pf, self.ms_hist
        back = p['ms_back']
        paths = np.array([h[0] for h in H])
        cur = paths[-1]
        if cur - paths[0] < back[-1] - 0.05:
            return None
        js = [min(int(np.searchsorted(paths, cur - b)), len(H) - 1) for b in back]
        j0 = min(js)
        if H[-1][3] - H[j0][3] > p['ms_max_t']:
            return None
        inc = np.array([h[1] for h in H[j0 + 1:]])
        best = 0.0
        for sc in p['ms_scales']:
            th = np.concatenate([[0.0], np.cumsum(inc[:, 2] * sc)])
            c, sn = np.cos(th[:-1]), np.sin(th[:-1])
            x = np.concatenate([[0.0], np.cumsum(c * inc[:, 0] - sn * inc[:, 1])])
            y = np.concatenate([[0.0], np.cumsum(sn * inc[:, 0] + c * inc[:, 1])])
            qk = np.array([x[-1], y[-1], th[-1]])
            pts = [transform(H[j][2], relative(qk, np.array([x[j - j0], y[j - j0], th[j - j0]]))) for j in js]
            best = max(best, self.explained(np.vstack(pts), pose, d=p['ms_d']))
        return best

    def reset(self, pose, odom=None):
        super().reset(pose, odom)
        self.ms_bad = 0
        n = self.pf['n_particles']
        self.parts = self._spread(np.asarray(pose, float), n, 0.08, 0.05)
        self.w = np.full(n, 1.0 / n)
        self.pf_lost_scans = 0
        self.track = []
        self.rec, self.last_odom_prev = None, None
        self.dr, self.lost_m = np.asarray(pose, float).copy(), 0.0

    # ------------------------------------------------------------------ one scan
    def _motion(self, rel, speed):
        '''SynPF 'tum' model on the odom motion rel (dx, dy, dyaw in the car frame of the last scan)'''
        p = self.pf
        n = len(self.parts)
        dx, dy, dth = rel
        d_trans = float(np.hypot(dx, dy))
        if d_trans < 1e-4 and abs(dth) < 1e-4:
            return
        d_rot1 = float(np.arctan2(dy, dx)) if d_trans > 0.01 else 0.0
        if dx < 0 and d_trans > 0.01:                        # reversing
            d_rot1 = wrap(d_rot1 + np.pi)
            d_trans = -d_trans
        d_rot2 = float(wrap(dth - d_rot1))
        at = abs(d_trans)
        s_r1 = p['a1'] * abs(d_rot1) + p['a2'] / max(at, p['lam_thresh'])
        s_r2 = p['a1'] * abs(d_rot2) + p['a2'] / max(at, p['lam_thresh'])
        s_t = p['a3'] * at + p['a4'] * (abs(d_rot1) + abs(d_rot2))
        r1 = d_rot1 + self.rng.normal(0, s_r1, n)
        tr = d_trans + self.rng.normal(s_t / 2 * np.sign(d_trans), s_t, n)   # SynPF: forward bias of half a std
        r2 = d_rot2 + self.rng.normal(0, s_r2, n)
        if speed > p['yaw_scale_v']:                          # understeer: the car turns less than the odom yaw
            k = self.rng.uniform(*p['yaw_scale'], n)
            r1, r2 = r1 * k, r2 * k
        h = self.parts[:, 2] + r1
        self.parts[:, 0] += tr * np.cos(h)
        self.parts[:, 1] += tr * np.sin(h)
        self.parts[:, 2] = wrap(self.parts[:, 2] + r1 + r2)

    def _weigh(self, obs, beam_angles):
        exp, on = self._expected(self.parts, beam_angles)
        logw = np.take(self.log_flat, obs[None, :] * self.log_table.shape[1] + exp).sum(axis=1)
        logw = np.where(on, logw, logw + np.log(self.pf['off_track']) - 50.0)
        return logw

    def _score(self, poses, ranges, angles, n_beams):
        '''beam-model log-likelihood of the scan at a few poses (more beams than the filter: a decision, not a weight)'''
        nb = self.pf['n_beams']
        self.pf['n_beams'] = n_beams
        try:
            obs, ba = self._beams(ranges, angles)
        finally:
            self.pf['n_beams'] = nb
        P = np.asarray(poses, float).reshape(-1, 3)
        exp, on = self._expected(P, ba)
        return np.where(on, self.log_table[obs[None, :], exp].sum(axis=1), -1e9)

    def _resample(self):
        n = len(self.w)
        ess = 1.0 / np.sum(self.w ** 2)
        if ess >= self.pf['ess_frac'] * n:
            return
        u = (self.rng.random() + np.arange(n)) / n
        idx = np.minimum(np.searchsorted(np.cumsum(self.w), u), n - 1)
        self.parts = self.parts[idx]
        self.w = np.full(n, 1.0 / n)

    def _mean(self):
        w = self.w
        x, y = float(np.sum(w * self.parts[:, 0])), float(np.sum(w * self.parts[:, 1]))
        yaw = float(np.arctan2(np.sum(w * np.sin(self.parts[:, 2])), np.sum(w * np.cos(self.parts[:, 2]))))
        sxy = float(np.sqrt(np.sum(w * ((self.parts[:, 0] - x) ** 2 + (self.parts[:, 1] - y) ** 2))))
        syaw = float(np.sqrt(np.sum(w * wrap(self.parts[:, 2] - yaw) ** 2)))
        return np.array([x, y, yaw]), sxy, syaw

    def _offmap(self, ranges, angles, pred):
        """(P49) bool mask of the beams to leave out (see PF_DEFAULT offmap_mask) at the odometry-predicted pose pred"""
        r_near, d_off, min_run, max_span, fmax = (float(x) for x in self.pf['offmap_mask'])
        r = np.asarray(ranges, float)
        a = np.asarray(angles, float)
        val = np.isfinite(r) & (r > self.cfg['r_min']) & (r < self.pf['max_range'])
        near = val & (r <= r_near)
        if not near.any():
            return None
        c, s_ = np.cos(pred[2]), np.sin(pred[2])
        lx, ly = pred[0] + self.laser_x * c, pred[1] + self.laser_x * s_
        idx = np.nonzero(near)[0]
        th = pred[2] + a[idx]
        P = np.column_stack([lx + r[idx] * np.cos(th), ly + r[idx] * np.sin(th)])
        d, _ = self.nn.query(P, distance_upper_bound=d_off)
        cand = idx[~np.isfinite(d)]
        if not len(cand):
            return None
        exp, on = self._expected(np.asarray(pred, float)[None], a[cand])
        if not on[0]:
            return None
        front = r[cand] < exp[0].astype(float) * self.gres - d_off
        cand = cand[front]
        if not len(cand):
            return None
        out = np.zeros(len(r), bool)
        # runs of neighbouring candidate beams (gaps of <= 2 beams), object-sized
        brk = np.nonzero(np.diff(cand) > 3)[0]
        starts, ends = np.r_[0, brk + 1], np.r_[brk, len(cand) - 1]
        for i0, i1 in zip(starts, ends):
            if i1 - i0 + 1 < min_run:
                continue
            j0, j1 = cand[i0], cand[i1]
            p0 = np.array([r[j0] * np.cos(a[j0]), r[j0] * np.sin(a[j0])])
            p1 = np.array([r[j1] * np.cos(a[j1]), r[j1] * np.sin(a[j1])])
            if float(np.hypot(*(p1 - p0))) <= max_span:
                out[cand[i0:i1 + 1]] = True
        if out.sum() > fmax * max(int(val.sum()), 1):
            self.pf_stats['offmap_cap'] = self.pf_stats.get('offmap_cap', 0) + 1
            return None
        return out

    def step(self, ranges, angles, odom):
        '''odom: (x, y, yaw) of the wheel odometry at this scan. returns (pose, valid, info)'''
        if self.pose is None or self.parts is None:
            return None, False, {}
        t0 = time.perf_counter()
        p = self.pf
        odom = np.array(odom, float)
        if not np.all(np.isfinite(odom)):
            odom = self.last_odom if self.last_odom is not None else np.zeros(3)
        rel = np.zeros(3) if self.last_odom is None else relative(self.last_odom, odom)
        self.last_odom = odom
        # time since the last filter step (the car runs it at 25-30 Hz of the 40 Hz scans)
        dt = 0.025
        if self.stamp is not None and self.last_stamp is not None:
            dt = min(max(self.stamp - self.last_stamp, 0.02), 0.2)
        self.last_stamp = self.stamp
        speed = float(np.hypot(rel[0], rel[1])) / dt
        info = {}
        self.stats['steps'] += 1
        gate_on = bool(p['gate']) and self.dr is not None
        if gate_on:                                  # dead reckoning from the last valid pose (scaled odom turn)
            k_y = p['gate_yaw_scale'] if speed > p['yaw_scale_v'] else 1.0
            self.dr = compose(self.dr, np.array([rel[0], rel[1], rel[2] * k_y]))
            if not getattr(self, 'valid', True):
                self.lost_m += float(np.hypot(rel[0], rel[1]))
        gate_local = gate_on and self.lost_m < p['gate_global_m']
        gate_r = p['gate_xy'] + p['gate_xy_per_m'] * self.lost_m
        gate_a = p['gate_yaw'] + p['gate_yaw_per_m'] * self.lost_m
        # 1. lost: redraw a share along the course (augmented MCL); 2. motion; 3. weights from the scan
        k_inj = p['inject_lost'] if self.lost else p['inject_track']
        if k_inj > 0 and self.candidates is not None:
            m = int(k_inj * len(self.parts))
            new = self._spread(self.dr, m, 0.5 * gate_r, 0.5 * gate_a) if (self.lost and gate_local) \
                else self._course_draw(m)
            if new is not None:
                j = self.rng.choice(len(self.parts), m, replace=False)
                self.parts[j] = new
                self.w[j] = 1.0 / len(self.w)
                self.w /= self.w.sum()
        if p['inject_odom'] > 0 and not self.lost and len(self.track) >= 2:
            o0, p0 = self.track[0]
            if np.hypot(*(odom[:2] - o0[:2])) > 0.2:
                m = int(p['inject_odom'] * len(self.parts))
                dr = compose(p0, relative(o0, self.last_odom_prev)) if self.last_odom_prev is not None else None
                if dr is not None:
                    j = self.rng.choice(len(self.parts), m, replace=False)
                    self.parts[j] = self._spread(dr, m, 0.12, 0.06)
                    self.w[j] = np.median(self.w)
                    self.w /= self.w.sum()
        self.last_odom_prev = odom.copy()
        self._drop_nan = False
        if p['offmap_mask'] and not self.lost and self.pose is not None:
            try:
                m_ = self._offmap(ranges, angles, compose(np.asarray(self.pose, float), rel))
            except Exception:                        # noqa: BLE001 (never break the filter)
                m_ = None
            if m_ is not None and m_.any():
                ranges = np.array(ranges, float, copy=True)
                ranges[m_] = np.nan
                self._drop_nan = True
                info['offmap_n'] = int(m_.sum())
                self.pf_stats['offmap_scans'] = self.pf_stats.get('offmap_scans', 0) + 1
        self._motion(rel, speed)
        obs, ba = self._beams(ranges, angles, rel * (0.025 / dt))
        logw = self._weigh(obs, ba) + np.log(np.maximum(self.w, 1e-300))
        if p['dir_prior'] and self.cell_h is not None:
            logw = np.where(self._against(self.parts), logw + np.log(p['dir_weight']), logw)
        logw -= logw.max()
        w = np.exp(logw)
        self.w = w / w.sum()
        mean, sxy, syaw = self._mean()
        self._resample()
        info.update(pf_sxy=sxy, pf_syaw=syaw)
        # 4. pose: the particle mean, refined by ICP when that agrees
        pose = mean
        src = self.points(ranges, angles)
        res, n_in, good_icp = np.inf, 0, False
        if p['pf_refine'] and len(src) >= 50 and sxy < 2 * p['valid_xy']:
            q, res, n_in, good_icp = self.match(src, mean, iters=p['refine_iters'])
            if good_icp and np.hypot(*(q[:2] - mean[:2])) < p['refine_max'] and abs(wrap(q[2] - mean[2])) < 0.2:
                pose = q
                # pull the cloud toward the refined pose a little (keeps the filter and the output together)
                self.parts[:, :2] += 0.5 * (q[:2] - mean[:2])
                self.parts[:, 2] = wrap(self.parts[:, 2] + 0.5 * wrap(q[2] - mean[2]))
        ex = self.explained(src, pose) if len(src) >= 50 else 0.0
        kr = self.cfg['ema_rate']
        self.ema = (1 - kr) * self.ema + kr * ex
        # valid: the cloud is tight, or the ICP refinement of its mean matched (at speed the motion noise widens the
        # cloud although the mean is right; first offline run: 62 % valid above 5 m/s on run 2156 with the spread
        # alone) -- and the scan fits the map there (this scan and the running mean)
        tight = (sxy < p['valid_xy'] and syaw < p['valid_yaw']) or (pose is not mean and sxy < p['valid_xy_icp'])
        ok = tight and self.ema >= self.cfg['explained_track'] and ex >= p['explained_min']
        if ok and self.lost and gate_local:          # a re-find must be near the dead-reckoned pose
            e_xy = float(np.hypot(*(np.asarray(pose[:2]) - self.dr[:2])))
            e_yaw = abs(wrap(pose[2] - self.dr[2]))
            if e_xy > gate_r or e_yaw > gate_a:
                ok = False
                info['gate_reject'] = (round(e_xy, 2), round(e_yaw, 2), round(self.lost_m, 1))
                self.pf_stats['gate_reject'] = self.pf_stats.get('gate_reject', 0) + 1
        if ok:
            self.bad = 0
            if self.lost:
                self.lost = False
                self.confirm = self.cfg['confirm_local']
                info['recovered'] = True
                self.stats['recovered'] += 1
                if p['confirm_path'] > 0:
                    self.rec = [odom.copy(), np.array(pose, float), 0.0, odom.copy()]
            self.confirm = max(self.confirm - 1, 0)
            self.stats['accepted'] += 1
        else:
            self.bad += 1
            if self.bad >= self.cfg['hold'] and not self.lost:
                self.lost = True
                self.confirm = 0
                self.rec = None
        # re-found pose on probation: it has to move with the odometry (a look-alike place drifts away from it) and
        # keep explaining the scan, over confirm_path metres of driving
        if self.rec is not None and not self.lost:
            o0, q0, path, olast = self.rec
            path += float(np.hypot(*(odom[:2] - olast[:2])))
            self.rec = [o0, q0, path, odom.copy()]
            pred = compose(q0, relative(o0, odom))
            turn = abs(wrap(odom[2] - o0[2]))
            e_xy = float(np.hypot(*(pred[:2] - pose[:2])))
            e_yaw = abs(wrap(pred[2] - pose[2]))
            if e_xy > 0.3 + 0.25 * path or e_yaw > 0.3 + 0.35 * turn or ex < p['confirm_explained']:
                self.lost, self.confirm, self.rec = True, 0, None          # does not hold up: search again
                self.bad = self.cfg['hold']
                info['rejected_refind'] = (round(e_xy, 2), round(e_yaw, 2), round(ex, 2))
                self.pf_stats['rejected'] = self.pf_stats.get('rejected', 0) + 1
            elif path >= p['confirm_path'] and self.confirm == 0:
                self.rec = None
            else:
                self.confirm = max(self.confirm, 1)
        # stuck check: the pose barely moved while the odometry went on (see stuck_ratio)
        if p['stuck_path'] > 0 and not self.lost:
            self.track.append((odom.copy(), np.array(pose, float)))
            if len(self.track) > p['stuck_window']:
                self.track.pop(0)
                o0, p0 = self.track[0]
                path = sum(np.hypot(*(b[0][:2] - a_[0][:2])) for a_, b in zip(self.track[:-1], self.track[1:]))
                disp = float(np.hypot(*(pose[:2] - p0[:2])))
                if path >= p['stuck_path'] and disp < p['stuck_ratio'] * path:
                    dr = compose(p0, relative(o0, odom))
                    move = True
                    if p['stuck_test']:
                        # dead-reckoned poses with the odom turn scaled (the car turns ~0.6-1.0 of the odom yaw)
                        rel_o = relative(o0, odom)
                        drs = []
                        for k in p['stuck_yaw_scales']:
                            th = rel_o[2] * k
                            d = float(np.hypot(rel_o[0], rel_o[1]))
                            ang = np.arctan2(rel_o[1], rel_o[0]) * k if d > 1e-3 else 0.0
                            drs.append(compose(p0, np.array([d * np.cos(ang), d * np.sin(ang), th])))
                        groups = [[np.array(pose, float)], list(drs)]
                        if len(src) >= 50:
                            for gi, g_ in enumerate(groups):
                                for c0 in list(g_):
                                    q, _, _, good = self.match(src, c0)
                                    if good and np.hypot(*(q[:2] - c0[:2])) < 0.5:
                                        g_.append(q)
                        groups[1] = [c for c in groups[1] if np.hypot(*(c[:2] - pose[:2])) >= 0.3]
                        flat = groups[0] + groups[1]
                        sc = self._score(flat, ranges, angles, p['stuck_beams'])
                        sc_pf = float(sc[:len(groups[0])].max())
                        move = False
                        if groups[1]:
                            i = int(np.argmax(sc[len(groups[0]):]))
                            sc_dr = float(sc[len(groups[0]) + i])
                            move = sc_dr > sc_pf + p['stuck_margin']
                            if move:
                                dr = groups[1][i]
                            info['stuck_scores'] = (round(sc_pf, 1), round(sc_dr, 1))
                    if move:
                        pose = dr
                        self.parts = self._spread(pose, len(self.parts), 0.15, 0.08)
                        self.w = np.full(len(self.parts), 1.0 / len(self.parts))
                        self.pf_stats['stuck'] += 1
                        info['stuck'] = (round(path, 2), round(disp, 2))
                    else:
                        self.pf_stats['stuck_kept'] = self.pf_stats.get('stuck_kept', 0) + 1
                    self.track = []
        # multi-scan check (ms_check): keep the scans with their odometry, test the pose against the last metres
        if p['ms_check']:
            self.ms_path += float(np.hypot(rel[0], rel[1]))
            t_now = self.stamp if self.stamp is not None else self.ms_path
            self.ms_hist.append((self.ms_path, rel.copy(), src[::p['ms_sub']].copy(), t_now))
            while len(self.ms_hist) > 2 and (self.ms_path - self.ms_hist[1][0] > p['ms_back'][-1] + 0.3
                                              or t_now - self.ms_hist[1][3] > p['ms_max_t'] + 0.5):
                self.ms_hist.pop(0)
            self.ms_n += 1
            if not self.lost and self.ms_n % p['ms_every'] == 0 and len(src) >= 50:
                sc = self._ms_score(pose)
                if sc is not None:
                    info['ms_score'] = round(sc, 2)
                    self.ms_bad = self.ms_bad + 1 if sc < p['ms_thr'] else 0
            if self.ms_bad >= p['ms_hold'] and not self.lost:
                self.lost, self.confirm, self.rec = True, 0, None     # the last metres do not fit: search again
                self.bad = self.cfg['hold']
                info['ms_lost'] = True
                self.pf_stats['ms_lost'] = self.pf_stats.get('ms_lost', 0) + 1
        self.pose = pose
        self.valid = not self.lost and self.bad < self.cfg['hold'] and self.confirm == 0
        if self.valid:
            self.dr, self.lost_m = np.array(pose, float), 0.0
        info.update(res=res, inliers=n_in, accepted=bool(ok), explained=ex, confirming=self.confirm)
        self.pf_stats['ms'].append((time.perf_counter() - t0) * 1000)
        return self.pose.copy(), self.valid, info
