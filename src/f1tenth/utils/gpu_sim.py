'''
    GPU batched simulator for PPO rollouts (12/03): thousands of environments at once in torch on one GPU.

    It is the same simulator as utils/env.py F1Wrapper(sim_mode='train', obs_noise=True) on top of f1tenth_gym
    (ST model with saturating tires + RK4, ray-marching LiDAR on the distance transform, TTC + footprint collision,
    progress along the centerline spline), written again as batched tensor code. Every step follows the CPU order:

        command (cap, slew, start kick, history, linkage, delays, command scale, brake limit)
        -> physics (speed / steering loops, RK4) -> LiDAR -> TTC collision -> float32 observation dict
        -> Frenet pose (progress) -> footprint collision -> laps / success / stuck
        -> observation (LiDAR + speed noise, localization noise, race-line preview) -> reward -> privileged state

    Precision follows the CPU code: physics, LiDAR and geometry in float64 (the distance transform is stored as the
    exact integer squared cell distance, so LiDAR ranges are bit-identical in the common case), observations float32.
    Random draws use torch generators, so the random streams differ from the CPU one; the distributions are the same.

    Differences on purpose (all below the CPU code's own tolerance):
      - progress s: the CPU refines it with Nelder-Mead (xtol 1e-4); here Newton steps on the same spline (exact)
      - beam angle index: closed form instead of the running sum (differs only when a beam sits within ~1e-10 of a
        lookup-table boundary)
    tools/gpu_sim_check.py compares both simulators piece by piece and over whole episodes.

    Only what PPO training uses is here: sim_mode 'train' (and 'eval' = nominal values, for the equivalence check),
    one car, generated tracks (.npz from utils/track_gen.py), track preview enabled or not.
'''
import math
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import torch

F64 = torch.float64
F32 = torch.float32

REWARD_KEYS_ALL = ('forward_reward', 'straight_heading_cost', 'straight_offset_cost', 'collision_cost', 'steer_cost',
                   'straight_cost', 'time_cost', 'wall_cost', 'lat_cost', 'lat_acc_reward', 'lat_acc_yaw_proxy',
                   'bay_cost', 'line_cost', 'deficit_cost', 'lap_bonus', 'corner_cost', 'pace_reward', 'slip_cost', 'low_cost')


# ====================================================================================== per-track tables (CPU)
def _build_track(job):
    '''everything the GPU needs about one generated track, built with the CPU classes themselves (numpy)'''
    path, preview_cfg, line_cfg = job
    from scipy.ndimage import distance_transform_edt
    from utils.track_gen import to_track
    from utils.preview import TrackPreview
    track = to_track(path)
    occ = track.occupancy_map
    d = distance_transform_edt(occ)                       # laser_models.get_dt: resolution * edt(map)
    edt2 = np.rint(d * d).astype(np.int32)                # exact: d = sqrt(integer)
    cl = track.centerline.spline                          # CubicSpline2D (scipy periodic CubicSpline inside)
    sp = cl.spline
    rl_xy = np.stack([track.raceline.xs, track.raceline.ys], axis=1)
    out = dict(
        path=path, name=os.path.basename(path),
        H=occ.shape[0], W=occ.shape[1], res=float(track.spec.resolution),
        origin=np.asarray(track.spec.origin, np.float64), edt2=edt2.reshape(-1),
        knots=np.asarray(sp.x, np.float64), coef=np.ascontiguousarray(np.asarray(sp.c, np.float64).transpose(1, 0, 2)),
        L=float(cl.s[-1]), points=np.asarray(cl.points, np.float64),
        cxy=np.stack([track.centerline.xs, track.centerline.ys], axis=1).astype(np.float64),
        w_left=np.asarray(track.w_left, np.float64), w_right=np.asarray(track.w_right, np.float64),
        rxy=rl_xy.astype(np.float64), length=float(track.gen_length),
    )
    # race-line preview (utils/preview.py TrackPreview: the policy's preview and the reward's line reference)
    for key, cfg in (('pv', preview_cfg), ('ln', line_cfg)):
        if cfg is None:
            continue
        tp = TrackPreview(np.stack([track.raceline.xs, track.raceline.ys], axis=1), cfg)
        out[key] = dict(xy=tp.xy, heading=tp.heading, k=tp.k, v=tp.v, ds=tp.ds, n=tp.n, ck=tp.ck, cv=tp.cv)
    return out


def _pad(arrs, fill, dtype, extra_shape=()):
    n = max(len(a) for a in arrs)
    out = np.full((len(arrs), n) + tuple(extra_shape), fill, dtype=dtype)
    for i, a in enumerate(arrs):
        out[i, :len(a)] = a
    return out


class GpuTrackBank:
    '''all training tracks on the GPU: distance transforms (flat, int32 squared cell distances), centerline splines,
    start-pose tables, race-line previews'''

    INTERVAL_STEP = 0.05      # [m] lookup table for the spline interval of an arclength

    def __init__(self, paths, preview_cfg, line_cfg, device, workers=16, verbose=True):
        self.paths = [os.path.abspath(p) for p in paths]
        self.names = [os.path.basename(p) for p in self.paths]
        self.device = device
        jobs = [(p, preview_cfg, line_cfg) for p in self.paths]
        if workers > 1 and len(jobs) > 1:
            import multiprocessing as mp
            with ProcessPoolExecutor(workers, mp_context=mp.get_context('spawn')) as ex:
                tr = list(ex.map(_build_track, jobs, chunksize=4))
        else:
            tr = [_build_track(j) for j in jobs]
        T = len(tr)
        dev = device
        t64 = lambda a: torch.as_tensor(np.asarray(a), dtype=F64, device=dev)
        # ---- grids
        cells = np.array([t['H'] * t['W'] for t in tr], np.int64)
        off = np.concatenate([[0], np.cumsum(cells)[:-1]])
        self.edt2 = torch.empty(int(cells.sum()), dtype=torch.int32, device=dev)
        for t, o in zip(tr, off):
            self.edt2[o:o + t['H'] * t['W']] = torch.as_tensor(t['edt2'], device=dev)
        self.g_off = torch.as_tensor(off, dtype=torch.int64, device=dev)
        self.g_H = torch.as_tensor([t['H'] for t in tr], dtype=torch.int64, device=dev)
        self.g_W = torch.as_tensor([t['W'] for t in tr], dtype=torch.int64, device=dev)
        self.g_res = t64([t['res'] for t in tr])
        org = np.stack([t['origin'] for t in tr])
        self.g_ox, self.g_oy = t64(org[:, 0]), t64(org[:, 1])
        self.g_oc, self.g_os = t64(np.cos(org[:, 2])), t64(np.sin(org[:, 2]))
        # ---- centerline spline (scipy PPoly: c[k] multiplies (s - x_i)^(3-k))
        self.L = t64([t['L'] for t in tr])
        self.n_seg = torch.as_tensor([len(t['knots']) - 1 for t in tr], dtype=torch.int64, device=dev)
        self.knots = t64(_pad([t['knots'] for t in tr], np.inf, np.float64))
        self.coef = t64(_pad([t['coef'] for t in tr], 0.0, np.float64, (4, 2)))
        self.points = t64(_pad([t['points'] for t in tr], 1e9, np.float64, (2,)))
        self.n_pts = torch.as_tensor([len(t['points']) for t in tr], dtype=torch.int64, device=dev)
        # interval lookup: index of the knot interval at s = j * INTERVAL_STEP (then corrected by comparisons)
        tabs = []
        for t in tr:
            s = np.arange(0.0, t['L'] + 2 * self.INTERVAL_STEP, self.INTERVAL_STEP)
            tabs.append(np.clip(np.searchsorted(t['knots'], s, side='right') - 1, 0, len(t['knots']) - 2))
        self.itab = torch.as_tensor(_pad(tabs, 0, np.int64), device=dev)
        self.itab_n = torch.as_tensor([len(a) for a in tabs], dtype=torch.int64, device=dev)
        # Nelder-Mead constants (scipy fmin defaults), float64 for the kernel
        self.nm_consts = torch.as_tensor([self.INTERVAL_STEP, 1 + 0.05, 0.00025, 1e-4, 1e-4], dtype=F64, device=dev)
        # ---- start pose tables
        self.cxy = t64(_pad([t['cxy'] for t in tr], 0.0, np.float64, (2,)))
        self.n_c = torch.as_tensor([len(t['cxy']) for t in tr], dtype=torch.int64, device=dev)
        self.w_left = t64(_pad([t['w_left'] for t in tr], 0.0, np.float64))
        self.w_right = t64(_pad([t['w_right'] for t in tr], 0.0, np.float64))
        self.n_w = torch.as_tensor([len(t['w_left']) for t in tr], dtype=torch.int64, device=dev)
        self.rxy = t64(_pad([t['rxy'] for t in tr], 1e9, np.float64, (2,)))
        self.n_r = torch.as_tensor([len(t['rxy']) for t in tr], dtype=torch.int64, device=dev)
        self.length = np.array([t['length'] for t in tr])
        # ---- previews
        self.pv = self._preview([t.get('pv') for t in tr]) if preview_cfg is not None else None
        self.ln = self._preview([t.get('ln') for t in tr]) if line_cfg is not None else None
        self.n_tracks = T
        if verbose:
            print(f'[gpu_sim] {T} tracks on {dev}: {cells.sum() / 1e6:.0f} M grid cells '
                  f'({self.edt2.numel() * 4 / 1e9:.1f} GB), max {int(self.n_pts.max())} centerline points', flush=True)

    def _preview(self, pvs):
        dev = self.device
        t64 = lambda a: torch.as_tensor(np.asarray(a), dtype=F64, device=dev)
        return dict(
            xy=t64(_pad([p['xy'] for p in pvs], 1e9, np.float64, (2,))),
            heading=t64(_pad([p['heading'] for p in pvs], 0.0, np.float64)),
            k=t64(_pad([p['k'] for p in pvs], 0.0, np.float64)),
            v=t64(_pad([p['v'] for p in pvs], 0.0, np.float64)),
            ds=t64([p['ds'] for p in pvs]),
            n=torch.as_tensor([p['n'] for p in pvs], dtype=torch.int64, device=dev),
            ck=torch.as_tensor(np.stack([p['ck'] for p in pvs]), dtype=torch.int64, device=dev),
            cv=torch.as_tensor(np.stack([p['cv'] for p in pvs]), dtype=torch.int64, device=dev),
        )

    # ------------------------------------------------------------------ distance transform lookup
    def dt_lookup(self, tid, x, y):
        '''laser_models.distance_transform: distance [m] to the nearest obstacle cell; outside the map the CPU code
        reads dt[-1, -1] (r = c = -1), i.e. the last cell'''
        H, W, res = self.g_H[tid], self.g_W[tid], self.g_res[tid]
        xt, yt = x - self.g_ox[tid], y - self.g_oy[tid]
        xr = xt * self.g_oc[tid] + yt * self.g_os[tid]
        yr = -xt * self.g_os[tid] + yt * self.g_oc[tid]
        out = (xr < 0) | (xr >= W * res) | (yr < 0) | (yr >= H * res)
        c = torch.where(out, W - 1, (xr / res).to(torch.int64))
        r = torch.where(out, H - 1, (yr / res).to(torch.int64))
        k = self.edt2[self.g_off[tid] + r * W + c]
        return res * torch.sqrt(k.to(F64))

    def free_cell(self, tid, x, y):
        '''utils/env.py footprint_in_wall: the point's cell is inside the grid and free (int() truncates to 0)'''
        H, W, res = self.g_H[tid], self.g_W[tid], self.g_res[tid]
        i = torch.trunc((y - self.g_oy[tid]) / res).to(torch.int64)
        j = torch.trunc((x - self.g_ox[tid]) / res).to(torch.int64)
        inside = (i >= 0) & (j >= 0) & (i < H) & (j < W)
        k = self.edt2[self.g_off[tid] + i.clamp(min=0) * W + j.clamp(min=0)].where(inside, torch.zeros_like(i, dtype=torch.int32))
        return inside & (k > 0)

    # ------------------------------------------------------------------ centerline spline
    def interval(self, tid, s):
        '''knot interval of arclength s in [0, L] (scipy PPoly: last interval for s = L)'''
        j = torch.clamp((s / self.INTERVAL_STEP).to(torch.int64), min=0)
        j = torch.minimum(j, self.itab_n[tid] - 1)
        i = self.itab[tid, j]
        nseg = self.n_seg[tid]
        for _ in range(3):
            lo = self.knots[tid, i]
            hi = self.knots[tid, torch.minimum(i + 1, nseg)]
            i = torch.where((s < lo) & (i > 0), i - 1, torch.where((s >= hi) & (i < nseg - 1), i + 1, i))
        return i

    def spline_eval(self, tid, s, deriv=0):
        '''position (deriv 0) / first / second derivative [N, 2] at s (periodic extrapolation like scipy)'''
        L = self.L[tid]
        x0 = self.knots[tid, 0]
        s = x0 + torch.remainder(s - x0, L)
        i = self.interval(tid, s)
        h = s - self.knots[tid, i]
        c = self.coef[tid, i]                              # [N, 4, 2]
        h = h[:, None]
        # scipy _ppoly.evaluate_poly1 order: sum over powers from the constant term, (c * z) * prefactor
        if deriv == 0:
            z2 = h * h
            return ((c[:, 3] + c[:, 2] * h) + c[:, 1] * z2) + c[:, 0] * (z2 * h)
        if deriv == 1:
            return (c[:, 2] + (c[:, 1] * h) * 2.0) + (c[:, 0] * (h * h)) * 3.0
        return (c[:, 1] * 2.0) + (c[:, 0] * h) * 6.0

    def curvature(self, tid, s):
        d1, d2 = self.spline_eval(tid, s, 1), self.spline_eval(tid, s, 2)
        return (d2[:, 1] * d1[:, 0] - d2[:, 0] * d1[:, 1]) / ((d1[:, 0] ** 2 + d1[:, 1] ** 2) ** 1.5)


# ====================================================================================== LiDAR kernel (Triton)
try:
    import triton
    import triton.language as tl
    from triton.language.extra import libdevice

    @triton.jit
    def _march_kernel(out_ptr, x_ptr, y_ptr, th0_ptr, tid_ptr,
                      g_off_ptr, g_H_ptr, g_W_ptr, g_res_ptr, g_ox_ptr, g_oy_ptr, g_oc_ptr, g_os_ptr, edt2_ptr,
                      sin_ptr, cos_ptr, const_ptr, n_beams, BLOCK: tl.constexpr):
        '''laser_models.get_scan / trace_ray: one lane per beam, sphere tracing on the distance transform'''
        e = tl.program_id(0)
        b = tl.program_id(1) * BLOCK + tl.arange(0, BLOCK)
        inc = tl.load(const_ptr + 0)          # float64 constants (Python floats would arrive as float32)
        td = tl.load(const_ptr + 1)
        eps = tl.load(const_ptr + 2)
        max_range = tl.load(const_ptr + 3)
        m = b < n_beams
        t = tl.load(tid_ptr + e)
        off = tl.load(g_off_ptr + t)
        H = tl.load(g_H_ptr + t)
        W = tl.load(g_W_ptr + t)
        res = tl.load(g_res_ptr + t)
        ox = tl.load(g_ox_ptr + t)
        oy = tl.load(g_oy_ptr + t)
        oc = tl.load(g_oc_ptr + t)
        osn = tl.load(g_os_ptr + t)
        wres = W.to(tl.float64) * res
        hres = H.to(tl.float64) * res
        th = tl.load(th0_ptr + e) + b.to(tl.float64) * inc
        th = libdevice.fmod(th, td)
        ti = tl.minimum(th.to(tl.int64), 1999)
        s = tl.load(sin_ptr + ti, mask=m, other=0.0)
        c = tl.load(cos_ptr + ti, mask=m, other=0.0)
        x = tl.load(x_ptr + e) + tl.zeros([BLOCK], dtype=tl.float64)
        y = tl.load(y_ptr + e) + tl.zeros([BLOCK], dtype=tl.float64)
        # distance_transform(x, y)
        xt = x - ox
        yt = y - oy
        xr = xt * oc + yt * osn
        yr = -xt * osn + yt * oc
        out = (xr < 0) | (xr >= wres) | (yr < 0) | (yr >= hres)
        cc = tl.where(out, W - 1, libdevice.div_rn(xr, res).to(tl.int64))
        rr = tl.where(out, H - 1, libdevice.div_rn(yr, res).to(tl.int64))
        k = tl.load(edt2_ptr + off + rr * W + cc, mask=m, other=0)
        dist = res * libdevice.sqrt_rn(k.to(tl.float64))
        total = dist
        act = m & (dist > eps) & (total <= max_range)
        while tl.max(act.to(tl.int32), axis=0) > 0:
            nx = x + dist * c
            ny = y + dist * s
            xt = nx - ox
            yt = ny - oy
            xr = xt * oc + yt * osn
            yr = -xt * osn + yt * oc
            out = (xr < 0) | (xr >= wres) | (yr < 0) | (yr >= hres)
            cc = tl.where(out, W - 1, libdevice.div_rn(xr, res).to(tl.int64))
            rr = tl.where(out, H - 1, libdevice.div_rn(yr, res).to(tl.int64))
            k = tl.load(edt2_ptr + off + rr * W + cc, mask=act, other=0)
            nd = res * libdevice.sqrt_rn(k.to(tl.float64))
            x = tl.where(act, nx, x)
            y = tl.where(act, ny, y)
            dist = tl.where(act, nd, dist)
            total = tl.where(act, total + nd, total)
            act = act & (dist > eps) & (total <= max_range)
        total = tl.minimum(total, max_range)
        tl.store(out_ptr + e * n_beams + b, total, mask=m)

    @triton.jit
    def _nearest_kernel(out_ptr, px_ptr, py_ptr, tid_ptr, pts_ptr, n_ptr, maxn, SEG: tl.constexpr, BLOCK: tl.constexpr):
        '''per env: SEG=1 nearest polyline segment (nearest_point_on_trajectory over n-1 segments),
        SEG=0 nearest point (cKDTree query); first minimum on ties'''
        e = tl.program_id(0)
        t = tl.load(tid_ptr + e)
        n = tl.load(n_ptr + t)
        if SEG:
            n = n - 1
        px = tl.load(px_ptr + e)
        py = tl.load(py_ptr + e)
        base = t * maxn * 2
        lane = tl.arange(0, BLOCK)
        best_d = tl.full([BLOCK], float('inf'), tl.float64)
        best_j = tl.full([BLOCK], 2147483647, tl.int64)
        for c0 in range(0, n, BLOCK):
            j = c0 + lane
            m = j < n
            ax = tl.load(pts_ptr + base + j * 2, mask=m, other=0.0)
            ay = tl.load(pts_ptr + base + j * 2 + 1, mask=m, other=0.0)
            if SEG:
                bx = tl.load(pts_ptr + base + j * 2 + 2, mask=m, other=0.0)
                by = tl.load(pts_ptr + base + j * 2 + 3, mask=m, other=0.0)
                dx = bx - ax
                dy = by - ay
                l2 = dx * dx + dy * dy
                qx = px - ax
                qy = py - ay
                tt = (qx * dx + qy * dy) / l2
                tt = tl.minimum(tl.maximum(tt, 0.0), 1.0)
                ex = qx - tt * dx
                ey = qy - tt * dy
                d = tl.sqrt(ex * ex + ey * ey)
            else:
                d = (ax - px) * (ax - px) + (ay - py) * (ay - py)
            d = tl.where(m, d, float('inf'))
            better = d < best_d
            best_d = tl.where(better, d, best_d)
            best_j = tl.where(better, j.to(tl.int64), best_j)
        dmin = tl.min(best_d, axis=0)
        jmin = tl.min(tl.where(best_d == dmin, best_j, 2147483647), axis=0)
        tl.store(out_ptr + e, jmin)

    @triton.jit
    def _spline_xy(s, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, m):
        '''scipy CubicSpline (PPoly, periodic extrapolation) position at s, evaluated in scipy's order'''
        x0 = tl.load(knots_ptr + t * maxk, mask=m, other=0.0)
        r = libdevice.fmod(s - x0, period)
        r = tl.where((r != 0) & (r < 0), r + period, r)          # numpy %: sign of the divisor
        xv = x0 + r
        j = libdevice.div_rn(xv, istep).to(tl.int64)
        j = tl.minimum(tl.maximum(j, 0), itabn - 1)
        i = tl.load(itab_ptr + t * maxtab + j, mask=m, other=0)
        for _ in tl.static_range(3):
            lo = tl.load(knots_ptr + t * maxk + i, mask=m, other=0.0)
            hi = tl.load(knots_ptr + t * maxk + tl.minimum(i + 1, nseg), mask=m, other=0.0)
            i = tl.where((xv < lo) & (i > 0), i - 1, tl.where((xv >= hi) & (i < nseg - 1), i + 1, i))
        h = xv - tl.load(knots_ptr + t * maxk + i, mask=m, other=0.0)
        cb = coef_ptr + (t * maxs + i) * 8
        z2 = h * h
        z3 = z2 * h
        X = tl.load(cb + 6, mask=m, other=0.0) + tl.load(cb + 4, mask=m, other=0.0) * h
        X = X + tl.load(cb + 2, mask=m, other=0.0) * z2
        X = X + tl.load(cb + 0, mask=m, other=0.0) * z3
        Y = tl.load(cb + 7, mask=m, other=0.0) + tl.load(cb + 5, mask=m, other=0.0) * h
        Y = Y + tl.load(cb + 3, mask=m, other=0.0) * z2
        Y = Y + tl.load(cb + 1, mask=m, other=0.0) * z3
        return X, Y

    @triton.jit
    def _spline_dist(s, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, m):
        X, Y = _spline_xy(s, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, m)
        return libdevice.sqrt_rn((px - X) * (px - X) + (py - Y) * (py - Y))

    @triton.jit(do_not_specialize=['n'])
    def _nm_kernel(s_out, f_out, s0_ptr, px_ptr, py_ptr, tid_ptr, knots_ptr, coef_ptr, itab_ptr, itabn_ptr, nseg_ptr,
                   L_ptr, const_ptr, n, maxk, maxs, maxtab, BLOCK: tl.constexpr):
        '''scipy.optimize.fmin (Nelder-Mead, 1-D, xtol = ftol = 1e-4, maxiter = maxfun = 200) of the distance to the
        centerline spline from s0, per env (CubicSpline2D.calc_arclength)'''
        e = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
        m = e < n
        t = tl.load(tid_ptr + e, mask=m, other=0)
        px = tl.load(px_ptr + e, mask=m, other=0.0)
        py = tl.load(py_ptr + e, mask=m, other=0.0)
        x0 = tl.load(s0_ptr + e, mask=m, other=0.0)
        itabn = tl.load(itabn_ptr + t, mask=m, other=1)
        nseg = tl.load(nseg_ptr + t, mask=m, other=1)
        period = tl.load(L_ptr + t, mask=m, other=1.0)
        istep = tl.load(const_ptr + 0)
        nonz = tl.load(const_ptr + 1)               # 1 + nonzdelt
        zdelt = tl.load(const_ptr + 2)
        xtol = tl.load(const_ptr + 3)
        ftol = tl.load(const_ptr + 4)
        sim0 = x0
        sim1 = tl.where(x0 != 0, nonz * x0, zdelt)
        f0 = _spline_dist(sim0, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, m)
        f1 = _spline_dist(sim1, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, m)
        sw = f1 < f0
        a, fa = tl.where(sw, sim1, sim0), tl.where(sw, f1, f0)
        sim1, f1 = tl.where(sw, sim0, sim1), tl.where(sw, f0, f1)
        sim0, f0 = a, fa
        ncalls = tl.full([BLOCK], 2, tl.int32)
        it = tl.full([BLOCK], 1, tl.int32)
        conv = (tl.abs(sim1 - sim0) <= xtol) & (tl.abs(f0 - f1) <= ftol)
        act = m & ~conv
        while tl.max(act.to(tl.int32), axis=0) > 0:
            xbar = sim0
            xr = 2.0 * xbar - 1.0 * sim1
            fxr = _spline_dist(xr, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, act)
            ncalls = ncalls + act.to(tl.int32)
            A = fxr < f0
            C = fxr < f1
            x2 = tl.where(A, 3.0 * xbar - 2.0 * sim1, tl.where(C, 1.5 * xbar - 0.5 * sim1, 0.5 * xbar + 0.5 * sim1))
            ok2 = act & (ncalls < 200)                                    # else _MaxFuncCallError: nothing changes
            f2 = _spline_dist(x2, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, ok2)
            ncalls = ncalls + ok2.to(tl.int32)
            # expansion / reflection
            nA1 = tl.where(f2 < fxr, x2, xr)
            nfA = tl.where(f2 < fxr, f2, fxr)
            # contraction (outside if fxr < f1, else inside)
            acc = tl.where(C, f2 <= fxr, f2 < f1)
            shrink = ok2 & ~A & ~acc
            new1 = tl.where(A, nA1, tl.where(acc, x2, sim1))
            newf = tl.where(A, nfA, tl.where(acc, f2, f1))
            sim1 = tl.where(ok2, new1, sim1)
            f1 = tl.where(ok2, newf, f1)
            # shrink: sim1 moves first, its value is computed if a call is left
            ss = sim0 + 0.5 * (sim1 - sim0)
            sim1 = tl.where(shrink, ss, sim1)
            ok3 = shrink & (ncalls < 200)
            fs = _spline_dist(ss, px, py, t, knots_ptr, coef_ptr, itab_ptr, itabn, nseg, period, istep, maxk, maxs, maxtab, ok3)
            f1 = tl.where(ok3, fs, f1)
            ncalls = ncalls + ok3.to(tl.int32)
            done_ok = ok2 & (~shrink | ok3)
            it = it + done_ok.to(tl.int32)
            # sort (argsort is stable for two values)
            sw = act & (f1 < f0)
            a, fa = tl.where(sw, sim1, sim0), tl.where(sw, f1, f0)
            sim1, f1 = tl.where(sw, sim0, sim1), tl.where(sw, f0, f1)
            sim0, f0 = a, fa
            conv = (tl.abs(sim1 - sim0) <= xtol) & (tl.abs(f0 - f1) <= ftol)
            act = act & (ncalls < 200) & (it < 200) & ~conv
        tl.store(s_out + e, sim0, mask=m)
        tl.store(f_out + e, tl.minimum(f0, f1), mask=m)
    HAVE_TRITON = True
