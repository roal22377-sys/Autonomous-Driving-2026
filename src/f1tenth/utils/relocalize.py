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
import time

import numpy as np

from utils.localizer import icp, transform, wrap


class GlobalSearch:
    CFG = dict(grid_xy=0.15, half_width=1.6, grid_yaw=np.radians(6), yaw_max=np.radians(75), n_beams=54, clip=0.6,
               top=24, sep_xy=0.35, sep_yaw=0.45, near=0.12, through_m=0.35, span=0.035, span_tol=0.15, k_through=1.5,
               k_err=2.0, alt_xy=0.8, alt_yaw=0.6, front_deg=30.0, front_max=25.0, front_n=12, k_front=0.5,
               win_yaw_max=0.0, win_top=0, win_iters=0)
    # (12/17 h2h-verify, car 0139 run 56 restart 2: put down 45-55 deg turned -> 'nothing in the crash-place window' for 6 s; the car's
    #   window pass took 0.8-1.6 s (PC 0.05-0.1 s): only 4-8 passes per hold) WINDOW PASSES (the crash-place search):
    #   win_yaw_max [rad] > yaw_max: headings up to this far from the driving direction (a turned put-down); win_top > 0: ICP seeds
    #   (the 24 ICP refinements are most of a pass); win_iters > 0: ICP iterations per seed. 0 = as the full pass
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
        seg = np.hypot(*(np.roll(cl, -1, 0) - cl).T)
        self.cl_s, self.cl_L = np.concatenate([[0.0], np.cumsum(seg)[:-1]]), float(seg.sum())   # (12/16 21:10) progress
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
        self.grid_xy, self.grid_h = xy, self.cl_h[j]       # (12/17) for the window passes' own heading range (win_yaw_max)

    def coarse(self, r, a, grid=None, stop=None):
        '''mean clipped range error of every grid pose [m] (None: too few returns, or stop() became true between chunks)'''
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
            if stop is not None and k > 0 and stop():
                return None                  # (12/16 23:20) the car restarts: free the CPU now, not after the whole grid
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

    def search(self, ranges, angles, window=None, stop=None):
        '''-> list of dict(pose, score, share, through, err, res, n) best first (distinct places), [] if nothing fits.
        window (x, y, radius): only the grid places within radius of (x, y) (the fast local pass of the race restart).
        stop: callable, True = give up (checked between the ICP seeds; the car restarted meanwhile: free the CPU)'''
        c, L = self.c, self.loc
        r, a = np.asarray(ranges, float), np.asarray(angles, float)
        grid = self.grid
        top, iters = c['top'], 10
        if window is not None and len(window) > 4 and window[3] == 'pt':
            # (12/17 restart) PRIOR pass: places within window[2] of (window[0], window[1]) (the crash place), headings within
            # +-window[4] of the race direction there (counter-clockwise only: a reversed heading is never in the grid)
            m_ = np.hypot(self.grid_xy[:, 0] - window[0], self.grid_xy[:, 1] - window[1]) < window[2]
            for q in (window[5] if len(window) > 5 and window[5] else []):     # (12/17 grid prior) more circles
                m_ |= np.hypot(self.grid_xy[:, 0] - q[0], self.grid_xy[:, 1] - q[1]) < q[2]
            o = np.arange(-float(window[4]), float(window[4]) + 1e-6, c['grid_yaw'])
            xy_, h_ = self.grid_xy[m_], self.grid_h[m_]
            grid = np.column_stack([np.repeat(xy_, len(o), 0), wrap(np.repeat(h_, len(o)) + np.tile(o, len(xy_)))])
            if len(grid) < 20:
                return []
            top = int(c.get('win_top') or 0) or top
            iters = int(c.get('win_iters') or 0) or iters
        elif window is not None and len(window) > 3 and window[3] == 'rev':
            # (12/17) put down BACKWARDS? the window places, headings 180 +- (180 - crash-tier heading range) from the driving direction
            m_ = np.hypot(self.grid_xy[:, 0] - window[0], self.grid_xy[:, 1] - window[1]) < window[2]
            half = max(np.pi - max(float(c.get('win_yaw_max') or 0.0), c['yaw_max']), np.radians(30))
            o = np.arange(-half, half + 1e-6, c['grid_yaw'])
            xy_, h_ = self.grid_xy[m_], self.grid_h[m_] + np.pi
            grid = np.column_stack([np.repeat(xy_, len(o), 0), wrap(np.repeat(h_, len(o)) + np.tile(o, len(xy_)))])
            if len(grid) < 50:
                return []
            top = int(c.get('win_top') or 0) or top
            iters = int(c.get('win_iters') or 0) or iters
        elif window is not None:
            if float(c.get('win_yaw_max') or 0.0) > c['yaw_max']:
                m_ = np.hypot(self.grid_xy[:, 0] - window[0], self.grid_xy[:, 1] - window[1]) < window[2]
                o = np.arange(-float(c['win_yaw_max']), float(c['win_yaw_max']) + 1e-6, c['grid_yaw'])
                xy_, h_ = self.grid_xy[m_], self.grid_h[m_]
                grid = np.column_stack([np.repeat(xy_, len(o), 0), wrap(np.repeat(h_, len(o)) + np.tile(o, len(xy_)))])
            else:
                grid = grid[np.hypot(grid[:, 0] - window[0], grid[:, 1] - window[1]) < window[2]]
            if len(grid) < 50:
                return []
            top = int(c.get('win_top') or 0) or top
            iters = int(c.get('win_iters') or 0) or iters
        e = self.coarse(r, a, grid, stop=stop)
        if e is None or (stop is not None and stop()):
            return []
        src, rs, as_ = self.prep(r, a)
        if len(src) < 50:
            return []
        n0 = min(1500, len(e) - 1)
        if n0 < 1:
            return []
        order = np.argpartition(e, n0)[:n0]
        P = grid[order[np.argsort(e[order])]]
        cand, alive = [], np.ones(len(P), bool)
        while alive.any() and len(cand) < top:
            k = int(np.argmax(alive))
            cand.append(P[k])
            alive &= ~((np.hypot(P[:, 0] - P[k, 0], P[:, 1] - P[k, 1]) < c['sep_xy']) & (np.abs(wrap(P[:, 2] - P[k, 2])) < c['sep_yaw']))
        out = []
        for p0 in cand:
            if stop is not None and stop():
                return []
            p, res, n, _ = icp(src, L.pts, L.nn, L.n, L.ok, p0, iters=iters, d_max=(0.6, 0.4, 0.25, 0.15))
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

    def course_s(self, xy):
        '''progress along the centerline [m] of the nearest centerline point'''
        return float(self.cl_s[int(self.cl_tree.query(np.asarray(xy[:2], float))[1])])

    def course_xy(self, s):
        '''centerline point at progress s (wrapped)'''
        return self.cl[int(np.searchsorted(self.cl_s, float(s) % self.cl_L, side='right') - 1)]

    def course_error(self, pose):
        '''(distance to the centerline [m], heading off the driving direction [rad])'''
        d, j = self.cl_tree.query(np.asarray(pose[:2], float))
        return float(d), float(wrap(pose[2] - self.cl_h[int(j)]))


