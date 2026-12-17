'''
Obstacle / opponent detection on one LiDAR scan (docs/H2H_PORT_DESIGN_1210.md, A1 detect.py).

Ported from ForzaETH race_stack (github.com/ForzaETH/race_stack, branch ros2-humble, MIT License, Copyright (c) 2024
ForzaETH, full text in src/f1tenth/third_party/ForzaETH_race_stack_LICENSE), perception/perception/detect.py:
  - scans2ObsPointCloud: adaptive-breakpoint clustering, d_max = r sin(dphi) / sin(lambda - dphi) + 3 sigma with
    lambda 10 deg, sigma 0.03 m; clusters with too few points or off the track dropped
  - obsPointClouds2obsArray: L-shape rectangle fit (90 angle candidates, closeness criterion of the nearer edges)
  - checkObstacles: size filter
Changes (design A1):
  - the pose is the localization's own pose of the same scan (particle filter + ICP) instead of a TF lookup, and
    the ranges are the ones of that scan (ForzaETH reads self.scans.ranges[i], possibly a newer scan)
  - on-track test: course map EDT at the cluster centre >= infl0 + infl_r * range (range-adaptive inflation) and
    inside the centerline corridor (w_left / w_right of the course npz) instead of the race line's Frenet bounds
  - minimum point count adaptive with the range: clip(0.10 / (r dphi), 3, 10) (a 12 cm box is 4-9 beams at 3-8 m)
  - invalid ranges (inf / NaN / < 0.05 m) dropped; a gap of more than `skip` invalid beams breaks a cluster
  - max size 0.6 m (box diagonal), max viewing range 8 m, clusters behind the laser dropped
  - the centre of the fitted square keeps the visible (near) faces and extends away from the laser (ForzaETH takes
    the rectangle midpoint of the visible points, which is up to half a size too close to the car)
  - (addition, `align`) the scan is first aligned to the map's signed distance field (3 Gauss-Newton steps on the
    wall points, rotation + translation): a 3-6 deg heading error of the pose moves a wall 0.16-0.5 m at 3-5 m,
    which passes the inflation (design C1 "ghost obstacles"). The correction is logged; above align_max it is not used.
  - numpy only per scan (scipy's distance_transform_edt / cKDTree once at init)
'''
import numpy as np

def in_win(s, wins):
    '''station s inside one of the windows [[s0, s1], ...] (s0 > s1 wraps)'''
    return s is not None and any((float(a) <= s <= float(b)) if float(a) <= float(b) else (s >= float(a) or s <= float(b))
                                 for a, b in wins)


