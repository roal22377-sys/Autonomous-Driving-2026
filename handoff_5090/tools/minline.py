#!/usr/bin/env python3
'''(5090 12/16 18:40, NEWS 18:50 P24 lever 2) MIN-TIME LINE on the course npz with the CAR's measured limits (quasi-steady point mass):
  - path radius >= r_lock (0.85 m, car full lock at 2-2.5 m/s); a_lat <= alat_hp (6.0) in the hairpin / S (s 4-17.5 of the current race line), alat (6.6) elsewhere
  - braking a_brake 4.5, motor-limited accel a(v) = a_acc * max(0.15, 1 - (v / v_top)^2), friction ellipse for braking / accel in corners, speed cap 8.0
  - wall rule: the line's centre >= margin (0.30 m) from the walls (centerline widths w_left / w_right)
Line = lateral offset n(s) from the centerline at knots every --knot m (periodic cubic spline); objective = lap time + penalties; scipy L-BFGS-B.
--region lo,hi limits the change to that race-line arc window (default 4,17.5 = hairpin + S; 'all' = whole lap), blended in over 1 m.
Writes <out>.npz = the course npz with the new raceline / raceline_v (same keys) and prints sector times old vs new.
    python minline.py <course.npz> <out.npz> [--region 4,17.5] [--margin 0.30] [--alat 6.6] [--alat_hp 6.0] [--r_lock 0.85]'''
import argparse
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize

ap = argparse.ArgumentParser()
ap.add_argument('course'); ap.add_argument('out')
ap.add_argument('--region', default='4,17.5'); ap.add_argument('--margin', type=float, default=0.30)
ap.add_argument('--alat', type=float, default=6.6); ap.add_argument('--alat_hp', type=float, default=6.0); ap.add_argument('--r_lock', type=float, default=0.85)
ap.add_argument('--a_brake', type=float, default=4.5); ap.add_argument('--a_acc', type=float, default=4.75); ap.add_argument('--v_top', type=float, default=9.5)
ap.add_argument('--vcap', type=float, default=8.0); ap.add_argument('--knot', type=float, default=0.4); ap.add_argument('--ds', type=float, default=0.05)
ap.add_argument('--iters', type=int, default=300)   # ES generations / L-BFGS iterations
ap.add_argument('--mode', default='curv', choices=['curv', 'es'], help='curv: minimise the p-norm of the curvature in the region (smooth, L-BFGS); es: lap time by evolution strategy')
ap.add_argument('--p', type=float, default=4.0)
a = ap.parse_args()
d = np.load(a.course, allow_pickle=True)
RL = d['raceline'].astype(float)
from scipy.ndimage import distance_transform_edt, map_coordinates   # noqa: E402
res_, ox, oy = float(d['resolution']), float(d['origin'][0]), float(d['origin'][1])
EDT = distance_transform_edt(d['occupancy'] > 0.5) * res_
wall = lambda x, y: map_coordinates(EDT, [(y - oy) / res_ - .5, (x - ox) / res_ - .5], order=1)   # noqa: E731  (cargap.py convention)
# base = the current race line as a periodic spline; the new line = base + n(s) x its left normal
sr = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[RL, RL[:1]], axis=0), axis=1))]; Lc = sr[-1]
csx = CubicSpline(sr, np.r_[RL[:, 0], RL[0, 0]], bc_type='periodic'); csy = CubicSpline(sr, np.r_[RL[:, 1], RL[0, 1]], bc_type='periodic')
S = np.arange(0, Lc, a.ds)
X0, Y0 = csx(S), csy(S); TX, TY = csx(S, 1), csy(S, 1); tn = np.hypot(TX, TY); TX, TY = TX / tn, TY / tn
NX, NY = -TY, TX


def path(n):
    return X0 + n * NX, Y0 + n * NY


def lap(x, y, region_hp, detail=False):
    xs, ys = np.r_[x, x[:1]], np.r_[y, y[:1]]
    dl = np.hypot(np.diff(xs), np.diff(ys))
    dx = (np.roll(x, -1) - np.roll(x, 1)); dy = (np.roll(y, -1) - np.roll(y, 1))
    ddx = (np.roll(x, -1) - 2 * x + np.roll(x, 1)); ddy = (np.roll(y, -1) - 2 * y + np.roll(y, 1))
    k = 4.0 * (dx * ddy - dy * ddx) / np.maximum(np.hypot(dx, dy) ** 3, 1e-12)   # curvature (central differences in the uniform parameter)
    ak = np.abs(k)
    al = np.where(region_hp, a.alat_hp, a.alat)
    v = np.minimum(np.sqrt(al / np.maximum(ak, 1e-6)), a.vcap)
    for _ in range(2):                                                # backward (braking) and forward (accel) passes, periodic
        for i in range(len(v) - 1, -1, -1):
            j = (i + 1) % len(v)
            lat = v[j] ** 2 * ak[j] / al[j]
            ab = a.a_brake * np.sqrt(max(0.0, 1.0 - min(lat, 1.0) ** 2))
            v[i] = min(v[i], np.sqrt(v[j] ** 2 + 2 * ab * dl[i]))
        for i in range(len(v)):
            j = (i + 1) % len(v)
            lat = v[i] ** 2 * ak[i] / al[i]
            aa = a.a_acc * max(0.15, 1 - (v[i] / a.v_top) ** 2) * np.sqrt(max(0.0, 1.0 - min(lat, 1.0) ** 2))
            v[j] = min(v[j], np.sqrt(v[i] ** 2 + 2 * aa * dl[i]))
    t = dl / np.maximum(0.5 * (v + np.roll(v, -1)), 0.05)
    if detail:
        return t, v, ak, dl
    return t.sum(), ak


# race-line arc of every fine station (for the hairpin / S region and the sector table)
srl = sr; s_rl = S
hp = (s_rl >= 4.0) & (s_rl < 17.5)
n0 = np.zeros_like(S)
t_old, v_old, k_old, dl_old = lap(*path(n0), hp, detail=True)
if a.region == 'all':
    wreg = np.ones_like(S)
else:
    lo, hi = (float(q) for q in a.region.split(','))
    wreg = np.clip(np.minimum(s_rl - lo + 1.0, hi + 1.0 - s_rl), 0.0, 1.0)      # 1 inside, ramps over 1 m outside
SK = np.arange(0, Lc, a.knot); nk = len(SK)   # knots


def n_of(z):
    cs = CubicSpline(np.r_[SK, Lc], np.r_[z, z[0]], bc_type='periodic')
    return n0 + wreg * cs(S)


def obj(z):
    n = n_of(z)
    T, ak = lap(*path(n), hp)
    x, y = path(n)
    pen = 2000.0 * np.sum(np.clip(a.margin - wall(x, y), 0, None) ** 2) * a.ds
    pen += 50.0 * np.sum(np.clip(ak - 1.0 / a.r_lock, 0, None) ** 2) * a.ds
    return T + pen


z0 = np.zeros(nk)
print(f'current line (this model): lap {t_old.sum():.2f} s, min radius {1 / k_old.max():.2f} m, min wall clearance {wall(*path(n0)).min():.2f} m', flush=True)
act = np.nonzero(np.array([wreg[np.argmin(np.abs(S - s_))] > 0 for s_ in SK]))[0]
def curv_obj(z):
    n = n_of(z)
    x, y = path(n)
    dx = (np.roll(x, -1) - np.roll(x, 1)); dy = (np.roll(y, -1) - np.roll(y, 1))
    ddx = (np.roll(x, -1) - 2 * x + np.roll(x, 1)); ddy = (np.roll(y, -1) - 2 * y + np.roll(y, 1))
    k = 4.0 * (dx * ddy - dy * ddx) / np.maximum(np.hypot(dx, dy) ** 3, 1e-12)
    m = wreg > 0
    J = (np.sum(np.abs(k[m]) ** a.p) * a.ds) ** (1.0 / a.p)
    return J + 2000.0 * np.sum(np.clip(a.margin - wall(x, y), 0, None) ** 2) * a.ds


if a.mode == 'curv':
    def cgrad(z):
        f0 = curv_obj(z); g = np.zeros_like(z)
        for i_ in act:
            zz = z.copy(); zz[i_] += 1e-4; g[i_] = (curv_obj(zz) - f0) / 1e-4
        return g
    r_ = minimize(curv_obj, z0, jac=cgrad, method='L-BFGS-B', options=dict(maxiter=a.iters))
    z, f = r_.x, obj(r_.x)
    print(f'  curvature p-norm {curv_obj(z0):.3f} -> {r_.fun:.3f} ({r_.message})', flush=True)
else:
    # (1+lambda) evolution strategy on the active knots (the speed passes make the objective non-smooth; finite-difference L-BFGS stalls)
    rng = np.random.default_rng(0)
    z, f = z0.copy(), obj(z0); sig = 0.06; lam = 16
    for gen in range(a.iters):
        Z = np.repeat(z[None], lam, 0)
        Z[:, act] += sig * rng.standard_normal((lam, len(act)))
        F = np.array([obj(q) for q in Z])
        b = int(np.argmin(F))
        if F[b] < f:
            z, f = Z[b], F[b]; sig = min(sig * 1.3, 0.3)
        else:
            sig = max(sig * 0.85, 0.005)
        if gen % 50 == 0:
            print(f'  gen {gen}: obj {f:.3f} sigma {sig:.3f}', flush=True)



class _R:
    x, message = z, f'ES {a.iters} generations'


res = _R()
n1 = n_of(res.x)
t_new, v_new, k_new, dl_new = lap(*path(n1), hp, detail=True)
print(f'new line: lap {t_new.sum():.2f} s (gain {t_old.sum() - t_new.sum():.2f} s), min radius {1 / k_new.max():.2f} m, '
      f'max offset change {np.abs(n1 - n0).max():.2f} m, min wall clearance {wall(*path(n1)).min():.2f} m (in region {wall(*path(n1))[wreg > 0].min():.2f}), {res.message}', flush=True)
secs = [0, 4, 8.6, 11, 17.3, 24, 31, 38, 47.6, srl[-1]]
cs_o, cs_n = np.r_[0, np.cumsum(t_old)], np.r_[0, np.cumsum(t_new)]
row = []
for s0, s1 in zip(secs[:-1], secs[1:]):
    m = (s_rl >= s0) & (s_rl < s1)
    row.append(f's {s0:g}-{s1:.1f}: {t_old[m].sum():.2f} -> {t_new[m].sum():.2f}')
print(' | '.join(row))
m8 = (s_rl >= 8) & (s_rl < 10)
print(f'vmin s 8-10: {v_old[m8].min():.2f} -> {v_new[m8].min():.2f} m/s; hairpin+S s 4-17.3: {t_old[(s_rl >= 4) & (s_rl < 17.3)].sum():.2f} -> {t_new[(s_rl >= 4) & (s_rl < 17.3)].sum():.2f} s')
# new race line: resample the path to the old point count, speeds from this model
x1, y1 = path(n1)
P = np.c_[x1, y1]; sl = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[P, P[:1]], axis=0).T))]
m_ = len(RL); su = np.linspace(0, sl[-1], m_, endpoint=False)
rl_new = np.c_[np.interp(su, sl, np.r_[x1, x1[0]]), np.interp(su, sl, np.r_[y1, y1[0]])].astype(np.float32)
v_rl = np.interp(su, sl, np.r_[v_new, v_new[0]]).astype(np.float32)
# keep the race line's start point where it was (index 0 near the old index 0)
i0 = int(np.argmin(np.hypot(rl_new[:, 0] - RL[0, 0], rl_new[:, 1] - RL[0, 1])))
rl_new, v_rl = np.roll(rl_new, -i0, 0), np.roll(v_rl, -i0)
out = {k: d[k] for k in d.files}
out['raceline'], out['raceline_v'] = rl_new, v_rl
out['raceline_source'] = np.array(f'minline_5090_{a.region}_m{a.margin}')
np.savez(a.out, **out)
print(f'wrote {a.out} (raceline {rl_new.shape}, plan lap {np.sum(np.hypot(*np.diff(np.r_[rl_new, rl_new[:1]], axis=0).T) / v_rl):.2f} s)')
