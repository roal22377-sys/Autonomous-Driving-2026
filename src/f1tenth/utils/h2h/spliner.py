'''
Spliner evasion profile (docs/H2H_PORT_DESIGN_1210.md, A1 spliner.py).

Ported from ForzaETH race_stack (github.com/ForzaETH/race_stack, branch ros2-humble, MIT License, Copyright (c) 2024
ForzaETH, full text in src/f1tenth/third_party/ForzaETH_race_stack_LICENSE), planner/spliner/spliner/
spline_planner.py (+ the parts of planner/local_planner local_planner.py that splice / keep the spline):
  - the closest considered obstacle only; constant prediction of its apex by fixed_pred_time 0.15 s x (vs, vd)
  - `_more_space`: free gap on each side = the race line's wall distance at s_apex minus the obstacle edge,
    min_space = evasion_dist + margin; only one side with min_space -> that side, both or neither -> the side with the
    smaller |d_apex| (closer to the race line, a tie goes left); d_apex = edge +/- evasion_dist, clipped to 0 if it
    would cross the race line
  - knots s_apex + c x (-4, -3, -1.5, 0, 2, 3, 4) with d = (0, 0, 0, d_apex, 0, 0, 0), cubic
    InterpolatedUnivariateSpline clipped to [0, d_apex]; c = clip(1 + v_ego / v_max, 1, 1.5), x 1.75 when the pass is
    on the outside of the corner (sign of the race-line curvature summed over 2 m from s_apex)
Changes (design A1 / A3):
  - the clipped spline is tabulated once (P(u) on a 0.01 grid, `profile_table`): d(s) = d_apex P((s - s_apex) / c),
    no scipy call per step, and the simulator must use the same table. The table is smoothed (Gaussian, 0.2 in u):
    the clipped spline has kinks at its zero crossings (see profile_table)
  - obstacles considered by their EDGE: |d| - size/2 < edge_tresh 0.30 (ForzaETH: centre |d| < 0.4)
  - bound check on the course EDT at every spline sample with |d| > 0.1: EDT >= half width 0.15 + margin 0.10
    (ForzaETH: |d| <= |bound| - 0.15 at the path centre, which lets the car's side touch the wall)
  - the race line's wall distances along its normals come from the course EDT (LineFrame.bl / br)
  - speed on the offset path: the simulator's curvature limit sqrt(plan_alat / |k_path|) (replaces ForzaETH's x0.9
    on the inside), k_path = k / (1 - k d) + d''
  - evasion_dist 0.50 (centre-to-centre ~0.65 for a 0.3 m box, as the simulator's ot_width)
  - option outside_min_k (default 0 = ForzaETH): a curvature deadband for the x1.75 outside stretch
'''
import numpy as np

from utils.h2h.tracking import wrap_s

SPLINE_DEFAULT = dict(
    knots=(-4.0, -3.0, -1.5, 0.0, 2.0, 3.0, 4.0),
    c_range=(1.0, 1.5), outside=1.75, outside_len=2.0,
    outside_min_k=0.0,     # [1/m] (option) "outside of the corner" only if the mean |curvature| over outside_len is
                           # above this. 0 = ForzaETH: the sign alone, which flips with tiny curvatures on a straight
                           # (c 1.5 <-> 2.6). 0.05 makes it deterministic but the straight passes sharper (kinematic
                           # follower with 0.25 s lag, 0.3 m box: clearance 0.09 m at c 1.5 vs 0.16 m at c 2.6)
    evasion=0.50,          # [m] obstacle edge -> path centre at the apex (ForzaETH evasion_dist; yaml 0.35)
    edge_tresh=0.30,       # [m] obstacle considered if its edge is within this of the race line
    lookahead=10.0,        # [m] ... and at most this far ahead after the prediction
    pred_t=0.15,           # [s] constant-velocity apex prediction (ForzaETH fixed_pred_time)
    v_max=8.0,             # [m/s] for c (the preview plan's v_max)
    half_width=0.15, margin=0.10,   # [m] EDT at the spline samples >= half_width + margin
    d_small=0.10,          # [m] samples with |d| below this are not bound-checked (ForzaETH 0.1)
    sample=0.2,            # [m] spline sample spacing for the bound check
    plan_alat=6.0,         # [m/s^2] speed limit on the offset path's curvature (simulator plan_alat)
)


