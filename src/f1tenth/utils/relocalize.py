'''
    Race mode (12/16): where is the car standing? A global search without any previous pose.

    In the race nobody may press a key after the start: after a crash the marshals put the car back by hand and it has to
    find itself again (docs/CAR_RUNS_1216_DAY.md P9). The particle filter cannot do that for a standing car: it wants a
    re-found pose confirmed by 1 m of driving and, soon after losing the pose, it only looks near the old place.

    GlobalSearch.search(one scan):
      1. every place of the course corridor (grid_xy) x every heading within yaw_max of the driving direction, scored
         with the particle filter's range table (n_beams beams, |measured - expected| clipped at `clip`: a car, a marshal
         or a moved board costs every place the same);
      2. the best `top` distinct places refined by ICP;
      3. score = share of the scan on the map walls - 1.5 x share of beams that see THROUGH a map wall - 2 x mean range
         error outside the span of the neighbouring rays (people and cars make beams shorter, never longer: a wrong place
         is usually given away by beams that reach too far).
    Relocator: the pose is accepted only when the car stands still, `n_ok` searches in a row over >= `t_ok` s agree and
    (12/16 17:35: near the crash place n_near passes, one of them full-course, see CFG) every one passes the limits (share, through, residual, lead over the best OTHER place, on the corridor, heading
    within head_max of the driving direction). A wrong pose is worse than waiting.

    Offline (12/16, tools/reloc_eval.py): 400 simulated standing scans at random places of today's walls (+-40 deg,
    next to walls, a car 1-2 m ahead, people's legs), searched on a map of the same walls: best place right 400/400.
'''
import numpy as np

from utils.localizer import icp, transform, wrap


