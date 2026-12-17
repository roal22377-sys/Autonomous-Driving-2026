'''
    Scan-to-map localization for plan B (MAP_TOOL.md section 4): the car's pose on a map made by
    tools/map_offline.py, at every scan (40 Hz).

        prediction  wheel odometry: the odom motion since the last scan, applied to the last pose
        correction  point-to-line ICP of the scan (every `stride`-th beam) onto the map's wall cells
        check       accepted when the mean residual is small, enough beams match and the correction is
                    plausible; otherwise the prediction is kept and the pose counts as "not valid" after
                    `hold` scans in a row (the policy then gets valid = 0 and drives on LiDAR alone)
        start       global_init(): ICP from candidate poses along the course (every 0.5 m, both headings)

    ROS-free, so the car (agent_node) and the offline test (tools/loc_test.py) run the same code.
    The ICP is the one of tools/map_offline.py (copied so the car does not import the tools).
    Poses are base_link poses in the map frame (laser `laser_x` m ahead of base_link, as in the map tool).
'''
import os

import numpy as np
from scipy.spatial import cKDTree


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def compose(a, b):
    c, s = np.cos(a[2]), np.sin(a[2])
    return np.array([a[0] + c * b[0] - s * b[1], a[1] + s * b[0] + c * b[1], wrap(a[2] + b[2])])


def relative(a, b):
    c, s = np.cos(a[2]), np.sin(a[2])
    dx, dy = b[0] - a[0], b[1] - a[1]
    return np.array([c * dx + s * dy, -s * dx + c * dy, wrap(b[2] - a[2])])


def transform(pts, pose):
    c, s = np.cos(pose[2]), np.sin(pose[2])
    return pts @ np.array([[c, s], [-s, c]]) + pose[:2]


def read_map(map_dir):
    '''map.yaml + map.pgm of tools/map_offline.py -> (occupied cell centers (N, 2) [m], resolution, origin)'''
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
    img = np.frombuffer(hdr[3][:W * H], np.uint8).reshape(H, W)[::-1]       # row 0 = lowest y
    iy, ix = np.nonzero(img < 50)
    return np.column_stack([org[0] + (ix + 0.5) * res, org[1] + (iy + 0.5) * res]), res, org


class NNGrid:
    '''(12/05) cKDTree.query stand-in for the tracking ICP: the nearest wall cell of every fine grid cell, computed
    once with the KD-tree (cached next to the map). A point gets the wall cell nearest to its grid cell's centre, so
    the match is the true nearest wall cell or a neighbour of it (12/05, 48k scan points of run 2304: 98.3 % the same
    cell as the KD-tree, distance p99 0.2 cm, 6x faster; 2.5 cm cells: 96.5 %, 1.1 cm). The KD-tree query took ~2/3
    of a particle-filter step.'''

    def __init__(self, pts, tree, res=0.0125, margin=1.0, cache=None):
        import hashlib
        self.pts, self.n, self.res = pts, len(pts), float(res)
        self.lo = pts.min(axis=0) - margin
        hi = pts.max(axis=0) + margin
        self.W, self.H = int(np.ceil((hi[0] - self.lo[0]) / res)), int(np.ceil((hi[1] - self.lo[1]) / res))
        key = hashlib.sha1(pts.tobytes() + repr((self.res, float(margin))).encode()).hexdigest()[:16]
        z = np.load(cache) if cache and os.path.exists(cache) else None
        if z is not None and 'key' in z.files and str(z['key']) == key:
            self.j = z['j']
        else:
            cx = self.lo[0] + (np.arange(self.W) + 0.5) * res
            cy = self.lo[1] + (np.arange(self.H) + 0.5) * res
            gx, gy = np.meshgrid(cx, cy)
            _, j = tree.query(np.column_stack([gx.ravel(), gy.ravel()]), distance_upper_bound=margin)
            self.j = j.reshape(self.H, self.W).astype(np.int32)        # n = no wall cell within margin
            if cache:
                try:
                    np.savez_compressed(cache, j=self.j, key=key)
                except OSError:
                    pass

    def query(self, P, distance_upper_bound=np.inf):
        P = np.asarray(P, float)
        ix = np.floor((P[:, 0] - self.lo[0]) / self.res).astype(np.int64)
        iy = np.floor((P[:, 1] - self.lo[1]) / self.res).astype(np.int64)
        inside = (ix >= 0) & (ix < self.W) & (iy >= 0) & (iy < self.H)
        j = np.full(len(P), self.n, np.int64)
        j[inside] = self.j[iy[inside], ix[inside]]
        d = np.full(len(P), np.inf)
        ok = j < self.n
        d[ok] = np.hypot(*(P[ok] - self.pts[j[ok]]).T)
        far = d > distance_upper_bound
        d[far], j[far] = np.inf, self.n
        return d, j