class Relocator:
    '''acceptance of GlobalSearch results while the car stands (see the module doc). ROS-free: agent_node and the replay /
    offline tools use the same code.'''
    CFG = dict(still_s=1.5, still_v=0.05, still_d=0.05, still_frac=0.12, still_big=0.35, still_wheel=0.5, still_near_m=0.5, still_mxy=0.06, still_myaw=np.radians(2.5), still_win=0.5,
               still_icp_every=0.1, every=0.05, n_ok=3, t_ok=1.0, agree_xy=0.15,
               agree_yaw=0.12, share_min=0.8, through_max=0.08, err_max=0.10, res_max=0.025, lead_min=0.15,
               head_max=np.radians(60), corridor=1.3, open_m=1.0, open_min=0.2, open_far=0.5, prior_r=4.0, lead_far=0.3, lead_away=0.05,
               still_near=0.7, n_near=2, t_near=0.1, local=False, win_extra=1.0,
               crash=1.0, crash_r=1.5, crash_grow=0.5, crash_rmax=3.0, crash_share=0.85, crash_through=0.05,
               crash_err=0.07, crash_res=0.025, crash_lead=0.0, crash_behind=9.0, crash_override=0.25, crash_n=2,
               crash_still=0.8, crash_win=1.0, crash_full=0.0, crash_timeout=2.5, relax_s=8.0, relax_lead=0.10,
               give_s=15.0, give_lead=0.05, crash_back=3.5, crash_fwd=0.5, crash_travel=2.5, crash_head=np.radians(45),
               crash_dmax=4.5, crash_lead_in=0.10, crash_fast=1.0, crash_fast_share=0.95, crash_fast_through=0.03,
               crash_fast_err=0.05, last_s=30.0, last_share=0.7, last_through=0.15, last_rej_xy=1.0,
               last_rej_yaw=0.5, crash_relax_s=0.0, crash_relax_share=0.75, crash_relax_through=0.10, crash_relax_err=0.15,
               crash_relax_res=0.04, crash_loose_s=0.0, last_window=False, win_per_full=2, win_rev=0, crash_loose_behind=9.0,
               pt=0, pt_r=1.0, pt_rmax=2.0, pt_head=np.radians(45), pt_head_max=np.radians(75), pt_grow_s=2.0, pt_still=0.5,
               pt_n=2, pt_share=0.75, pt_through=0.10, pt_err=0.15, pt_res=0.04, pt_lead=0.05, pt_fast_share=0.93,
               pt_fast_through=0.04, pt_fast_err=0.06, pt_corr=1.0, pt_full_s=6.0, pt_per_full=3, pt_weak_s=0.0,
               pt_weak_share=0.6, pt_weak_through=0.2, pt_edge=0.15, pt_score=0.3, pt_rev_s=0.0, pt_rev_m=0.15)
    # (12/17 14:00) pt_rev_s > 0 (0 = off): standing >= pt_rev_s without an accept, ONE pass of the prior window with REVERSED headings.
    #   An excellent fit there (pt_fast_* limits), pt_rev_m better than the best race-direction place of this standing = the car stands
    #   backwards: no tier accepts until it is moved (sim: put down at 180 deg, the prior / weak tier started it on a wrong pose, 3 of 3)
    # pt_score: the prior tier also needs this search score (share - 1.5 through - 2 err - front term): on the long straight a
    #   place slid 1-3 m along it fits share 0.75-0.77 / err 0.09 but scores 0.05-0.2 (the true place 0.3-1.0 on the car logs)
    # pt_edge (car 0403 HOLD 2, lost hold: the anchors 2.1 m behind the true place, the best place of the pass was pulled to the
    #   window rim, 0.45 m off): a best place within pt_edge of the window rim is not taken and the window grows at once
    # (12/17 restart, user: 'or start driving and localize on the move') WEAK PRIOR START (pt_weak_s > 0; 0 = off): standing
    #   >= pt_weak_s without an accept, the best place of a prior pass (crash place, race direction) is taken on a minimal fit
    #   (share >= pt_weak_share, through <= pt_weak_through), tier 'prior weak'. The node starts it like a last-resort start
    #   (slow cap race_weak_cap, the particle filter tracks and corrects it while driving, aborted -> hold when the scan stops
    #   fitting or the pose is lost; that place is then excluded). Only after the car was carried (the node sets .carried = False
    #   at a hold, True once the scan changed: replay 0358 HOLD 4, nose-in at the loop wall before anyone came, a weak start
    #   took a place 2.7 m / 68 deg off)
    # (12/17 restart, user: 'look right around where it crashed; the race is counter-clockwise only') PRIOR TIER (pt=1; 0 = off):
    #   our own team member picks the car up where it hit, turns it by hand and puts it down there. While standing < pt_full_s
    #   EVERY search is a small prior pass: places within pt_r m of the crash place (anchors), headings within pt_head of the
    #   race direction at that place (never reversed); after pt_grow_s s standing pt_rmax / pt_head_max. The best place of
    #   the pass is taken on a loose fit (pt_share / pt_through / pt_err / pt_res: map walls moved by crashes, hands and legs
    #   around the car), on the corridor (pt_corr m), with a lead of pt_lead over another distinct place of the pass, when
    #   pt_n passes in a row agree (agree_xy / agree_yaw) or one pass fits excellently (pt_fast_*), standing >= pt_still s.
    #   No full-course pass and no tier timer before pt_full_s (car: a full pass ~1.1 s, the crash-window pass ~0.8 s; a prior
    #   pass is a small fraction). From pt_full_s on, the old tiers run as before (pt_per_full prior passes per old pass).
    # (12/17 v17b, sim racecrash 'anywhere' a_rc2 run 2: put down 8.4 m from the crash place, the loose tier took a crash-window
    #   look-alike 10.9 m / 179 deg wrong) crash_loose_behind < 9: the loose fit is taken only in a FULL-course pass and only when no
    #   place elsewhere scores more than this above it (window passes keep the relaxed fit)
    # (12/17) win_rev > 0: while the crash tier finds nothing in its window (heading), every win_rev-th window pass searches the window
    #   with REVERSED headings; a good fit there = the car stands backwards (self.backwards = time): never accepted, only reported
    # (12/17 h2h-verify, car 0139) win_per_full: crash-place window passes per full-course pass (2 = old). crash_head also limits the
    #   crash tier's own heading fit check (was head_max 60 deg there): a turned put-down (marshals) within crash_head is taken
    # (12/17 h2h-verify) LOOSE CRASH TIER: standing >= crash_loose_s [s] (0 = off) the best crash-window hypothesis (directional
    #   window, heading within crash_head, on the corridor) is taken with only the last-resort fit (share >= last_share,
    #   through <= last_through), no err / res limits, no in-window lead test (a look-alike inside the window is <= 3.5 m back
    #   along the line: harmless for the preview, the PF corrects it while driving). last_window: the LAST RESORT takes the best
    #   crash-window hypothesis passing its fit before any full-course place (12/17: it took a place 15.8 m / 79 deg away).
    # (12/17 h2h-verify, suite v0200 racecrash run 3) RELAXED CRASH TIER: standing >= crash_relax_s [s] (0 = off) the crash-place
    #   hypothesis is taken with looser fit limits (crash_relax_share / _through / _err / _res; window, heading, corridor and the
    #   in-window lead unchanged). Put down 16 cm from the loop's outer wall, the true place was the best crash-window hypothesis
    #   in every pass but failed err 0.11-0.12 (limit 0.07) / through 0.06 (0.05) for 30 s -> last resort took a look-alike
    #   15.8 m / 79 deg away and the start gate then held the car another 15 s (52 s lost).
    # (12/16 21:20, lead / user rule: every hold ends by itself) LAST RESORT: standing >= last_s without an accept -> the best
    #   full-course place with the heading along the course, on the corridor, share >= last_share, through <= last_through and
    #   not near a place rejected before (self.rejected, last_rej_xy m / last_rej_yaw rad) is taken (a coin flip where the
    #   course repeats); agent_node starts it slowly and aborts it when the scan stops fitting (race_lr_*). 0 = off.
    # (12/16 22:00, lead: put-down -> go ~1 s on the car, one window pass ~0.6 s there) crash_fast: ONE crash-window pass whose
    #   place fits excellently (share >= crash_fast_share, through <= crash_fast_through, err <= crash_fast_err, the in-window
    #   lead and every other crash-tier check passed) after crash_still s standing is taken at once  (12/16 22:20 lead: default 0.4 -> 0.8 s so the marshal's hands are off the car before the start; put-down -> go ~1.0 s on the car)
    # (12/16 21:15, Codex r184 counterexample: crash prior s 34.7, car put 3 m BACK at s 31.7 -> the loop look-alike at s 36.26
    #   lies 1.41 m from the prior and fits as well: a circular radius took it in 15/20 noisy scans, 3.9 m / 91 deg wrong)
    #   DIRECTIONAL window: a crash-place hypothesis must lie at -crash_back <= ds <= crash_fwd + min(lost travel, crash_travel)
    #   of race-line progress from an anchor (and within crash_dmax m of it), heading within crash_head of the course
    #   direction; the lead test (crash_lead_in) only against distinct places INSIDE that window (not the whole course).
    # (12/16 20:55, lead: the race hold must end by itself) standing >= give_s: the full-course tiers need only give_lead (the
    #   same best place in n_ok agreeing full passes, fit limits unchanged; a scan that closes < open_min still holds). This
    #   takes a look-alike half of the time where the course repeats (loop / straight); the restart is gentle. 0 = off.
    # (12/16 20:45, P27 user: any hold must end by itself) standing >= relax_s without an accept: the full-course tiers need only
    #   relax_lead (instead of lead_min / lead_far; agreement / fit limits unchanged). Lead's sim racecrash seed 71 'anywhere':
    #   lead 0.14-0.17 far from the crash place for 40 s. The race restart is gentle (agent_node race_restart_cap).
    # (12/16 20:40, user decision f82749ac P26) after a re-placement just take the crash-place pose and go: no lead test near the
    #   crash place (crash_lead 0, crash_behind off, no full-course pass needed: crash_full 0), crash_n agreeing window passes,
    #   or after crash_timeout s standing the best crash-place hypothesis of one pass that passes the fit checks. Gentle start:
    #   agent_node race_restart_cap. (Wrong-pose risk accepted: a car put down on the loop's rotational look-alike of the crash
    #   place, ~3 m away / 85 deg turned, is taken for the crash place.)
    # (12/16 21:00, run 2002 P26) CRASH-PLACE TIER (crash=1; 0 = off): the marshals put the car back where it crashed. Run 2002
    #   hold 1 (left loop, s 36): the true pose was the 2nd hypothesis 0.29 m from the last valid pose; the 1st was the loop's
    #   rotational look-alike 3.0 m away / 85 deg turned, 0.03 better -> both inside prior_r (4 m) -> 'lead 0.02-0.06' for 30 s.
    #   Here: the best hypothesis within crash_rad of an anchor (the last valid pose; + the last odometry-consistent pose
    #   dead-reckoned to it when they disagree) is accepted on its OWN fit (share >= crash_share, through <= crash_through,
    #   err <= crash_err, res <= crash_res, on the corridor, heading within head_max), with a lead of crash_lead only over
    #   other places within crash_rad, and at most crash_behind below the best hypothesis of a full-course pass (a car put
    #   down elsewhere fits much better there). crash_n agreeing passes, at least one full-course, standing >= crash_still.
    #   crash_rad = min(crash_r + crash_grow x metres driven since the last valid pose, crash_rmax).
    #   The searches alternate: a window pass (crash_rad + crash_win around the anchors; ~1/3 of a full pass) and a full pass.
    #   A window pass feeds only this tier. An accept of the older tiers away from the crash place is refused while a
    #   crash-place hypothesis passes its fit checks, unless it is crash_override better (the 2002 look-alike was the best).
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
        self.grid = None                # (12/17) grid prior: list of (x, y) start spots (prior passes search around them)
        self.c = dict(self.CFG, **{k: v for k, v in cfg.items() if k in self.CFG})
        self.reset()

    def reset(self, prior=None, prior_extra=0.0, anchors=None):
        '''prior: last trusted (x, y) before the hold; prior_extra [m]: distance driven since then (wheel odometry, the
        localization was lost before the crash) -> the "near the crash place" radius is prior_r + prior_extra.
        anchors: crash-place points for the crash tier (default: [prior])'''
        self.prior = None if prior is None else np.asarray(prior, float)[:2]
        self.prior_rad = float(self.c['prior_r']) + max(float(prior_extra), 0.0)
        if anchors is None:
            anchors = [] if self.prior is None else [self.prior]
        self.anchors = [np.asarray(q, float)[:2] for q in anchors if q is not None]
        self.crash_rad = min(float(self.c['crash_r']) + float(self.c['crash_grow']) * max(float(prior_extra), 0.0),
                             float(self.c['crash_rmax']))
        self.crash_extra = min(max(float(prior_extra), 0.0), float(self.c['crash_travel']))
        self.anchor_s = [self.gs.course_s(a) for a in self.anchors] if getattr(self.gs, 'cl_s', None) is not None else []
        self.crash_hist = []            # (t, pose, kind) of consecutive passing crash-tier passes
        self.pt_hist, self.pt_last, self.pt_k, self.pending_pt = [], None, 0, False   # (12/17) prior tier
        self.pt_wide, self.pt_best = False, None
        self.backwards, self.pending_rev, self.n_rev = None, False, 0
        self.pt_rev_t, self.pending_ptrev, self.pt_fwd, self.pt_fwd_t = None, False, -9.0, None   # (pt_rev_s)
        self.crash_last = None          # the last crash-tier verdict (for the log)
        self.ok_hist = []               # (t, pose) of consecutive passing searches
        self.still_since, self.ref, self.ref_t = None, None, None
        self.last_search = -1e9
        self.last = None                # the last search's verdict (dict) for the log
        self.n_search = 0
        self.ms = {}                    # kind -> mean search time [ms] (for the log)

    def crash_window(self):
        '''(x, y, radius) covering crash_rad + crash_win around every anchor, None without anchors / tier off'''
        if not self.c['crash'] or not self.anchors:
            return None
        if self.anchor_s:               # (21:15) directional: centred on the middle of the progress window
            c = self.c
            lo, hi = -float(c['crash_back']), float(c['crash_fwd']) + self.crash_extra
            P = np.array([self.gs.course_xy(sa + 0.5 * (lo + hi)) for sa in self.anchor_s])
            m = P.mean(0)
            r = float(np.max(np.hypot(P[:, 0] - m[0], P[:, 1] - m[1]))) + 0.5 * (hi - lo) + float(c['crash_win'])
            return (float(m[0]), float(m[1]), r)
        A = np.array(self.anchors)
        m = A.mean(0)
        r = float(np.max(np.hypot(A[:, 0] - m[0], A[:, 1] - m[1]))) + self.crash_rad + float(self.c['crash_win'])
        return (float(m[0]), float(m[1]), r)

    def in_crash_window(self, h):
        '''(21:15) hypothesis inside the directional crash-place window of some anchor'''
        c = self.c
        if not self.anchor_s:
            A = np.array(self.anchors)
            return float(np.min(np.hypot(A[:, 0] - h['pose'][0], A[:, 1] - h['pose'][1]))) <= self.crash_rad
        sh = self.gs.course_s(h['pose'])
        L = self.gs.cl_L
        for a, sa in zip(self.anchors, self.anchor_s):
            ds = (sh - sa + 0.5 * L) % L - 0.5 * L
            if (-float(c['crash_back']) <= ds <= float(c['crash_fwd']) + self.crash_extra
                    and float(np.hypot(*(np.asarray(h['pose'][:2]) - a))) <= float(c['crash_dmax'])):
                return True
        return False

    def pt_window(self, standing_s=0.0):
        '''(12/17) the prior pass: (x, y, radius, 'pt', heading half-width) around the crash place, None without anchors / off'''
        c = self.c
        if not c['pt'] or not self.anchors:
            return None
        if getattr(self, 'grid', None):
            # (12/17 grid prior) the start spots: one circle each (pt_r, pt_rmax later), headings as the prior tier
            late = standing_s >= float(c['pt_grow_s']) or getattr(self, 'pt_wide', False)
            r = float(c['pt_rmax'] if late else c['pt_r'])
            G = [(float(q[0]), float(q[1]), r) for q in self.grid]
            return (G[0][0], G[0][1], r, 'pt', float(c['pt_head_max'] if late else c['pt_head']), G[1:])
        A = np.array(self.anchors)
        m = A.mean(0)
        late = standing_s >= float(c['pt_grow_s']) or getattr(self, 'pt_wide', False)
        r = float(c['pt_rmax'] if late else c['pt_r'])
        r += float(np.max(np.hypot(A[:, 0] - m[0], A[:, 1] - m[1]))) + 0.5 * self.crash_extra
        return (float(m[0]), float(m[1]), r, 'pt', float(c['pt_head_max'] if late else c['pt_head']))

    def standing_for(self):
        lv_t = time.monotonic() if getattr(self, 'clock', None) is None else self.clock()
        return 0.0 if self.still_since is None else max(lv_t - self.still_since, 0.0)

    def next_window(self):
        '''the next search: None = the whole course, (x, y, radius) = local pass around the prior'''
        if self.c['pt'] and self.anchors:
            st = self.standing_for()
            pw = self.pt_window(st)
            if (self.c['pt_rev_s'] > 0 and self.still_since is not None and st >= float(self.c['pt_rev_s'])
                    and self.pt_rev_t != self.still_since and not getattr(self, 'grid', None)):
                self.pt_rev_t, self.pending_ptrev = self.still_since, True
                return (pw[0], pw[1], float(self.c['pt_rmax']) + 0.5 * self.crash_extra, 'rev')
            self.pt_k = getattr(self, 'pt_k', 0) + 1
            if st < float(self.c['pt_full_s']) or self.pt_k % (int(self.c['pt_per_full']) + 1) != 0:
                self.pending_pt = True
                return pw
            self.pending_pt = False
        cw = self.crash_window()
        if cw is not None and not self.c['local']:
            lv = self.last or {}
            # (12/16 21:00) crash tier: two window passes (fast, ~1/3 of a full pass), then a full one (the other tiers), ...
            # ... after relax_s standing (the crash place did not fit so far) one window pass per three full ones
            k = getattr(self, 'n_win', 0)
            late = (self.still_since is not None and lv.get('t') is not None and self.c['relax_s'] > 0
                    and lv['t'] - self.still_since >= self.c['relax_s'])
            if late:
                self.n_late = getattr(self, 'n_late', 0) + 1
                return cw if self.n_late % 4 == 0 else None
            if not lv or lv.get('kind') == 'global' or lv.get('t', -1e9) < (self.still_since or 1e9):
                k = 0
            if k < int(self.c.get('win_per_full', 2)):
                self.n_win = k + 1
                wr = int(self.c.get('win_rev') or 0)
                if wr > 0 and str(getattr(self, 'crash_last', '') or '').startswith('nothing in the crash-place window'):
                    self.n_rev = getattr(self, 'n_rev', 0) + 1
                    if self.n_rev % wr == 0:
                        self.pending_rev = True
                        return cw + ('rev',)
                return cw
            self.n_win = 0
            return None
        lv = self.last or {}
        if (not self.c['local'] or self.prior is None or lv.get('kind') != 'global' or lv.get('why') != 'ok'
                or (lv.get('best') or {}).get('far', True)):
            return None                 # local passes only right after a full-course pass that passed near the prior
        return (float(self.prior[0]), float(self.prior[1]), self.prior_rad + float(self.c['win_extra']))

    def still(self, t, ranges, v, angles=None):
        '''car standing: |odom v| < still_v and the scan unchanged against the scan where the standing began (share of
        beams moved more than still_d + 1 % below still_frac; checked on every scan) -> seconds standing so far (0 = moving).
        (12/16 22:00) with angles: a larger change is measured by scan-to-scan ICP (motion_of) -- the car stands while the
        motion since the standing began stays within still_mxy m / still_myaw rad: people / legs / hands around the car or a
        nudge when letting go do not end it (2130 HOLD 2/3: standing restarted 1.6-2 s after the put-down, odometry 0 all
        along), carrying does (also a slow carry: the motion adds up). Not standing yet: the wheels stood still_wheel s and
        the scan moved < still_mxy / still_myaw over the last still_win s.'''
        c = self.c
        r = np.asarray(ranges, float)[::4]
        a = None if angles is None else np.asarray(angles, float)[::4]
        if self.ref is None or len(self.ref) != len(r):
            self.ref, self.ref_t, self.hist, self.ref0 = r, t, [], None
            return 0.0
        q = np.isfinite(r) & np.isfinite(self.ref) & (r < 8) & (self.ref < 8)
        moved = float((np.abs(r - self.ref)[q] > c['still_d'] + 0.01 * r[q]).mean()) if q.sum() > 50 else 1.0
        self.moved_last = moved
        if abs(float(v)) >= c['still_v']:
            self.v0_since = None
        elif getattr(self, 'v0_since', None) is None:
            self.v0_since = t
        hist = getattr(self, 'hist', [])
        hist.append((t, r))
        while len(hist) > 2 and t - hist[1][0] >= c['still_win']:
            hist.pop(0)
        self.hist = hist

        def reset():
            self.still_since = None
            self.ok_hist = []
            self.ref, self.ref_t, self.ref0 = r, t, None
            return 0.0
        if abs(float(v)) >= c['still_v']:
            return reset()
        if self.still_since is not None:
            if moved < c['still_frac']:
                return t - self.still_since
            if a is None or getattr(self, 'ref0', None) is None:
                return reset()
            if t - getattr(self, 'm_t', -1e9) < c['still_icp_every']:
                return t - self.still_since          # (the ICP at most every still_icp_every s)
            self.m_t = t
            m = self.motion_of(self.ref0, r, a)      # against the scan where the standing began: no drift adds up
            if m is None or m[0] > c['still_mxy'] or m[1] > c['still_myaw']:
                self.moved_last = 1.0
                return reset()
            self.ref = r                            # nudged / people around: standing goes on
            self.n_nudge = getattr(self, 'n_nudge', 0) + 1
            return t - self.still_since
        if moved < c['still_frac']:
            self.still_since, self.ref0 = self.ref_t, self.ref
            return t - self.still_since
        wheel_still = self.v0_since is not None and t - self.v0_since >= c['still_wheel']
        if a is not None and wheel_still and t - hist[0][0] >= 0.8 * c['still_win'] \
                and t - getattr(self, 'm_t', -1e9) >= c['still_icp_every']:
            self.m_t = t
            m = self.motion_of(hist[0][1], r, a)
            if m is not None and m[0] <= c['still_mxy'] and m[1] <= c['still_myaw']:
                self.ref, self.ref0 = r, r
                self.still_since = t
                return 0.0
        self.ref, self.ref_t = r, t
        return 0.0

    def motion_of(self, r0, r1, a):
        '''(12/16 22:00) rigid motion between two scans (every 4th beam, ranges, angles) by point-to-point ICP on the beams
        beyond still_near_m -> (|translation| m, |rotation| rad) or None (too few points / no convergence)'''
        from scipy.spatial import cKDTree
        c = self.c
        q0 = np.isfinite(r0) & (r0 > c['still_near_m']) & (r0 < 8)
        q1 = np.isfinite(r1) & (r1 > c['still_near_m']) & (r1 < 8)
        if q0.sum() < 40 or q1.sum() < 40:
            return None
        P0 = np.column_stack([r0[q0] * np.cos(a[q0]), r0[q0] * np.sin(a[q0])])
        P1 = np.column_stack([r1[q1] * np.cos(a[q1]), r1[q1] * np.sin(a[q1])])
        tree = cKDTree(P0)
        R, T = np.eye(2), np.zeros(2)
        for d_max in (0.5, 0.3, 0.2, 0.15, 0.1, 0.1):
            Q = P1 @ R.T + T
            d, j = tree.query(Q)
            k = d < d_max
            if k.sum() < 30:
                return None
            A, B = Q[k], P0[j[k]]
            ma, mb = A.mean(0), B.mean(0)
            U, _, Vt = np.linalg.svd((A - ma).T @ (B - mb))
            Rk = (U @ Vt).T
            if np.linalg.det(Rk) < 0:
                return None
            R, T = Rk @ R, Rk @ T + mb - Rk @ ma
        if float(np.mean(k)) < 0.5:
            return None
        return float(np.hypot(*T)), float(abs(np.arctan2(R[1, 0], R[0, 0])))

    def due(self, t):
        return self.still_since is not None and t - self.last_search >= self.c['every']

    def open_share(self, ranges):
        r = np.asarray(ranges, float)
        q = np.isfinite(r) & (r > 0.05)
        return float((r[q] > self.c['open_m']).mean()) if q.sum() > 50 else 0.0

    def verdict(self, hyps, open_share=1.0, local=False, relaxed=False):
        '''one search -> (pose or None, why); local: the hypotheses come from the window around the prior only'''
        c = self.c
        if relaxed:                     # (12/16 20:45) long standing: lower lead limits (see relax_s / give_s)
            lr = c['give_lead'] if relaxed == 'give' else c['relax_lead']
            c = dict(c, lead_min=min(c['lead_min'], lr), lead_far=min(c['lead_far'], lr), lead_away=min(c['lead_away'], lr),
                     open_far=min(c['open_far'], c['open_min']))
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

    def crash_verdict(self, hyps, open_share=1.0, full=True, relaxed=False):
        '''crash-place tier (see CFG) -> (hypothesis or None, why, fits): fits = a crash-place hypothesis passed the fit checks.
        relaxed (12/17): the crash_relax_* fit limits (standing >= crash_relax_s)'''
        c = self.c
        if relaxed == 'loose':
            c = dict(c, crash_share=min(c['crash_share'], c['last_share']), crash_through=max(c['crash_through'], c['last_through']),
                     crash_err=9.0, crash_res=9.0, crash_lead=0.0, crash_lead_in=0.0,
                     crash_behind=min(c['crash_behind'], c.get('crash_loose_behind', 9.0)))
        elif relaxed:
            c = dict(c, crash_share=min(c['crash_share'], c['crash_relax_share']), crash_through=max(c['crash_through'], c['crash_relax_through']),
                     crash_err=max(c['crash_err'], c['crash_relax_err']), crash_res=max(c['crash_res'], c['crash_relax_res']))
        if not c['crash'] or not self.anchors:
            return None, 'off', False
        if open_share < c['open_min']:
            return None, f'closed scan ({open_share:.2f} beyond {c["open_m"]:.1f} m)', False
        A = np.array(self.anchors)

        def dist(h):
            return float(np.min(np.hypot(A[:, 0] - h['pose'][0], A[:, 1] - h['pose'][1])))
        near = [h for h in hyps if self.in_crash_window(h)
                and abs(self.gs.course_error(h['pose'])[1]) <= float(c['crash_head'])]
        if not near:
            return None, f"nothing in the crash-place window (-3.5 .. +0.5 m progress, heading {np.degrees(float(c['crash_head'])):.0f} deg)", False
        b = max(near, key=lambda h: h['score'])
        d, dh = self.gs.course_error(b['pose'])
        for bad, why in ((b['share'] < c['crash_share'], f"share {b['share']:.2f}"),
                         (b['through'] > c['crash_through'], f"through {b['through']:.2f}"),
                         (b['err'] > c['crash_err'], f"err {b['err']:.2f}"), (b['res'] > c['crash_res'], f"res {b['res'] * 100:.1f} cm"),
                         (d > c['corridor'], f"off the corridor {d:.2f} m"),
                         (abs(dh) > max(c['head_max'], c['crash_head']), f"heading {np.degrees(dh):.0f} deg")):
            if bad:
                return None, 'crash place: ' + why, False
        ld = self.gs.lead([b] + [h for h in near if h is not b])
        b['crash_lead'] = ld
        if ld < max(c['crash_lead'], c['crash_lead_in']):
            return None, f'crash place: lead {ld:.2f} over another place in the window', True
        top = hyps[0]
        behind = float(top['score'] - b['score'])
        if full and top is not b and behind > c['crash_behind']:
            return None, f'crash place: {behind:.2f} below a place {dist(top):.1f} m away', True
        b['crash_d'], b['crash_lead'], b['crash_behind'] = dist(b), ld, behind
        return b, 'ok', True

    def pt_verdict(self, hyps, open_share=1.0, standing_s=0.0):
        '''(12/17) prior tier, one pass -> (hypothesis or None, why)'''
        c = self.c
        if open_share < c['open_min']:
            return None, f'closed scan ({open_share:.2f} beyond {c["open_m"]:.1f} m)'
        pw = self.pt_window(standing_s)
        if pw is None:
            return None, 'off'
        hm = float(pw[4])
        circ = [(pw[0], pw[1], pw[2])] + list(pw[5] if len(pw) > 5 and pw[5] else [])

        def rim_d(h):                   # distance inside the nearest circle's rim (negative = outside)
            return max(q[2] - float(np.hypot(h['pose'][0] - q[0], h['pose'][1] - q[1])) for q in circ)
        near = []
        for h in hyps:
            d, dh = self.gs.course_error(h['pose'])
            if abs(dh) <= hm + 1e-6 and d <= c['pt_corr'] and rim_d(h) >= -0.3:
                near.append(h)
        rej = getattr(self, 'rejected', [])
        near = [h for h in near if not any(np.hypot(h['pose'][0] - q[0], h['pose'][1] - q[1]) < c['last_rej_xy']
                                           and abs(wrap(h['pose'][2] - q[2])) < c['last_rej_yaw'] for q in rej)]
        if not near:
            return None, f'prior: nothing within {pw[2]:.1f} m / {np.degrees(hm):.0f} deg'
        b = max(near, key=lambda h: h['score'])
        self.pt_best = b
        if rim_d(b) < float(c['pt_edge']):
            self.pt_wide = True         # the true place may lie outside: grow the window now
            self.pt_best = None
            return None, f'prior: best place at the window rim ({pw[2]:.1f} m)'
        for bad, why in ((b['share'] < c['pt_share'], f"share {b['share']:.2f}"), (b['through'] > c['pt_through'], f"through {b['through']:.2f}"),
                         (b['score'] < c['pt_score'], f"score {b['score']:.2f}"),
                         (b['err'] > c['pt_err'], f"err {b['err']:.2f}"), (b['res'] > c['pt_res'], f"res {b['res'] * 100:.1f} cm")):
            if bad:
                return None, 'prior: ' + why
        ld = self.gs.lead([b] + [h for h in hyps if h is not b])
        b['pt_lead'] = ld
        if ld < c['pt_lead']:
            return None, f'prior: lead {ld:.2f}'
        return b, 'ok'

    def pt_add(self, t, ts, hyps, standing, open_share):
        c = self.c
        st = (ts - self.still_since) if self.still_since is not None else 0.0
        self.pt_best = None
        b, why = self.pt_verdict(hyps, open_share, st)
        self.pt_last = why
        self.crash_last = 'prior tier: ' + why
        if b is None or not standing:
            self.pt_hist = []
            self.last = dict(t=ts, why=why, best=b or (hyps[0] if hyps else None), kind='prior')
            w = self.pt_best
            if (standing and c['pt_weak_s'] > 0 and st >= c['pt_weak_s'] and w is not None and open_share >= c['open_min']
                    and getattr(self, 'carried', True)
                    and w['share'] >= c['pt_weak_share'] and w['through'] <= c['pt_weak_through']):
                self.last = dict(t=ts, why=f"weak prior start ({why})", best=w, kind='prior', tier='prior weak')
                return np.asarray(w['pose'], float)
            return None
        self.pt_hist = [e for e in self.pt_hist if e[0] >= self.still_since]
        if self.pt_hist:
            q = self.pt_hist[-1][1]
            if np.hypot(b['pose'][0] - q[0], b['pose'][1] - q[1]) > c['agree_xy'] or abs(wrap(b['pose'][2] - q[2])) > c['agree_yaw']:
                self.pt_hist = []
        self.pt_hist.append((ts, np.asarray(b['pose'], float)))
        self.last = dict(t=ts, why='prior ok', best=b, kind='prior')
        fast = b['share'] >= c['pt_fast_share'] and b['through'] <= c['pt_fast_through'] and b['err'] <= c['pt_fast_err']
        if t - self.still_since >= c['pt_still'] and (len(self.pt_hist) >= int(c['pt_n']) or fast):
            self.last['tier'] = 'prior' + (' fast' if fast and len(self.pt_hist) < int(c['pt_n']) else '')
            return self.pt_hist[-1][1]
        return None

    def add(self, t, hyps, t_scan=None, open_share=1.0, local=False, ms=None):
        '''a finished search (scan time t_scan; local: a window pass) -> accepted pose or None'''
        c = self.c
        self.last_search = t
        self.n_search += 1
        kind = 'local' if local else 'global'
        if ms is not None:
            self.ms[kind] = ms if kind not in self.ms else 0.7 * self.ms[kind] + 0.3 * ms
        ts = t if t_scan is None else t_scan
        standing = self.still_since is not None and ts >= self.still_since
        if self.pending_ptrev:                     # (12/17 14:00, pt_rev_s) the reversed prior pass: refuses, never accepts
            self.pending_ptrev = False
            b = max(hyps, key=lambda h: h['score']) if hyps else None
            if (b is not None and standing and self.pt_rev_t == self.still_since and open_share >= c['open_min']
                    and b['share'] >= c['pt_fast_share'] and b['through'] <= c['pt_fast_through'] and b['err'] <= c['pt_fast_err']
                    and abs(self.gs.course_error(b['pose'])[1]) > np.radians(100) and b['score'] >= self.pt_fwd + c['pt_rev_m']):
                self.backwards = (ts, np.asarray(b['pose'], float))
            return None
        if getattr(self, 'pending_rev', False):    # (12/17) the reversed-heading window pass: report only
            self.pending_rev = False
            b = max(hyps, key=lambda h: h['score']) if hyps else None
            if (b is not None and standing and b['share'] >= c['crash_share'] and b['through'] <= max(c['crash_through'], c['crash_relax_through'])
                    and self.in_crash_window(b) and abs(self.gs.course_error(b['pose'])[1]) > np.pi - max(float(self.gs.c.get('win_yaw_max') or 0.0), self.gs.c['yaw_max'])):
                self.backwards = (ts, np.asarray(b['pose'], float))
            return None
        if getattr(self, 'pending_pt', False):     # (12/17) a prior pass: feeds only the prior tier
            self.pending_pt = False
            if c['pt_rev_s'] > 0:
                if self.backwards is not None and self.still_since is not None and self.backwards[0] >= self.still_since:
                    self.last = dict(t=ts, why='put down backwards: turn the car to the race direction', best=None, kind='prior')
                    return None
                if self.pt_fwd_t != self.still_since:
                    self.pt_fwd_t, self.pt_fwd = self.still_since, -9.0
                if hyps and standing:
                    self.pt_fwd = max(self.pt_fwd, max(float(h['score']) for h in hyps))
            return self.pt_add(t, ts, hyps, standing, open_share)
        if (self.backwards is not None and self.still_since is not None and self.backwards[0] >= self.still_since):
            # (12/17) standing backwards: every forward-heading place is wrong -> no tier may accept until the car is moved
            self.last = dict(t=ts, why='put down backwards: turn the car to the race direction', best=None, kind=kind)
            return None
        # ---- (12/16 21:00) crash-place tier
        crx = (c['crash_relax_s'] > 0 and standing and ts - self.still_since >= c['crash_relax_s'])
        if c['crash_loose_s'] > 0 and standing and ts - self.still_since >= c['crash_loose_s']:
            crx = 'loose' if (not local or c.get('crash_loose_behind', 9.0) >= 9.0) else True
        cb, cwhy, cfits = self.crash_verdict(hyps, open_share, full=not local, relaxed=crx)
        if crx and cb is not None:
            cwhy = f'ok ({"loose" if crx == "loose" else "relaxed"} fit)'
        self.crash_last = cwhy
        if cb is None or not standing:
            self.crash_hist = []
        else:
            if self.crash_hist:
                q = self.crash_hist[-1][1]
                if np.hypot(cb['pose'][0] - q[0], cb['pose'][1] - q[1]) > c['agree_xy'] or abs(wrap(cb['pose'][2] - q[2])) > c['agree_yaw']:
                    self.crash_hist = []
            self.crash_hist.append((ts, np.asarray(cb['pose'], float), kind))
            h = self.crash_hist
            full_ok = any(e[2] == 'global' for e in h) or not c['crash_full']
            fast = (c['crash_fast'] and cb['share'] >= c['crash_fast_share'] and cb['through'] <= c['crash_fast_through']
                    and cb['err'] <= c['crash_fast_err'] and t - self.still_since >= c['crash_still'])
            fast = fast or crx == 'loose'          # (12/17) the loose tier: one pass is enough
            if ((len(h) >= c['crash_n'] and full_ok and t - self.still_since >= c['crash_still']) or fast
                    or (c['crash_timeout'] > 0 and ts - self.still_since >= c['crash_timeout'])):
                self.last = dict(t=ts, why='ok', best=cb, kind=kind,
                                 tier=(f'crash {crx} ' if crx else '') + ('crash' if len(h) >= c['crash_n'] else ('crash fast' if fast else 'crash timeout')))
                return h[-1][1]
        if local and c['crash'] and not c['local'] and self.anchors:
            self.last = dict(t=ts, why=cwhy if cb is None else 'crash place ok (window)', best=cb or (hyps[0] if hyps else None),
                             kind=kind)
            return None                 # a crash-window pass feeds only the crash tier
        if (c['last_s'] > 0 and standing and not local and hyps and ts - self.still_since >= c['last_s']):
            order_ = list(hyps)
            if c['last_window'] and self.anchors:       # (12/17) crash-window places first
                order_ = [h for h in hyps if self.in_crash_window(h)] + [h for h in hyps if not self.in_crash_window(h)]
            for h in order_:
                d, dh = self.gs.course_error(h['pose'])
                rej = any(np.hypot(h['pose'][0] - q[0], h['pose'][1] - q[1]) < c['last_rej_xy']
                          and abs(wrap(h['pose'][2] - q[2])) < c['last_rej_yaw'] for q in getattr(self, 'rejected', []))
                if (not rej and abs(dh) <= c['head_max'] and d <= c['corridor'] and h['share'] >= c['last_share']
                        and h['through'] <= c['last_through']):
                    self.last = dict(t=ts, why=f"last resort (lead {self.gs.lead(hyps):.2f})", best=h, kind=kind, tier='last resort')
                    return np.asarray(h['pose'], float)
        relaxed = c['relax_s'] > 0 and standing and ts - self.still_since >= c['relax_s']
        if relaxed and c['give_s'] > 0 and ts - self.still_since >= c['give_s']:
            relaxed = 'give'
        p, why = self.verdict(hyps, open_share, local=local, relaxed=relaxed)
        if relaxed and p is not None:
            why = 'ok (hold timeout: best place taken)' if relaxed == 'give' else 'ok (relaxed lead)'
        if p is not None and cfits and c['crash'] and self.anchors:
            # a hypothesis at the crash place fits: the older tiers may not take another place unless it is clearly better
            if not self.in_crash_window({'pose': p}):
                near_best = max((x['score'] for x in hyps if self.in_crash_window(x)), default=-9.0)
                if hyps[0]['score'] - near_best < c['crash_override']:
                    p, why = None, f'{why} but a crash-place pose fits too ({cwhy})'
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
            self.last['tier'] = 'far' if not relaxed else ('hold timeout' if relaxed == 'give' else 'far relaxed')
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