class GlobalSearch:
    CFG = dict(grid_xy=0.15, half_width=1.6, grid_yaw=np.radians(6), yaw_max=np.radians(75), n_beams=54, clip=0.6,
               top=24, sep_xy=0.35, sep_yaw=0.45, near=0.12, through_m=0.35, span=0.035, span_tol=0.15, k_through=1.5,
               k_err=2.0, alt_xy=0.8, alt_yaw=0.6, front_deg=30.0, front_max=25.0, front_n=12, k_front=0.5)
    # front_*: the range table stops at 10 m, so on the long straight (s 21-27) every place along it explains the scan
    #   (simulated standing scans: best pose 2-7 m off, score gaps < 0.05). The beams within +-front_deg of the heading are
    #   ray-cast to front_max [m] for every hypothesis; share of them within 0.1 m + 5 % of the cast range = 'front';
    #   score -= k_front * (1 - front) when at least front_n beams return (a car or a person ahead lowers every place alike)

    def __init__(self, loc, centerline, **cfg):
        '''loc: utils.localizer_pf.ParticleLocalizer (map, range table); centerline (N, 2) in the driving direction'''
        self.c = dict(self.CFG, **{k: v for k, v in cfg.items() if k in self.CFG})
        self.loc = loc
        self.set_course(centerline)

    def set_course(self, centerline):
        from scipy.spatial import cKDTree
        c, L = self.c, self.loc
        cl = np.asarray(centerline, float)[:, :2]
        t = np.roll(cl, -1, 0) - np.roll(cl, 1, 0)
        self.cl, self.cl_h, self.cl_tree = cl, np.arctan2(t[:, 1], t[:, 0]), cKDTree(cl)
        k = max(int(round(c['grid_xy'] / L.gres)), 1)
        m = (L.cell_iy % k == 0) & (L.cell_ix % k == 0)
        xy = np.column_stack([L.gorg[0] + (L.cell_ix[m] + .5) * L.gres, L.gorg[1] + (L.cell_iy[m] + .5) * L.gres])
        wall = L.tree.query(xy)[0]
        d, j = self.cl_tree.query(xy)
        on = (d < c['half_width']) & (wall > 0.10)
        xy, j = xy[on], j[on]
        # the place must belong to this corridor: no wall on the straight line to its centerline point
        f = np.linspace(0, 1, 24)[None, :, None]
        seg = xy[:, None] * (1 - f) + cl[j][:, None] * f
        free = (L.tree.query(seg.reshape(-1, 2))[0].reshape(len(xy), -1) > 0.06).all(1)
        xy, j = xy[free], j[free]
        o = np.arange(-c['yaw_max'], c['yaw_max'] + 1e-6, c['grid_yaw'])
        self.grid = np.column_stack([np.repeat(xy, len(o), 0), wrap(np.repeat(self.cl_h[j], len(o)) + np.tile(o, len(xy)))])

    def coarse(self, r, a, grid=None):
        '''mean clipped range error of every grid pose [m] (None: too few returns)'''
        c, L = self.c, self.loc
        grid = self.grid if grid is None else grid
        hit = np.isfinite(r) & (r > L.cfg['r_min']) & (r < L.pf['max_range'])
        i = np.linspace(0, len(r) - 1, c['n_beams']).round().astype(int)
        i = i[hit[i]]
        if len(i) < 20:
            return None
        obs = np.rint(r[i] / L.gres).astype(np.int64)
        cut = int(round(c['clip'] / L.gres))
        out = np.empty(len(grid), np.float32)
        for k in range(0, len(grid), 20000):
            e, _ = L._expected(grid[k:k + 20000], a[i])
            e -= obs[None]
            np.abs(e, out=e)
            np.minimum(e, cut, out=e)
            out[k:k + 20000] = e.mean(1)
        return out * L.gres

    def prep(self, ranges, angles):
        L = self.loc
        r, a = np.asarray(ranges, float), np.asarray(angles, float)
        src = L.points(r, a)
        st = L.cfg['stride']
        rs, as_ = r[::st], a[::st]
        q = np.isfinite(rs) & (rs > L.cfg['r_min']) & (rs < L.cfg['r_max'])
        return src, rs[q], as_[q]

    def measure(self, src, rs, as_, pose):
        '''-> (score, share on the walls, share through the walls, range error outside the neighbour span) at a pose'''
        c, L = self.c, self.loc
        d, _ = L.nn.query(transform(src, pose), distance_upper_bound=c['near'])
        on = np.isfinite(d)
        P = np.asarray(pose, float)[None]
        D = []
        for o in (-c['span'], 0.0, c['span']):
            e, ok = L._expected(P, as_ + o)
            if not ok[0]:
                return -9.0, 0.0, 1.0, 1.0
            D.append(e[0] * L.gres)
        D = np.array(D)
        lo, hi = D.min(0), D.max(0)
        err = np.where((rs > lo - c['span_tol']) & (rs < hi + c['span_tol']), 0.0,
                       np.minimum(np.abs(rs - lo), np.abs(rs - hi)))
        th = float((rs > hi + c['through_m']).mean())
        er = float(np.minimum(err, 0.5).mean())
        sh = float(on.mean())
        return sh - c['k_through'] * th - c['k_err'] * er, sh, th, er

    def search(self, ranges, angles, window=None):
        '''-> list of dict(pose, score, share, through, err, res, n) best first (distinct places), [] if nothing fits.
        window (x, y, radius): only the grid places within radius of (x, y) (the fast local pass of the race restart)'''
        c, L = self.c, self.loc
        r, a = np.asarray(ranges, float), np.asarray(angles, float)
        grid = self.grid
        if window is not None:
            grid = grid[np.hypot(grid[:, 0] - window[0], grid[:, 1] - window[1]) < window[2]]
            if len(grid) < 50:
                return []
        e = self.coarse(r, a, grid)
        if e is None:
            return []
        src, rs, as_ = self.prep(r, a)
        if len(src) < 50:
            return []
        n0 = min(1500, len(e) - 1)
        order = np.argpartition(e, n0)[:n0]
        P = grid[order[np.argsort(e[order])]]
        cand, alive = [], np.ones(len(P), bool)
        while alive.any() and len(cand) < c['top']:
            k = int(np.argmax(alive))
            cand.append(P[k])
            alive &= ~((np.hypot(P[:, 0] - P[k, 0], P[:, 1] - P[k, 1]) < c['sep_xy']) & (np.abs(wrap(P[:, 2] - P[k, 2])) < c['sep_yaw']))
        out = []
        for p0 in cand:
            p, res, n, _ = icp(src, L.pts, L.nn, L.n, L.ok, p0, iters=10, d_max=(0.6, 0.4, 0.25, 0.15))
            if not np.isfinite(res) or n < L.cfg['min_inliers']:
                continue
            sc, sh, th, er = self.measure(src, rs, as_, p)
            fr = self.front(r, a, p)
            if fr is not None:
                sc -= c['k_front'] * (1.0 - fr)
            out.append(dict(pose=p, score=sc, share=sh, through=th, err=er, res=res, n=n, front=fr))
        out.sort(key=lambda h: -h['score'])
        keep = []
        for h in out:
            if all(np.hypot(*(h['pose'][:2] - g['pose'][:2])) > 0.25 or abs(wrap(h['pose'][2] - g['pose'][2])) > 0.3 for g in keep):
                keep.append(h)
        return keep

    def front(self, ranges, angles, pose):
        '''share of the forward beams (|angle| < front_deg, every 4th, returns 0.3 m .. front_max) whose range matches a ray
        cast on the map from this pose (tolerance 0.1 m + 5 %); None with fewer than front_n such beams'''
        c, L = self.c, self.loc
        q = np.where((np.abs(angles) < np.radians(c['front_deg'])) & np.isfinite(ranges) & (ranges > 0.3)
                     & (ranges < c['front_max']))[0][::4]
        if len(q) < c['front_n']:
            return None
        rm, am = ranges[q], angles[q]
        x0 = pose[0] + L.laser_x * np.cos(pose[2])
        y0 = pose[1] + L.laser_x * np.sin(pose[2])
        dx, dy = np.cos(pose[2] + am), np.sin(pose[2] + am)
        st = np.arange(L.gres, c['front_max'], L.gres)
        H, W = L.free.shape
        ix = np.floor((x0 + dx[:, None] * st - L.gorg[0]) / L.gres).astype(np.int64)
        iy = np.floor((y0 + dy[:, None] * st - L.gorg[1]) / L.gres).astype(np.int64)
        inside = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
        hit = ~inside
        hit[inside] = ~L.free[iy[inside], ix[inside]]
        j = hit.argmax(1)
        exp = np.where(hit[np.arange(len(j)), j], st[j], c['front_max'])
        return float((np.abs(rm - exp) < 0.1 + 0.05 * rm).mean())

    def lead(self, hyps):
        '''score lead of the best place over the best place somewhere else (1.0 when there is none)'''
        c, b = self.c, hyps[0]
        for h in hyps[1:]:
            if np.hypot(*(h['pose'][:2] - b['pose'][:2])) > c['alt_xy'] or abs(wrap(h['pose'][2] - b['pose'][2])) > c['alt_yaw']:
                return b['score'] - h['score']
        return 1.0

    def course_error(self, pose):
        '''(distance to the centerline [m], heading off the driving direction [rad])'''
        d, j = self.cl_tree.query(np.asarray(pose[:2], float))
        return float(d), float(wrap(pose[2] - self.cl_h[int(j)]))