def _quantile(a, q):
    '''np.quantile(a, q) (linear interpolation) by a partial sort: same value, a fraction of the time'''
    n = len(a)
    if n == 1:
        return float(a[0])
    x = q * (n - 1)
    lo = int(np.floor(x))
    hi = min(lo + 1, n - 1)
    part = np.partition(a, (lo, hi))
    return float(part[lo] + (part[hi] - part[lo]) * (x - lo))


def normals(pts, tree, k=16, flat=0.5):
    '''wall cells of a 5 cm grid: k 16 / flat 0.5 keeps 65 % of the cells (11/24 map; k 10 / 0.3: 31 %, the
    scan then matched only 15-45 % of its beams). Same accuracy (3.5 cm median vs the map tool's poses)'''
    _, idx = tree.query(pts, k=min(k, len(pts)))
    nb = pts[idx] - pts[idx].mean(axis=1, keepdims=True)
    w, v = np.linalg.eigh(np.einsum('nki,nkj->nij', nb, nb))
    return v[:, :, 0], w[:, 0] / (w[:, 1] + 1e-9) < flat


def icp(src, tgt, tree, tgt_n, tgt_ok, init, iters=10, d_max=(0.5, 0.25, 0.12)):
    '''point-to-line ICP (tools/map_offline.py). returns pose, mean |residual| [m], inliers, constraint'''
    pose = np.array(init, float)
    res, n_in, cons = np.inf, 0, 0.0
    for it in range(iters):
        dm = d_max[min(it * len(d_max) // iters, len(d_max) - 1)]
        P = transform(src, pose)
        d, j = tree.query(P, distance_upper_bound=dm)
        m = np.isfinite(d)
        m[m] = tgt_ok[j[m]]
        if m.sum() < 30:
            return pose, np.inf, 0, 0.0
        p, q, n = P[m], tgt[j[m]], tgt_n[j[m]]
        r = np.einsum('ij,ij->i', p - q, n)
        ar = np.abs(r)
        keep = ar <= _quantile(ar, 0.85)
        p, n, r = p[keep], n[keep], r[keep]
        rel = p - pose[:2]
        J = np.column_stack([n[:, 0], n[:, 1], n[:, 0] * -rel[:, 1] + n[:, 1] * rel[:, 0]])
        H = J.T @ J + np.eye(3) * 1e-3 * len(r)
        dx = -np.linalg.solve(H, J.T @ r)
        pose = np.array([pose[0] + dx[0], pose[1] + dx[1], wrap(pose[2] + dx[2])])
        res, n_in = float(np.mean(np.abs(r))), int(keep.sum())
        if np.abs(dx[:2]).max() < 2e-4 and abs(dx[2]) < 2e-4:
            break
    Ht = J[:, :2].T @ J[:, :2]
    cons = float(np.linalg.eigvalsh(Ht)[0] / (np.trace(Ht) + 1e-9))
    return pose, res, n_in, cons


class ScanLocalizer:
    DEFAULT = dict(stride=3, r_min=0.10, r_max=10.0, iters=10,
                   res_ok=0.03,         # [m] mean |point-to-line residual| of an accepted match (11/24 log: 1.0 cm median)
                   min_inliers=60,      # matched beams (of ~360; 11/24 log: 100-300)
                   jump_max=0.5,        # [m] correction vs the odom prediction above this -> rejected
                   hold=8,              # scans in a row without an accepted match before valid = False (0.2 s)
                   local_tries=14,      # lost: this many scans of local search (one ICP per scan), then the
                                        # start candidates along the course nearest the prediction first, one per scan
                   explained_ok=0.8,    # re-found pose: share of the scan within 10 cm of a map wall (correct poses:
                                        # median 1.00; wrong ones that passed residual + inliers: median 0.53, 11/24 log)
                   confirm_local=8,     # ... then tracked this many scans before it counts as valid (0.2 s)
                   confirm_global=40,   # ... 1 s when found by the course-wide search (a straight looks the same
                                        # a few meters further: one scan cannot tell, the motion through a corner can)
                   ambiguous_gap=0.05,  # start: another pose > 1.5 m away explaining the scan within this -> refuse
                   amb_refine=0.0,      # (12/17 P49, car 0849 / 0853: the start spot refused as 'ambiguous' on the coarse candidate
                                        # scores, gap 0.03-0.05; refined by the full ICP the right pose led by 0.05-0.10, 99 / 96 % on the
                                        # map) > 0: every distinct near-best candidate is refined by the full ICP; the start counts as
                                        # ambiguous only if one of them comes within amb_refine of the best's refined score
                                        # (explained - 2 residual), and the best must explain >= amb_refine_ex of the scan. 0 = old
                   amb_refine_ex=0.95,
                   confirm_cons=0.1,    # ... and only scans that fix both directions count (not along a straight:
                                        # a pose re-found 1 m off along a straight stayed "right" there, sim test 11/25)
                   hyp_gap=0.15,        # ambiguous start: keep the poses scoring within this of the best ...
                   hyp_max=4,           # ... at most this many, and follow each with odom + ICP while the car moves
                   explained_hint=0.6,  # start from a pose given by hand (RViz / tools/loc_gui.py click): people and things
                                        # around the course in class (11/26 17:00) left correct poses at 75 % < 0.8, so
                                        # every click was refused; wrong poses: median 0.53
                   explained_refind=0.7,  # lost while driving, a re-found pose (one try per scan): 0.8 never passed with
                                        # people around the course (11/26 run 1655: lost 25 s); still confirmed over time
                   skid_ratio=0.6,      # odom step < this x the scan-matched step: wheels locked (braking skid, 11/24:
                                        # odom 0.3 m while the car slid 1-2 m) -> predict with the scan-matched speed
                   deskew=False,        # (12/02 offline: mixed, off) undo the car's motion during the sweep (12/02: 98 % valid at cap 5.5, 40 % at 6.5)
                   sweep_frac=0.75,     # the 270 deg field takes 3/4 of the 25 ms revolution (UST-10LX)
                   yaw_from_icp=False,  # (12/02 offline: mixed, off) predict the turn with the last scan-matched yaw rate, not the odom's (the odom
                                        # yaw is v*tan(steer)/L: 12/02 the car turned ~1/1.8 of that at 2 m/s, understeer)
                   nn_grid=False,       # (12/05) NNGrid instead of the KD-tree for every ICP / explained query (pf: on)
                   ema_rate=0.3,        # weight of the newest scan in the explained running mean (was 0.1: ~10 scans)
                   explained_track=0.6)   # tracking: running mean of the explained share below this -> lost. 12/02 run 2038:
                                        # a pose that drifted in a fast hairpin kept 36-52 % for 1 s and stayed "valid" at 0.45,
                                        # the preview model drove into the wall; correct poses there: 87-99 % (59-61 % briefly
                                        # mid-hairpin). 11/24 log: correct never below 0.58 -> 0.6 hands over to the LiDAR fallback  # tracking: running mean (10 scans) of the explained share below this -> lost.
                                        # 11/24 log, correct poses: never below 0.58; a wrong pose that kept matching
                                        # (forced 6 m / 115 deg off): median 0.33

    def __init__(self, map_dir, laser_x=0.13, **cfg):
        self.cfg = dict(self.DEFAULT, **cfg)
        self.laser_x = float(laser_x)
        self.pts, self.res, self.org = read_map(map_dir)
        self.tree = cKDTree(self.pts)
        self.n, self.ok = normals(self.pts, self.tree)
        self.nn = (NNGrid(self.pts, self.tree, cache=os.path.join(map_dir, 'nn_grid_125.npz'))
                   if self.cfg['nn_grid'] else self.tree)
        self.pose, self.last_odom = None, None
        self.bad, self.valid, self.confirm = 0, False, 0
        self.lost, self.k_lost, self.ema = False, 0, 1.0
        self.last_cons = 0.0
        self.candidates, self.sweep = None, None
        self.stats = dict(steps=0, accepted=0, recovered=0)

    # -------------------------------------------------------------- scan -> points (base_link frame)
    def points(self, ranges, angles, motion=None):
        '''scan -> points in the base_link frame. motion: the car's (dx, dy, dyaw) over one scan period in its own
        frame; with cfg deskew each beam is moved to where it would be seen from the car at the middle of the sweep'''
        st = self.cfg['stride']
        r, a = np.asarray(ranges, float)[::st], np.asarray(angles, float)[::st]
        ok = np.isfinite(r) & (r > self.cfg['r_min']) & (r < self.cfg['r_max'])
        x, y = self.laser_x + r[ok] * np.cos(a[ok]), r[ok] * np.sin(a[ok])
        if motion is not None and self.cfg['deskew'] and len(a) > 1 and ok.any():
            f = (a[ok] - a[0]) / max(a[-1] - a[0], 1e-6) * self.cfg['sweep_frac']   # time of each beam, in periods
            k = 0.5 * self.cfg['sweep_frac'] - f                                     # periods from the beam to mid-sweep
            dx, dy, dth = k * motion[0], k * motion[1], k * motion[2]
            c, sn = np.cos(-dth), np.sin(-dth)
            x, y = c * x - sn * y - dx, sn * x + c * y - dy
        return np.column_stack([x, y])

    def explained(self, src, pose, d=0.10):
        '''share of the scan points within d of a map wall cell'''
        dist, _ = self.nn.query(transform(src, pose), distance_upper_bound=d)
        return float(np.isfinite(dist).mean()) if len(dist) else 0.0

    def match(self, src, init, iters=None):
        c = self.cfg
        pose, res, n_in, cons = icp(src, self.pts, self.nn, self.n, self.ok, init, iters=iters or c['iters'])
        self.last_cons = cons
        good = res < c['res_ok'] and n_in >= c['min_inliers']
        return pose, res, n_in, good

    YAW_TRIES = (0.0, 0.1, -0.1, 0.25, -0.25, 0.45, -0.45)

    def recover(self, src, pred, k):
        '''lost for k scans past `hold`: ONE wide ICP per scan, so a lost scan costs about what a normal one does
        (all tries in one scan took 19 ms on the PC, 11/25: the policy would have slowed from 40 Hz while lost).
        First around the prediction with heading offsets (the odom heading drifts), then the course candidates.'''
        local = k < self.cfg['local_tries'] or self.candidates is None
        if local:
            p0 = pred + np.array([0.0, 0.0, self.YAW_TRIES[k % len(self.YAW_TRIES)]])
        else:
            j = (k - self.cfg['local_tries']) % len(self.candidates)
            if j == 0 or self.sweep is None:      # a new sweep: nearest to the prediction first (position, then heading)
                c = self.candidates
                d = np.hypot(c[:, 0] - pred[0], c[:, 1] - pred[1]) + 1.0 * np.abs(wrap(c[:, 2] - pred[2]))
                self.sweep = np.argsort(d)
            p0 = self.candidates[self.sweep[j]]
        p, res, n_in, _ = icp(src, self.pts, self.nn, self.n, self.ok, p0, iters=12, d_max=(1.0, 0.5, 0.25, 0.12))
        if (res < self.cfg['res_ok'] and n_in >= self.cfg['min_inliers'] * 1.5        # stricter than tracking
                and self.explained(src, p) >= self.cfg['explained_refind']):
            return p, res, n_in, self.cfg['confirm_local' if local else 'confirm_global']
        return None

    # -------------------------------------------------------------- start
    def global_init(self, ranges, angles, candidates, odom=None, prefer=None):
        '''best ICP match from candidate poses (N, 3), e.g. course_candidates(); sets the pose.
        returns (pose, residual, explained share, alternative): alternative = (pose, explained) of the best pose
        > 1.5 m / 45 deg away when it explains the scan almost as well (ambiguous start: valid stays False)'''
        src = self.points(ranges, angles)
        self.candidates = np.asarray(candidates, float)
        hyp = []
        for c0 in candidates:
            p, res, n_in, _ = icp(src, self.pts, self.nn, self.n, self.ok, c0, iters=6, d_max=(1.0, 0.5, 0.25))
            if np.isfinite(res) and res < 2 * self.cfg['res_ok'] and n_in >= self.cfg['min_inliers']:
                sc = self.explained(src, p) - 2.0 * res
                if prefer is not None:
                    # a pose given by hand: among the fits, prefer the one nearest to it (on a straight the scan
                    # fits several places along it about equally; the click decides which)
                    sc -= 0.05 * np.hypot(p[0] - prefer[0], p[1] - prefer[1]) + 0.05 * abs(wrap(p[2] - prefer[2]))
                hyp.append((sc, p))
        if not hyp:
            return None, np.inf, 0.0, None
        hyp.sort(key=lambda h: -h[0])
        self.hyp_all = hyp
        # distinct poses that explain the scan nearly as well as the best (for multi-hypothesis tracking, 12/02)
        self.last_hyps = []
        for sc, q in hyp:
            if sc < hyp[0][0] - self.cfg['hyp_gap'] or len(self.last_hyps) >= self.cfg['hyp_max']:
                break
            if all(np.hypot(*(q[:2] - r[:2])) > 0.8 or abs(wrap(q[2] - r[2])) > np.pi / 4 for _, r in self.last_hyps):
                self.last_hyps.append((sc, q))
        p, res, n_in, good = self.match(src, hyp[0][1])
        ex = self.explained(src, p)
        alt = None
        for sc, q in ([] if prefer is not None else hyp[1:]):        # a given pose is never ambiguous
            if np.hypot(*(q[:2] - p[:2])) > 1.5 or abs(wrap(q[2] - p[2])) > np.pi / 4:
                if sc >= hyp[0][0] - self.cfg['ambiguous_gap']:
                    alt = (q, sc)
                break
        self.amb_refined = None
        rg_ = float(self.cfg.get('amb_refine', 0.0) or 0.0)
        if alt is not None and rg_ > 0 and good and np.isfinite(res) and ex >= float(self.cfg.get('amb_refine_ex', 0.95)):
            # (12/17 P49) refined ambiguity test: the coarse scores (6 ICP iterations from the candidate grid) left the right pose up
            # to 0.3 m off and 0.03-0.05 above a look-alike; the full ICP of each distinct near-best candidate decides
            sb_, worst_, n_, lc_ = ex - 2.0 * res, None, 0, getattr(self, 'last_cons', None)
            for sc, q in hyp[1:]:
                if sc < hyp[0][0] - self.cfg['hyp_gap'] or n_ >= 8:
                    break
                q = np.asarray(q, float)
                if np.hypot(*(q[:2] - p[:2])) <= 1.5 and abs(wrap(q[2] - p[2])) <= np.pi / 4:
                    continue
                n_ += 1
                pa_, ra_, _, _ = self.match(src, q)
                if not np.isfinite(ra_):
                    continue
                if np.hypot(*(pa_[:2] - p[:2])) <= 1.5 and abs(wrap(pa_[2] - p[2])) <= np.pi / 4:
                    continue                    # it converged onto the best pose: not another place
                g_ = sb_ - (self.explained(src, pa_) - 2.0 * ra_)
                worst_ = g_ if worst_ is None else min(worst_, g_)
            self.last_cons = lc_                # (the best pose's ICP consistency, as before)
            self.amb_refined = (worst_, ex)
            if worst_ is not None and worst_ >= rg_:
                alt = None                      # the best pose leads every other place clearly after the full fit
        self.reset(p, odom)
        need = self.cfg['explained_ok'] if prefer is None else self.cfg['explained_hint']
        self.valid = bool(good) and ex >= need and alt is None
        return p, res, ex, alt

    def reset(self, pose, odom=None):
        self.pose = np.array(pose, float)
        self.last_odom = None if odom is None else np.array(odom, float)
        self.bad, self.valid, self.confirm = 0, True, 0
        self.lost, self.k_lost, self.ema = False, 0, 1.0
        self.v_step = None          # scan-matched forward motion per scan [m] (for the skid check)
        self.last_delta = None      # scan-matched motion of the last scan (deskew, yaw prediction)

    # -------------------------------------------------------------- every scan
    def step(self, ranges, angles, odom):
        '''odom: (x, y, yaw) of the wheel odometry at this scan. returns (pose, valid, info)'''
        if self.pose is None:
            return None, False, {}
        odom = np.array(odom, float)
        if not np.all(np.isfinite(odom)):           # a broken odom message: no motion assumed for this scan
            odom = self.last_odom if self.last_odom is not None else np.zeros(3)
        rel = np.zeros(3) if self.last_odom is None else relative(self.last_odom, odom)
        info = {}
        vs = getattr(self, 'v_step', None)
        if vs is not None and vs > 0.03 and np.hypot(rel[0], rel[1]) < self.cfg['skid_ratio'] * vs:
            # wheels slow much faster than the car can (locked in a hard brake): the car keeps sliding, so carry the
            # last scan-matched motion on, slowing at ~4 m/s^2 (11/24 braking 3.4-4.2 m/s^2) -- 40 Hz: 0.0025 m / scan
            vs = max(vs - 0.0025, np.hypot(rel[0], rel[1]))
            rel = np.array([vs, 0.0, rel[2]])
            self.v_step = vs
            info['skid'] = True
        ld = getattr(self, 'last_delta', None)
        if self.cfg['yaw_from_icp'] and ld is not None and not self.lost:
            rel = np.array([rel[0], rel[1], ld[2]])
            info['yaw_icp'] = True
        pred = self.pose if self.last_odom is None else compose(self.pose, rel)
        self.last_odom = odom
        src = self.points(ranges, angles, motion=(ld if ld is not None else rel))
        self.stats['steps'] += 1
        info['n'] = len(src)
        good, pose, res, n_in = False, pred, np.inf, 0
        if len(src) < 50:
            pass                                            # no usable scan: odom only
        elif not self.lost:                                 # tracking
            pose, res, n_in, good = self.match(src, pred)
            jump = float(np.hypot(*(pose[:2] - pred[:2])))
            info['jump'] = jump
            if jump > self.cfg['jump_max']:
                good = False
            if good:
                k = self.cfg['ema_rate']
                self.ema = (1 - k) * self.ema + k * self.explained(src, pose)
                if self.ema < self.cfg['explained_track']:  # keeps matching, but the scan does not fit the map: wrong place
                    good, self.lost = False, True
                    info['mismatch'] = True
        else:                                               # lost: one search try per scan
            rec = self.recover(src, pred, self.k_lost)
            self.k_lost += 1
            if rec is not None:
                pose, res, n_in, self.confirm = rec
                good, self.lost, self.k_lost = True, False, 0
                self.ema = self.explained(src, pose)
                info['recovered'] = True
                self.stats['recovered'] += 1
        info.update(res=res, inliers=n_in, accepted=bool(good))
        if good:
            if not info.get('recovered') and self.last_cons >= self.cfg['confirm_cons']:
                self.confirm = max(self.confirm - 1, 0)
            if not info.get('recovered'):
                d = relative(self.pose, pose)                  # scan-matched motion this scan, in the car frame
                self.last_delta = d if np.hypot(d[0], d[1]) < 0.4 and abs(d[2]) < 0.5 else None
                vs = getattr(self, 'v_step', None)
                self.v_step = max(float(d[0]), 0.0) if vs is None else 0.7 * vs + 0.3 * max(float(d[0]), 0.0)
            else:
                self.v_step = None
                self.last_delta = None
            self.pose, self.bad, self.sweep = pose, 0, None
            self.stats['accepted'] += 1
        else:
            self.pose, self.bad = pred, self.bad + 1
            self.last_delta = None
            if self.bad >= self.cfg['hold'] or self.confirm > 0:   # (a re-found pose that does not hold up: lost again)
                if not self.lost:
                    self.lost, self.k_lost = True, 0
                self.confirm = 0
        self.valid = not self.lost and self.bad < self.cfg['hold'] and self.confirm == 0
        info['confirming'] = self.confirm
        return self.pose.copy(), self.valid, info


def course_candidates(track_npz, step=0.5, yaw_offsets=(0.0, np.pi)):
    '''start candidates: the course centerline every `step` m, along it and reversed'''
    z = np.load(track_npz)
    c = np.asarray(z['centerline'], float)
    t = np.roll(c, -1, 0) - np.roll(c, 1, 0)
    h = np.arctan2(t[:, 1], t[:, 0])
    ds = np.median(np.hypot(*np.diff(c, axis=0).T))
    k = max(int(round(step / max(ds, 1e-3))), 1)
    return np.array([[c[i, 0], c[i, 1], wrap(h[i] + o)] for i in range(0, len(c), k) for o in yaw_offsets])


def hint_candidates(hint, radius=1.0, n=5, yaw_offsets=(0.0, 0.25, -0.25, 0.5, -0.5)):
    '''start candidates around a given pose (x, y, yaw): a 5 x 5 grid of positions within +-radius (0.5 m apart:
    the ICP's first pass reaches 1 m) x 5 headings = 125, about as many as the whole-course search (Jetson ~1.3 s)'''
    o = np.linspace(-radius, radius, n)
    return np.array([[hint[0] + dx, hint[1] + dy, wrap(hint[2] + dh)] for dx in o for dy in o for dh in yaw_offsets])


class CarPreview:
    '''
        car side of plan B: localization on the course map + the track preview features (utils/preview.py),
        built exactly like the simulator's (utils/env.py). One per run.

        course_npz  the course from tools/map_to_track.py (map frame); <name>_rev.npz (the other direction) is
                    loaded too. The direction is chosen from the car's heading at every (re)start of the
                    localization and switched while driving if the car heads against the race line for
                    REV_SCANS scans in a row (11/25: carried around before the start, the car once started
                    "facing the other way" and kept the wrong direction after it was put down at the start line)
        laser_x     base_link -> laser on the car (bringup_launch.py: 0.13 m)
        lidar_pos_offset  the simulator's pose -> laser (dynamic.yaml: 0.17 m): the preview uses the same reference point
    '''
    REV_SCANS = 10          # 0.25 s heading > REV_ANGLE off the race line -> the other direction
    REV_ANGLE = 2.0         # [rad] (115 deg)

    def __init__(self, course_npz, map_dir, preview_cfg, laser_x=0.13, lidar_pos_offset=0.17, log=print, **loc_cfg):
        from utils.preview import TrackPreview
        self.log = log
        self.cfg = preview_cfg
        method = loc_cfg.pop('method', 'icp')      # 'icp' (ScanLocalizer) or 'pf' (utils/localizer_pf.ParticleLocalizer)
        if method == 'pf':
            from utils.localizer_pf import ParticleLocalizer
            self.loc = ParticleLocalizer(map_dir, laser_x=laser_x, **loc_cfg)
            self.loc.set_course(np.load(course_npz)['centerline'])    # course direction per map cell (dir_prior)
        else:
            self.loc = ScanLocalizer(map_dir, laser_x=laser_x, **loc_cfg)
        self.shift = float(laser_x) - float(lidar_pos_offset)      # base_link -> sim pose reference, along x
        other = course_npz[:-8] + '.npz' if course_npz.endswith('_rev.npz') else course_npz[:-4] + '_rev.npz'
        self.tps = {c: TrackPreview(np.asarray(np.load(c)['raceline'], float), preview_cfg)
                    for c in (course_npz, other) if os.path.exists(c)}
        self.other = {course_npz: other, other: course_npz}
        self.course, self.tp = course_npz, self.tps[course_npz]
        self.course0 = course_npz       # set_course's centerline: driving it reversed (the _rev course) -> course_dir -1
        self.started = False
        self.hint = None                # race-line index of the last valid pose (projection stays in this corridor)
        self.was_valid = True
        self.rev = 0
        self.n, self.n_valid = 0, 0
        self.hyps = None                # ambiguous start: [{'pose', 'odom', 'ema', 'n'}] followed while the car moves

    def ref_pose(self, pose):
        c, s = np.cos(pose[2]), np.sin(pose[2])
        return pose[0] + self.shift * c, pose[1] + self.shift * s, pose[2]

    def orient(self, ref):
        '''pick the course direction the car faces at ref (visible race line); returns a message or None'''
        self.hint = self.visible_index(ref)
        f = self.tp.features(*ref, None, True, hint=self.hint)
        if abs(f[1]) <= np.pi / 2:
            return None
        if getattr(self, 'lock_dir', False):
            # (12/17 h2h-verify, GPT r191 B5: race mode, a car put down facing backwards must never take the other direction's line =
            # drive the course the wrong way into the field) the race direction stays; the car faces against it
            self.lock_hits = getattr(self, 'lock_hits', 0) + 1
            return None
        other = self.other[self.course]
        if other not in self.tps:
            return f'the car faces against {os.path.basename(self.course)} and {other} does not exist'
        self.course, self.tp = other, self.tps[other]
        self.hint = self.visible_index(ref)
        return f'car faces the other way: using {os.path.basename(other)}'

    def start(self, ranges, angles, odom, hint=None):
        '''global start along the course, or only near `hint` (x, y, yaw in the map frame, e.g. RViz "2D Pose
        Estimate"); returns (ok, message). Ambiguous (a straight, or two parts of the course that look alike): the
        near-best poses are kept as hypotheses and followed by track_hyps() as the car moves, until one is left.
        The car usually stands in the mapped driving direction: those candidates are tried first (half the work).'''
        self.hyps = None
        if hint is not None:
            p, res, ex, alt = self.loc.global_init(ranges, angles, hint_candidates(hint), odom, prefer=hint)
        else:
            p, res, ex, alt = self.loc.global_init(ranges, angles, course_candidates(self.course, yaw_offsets=(0.0,)), odom)
            if p is None or (alt is None and not self.loc.valid):
                p, res, ex, alt = self.loc.global_init(ranges, angles, course_candidates(self.course), odom)
        if hint is not None:
            self.loc.candidates = course_candidates(self.course)       # recovery sweeps search the whole course
        if p is None:
            return False, 'localization: no start pose found (no candidate matched the scan)'
        if alt is not None:
            hy = getattr(self.loc, 'last_hyps', [])
            self.hyps = [dict(pose=np.array(q, float), odom=np.array(odom, float), ema=sc + 0.0, n=0) for sc, q in hy] or None
            self.loc.candidates = course_candidates(self.course)
            return False, (f'localization: ambiguous start, x {p[0]:.2f} y {p[1]:.2f} or x {alt[0][0]:.2f} y {alt[0][1]:.2f} '
                           f'explain the scan about equally: following {len(self.hyps or [])} candidates while the car moves')
        if not self.loc.valid:
            return False, f'localization: no reliable start pose (residual {res*100:.1f} cm, {ex*100:.0f}% of the scan on the map)'
        msg = (f'localization: start at x {p[0]:.2f} y {p[1]:.2f} yaw {np.degrees(p[2]):.0f} deg (residual {res*100:.1f} cm, '
               f'{ex*100:.0f}% of the scan on the map)')
        note = self.orient(self.ref_pose(p))
        if note is not None and 'does not exist' in note:
            return False, msg + '; ' + note
        self.started = True
        self.start_share = float(ex)           # (12/17 grid fix) share of the scan on the map at this start (agent_node compares sources)
        if hasattr(self.loc, 'course_dir'):     # dir_prior: the racing direction, fixed at the start (a later switch
            self.loc.course_dir = 1 if self.course == self.course0 else -1      # from a wrong pose must not move it)
        self.was_valid = True
        return True, msg + ('; ' + note if note else '')

    HYP_KEEP = 0.55        # a hypothesis whose explained running mean drops below this is dropped
    HYP_ACCEPT = 0.8       # accepted when it alone is above this (or leads the next by HYP_LEAD) for HYP_STEPS scans
    HYP_LEAD = 0.2
    HYP_STEPS = 5

    def track_hyps(self, ranges, angles, odom):
        '''one step of the ambiguous-start hypotheses (odom prediction + ICP each); returns (ok, message or None)'''
        loc = self.loc
        src = loc.points(ranges, angles)
        odom = np.array(odom, float)
        if len(src) < 50:
            return False, None
        for h in self.hyps:
            pred = compose(h['pose'], relative(h['odom'], odom))
            p, res, n_in, good = loc.match(src, pred)
            ex = loc.explained(src, p) if good else loc.explained(src, pred)
            h['pose'] = p if good else pred
            h['odom'] = odom
            h['ema'] = 0.6 * h['ema'] + 0.4 * ex
        self.hyps = [h for h in self.hyps if h['ema'] >= self.HYP_KEEP]
        # candidates that converged onto the same pose are one candidate (12/02 run 2042: all four ended at one pose
        # and none could lead the others)
        self.hyps.sort(key=lambda h: -h['ema'])
        merged = []
        for h in self.hyps:
            if all(np.hypot(*(h['pose'][:2] - g['pose'][:2])) > 0.3 or abs(wrap(h['pose'][2] - g['pose'][2])) > 0.3 for g in merged):
                merged.append(h)
        self.hyps = merged
        if not self.hyps:
            self.hyps = None
            return False, 'localization: all start candidates stopped fitting the map: searching again'
        self.hyps.sort(key=lambda h: -h['ema'])
        b = self.hyps[0]
        lead = b['ema'] - (self.hyps[1]['ema'] if len(self.hyps) > 1 else 0.0)
        b['n'] = b['n'] + 1 if (b['ema'] >= self.HYP_ACCEPT and lead >= self.HYP_LEAD) else 0
        for h in self.hyps[1:]:
            h['n'] = 0
        if b['n'] < self.HYP_STEPS:
            return False, None
        p = b['pose']
        loc.reset(p, odom)
        loc.valid = True
        self.hyps = None
        msg = (f'localization: start at x {p[0]:.2f} y {p[1]:.2f} yaw {np.degrees(p[2]):.0f} deg (the other start candidates '
               f'stopped fitting while the car moved; {b["ema"]*100:.0f}% of the scan on the map)')
        note = self.orient(self.ref_pose(p))
        if note is not None and 'does not exist' in note:
            return False, msg + '; ' + note
        self.started = True
        self.start_share = float(b['ema'])     # (12/17 grid fix) share of the scan on the map at this start (agent_node compares sources)
        if hasattr(self.loc, 'course_dir'):     # dir_prior: the racing direction, fixed at the start (a later switch
            self.loc.course_dir = 1 if self.course == self.course0 else -1      # from a wrong pose must not move it)
        self.was_valid = True
        return True, msg + ('; ' + note if note else '')

    def visible_index(self, ref):
        '''nearest race-line point the car can see (no map wall on the straight line to it): next to a thin barrier
        the other corridor's line (driven the other way) can be nearer than this corridor's (11/25 review)'''
        d = np.hypot(self.tp.xy[:, 0] - ref[0], self.tp.xy[:, 1] - ref[1])
        for i in np.argsort(d)[:200]:
            if d[i] > 3.0:
                break
            n = max(int(d[i] / 0.05), 2)
            seg = np.linspace(ref[:2], self.tp.xy[i], n)
            if np.all(self.loc.tree.query(seg)[0] > 0.06):
                return int(i)
        return int(np.argmin(d))

    def features(self, ranges, angles, odom, speed_cap=None, stamp=None):
        '''-> (preview features, base_link pose or None, valid, info). stamp: scan time [s] (particle filter timing)'''
        pose, valid, info = self.loc_step(ranges, angles, odom, stamp)
        return self.features_from_pose(pose, valid, info, speed_cap)

    def loc_step(self, ranges, angles, odom, stamp=None):
        '''the localization alone -> (pose, valid, info); agent_node can run it in its own thread (loc_async)'''
        if hasattr(self.loc, 'stamp'):
            self.loc.stamp = stamp
        return self.loc.step(ranges, angles, odom)

    @staticmethod
    def propagate(pose, odom_then, odom_now):
        '''a pose localized at odom_then, moved on by the wheel odometry to odom_now'''
        return compose(np.asarray(pose, float), relative(np.asarray(odom_then, float), np.asarray(odom_now, float)))

    def features_from_pose(self, pose, valid, info, speed_cap=None):
        '''preview features for a pose (from loc_step, possibly moved on with propagate)'''
        self.n += 1
        self.n_valid += int(bool(valid))
        if pose is None:
            return self.tp.features(0, 0, 0, None, False), None, False, info
        ref = self.ref_pose(pose)
        if valid and (self.hint is None or not self.was_valid):     # (re)found: direction and line again
            note = self.orient(ref)
            if note:
                info['switched'] = note
        self.was_valid = bool(valid)
        f = self.tp.features(*ref, speed_cap, valid, hint=self.hint)
        if valid:
            self.hint = self.tp.last_i
            self.rev = self.rev + 1 if abs(f[1]) > self.REV_ANGLE else 0
            if self.rev >= self.REV_SCANS:                          # heading against the line: other direction
                self.rev = 0
                note = self.orient(ref)
                if note:
                    info['switched'] = note
                    f = self.tp.features(*ref, speed_cap, valid, hint=self.hint)
                    self.hint = self.tp.last_i
        return f, pose, valid, info