DETECT_DEFAULT = dict(
    lam_deg=10.0,          # breakpoint lambda [deg] (ForzaETH)
    sigma=0.03,            # range noise [m] (ForzaETH)
    skip=2,                # at most this many invalid beams inside one cluster
    r_min=0.05, r_max=10.0,
    max_view=8.0,          # [m] clusters farther from the laser are not considered (design: 8 m)
    # (12/17 h2h-verify, coordinator: a stopped car at the end of the upper straight is seen at 8 m, braking from 8 m/s needs ~9.5 m)
    # far_view [m] > 0: while the laser is inside one of the race-line windows far_win [[s0, s1], ...] (the course npz raceline
    # stations; s0 > s1 wraps), max_view = far_view and returns up to far_view + 0.5 m are used. Car bags: a box at the loop entry
    # was detected every frame from 10.7 m (14-20 points, 1940 t150); single-frame ghosts only on 35 solo laps. 0 = off
    far_view=0.0,
    far_win=(),
    # (12/17 P52, edge tester loop entry: a car stopped at s 29.5 / 30.8 hit 6/6 at 2-6.5 m/s with the 8 m view, 1/6 with 11 m) far_obj
    # [[s0, s1], ...]: beyond max_view only objects AT these race-line stations count (the fixed floor return at s 32.5-33.6 behind the
    # loop entry, the ghost caps of far_view in P45, stays out). () = every object, as before
    far_obj=(),
    nmin_width=0.10,       # adaptive min points: clip(nmin_width / (r * dphi), nmin_lo, nmin_hi)
    nmin_lo=3, nmin_hi=10,
    max_size=0.6,          # [m] fitted side above this -> not an obstacle (box diagonal; ForzaETH code 0.5, yaml 1.0)
    pre_extent=0.85,       # [m] first-last point distance above this -> dropped before the fit (cheap wall cut)
    # [m], [m/m] centroid EDT must be >= infl0 + infl_r * range. Design 0.10; 12/08 shadow replay (run 1601, map of
    # 12/02): false clusters at barrier ends / moved barriers have EDT median 0.20 (p10 0.14) at 2.4 m -> 0.20 keeps 27 %
    # of them, and an obstacle near the race line (>= 0.35 m from the walls) still passes up to 7 m
    infl0=0.20, infl_r=0.02,
    ignore=(),             # map circles (x, y, r) [m] where clusters are not obstacles (persistent map differences,
                           # from tools/h2h_shadow_report.py on clean shadow laps)
    corridor_tol=0.0,      # [m] centre lateral offset may exceed w_left / w_right by this
    behind_x=-0.2,         # [m] clusters with the centroid behind this (laser frame x) are dropped
    n_theta=90,            # rectangle fit angle candidates over 90 deg
    min_2pt=0.01,          # closeness criterion distance floor [m]
    align=True,            # scan-to-map alignment before the on-track test (see the module docstring)
    align_stride=4,        # every n-th beam for the alignment
    align_r=8.0,           # [m] only beams up to this range
    align_d=0.30,          # [m] points with |sdf| above this are not wall points (obstacles, unmapped things)
    align_iters=4,
    align_huber=0.05,      # [m]
    process=False,         # (12/16) run the detection in its own process (utils/h2h/detect_proc.py): keeps the node's GIL free
    own_box='',            # (12/16) 'deg0:deg1:r[,...]': returns of our own box, ignored by the DETECTION only (self_mask costs the node
                           # 1-2 ms per scan on the car; the solo configs drive without it)
    proc_hz=20.0,          # ... at most this often [Hz]
    proc_nice=5,           # ... with this niceness (the localization and the policy go first)
    align_max=(0.30, 0.15),  # [m, rad] corrections above this are not used (flagged in the log)
    need_align=False,      # (12/16 race mode) the scan did not align onto the map walls (pose off by > align_max): no obstacles
                           # at all (with a wrong pose every wall is an 'obstacle'; 1342: 98 % of the scans align)
    wall_touch=0.0,        # (12/16 race mode) [m] a cluster with any point this close to a mapped wall is never an obstacle (0 = off)
    # (12/16 18:40, H2H A5 / C3) HYSTERESIS for objects near a wall: a cluster dropped only by the centroid inflation ('wall') whose
    # centroid is still >= infl_soft from the mapped walls is returned in out['soft']; the tracker uses it to UPDATE a track that
    # already exists, never to start one (a birth still needs the full test). Sim (static car 0.13 m off the line at the S exit,
    # centroid 0.21-0.25 m from the wall): the cluster flipped ok / wall every frame -> 4 track ids, counted at 0.94 m, contact at
    # 3.9 m/s. 0 = off
    infl_soft=0.0,
    # (12/17 h2h-verify) INTRUSION: a cluster dropped as touching / near a mapped wall ('touch', 'wall') or merged with the wall
    # behind it ('big') still yields an obstacle from its points that stand >= intrude_d [m] off the mapped walls: consecutive
    # such points (>= intrude_n, extent <= max_size) are fitted as one more obstacle (a crashed car / box resting against the S2
    # or loop wall but sticking onto the line; sim suite v0200: seen only 1.6-2.0 m ahead -> contact). The planner's
    # static_line_tol still drops it unless its edge is near the race line. 0 = off
    intrude_d=0.0,
    intrude_n=6,
    # (12/17 P38 0027, box 0.7 m off the last-corner wall seen only at 2.8 m: from 4.2 m its cluster ran on through clutter 0.16-0.25 m
    # off the wall -> 'touch', and the intrude_d run (0.12 m) was longer than max_size) the run is taken again with this stricter
    # distance [m] when the intrude_d run is too long. 0 = off
    intrude_d2=0.0,
    # (12/17 13:00, build 94: a car standing AGAINST a wall was seen only at 1-4 m: dropped as 'wall' (s 29.5), 'touch' / 'big' (its cluster
    # runs into the wall: s 10.8, 36.5, 39.5); contacts at 2.6-6.4 m/s in 4 of 8 places). intrude_win [[s0, s1], ...]:
    # the intrusion test ONLY for parts AT these race-line stations (s0 > s1 wraps): >= intrude_win_n consecutive points >= intrude_win_d [m]
    # off the mapped walls (0.20: a wall moved by 15 cm stays out), fitted side intrude_win_size .. max_size, inside the corridor. Counts only when
    # seen at the same map place (+- intrude_win_fix [m]) in >= intrude_win_conf of the last 5 scans before: a wall seen with a pose that
    # slips (car 0130, braking into the hairpin: 0.3 m in 0.2 s) does not stay in place. () = off
    intrude_win=(), intrude_win_d=0.20, intrude_win_n=5, intrude_win_size=0.10, intrude_win_conf=3, intrude_win_fix=0.12,
    intrude_win_lat=0.0,   # [m] > 0: only objects whose centre is this close to the race line (a wall piece at s 29.8 d +1.25 passed in 5 car logs)
)