except Exception:          # no triton (CPU-only torch): the torch version below is used
    HAVE_TRITON = False


# ====================================================================================== nearest-point helpers
def _chunks_by_size(n_per_env, chunk):
    '''env indices sorted by their track's point count, in chunks (little padding per chunk)'''
    order = torch.argsort(n_per_env)
    return [order[i:i + chunk] for i in range(0, order.numel(), chunk)]


def _use_kernel(t):
    return HAVE_TRITON and t.device.type == 'cuda'


def nearest_segment(points, n_pts, tid, px, py, chunk=2048):
    '''track/utils.nearest_point_on_trajectory on every env: (segment index, t) of the nearest point on the polyline
    points[tid, :n_pts] (n_pts - 1 segments); with the GPU kernel t is not computed (None)'''
    N = px.numel()
    if _use_kernel(px) and N > 0:
        out = torch.empty(N, dtype=torch.int64, device=px.device)
        _nearest_kernel[(N,)](out, px.contiguous(), py.contiguous(), tid.contiguous(), points, n_pts, points.shape[1],
                              SEG=1, BLOCK=256, enable_fp_fusion=False)
        return out, None
    seg = torch.zeros(N, dtype=torch.int64, device=px.device)
    tt = torch.zeros(N, dtype=F64, device=px.device)
    nseg_env = n_pts[tid] - 1
    for idx in _chunks_by_size(nseg_env, chunk):
        m = int(nseg_env[idx].max())
        P = points[tid[idx], :m + 1]                        # [n, m+1, 2]
        a, d = P[:, :-1], P[:, 1:] - P[:, :-1]
        l2 = d[..., 0] ** 2 + d[..., 1] ** 2
        qx, qy = px[idx, None] - a[..., 0], py[idx, None] - a[..., 1]
        t = (qx * d[..., 0] + qy * d[..., 1]) / l2
        t = t.clamp(0.0, 1.0)
        ex, ey = qx - t * d[..., 0], qy - t * d[..., 1]
        dist = torch.sqrt(ex * ex + ey * ey)
        valid = torch.arange(m, device=px.device)[None, :] < nseg_env[idx, None]
        dist = torch.where(valid, dist, torch.full_like(dist, float('inf')))
        k = torch.argmin(dist, dim=1)
        seg[idx] = k
        tt[idx] = t.gather(1, k[:, None])[:, 0]
    return seg, tt


def nearest_point(xy, n, tid, px, py, chunk=2048):
    '''index of the nearest point of xy[tid, :n] (cKDTree query) for every env'''
    N = px.numel()
    if _use_kernel(px) and N > 0:
        out = torch.empty(N, dtype=torch.int64, device=px.device)
        _nearest_kernel[(N,)](out, px.contiguous(), py.contiguous(), tid.contiguous(), xy, n, xy.shape[1],
                              SEG=0, BLOCK=256, enable_fp_fusion=False)
        return out
    out = torch.zeros(N, dtype=torch.int64, device=px.device)
    n_env = n[tid]
    for idx in _chunks_by_size(n_env, chunk):
        m = int(n_env[idx].max())
        P = xy[tid[idx], :m]
        d2 = (P[..., 0] - px[idx, None]) ** 2 + (P[..., 1] - py[idx, None]) ** 2
        valid = torch.arange(m, device=px.device)[None, :] < n_env[idx, None]
        d2 = torch.where(valid, d2, torch.full_like(d2, float('inf')))
        out[idx] = torch.argmin(d2, dim=1)
    return out


def py_floordiv(a, b):
    '''Python float a // b (CPython float_divmod), used by f110_env's step-limit check'''
    mod = torch.fmod(a, b)
    div = (a - mod) / b
    fl = torch.floor(div)
    return torch.where(div - fl > 0.5, fl + 1.0, fl)