def profile_table(knots=SPLINE_DEFAULT['knots'], step=0.01, smooth=0.2):
    '''(u, P(u)): the clipped cubic spline through the knots with value 1 at u = 0, 0 elsewhere (ForzaETH), then
    smoothed with a Gaussian of `smooth` (u units) and scaled back to a peak of 1. The clipping leaves kinks where the
    spline crosses 0 (the main lobe starts at u = -1.5 with slope 0.5: an 18 deg heading step at D 0.65, c 1, and a
    one-sample curvature spike of ~3 1/m in the preview features); smoothing turns them into curvatures below the
    lobe's own (max |P''| 1.5). Table over [-5, 5] (0 outside the knots before smoothing).'''
    from scipy.interpolate import InterpolatedUnivariateSpline
    kn = np.asarray(knots, float)
    sp = InterpolatedUnivariateSpline(kn, (kn == 0.0).astype(float), k=3)
    u = np.round(np.arange(kn[0] - 1.0, kn[-1] + 1.0 + 0.5 * step, step), 6)
    P = np.where((u >= kn[0]) & (u <= kn[-1]), np.clip(sp(u), 0.0, 1.0), 0.0)
    if smooth > 0:
        g = np.arange(-4 * smooth, 4 * smooth + 0.5 * step, step)
        w = np.exp(-0.5 * (g / smooth) ** 2)
        P = np.convolve(P, w / w.sum(), mode='same')
        P = P / P.max()
    return u, P


class Spliner:
    def __init__(self, cmap, cfg=None):
        self.cmap = cmap
        self.cfg = dict(SPLINE_DEFAULT, **(cfg or {}))
        self.U, self.P = profile_table(self.cfg['knots'])

    def prof(self, u):
        return np.interp(u, self.U, self.P, left=0.0, right=0.0)

    def offset(self, lf, plan, s):
        '''lateral offset [m] of the planned path at line positions s (0 without a plan)'''
        if plan is None:
            return np.zeros(np.shape(s))
        u = wrap_s(np.asarray(s, float) - plan['s_apex'], lf.L) / plan['c']
        return plan['D'] * self.prof(u)

    def considered(self, ob, gap):
        '''ForzaETH _obs_filtering on the edge: near the line, ahead within the lookahead (after the prediction)'''
        c = self.cfg
        g = gap + c['pred_t'] * ob['vs']
        return abs(ob['d']) - 0.5 * ob['size'] < c['edge_tresh'] and -0.5 < g <= c['lookahead']

    def plan(self, lf, ob, ego_v, force_side=0):
        '''one obstacle (dict s, d, vs, vd, size) -> plan dict (valid, side +1 left / -1 right, D, c, s_apex, ...).
        force_side: keep this side (side lock), 0 = choose'''
        c = self.cfg
        s_a = (ob['s'] + c['pred_t'] * ob['vs']) % lf.L
        d_a = ob['d'] + c['pred_t'] * ob['vd']
        half = 0.5 * ob['size']
        le, re = d_a + half, d_a - half
        i = int(lf.index(s_a))
        gap_l, gap_r = lf.bl[i] - le, re + lf.br[i]
        need = c['evasion'] + c['margin']
        if force_side:
            side = force_side
        elif (gap_l >= need) != (gap_r >= need):
            side = 1 if gap_l >= need else -1
        else:
            side = 1 if abs(le + c['evasion']) <= abs(re - c['evasion']) else -1
        D = max(0.0, le + c['evasion']) if side > 0 else min(0.0, re - c['evasion'])
        cc = float(np.clip(1.0 + ego_v / c['v_max'], *c['c_range']))
        n_out = max(int(round(c['outside_len'] / lf.ds)), 1)
        ksum = float(lf.k[(i + np.arange(n_out)) % lf.n].sum())
        outside = ((ksum > 0 and D < 0) or (ksum < 0 and D > 0)) and abs(ksum) / n_out > c['outside_min_k']
        if outside:
            cc *= c['outside']
        p = dict(valid=True, side=side, D=D, c=cc, s_apex=s_a, d_apex=d_a, outside=outside, reason='',
                 gap_l=float(gap_l), gap_r=float(gap_r), min_edt=np.inf)
        # bound check: EDT at the samples of the deviating part
        u = np.arange(self.U[0] * cc, self.U[-1] * cc + 1e-9, c['sample'])
        d = D * self.prof(u / cc)
        m = np.abs(d) > c['d_small']
        if m.any():
            x, y = lf.xy_at(s_a + u[m], d[m])
            e = self.cmap.dist(x, y)
            p['min_edt'] = float(e.min())
            if p['min_edt'] < c['half_width'] + c['margin']:
                p['valid'], p['reason'] = False, 'bounds'
        return p

    def path_curv(self, lf, plan, idx):
        '''curvature of the offset path at line indices idx (array): k / (1 - k d) + d\'\''''
        s = np.asarray(idx, float) * lf.ds
        d0 = self.offset(lf, plan, s)
        dm, dp = self.offset(lf, plan, s - lf.ds), self.offset(lf, plan, s + lf.ds)
        k = lf.k[np.asarray(idx) % lf.n]
        return k / np.maximum(1.0 - k * d0, 0.2) + (dp - 2.0 * d0 + dm) / (lf.ds * lf.ds), d0, dm, dp

    def v_limit(self, kpath):
        return np.sqrt(self.cfg['plan_alat'] / np.maximum(np.abs(kpath), 1e-3))