class CourseMap:
    '''course npz (tools/map_to_track.py; occupancy 255 = free, row 0 = lowest y) -> EDT / signed distance and the
    centerline corridor. One per course (both directions share it).'''

    def __init__(self, course_npz):
        from scipy import ndimage
        from scipy.spatial import cKDTree
        z = np.load(course_npz)
        free = np.asarray(z['occupancy']) > 128
        self.res = float(z['resolution'])
        self.org = np.asarray(z['origin'], float)[:2]
        self.H, self.W = free.shape
        # distance [m] of every cell centre to the nearest occupied cell centre (0 inside walls)
        self.edt = (ndimage.distance_transform_edt(free) * self.res).astype(np.float32)
        # signed distance: + in free space, - inside walls, zero crossing about at the wall surface
        sd = np.where(free, self.edt - 0.5 * self.res,
                      -(ndimage.distance_transform_edt(~free) * self.res - 0.5 * self.res)).astype(np.float32)
        self.sdf = sd
        gy, gx = np.gradient(sd, self.res)
        self.gx, self.gy = gx.astype(np.float32), gy.astype(np.float32)
        cl = np.asarray(z['centerline'], float)
        t = np.roll(cl, -1, 0) - np.roll(cl, 1, 0)
        self.cl = cl
        self.cl_t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        self.wl, self.wr = np.asarray(z['w_left'], float), np.asarray(z['w_right'], float)
        self.cl_tree = cKDTree(cl)
        self.rl_s = None                     # (12/17) race-line stations (far_win)
        if 'raceline' in z.files:
            rl = np.asarray(z['raceline'], float)
            seg = np.linalg.norm(np.roll(rl, -1, 0) - rl, axis=1)
            self.rl_tree, self.rl_s, self.rl_L = cKDTree(rl), np.r_[0.0, np.cumsum(seg)[:-1]], float(seg.sum())

    def station(self, x, y):
        '''(12/17) race-line station [m] of the nearest race-line point, or None (no raceline in the npz)'''
        if self.rl_s is None:
            return None
        return float(self.rl_s[int(self.rl_tree.query([float(x), float(y)])[1])])

    def _cells(self, x, y):
        ix = np.floor((np.asarray(x, float) - self.org[0]) / self.res).astype(np.int64)
        iy = np.floor((np.asarray(y, float) - self.org[1]) / self.res).astype(np.int64)
        ok = (ix >= 0) & (ix < self.W) & (iy >= 0) & (iy < self.H)
        return np.clip(ix, 0, self.W - 1), np.clip(iy, 0, self.H - 1), ok

    def dist(self, x, y):
        '''EDT [m] at map points (0 outside the grid)'''
        ix, iy, ok = self._cells(x, y)
        return np.where(ok, self.edt[iy, ix], 0.0)

    def signed(self, x, y):
        ix, iy, ok = self._cells(x, y)
        return (np.where(ok, self.sdf[iy, ix], -1.0), np.where(ok, self.gx[iy, ix], 0.0),
                np.where(ok, self.gy[iy, ix], 0.0))

    def corridor(self, x, y, tol=0.0):
        '''signed offset from the centerline (+ left) and whether it is inside [-w_right, w_left] (+ tol)'''
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        _, j = self.cl_tree.query(np.column_stack([x, y]))
        dx, dy = x - self.cl[j, 0], y - self.cl[j, 1]
        lat = self.cl_t[j, 0] * dy - self.cl_t[j, 1] * dx
        return lat, (lat <= self.wl[j] + tol) & (lat >= -self.wr[j] - tol)

    def ray_free(self, x0, y0, x1, y1, n=16, stop=0.3, clear=0.02):
        '''line of sight from (x0, y0) to `stop` m before (x1, y1): no occupied cell on it (EDT > clear)'''
        L = np.hypot(x1 - x0, y1 - y0)
        if L <= stop:
            return True
        f = np.linspace(0.0, (L - stop) / L, n)
        return bool(np.all(self.dist(x0 + f * (x1 - x0), y0 + f * (y1 - y0)) > clear))