# ====================================================================================== the batched environment
class GpuF1Env:
    '''
        n_envs environments of F1Wrapper(sim_mode='train', obs_noise=True) + f1tenth_gym on one device.

        args:         task args (train_il_s2r.get_args([]): task yaml + dynamic.yaml)
        families:     {family name: [track paths]} (training_mix families, or {'all': paths})
        env_family:   [n_envs] family index per env (order of `families`), like the per-family PPO workers
        reward:       {'PROGRESS_COEFF': .., ...} (train_ppo_s2r.env_config without the track keys)
        mode:         'train' (sim2real ranges, noise) or 'eval' (nominal values; obs_noise=False for an exact check)
    '''

    # the same class constants as utils/env.py F1Wrapper (rewards default to 0 there; env_config sets them)
    PROGRESS_COEFF, COLLISION_COST, STEER_RATE_COST, TIME_COST = 10.0, 10.0, 0.0, 0.0
    WALL_COST, WALL_MARGIN, LAT_COST, LAT_GRIP_SHARE = 0.0, 0.30, 0.0, 0.8
    LAP_BONUS, LAP_BONUS_REF_SCALE, LAP_BONUS_SKIP_FIRST, LAP_BONUS_SIGNED = 0.0, 1.0, False, False
    SLIP_COST, SLIP_FREE = 0.0, 0.20       # (12/10) opt-in drift suppression: per step x (|body slip| - free) [rad]
    PACE_REWARD, PACE_SLACK, PACE_FLOOR = 0.0, 1.12, 0.25        # (12/09, from the teammate's 12/07 ppo-loc) dense lap-time reward
    STRAIGHT_STEER_COST, STRAIGHT_EMA_TIME, STRAIGHT_BACK, STRAIGHT_ENTRY_RESET, STRAIGHT_CURV = 0.0, 0.5, 0.0, False, 0.05
    BAY_COST, BAY_MARGIN, LINE_COST, LINE_MARGIN, LINE_CAP = 0.0, 0.10, 0.0, 0.20, 0.5
    LINE_REF, REF_COST, REF_TOL, REF_CAP = '', 6.0, 0.05, 0.4     # (12/16) yaml with optimized lateral offsets (configs/task/line_ref_1216.yaml); '' = off
    LINE_CORNER_V = 0.0      # (12/07) > 0: race-line cost only where the plan speed is below this (corners)
    SPEED_DEFICIT_COST, SPEED_DEFICIT_SHARE, STRAIGHT_V_REF = 0.0, 0.85, 0.0
    # (12/06) extra time cost per step while the race-line plan speed at the car is below CORNER_V [m/s]: the time
    # through hairpins / S-bends (entry braking, apex, exit up to CORNER_V) costs more than on straights
    CORNER_TIME_COST, CORNER_V, CORNER_V_MIN = 0.0, 4.0, 0.0   # (CORNER_V_MIN: skip the steering-limited hairpins)
    # (12/13) the car's VESC (sensorless) judders when it pulls away below ~1.5 m/s and faults when braking there (12/13
    # car: near-stops in hairpins -> 0.6-1.0 m/s -> judder + fault 4): LOW_SPEED_COST per step x (LOW_SPEED_V - speed)
    # while slower than LOW_SPEED_V, after the first LOW_SPEED_T s of an episode (standing starts). 0 = off
    LOW_SPEED_COST, LOW_SPEED_V, LOW_SPEED_T = 0.0, 1.3, 1.5
    # (12/15 debate r58/r59) the car's VESC cuts out (ABS_OVER_CURRENT) when the policy steps its speed command down hard while the car
    # is at 2.5-3.5 m/s (above the car's slew_low_v 2.5, nothing limits the step there; 12/15: 249 / 247 faulted, 91 never steps).
    # SPEED_STEP_COST per step x max(0, fall of the RAW policy speed command in this step - SPEED_STEP_RATE x dt) while
    # SPEED_STEP_VLO < speed < SPEED_STEP_VHI (after the first 0.3 s of an episode). 0 = off
    SPEED_STEP_COST, SPEED_STEP_RATE, SPEED_STEP_VLO, SPEED_STEP_VHI = 0.0, 5.0, 2.5, 3.6
    # (12/13) VESC fault model (the car: ABS_OVER_CURRENT when it brakes at 1.0-2.0 m/s, the motor is then off ~1.5 s: no drive,
    # no brake; 12/13 evening 12 faults, a crash with no brakes at 7.8 m/s). A drive -> brake switch below VESC_FAULT_V cuts the
    # motor with probability VESC_FAULT_P for VESC_CUT_T s (the car coasts); below VESC_WEAK_V the drive accel is x VESC_WEAK_ACC
    # (sensorless judder pulling away). 0 = off
    VESC_FAULT_P, VESC_FAULT_V, VESC_CUT_T, VESC_WEAK_V, VESC_WEAK_ACC = 0.0, 2.0, 1.5, 1.5, 1.0
    # (12/13) NO BRAKING BELOW NOBRAKE_V [m/s] (car: agent_node nobrake_below, same rule): a speed command below the speed
    # while slower than NOBRAKE_V becomes 'coast' (speed - 0.02), unless it is below NOBRAKE_MIN_CMD (a deliberate stop).
    # The car's fault 4 comes from braking at 1.0-2.0 m/s; the car's fast hairpin speed is >= ~1.8 m/s anyway. 0 = off
    NOBRAKE_V, NOBRAKE_MIN_CMD = 0.0, 0.6
    # (12/13) gentle braking onset at low speed (car: agent_node slew_low_down / slew_low_v, same rule): below SLEW_LOW_V the
    # speed command may fall at most SLEW_LOW_DOWN m/s per s. 12/13 + 12/11 car: drive->brake switches at 0.5-2.5 m/s faulted
    # 0.5 % with command drops <= 7 m/s^2 vs 4.6 % above. 0 = off
    SLEW_LOW_DOWN, SLEW_LOW_V = 0.0, 2.5
    # (12/15, debate r98/r99) VESC cut-out guard, same as the car agent_node: SLEW_LOW_CMD -> the low-speed fall limit uses
    # min(speed, previous command); BRAKE_ONSET_RATE [m/s^2] for BRAKE_ONSET_T [s] after a braking onset (command < speed - 0.3 after not
    # braking), at any speed (not for a 0 command). 0 / False = off
    SLEW_LOW_CMD, BRAKE_ONSET_RATE, BRAKE_ONSET_T, BRAKE_ONSET_VMAX = False, 0.0, 0.2, 4.0   # onset limit only below VMAX
    # (12/15) H2H: the car agent_node h2hClamp caps the SPEED COMMAND at the planner's safe-following speed (active mode); True = same
    # hard cap in the sim (GpuH2HEnv pace_cap from the last preview), False = preview only (soft, what the policy may ignore)
    H2H_HARD_CAP = False
    # (12/15 r112/r113) spawn filter for narrow courses (final shortcut): centreline starts whose car footprint (+ START_FREE_MARGIN)
    # touches a wall are re-drawn (up to 12 times) and the heading uses a smoothed tangent (i +- 5 points). False = old behaviour.
    START_FREE_CHECK, START_FREE_MARGIN = False, 0.08
    # (12/15 user idea, debate r82/r83) car-side speed FLOOR while the steering command is near full lock (|cmd steer| >= LOCK_CMD):
    # the speed command is raised to LOCK_VFLOOR (sim 91: 1.8 -> 80.22 s 31/32, 2.0 -> 80.75 30/32, >= 2.2 -> 0/32). 0 = off.
    LOCK_VFLOOR, LOCK_CMD = 0.0, 0.88
    # (12/14) measured car speed loop (12/08-12/14 logs, dv/dt = k * (cmd - v)): pulling away from low speed is weak
    # (sensorless FOC at low ERPM): k ~0.1-0.6 /s below 1.5 m/s, 0.6-1.9 at 1.5-2, 0.9-3.3 at 2-2.5, braking ~5.5 /s.
    # LOWV_ACC on: below LOWV_ACC_V[-1] the accelerating gain follows LOWV_ACC_K (x a per-episode scale drawn from
    # LOWV_ACC_SCALE in training, 1 in eval), braking gain LOWV_BRAKE_K. Off (0) = the symmetric speed_gain as before.
    LOWV_ACC, LOWV_BRAKE_K = 0, 5.5
    # (12/14) longitudinal load transfer scale (x h): the car's full-lock radius GROWS ~10-15 % while braking (12/11-12/14
    # logs, 5 sessions), the sim's shrank to 0.2-0.8 m (front loaded by a*h -> spins on entry, the policy learned to rely on
    # it and nearly stops on the car). LOADX_BRAKE 0 + LOADX_ACC 0.55 (h 0.074 -> 0.04) match the car's brake / steady /
    # accel radii. 1, 1 = as before.
    LOADX_BRAKE, LOADX_ACC = 1.0, 1.0
    # (12/14 17:40) LOADX_LEFT_ONLY: the braking factor applies only while steering LEFT (x[:,2] > 0); right turns keep 1.0.
    # Whole-lap sections of 91 on Qualify1213 vs the car (1427/1522): loadx_brake 0 everywhere = C0 / C2 (right / S) far too slow
    # (5.45 / 2.18 s vs car 4.36 / 1.70), the old sim = the LEFT hairpins C1 / C3 too fast (1.68 / 1.64 vs car 1.94 / 1.78).
    LOADX_LEFT_ONLY = False
    # (12/14 15:50) per-episode braking load scale in training, uniform [LOADX_BRAKE_MIN, LOADX_BRAKE] (None = fixed):
    # the car's braking full-lock radius grows over a session (0.95 -> 1.2-1.3 m at 1.3-2.6 m/s, run 1522, 20 laps;
    # -0.4..-0.5 here) while the non-braking radius stays. Eval: LOADX_BRAKE.
    LOADX_BRAKE_MIN = None
    # (12/15 5090, VARIANT-FLB, team NEWS 01:30 — not car-verified) FRONT friction circle under braking: a share of the braking
    # force acts on the FRONT tyres (the car is 4WD), so at full lock (front lateral force saturated) braking costs lateral grip
    # -> the braking radius grows only near lock (the car: 0.88-1.01 m steady -> 0.95-1.26 m braking). 0 = off (default, no RNG
    # draw); FRONT_FC_BRAKE_MIN not None = per-episode uniform [MIN, FRONT_FC_BRAKE] in training, FRONT_FC_BRAKE in eval.
    FRONT_FC_BRAKE, FRONT_FC_BRAKE_MIN = 0.0, None
    LOWV_ACC_V = (0.75, 1.25, 1.75, 2.25, 3.0)
    LOWV_ACC_K = (0.35, 0.6, 1.2, 2.0, 3.9)
    LOWV_ACC_SCALE = (0.5, 1.8)
    STRAIGHT_HEADING_COST, STRAIGHT_OFFSET_COST, LAT_ACC_MODE = 0.0, 0.0, 'yaw_proxy'
    STUCK_TIME, STUCK_DIST, BACKWARD_DIST = 0.0, 0.5, 2.0
    HARD_PROB, HARD_FRAC = 0.0, 0.4
    WORST_END = {'steer_delay': 1, 'speed_delay': 1, 'a_max': 0, 'a_brake': 0, 'mu_scale': 0, 'noise_scale': 1,
                 'speed_gain': 0, 'csf_scale': 0, 'speed_cmd_scale': 1,
                 'steer_scale_left': 0, 'steer_scale_right': 0, 'steer_left_max': 0, 'steer_right_max': 0,
                 'loc_yaw_jitter': 1, 'csf_scale_left': 0, 'rear_fc_brake': 1, 'rear_fc_drive': 1, 'yaw_inertia': 1, 'csr_scale': 0}
    START_MAX_HEADING, START_MAX_OFFSET = 0.15, 0.5
    TRAIN_START_MIX = (('center', 0.25), ('raceline', 0.25), ('random', 0.5))
    # (12/14 debate r26/r27) CAR-DERIVED HAIRPIN STARTS: in training, on tracks whose file name starts with CAR_START_TAG, a
    # fraction CAR_START_P of the resets start from a recorded car state at a hairpin minimum (npz CAR_STARTS: x, y, yaw, v,
    # delta in the course's map frame; jitter 3 cm / 2 deg / 0.1 m/s) -> the policy practises the car's real apex state
    # (off-line, heading lagging, 1-1.6 m/s) instead of only on-line approach starts.
    CAR_STARTS, CAR_START_P, CAR_START_TAG = '', 0.0, 'Q14F'
    PRIV_DIM = 15
    MAX_DELAY = 16            # steering / speed delay ring buffers [steps]

    # LiDAR (f1tenth_gym ScanSimulator2D defaults used by RaceCar: 1080 beams, fov 4.7)
    NUM_BEAMS, FOV, THETA_DIS, EPS, MAX_RANGE = 1080, 4.7, 2000, 0.0001, 30.0
    TTC_THRESH = 0.005

    def __init__(self, args, families, env_family, n_envs, device, reward=None, mode='train', obs_noise=True,
                 seed=0, bank=None, workers=16, lidar_chunk=1 << 22):
        from utils.observation import get_obs_config, get_kick_config, get_slew_config
        from utils.preview import get_preview_config
        self.device = dev = torch.device(device)
        self.N = N = int(n_envs)
        self.mode, self.obs_noise = mode, bool(obs_noise)
        # (12/08) mode 'mixed' (evaluation in one batch): worst_mask [N] bool, True = worst-case car, False = nominal
        # car (as mode 'eval'); set it before reset()
        self.worst_mask, self._wm = None, None
        self.gen = torch.Generator(device=dev)
        self.gen.manual_seed(int(seed))
        self.lidar_chunk = int(lidar_chunk)
        for k, v in (reward or {}).items():
            setattr(self, k, v)
        if args.get('model', 'st') != 'st' or args.get('integrator', 'rk4') != 'rk4':
            raise ValueError('gpu_sim: only the ST model with RK4 (configs/task/dynamic.yaml)')
        if list(args.control_input) != ['speed', 'steering_angle']:
            raise ValueError('gpu_sim: only control_input [speed, steering_angle]')
        # ---- config (as F1Wrapper.__init__)
        self.dt = float(args.timestep)
        self.max_speed, self.min_speed, self.max_steer = float(args.max_speed), float(args.min_speed), float(args.max_steer)
        self.laps = int(args.get('laps', 1))
        self.obs_dim = int(args.obs_dim)
        self.obs_cfg = get_obs_config(args)
        self.kick = get_kick_config(args)
        self.s2r = dict(args.get('sim2real', None) or {})
        self.slew = get_slew_config(self.s2r)
        # (12/05) the car's braking-side jerk limit (utils/observation.apply_speed_jerk on gpu-sim-car, agent yaml
        # speed_jerk) and skipped control steps: on the car the policy runs only when the localization is done with a
        # scan (23-26 of 40 per second on 12/03-12/04); a skipped step keeps the previous command and pushes no history
        self.speed_jerk = float(self.s2r.get('speed_jerk', 0.0) or 0.0)
        # (12/10) share of TRAINING episodes with the jerk limit off (car 12/10: speed_jerk 0 laps 0.1-0.25 s faster; the
        # race config may run either): 0 = every episode as speed_jerk (default, no extra random draw)
        self.jerk_off_prob = float(self.s2r.get('speed_jerk_off_prob', 0.0) or 0.0)
        # (12/05) share of training episodes that start on the race line 1.5-6 m before a tight corner (R < 1.25 m),
        # already moving at approach_speed x the plan speed there: more practice where the lap time is lost
        self.approach_p = float(self.s2r.get('approach_start_prob', 0.0) or 0.0) if mode == 'train' else 0.0
        self.approach_speed = tuple(float(x) for x in self.s2r.get('approach_speed', (0.6, 1.0)))
        self._approach = None
        self.hold_prob = float(self.s2r.get('action_hold_prob', 0.0) or 0.0) if mode == 'train' else \
            float(self.s2r.get('action_hold_prob_eval', 0.0) or 0.0)
        self.sl_cfg = dict(args.get('speed_limit', None) or {})
        self.expert_cfg = dict(args.get('expert_plan', {}) or {})
        self.reward_geometry = dict(args.get('reward_geometry', {}) or {})
        self.preview_cfg = self.obs_cfg['preview']
        self.base_max_episode_steps = int(args.max_episode_steps)
        if not self.s2r.get('generated_tracks', False) and mode != 'eval':
            raise ValueError('gpu_sim: needs sim2real.generated_tracks')
        p = dict(mu=float(args.mu), C_Sf=float(args.C_Sf), C_Sr=float(args.C_Sr), lf=float(args.length_f),
                 lr=float(args.length_r), h=float(args.h), m=float(args.m), I=float(args.I), s_min=float(args.s_min),
                 s_max=float(args.s_max), sv_min=float(args.sv_min), sv_max=float(args.sv_max),
                 v_switch=float(args.v_switch), a_max=float(args.a_max), v_min=float(args.v_min), v_max=float(args.v_max),
                 width=float(args.width), length=float(args.length), lidar_pos_offset=float(args.lidar_pos_offset),
                 front_overhang=args.get('front_overhang', None))
        self.P = p
        # ---- tracks
        self.family_names = list(families)
        paths = []
        self.fam_tracks = []
        for name in self.family_names:
            ids = []
            for q in families[name]:
                q = os.path.abspath(q)
                if q not in paths:
                    paths.append(q)
                ids.append(paths.index(q))
            self.fam_tracks.append(torch.as_tensor(ids, dtype=torch.int64, device=dev))
        line_cfg = None
        if not self.preview_cfg['enabled']:
            line_cfg = get_preview_config({'track_preview': {'enabled': True}})    # F1Wrapper._line_ref without a preview
        self._line_cfg = line_cfg
        self.bank = bank if bank is not None else GpuTrackBank(paths, self.preview_cfg if self.preview_cfg['enabled'] else None,
                                                               line_cfg, dev, workers=workers)
        if bank is not None and bank.paths != paths:
            raise ValueError('gpu_sim: the given track bank has other tracks')
        self.line = self.bank.pv if self.preview_cfg['enabled'] else self.bank.ln
        self.env_family = torch.as_tensor(env_family, dtype=torch.int64, device=dev)
        self.fam_p = [None] * len(self.family_names)      # sampling probabilities per family (None = uniform)
        # ---- LiDAR constants (RaceCar.__init__ / ScanSimulator2D.__init__)
        nb, fov = self.NUM_BEAMS, self.FOV
        inc = fov / (nb - 1)
        self.theta_index_increment = self.THETA_DIS * inc / (2.0 * np.pi)
        theta_arr = np.linspace(0.0, 2 * np.pi, num=self.THETA_DIS)
        self.sines = torch.as_tensor(np.sin(theta_arr), dtype=F64, device=dev)
        self.cosines_tab = torch.as_tensor(np.cos(theta_arr), dtype=F64, device=dev)
        scan_angles, cosines, side = np.zeros(nb), np.zeros(nb), np.zeros(nb)
        dist_sides = p['width'] / 2.0
        front = (p['lf'] + p['front_overhang']) if p['front_overhang'] is not None else p['length'] / 2.0 + (p['lf'] - p['lr']) / 2.0
        dist_fr = front - p['lidar_pos_offset']
        dist_re = (p['length'] - front) + p['lidar_pos_offset']
        for i in range(nb):
            angle = -fov / 2.0 + i * inc
            scan_angles[i] = angle
            cosines[i] = np.cos(angle)
            if angle > 0:
                if angle < np.pi / 2:
                    side[i] = min(dist_sides / np.sin(angle), dist_fr / np.cos(angle))
                else:
                    side[i] = min(dist_sides / np.cos(angle - np.pi / 2.0), dist_re / np.sin(angle - np.pi / 2.0))
            else:
                if angle > -np.pi / 2:
                    side[i] = min(dist_sides / np.sin(-angle), dist_fr / np.cos(-angle))
                else:
                    side[i] = min(dist_sides / np.cos(-angle - np.pi / 2), dist_re / np.sin(-angle - np.pi / 2))
        self.ttc_cos = torch.as_tensor(cosines, dtype=F64, device=dev)
        self.ttc_side = torch.as_tensor(side, dtype=F64, device=dev)
        self.beam_i = torch.arange(nb, dtype=F64, device=dev)
        self.lidar_consts = torch.as_tensor([self.theta_index_increment, float(self.THETA_DIS), self.EPS, self.MAX_RANGE],
                                            dtype=F64, device=dev)
        # LiDAR bins (utils/lidar.py process_scan)
        lc = self.obs_cfg['lidar']
        if lc['pooling'] != 'min':
            raise ValueError('gpu_sim: only lidar.pooling min')
        edges = lc['edges'] if lc['edges'] is not None else np.linspace(0, 1080, lc['num_beams'] + 1).astype(int)
        self.bin_of_beam = torch.as_tensor(np.repeat(np.arange(len(edges) - 1), np.diff(edges)), device=dev)
        self.n_bins = len(edges) - 1
        # footprint points (utils/env.py footprint_in_wall)
        fr = p['lf'] + float(p.get('front_overhang') or 0.10)
        rr = p['length'] - fr
        hw = p['width'] / 2.0
        pts = [(u, v) for u in (fr, 0.0, -rr) for v in (-hw, hw)] + [(fr, 0.0), (-rr, 0.0)]
        self.fp_u = torch.as_tensor([q[0] for q in pts], dtype=F64, device=dev)
        self.fp_v = torch.as_tensor([q[1] for q in pts], dtype=F64, device=dev)
        self.H_hist = self.obs_cfg['history']['length']
        self._alloc()

    # ------------------------------------------------------------------ state
    def _alloc(self):
        N, dev = self.N, self.device
        z64 = lambda *s: torch.zeros((N,) + s, dtype=F64, device=dev)
        zb = lambda: torch.zeros(N, dtype=torch.bool, device=dev)
        zi = lambda: torch.zeros(N, dtype=torch.int64, device=dev)
        self.tid = zi()
        self.state = z64(7)                       # [x, y, steer, v, yaw, yaw rate, slip]
        self.accel, self.sv = z64(), z64()        # last applied controls (RaceCar.accel / steer_angle_vel)
        self.a_lim = z64()                        # a_max the physics used this step (a_brake switching)
        self.lowv_scale = z64() + 1.0               # (12/14) LOWV_ACC per-episode scale
        self.loadx_b = z64() + float(self.LOADX_BRAKE)  # (12/14) per-episode braking load scale
        self.fcf_b = z64() + float(self.FRONT_FC_BRAKE)  # (12/15 VARIANT-FLB) front share of the braking force
        # episode parameters
        for k in ('steer_left_max', 'steer_right_max', 'scale_l', 'scale_r', 'a_acc', 'a_brake', 'mu', 'C_Sf', 'C_Sf_L',
                  'speed_gain', 'speed_cmd_scale', 'speed_cap', 'speed_scale', 'n_std', 'n_drop', 'n_short', 'n_long',
                  'ref_lap'):
            setattr(self, k, z64())
        self.has_brake = zb()
        self.steer_delay, self.speed_delay, self.rot_beams = zi(), zi(), zi()
        self.hard = zb()
        self.fixed_cap = torch.full((N,), float('nan'), dtype=F64, device=dev)
        self.steer_q = z64(self.MAX_DELAY)
        self.speed_q = z64(self.MAX_DELAY)
        self.q_pos = zi()
        # command state
        self.hist = torch.zeros(N, max(self.H_hist, 1), 2, dtype=F32, device=dev)
        self.last_action, self.prev_cmd = z64(2), z64(2)
        self.prev_speed_cmd, self.has_prev_speed = z64(), zb()
        self.braking_, self.brake_t_ = zb(), z64()                 # (12/15) braking-onset state
        self.cut_until, self.prev_drive = z64(), zb()          # (12/13) VESC fault model
        self.prev_speed_rate, self.prev_steer_out, self.prev_speed_out = z64(), z64(), z64()
        self.jerk_on = torch.ones(N, dtype=torch.bool, device=dev)       # (12/10) per episode, see jerk_off_prob
        # (12/10) rear-wheel-drive friction circle (opt-in, s2r rear_fc_brake / rear_fc_drive [0..1]): the car brakes and
        # drives through the REAR tires only, so the rear lateral capacity is sqrt((1.15 mu F_zr)^2 - (fc m a)^2)
        self.fc_on = ('rear_fc_brake' in self.s2r) or ('rear_fc_drive' in self.s2r)
        self.fc_b, self.fc_d = z64(), z64()
        # (12/16) yaw inertia scale per episode (opt-in, s2r yaw_inertia): the car logs give 3-4x the gym value (0.047 -> 0.15-0.20 kg m^2,
        # docs/SHORTCUT_TRACKER_1216.md in ad_carnext): the sim car rotated into corners faster than the real one
        self.iz_on = 'yaw_inertia' in self.s2r
        self.iz = torch.ones(N, dtype=F64, device=dev)
        # (12/16 GPT r165, car logs 1335 / 1422) wheel slip of the speed OBSERVATION: kappa = slip_brake x deceleration - slip_drive x acceleration
        # [per m/s^2], lag slip_tau: wheel / ground speed was 0.62-0.85 while braking into the s 8 hairpin, so the policy believed it was slow
        self.slip_on = 'slip_brake' in self.s2r
        self.kap, self.kb_, self.kd_ = torch.zeros(N, dtype=F64, device=dev), torch.zeros(N, dtype=F64, device=dev), torch.zeros(N, dtype=F64, device=dev)
        self.csr_on = 'csr_scale' in self.s2r                    # rear cornering stiffness scale (car fit 6.33 / 5.456 = 1.16)
        self.csr = torch.ones(N, dtype=F64, device=dev)
        self.pn_w = torch.zeros(N, dtype=F64, device=dev)        # PROC_NOISE: slow steering offset state
        self.weak_p = float(self.s2r.get('weak_ep_prob', 0.0) or 0.0) if self.mode == 'train' else 0.0    # (12/16, 5090 answer B) share of WEAK days:
        self.cdrag = torch.ones(N, dtype=F64, device=dev)        # ... braking limit x weak_brake AND cornering drag x weak_drag (the case the fast models fail)
        if self.s2r.get('steer_rate_max') is not None:           # steering rate limit of the car fit (3.62 rad/s, gym 2.65)
            self.P['sv_min'], self.P['sv_max'] = -float(self.s2r['steer_rate_max']), float(self.s2r['steer_rate_max'])
        # episode progress
        self.current_time, self.max_steps = z64(), zi()
        self.s, self.ey, self.yaw_frenet, self.delta_s = z64(), z64(), z64(), z64()
        self.progress, self.elapsed, self.n_laps, self.last_lap = z64(), z64(), zi(), z64()
        self.success, self.stuck, self.collision = zb(), zb(), zb()
        self.stuck_p, self.stuck_t, self.max_progress = z64(), z64(), z64()
        self.steer_ema, self.straight_prev = z64(), zb()
        self.pv_now, self.pv_prev = torch.ones(N, dtype=torch.bool, device=dev), torch.ones(N, dtype=torch.bool, device=dev)
        self.line_hint, self.has_hint = zi(), zb()
        self.min_wall, self.lat_acc = z64(), z64()
        # localization noise (utils/preview.py LocalizationNoise)
        self.loc_off, self.loc_jump = z64(3), z64(2)
        self.jump_left, self.lost_left = z64(), z64()
        self.along_left, self.along_d = z64(), z64()      # (12/15) along-track localisation offset events
        self.lost_ep, self.full_lost = zb(), zb()
        self.yaw_jit = z64()      # 12/08 per-episode scale of the turn-rate dependent heading jitter (0 = off)

    # ------------------------------------------------------------------ random helpers
    def _u(self, n, lo=0.0, hi=1.0):
        return lo + (hi - lo) * torch.rand(n, dtype=F64, device=self.device, generator=self.gen)

    def _normal(self, *shape, dtype=F64):
        return torch.randn(*shape, dtype=dtype, device=self.device, generator=self.gen)

    def _rand(self, key, default, n, hard):
        '''F1Wrapper._rand for n envs (hard: [n] bool)'''
        if self.mode == 'train' and key in self.s2r:
            lo, hi = (float(x) for x in self.s2r[key])
            lo_t = torch.full((n,), lo, dtype=F64, device=self.device)
            hi_t = torch.full((n,), hi, dtype=F64, device=self.device)
            if key in self.WORST_END:
                span = (hi - lo) * self.HARD_FRAC
                if self.WORST_END[key] == 1:
                    lo_t = torch.where(hard, hi - span, lo_t)
                else:
                    hi_t = torch.where(hard, lo + span, hi_t)
            return lo_t + (hi_t - lo_t) * self._u(n)
        if self.mode == 'worst' and key in self.s2r and key in self.WORST_END:
            return torch.full((n,), float(self.s2r[key][self.WORST_END[key]]), dtype=F64, device=self.device)
        nom = torch.full((n,), float(self.s2r.get(f'{key}_nominal', default)), dtype=F64, device=self.device)
        if self.mode == 'mixed' and key in self.s2r and key in self.WORST_END:
            return torch.where(self._wm, torch.full((n,), float(self.s2r[key][self.WORST_END[key]]), dtype=F64, device=self.device), nom)
        return nom

    # ------------------------------------------------------------------ track rotation (12/05)
    def swap_tracks(self, families, workers=4):
        '''replace the track set (same family names, e.g. the next slice of every family when not all tracks fit on
        the GPU): the old bank is freed first. Every env must be reset afterwards (reset()), and track weights set
        again (set_track_weights: they are per track).'''
        from utils.gpu_sim import GpuTrackBank as _Bank
        if list(families) != self.family_names:
            raise ValueError(f'swap_tracks: families {list(families)} != {self.family_names}')
        paths, fam_tracks = [], []
        for name in self.family_names:
            ids = []
            for q in families[name]:
                q = os.path.abspath(q)
                if q not in paths:
                    paths.append(q)
                ids.append(paths.index(q))
            fam_tracks.append(torch.as_tensor(ids, dtype=torch.int64, device=self.device))
        self.bank, self.line = None, None
        if self.device.type == 'cuda':
            torch.cuda.empty_cache()
        self.bank = _Bank(paths, self.preview_cfg if self.preview_cfg['enabled'] else None, self._line_cfg, self.device,
                          workers=workers)
        self.line = self.bank.pv if self.preview_cfg['enabled'] else self.bank.ln
        self.fam_tracks = fam_tracks
        self.fam_p = [None] * len(self.family_names)
        self._approach = None

    # ------------------------------------------------------------------ track sampling
    def set_track_weights(self, weights, default=1.0):
        '''F1Wrapper.set_track_weights for every family: {basename: weight}, unlisted tracks get `default`'''
        for f, ids in enumerate(self.fam_tracks):
            if weights is None:
                self.fam_p[f] = None
                continue
            w = torch.as_tensor([float(weights.get(self.bank.names[i], default)) for i in ids.tolist()],
                                dtype=F64, device=self.device)
            self.fam_p[f] = w / w.sum()

    def _sample_tracks(self, idx):
        out = torch.empty(idx.numel(), dtype=torch.int64, device=self.device)
        fam = self.env_family[idx]
        for f, ids in enumerate(self.fam_tracks):
            m = fam == f
            k = int(m.sum())
            if k == 0:
                continue
            if self.fam_p[f] is None:
                j = torch.randint(len(ids), (k,), device=self.device, generator=self.gen)
            else:
                j = torch.multinomial(self.fam_p[f], k, replacement=True, generator=self.gen)
            out[m] = ids[j]
        return out

    # ------------------------------------------------------------------ reset
    def reset(self, idx=None, tracks=None, poses=None, start_modes=None):
        '''reset the envs `idx` (all if None); returns (obs, priv) of those envs.
        tracks / poses ([n] track ids / [n, 3] poses) force them (equivalence check)'''
        dev = self.device
        if idx is None:
            idx = torch.arange(self.N, device=dev)
        n = idx.numel()
        if n == 0:
            return torch.zeros(0, self.obs_dim, dtype=F32, device=dev), torch.zeros(0, self.PRIV_DIM, dtype=F32, device=dev)
        train = self.mode == 'train'
        hard = (self._u(n) < self.HARD_PROB) if (train and self.HARD_PROB > 0) else torch.zeros(n, dtype=torch.bool, device=dev)
        self.hard[idx] = hard
        self._wm = (self.worst_mask[idx] if self.worst_mask is not None else torch.zeros(n, dtype=torch.bool, device=dev)) \
            if self.mode == 'mixed' else None
        # observation noise parameters
        if self.obs_noise:
            sr = self.obs_cfg['speed']['scale_range']
            self.speed_scale[idx] = self._u(n, float(sr[0]), float(sr[1]))
            lid = self.obs_cfg['lidar']
            if self.mode == 'worst':
                k = torch.full((n,), float(self.s2r.get('noise_scale', [1.0, 1.0])[self.WORST_END['noise_scale']]),
                               dtype=F64, device=dev)
            elif self.mode == 'mixed':
                ns = self.s2r.get('noise_scale', [1.0, 1.0])
                k = torch.where(self._wm, torch.full((n,), float(ns[self.WORST_END['noise_scale']]), dtype=F64, device=dev),
                                self._u(n, float(ns[0]), float(ns[1])))
            elif train and 'noise_scale' in self.s2r:
                k = self._rand('noise_scale', 1.0, n, hard)
            else:
                ns = self.s2r.get('noise_scale', [1.0, 1.0])
                k = self._u(n, float(ns[0]), float(ns[1]))
            self.n_std[idx] = lid['noise_std'] * k
            self.n_drop[idx] = lid['dropout_prob'] * k
            self.n_short[idx] = lid.get('spike_short_prob', 0.0) * k
            self.n_long[idx] = lid.get('spike_long_prob', 0.0) * k
            rot = lid.get('rotation_deg', 0.0)
            self.rot_beams[idx] = (torch.round(self._u(n, -rot, rot) / 0.25).to(torch.int64) if rot > 0
                                   else torch.zeros(n, dtype=torch.int64, device=dev))
        else:
            self.speed_scale[idx] = 1.0
        # track
        tid = tracks.to(dev) if tracks is not None else self._sample_tracks(idx)
        self.tid[idx] = tid
        # sim2real (F1Wrapper._apply_sim2real)
        P = self.P
        self.steer_left_max[idx] = torch.clamp(self._rand('steer_left_max', self.max_steer, n, hard), max=self.max_steer)
        self.steer_right_max[idx] = torch.clamp(self._rand('steer_right_max', self.max_steer, n, hard), max=self.max_steer)
        self.scale_l[idx] = self._rand('steer_scale_left', 1.0, n, hard)
        self.scale_r[idx] = self._rand('steer_scale_right', 1.0, n, hard)
        self.steer_delay[idx] = torch.round(self._rand('steer_delay', 0.0, n, hard) / self.dt).to(torch.int64)
        self.speed_delay[idx] = torch.round(self._rand('speed_delay', 0.0, n, hard) / self.dt).to(torch.int64)
        if int(self.steer_delay.max()) >= self.MAX_DELAY or int(self.speed_delay.max()) >= self.MAX_DELAY:
            raise ValueError('gpu_sim: delay longer than MAX_DELAY steps')
        a_acc = self._rand('a_max', P['a_max'], n, hard)
        self.a_acc[idx] = a_acc
        has_brake = 'a_brake' in self.s2r
        self.has_brake[idx] = has_brake
        self.a_brake[idx] = self._rand('a_brake', 0.0, n, hard) if has_brake else a_acc
        mu = torch.full((n,), P['mu'], dtype=F64, device=dev)
        if self.mode in ('train', 'worst') and 'mu_scale' in self.s2r:
            mu = mu * self._rand('mu_scale', 1.0, n, hard)
        elif self.mode == 'mixed' and 'mu_scale' in self.s2r:
            mu = torch.where(self._wm, mu * self._rand('mu_scale', 1.0, n, hard), mu)
        elif 'mu_scale_nominal' in self.s2r:                     # (12/16) evaluation at the nominal grip of the car fit (key new: old configs unchanged)
            mu = mu * float(self.s2r['mu_scale_nominal'])
        self.mu[idx] = mu
        self.speed_gain[idx] = self._rand('speed_gain', 10.0, n, hard) if 'speed_gain' in self.s2r else 10.0
        if self.LOADX_BRAKE_MIN is not None and self.mode == 'train':   # (12/14) braking load scale per episode
            self.loadx_b[idx] = self.LOADX_BRAKE_MIN + (self.LOADX_BRAKE - self.LOADX_BRAKE_MIN) * self._u(n).to(self.loadx_b.dtype)
        else:
            self.loadx_b[idx] = float(self.LOADX_BRAKE)
        if self.FRONT_FC_BRAKE > 0:                      # (12/15 VARIANT-FLB) no draw when off
            if self.FRONT_FC_BRAKE_MIN is not None and self.mode == 'train':
                self.fcf_b[idx] = self.FRONT_FC_BRAKE_MIN + (self.FRONT_FC_BRAKE - self.FRONT_FC_BRAKE_MIN) * self._u(n).to(self.fcf_b.dtype)
            else:
                self.fcf_b[idx] = float(self.FRONT_FC_BRAKE)
        if self.LOWV_ACC:                              # (12/14) per-episode low-speed pull-away strength (car day to day)
            lo_, hi_ = self.LOWV_ACC_SCALE
            self.lowv_scale[idx] = (lo_ + (hi_ - lo_) * self._u(n).to(self.lowv_scale.dtype)) if self.mode == 'train' else 1.0
        self.C_Sf[idx] = P['C_Sf'] * self._rand('csf_scale', 1.0, n, hard) if 'csf_scale' in self.s2r else P['C_Sf']
        # (12/08) front cornering stiffness in LEFT turns only (steer > 0): the car's left full-lock radius grows with
        # speed (LiDAR scan matching: 12/04 ~x0.85, 12/08 ~x0.55-0.65 at lock ~0.46), right turns unchanged
        self.C_Sf_L[idx] = (self.C_Sf[idx] * self._rand('csf_scale_left', 1.0, n, hard) if 'csf_scale_left' in self.s2r
                            else self.C_Sf[idx])
        self.speed_cmd_scale[idx] = self._rand('speed_cmd_scale', 1.0, n, hard) if 'speed_cmd_scale' in self.s2r else 1.0
        if 'loc_yaw_jitter' in self.s2r:   # (12/08) no draw when the key is absent: old configs keep their random stream
            self.yaw_jit[idx] = self._rand('loc_yaw_jitter', 0.0, n, hard)
        if self.jerk_off_prob > 0 and self.mode == 'train':     # (12/10) no draw when off: old random stream kept
            self.jerk_on[idx] = self._u(n) >= self.jerk_off_prob
        if 'rear_fc_brake' in self.s2r:                          # (12/10) no draw when the keys are absent
            self.fc_b[idx] = self._rand('rear_fc_brake', 0.0, n, hard)
        if 'rear_fc_drive' in self.s2r:
            self.fc_d[idx] = self._rand('rear_fc_drive', 0.0, n, hard)
        if self.iz_on:                                           # (12/16) no draw when the key is absent
            self.iz[idx] = self._rand('yaw_inertia', 1.0, n, hard)
        if self.csr_on:
            self.csr[idx] = self._rand('csr_scale', 1.0, n, hard)
        self.pn_w[idx] = 0.0
        if self.slip_on:                                         # (no draw when the key is absent)
            self.kap[idx] = 0.0
            self.kb_[idx] = self._rand('slip_brake', 0.0, n, hard)
            self.kd_[idx] = self._rand('slip_drive', 0.0, n, hard) if 'slip_drive' in self.s2r else 0.0
        if self.weak_p > 0:                                      # (no draw when off)
            wk = self._u(n) < self.weak_p
            lo, hi = (float(q) for q in self.s2r.get('weak_brake', (0.78, 0.90)))
            dl, dh = (float(q) for q in self.s2r.get('weak_drag', (0.1, 0.5)))
            self.a_brake[idx] = torch.where(wk, self.a_brake[idx] * (lo + (hi - lo) * self._u(n)), self.a_brake[idx])
            self.cdrag[idx] = torch.where(wk, dl + (dh - dl) * self._u(n), torch.ones_like(self.cdrag[idx]))
        lg_ = float(self.s2r.get('low_grip_ep_prob', 0.0) or 0.0) if self.mode == 'train' else 0.0
        if lg_ > 0:                                              # (12/16, 5090) DUSTY days: grip and front stiffness drop together (no draw when off)
            g_ = self._u(n) < lg_
            lo, hi = (float(q) for q in self.s2r.get('low_grip', (0.85, 0.95)))
            k_ = torch.where(g_, lo + (hi - lo) * self._u(n), torch.ones(n, dtype=F64, device=self.device))
            self.mu[idx] = self.mu[idx] * k_
            self.C_Sf[idx] = self.C_Sf[idx] * k_
            self.C_Sf_L[idx] = self.C_Sf_L[idx] * k_
        self.steer_q[idx] = 0.0
        self.speed_q[idx] = 0.0
        self.q_pos[idx] = 0
        # speed cap (F1Wrapper._sample_speed_cap)
        if not self.sl_cfg.get('enabled', False):
            cap = torch.full((n,), self.max_speed, dtype=F64, device=dev)
        elif train:
            unc = self._u(n) < float(self.sl_cfg.get('uncapped_prob', 0.0))
            rg = self.sl_cfg.get('range', [self.max_speed] * 2)
            cap = torch.where(unc, torch.full((n,), self.max_speed, dtype=F64, device=dev), self._u(n, float(rg[0]), float(rg[1])))
        else:
            cap = torch.full((n,), float(self.sl_cfg.get('nominal', self.max_speed)), dtype=F64, device=dev)
        fixed = self.fixed_cap[idx]                       # F1Wrapper.fixed_speed_cap (evaluation)
        cap = torch.where(torch.isfinite(fixed), fixed, cap)
        self.speed_cap[idx] = torch.clamp(cap, max=self.max_speed)
        self.hist[idx] = 0.0
        self.last_action[idx] = 0.0
        self.prev_cmd[idx] = 0.0
        self.has_prev_speed[idx] = False
        self.braking_[idx] = False
        self.brake_t_[idx] = 0.0
        self.cut_until[idx] = -1.0
        self.prev_drive[idx] = False
        self.prev_speed_rate[idx] = 0.0
        self.prev_steer_out[idx] = 0.0
        self.prev_speed_out[idx] = 0.0
        # start pose (F1Wrapper._start_pose)
        pose = poses.to(dev, F64) if poses is not None else self._start_pose(tid, start_modes)
        self.progress[idx] = 0.0
        self.elapsed[idx] = 0.0
        self.success[idx] = False
        self.n_laps[idx] = 0
        self.last_lap[idx] = 0.0
        self.stuck[idx] = False
        self.stuck_p[idx] = 0.0
        self.stuck_t[idx] = 0.0
        self.max_progress[idx] = 0.0
        self.steer_ema[idx] = 0.0
        self.straight_prev[idx] = False
        self.pv_now[idx] = True
        self.pv_prev[idx] = True
        self.has_hint[idx] = False
        # f110_env.reset: state from the pose, then one step with a zero action
        st = torch.zeros(n, 7, dtype=F64, device=dev)
        st[:, 0], st[:, 1], st[:, 4] = pose[:, 0], pose[:, 1], pose[:, 2]
        v0 = torch.zeros(n, dtype=F64, device=dev)
        if poses is None and getattr(self, '_start_v', None) is not None and self._start_v.numel() == n:
            v0 = torch.minimum(self._start_v, self.speed_cap[idx])          # (12/05) approach start: moving
            d0 = torch.clamp(self._start_delta, -self.max_steer, self.max_steer)
            st[:, 3], st[:, 2], st[:, 5] = v0, torch.where(v0 > 0, d0, torch.zeros_like(d0)), \
                torch.where(v0 > 0, v0 * torch.tan(d0) / (self.P['lf'] + self.P['lr']), torch.zeros_like(v0))
            mv = v0 > 0
            if bool(mv.any()):
                ii = idx[mv]
                self.prev_speed_cmd[ii] = v0[mv]
                self.has_prev_speed[ii] = True
                self.speed_q[ii] = v0[mv][:, None]
                self.steer_q[ii] = st[mv, 2][:, None]
                self.prev_steer_out[ii] = st[mv, 2]
                ns = ((v0[mv] - (self.max_speed + self.min_speed) / 2.0) / ((self.max_speed - self.min_speed) / 2.0)).to(F32)
                if self.H_hist > 0:
                    self.hist[ii, :, 1] = ns[:, None]
                self.last_action[ii, 1] = ns.double()
        self._start_v = None
        self.state[idx] = st
        self.accel[idx] = 0.0
        self.sv[idx] = 0.0
        self.current_time[idx] = 0.0
        L = self.bank.L[tid]
        if self.s2r.get('laps_steps', False):
            self.max_steps[idx] = (self.laps * L / 1.6 / self.dt).to(torch.int64) + 400
        else:
            self.max_steps[idx] = self.base_max_episode_steps
        self.a_lim[idx] = a_acc
        zero = torch.zeros(n, dtype=F64, device=dev)
        scan, coll = self._sim_step(idx, st[:, 2].clone(), v0)            # (12/05) moving starts keep their speed
        od = self._obs_dict(idx, scan)
        self.collision[idx] = coll
        if self.LAP_BONUS > 0:
            self.ref_lap[idx] = self._reference_laps(idx)
        else:
            self.ref_lap[idx] = float('nan')
        self.min_wall[idx] = float('inf')
        self.lat_acc[idx] = 0.0
        # _reset_pose
        s, ey, phi = self._frenet(tid, od['x'], od['y'], od['th'])
        self.s[idx], self.ey[idx], self.yaw_frenet[idx] = s, ey, phi
        self.delta_s[idx] = 0.0
        # _reset_preview: localization noise of this episode
        if self.preview_cfg['enabled'] and self.obs_noise:
            self._reset_loc_noise(idx)
        obs = self._get_obs(idx, od)
        return obs, self._privileged(idx)

    APPROACH_K, APPROACH_AHEAD = 0.8, (1.5, 6.0)      # [1/m], [m]

    def _approach_table(self):
        '''per track: preview-line indices 1.5-6 m before a point with |k| > APPROACH_K (CSR: start, count, flat)'''
        pv = self.bank.pv
        starts, counts, flat = [], [], []
        for t in range(int(pv['n'].numel())):
            n_t = int(pv['n'][t])
            k = pv['k'][t, :n_t].abs().cpu().numpy()
            ds = float(pv['ds'][t])
            a, b = int(round(self.APPROACH_AHEAD[0] / ds)), int(round(self.APPROACH_AHEAD[1] / ds))
            tight = k > self.APPROACH_K
            ok = np.zeros(n_t, bool)
            for d in range(a, b + 1):
                ok |= np.roll(tight, -d)
            ok &= ~tight
            ids = np.nonzero(ok)[0]
            win, w = self.s2r.get('approach_win'), float(self.s2r.get('approach_win_share', 0.5))
            if win:                                              # (12/16, 5090 + user: overfit the passage) share w of these starts at s0..s1 [m]
                # flat pairs: [s0, s1, s0', s1', ...] = several windows with equal weight (entry, inside, exit)
                ws = [np.arange(int(round(float(win[q]) / ds)), int(round(float(win[q + 1]) / ds)) + 1) for q in range(0, len(win), 2)]
                ws = [q[q < n_t] for q in ws]; ml = max(len(q) for q in ws)
                wi = np.concatenate([np.resize(q, ml) for q in ws if len(q)])
                if len(wi) and len(ids):
                    ids = np.concatenate([ids, np.resize(wi, max(len(wi), int(round(w / (1.0 - w) * len(ids)))))])
                elif len(wi):
                    ids = wi
            starts.append(len(flat)); counts.append(len(ids)); flat.extend(ids.tolist())
        dev = self.device
        self._approach = (torch.as_tensor(starts, dtype=torch.int64, device=dev),
                          torch.as_tensor(counts, dtype=torch.int64, device=dev),
                          torch.as_tensor(flat if flat else [0], dtype=torch.int64, device=dev))

    # (12/15 r114/r115, user: use BC too) pure-pursuit EXPERT on the preview race line (BC target for narrow courses like the final shortcut)
    EXPERT_LD = (0.7, 0.25, 0.7, 2.0)        # lookahead [m] = a + b * v, clamped to [lo, hi] (12/15 tuned: shortcut 24/32, long 31/32)
    EXPERT_V_SCALE = 0.5                      # x the preview plan speed (12/15 tuned; the expert is a BC teacher, PPO adds the pace)
    EXPERT_V_TIGHT, EXPERT_K_TIGHT = 0.9, 0.7    # speed cap within the window of a tight turn (|k| > K_TIGHT 1/m, e.g. the passage)
    EXPERT_WIN = 30                           # [line points] speed look-ahead window (~3 m)

    # (12/16 r118/r119) HYBRID: inside the lap-fraction window HYBRID_WIN = (lo, hi) of the race line the expert drives (the car's
    # geometric passage controller), with its own speed scale / tight-turn cap; the policy drives elsewhere. None = off.
    HYBRID_WIN, HYBRID_V_SCALE, HYBRID_V_TIGHT = None, 0.8, 1.5
    SECTION_CAPS, SECTION_WIN, SECTION_ABRAKE = (), 120, 3.5
    PROC_NOISE = ()                          # (12/16) process noise of the car, see _integrate_car; () = off
    WALL_SEC = ()                            # (12/16) ((lo, hi, margin [m], cost), ...) lap fractions: replaces WALL_MARGIN / WALL_COST there
    SECTION_FLOOR = ()                       # (12/16) section speed floors ((lo, hi, scale), ...) x plan braking envelope; () = off   # (12/16) section speed caps ((lo, hi, vmax), ...) lap fractions; () = off
    STEER_LEAD, STEER_LEAD_WIN = 0.0, None   # (12/16 r135) [s] steering-reversal lead inside a lap-fraction window (car steer_lead)
    PUSH_DV, PUSH_EPS, PUSH_STEER, PUSH_SCALE, PUSH_ABRAKE, PUSH_WIN = 0.0, -0.05, 0.6, 0.9, 3.5, 90   # (12/16) throttle floor, 0 = off; eps -0.05 = engage only on a positive speed demand (r123)
    CORNER_DRAG = 0.0                        # (12/16) cornering drag factor in _dyn (0 = old model, 1 = physical)
    EXPERT_STANLEY = None                    # (12/16) (k_e, k_psi, k_ff) Stanley tracker instead of pure pursuit; None = pure pursuit
    EXPERT_WALL = 0.0                        # (12/16) [m] corridor width below which the Stanley lateral error comes from the LiDAR walls
    EXPERT_NOISY = False                     # (12/16) expert steers from the noisy localized pose (car-like)
    EXPERT_DELAY = 0.0                       # (12/16) [s] steer from the pose predicted this far ahead (0 = old expert)
    EXPERT_INVERT = False                    # (12/16) inverting the linkage map made the expert WORSE (26/32 at 0.6 vs 30/32; all die at 0.75): the soft gain damps the 0.145 s steering delay
    HYBRID_A_BRAKE, HYBRID_BWIN = 3.5, 90
    # (12/16) PASSAGE TRACKER (utils/passage_tracker.py): the hybrid expert = an optimized trajectory through the shortcut + delay-aware
    # tracking, instead of the Stanley expert. HYBRID_TRACKER = tables npz ('' = off); it drives while the car's progress is inside
    # HYBRID_TRACKER_WIN [m] of the tables' lspr coordinate (past the lap end: + L), on tracks whose name starts with one of
    # HYBRID_TRACKER_TRACKS. HYBRID_TRACKER_EST: 0 = true state / delay / lock (training: cheap), 1 = the car's estimator from a noisy pose
    # (HYBRID_TRACKER_NOISE: correlated [m], white [m], correlated [deg], white [deg]) and the wheel speed. Independent of HYBRID_WIN.
    HYBRID_TRACKER, HYBRID_TRACKER_EST, HYBRID_TRACKER_WIN, HYBRID_TRACKER_TRACKS = '', 0, (21.0, 43.0), 'Final1215S,FSR'
    HYBRID_TRACKER_NOISE = (0.02, 0.02, 1.0, 1.0)
    HYBRID_ALAT = 0.0                        # (12/16) curvature-limited hybrid speed (car passage_alat 4.2); 0 = off   # (12/16) braking-distance-aware target: min_j sqrt(v_j^2 + 2 a d_j) over 9 m ahead

    def hybrid_mask(self):
        if self.HYBRID_WIN is None:
            return None
        pv = self.line
        i = nearest_point(pv['xy'], pv['n'], self.tid, self.state[:, 0], self.state[:, 1])
        fr = i.to(torch.float64) / pv['n'][self.tid].to(torch.float64)
        lo, hi = float(self.HYBRID_WIN[0]), float(self.HYBRID_WIN[1])
        return (fr >= lo) & (fr <= hi)

    def tracker_action(self):
        '''(mask [N], actions [N, 2] in policy units) of the passage tracker (HYBRID_TRACKER) for the current state; call once per step'''
        from utils import passage_tracker as PT
        N, dev, st = self.N, self.device, self.state
        if getattr(self, '_pt', None) is None:
            self._pt = PT.PassageTracker(self.HYBRID_TRACKER, N, dev)
            tags = tuple(t.strip() for t in str(self.HYBRID_TRACKER_TRACKS).split(',') if t.strip())
            self._pt_tags = tags
            self._pt_bank = None
            self._pt_off = torch.zeros(N, 3, dtype=F64, device=dev)
            lo, hi = (float(q) for q in self.HYBRID_TRACKER_WIN)
            self._pt_lo = int(torch.searchsorted(self._pt.lspr, torch.tensor(lo, dtype=F64, device=dev)))
            self._pt_hi = int(torch.searchsorted(self._pt.lspr, torch.tensor(hi, dtype=F64, device=dev)))
        pt = self._pt
        if self._pt_bank is not self.bank:                  # also after swap_tracks
            self._pt_bank = self.bank
            self._pt_ok = torch.as_tensor([os.path.basename(p).startswith(self._pt_tags) for p in self.bank.paths], dtype=torch.bool, device=dev)
        est = int(self.HYBRID_TRACKER_EST)
        new = ~(self.elapsed > 0)                            # first step of an episode
        v = self.state[:, 3]
        vc = self.prev_speed_cmd
        if self.kick is not None:
            vc = torch.where((v < self.kick['below']) & (vc > 0) & (vc < self.kick['speed']), torch.full_like(vc, self.kick['speed']), vc)
        pt.push(PT.link(self.last_action[:, 0]) if est else self.prev_steer_out, vc)
        if est:
            sp, sw, yp, yw = self.HYBRID_TRACKER_NOISE
            a = math.exp(-self.dt / 0.5)
            sd = torch.as_tensor([sp, sp, math.radians(yp)], dtype=F64, device=dev)
            n_ = self._normal(N, 3)
            self._pt_off = torch.where(new[:, None], n_ * sd, a * self._pt_off + math.sqrt(1 - a * a) * n_ * sd)
            w_ = self._normal(N, 3) * torch.as_tensor([sw, sw, math.radians(yw)], dtype=F64, device=dev)
            z = torch.cat([st[:, :2], st[:, 4:5]], 1) + self._pt_off + w_
            z = torch.cat([z, (v * self.speed_scale + self._normal(N) * 0.06)[:, None]], 1)
        else:
            z = torch.stack([st[:, 0], st[:, 1], st[:, 4], v], 1)
        if bool(new.any()):
            pt.reset(new, z)
            mv = new & self.has_prev_speed                    # moving (approach) starts: the command history before the start
            pt.uq = torch.where(mv[:, None], st[:, 2:3], pt.uq)
            pt.vq = torch.where(mv[:, None], self.prev_speed_cmd[:, None], pt.vq)
            pt.x = torch.where(mv[:, None], st, pt.x)
            pt.xb = torch.where(mv[None, :, None], st[None], pt.xb)
        if est:
            if not bool(new.all()):
                keep_x, keep_xb = pt.x.clone(), pt.xb.clone()
                pt.update(z)
                pt.x = torch.where(new[:, None], keep_x, pt.x)
                pt.xb = torch.where(new[None, :, None], keep_xb, pt.xb)
            x, dhat = pt.x, pt.dhat
        else:
            x, dhat = st, self.steer_delay.to(F64)
        i = pt.index(x[:, 0], x[:, 1])
        p_, chi = pt.at(i)
        near = (x[:, 0] - p_[:, 0]) ** 2 + (x[:, 1] - p_[:, 1]) ** 2 < 1.0
        m = self._pt_ok[self.tid] & near & (i >= self._pt_lo) & (i <= self._pt_hi) & (torch.cos(x[:, 4] - chi) > 0.0)
        act = torch.zeros(N, 2, dtype=F64, device=dev)
        if bool(m.any()):
            up, dn = self.slew if self.slew is not None else (6.0, 9.0)
            lo_dn, dt = (self.SLEW_LOW_DOWN if self.SLEW_LOW_DOWN > 0 else 3.0), self.dt

            def lim(vp, vv, v3):
                d_ = torch.where(v3 < 3.0, torch.full_like(v3, lo_dn), torch.full_like(v3, dn))
                return torch.minimum(torch.maximum(vv, vp - d_ * dt), vp + up * dt)
            j = torch.nonzero(m).squeeze(1)
            u, vs = pt.command(lim, j, x, dhat)
            if est:
                xs = PT.unlink(u)
            else:                                             # this car's own lock / linkage
                left = u > 0
                lock = torch.where(left, self.steer_left_max[j], self.steer_right_max[j])
                k = torch.where(left, self.scale_l[j], self.scale_r[j])
                r = (u.abs() / lock).clamp(max=1.0)
                xs = r.clone()
                for _ in range(6):
                    xs = (xs - (xs * (k + (1 - k) * xs * xs) - r) / (k + 3 * (1 - k) * xs * xs).clamp(min=1e-3)).clamp(0.0, 1.0)
                xs = torch.sign(u) * xs
            half, mid = (self.max_speed - self.min_speed) / 2.0, (self.max_speed + self.min_speed) / 2.0
            act[j] = torch.stack([xs, ((vs - mid) / half).clamp(-1.0, 1.0)], 1)
        return m, act

    def expert_action(self, v_scale=None, v_tight=None, a_brake=None):
        '''[N, 2] expert actions in policy units for the current state of every env (no side effects)'''
        pv = self.line
        st = self.state
        dev = self.device
        tid = self.tid
        x, y, yaw, v = st[:, 0], st[:, 1], st[:, 4], torch.clamp(st[:, 3], min=0.0)
        if self.EXPERT_NOISY and self.obs_noise:   # (12/16) the car's controller sees the LOCALIZED pose (true + PF error), not the truth
            x = x + self.loc_off[:, 0]
            y = y + self.loc_off[:, 1]
            yaw = yaw + self.loc_off[:, 2]
        if self.EXPERT_DELAY > 0:   # (12/16) delay compensation: steer from the pose predicted EXPERT_DELAY s ahead (steering lag 0.145 s)
            T_ = self.EXPERT_DELAY
            hb = yaw + st[:, 6]
            x = x + v * torch.cos(hb) * T_
            y = y + v * torch.sin(hb) * T_
            yaw = yaw + st[:, 5] * T_
        i = nearest_point(pv['xy'], pv['n'], tid, x, y)
        n = pv['n'][tid]
        ds = pv['ds'][tid]
        a_, b_, lo, hi = self.EXPERT_LD
        Ld = torch.clamp(a_ + b_ * v, lo, hi)
        j = torch.remainder(i + torch.round(Ld / ds).to(torch.int64), n)
        dx, dy = pv['xy'][tid, j, 0] - x, pv['xy'][tid, j, 1] - y
        lx = torch.cos(yaw) * dx + torch.sin(yaw) * dy
        ly = -torch.sin(yaw) * dx + torch.cos(yaw) * dy
        L = self.P['lf'] + self.P['lr']
        delta = torch.atan(2.0 * L * ly / torch.clamp(lx * lx + ly * ly, min=1e-4))
        if self.EXPERT_STANLEY is not None:      # (12/16) precise tracker: curvature feedforward + heading + lateral feedback (Stanley)
            ke, kpsi, kff = self.EXPERT_STANLEY
            i1 = torch.remainder(i + 1, n)
            tx, ty = pv['xy'][tid, i1, 0] - pv['xy'][tid, i, 0], pv['xy'][tid, i1, 1] - pv['xy'][tid, i, 1]
            hl = torch.atan2(ty, tx)
            ey = -torch.sin(hl) * (x - pv['xy'][tid, i, 0]) + torch.cos(hl) * (y - pv['xy'][tid, i, 1])      # + = left of the line
            epsi = torch.remainder(yaw - hl + math.pi, 2 * math.pi) - math.pi
            jf = torch.remainder(i + torch.round(0.3 / ds).to(torch.int64), n)
            kl = pv['k'][tid, jf]
            if self.EXPERT_WALL > 0 and getattr(self, 'last_scan', None) is not None:
                # (12/16) LiDAR wall centering: inside a corridor narrower than EXPERT_WALL the lateral error is measured from the
                # walls (immune to localization error): lateral distance to the nearest left / right wall point within +-35 deg of
                # +-90 deg; ey = (d_right - d_left) / 2 (+ = left of the centre)
                nb = self.last_scan.shape[1]
                ang = (-self.FOV / 2.0 + torch.arange(nb, device=dev, dtype=torch.float32) * (self.FOV / (nb - 1)))
                sc = self.last_scan
                lat = sc * torch.sin(ang)[None, :]
                lm = ((ang > math.radians(55)) & (ang < math.radians(125)))[None, :]
                rm = ((ang < -math.radians(55)) & (ang > -math.radians(125)))[None, :]
                dl = torch.where(lm, lat, torch.full_like(lat, 9.0)).min(1).values.to(F64)
                dr = torch.where(rm, -lat, torch.full_like(lat, 9.0)).min(1).values.to(F64)
                narrow = (dl + dr) < self.EXPERT_WALL
                ey = torch.where(narrow, 0.5 * (dr - dl), ey)
            delta = kff * torch.atan(L * kl) - kpsi * epsi - torch.atan(ke * ey / (v + 0.5))
        if self.EXPERT_INVERT:      # (12/16) invert the linkage map steer = sign * lock * x * (k + (1 - k) x^2) of step()
            left = delta > 0
            lock = torch.where(left, self.steer_left_max, self.steer_right_max).to(delta.dtype)
            k = torch.where(left, self.scale_l, self.scale_r).to(delta.dtype)
            r = torch.clamp(delta.abs() / lock, max=1.0)
            xq = r.clone()
            for _ in range(6):
                f_ = xq * (k + (1.0 - k) * xq * xq) - r
                xq = torch.clamp(xq - f_ / (k + 3.0 * (1.0 - k) * xq * xq).clamp(min=1e-3), 0.0, 1.0)
            steer = torch.sign(delta) * xq
        else:
            steer = torch.clamp(delta / self.max_steer, -1.0, 1.0)
        win = self.EXPERT_WIN if a_brake is None else max(self.EXPERT_WIN, self.HYBRID_BWIN)
        ar = torch.arange(win, device=dev)
        jj = torch.remainder(i[:, None] + ar[None, :], n[:, None])
        vp = pv['v'][tid[:, None], jj] * (self.EXPERT_V_SCALE if v_scale is None else v_scale)
        tight = pv['k'][tid[:, None], jj].abs() > self.EXPERT_K_TIGHT
        vp = torch.where(tight, torch.clamp(vp, max=(self.EXPERT_V_TIGHT if v_tight is None else v_tight)), vp)
        if a_brake is not None and self.HYBRID_ALAT > 0:   # (12/16, car passage_alat) curvature-limited passage speed sqrt(a / |k|)
            kk = pv['k'][tid[:, None], jj].abs().to(vp.dtype)
            vp = torch.minimum(vp, torch.sqrt(self.HYBRID_ALAT / torch.clamp(kk, min=1e-3)))
        if a_brake is not None:
            vp = torch.sqrt(vp * vp + 2.0 * a_brake * (ar[None, :].to(vp.dtype) * ds[:, None].to(vp.dtype)))
        vt = vp.min(1).values
        half = (self.max_speed - self.min_speed) / 2.0
        mid = (self.max_speed + self.min_speed) / 2.0
        spd = torch.clamp((vt - mid) / half, -1.0, 1.0)
        return torch.stack([steer, spd], 1).to(torch.float32)

    def _start_pose(self, tid, modes=None):
        dev = self.device
        n = tid.numel()
        self._start_v = torch.zeros(n, dtype=F64, device=dev)
        self._start_delta = torch.zeros(n, dtype=F64, device=dev)
        b = self.bank
        nc = b.n_c[tid]
        i = torch.floor(self._u(n) * nc.to(F64)).to(torch.int64).clamp(max=nc - 1)
        xy = b.cxy
        sm = 5 if self.START_FREE_CHECK else 1
        p_i = xy[tid, i]
        t = xy[tid, (i + sm) % nc] - xy[tid, torch.remainder(i - sm, nc)]
        yaw = torch.atan2(t[:, 1], t[:, 0])
        if self.START_FREE_CHECK:                          # (12/15) re-draw starts whose footprint touches a wall
            mg = float(self.START_FREE_MARGIN)
            u_lo, u_hi = float(self.fp_u.min()) - mg, float(self.fp_u.max()) + mg
            v_hi = float(self.fp_v.abs().max()) + mg
            for _ in range(12):
                cs, sn = torch.cos(yaw), torch.sin(yaw)
                bad = torch.zeros(n, dtype=torch.bool, device=dev)
                for uu, vv in ((u_hi, v_hi), (u_hi, -v_hi), (u_lo, v_hi), (u_lo, -v_hi), (u_hi, 0.0), (0.0, v_hi), (0.0, -v_hi)):
                    bad |= ~b.free_cell(tid, p_i[:, 0] + uu * cs - vv * sn, p_i[:, 1] + uu * sn + vv * cs)
                if not bool(bad.any()):
                    break
                i = torch.where(bad, torch.floor(self._u(n) * nc.to(F64)).to(torch.int64).clamp(max=nc - 1), i)
                p_i = xy[tid, i]
                t = xy[tid, (i + sm) % nc] - xy[tid, torch.remainder(i - sm, nc)]
                yaw = torch.atan2(t[:, 1], t[:, 0])
        if modes is None:
            if self.mode == 'train':
                names, pr = zip(*self.TRAIN_START_MIX)
                pr = torch.as_tensor(pr, dtype=F64, device=dev)
                modes = torch.multinomial(pr / pr.sum(), n, replacement=True, generator=self.gen)
            else:
                modes = torch.zeros(n, dtype=torch.int64, device=dev)         # center
        x, y, th = p_i[:, 0].clone(), p_i[:, 1].clone(), yaw.clone()
        if self.approach_p > 0 and self.preview_cfg['enabled'] and self.mode == 'train':
            if self._approach is None:
                self._approach_table()
            st0, cnt, flat = self._approach
            m = (self._u(n) < self.approach_p) & (cnt[tid] > 0)
            if bool(m.any()):
                k_ = int(m.sum())
                tm = tid[m]
                j = flat[st0[tm] + torch.floor(self._u(k_) * cnt[tm].to(F64)).to(torch.int64).clamp(max=cnt[tm] - 1)]
                pv = self.bank.pv
                x[m], y[m], th[m] = pv['xy'][tm, j, 0], pv['xy'][tm, j, 1], pv['heading'][tm, j]
                v = pv['v'][tm, j] * self._u(k_, *self.approach_speed)
                self._start_v[m] = v
                self._start_delta[m] = torch.atan(pv['k'][tm, j] * (self.P['lf'] + self.P['lr']))
                modes = torch.where(m, torch.full_like(m, 3, dtype=torch.int64), modes) if modes is not None else None
                self._approach_mask = m
        if self.CAR_START_P > 0 and self.CAR_STARTS and self.mode == 'train':
            if getattr(self, '_car_starts', None) is None:
                cs = np.load(self.CAR_STARTS)
                self._car_starts = torch.as_tensor(np.stack([cs['x'], cs['y'], cs['yaw'], cs['v'], cs['delta']], 1), dtype=F64, device=dev)
                self._car_tag = torch.as_tensor([os.path.basename(p).startswith(self.CAR_START_TAG) for p in self.bank.paths],
                                                dtype=torch.bool, device=dev)
                print(f'[car starts] {len(self._car_starts)} states, {int(self._car_tag.sum())} tracks tagged {self.CAR_START_TAG}*, p {self.CAR_START_P}', flush=True)
            m = self._car_tag[tid] & (self._u(n) < self.CAR_START_P)
            if bool(m.any()):
                k_ = int(m.sum())
                cs = self._car_starts[torch.floor(self._u(k_) * len(self._car_starts)).to(torch.int64).clamp(max=len(self._car_starts) - 1)]
                x[m] = cs[:, 0] + self._u(k_, -0.03, 0.03); y[m] = cs[:, 1] + self._u(k_, -0.03, 0.03)
                th[m] = cs[:, 2] + self._u(k_, -0.035, 0.035)
                self._start_v[m] = torch.clamp(cs[:, 3] + self._u(k_, -0.1, 0.1), min=0.3)
                self._start_delta[m] = cs[:, 4]
                modes = torch.where(m, torch.full_like(m, 3, dtype=torch.int64), modes) if modes is not None else None
        # race line
        m = modes == 1
        if bool(m.any()):
            j = nearest_point(b.rxy, b.n_r, tid[m], p_i[m, 0], p_i[m, 1])
            nr = b.n_r[tid[m]]
            rl = b.rxy[tid[m]]
            ar = torch.arange(int(m.sum()), device=dev)
            tr = rl[ar, (j + 1) % nr] - rl[ar, torch.remainder(j - 1, nr)]
            x[m], y[m], th[m] = rl[ar, j, 0], rl[ar, j, 1], torch.atan2(tr[:, 1], tr[:, 0])
        # random offset / heading
        m = modes == 2
        if bool(m.any()):
            k = int(m.sum())
            dh = self._u(k, -self.START_MAX_HEADING, self.START_MAX_HEADING)
            margin = 0.3 + 0.8 * torch.abs(torch.sin(dh))
            wr = b.w_right[tid[m], i[m]]
            wl = b.w_left[tid[m], i[m]]
            lo = torch.clamp(-(wr - margin), min=-self.START_MAX_OFFSET)
            hi = torch.clamp(wl - margin, max=self.START_MAX_OFFSET)
            off = torch.where(hi > lo, lo + (hi - lo) * self._u(k), torch.zeros(k, dtype=F64, device=dev))
            x[m] = x[m] - off * torch.sin(yaw[m])
            y[m] = y[m] + off * torch.cos(yaw[m])
            th[m] = yaw[m] + dh
        return torch.stack([x, y, th], 1)

    def _reference_laps(self, idx):
        '''F1Wrapper._reference_lap (CPU: speed table passes are sequential)'''
        from utils.raceline import lap_time
        from utils.speed_table import speed as _speed
        out = []
        tids, mus, aacc, caps = (t.tolist() for t in (self.tid[idx], self.mu[idx], self.a_acc[idx], self.speed_cap[idx]))
        for t, mu, a_max, cap in zip(tids, mus, aacc, caps):
            xy = self.bank.rxy[t, :int(self.bank.n_r[t])].cpu().numpy()
            grip = 0.6 * mu * 9.81
            v = _speed(xy, self.min_speed, cap, grip, a_max, min(a_max, grip),
                       combined=bool(self.expert_cfg.get('combined_friction', False)))
            out.append(lap_time(xy, v))
        return torch.as_tensor(out, dtype=F64, device=self.device)

    def _reset_loc_noise(self, idx):
        n = idx.numel()
        c = self.preview_cfg['noise']
        sd = torch.as_tensor([c['xy_std'], c['xy_std'], math.radians(c['yaw_std_deg'])], dtype=F64, device=self.device)
        self.loc_off[idx] = self._normal(n, 3) * sd
        self.loc_jump[idx] = 0.0
        self.jump_left[idx] = 0.0
        self.along_left[idx] = 0.0
        self.along_d[idx] = 0.0
        self.lost_left[idx] = 0.0
        train = self.mode == 'train'
        self.lost_ep[idx] = (self._u(n) < c['lost_episode_prob']) if train else False
        p_full = float(c.get('lost_full_prob', 0.0))
        self.full_lost[idx] = (self._u(n) < p_full) if (train and p_full > 0) else False

    # ------------------------------------------------------------------ physics (f1tenth_gym)
    def _dyn(self, x, u, prm):
        '''dynamic_models.vehicle_dynamics_st (constraints inside, kinematic below 0.5 m/s)'''
        mu, C_Sf, a_max = prm['mu'], prm['C_Sf'], prm['a_max']
        if 'C_Sf_L' in prm:
            C_Sf = torch.where(x[:, 2] > 0, prm['C_Sf_L'], C_Sf)
        P = self.P
        C_Sr, lf, lr, h, m, I = prm.get('C_Sr', P['C_Sr']), P['lf'], P['lr'], P['h'], P['m'], prm.get('I', P['I'])
        s_min, s_max, sv_min, sv_max = P['s_min'], P['s_max'], P['sv_min'], P['sv_max']
        v_switch, v_min, v_max = P['v_switch'], P['v_min'], P['v_max']
        DELTA, V, PSI, PSI_DOT, BETA = x[:, 2], x[:, 3], x[:, 4], x[:, 5], x[:, 6]
        # steering_constraint
        sv = u[:, 0]
        sv = torch.where(((DELTA <= s_min) & (sv <= 0)) | ((DELTA >= s_max) & (sv >= 0)), torch.zeros_like(sv),
                         torch.where(sv <= sv_min, torch.full_like(sv, sv_min), torch.where(sv >= sv_max, torch.full_like(sv, sv_max), sv)))
        # accl_constraints
        a = u[:, 1]
        uac = torch.where(V > v_switch, a_max * (v_switch / V), a_max)
        a = torch.where(((V <= v_min) & (a <= 0)) | ((V >= v_max) & (a >= 0)), torch.zeros_like(a),
                        torch.where(a <= -a_max, -a_max, torch.where(a >= uac, uac, a)))
        g = 9.81
        lwb = lf + lr
        # kinematic branch (V < 0.5)
        tanD = torch.tan(DELTA)
        BETA_HAT = torch.atan(tanD * lr / lwb)
        BETA_DOT_K = (1 / (1 + (tanD * (lr / lwb)) ** 2)) * (lr / (lwb * torch.cos(DELTA) ** 2)) * sv
        fk = torch.stack([
            V * torch.cos(PSI + BETA_HAT), V * torch.sin(PSI + BETA_HAT), sv, a,
            V * torch.cos(BETA_HAT) * tanD / lwb,
            (1 / lwb) * (a * torch.cos(BETA) * tanD - V * torch.sin(BETA) * tanD * BETA_DOT_K
                         + ((V * torch.cos(BETA) * sv) / (torch.cos(DELTA) ** 2))),
            BETA_DOT_K], 1)
        # dynamic branch with saturating tires
        Vs = torch.where(V < 0.5, torch.ones_like(V), V)          # (unused lanes: avoid 1/0)
        lb_ = prm['loadx_b'] if 'loadx_b' in prm else torch.full_like(a, self.LOADX_BRAKE)
        if self.LOADX_LEFT_ONLY:
            lb_ = torch.where(x[:, 2] > 0, lb_, torch.ones_like(lb_))
        ah = a * h * torch.where(a < 0, lb_, torch.full_like(a, self.LOADX_ACC))
        F_zf = m * (g * lr - ah) / lwb
        F_zr = m * (g * lf + ah) / lwb
        alpha_f = DELTA - BETA - lf * PSI_DOT / Vs
        alpha_r = -BETA + lr * PSI_DOT / Vs

        def tire(f_lin, f_max):
            fm = torch.where(f_max <= 1e-9, torch.ones_like(f_max), f_max)
            return torch.where(f_max <= 1e-9, torch.zeros_like(f_lin), fm * torch.tanh(f_lin / fm))
        ff_max = mu * F_zf
        if self.FRONT_FC_BRAKE > 0 and 'fcf_b' in prm:     # (12/15 VARIANT-FLB) front friction circle under braking only
            F_xf = m * torch.clamp(-a, min=0.0) * prm['fcf_b']
            ff_max = torch.sqrt(torch.clamp(ff_max * ff_max - F_xf * F_xf, min=0.0) + (0.1 * ff_max) ** 2)
        F_yf = tire(mu * C_Sf * F_zf * alpha_f, ff_max)
        fr_max = 1.15 * mu * F_zr
        if 'fc_b' in prm:                  # (12/10) rear friction circle: braking / driving force on the rear tires only
            F_xr = m * a * torch.where(a < 0, prm['fc_b'], prm['fc_d'])
            fr_max = torch.sqrt(torch.clamp(fr_max * fr_max - F_xr * F_xr, min=0.0) + (0.1 * fr_max) ** 2)
        F_yr = tire(mu * C_Sr * F_zr * alpha_r, fr_max)
        # (12/16, 5090 r116) cornering drag: the single-track model had dV/dt = a; the front lateral force at (delta - beta) and the rear
        # lateral force at beta have components along the velocity: dV/dt = a - (F_yf sin(delta - beta) - F_yr sin(beta)) / m (x CORNER_DRAG)
        a_v = a - self.CORNER_DRAG * prm.get('cdrag', 1.0) * (F_yf * torch.sin(DELTA - BETA) - F_yr * torch.sin(BETA)) / m if self.CORNER_DRAG > 0 else a
        fd = torch.stack([
            V * torch.cos(PSI + BETA), V * torch.sin(PSI + BETA), sv, a_v, PSI_DOT,
            (lf * F_yf - lr * F_yr) / I, (F_yf + F_yr) / (m * Vs) - PSI_DOT], 1)
        return torch.where((V < 0.5)[:, None], fk, fd)

    def integrate(self, st, steer, speed, prm, gain):
        '''RaceCar.update_pose physics: speed / steering loops (pid_accl, pid_steer), RK4, yaw wrap.
        Returns (new state, accl, steering velocity)'''
        P = self.P
        v = st[:, 3]
        diff = speed - v
        kp_back = torch.where(diff > 0, 2.0 * prm['a_max'] / P['v_max'], 2.0 * prm['a_max'] / (-P['v_min']))
        if self.LOWV_ACC:                              # (12/14) measured low-speed pull-away / braking gains
            xv = torch.as_tensor(self.LOWV_ACC_V, dtype=v.dtype, device=v.device)
            kv = torch.as_tensor(self.LOWV_ACC_K, dtype=v.dtype, device=v.device)
            vc = torch.clamp(v, xv[0], xv[-1])
            i1 = torch.clamp(torch.searchsorted(xv, vc.contiguous()), 1, len(xv) - 1)
            w = (vc - xv[i1 - 1]) / (xv[i1] - xv[i1 - 1])
            k_acc = (kv[i1 - 1] + w * (kv[i1] - kv[i1 - 1])) * prm.get('lowv_scale', torch.ones_like(v))
            k_acc = torch.where(v >= xv[-1], gain, torch.minimum(k_acc, gain))
            gain = torch.where(diff > 0, k_acc, torch.full_like(v, self.LOWV_BRAKE_K))
        accl = torch.where(v >= 0.0, gain * diff, kp_back * diff)
        sv = torch.clamp(40.0 * (steer - st[:, 2]), -P['sv_max'], P['sv_max'])
        u = torch.stack([sv, accl], 1)
        dt = self.dt
        k1 = self._dyn(st, u, prm)
        k2 = self._dyn(st + dt * (k1 / 2), u, prm)
        k3 = self._dyn(st + dt * (k2 / 2), u, prm)
        k4 = self._dyn(st + dt * k3, u, prm)
        st = st + dt * (1 / 6) * (k1 + 2 * k2 + 2 * k3 + k4)
        yaw = st[:, 4]
        st[:, 4] = torch.where(yaw > 2 * np.pi, yaw - 2 * np.pi, torch.where(yaw < 0, yaw + 2 * np.pi, yaw))
        return st, accl, sv

    def _dyn_prm(self, idx):
        '''(12/16, GPT r151) the ONE dynamics-parameter builder for every simulator (gpu_h2h used to build its own and dropped the rear
        friction circle, loadx_b, fcf_b and lowv_scale)'''
        prm = dict(mu=self.mu[idx], C_Sf=self.C_Sf[idx], C_Sf_L=self.C_Sf_L[idx], a_max=self.a_lim[idx], lowv_scale=self.lowv_scale[idx], loadx_b=self.loadx_b[idx], fcf_b=self.fcf_b[idx])
        if self.fc_on:
            prm.update(fc_b=self.fc_b[idx], fc_d=self.fc_d[idx])
        if self.iz_on:
            prm['I'] = self.P['I'] * self.iz[idx]
        if self.csr_on:
            prm['C_Sr'] = self.P['C_Sr'] * self.csr[idx]
        if self.weak_p > 0:
            prm['cdrag'] = self.cdrag[idx]
        return prm

    def _integrate_car(self, idx, steer, speed, prm):
        '''_integrate_noise() + the wheel-slip state of the speed observation'''
        v0 = self.state[idx, 3]
        out = self._integrate_noise(idx, steer, speed, prm)
        if self.slip_on:
            a = (out[0][:, 3] - v0) / self.dt
            k = torch.clamp(self.kb_[idx] * torch.clamp(-a, min=0.0) - self.kd_[idx] * torch.clamp(a, min=0.0), -0.15, 0.40)
            w = float(np.exp(-self.dt / float(self.s2r.get('slip_tau', 0.05))))
            self.kap[idx] = w * self.kap[idx] + (1.0 - w) * k
        return out

    def _integrate_noise(self, idx, steer, speed, prm):
        '''integrate() + PROC_NOISE = (yaw rate sd [rad/s], sideslip sd [rad] per step, steering offset sd [rad], its time constant [s], noise
        share at zero wheel angle): the car's lap-to-lap spread (12/16, tools/passage_1216/evalhyb.py in ad_carnext)'''
        st = self.state[idx]
        if not self.PROC_NOISE:
            return self.integrate(st, steer, speed, prm, self.speed_gain[idx])
        a_, b_, w_, tc, k0 = self.PROC_NOISE
        n = int(steer.shape[0]); sc = k0 + (1.0 - k0) * st[:, 2].abs() / 0.4
        z_ = self._normal(n, 3).to(F64); q = float(np.exp(-self.dt / tc))
        self.pn_w[idx] = q * self.pn_w[idx] + np.sqrt(1.0 - q * q) * w_ * z_[:, 0]
        s2, ac, sv = self.integrate(st, steer + self.pn_w[idx] * torch.clamp(st[:, 3] / 2.0, 0.0, 1.0) * sc, speed, prm, self.speed_gain[idx])
        on = (s2[:, 3] > 1.0).to(F64) * sc
        s2[:, 5] = s2[:, 5] + z_[:, 1] * a_ * on
        s2[:, 6] = s2[:, 6] + z_[:, 2] * b_ * on
        return s2, ac, sv

    def _sim_step(self, idx, steer, speed):
        '''RaceCar.update_pose + update_scan for envs idx: returns (raw scan float64 [n, 1080], TTC collision [n])'''
        prm = self._dyn_prm(idx)
        P = self.P
        st, accl, sv = self._integrate_car(idx, steer, speed, prm)
        yaw = st[:, 4]
        dt = self.dt
        lx = st[:, 0] + P['lidar_pos_offset'] * torch.cos(yaw)
        ly = st[:, 1] + P['lidar_pos_offset'] * torch.sin(yaw)
        scan = self._scan(self.tid[idx], lx, ly, yaw)
        # check_ttc_jit with the new speed
        vel = st[:, 3]
        proj = vel[:, None] * self.ttc_cos[None, :]
        ttc = (scan - self.ttc_side[None, :]) / proj
        coll = ((ttc < self.TTC_THRESH) & (ttc >= 0.0)).any(1) & (vel != 0.0)
        st[:, 3:] = torch.where(coll[:, None], torch.zeros_like(st[:, 3:]), st[:, 3:])
        self.accel[idx] = torch.where(coll, torch.zeros_like(accl), accl)
        self.sv[idx] = torch.where(coll, torch.zeros_like(sv), sv)
        self.state[idx] = st
        self.current_time[idx] = self.current_time[idx] + dt
        return scan, coll

    use_triton = True

    def _scan(self, tid, x, y, yaw):
        '''laser_models.get_scan for every env: [n, 1080] float64'''
        n = tid.numel()
        out = torch.empty(n, self.NUM_BEAMS, dtype=F64, device=self.device)
        if n == 0:
            return out
        if HAVE_TRITON and self.use_triton and self.device.type == 'cuda':
            td = self.THETA_DIS
            th0 = torch.fmod(td * (yaw - self.FOV / 2.0) / (2.0 * np.pi), td)
            th0 = torch.where(th0 < 0, th0 + td, th0).contiguous()
            b = self.bank
            BLOCK = 128
            grid = (n, triton.cdiv(self.NUM_BEAMS, BLOCK))
            _march_kernel[grid](out, x.contiguous(), y.contiguous(), th0, tid.contiguous(),
                                b.g_off, b.g_H, b.g_W, b.g_res, b.g_ox, b.g_oy, b.g_oc, b.g_os, b.edt2,
                                self.sines, self.cosines_tab, self.lidar_consts, self.NUM_BEAMS, BLOCK=BLOCK,
                                enable_fp_fusion=False)
            return out
        per = max(1, self.lidar_chunk // self.NUM_BEAMS)
        for a in range(0, n, per):
            sl = slice(a, min(n, a + per))
            out[sl] = self._scan_chunk(tid[sl], x[sl], y[sl], yaw[sl])
        return out

    def _scan_chunk(self, tid, x, y, yaw):
        nb, td = self.NUM_BEAMS, self.THETA_DIS
        theta0 = td * (yaw - self.FOV / 2.0) / (2.0 * np.pi)
        theta0 = torch.fmod(theta0, td)
        theta0 = torch.where(theta0 < 0, theta0 + td, theta0)
        th = theta0[:, None] + self.beam_i[None, :] * self.theta_index_increment
        th = torch.remainder(th, td)
        ti = th.to(torch.int64).clamp(max=td - 1)
        s, c = self.sines[ti].reshape(-1), self.cosines_tab[ti].reshape(-1)
        rt = tid[:, None].expand(-1, nb).reshape(-1)
        px = x[:, None].expand(-1, nb).reshape(-1).clone()
        py = y[:, None].expand(-1, nb).reshape(-1).clone()
        b = self.bank
        dist = b.dt_lookup(rt, px, py)
        total = dist.clone()
        act = torch.nonzero((dist > self.EPS) & (total <= self.MAX_RANGE)).squeeze(1)
        while act.numel() > 0:
            for _ in range(4):                    # a few masked steps between compactions (fewer syncs)
                d = dist[act]
                live = (d > self.EPS) & (total[act] <= self.MAX_RANGE)
                nx = px[act] + d * c[act]
                ny = py[act] + d * s[act]
                nd = b.dt_lookup(rt[act], nx, ny)
                px[act] = torch.where(live, nx, px[act])
                py[act] = torch.where(live, ny, py[act])
                dist[act] = torch.where(live, nd, d)
                total[act] = torch.where(live, total[act] + nd, total[act])
            act = act[(dist[act] > self.EPS) & (total[act] <= self.MAX_RANGE)]
        total = torch.clamp(total, max=self.MAX_RANGE)
        return total.reshape(-1, nb)

    def _obs_dict(self, idx, scan):
        '''the gym's float32 observation dict fields the wrapper reads (after the TTC reset of the state)'''
        st = self.state[idx]
        f = lambda t: t.to(F32).to(F64)
        return dict(x=f(st[:, 0]), y=f(st[:, 1]), th=f(st[:, 4]), v=st[:, 3].to(F32), scan32=scan.to(F32))

    # ------------------------------------------------------------------ Frenet (Track.cartesian_to_frenet2)
    def _frenet(self, tid, x, y, phi):
        '''Track.cartesian_to_frenet2: nearest segment -> s guess = its knot -> Nelder-Mead on the spline distance'''
        b = self.bank
        seg, t = nearest_segment(b.points, b.n_pts, tid, x, y)
        n = tid.numel()
        if _use_kernel(x) and n > 0:
            s0 = b.knots[tid, seg].contiguous()
            s = torch.empty(n, dtype=F64, device=x.device)
            dist = torch.empty(n, dtype=F64, device=x.device)
            BLOCK = 64
            _nm_kernel[(triton.cdiv(n, BLOCK),)](s, dist, s0, x.contiguous(), y.contiguous(), tid.contiguous(), b.knots,
                                                b.coef, b.itab, b.itab_n, b.n_seg, b.L, b.nm_consts, n, b.knots.shape[1],
                                                b.coef.shape[1], b.itab.shape[1], BLOCK=BLOCK, enable_fp_fusion=False)
        else:
            # CPU fallback: Newton on (P(s) - p) . P'(s) = 0 from the chord projection (same minimum, not bit-identical)
            k0 = b.knots[tid, seg]
            k1 = b.knots[tid, seg + 1]
            s = k0 + t * (k1 - k0)
            for _ in range(6):
                P0 = b.spline_eval(tid, s, 0)
                P1 = b.spline_eval(tid, s, 1)
                P2 = b.spline_eval(tid, s, 2)
                dx, dy = P0[:, 0] - x, P0[:, 1] - y
                g = dx * P1[:, 0] + dy * P1[:, 1]
                gp = P1[:, 0] ** 2 + P1[:, 1] ** 2 + dx * P2[:, 0] + dy * P2[:, 1]
                step = torch.where(gp > 1e-12, g / gp, torch.zeros_like(g))
                step = torch.clamp(step, -0.5, 0.5)
                s = s - step
            P0 = b.spline_eval(tid, s, 0)
            dist = torch.sqrt((x - P0[:, 0]) ** 2 + (y - P0[:, 1]) ** 2)
        L = b.L[tid]
        s = torch.where(s > L, s - L, s)
        s = torch.where(s < 0, s + L, s)
        P0 = b.spline_eval(tid, s, 0)
        d1 = b.spline_eval(tid, s, 1)
        sign = torch.sign((x - P0[:, 0]) * (-d1[:, 1]) + (y - P0[:, 1]) * d1[:, 0])
        ey = dist * sign
        yaw_s = torch.remainder(torch.atan2(d1[:, 1], d1[:, 0]), 2 * math.pi)
        return s, ey, phi - yaw_s

    # ------------------------------------------------------------------ observation
    def _get_obs(self, idx, od):
        n = idx.numel()
        dev = self.device
        scan = od['scan32']
        speed = od['v'].to(F64) / self.speed_cmd_scale[idx]
        if self.obs_noise:
            scan = self._scan_noise(idx, scan)
            if self.slip_on:                                     # (12/16 GPT r165) wheel odometry under braking reads LOW (rear tyres slip)
                speed = speed * (1.0 - self.kap[idx])
            speed = speed * self.speed_scale[idx] + self._normal(n) * self.obs_cfg['speed']['noise_std']
        if self.EXPERT_WALL > 0:                       # (12/16) keep the (noisy) scan for the wall-centering passage controller
            if getattr(self, 'last_scan', None) is None or self.last_scan.shape != (self.N, scan.shape[1]):
                self.last_scan = torch.full((self.N, scan.shape[1]), 10.0, dtype=torch.float32, device=dev)
            self.last_scan[idx] = scan.to(torch.float32)
        lc = self.obs_cfg['lidar']
        mr = float(lc['max_range'])
        sc = torch.where(torch.isfinite(scan), scan, torch.full_like(scan, mr))
        sc = torch.where(sc < lc['min_valid'], torch.full_like(sc, mr), sc)
        sc = torch.clamp(sc, 0.0, mr)
        bins = torch.full((n, self.n_bins), float('inf'), dtype=F32, device=dev)
        bins = bins.scatter_reduce(1, self.bin_of_beam[None, :].expand(n, -1), sc, reduce='amin', include_self=True)
        parts = [bins]
        if self.obs_cfg['speed']['enabled']:
            sp = speed.to(F32)          # make_observation: float(speed), clip, appended to a float32 array
            sp = torch.where(torch.isfinite(sp), sp, torch.zeros_like(sp))
            cl = self.obs_cfg['speed']['clip']
            parts.append(torch.clamp(sp, float(cl[0]), float(cl[1]))[:, None])
        if self.H_hist > 0:
            parts.append(self.hist[idx].reshape(n, -1))
        if self.obs_cfg['speed_limit']['enabled']:
            cap = self.speed_cap[idx]
            mx = self.obs_cfg['speed_limit']['max']
            parts.append(torch.where(cap <= 0, torch.full_like(cap, mx), torch.clamp(cap, max=mx)).to(F32)[:, None])
        if self.preview_cfg['enabled']:
            parts.append(self._preview_features(idx))
        obs = torch.cat(parts, 1)
        if obs.shape[1] != self.obs_dim:
            raise RuntimeError(f'gpu_sim: observation size {obs.shape[1]} != obs_dim {self.obs_dim}')
        return obs

    def _scan_noise(self, idx, scan):
        '''utils/lidar.py add_scan_noise (float32)'''
        n, nb = scan.shape
        dev = self.device
        rb = self.rot_beams[idx]
        if bool((rb != 0).any()):
            j = torch.arange(nb, device=dev)[None, :] - rb[:, None]
            scan = scan.gather(1, j.clamp(0, nb - 1))
        std = self.n_std[idx].to(F32)
        scan = scan + self._normal(n, nb, dtype=F32) * std[:, None]
        m = torch.rand(n, nb, device=dev, generator=self.gen) < self.n_short[idx][:, None].to(F32)
        scan = torch.where(m, scan * (0.1 + 0.6 * torch.rand(n, nb, device=dev, generator=self.gen)), scan)
        m = torch.rand(n, nb, device=dev, generator=self.gen) < self.n_long[idx][:, None].to(F32)
        scan = torch.where(m, scan + (0.5 + 4.5 * torch.rand(n, nb, device=dev, generator=self.gen)), scan)
        m = torch.rand(n, nb, device=dev, generator=self.gen) < self.n_drop[idx][:, None].to(F32)
        return torch.where(m, torch.full_like(scan, float('inf')), scan)

    def _preview_features(self, idx):
        '''LocalizationNoise.step + TrackPreview.features (true pose = vehicle_state())'''
        n = idx.numel()
        dev = self.device
        st = self.state[idx]
        x, y, yaw = st[:, 0], st[:, 1], st[:, 4]
        if self.obs_noise:
            c = self.preview_cfg['noise']
            a = math.exp(-self.dt / max(c['corr_time'], 1e-3))
            s = math.sqrt(1 - a ** 2)
            sd = torch.as_tensor([c['xy_std'] * s, c['xy_std'] * s, math.radians(c['yaw_std_deg']) * s], dtype=F64, device=dev)
            off = a * self.loc_off[idx] + self._normal(n, 3) * sd
            self.loc_off[idx] = off
            jl = self.jump_left[idx]
            train = self.mode == 'train'
            if train:
                new_jump = (jl <= 0) & (self._u(n) < c['jump_prob'])
                jump = torch.where(new_jump[:, None], self._normal(n, 2) * c['jump_std'], self.loc_jump[idx])
                jl = torch.where(new_jump, torch.full_like(jl, c['jump_time']), jl)
                self.loc_jump[idx] = jump
            else:
                jump = self.loc_jump[idx]
            jl = jl - self.dt
            self.jump_left[idx] = jl
            j = torch.where((jl > 0)[:, None], jump, torch.zeros_like(jump))
            # (12/15 debate r58-r61) along-track localisation error: the car PF sat 1-2.3 m BEHIND the true position at the
            # C0 turn-in on 12/15 (end of the main straight changed vs the map), valid flag on -> crashes of late brakers.
            # Training only: events start with along_prob per step, hold along_time s, offset U[along_lo, along_hi] m along the
            # true heading, behind (negative) with share along_back. Default off (along_prob 0).
            ap = float(c.get('along_prob', 0.0))
            if train and ap > 0:
                al, ad = self.along_left[idx], self.along_d[idx]
                new_al = (al <= 0) & (self._u(n) < ap)
                mag = self._u(n, float(c.get('along_lo', 0.5)), float(c.get('along_hi', 2.0)))
                sgn = torch.where(self._u(n) < float(c.get('along_back', 0.75)), -torch.ones_like(mag), torch.ones_like(mag))
                ad = torch.where(new_al, mag * sgn, ad)
                t_lo, t_hi = (float(q) for q in c.get('along_time', (1.5, 4.0)))
                al = torch.where(new_al, self._u(n, t_lo, t_hi), al) - self.dt
                self.along_left[idx], self.along_d[idx] = al, ad
                d_al = torch.where(al > 0, ad, torch.zeros_like(ad))
                j = j + torch.stack([d_al * torch.cos(st[:, 4]), d_al * torch.sin(st[:, 4])], 1)
            ll = self.lost_left[idx]
            lo, hi = (float(q) for q in c['lost_len'])
            new_lost = self.lost_ep[idx] & (ll <= 0) & (self._u(n) < c['lost_rate'] * self.dt)
            ll = torch.where(new_lost, self._u(n, lo, hi), ll) - self.dt
            self.lost_left[idx] = ll
            jit = self._normal(n, 2) * c['jitter_xy']
            x = x + off[:, 0] + jit[:, 0] + j[:, 0]
            y = y + off[:, 1] + jit[:, 1] + j[:, 1]
            yaw = yaw + off[:, 2]
            if 'loc_yaw_jitter' in self.s2r and c.get('yaw_jitter_deg', 0.0) > 0:
                # (12/08) car localization heading jitter vs LiDAR scan matching over 0.1 s: robust sd 3.2 deg on
                # straights, 6.5 deg at full lock in the hairpins (12/04: 1.2 / 3.1), heavy tails (p95 24.7 deg at
                # lock). White per step, sd = (yaw_jitter_deg + yaw_jitter_rate_deg * |yaw rate|) * episode scale, plus
                # rare one-step glitches whose rate grows with the yaw rate.
                r = st[:, 5].abs()
                k = self.yaw_jit[idx]
                sdj = torch.deg2rad((c['yaw_jitter_deg'] + c.get('yaw_jitter_rate_deg', 0.0) * r) * k)
                e = self._normal(n, 1)[:, 0] * sdj
                g = self._u(n) < c.get('yaw_glitch_rate', 0.0) * r * k
                e = e + torch.where(g, self._normal(n, 1)[:, 0] * math.radians(c.get('yaw_glitch_deg', 0.0)),
                                    torch.zeros_like(e))
                yaw = yaw + e
            valid = (ll <= 0) & ~self.full_lost[idx]
        else:
            valid = torch.ones(n, dtype=torch.bool, device=dev)
        self.pv_prev[idx] = self.pv_now[idx]
        self.pv_now[idx] = valid
        pv = self.bank.pv
        tid = self.tid[idx]
        i = nearest_point(pv['xy'], pv['n'], tid, x, y)
        npv = pv['n'][tid]
        h = pv['heading'][tid, i]
        dx, dy = x - pv['xy'][tid, i, 0], y - pv['xy'][tid, i, 1]
        e_y = torch.clamp(-torch.sin(h) * dx + torch.cos(h) * dy, -2.0, 2.0)
        e_psi = torch.remainder(yaw - h + math.pi, 2 * math.pi) - math.pi
        kk = pv['k'][tid[:, None], (i[:, None] + pv['ck'][tid]) % npv[:, None]]
        vv = pv['v'][tid[:, None], (i[:, None] + pv['cv'][tid]) % npv[:, None]]
        e_y, e_psi, kk, vv = self._preview_mod(idx, tid, i, e_y, e_psi, kk, vv)     # (12/09) head-to-head hook
        cap = self.speed_cap[idx]
        vv = torch.where((cap > 0)[:, None], torch.minimum(vv, cap[:, None]), vv)
        f = torch.cat([e_y[:, None], e_psi[:, None], kk, vv, torch.ones(n, 1, dtype=F64, device=dev)], 1).to(F32)
        return torch.where(valid[:, None], f, torch.zeros_like(f))

    def _preview_mod(self, idx, tid, i, e_y, e_psi, kk, vv):
        '''(12/09) hook for a local path on top of the race line (utils/gpu_h2h.py: overtaking offset, trailing speed
        cap); i = the race-line index of the (noisy) pose. Unchanged here.'''
        return e_y, e_psi, kk, vv

    # ------------------------------------------------------------------ reward helpers
    def _project_line(self, tid, x, y, hint=None, has_hint=None):
        '''TrackPreview.project: within WINDOW of the hint when it is closer than 2 m, else the global nearest'''
        ln = self.line
        glob = nearest_point(ln['xy'], ln['n'], tid, x, y)
        if hint is None:
            return glob
        n = tid.numel()
        npts = ln['n'][tid]
        w = (2.5 / ln['ds'][tid]).to(torch.int64)
        W = int(w.max())
        off = torch.arange(-W, W + 1, device=self.device)[None, :]
        cand = torch.remainder(hint[:, None] + off, npts[:, None])
        pts = ln['xy'][tid[:, None], cand]
        d = torch.sqrt((pts[..., 0] - x[:, None]) ** 2 + (pts[..., 1] - y[:, None]) ** 2)
        d = torch.where(off.abs() <= w[:, None], d, torch.full_like(d, float('inf')))
        k = torch.argmin(d, 1)
        dk = d.gather(1, k[:, None])[:, 0]
        loc = cand.gather(1, k[:, None])[:, 0]
        use = has_hint & (dk < 2.0)
        return torch.where(use, loc, glob)

    def _geometry(self, idx):
        '''F1Wrapper.driving_geometry (true state)'''
        ln = self.line
        st = self.state[idx]
        tid = self.tid[idx]
        j = self._project_line(tid, st[:, 0], st[:, 1], self.line_hint[idx], self.has_hint[idx])
        self.line_hint[idx] = j
        self.has_hint[idx] = True
        npts = ln['n'][tid]
        ds = ln['ds'][tid]
        h = ln['heading'][tid, j]
        lat = -torch.sin(h) * (st[:, 0] - ln['xy'][tid, j, 0]) + torch.cos(h) * (st[:, 1] - ln['xy'][tid, j, 1])
        ep = torch.remainder(st[:, 4] - h + math.pi, 2 * math.pi) - math.pi
        ahead = torch.as_tensor(self.reward_geometry.get('straight_ahead', [0.0, 0.5, 1.0, 2.0]), dtype=F64, device=self.device)
        ai = (j[:, None] + torch.round(ahead[None, :] / ds[:, None]).to(torch.int64)) % npts[:, None]
        thr = float(self.reward_geometry.get('straight_curvature', self.STRAIGHT_CURV))
        kk = ln['k'][tid[:, None], ai].abs()
        straight = kk.max(1).values < thr
        if self.STRAIGHT_BACK > 0:
            nb = int(round(self.STRAIGHT_BACK / float(ds.min()))) + 1
            back = torch.arange(nb, device=self.device)[None, :]
            nbe = torch.round(self.STRAIGHT_BACK / ds).to(torch.int64) + 1
            bi = torch.remainder(j[:, None] - back, npts[:, None])
            kb = torch.where(back < nbe[:, None], ln['k'][tid[:, None], bi].abs(), torch.zeros_like(bi, dtype=F64))
            straight = straight & (kb.max(1).values < thr)
        return dict(straight=straight, curvature=ln['k'][tid, j], lateral=lat, heading=ep)

    def _on_straight(self, idx, geom):
        if self.reward_geometry.get('straight_mode') == 'smoothed_raceline':
            return geom['straight']
        tid = self.tid[idx]
        L = self.bank.L[tid]
        ok = torch.ones(idx.numel(), dtype=torch.bool, device=self.device)
        for d in (1.0, 3.0, 6.0):
            ok = ok & (self.bank.curvature(tid, torch.remainder(self.s[idx] + d, L)).abs() < self.STRAIGHT_CURV)
        return ok

    def _out_of_corridor(self, idx):
        b = self.bank
        tid = self.tid[idx]
        L = b.L[tid]
        nw = b.n_w[tid]
        i = torch.remainder((torch.remainder(self.s[idx], L) / L * nw.to(F64)).to(torch.int64), nw)
        ey = self.ey[idx]
        w = torch.where(ey > 0, b.w_left[tid, i], b.w_right[tid, i])
        return torch.clamp(ey.abs() - w - self.BAY_MARGIN, min=0.0)

    def _line_ref_table(self):
        '''(e_ref [T, n] m, active [T, n]) of LINE_REF on every line point; inactive for tracks whose file name is not listed'''
        if getattr(self, '_lref', None) is None or self._lref[2] is not self.line:
            import yaml
            c = yaml.safe_load(open(self.LINE_REF)); ln = self.line
            e, on = torch.zeros(ln['xy'].shape[:2], dtype=F64), torch.zeros(ln['xy'].shape[:2], dtype=torch.bool)
            xy, nn = ln['xy'].cpu().numpy(), ln['n'].cpu().numpy()
            for t, name in enumerate(self.bank.names):
                if not any(name.startswith(p) for p in c['names']):
                    continue
                q = xy[t, :nn[t]]
                s_ = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
                for w in c['windows']:
                    g = w['s0'] + np.arange(len(w['e']), dtype=float)
                    m = (s_ >= g[0]) & (s_ <= g[-1])
                    e[t, :nn[t]][torch.as_tensor(m)] = torch.as_tensor(np.interp(s_[m], g, w['e']), dtype=F64)
                    on[t, :nn[t]][torch.as_tensor(m)] = True
            print(f'[line_ref] {self.LINE_REF}: active on {int(on.any(1).sum())}/{len(self.bank.names)} tracks', flush=True)
            self._lref = (e.to(self.device), on.to(self.device), self.line)
        return self._lref

    def _reward(self, idx, cmd, lap_done):
        n = idx.numel()
        dev = self.device
        z = torch.zeros(n, dtype=F64, device=dev)
        st = self.state[idx]
        smoothed = self.reward_geometry.get('straight_mode') == 'smoothed_raceline'
        need_geom = smoothed and ((self.STEER_RATE_COST > 0) or (self.STRAIGHT_STEER_COST > 0)
                                  or self.STRAIGHT_HEADING_COST > 0 or self.STRAIGHT_OFFSET_COST > 0)
        geom = self._geometry(idx) if need_geom else None
        r = {}
        r['forward_reward'] = self.PROGRESS_COEFF * self.delta_s[idx]
        cc = self.COLLISION_COST[idx] if torch.is_tensor(self.COLLISION_COST) else torch.full_like(z, self.COLLISION_COST)
        r['collision_cost'] = torch.where(self.collision[idx], cc, z)        # (a tensor: one cost per env)
        steer_cost = z
        if self.STEER_RATE_COST > 0:
            steer_cost = self.STEER_RATE_COST * (cmd[:, 0] - self.prev_cmd[idx, 0]) ** 2
            if smoothed:
                steer_cost = torch.where(geom['curvature'].abs() > 0.3,
                                         steer_cost * float(self.reward_geometry.get('corner_steer_rate_scale', 1.0)), steer_cost)
        r['steer_cost'] = steer_cost
        straight_cost = z
        delta_s = self.delta_s[idx]
        per_m = (torch.clamp(delta_s, min=0.0) / (self.STRAIGHT_V_REF * self.dt)) if self.STRAIGHT_V_REF > 0 else torch.ones_like(z)
        if self.STRAIGHT_STEER_COST > 0:
            straight = self._on_straight(idx, geom)
            ema = self.steer_ema[idx]
            if self.STRAIGHT_ENTRY_RESET:
                ema = torch.where(straight & ~self.straight_prev[idx], cmd[:, 0], ema)
            ema = ema + (cmd[:, 0] - ema) * min(1.0, self.dt / self.STRAIGHT_EMA_TIME)
            self.steer_ema[idx] = ema
            self.straight_prev[idx] = straight
            straight_cost = torch.where(straight, self.STRAIGHT_STEER_COST * (cmd[:, 0] - ema) ** 2 * per_m, z)
        sh = so = z
        if self.STRAIGHT_HEADING_COST > 0 or self.STRAIGHT_OFFSET_COST > 0:
            on = self._on_straight(idx, geom) if geom is not None else self._on_straight(idx, None)
            g = geom if geom is not None else self._geometry(idx)
            sh = torch.where(on, self.STRAIGHT_HEADING_COST * torch.clamp(g['heading'].abs() - 0.02, min=0.0) ** 2 * per_m, z)
            so = torch.where(on, self.STRAIGHT_OFFSET_COST * torch.clamp(g['lateral'].abs() - 0.05, min=0.0) ** 2 * per_m, z)
            straight_cost = straight_cost + torch.where(on, torch.clamp(sh + so, max=0.10), z)
        r['straight_heading_cost'], r['straight_offset_cost'] = sh, so
        r['straight_cost'] = straight_cost
        r['time_cost'] = torch.full_like(z, self.TIME_COST)
        wm_, wc_ = self.WALL_MARGIN, self.WALL_COST
        if self.WALL_SEC:                              # (12/16 GPT r153) own wall margin / cost in parts of the lap (S exit, left loop)
            pv_, t_ = self.line, self.tid[idx]
            i_ = nearest_point(pv_['xy'], pv_['n'], t_, self.state[idx, 0], self.state[idx, 1])
            fr_ = i_.to(F64) / pv_['n'][t_].to(F64)
            wm_, wc_ = torch.full_like(z, float(wm_)), torch.full_like(z, float(wc_))
            for lo_, hi_, m_, c_ in self.WALL_SEC:
                in_ = (fr_ >= lo_) & (fr_ <= hi_)
                wm_ = torch.where(in_, torch.full_like(z, m_), wm_)
                wc_ = torch.where(in_, torch.full_like(z, c_), wc_)
        r['wall_cost'] = wc_ * torch.clamp(wm_ - self.min_wall[idx], min=0.0)
        lat = self.lat_acc[idx]
        if self.LAT_ACC_MODE == 'path_normal':
            prm = dict(mu=self.mu[idx], C_Sf=self.C_Sf[idx], C_Sf_L=self.C_Sf_L[idx], a_max=self.a_lim[idx], lowv_scale=self.lowv_scale[idx], loadx_b=self.loadx_b[idx], fcf_b=self.fcf_b[idx])
            if self.fc_on:
                prm.update(fc_b=self.fc_b[idx], fc_d=self.fc_d[idx])
            f = self._dyn(st, torch.stack([self.sv[idx], self.accel[idx]], 1), prm)
            lat = st[:, 3].abs() * (f[:, 4] + f[:, 6])
        elif self.LAT_ACC_MODE != 'yaw_proxy':
            raise ValueError('unknown lateral acceleration mode: ' + str(self.LAT_ACC_MODE))
        r['lat_cost'] = self.LAT_COST * torch.clamp(lat.abs() - self.LAT_GRIP_SHARE * self.mu[idx] * 9.81, min=0.0)
        r['lat_acc_reward'] = lat
        r['lat_acc_yaw_proxy'] = self.lat_acc[idx]
        bonus = z
        if self.LAP_BONUS > 0:
            ok = lap_done.isfinite() & self.ref_lap[idx].isfinite()
            if self.LAP_BONUS_SKIP_FIRST:
                ok = ok & (self.n_laps[idx] > 1)
            gain = self.LAP_BONUS_REF_SCALE * self.ref_lap[idx] - lap_done
            gain = gain if self.LAP_BONUS_SIGNED else torch.clamp(gain, min=0.0)
            bonus = torch.where(ok, self.LAP_BONUS * gain, z)
        r['lap_bonus'] = bonus
        r['bay_cost'] = self.BAY_COST * self._out_of_corridor(idx) if self.BAY_COST > 0 else z
        line_cost = z
        if self.LINE_COST > 0:
            ln = self.line
            tid = self.tid[idx]
            i = nearest_point(ln['xy'], ln['n'], tid, st[:, 0], st[:, 1])
            h = ln['heading'][tid, i]
            off = (-torch.sin(h) * (st[:, 0] - ln['xy'][tid, i, 0]) + torch.cos(h) * (st[:, 1] - ln['xy'][tid, i, 1])).abs()
            line_cost = torch.where(self.pv_prev[idx], torch.clamp(self.LINE_COST * torch.clamp(off - self.LINE_MARGIN, min=0.0) ** 2,
                                                                   max=self.LINE_CAP), z)
            if self.LINE_CORNER_V > 0:
                line_cost = torch.where(ln['v'][tid, i] < self.LINE_CORNER_V, line_cost, z)
        if self.LINE_REF and self.REF_COST > 0:        # (12/16 GPT r157) pull towards the optimized line (signed offsets) on the exact final map
            rt_ = self._line_ref_table()
            ln, tid = self.line, self.tid[idx]
            i = nearest_point(ln['xy'], ln['n'], tid, st[:, 0], st[:, 1])
            h = ln['heading'][tid, i]
            e_ = -torch.sin(h) * (st[:, 0] - ln['xy'][tid, i, 0]) + torch.cos(h) * (st[:, 1] - ln['xy'][tid, i, 1])
            c_ = torch.clamp(self.REF_COST * torch.clamp((e_ - rt_[0][tid, i]).abs() - self.REF_TOL, min=0.0) ** 2, max=self.REF_CAP)
            line_cost = line_cost + torch.where(rt_[1][tid, i], c_, z)
        r['line_cost'] = line_cost
        deficit = z
        if self.SPEED_DEFICIT_COST > 0:
            ln = self.line
            tid = self.tid[idx]
            i = nearest_point(ln['xy'], ln['n'], tid, st[:, 0], st[:, 1])
            plan_grip = float((self.preview_cfg.get('plan') or {}).get('grip', 0.0) or 0.0)
            scale = torch.sqrt(torch.clamp(self.mu[idx] * 9.81 / plan_grip, max=1.2)) if plan_grip > 0 else torch.ones_like(z)
            vp = ln['v'][tid, i] * scale
            cap = self.speed_cap[idx]
            vp = torch.where(cap > 0, torch.minimum(vp, cap), vp)
            coef = torch.full_like(z, self.SPEED_DEFICIT_COST)
            if getattr(self, 'SPEED_DEFICIT_COST_HI', None) is not None:      # (12/14 debate r25) stronger above the threshold
                coef = torch.where(vp > self.SPEED_DEFICIT_V, torch.full_like(z, self.SPEED_DEFICIT_COST_HI), coef)
            deficit = torch.where(self.hard[idx], z, coef * torch.clamp(self.SPEED_DEFICIT_SHARE * vp - st[:, 3], min=0.0))
        r['deficit_cost'] = deficit
        corner = z
        if self.CORNER_TIME_COST > 0:
            ln = self.line
            tid = self.tid[idx]
            i = nearest_point(ln['xy'], ln['n'], tid, st[:, 0], st[:, 1])
            vl = ln['v'][tid, i]
            corner = torch.where((vl < self.CORNER_V) & (vl >= self.CORNER_V_MIN), torch.full_like(z, self.CORNER_TIME_COST), z)
        r['corner_cost'] = corner
        # (12/09, ported from the teammate's ppo-loc 9d8b98c, utils/gpu_sim.py PACE_REWARD) dense lap-time reward:
        # PACE_REWARD per second of race-line plan time gained, every step: PACE_REWARD x (PACE_SLACK x plan time of the
        # distance made - dt). Over a lap it sums to the lap bonus PACE_REWARD x (PACE_SLACK x plan lap - lap time), but a
        # brake point 0.1 s later pays at once instead of at the end of the lap (gamma 0.995 = a ~5 s horizon). Floor
        # -PACE_FLOOR per step (a slow stretch must not make ending the episode at a wall pay). Off in hard episodes.
        pace = z
        if self.PACE_REWARD > 0:
            ln = self.line
            tid = self.tid[idx]
            i = nearest_point(ln['xy'], ln['n'], tid, st[:, 0], st[:, 1])
            plan_grip = float((self.preview_cfg.get('plan') or {}).get('grip', 0.0) or 0.0)
            scale = torch.sqrt(torch.clamp(self.mu[idx] * 9.81 / plan_grip, max=1.2)) if plan_grip > 0 else torch.ones_like(z)
            vp = ln['v'][tid, i] * scale
            cap = self.speed_cap[idx]
            vp = torch.clamp(torch.where(cap > 0, torch.minimum(vp, cap), vp), min=0.5)
            ds_ = torch.clamp(self.delta_s[idx], min=0.0)
            pc = getattr(self, 'pace_cap', None)
            if pc is not None:
                # (12/15 H2H, debate r78/r79) while the local planner's safe-following cap binds, pace is measured against
                # min(plan, cap) (trailing a slow car is not a lap-time loss) and progress above the cap earns nothing extra.
                # pace_cap = 0 (no opponent / no cap) leaves the solo reward unchanged.
                capped = pc[idx] > 0
                vp = torch.where(capped, torch.clamp(torch.minimum(vp, pc[idx]), min=0.5), vp)
                ds_ = torch.where(capped, torch.minimum(ds_, vp * self.dt), ds_)
            gain_t = self.PACE_SLACK * ds_ / vp - self.dt
            pace = torch.where(self.hard[idx], z, torch.clamp(self.PACE_REWARD * gain_t, min=-self.PACE_FLOOR))
        r['pace_reward'] = pace
        # (12/10) opt-in drift suppression: the pace policies rotate the car in hairpins (body slip p99 23-36 deg in the
        # nominal sim, none seen on the 12/08 car, no IMU for the localization): SLIP_COST per step x the body slip angle
        # beyond SLIP_FREE [rad]. 0 = off (default).
        r['slip_cost'] = (self.SLIP_COST * torch.clamp(st[:, 6].abs() - self.SLIP_FREE, min=0.0)) if self.SLIP_COST > 0 else z
        r['low_cost'] = torch.where(self.current_time[idx] > self.LOW_SPEED_T,
                                    self.LOW_SPEED_COST * torch.clamp(self.LOW_SPEED_V - st[:, 3], min=0.0), z) \
            if self.LOW_SPEED_COST > 0 else z
        if self.SPEED_STEP_COST > 0:
            half = (self.max_speed - self.min_speed) / 2.0
            fall = half * (self.prev_cmd[idx, 1] - cmd[:, 1]) - self.SPEED_STEP_RATE * self.dt
            win = (st[:, 3] > self.SPEED_STEP_VLO) & (st[:, 3] < self.SPEED_STEP_VHI) & (self.current_time[idx] > 0.3)
            pc = getattr(self, 'pace_cap', None)
            if pc is not None:                 # (12/15 H2H) no step cost while braking down to the safe-following cap
                win = win & ~((pc[idx] > 0) & (st[:, 3] > pc[idx]))
            r['step_cost'] = torch.where(win, self.SPEED_STEP_COST * torch.clamp(fall, min=0.0), z)
        else:
            r['step_cost'] = z
        rew = (r['forward_reward'] - r['collision_cost'] - r['steer_cost'] - r['straight_cost'] - r['time_cost']
               - r['wall_cost'] - r['lat_cost'] - r['bay_cost'] - r['line_cost'] - r['deficit_cost'] + r['lap_bonus']
               - r['corner_cost'] + r['pace_reward'] - r['slip_cost'] - r['low_cost'] - r['step_cost'])
        return rew, r

    # ------------------------------------------------------------------ privileged state
    def _privileged(self, idx):
        st = self.state[idx]
        tid = self.tid[idx]
        L = self.bank.L[tid]
        s0 = self.s[idx]
        curv = [self.bank.curvature(tid, torch.remainder(s0 + d, L)) for d in (1.0, 3.0, 6.0, 10.0)]
        yaw_err = torch.remainder(self.yaw_frenet[idx] + math.pi, 2 * math.pi) - math.pi
        cols = [self.ey[idx], yaw_err, st[:, 3], st[:, 2], st[:, 5], st[:, 6], self.steer_delay[idx].to(F64) * self.dt,
                self.a_acc[idx], self.mu[idx], self.speed_cap[idx], self.steer_left_max[idx]] + curv
        return torch.stack(cols, 1).to(F32)

    # ------------------------------------------------------------------ step
    def step(self, action):
        '''action [N, 2] (policy output, clipped to [-1, 1] here as in F1Wrapper.step).
        Returns obs [N, obs_dim] (the next episode's first obs where done), priv, reward [N] (float64),
        terminated, truncated [N] bool, info dict of tensors (final_obs / final_priv valid where done)'''
        dev = self.device
        N = self.N
        idx = torch.arange(N, device=dev)
        cmd = torch.clamp(action.to(dev).to(F32), -1.0, 1.0).to(F64)
        if self.HYBRID_TRACKER:                        # (12/16) the passage tracker overrides the policy inside its window
            self.hyb_mask, ex = self.tracker_action()
            cmd = torch.where(self.hyb_mask[:, None], ex, cmd)
        if self.HYBRID_WIN is not None:                # (12/16) the passage controller overrides the policy inside the window
            hm = self.hybrid_mask()
            if bool(hm.any()):
                ex = self.expert_action(self.HYBRID_V_SCALE, self.HYBRID_V_TIGHT, self.HYBRID_A_BRAKE).to(F64)
                cmd = torch.where(hm[:, None], ex, cmd)
        if self.STEER_LEAD > 0 and self.STEER_LEAD_WIN is not None:   # (12/16 r135) earlier steering reversal in a lap-fraction window:
            # cmd_steer += lead x d(cmd_steer)/dt (only while the command moves toward / through zero = a reversal), clipped to [-1, 1]
            pv_ = self.line
            i_ = nearest_point(pv_['xy'], pv_['n'], self.tid, self.state[:, 0], self.state[:, 1])
            fr_ = i_.to(F64) / pv_['n'][self.tid].to(F64)
            inw = (fr_ >= self.STEER_LEAD_WIN[0]) & (fr_ <= self.STEER_LEAD_WIN[1])
            rp = getattr(self, '_raw_prev_steer', None)
            if rp is None or rp.shape[0] != cmd.shape[0]:
                rp = cmd[:, 0].clone()
            rate = (cmd[:, 0] - rp) / self.dt                  # from the RAW policy commands (no feedback of the lead itself)
            self._raw_prev_steer = cmd[:, 0].clone()
            rev = (cmd[:, 0] * rate < 0) | (cmd[:, 0] * rp < 0)
            lead = torch.clamp(cmd[:, 0] + self.STEER_LEAD * rate, -1.0, 1.0)
            cmd = torch.stack([torch.where(inw & rev, lead, cmd[:, 0]), cmd[:, 1]], 1)
        self.prev_cmd = self.last_action.clone()
        self.last_action = cmd.clone()
        # speed command: cap, slew, start kick
        speed = (self.max_speed - self.min_speed) / 2.0 * cmd[:, 1].to(F32).to(F64) + (self.max_speed + self.min_speed) / 2.0
        speed = torch.minimum(speed, self.speed_cap)
        if self.H2H_HARD_CAP and getattr(self, 'pace_cap', None) is not None:
            pc = self.pace_cap
            speed = torch.where(pc > 0, torch.minimum(speed, pc), speed)
        if self.slew is not None:                      # utils/observation.apply_speed_slew
            up, down = self.slew
            p = self.prev_speed_cmd
            lim = speed
            if down > 0:
                lim = torch.where(speed < p - down * self.dt, p - down * self.dt, lim)
            if up > 0:
                lim = torch.where(speed > p + up * self.dt, p + up * self.dt, lim)
            speed = torch.where(self.has_prev_speed, lim, speed)
            if self.speed_jerk > 0:                      # utils/observation.apply_speed_jerk (braking side only)
                rate = (speed - p) / self.dt
                lim_rate = torch.minimum(self.prev_speed_rate, torch.zeros_like(rate)) - self.speed_jerk * self.dt
                braking = self.has_prev_speed & (rate < 0) & self.jerk_on
                rate = torch.where(braking, torch.maximum(rate, lim_rate), rate)
                speed = torch.where(self.has_prev_speed, p + rate * self.dt, speed)
        # (12/16) the car's agent_node skips the low-speed slew and the braking-onset limit while H2H trails / caps (h2h_busy)
        h2h_busy = (self.pace_cap > 0) if (self.H2H_HARD_CAP and getattr(self, 'pace_cap', None) is not None) else None
        if self.SLEW_LOW_DOWN > 0:                     # (12/13) gentle braking onset at low speed
            vref = torch.minimum(self.state[:, 3], self.prev_speed_cmd) if self.SLEW_LOW_CMD else self.state[:, 3]
            lowv = self.has_prev_speed & (vref < self.SLEW_LOW_V)
            if h2h_busy is not None:
                lowv = lowv & ~h2h_busy
            floor_ = self.prev_speed_cmd - self.SLEW_LOW_DOWN * self.dt
            speed = torch.where(lowv & (speed < floor_), floor_, speed)
        if self.LOCK_VFLOOR > 0:                       # (12/15) speed floor near full lock
            lock = cmd[:, 0].abs() >= self.LOCK_CMD
            speed = torch.where(lock & (speed < self.LOCK_VFLOOR), torch.full_like(speed, self.LOCK_VFLOOR), speed)
        if self.SECTION_CAPS:                          # (12/16) SECTION SPEED CAP (car agent_node section_caps): ((lo, hi, vmax), ...) as lap
            # fractions of the race line; the command is capped by the braking envelope min_k sqrt(cap_{i+k}^2 + 2 a d_k) over SECTION_WIN pts
            pv = self.line
            nn_ = pv['n'][self.tid]
            if getattr(self, '_capv', None) is None or self._capv.shape[1] != pv['xy'].shape[1]:
                T_, M_ = pv['xy'].shape[0], pv['xy'].shape[1]
                fr_ = torch.arange(M_, device=dev, dtype=F64)[None, :] / pv['n'][:, None].to(F64)
                capv = torch.full((T_, M_), 99.0, dtype=F64, device=dev)
                for lo_, hi_, vm_ in self.SECTION_CAPS:
                    capv = torch.where((fr_ >= lo_) & (fr_ <= hi_), torch.minimum(capv, torch.full_like(capv, float(vm_))), capv)
                self._capv = capv
            i_ = nearest_point(pv['xy'], pv['n'], self.tid, self.state[:, 0], self.state[:, 1])
            ar_ = torch.arange(self.SECTION_WIN, device=dev)
            jj_ = torch.remainder(i_[:, None] + ar_[None, :], nn_[:, None])
            cv_ = self._capv[self.tid[:, None], jj_]
            capenv = torch.sqrt(cv_ * cv_ + 2.0 * self.SECTION_ABRAKE * ar_[None, :].to(F64) * pv['ds'][self.tid][:, None].to(F64)).min(1).values
            speed = torch.minimum(speed, capenv)
        if self.SECTION_FLOOR:                         # (12/16, user: corners far too slow) SECTION SPEED FLOOR (car agent_node section_floor):
            # inside lap-fraction windows ((lo, hi, scale), ...) the command is raised to at least scale x the braking envelope of the
            # race-line plan (min over the next SECTION_WIN points of sqrt(v_j^2 + 2 a d_j)) -> never above what the plan can brake for
            pv = self.line
            v_pl = pv['v'][self.tid].to(F64)
            i_ = nearest_point(pv['xy'], pv['n'], self.tid, self.state[:, 0], self.state[:, 1])
            fr_ = i_.to(F64) / pv['n'][self.tid].to(F64)
            ar_ = torch.arange(self.SECTION_WIN, device=dev)
            jj_ = torch.remainder(i_[:, None] + ar_[None, :], pv['n'][self.tid][:, None])
            vj = pv['v'][self.tid[:, None], jj_].to(F64)
            env_ = torch.sqrt(vj * vj + 2.0 * self.SECTION_ABRAKE * ar_[None, :].to(F64) * pv['ds'][self.tid][:, None].to(F64)).min(1).values
            fl = torch.zeros_like(speed)
            for lo_, hi_, sc_ in self.SECTION_FLOOR:
                fl = torch.where((fr_ >= lo_) & (fr_ <= hi_), torch.maximum(fl, float(sc_) * env_), fl)
            fl = torch.minimum(fl, self.speed_cap)
            speed = torch.maximum(speed, fl)
        if self.PUSH_DV > 0:                           # (12/16, user: use the full acceleration) THROTTLE FLOOR (car agent_node push_dv):
            # while the policy is not braking (speed cmd >= v - PUSH_EPS) and the steering is below PUSH_STEER, the command is raised to
            # min(v + PUSH_DV, braking envelope of the plan x PUSH_SCALE over PUSH_WIN points, cap) -> full motor current on exits / straights
            pv = self.line
            v_ = self.state[:, 3]
            i_ = nearest_point(pv['xy'], pv['n'], self.tid, self.state[:, 0], self.state[:, 1])
            ar_ = torch.arange(self.PUSH_WIN, device=dev)
            jj_ = torch.remainder(i_[:, None] + ar_[None, :], pv['n'][self.tid][:, None])
            vp_ = pv['v'][self.tid[:, None], jj_].to(F64) * self.PUSH_SCALE
            env_ = torch.sqrt(vp_ * vp_ + 2.0 * self.PUSH_ABRAKE * ar_[None, :].to(F64) * pv['ds'][self.tid][:, None].to(F64)).min(1).values
            tgt_ = torch.minimum(torch.minimum(v_ + self.PUSH_DV, env_), self.speed_cap)
            if self.H2H_HARD_CAP and getattr(self, 'pace_cap', None) is not None:
                tgt_ = torch.where(self.pace_cap > 0, torch.minimum(tgt_, self.pace_cap), tgt_)
            on_ = (speed >= v_ - self.PUSH_EPS) & (cmd[:, 0].abs() <= self.PUSH_STEER) & (speed < tgt_)
            self.push_on = on_
            speed = torch.where(on_, tgt_, speed)
        if self.BRAKE_ONSET_RATE > 0:                  # (12/15) braking onset limit (car agent_node brake_onset_rate)
            brk = speed < self.state[:, 3] - 0.3
            self.brake_t_ = torch.where(brk & ~self.braking_, torch.zeros_like(self.brake_t_), self.brake_t_ + self.dt)
            self.braking_ = brk
            act = self.has_prev_speed & brk & (self.brake_t_ < self.BRAKE_ONSET_T) & (speed > 0.0) & (self.state[:, 3] < self.BRAKE_ONSET_VMAX)
            if h2h_busy is not None:
                act = act & ~h2h_busy
            lim = self.prev_speed_cmd - self.BRAKE_ONSET_RATE * self.dt
            speed = torch.where(act & (speed < lim), lim, speed)
        # skipped control step (car: the localization still busy): the previous command stays, no history entry
        hold = (self.has_prev_speed & (torch.rand(N, dtype=F64, device=dev, generator=self.gen) < self.hold_prob)) \
            if self.hold_prob > 0 else torch.zeros(N, dtype=torch.bool, device=dev)
        if self.hold_prob > 0 and self.s2r.get('action_hold_single'):   # (12/16 GPT r159) the car almost never loses two scans in a row
            hold = hold & ~getattr(self, '_held', torch.zeros_like(hold))
            self._held = hold.clone()
        new_rate = torch.where(self.has_prev_speed, (speed - self.prev_speed_cmd) / self.dt, torch.zeros_like(speed))
        speed = torch.where(hold, self.prev_speed_cmd, speed)
        self.prev_speed_rate = torch.where(hold, self.prev_speed_rate, new_rate)
        self.prev_speed_cmd = speed.clone()
        self.has_prev_speed[:] = True
        if self.kick is not None:
            v = self.state[:, 3]
            kick_ok = (v < self.kick['below']) & (speed > 0.0) & (speed < self.kick['speed'])
            if self.H2H_HARD_CAP and getattr(self, 'pace_cap', None) is not None:   # (12/16, 5090 fix 2) no kick past a hard cap
                kick_ok = kick_ok & ~((self.pace_cap > 0) & (self.pace_cap < self.kick['speed']))
            speed = torch.where(kick_ok, torch.full_like(speed, self.kick['speed']), speed)
        # action history (float32, newest first)
        if self.H_hist > 0:
            ns = (speed - (self.max_speed + self.min_speed) / 2.0) / ((self.max_speed - self.min_speed) / 2.0)
            new = torch.clamp(torch.stack([cmd[:, 0].to(F32), ns.to(F32)], 1), -1.0, 1.0)
            pushed = torch.cat([new[:, None], self.hist[:, :-1]], 1)
            self.hist = torch.where(hold[:, None, None], self.hist, pushed)
        # wheel angle through the linkage model
        x = torch.clamp(cmd[:, 0].abs(), max=1.0)
        left = cmd[:, 0] > 0
        lock = torch.where(left, self.steer_left_max, self.steer_right_max)
        k = torch.where(left, self.scale_l, self.scale_r)
        steer = torch.sign(cmd[:, 0]) * lock * x * (k + (1.0 - k) * x * x)
        steer = torch.where(hold, self.prev_steer_out, steer)
        self.prev_steer_out = steer.clone()
        # delays: FIFO of length d (ring buffer: write at pos, read d steps back)
        pos = self.q_pos
        ar = idx
        self.steer_q[ar, pos % self.MAX_DELAY] = steer
        steer = torch.where(self.steer_delay > 0, self.steer_q[ar, (pos - self.steer_delay) % self.MAX_DELAY], steer)
        speed = speed * self.speed_cmd_scale
        self.speed_q[ar, pos % self.MAX_DELAY] = speed
        speed = torch.where(self.speed_delay > 0, self.speed_q[ar, (pos - self.speed_delay) % self.MAX_DELAY], speed)
        self.q_pos = pos + 1
        # the command reaches the gym as float32 (np.array([steer, speed], dtype=np.float32))
        steer = steer.to(F32).to(F64)
        speed = speed.to(F32).to(F64)
        # (12/13) VESC fault model: a drive -> brake switch at low speed may cut the motor (coast), weak drive at very low speed
        if self.VESC_FAULT_P > 0 or self.VESC_WEAK_ACC < 1.0:
            v_now = self.state[:, 3]
            drive = speed > v_now + 0.05
            brake = speed < v_now - 0.2
            if self.VESC_FAULT_P > 0:
                trig = brake & self.prev_drive & (v_now < self.VESC_FAULT_V) & (self.current_time > self.cut_until) \
                    & (torch.rand(N, dtype=F64, device=dev, generator=self.gen) < self.VESC_FAULT_P)
                self.cut_until = torch.where(trig, self.current_time + self.VESC_CUT_T, self.cut_until)
            self.prev_drive = torch.where(drive | brake, drive, self.prev_drive)
            cut = self.current_time < self.cut_until
            speed = torch.where(cut, torch.clamp(v_now - 0.03, min=0.0), speed)        # no drive, no brake: coast
        if self.NOBRAKE_V > 0:                          # (12/13) no braking below NOBRAKE_V (coast), as the car
            v_now = self.state[:, 3]
            nb = (v_now < self.NOBRAKE_V) & (speed < v_now - 0.02) & (speed > self.NOBRAKE_MIN_CMD)
            speed = torch.where(nb, torch.clamp(v_now - 0.02, min=0.0), speed)
        # braking limit
        self.a_lim = torch.where(self.has_brake & (speed < self.state[:, 3] - 1e-3), self.a_brake, self.a_acc)
        if self.VESC_WEAK_ACC < 1.0:
            weak = (self.state[:, 3] < self.VESC_WEAK_V) & (speed > self.state[:, 3])
            self.a_lim = torch.where(weak, self.a_lim * self.VESC_WEAK_ACC, self.a_lim)
        # physics + LiDAR + TTC
        scan, coll = self._sim_step(idx, steer, speed)
        od = self._obs_dict(idx, scan)
        terminate = coll.clone()
        truncate = py_floordiv(self.current_time, torch.full_like(self.current_time, self.dt)) >= self.max_steps.to(F64)
        self.collision = coll.clone()
        # Frenet pose and progress
        s, ey, phi = self._frenet(self.tid, od['x'], od['y'], od['th'])
        L = self.bank.L[self.tid]
        ds = s - self.s
        ds = torch.where((ds.abs() > L / 2.0) & (ds < 0), ds + L, torch.where((ds.abs() > L / 2.0) & (ds > 0), ds - L, ds))
        ds = torch.where(ds.abs() > 1.0, torch.zeros_like(ds), ds)
        self.delta_s, self.s, self.ey, self.yaw_frenet = ds, s, ey, phi
        # footprint collision (true state)
        st = self.state
        c, sn = torch.cos(st[:, 4]), torch.sin(st[:, 4])
        fx = st[:, 0, None] + self.fp_u[None] * c[:, None] - self.fp_v[None] * sn[:, None]
        fy = st[:, 1, None] + self.fp_u[None] * sn[:, None] + self.fp_v[None] * c[:, None]
        tt = self.tid[:, None].expand_as(fx)
        inwall = ~self.bank.free_cell(tt.reshape(-1), fx.reshape(-1), fy.reshape(-1)).reshape(fx.shape).all(1)
        fp = ~self.collision & inwall
        self.collision = self.collision | fp
        terminate = terminate | fp
        # laps, success, stuck (progress_laps)
        self.elapsed = self.elapsed + self.dt
        self.progress = self.progress + ds
        lap_now = self.progress >= (self.n_laps + 1).to(F64) * L
        lap_done = torch.where(lap_now, self.elapsed - self.last_lap, torch.full_like(L, float('nan')))
        self.last_lap = torch.where(lap_now, self.elapsed, self.last_lap)
        self.n_laps = self.n_laps + lap_now.to(torch.int64)
        succ_now = (self.progress >= self.laps * L) & ~self.collision
        self.success = self.success | succ_now
        terminate = terminate | succ_now
        if self.STUCK_TIME > 0:
            chk = ~self.success & ~self.collision
            adv = chk & (self.progress >= self.stuck_p + self.STUCK_DIST)
            self.stuck_p = torch.where(adv, self.progress, self.stuck_p)
            self.stuck_t = torch.where(adv, self.elapsed, self.stuck_t)
            self.max_progress = torch.where(chk, torch.maximum(self.max_progress, self.progress), self.max_progress)
            stk = chk & ((self.elapsed - self.stuck_t > self.STUCK_TIME) | (self.max_progress - self.progress > self.BACKWARD_DIST))
            self.stuck = self.stuck | stk
            self.collision = self.collision | stk
            terminate = terminate | stk
        self.min_wall = od['scan32'].min(1).values.to(F64)
        self.lat_acc = self.state[:, 3] * self.state[:, 5]
        obs = self._get_obs(idx, od)
        rew, comps = self._reward(idx, cmd, lap_done)
        priv = self._privileged(idx)
        info = dict(comps)
        info.update(success=self.success.clone(), stuck=self.stuck.clone(), hard=self.hard.clone(),
                    lap_count=self.n_laps.clone(), track=self.tid.clone(), elapsed=self.elapsed.clone())
        done = terminate | truncate
        info['final_obs'], info['final_priv'] = obs, priv
        if bool(done.any()):
            didx = torch.nonzero(done).squeeze(1)
            o2, p2 = self.reset(didx)
            obs = obs.clone()
            priv = priv.clone()
            obs[didx] = o2
            priv[didx] = p2
        return obs, priv, rew, terminate, truncate, info

    # ------------------------------------------------------------------ privileged episode parameters (RMA teacher)
    EXTRINSICS = ('mu', 'a_acc', 'a_brake', 'speed_gain', 'csf', 'steer_delay', 'speed_delay', 'scale_l', 'scale_r',
                  'steer_left_max', 'steer_right_max', 'speed_cmd_scale', 'odom_scale')

    def extrinsics(self, idx=None):
        '''[n, 13] this episode's sim2real draws, each mapped to [-1, 1] over its training range (0 = middle;
        a fixed value without a range -> 0). Simulator-only (teacher input / adaptation target).'''
        idx = torch.arange(self.N, device=self.device) if idx is None else idx
        P, s2r, dt = self.P, self.s2r, self.dt
        rng = lambda k, d: tuple(float(x) for x in s2r[k]) if k in s2r else (d, d)
        mu0 = P['mu']
        ranges = dict(mu=tuple(mu0 * x for x in rng('mu_scale', 1.0)), a_acc=rng('a_max', P['a_max']),
                      a_brake=rng('a_brake', P['a_max']), speed_gain=rng('speed_gain', 10.0),
                      csf=rng('csf_scale_left' if 'csf_scale_left' in s2r else 'csf_scale', 1.0),
                      steer_delay=tuple(round(x / dt) for x in rng('steer_delay', 0.0)),
                      speed_delay=tuple(round(x / dt) for x in rng('speed_delay', 0.0)),
                      scale_l=rng('steer_scale_left', 1.0), scale_r=rng('steer_scale_right', 1.0),
                      steer_left_max=rng('steer_left_max', self.max_steer), steer_right_max=rng('steer_right_max', self.max_steer),
                      speed_cmd_scale=rng('speed_cmd_scale', 1.0),
                      odom_scale=tuple(float(x) for x in self.obs_cfg['speed']['scale_range']))
        vals = dict(mu=self.mu[idx], a_acc=self.a_acc[idx], a_brake=self.a_brake[idx], speed_gain=self.speed_gain[idx],
                    csf=(self.C_Sf_L[idx] if 'csf_scale_left' in s2r else self.C_Sf[idx]) / P['C_Sf'], steer_delay=self.steer_delay[idx].to(F64),
                    speed_delay=self.speed_delay[idx].to(F64), scale_l=self.scale_l[idx], scale_r=self.scale_r[idx],
                    steer_left_max=self.steer_left_max[idx], steer_right_max=self.steer_right_max[idx],
                    speed_cmd_scale=self.speed_cmd_scale[idx], odom_scale=self.speed_scale[idx])
        cols = []
        for k in self.EXTRINSICS:
            lo, hi = ranges[k]
            mid, half = (lo + hi) / 2.0, (hi - lo) / 2.0
            cols.append(((vals[k] - mid) / half).clamp(-1.5, 1.5) if half > 1e-9 else torch.zeros_like(vals[k]))
        return torch.stack(cols, 1).to(F32)

    # gymnasium AsyncVectorEnv-like calls used by train_ppo_s2r.py
    def set_attr(self, name, value):
        setattr(self, name, value)

    def call(self, name, *args, **kwargs):
        return getattr(self, name)(*args, **kwargs)

    def close(self):
        pass