class Relocator:
    '''acceptance of GlobalSearch results while the car stands (see the module doc). ROS-free: agent_node and the replay /
    offline tools use the same code.'''
    CFG = dict(still_s=1.5, still_v=0.05, still_d=0.05, still_frac=0.12, every=0.05, n_ok=3, t_ok=1.0, agree_xy=0.15,
               agree_yaw=0.12, share_min=0.8, through_max=0.08, err_max=0.10, res_max=0.025, lead_min=0.15,
               head_max=np.radians(60), corridor=1.3, open_m=1.0, open_min=0.2, open_far=0.5, prior_r=4.0, lead_far=0.3, lead_away=0.05,
               still_near=0.7, n_near=2, t_near=0.1, local=False, win_extra=1.0)
    # (12/16 17:35, car 1714: 6-13 s from standing to go) two speeds of acceptance:
    #   NEAR the crash place (best pose within prior_rad of the prior): standing >= still_near [s] when the pass ends,
    #     n_near agreeing passing searches over >= t_near [s] (different scans), at least one of them a full-course search
    #     (its lead over look-alikes far away, lead_away, is checked there). Searches run back to back (every).
    #   FAR from it (or no prior): unchanged, n_ok full-course passes over >= t_ok s and standing >= still_s.
    #   local=True: every other pass searches only the grid within prior_rad + win_extra of the prior (49 vs 90 ms on the PC,
    #     ICP of the 24 seeds dominates). OFF: it sees more look-alikes near the crash place than the full search (24 seeds
    #     over the course) and refused a stopped-car-ahead case for 60 s (lead 0.07) that the full search accepted at 5.8 s;
    #     it would save only ~0.2 s on the car.
    # open_m / open_min: at least this share of the returns farther than open_m [m] (a marshal bent over the car). Normal
    #   scans of this narrow track: 0.25-0.7 beyond 1 m (1 % of the driving scans below 0.27), so it does not separate the
    #   car log 1422 211 s case (nose-in at the loop wall, 27 % beyond 1 m, the mirror place 15 m away accepted with share
    #   0.98, lead 0.20-0.65 on the 12/15 map): open_far refuses that one (a pose far from the crash place needs an open
    #   scan: 50 % beyond 1 m).
    # prior_r / lead_far / lead_away: the marshals put the car back near where it crashed (the last valid pose before the
    #   hold). A best pose farther than prior_r [m] from it needs a lead of lead_far over every other place (the course is
    #   nearly point-symmetric: the mirror place is the typical wrong pose); a best pose near it needs lead_min over the
    #   other places near it and only lead_away over look-alikes far from it.
    # share / through / err / res limits: 240 simulated standing scans on today's walls searched on the 12/15 map: the
    #   lead decides (strict 0.85 / 0.04 / 0.06 / 0.02 accepted 85, these 126, both 0 wrong)

    def __init__(self, search, **cfg):
        self.gs = search
        self.c = dict(self.CFG, **{k: v for k, v in cfg.items() if k in self.CFG})
        self.reset()

    def reset(self, prior=None, prior_extra=0.0):
        '''prior: last trusted (x, y) before the hold; prior_extra [m]: distance driven since then (wheel odometry, the
        localization was lost before the crash) -> the "near the crash place" radius is prior_r + prior_extra'''
        self.prior = None if prior is None else np.asarray(prior, float)[:2]
        self.prior_rad = float(self.c['prior_r']) + max(float(prior_extra), 0.0)
        self.ok_hist = []               # (t, pose) of consecutive passing searches
        self.still_since, self.ref, self.ref_t = None, None, None
        self.last_search = -1e9
        self.last = None                # the last search's verdict (dict) for the log
        self.n_search = 0
        self.ms = {}                    # kind -> mean search time [ms] (for the log)

    def next_window(self):
        '''the next search: None = the whole course, (x, y, radius) = local pass around the prior'''
        lv = self.last or {}
        if (not self.c['local'] or self.prior is None or lv.get('kind') != 'global' or lv.get('why') != 'ok'
                or (lv.get('best') or {}).get('far', True)):
            return None                 # local passes only right after a full-course pass that passed near the prior
        return (float(self.prior[0]), float(self.prior[1]), self.prior_rad + float(self.c['win_extra']))

    def still(self, t, ranges, v):
        '''car standing: |odom v| < still_v and the scan unchanged against the scan where the standing began (share of
        beams moved more than still_d + 1 % below still_frac; checked on every scan) -> seconds standing so far (0 = moving)'''
        c = self.c
        r = np.asarray(ranges, float)[::4]
        if self.ref is None or len(self.ref) != len(r):
            self.ref, self.ref_t = r, t
            return 0.0
        q = np.isfinite(r) & np.isfinite(self.ref) & (r < 8) & (self.ref < 8)
        moved = float((np.abs(r - self.ref)[q] > c['still_d'] + 0.01 * r[q]).mean()) if q.sum() > 50 else 1.0
        if abs(float(v)) >= c['still_v'] or moved >= c['still_frac']:
            self.still_since = None
            self.ok_hist = []
            self.ref, self.ref_t = r, t
            return 0.0
        if self.still_since is None:
            self.still_since = self.ref_t
        return t - self.still_since

    def due(self, t):
        return self.still_since is not None and t - self.last_search >= self.c['every']

    def open_share(self, ranges):
        r = np.asarray(ranges, float)
        q = np.isfinite(r) & (r > 0.05)
        return float((r[q] > self.c['open_m']).mean()) if q.sum() > 50 else 0.0

    def verdict(self, hyps, open_share=1.0, local=False):
        '''one search -> (pose or None, why); local: the hypotheses come from the window around the prior only'''
        c = self.c
        if open_share < c['open_min']:
            return None, f'closed scan ({open_share:.2f} beyond {c["open_m"]:.1f} m)'
        if not hyps:
            return None, 'no place fits'
        b = hyps[0]
        d, dh = self.gs.course_error(b['pose'])
        ld = self.gs.lead(hyps)
        far = self.prior is None or float(np.hypot(*(b['pose'][:2] - self.prior))) > self.prior_rad
        if self.prior is not None and not far:
            near = [h for h in hyps[1:] if float(np.hypot(*(h['pose'][:2] - self.prior))) <= self.prior_rad]
            away = [h for h in hyps[1:] if float(np.hypot(*(h['pose'][:2] - self.prior))) > self.prior_rad]
            l_near, l_away = self.gs.lead([b] + near), self.gs.lead([b] + away)
            ld = l_near if l_away >= c['lead_away'] else min(l_near, l_away)
        b['lead'], b['cl_d'], b['head'], b['far'] = ld, d, dh, far
        if far and local:
            return None, 'local pass: best place far from the crash place'
        if far and ld < c['lead_far']:
            return None, f'far from the crash place, lead {ld:.2f}'
        if far and open_share < c['open_far']:
            return None, f'far from the crash place, closed scan ({open_share:.2f} beyond {c["open_m"]:.1f} m)'
        for bad, why in ((b['share'] < c['share_min'], f"share {b['share']:.2f}"), (b['through'] > c['through_max'], f"through {b['through']:.2f}"),
                         (b['err'] > c['err_max'], f"err {b['err']:.2f}"), (b['res'] > c['res_max'], f"res {b['res'] * 100:.1f} cm"),
                         (ld < c['lead_min'], f"lead {ld:.2f}"), (d > c['corridor'], f"off the corridor {d:.2f} m"),
                         (abs(dh) > c['head_max'], f"heading {np.degrees(dh):.0f} deg")):
            if bad:
                return None, why
        return b['pose'], 'ok'

    def add(self, t, hyps, t_scan=None, open_share=1.0, local=False, ms=None):
        '''a finished search (scan time t_scan; local: a window pass) -> accepted pose or None'''
        c = self.c
        self.last_search = t
        self.n_search += 1
        kind = 'local' if local else 'global'
        if ms is not None:
            self.ms[kind] = ms if kind not in self.ms else 0.7 * self.ms[kind] + 0.3 * ms
        ts = t if t_scan is None else t_scan
        p, why = self.verdict(hyps, open_share, local=local)
        self.last = dict(t=ts, why=why, best=hyps[0] if hyps else None, kind=kind)
        if p is None or self.still_since is None or ts < self.still_since:
            self.ok_hist = []
            return None
        if self.ok_hist:
            q = self.ok_hist[-1][1]
            if np.hypot(p[0] - q[0], p[1] - q[1]) > c['agree_xy'] or abs(wrap(p[2] - q[2])) > c['agree_yaw']:
                self.ok_hist = []
        far = bool(hyps[0].get('far', True))
        self.ok_hist.append((ts, np.asarray(p, float), kind, far))
        h = self.ok_hist
        if not far and not any(e[3] for e in h):
            if (len(h) >= c['n_near'] and any(e[2] == 'global' for e in h) and ts - h[0][0] >= c['t_near']
                    and t - self.still_since >= c['still_near']):
                self.last['tier'] = 'near'
                return h[-1][1]
            return None
        g = [e for e in h if e[2] == 'global']
        if len(g) >= c['n_ok'] and g[-1][0] - g[0][0] >= c['t_ok'] and ts - self.still_since >= c['still_s']:
            self.last['tier'] = 'far'
            return h[-1][1]
        return None
        if self.ok_hist:
            q = self.ok_hist[-1][1]
            if np.hypot(p[0] - q[0], p[1] - q[1]) > c['agree_xy'] or abs(wrap(p[2] - q[2])) > c['agree_yaw']:
                self.ok_hist = []
        self.ok_hist.append((ts, np.asarray(p, float)))
        if len(self.ok_hist) >= c['n_ok'] and ts - self.ok_hist[0][0] >= c['t_ok'] and ts - self.still_since >= c['still_s']:
            return self.ok_hist[-1][1]
        return None