def _rect_fit(P, n_theta, d0):
    '''ForzaETH obsPointClouds2obsArray fit (closeness criterion): P (n, 2) -> (theta, c1 min/max, c2 min/max)'''
    th = np.arange(n_theta) * (0.5 * np.pi / n_theta)
    ct, st = np.cos(th), np.sin(th)
    c1 = P[:, :1] * ct + P[:, 1:] * st            # (n, T)
    c2 = -P[:, :1] * st + P[:, 1:] * ct
    a1, b1 = c1.max(0) - c1, c1 - c1.min(0)
    a2, b2 = c2.max(0) - c2, c2 - c2.min(0)
    # per axis the edge the points are nearer to (norm over the points), as in ForzaETH
    D1 = np.where((np.linalg.norm(a1, axis=0) <= np.linalg.norm(b1, axis=0))[None, :], a1, b1)
    D2 = np.where((np.linalg.norm(a2, axis=0) <= np.linalg.norm(b2, axis=0))[None, :], a2, b2)
    D = np.maximum(np.minimum(D1, D2), d0)
    k = int(np.argmax((1.0 / D).sum(0)))
    return th[k], c1[:, k].min(), c1[:, k].max(), c2[:, k].min(), c2[:, k].max()


class Detector:
    '''detect(ranges, angles, pose) -> obstacles in the map frame. pose: base_link (x, y, yaw) of THIS scan.'''

    def __init__(self, cmap, laser_x=0.13, cfg=None):
        self.cmap = cmap
        self.laser_x = float(laser_x)
        self.cfg = dict(DETECT_DEFAULT, **(cfg or {}))
        self._ang = None
        self._iw = []                                        # intrude_win: candidate places of the last scans

    def _align(self, x, y, lx, ly, yaw):
        '''scan (laser frame points) -> small correction (dx, dy, dth) of the laser pose onto the map walls'''
        c = self.cfg
        cs, sn = np.cos(yaw), np.sin(yaw)
        mx, my = lx + cs * x - sn * y, ly + sn * x + cs * y
        d, _, _ = self.cmap.signed(mx, my)
        m = np.abs(d) < c['align_d']
        if m.sum() < 30:
            return np.zeros(3), False
        px, py = mx[m] - lx, my[m] - ly                 # points relative to the laser (rotation about the laser)
        T = np.zeros(3)
        for _ in range(c['align_iters']):
            ct, st = np.cos(T[2]), np.sin(T[2])
            qx, qy = lx + T[0] + ct * px - st * py, ly + T[1] + st * px + ct * py
            r, gx, gy = self.cmap.signed(qx, qy)
            # d r / d theta = grad . (-sin th px - cos th py, cos th px - sin th py)
            jt = gx * (-st * px - ct * py) + gy * (ct * px - st * py)
            J = np.column_stack([gx, gy, jt])
            ar = np.abs(r)
            w = np.where(ar <= c['align_huber'], 1.0, c['align_huber'] / np.maximum(ar, 1e-9))
            w = np.where(ar < c['align_d'], w, 0.0)
            A = (J * w[:, None]).T @ J + np.diag([1e-3, 1e-3, 1e-2])
            g = (J * w[:, None]).T @ r
            T = T - np.linalg.solve(A, g)
        ok = np.hypot(T[0], T[1]) <= c['align_max'][0] and abs(T[2]) <= c['align_max'][1]
        return T, bool(ok)

    def _intrude(self, c, ind, x, y, cand_, lx, ly, cs, sn, yaw, obs):
        '''(12/17 h2h-verify) intrusion test (intrude_d / intrude_d2) on wall-bound clusters cand_ [(first, last) scan point]: obstacle
        rows appended to obs; returns their number'''
        n_int = 0
        for a0, a1 in cand_:
            xs, ys = x[a0:a1 + 1], y[a0:a1 + 1]
            if len(xs) < int(c.get('intrude_n') or 6):
                continue
            gx_, gy_ = lx + cs * xs - sn * ys, ly + sn * xs + cs * ys
            ew_ = self.cmap.dist(gx_, gy_)
            P = None
            for ind_ in (ind, float(c.get('intrude_d2') or 0.0)):
                if ind_ <= 0 or (P is not None):
                    break
                far_ = ew_ >= ind_
                if far_.sum() < int(c.get('intrude_n') or 6):
                    break
                kf_ = np.flatnonzero(far_)
                _, ins_ = self.cmap.corridor(gx_[kf_], gy_[kf_], c['corridor_tol'])
                far_[kf_[~ins_]] = False
                if far_.sum() < int(c.get('intrude_n') or 6):
                    break
                # longest run of consecutive off-map points
                k0, best = None, (0, -1)
                for k in range(len(far_) + 1):
                    if k < len(far_) and far_[k]:
                        k0 = k if k0 is None else k0
                    elif k0 is not None:
                        if k - k0 > best[1] - best[0] + 1:
                            best = (k0, k - 1)
                        k0 = None
                if best[1] - best[0] + 1 < int(c.get('intrude_n') or 6):
                    break
                P_ = np.column_stack([xs[best[0]:best[1] + 1], ys[best[0]:best[1] + 1]])
                if np.hypot(*(P_[-1] - P_[0])) <= c['max_size']:
                    fit_ = _rect_fit(P_, c['n_theta'], c['min_2pt'])
                    if max(fit_[2] - fit_[1], fit_[4] - fit_[3]) <= c['max_size']:
                        P = P_                               # else: the stricter distance next (intrude_d2)
            if P is None:
                continue
            th, a1_, b1_, a2_, b2_ = fit_
            size = max(b1_ - a1_, b2_ - a2_)
            h = 0.5 * size
            u = a1_ + h if a1_ > 0 else (b1_ - h if b1_ < 0 else 0.5 * (a1_ + b1_))
            v = a2_ + h if a2_ > 0 else (b2_ - h if b2_ < 0 else 0.5 * (a2_ + b2_))
            ox, oy = u * np.cos(th) - v * np.sin(th), u * np.sin(th) + v * np.cos(th)
            gx, gy = lx + cs * ox - sn * oy, ly + sn * ox + cs * oy
            obs.append([gx, gy, size, len(P), float(np.hypot(P[:, 0], P[:, 1]).mean()), float(self.cmap.dist(gx, gy)), wrap(th + yaw)])
            n_int += 1
        return n_int

    def _intrude_win(self, c, x, y, cand_, lx, ly, cs, sn, yaw, obs):
        '''(12/17 13:00) intrude_win: the part of a wall-bound cluster that stands off the mapped walls, inside station windows'''
        new = []
        d_, n_, smin = float(c['intrude_win_d']), int(c['intrude_win_n']), float(c['intrude_win_size'])
        for a0, a1 in cand_:
            xs, ys = x[a0:a1 + 1], y[a0:a1 + 1]
            gx_, gy_ = lx + cs * xs - sn * ys, ly + sn * xs + cs * ys
            ew_ = self.cmap.dist(gx_, gy_)
            for s0, s1 in c['intrude_win']:
                f_ = ew_ >= d_
                if f_.sum() < n_:
                    continue
                kf = np.flatnonzero(f_)
                _, ins = self.cmap.corridor(gx_[kf], gy_[kf], c['corridor_tol'])
                kf = kf[ins]
                if len(kf) < n_:
                    continue
                for run in np.split(kf, np.flatnonzero(np.diff(kf) > 1) + 1):      # consecutive points
                    if len(run) < n_:
                        continue
                    P = np.column_stack([xs[run], ys[run]])
                    if np.hypot(*(P[-1] - P[0])) > c['max_size'] or np.hypot(*np.diff(P, axis=0).T).max() > 0.25:
                        continue
                    s_q = self.cmap.station(gx_[run].mean(), gy_[run].mean())
                    if s_q is None or not ((s0 <= s_q <= s1) if s0 <= s1 else (s_q >= s0 or s_q <= s1)):
                        continue
                    th, a1_, b1_, a2_, b2_ = _rect_fit(P, c['n_theta'], c['min_2pt'])
                    size = max(b1_ - a1_, b2_ - a2_)
                    if not smin <= size <= c['max_size']:
                        continue
                    h = 0.5 * size
                    u = a1_ + h if a1_ > 0 else (b1_ - h if b1_ < 0 else 0.5 * (a1_ + b1_))
                    v = a2_ + h if a2_ > 0 else (b2_ - h if b2_ < 0 else 0.5 * (a2_ + b2_))
                    ox, oy = u * np.cos(th) - v * np.sin(th), u * np.sin(th) + v * np.cos(th)
                    gx, gy = lx + cs * ox - sn * oy, ly + sn * ox + cs * oy
                    lat_ = float(c['intrude_win_lat'] or 0.0)
                    if lat_ > 0 and float(self.cmap.rl_tree.query([gx, gy])[0]) > lat_:
                        continue
                    new.append([gx, gy, size, len(P), float(np.hypot(P[:, 0], P[:, 1]).mean()), float(self.cmap.dist(gx, gy)), wrap(th + yaw)])
        n_int = 0
        for o in new:
            seen = sum(any(np.hypot(q[0] - o[0], q[1] - o[1]) <= float(c['intrude_win_fix']) for q in h_) for h_ in self._iw)
            if seen >= int(c['intrude_win_conf']):
                obs.append(o)
                n_int += 1
        self._iw = (self._iw + [[(o[0], o[1]) for o in new]])[-5:]
        return n_int

    def detect(self, ranges, angles, pose, keep_cand=8):
        out = self._detect(ranges, angles, pose, keep_cand)
        fo_ = self.cfg.get('far_obj')
        if fo_ and float(self.cfg.get('far_view') or 0.0) > 0:
            for k_ in ('obs', 'soft'):
                O = out.get(k_)
                if O is None or not len(O):
                    continue
                O = np.asarray(O, float).reshape(-1, 7)
                far = np.hypot(O[:, 0] - out['laser'][0], O[:, 1] - out['laser'][1]) > float(self.cfg['max_view'])
                if not far.any():
                    continue
                keep = np.array([(not f) or in_win(self.cmap.station(q[0], q[1]), fo_) for f, q in zip(far, O)], bool)
                if not keep.all():
                    out['drops']['farobj'] = out['drops'].get('farobj', 0) + int((~keep).sum())
                    out[k_] = O[keep]
        return out

    def _detect(self, ranges, angles, pose, keep_cand=8):
        '''-> dict: obs (k, 7) [x, y, size, n_pts, range, edt, theta] in the map frame, the clusters considered (for
        the log, <= keep_cand: x, y, n, size, edt, reason), the number of raw clusters, drop counts, alignment'''
        c = self.cfg
        r = np.asarray(ranges, float)
        a = np.asarray(angles, float)
        n_b = min(len(r), len(a))
        r, a = r[:n_b], a[:n_b]
        for w in str(c.get('own_box') or '').split(','):
            q = [float(v) for v in w.split(':') if v]
            if len(q) == 3:
                r = np.where((a >= np.radians(q[0])) & (a <= np.radians(q[1])) & (r < q[2]), np.inf, r)
        inc = float(a[1] - a[0]) if n_b > 1 else np.radians(0.25)
        px, py, yaw = (float(v) for v in pose[:3])
        lx, ly = px + self.laser_x * np.cos(yaw), py + self.laser_x * np.sin(yaw)
        mv_, rmax_ = float(c['max_view']), float(c['r_max'])
        fv_ = float(c.get('far_view') or 0.0)
        if fv_ > 0 and len(c.get('far_win') or ()):
            s_l = self.cmap.station(lx, ly)
            if s_l is not None and any((a_ <= s_l <= b_) if a_ <= b_ else (s_l >= a_ or s_l <= b_)
                                       for a_, b_ in (tuple(float(q) for q in w) for w in c['far_win'])):
                mv_, rmax_ = max(mv_, fv_), max(rmax_, fv_ + 0.5)
        ok = np.isfinite(r) & (r > c['r_min']) & (r < rmax_)
        idx = np.flatnonzero(ok)
        out = dict(obs=np.zeros((0, 7)), cand=[], n_raw=0, drops={}, align=np.zeros(3), align_ok=False,
                   laser=(lx, ly, yaw), soft=np.zeros((0, 7)))
        if len(idx) < 3:
            return out
        rr, aa = r[idx], a[idx]
        x, y = rr * np.cos(aa), rr * np.sin(aa)
        # 1. adaptive breakpoints (ForzaETH scans2ObsPointCloud)
        dk = np.diff(idx)
        dphi = dk * inc
        lam = np.radians(c['lam_deg'])
        dmax = rr[:-1] * np.sin(dphi) / np.sin(np.maximum(lam - dphi, 1e-3)) + 3.0 * c['sigma']
        brk = (np.hypot(np.diff(x), np.diff(y)) > dmax) | (dk > c['skip'] + 1)
        lab = np.concatenate([[0], np.cumsum(brk)])
        n_cl = int(lab[-1]) + 1
        out['n_raw'] = n_cl
        cnt = np.bincount(lab, minlength=n_cl)
        start = np.flatnonzero(np.concatenate([[True], brk]))
        end = np.concatenate([start[1:], [len(lab)]]) - 1
        rm = np.bincount(lab, rr, n_cl) / cnt
        cx, cy = np.bincount(lab, x, n_cl) / cnt, np.bincount(lab, y, n_cl) / cnt
        ext = np.hypot(x[end] - x[start], y[end] - y[start])
        nmin = np.floor(np.clip(c['nmin_width'] / (rm * inc), c['nmin_lo'], c['nmin_hi']))
        reason = np.full(n_cl, '', dtype=object)
        drops = {}

        def drop(mask, why):
            m = mask & (reason == '')
            reason[m] = why
            drops[why] = int(m.sum())
        drop(rm > mv_, 'far')
        drop(cx + self.laser_x < c['behind_x'], 'behind')
        drop(cnt < nmin, 'few')
        drop(ext > c['pre_extent'], 'big')
        # 2. the laser pose in the map (+ alignment of the scan onto the walls)
        if c['align']:
            st = max(int(c['align_stride']), 1)
            m = rr[::st] < c['align_r']
            T, aok = self._align(x[::st][m], y[::st][m], lx, ly, yaw)
            out['align'], out['align_ok'] = T, aok
            if aok:
                lx, ly, yaw = lx + T[0], ly + T[1], yaw + T[2]
                out['laser'] = (lx, ly, yaw)
        cs, sn = np.cos(yaw), np.sin(yaw)
        if c['need_align'] and c['align'] and not out['align_ok']:
            drop(reason == '', 'noalign')
        if c['wall_touch'] > 0:
            k_ = np.flatnonzero(reason == '')
            if len(k_):
                ew = self.cmap.dist(lx + cs * x - sn * y, ly + sn * x + cs * y)
                mn = np.minimum.reduceat(ew, start)          # labels are consecutive runs: per-cluster minimum
                drop(mn < c['wall_touch'], 'touch')
        # 3. on the track: centroid EDT >= range-adaptive inflation, inside the corridor, not in an ignore zone
        k_ = np.flatnonzero(reason == '')
        if not len(k_):
            ind = float(c.get('intrude_d') or 0.0)
            if ind > 0:                                     # (12/17) no free cluster: the intrusion test still runs (P38 0027)
                obs = []
                n_int = self._intrude(c, ind, x, y, [(start[q], end[q]) for q in np.flatnonzero(np.isin(reason, ['touch', 'big']))],
                                      lx, ly, cs, sn, yaw, obs)
                if n_int:
                    drops['intrude'] = n_int
                    out['obs'] = np.array(obs, float).reshape(-1, 7)
            if len(c.get('intrude_win') or ()):
                obs = []
                n_iw = self._intrude_win(c, x, y, [(start[q], end[q]) for q in np.flatnonzero(np.isin(reason, ['touch', 'big']))],
                                         lx, ly, cs, sn, yaw, obs)
                if n_iw:
                    drops['intwin'] = n_iw
                    out['obs'] = np.array(obs, float).reshape(-1, 7)
            out['drops'] = drops
            return out
        S, n_s, rs = np.column_stack([start[k_], end[k_]]), cnt[k_], rm[k_]
        why = np.full(len(k_), '', dtype=object)
        mx, my = lx + cs * cx[k_] - sn * cy[k_], ly + sn * cx[k_] + cs * cy[k_]
        e = self.cmap.dist(mx, my)
        _, inside = self.cmap.corridor(mx, my, c['corridor_tol'])
        wall = e < c['infl0'] + c['infl_r'] * rs
        why[wall] = 'wall'
        isoft = c.get('infl_soft') or 0.0
        soft = wall & (e >= isoft) & inside if isoft > 0 else np.zeros(len(k_), bool)
        off = (why == '') & ~inside
        why[off] = 'off'
        drops['wall'], drops['off'] = int(wall.sum()), int(off.sum())
        if len(c['ignore']):
            Z = np.asarray(c['ignore'], float).reshape(-1, 3)
            ign = (why == '') & (np.hypot(mx[:, None] - Z[None, :, 0], my[:, None] - Z[None, :, 1]) < Z[None, :, 2]).any(1)
            why[ign] = 'ignore'
            drops['ignore'] = int(ign.sum())
        obs, logc, sob = [], [], []
        for q in range(len(S)):
            row = None
            if why[q] == '' or soft[q]:
                P = np.column_stack([x[S[q, 0]:S[q, 1] + 1], y[S[q, 0]:S[q, 1] + 1]])
                th, a1, b1, a2, b2 = _rect_fit(P, c['n_theta'], c['min_2pt'])
                size = max(b1 - a1, b2 - a2)
                if size > c['max_size']:
                    if why[q] == '':
                        why[q] = 'size'
                        drops['size'] = drops.get('size', 0) + 1
                else:
                    # square of side `size` with the visible (near) faces kept: it extends away from the laser
                    # (laser = origin of this frame: its coordinate is 0 on both axes)
                    h = 0.5 * size
                    u = a1 + h if a1 > 0 else (b1 - h if b1 < 0 else 0.5 * (a1 + b1))
                    v = a2 + h if a2 > 0 else (b2 - h if b2 < 0 else 0.5 * (a2 + b2))
                    ox, oy = u * np.cos(th) - v * np.sin(th), u * np.sin(th) + v * np.cos(th)
                    gx, gy = lx + cs * ox - sn * oy, ly + sn * ox + cs * oy
                    row = [gx, gy, size, n_s[q], rs[q], float(self.cmap.dist(gx, gy)), wrap(th + yaw)]
                    if why[q] == '':
                        obs.append(row)
                    else:
                        sob.append(row)                     # 'wall' by the centroid only: hysteresis candidate
                        row = None
            if len(logc) < keep_cand:
                logc.append((float(mx[q]), float(my[q]), int(n_s[q]), (row[2] if row else -1.0), float(e[q]),
                             why[q] or 'ok'))
        ind = float(c.get('intrude_d') or 0.0)
        if ind > 0:                                         # (12/17) wall-bound clusters: the part sticking out of the mapped walls
            cand_ = [(start[q], end[q]) for q in np.flatnonzero(np.isin(reason, ['touch', 'big']))]
            cand_ += [(S[q, 0], S[q, 1]) for q in range(len(S)) if why[q] == 'wall' and not soft[q]]
            n_int = self._intrude(c, ind, x, y, cand_, lx, ly, cs, sn, yaw, obs)
            if n_int:
                drops['intrude'] = n_int
        if len(c.get('intrude_win') or ()):
            cand_ = [(start[q], end[q]) for q in np.flatnonzero(np.isin(reason, ['touch', 'big']))]
            cand_ += [(S[q, 0], S[q, 1]) for q in range(len(S)) if why[q] in ('wall', 'off')]
            n_iw = self._intrude_win(c, x, y, cand_, lx, ly, cs, sn, yaw, obs)
            if n_iw:
                drops['intwin'] = n_iw
        out['obs'] = np.array(obs, float).reshape(-1, 7)
        out['soft'] = np.array(sob, float).reshape(-1, 7)
        out['cand'] = logc
        out['drops'] = drops
        return out


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi
