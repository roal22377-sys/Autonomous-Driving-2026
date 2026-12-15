#!/usr/bin/env python3
'''
Minimum-lap-time race line by optimal control (12/03): MLTS-point-mass (G. Corradini, MIT,
tools/third_party/mlts_point_mass, + a path-curvature constraint) on the corridor of our occupancy maps.

Why (12/03 comparison, ~/projects/raceline_ext/bench, RACELINE_1203.md): tools/mintime_raceline.py optimizes the lap
time of our speed table, which looks at curvature over 1 m only, so the optimizer folded short kinks into the line
that the car cannot drive (expert 4/28 laps finished in closed loop). TUM / ForzaETH minimum curvature (10/28) and
this optimal-control line (18/28) were compared on the same 14 tracks; this one also gives out-in-out corners and
straight straights.

Model: point mass, states (lateral offset n, heading to the reference, speed, ax, ay) along a smooth reference, lap
time minimized with IPOPT (CasADi). Limits:
  - friction ellipse (ax / a_acc or a_brake)^2 + (ay / a_lat)^2 <= 1 (combined: braking and cornering share grip)
  - |ay| <= kmax v^2: path curvature (kmax 1.30 = R 0.77 m, the 12/02 car's full-lock circle; 1.45 as fallback)
  - n within the corridor minus `clearance` (line = car centre to wall); the corridor comes from the taut, re-centred
    reference of tools/mintime_raceline.py (no dead-end pockets). The band along the reference normals only
    approximates the walls, so after each solve the true wall distance (occupancy distance map) is checked and the
    band is narrowed where the line came closer than `clearance`, then solved again (a few rounds).
Checks on the result (like mintime_raceline): wall clearance, body corners (0.60 x 0.30 m), curvature over 0.5 m.
Infeasible -> retry with more reference smoothing, then with kmax 1.45, then the stored line is kept.

Environment: Python >= 3.10 with casadi, pandas, scipy, numba, numpy (tools/setup_mlts_env.sh -> ~/venv/mlts).
    ~/venv/mlts/bin/python tools/mlts_raceline.py TRACK.npz [...] --out DIR [--clearance 0.35] [--workers 16] [--recenter]
Output: DIR/<name>.npz (source track, raceline replaced; raceline_v = the optimal speed), DIR/report.json.
'''
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tools/third_party'))
sys.path.insert(0, os.path.join(ROOT, 'src/f1tenth'))

LIMITS = dict(a_lat=6.0, a_acc=4.0, a_brake=3.7, v_max=8.0, v_min=0.5)   # training speed table (preview_1201)
KMAX = 1.30            # [1/m] path curvature (R 0.77 m). Lock 0.5 rad / wheelbase 0.34 -> 1.6, but the 12/02 car's full-lock
                       # circle was ~1.5 m wide (k ~1.33) and at 1.45 the expert ran wide at full lock in reverse-direction
                       # hairpins (12/03 closed loop: 39/48 at 1.45, 45/48 at 1.30, 40/48 at 1.20)
KMAX_FALLBACK = 1.45   # tracks where KMAX does not fit inside the clearance corridor
CURV_LIMIT = 1.51      # check: curvature over 0.5 m (as mintime_raceline)
# (12/04) per side, from the 12/03 car runs (full lock held at ~1.6 m/s): left radius 0.90-0.95 m, right 0.70-0.79 m.
# None = symmetric KMAX / CURV_LIMIT as before. Set by --kmax_left / --kmax_right; the check allows the measured
# full-lock circle (+5 %) on that side: left 1 / 0.925 = 1.08, right 1 / 0.75 = 1.33.
# (12/05) servo link changed 12/04: full-lock radius left 0.83-0.86 m, right 0.89-0.92 m (both wider than before)
#   -> optimizer left 1.11 (R 0.90), right 1.05 (R 0.95); check left 1 / 0.85 = 1.18, right 1 / 0.91 = 1.10
KMAX_SIDE = None       # (left, right) optimizer limits
CURV_LIMIT_SIDE = None  # (left, right) check limits
BODY_LON = (-0.31, 0.0, 0.29)
BODY_LAT = (-0.15, 0.0, 0.15)


def corridor(z, clearance):
    '''taut, re-centred reference with wall widths (tools/mintime_raceline.py), as [x, y, w_right, w_left]'''
    import mintime_raceline as M
    from scipy.ndimage import distance_transform_edt
    from utils.raceline import resample_closed
    res = float(z['resolution'])
    org = np.asarray(z['origin'][:2], float)
    dist = distance_transform_edt(z['occupancy'] > 128) * res
    taut = M.taut_reference(resample_closed(z['centerline'].astype(float), 0.1)[0], dist, org, res, clearance)
    c, wl, wr = M.centered_reference(taut, dist, org, res)
    k = int(np.argmin(np.sum((c - z['centerline'][0]) ** 2, 1)))
    return np.c_[np.roll(c, -k, 0), np.roll(wr, -k), np.roll(wl, -k)], taut, dist, org, res


def reference_frame(ref, smooth, band=None):
    '''smooth periodic spline through the reference -> MLTS track table (abscissa, curvature, heading, x, y, widths)'''
    import pandas as pd
    from scipy.interpolate import splprep, splev
    from scipy.spatial import cKDTree
    xy, wr, wl = ref[:, :2], ref[:, 2], ref[:, 3]
    tck, _ = splprep([np.r_[xy[:, 0], xy[0, 0]], np.r_[xy[:, 1], xy[0, 1]]], s=smooth * len(xy), per=True)
    uu = np.linspace(0, 1, 4000, endpoint=False)
    p = np.stack(splev(uu, tck), 1)
    seg = np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1)
    L = float(seg.sum())
    s = np.linspace(0, L, int(round(L / 0.05)), endpoint=False)
    u2 = np.interp(s, np.r_[0, np.cumsum(seg)[:-1]], uu)
    p = np.stack(splev(u2, tck), 1)
    d1 = np.stack(splev(u2, tck, der=1), 1)
    d2 = np.stack(splev(u2, tck, der=2), 1)
    th = np.unwrap(np.arctan2(d1[:, 1], d1[:, 0]))
    kap = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / np.linalg.norm(d1, axis=1) ** 3
    _, j = cKDTree(xy).query(p)
    nrm = np.stack([-np.sin(th), np.cos(th)], 1)
    off = np.sum((p - xy[j]) * nrm, 1)
    WL = np.maximum(wl[j] - off, 0.05)
    WR = np.maximum(wr[j] + off, 0.05)
    if band is not None:
        # exact corridor (12/03): on each normal, the offsets whose TRUE wall distance (any wall, also tips beside
        # the normal) is >= clearance, connected to the reference (mintime_raceline.offset_bounds); used with
        # W_total = 0, so n is bounded by it directly
        import mintime_raceline as M
        dist, org, res, clearance = band
        lo, hi = M.offset_bounds(p, nrm, dist, org, res, clearance)
        WL, WR = hi.copy(), -lo.copy()
    # curvilinear coordinates are singular at n = 1 / kappa on the inside of a reference turn
    WL = np.where(kap > 0, np.minimum(WL, 0.9 / np.maximum(kap, 1e-6)), WL)
    WR = np.where(kap < 0, np.minimum(WR, 0.9 / np.maximum(-kap, 1e-6)), WR)
    bad = WL + WR < 0.0                               # empty interval (should not happen): a point band in the middle
    mid = 0.5 * (WL - WR)
    WL[bad], WR[bad] = mid[bad], -mid[bad]
    th_end = th[0] + 2 * np.pi * np.round((th[-1] - th[0]) / (2 * np.pi))
    return pd.DataFrame(dict(abscissa=np.r_[s, L], curvature=np.r_[kap, kap[0]], dir_mid_line=np.r_[th, th_end],
                             x_mid_line=np.r_[p[:, 0], p[0, 0]], y_mid_line=np.r_[p[:, 1], p[0, 1]],
                             width_no_kerbs_L=np.r_[WL, WL[0]], width_no_kerbs_R=np.r_[WR, WR[0]])), L


# 12/09 steering-limited cornering (--steer_table): full-lock steady-circle radius [m] vs speed [m/s] of the car the
# line is for. a_y(v) <= v^2 / R_lock(v): a turn tighter than the car can steer at that speed is not planned (the
# 12/07 lines planned 2.46 m/s at R 0.86 m, the sim car's full-lock circle at 2.4 m/s is 0.92 m -> it slowed and ran
# wide). Measured 12/09 (sim nominal, kv_test.py): right lock 0.40 (the tighter side, used for both turn directions).
STEER_TABLES = {
    # 12/14 car (new course, logs 1427-1642): full-lock radius vs speed, between steady and braking (the car brakes into
    # the apex and runs wider while braking: 0.95-1.1 m at 1.8-2.5 m/s, steady 0.81 / 0.90 / 1.15 at 1.5 / 2.1 / 2.9 m/s)
    'car1214': ((0.0, 0.78), (1.0, 0.78), (1.5, 0.84), (2.0, 0.95), (2.5, 1.10), (3.0, 1.30), (3.5, 1.55), (4.0, 2.0)),
    'sim1209': ((0.0, 0.85), (0.8, 0.856), (1.2, 0.865), (1.6, 0.879), (2.0, 0.906), (2.4, 0.977), (2.8, 1.157),
                (3.2, 1.446), (3.6, 1.80), (4.0, 2.2)),
    # left lock 0.44 (sim nominal left): with --kmax_right as the geometric limit of the right side
    'sim1209L': ((0.0, 0.775), (0.8, 0.778), (1.2, 0.786), (1.6, 0.800), (2.0, 0.829), (2.4, 0.915), (2.8, 1.124),
                 (3.2, 1.427), (3.6, 1.78), (4.0, 2.2)),
}


def ggv_table(lim):
    import pandas as pd
    rows = []
    tab = STEER_TABLES.get(lim.get('steer') or '', None)
    vs = np.linspace(0.0, lim['v_max'] + 0.5, 6) if tab is None else np.r_[np.arange(0.0, 4.01, 0.2), np.linspace(4.5, lim['v_max'] + 0.5, 6)]
    for v in vs:
        ay = lim['a_lat']
        if tab is not None:
            R = np.interp(v, [a for a, _ in tab], [b for _, b in tab], right=None)
            if v > tab[-1][0]:
                R = tab[-1][1] * (v / tab[-1][0]) ** 2
            ay = float(np.clip(v * v / R, 0.3, lim['a_lat']))
        for t in np.linspace(-np.pi / 2, np.pi / 2, 37):
            rows.append((v, (lim['a_acc'] if t > 0 else lim['a_brake']) * np.sin(t), ay * np.cos(t)))
    return pd.DataFrame(rows, columns=['V', 'ax', 'ay'])


def check(xy, dist, org, res, clearance, need, lim):
    from utils.raceline import resample_closed, tangents_normals, curvature_smooth, lap_time
    from utils.speed_table import speed
    p, _ = resample_closed(np.asarray(xy, float), 0.1)
    H, W = dist.shape

    def at(q):
        ij = np.floor((q - org) / res).astype(int)
        ij[..., 0] = np.clip(ij[..., 0], 0, W - 1)
        ij[..., 1] = np.clip(ij[..., 1], 0, H - 1)
        return dist[ij[..., 1], ij[..., 0]]
    clr = float(at(p).min())
    t, nn = tangents_normals(p)
    body = np.array([(u, w) for u in BODY_LON for w in BODY_LAT])
    pts = p[:, None] + t[:, None] * body[None, :, 0, None] + nn[:, None] * body[None, :, 1, None]
    body_clr = float(at(pts).min())
    kc = curvature_smooth(p, span=0.5)
    kmax = float(np.abs(kc).max())
    tol = res / 2
    if CURV_LIMIT_SIDE is None:
        curv_ok = kmax <= CURV_LIMIT * 1.05
    else:                                              # + = left turn (counter-clockwise)
        curv_ok = kc.max() <= CURV_LIMIT_SIDE[0] * 1.05 and -kc.min() <= CURV_LIMIT_SIDE[1] * 1.05
    ok = clr >= need - tol and body_clr >= need - float(os.environ.get("MLTS_BODY_SLACK", "0.15")) - tol and curv_ok
    a = (p, lim['v_min'], lim['v_max'], lim['a_lat'], lim['a_acc'], lim['a_brake'])
    return dict(feasible=bool(ok), clearance_m=clr, clearance_needed=need, body_clearance_m=body_clr, max_curv=kmax,
                max_curv_left=float(max(kc.max(), 0.0)), max_curv_right=float(max(-kc.min(), 0.0)),
                length_m=float(np.sum(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1))),
                lap_s_combined=float(lap_time(p, speed(*a, combined=True))),
                lap_s_independent=float(lap_time(p, speed(*a, combined=False)))), p


def solve(ref, dist, org, res, clearance, lim, smooth, kmax, rounds=8, step=0.1, log=print):
    from mlts_point_mass import MLTS
    df, L = reference_frame(ref, smooth, band=(dist, org, res, clearance))
    H, W = dist.shape

    def wall(q, sub=5):
        # wall distance of each node's segment to the next node (min over sub points): the check resamples the line,
        # so a coarse map (8 cm cells on the big tracks) can dip below the clearance between nodes
        u = np.linspace(0.0, 1.0, sub, endpoint=False)[:, None, None]
        pts = (q[None] + u * (np.roll(q, -1, 0) - q)[None]).reshape(-1, 2)
        ij = np.floor((pts - org) / res).astype(int)
        ij[:, 0] = np.clip(ij[:, 0], 0, W - 1)
        ij[:, 1] = np.clip(ij[:, 1], 0, H - 1)
        return dist[ij[:, 1], ij[:, 0]].reshape(sub, -1).min(0)
    veh = dict(W_total=0.0, v_max=lim['v_max'], v_min=lim['v_min'], tau_ax=0.03, tau_ay=0.03)
    if isinstance(kmax, tuple):
        veh.update(kappa_max=max(kmax), kappa_max_left=kmax[0], kappa_max_right=kmax[1])
    else:
        veh['kappa_max'] = kmax
    ggv = ggv_table(lim)
    opts = {'ipopt.max_iter': 3000, 'ipopt.max_cpu_time': 120.0, 'ipopt.print_level': 0, 'print_time': 0}
    good = None                                       # last solved (sol, line) of this reference
    frac = 1.0                                        # share of the measured shortfall the band is narrowed by
    for rnd in range(rounds):
        sol = MLTS(df, veh, ggv).solution(x0=[0, 0, 3.0, 0, 0], mesh=step, ipopt_options=opts)
        if not sol['success']:
            log(f'    round {rnd}: {sol["status"]}' + (f' (narrowing x{frac:g})' if good else ''))
            if good is None or frac < 0.3:
                break
            df = prev_df                              # too narrow for the curvature limit: narrow less
            frac *= 0.5
            sol, line = good
            short = clearance - wall(line)
        else:
            line = np.c_[sol['x_trj'], sol['y_trj']][:-1]
            good = (sol, line)
            short = clearance - wall(line)
            log(f'    round {rnd}: lap {sol["time"][-1]:.3f} s (model), wall distance min {clearance - short.max():.3f}')
            if short.max() <= 0.5 * res:              # within the check's tolerance (half a map cell)
                break
        prev_df = df.copy()
        s_l, n_l = np.asarray(sol['abscissa'])[:-1], np.asarray(sol['n'])[:-1]
        s_ref = df['abscissa'].to_numpy()
        df = df.copy()
        for k in np.where(short > 0.5 * res)[0]:          # narrow the band on the side the line is on, +-0.2 m around
            sel = np.abs(((s_ref - s_l[k]) + L / 2) % L - L / 2) < 0.2
            col = 'width_no_kerbs_L' if n_l[k] > 0 else 'width_no_kerbs_R'
            w = df[col].to_numpy().copy()
            w[sel] = np.maximum(np.minimum(w[sel], abs(n_l[k]) - frac * short[k] - 0.005), 0.0)
            df[col] = w
    if good is None:
        return None, None, sol
    sol, line = good
    v = np.asarray(sol['V'])[:-1]
    return line, v, sol


def optimize_track(path, clearance, lim, log=print):
    from scipy.ndimage import distance_transform_edt  # noqa: F401
    t0 = time.time()
    z = np.load(path)
    ref, taut, dist, org, res = corridor(z, clearance)
    # corridors narrower than 2 x clearance: the line can only get as far from the walls as the middle
    import mintime_raceline as M
    from utils.raceline import tangents_normals
    M.offset_bounds(ref[:, :2], tangents_normals(ref[:, :2])[1], dist, org, res, clearance)
    need = float(min(clearance, M.offset_bounds.best_d.min() - res))     # largest wall distance the corridor allows
    out = dict(track=os.path.basename(path), clearance=clearance, clearance_used=need, attempts=[])
    best = None
    lap_len = float(np.sum(np.linalg.norm(np.roll(ref[:, :2], -1, 0) - ref[:, :2], axis=1)))
    step = 0.1 if lap_len < 150.0 else 0.25         # mesh [m]: 0.1 on the race-size courses, 0.25 on the 260-550 m ones
    out['mesh_m'] = step
    if KMAX_SIDE is not None:       # per side: the fallback LOWERS kmax by 0.05 on each side (12/05)
        # (+0.05 gave left R 0.83 m = the car's full lock; with the tighter limit the line hugs the hairpin wall and
        #  fails the body check, a wider turn passes: Qualify1202_rev 0.30 m ok at 1.11 / 1.05, not at 1.16 / 1.05)
        #  12/05 b: one side at a time first (Qualify1202_rev needs the wider left turn, a wider right one breaks it)
        kl, kr = KMAX_SIDE
        tries = ((0.02, KMAX_SIDE), (0.05, KMAX_SIDE), (0.02, (kl - 0.05, kr)), (0.02, (kl, kr - 0.05)),
                 (0.02, (kl - 0.05, kr - 0.05)))
    else:
        tries = ((0.02, KMAX), (0.05, KMAX), (0.02, max(KMAX, KMAX_FALLBACK)))
    for smooth, kmax in tries:   # (KMAX: --kmax)
        # coarse maps (8 cm cells on the big tracks): aim one cell further from the walls than the check needs,
        # the line between the solver's nodes otherwise ends one cell short of the clearance
        target = need + res if res > 0.06 else need
        line, v, sol = solve(ref, dist, org, res, target, lim, smooth, kmax, step=step, log=log)
        att = dict(smooth=smooth, kmax=kmax, status=str(sol['status']) if sol is not None else 'none')
        if line is not None:
            r, p = check(line, dist, org, res, clearance, need, lim)
            att.update(r, model_lap_s=float(sol['time'][-1]))
            if r['feasible']:
                best = (att, p, line, v)
        out['attempts'].append(att)
        log(f"  smooth {smooth} kmax {kmax}: {att['status']} "
            + (f"lap {att['lap_s_combined']:.3f} s (combined table) clr {att['clearance_m']:.3f}/{need:.2f} "
               f"body {att['body_clearance_m']:.3f} k {att['max_curv']:.2f} {'ok' if att['feasible'] else 'INFEASIBLE'}"
               if 'feasible' in att else ''))
        if best is not None:
            break
    out['seconds'] = time.time() - t0
    out['best'] = best[0] if best else None
    return out, (best[1:] if best else None), taut, dist, org, res


def run_one(job):
    path, clearance, lim, outdir, recenter, kmax = job
    if isinstance(kmax, tuple):                      # (kmax_left, kmax_right, check_left, check_right)
        globals()['KMAX_SIDE'] = kmax[:2]
        globals()['CURV_LIMIT_SIDE'] = kmax[2:]
    else:
        globals()['KMAX'] = kmax                     # spawned worker: module setting from --kmax
    msgs = []
    log = lambda s: msgs.append(s)   # noqa: E731
    try:
        rep, res_line, taut, dist, org, res = optimize_track(path, clearance, lim, log)
    except Exception as e:                                       # keep going over a whole track family
        return dict(track=os.path.basename(path), error=repr(e)), [f'  ERROR {e!r}']
    z = np.load(path)
    d = {k: z[k] for k in z.files}
    if res_line is None:
        msgs.append('  -> no feasible line: stored line kept')
        rep['kept_stored'] = True
    else:
        p, line, v = res_line
        from utils.raceline import resample_closed
        d['raceline'] = p.astype(np.float32)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([line, line[:1]]), axis=0), axis=1))]
        sp = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
        d['raceline_v'] = np.interp(sp[:-1] / sp[-1] * s[-1], s[:-1], v).astype(np.float32)   # optimal speed
        d['raceline_source'] = np.array('mlts_1203')
    if recenter:
        import mintime_raceline as M
        c, wl, wr = M.centered_reference(taut, dist, org, res)
        k = int(np.argmin(np.sum((c - z['centerline'][0]) ** 2, 1)))
        c, wl, wr = np.roll(c, -k, 0), np.roll(wl, -k), np.roll(wr, -k)
        d.update(centerline=c.astype(np.float32), w_left=wl.astype(np.float32), w_right=wr.astype(np.float32),
                 length=float(np.sum(np.linalg.norm(np.roll(c, -1, axis=0) - c, axis=1))))
    np.savez_compressed(os.path.join(outdir, os.path.basename(path)), **d)
    b = rep.get('best')
    msgs.append(f"  -> {'%.3f s (combined), %.3f s (independent table)' % (b['lap_s_combined'], b['lap_s_independent']) if b else 'stored'}"
                f", {rep['seconds']:.0f} s")
    return rep, msgs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('tracks', nargs='+')
    ap.add_argument('--out', required=True)
    ap.add_argument('--clearance', type=float, default=0.35, help='[m] line (car centre) to wall')
    ap.add_argument('--a_lat', type=float, default=LIMITS['a_lat'])
    ap.add_argument('--a_acc', type=float, default=LIMITS['a_acc'])
    ap.add_argument('--a_brake', type=float, default=LIMITS['a_brake'])
    ap.add_argument('--v_max', type=float, default=LIMITS['v_max'])
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--kmax', type=float, default=KMAX, help='[1/m] path curvature limit of the optimizer')
    ap.add_argument('--kmax_left', type=float, default=None, help='[1/m] per side (with --kmax_right), 12/05: 1.11 (R 0.90 m); 12/04 was 1.05')
    ap.add_argument('--kmax_right', type=float, default=None, help='[1/m] 12/05: 1.05 (R 0.95 m); 12/04 was 1.30')
    ap.add_argument('--check_left', type=float, default=1.18, help='[1/m] check limit left (measured full-lock circle, 12/05; 12/04 1.08)')
    ap.add_argument('--check_right', type=float, default=1.10, help='[1/m] check limit right (measured full-lock circle, 12/05; 12/04 CURV_LIMIT)')
    ap.add_argument('--steer_table', default='', help='12/09: steering-limited cornering table (STEER_TABLES key, e.g. sim1209)')
    ap.add_argument('--recenter', action='store_true', help='also replace the centerline by the re-centred taut reference')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    lim = dict(LIMITS, a_lat=a.a_lat, a_acc=a.a_acc, a_brake=a.a_brake, v_max=a.v_max)
    if a.steer_table:
        lim['steer'] = a.steer_table
    km = (a.kmax_left, a.kmax_right, a.check_left, a.check_right) if a.kmax_left is not None else a.kmax
    jobs = [(t, a.clearance, lim, a.out, a.recenter, km) for t in a.tracks]
    rep = dict(limits=lim, clearance=a.clearance, kmax=km, tracks=[])
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    with mp.get_context('spawn').Pool(min(a.workers, len(jobs))) as pool:
        for r, msgs in pool.imap_unordered(run_one, jobs):
            print(r['track'], *msgs, sep='\n', flush=True)
            rep['tracks'].append(r)
            json.dump(rep, open(os.path.join(a.out, 'report.json'), 'w'), indent=1)
    n_ok = sum(1 for r in rep['tracks'] if r.get('best'))
    print(f'{n_ok}/{len(rep["tracks"])} tracks with a new line')


if __name__ == '__main__':
    main()
