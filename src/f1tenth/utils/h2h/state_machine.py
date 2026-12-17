'''
GB_TRACK / TRAILING / OVERTAKE state machine, trailing speed and the preview-feature modification
(docs/H2H_PORT_DESIGN_1210.md, A1 state_machine.py + preview_mod.py, B2.5 / B2.7).

Ported from ForzaETH race_stack (github.com/ForzaETH/race_stack, branch ros2-humble, MIT License, Copyright (c) 2024
ForzaETH, full text in src/f1tenth/third_party/ForzaETH_race_stack_LICENSE):
  - state_machine/state_machine/{state_machine,transitions}.py:
      GB_TRACK -> TRAILING when an obstacle is within gb_horizon 6.9 m ahead near the line;
      TRAILING -> OVERTAKE when the line is not free, the car is in an overtaking sector, a valid spline exists, the
      last side switch is more than 0.2 s old and `_check_ofree` (no obstacle on the spline within 6.9 m, 0.3 m);
      OVERTAKE -> TRAILING when the spline becomes invalid or blocked, -> GB_TRACK with the line free;
      TRAILING -> GB_TRACK when the line is free and |ego d| < 0.4; no direct GB -> OVERTAKE;
      the side cannot change while |ego d| > 0.25 (`_check_ot_side_possible`)
  - planner/local_planner local_planner.py: the last valid spline is kept (splini_ttl 2 s) and driven after the pass;
    TRAILING drives the race line, or the last spline while the car is more than 0.4 m off the line
Changes (design):
  - obstacles near the line by their EDGE (|d| - size/2 < 0.30) instead of the centre (|d| < 0.4)
  - o_free also by the edge: |d_path(s_obs) - d_obs| - size/2 < ofree_lat blocks
  - after the pass the last spline is frozen until the ego is past s_apex + 4c, or 2 s (A1)
  - trailing speed: the simulator's RSS stop-distance cap (B2.7 recommendation, `trailing_speed` below, the one
    function the simulator must match) with ForzaETH's blind_trailing_speed 1.5 m/s floor when the obstacle is not
    seen, applied to the preview speeds AND (active mode) as a hard clamp on the speed command; ForzaETH's PD
    (controller/map.py trailing_controller: kp 1, kd 0.2, gap_ref 1.5) is NOT used
  - the preview modification is a numpy twin of the simulator's GpuH2HEnv._preview_mod (utils/gpu_h2h.py)
'''
import numpy as np

GB, TRAIL, OT = 'GB', 'TRAIL', 'OT'

SM_DEFAULT = dict(
    gb_horizon=6.9,        # [m] TRAILING trigger distance (ForzaETH gb_horizon_m)
    edge_tresh=0.30,       # [m] obstacle edge within this of the race line = "on the line"
    ofree_lat=0.30,        # [m] o_free: path centre to obstacle edge
    ey_back=0.4,           # [m] TRAILING -> GB only with |e_y| below this; above it TRAILING keeps the last spline
    side_lock_d=0.25,      # [m] the side does not change while |e_y| is above this
    side_hyst=0.2,         # [s] after a side change OVERTAKE is refused this long
    ttl=2.0,               # [s] a frozen spline is kept at most this long
    ot_sectors=None,       # optional [[s0, s1], ...] [m] along the race line where OVERTAKE is allowed (None: all)
    ot_static_anywhere=False,  # (12/16) True: evading a STATIC target (a stopped car / object, kind 'static') is allowed outside
                               # ot_sectors too (with ot_sectors alone the car waited behind a stopped car outside the sector forever)
    # (12/17 h2h-verify) STATIC-ONLY PASS: a target (any kind) whose reported speed stayed below ot_stopped_v for ot_stopped_t s
    # (a crashed car waiting for the marshals, a box) may be passed outside ot_sectors with the normal Spliner checks (valid
    # path inside the walls by spline margin, o_free, side hysteresis). 0 = off (TRAIL only: the 12/16 user decision)
    ot_stopped_t=0.0,
    # (12/17 h2h-verify, GPT r191 #6) TRAIL ONLY: no overtaking spline is planned, cached (last_plan) or driven in TRAIL / GB; the
    # preview stays on the race line (ot_sectors [] alone still let TRAIL drive the cached spline when |d_e| > ey_back or a target
    # was beside us: car logs 1940 / 2002 / 2018 / 2204 had 184 / 72 / 7 / 20 TRAIL rows with path=1 = steering away from the line).
    # A static-only pass (ot_stopped_t > 0, target stopped long enough) still plans. False = old behaviour
    trail_only=False,
    ot_stopped_v=0.3,
    # trailing speed (B2.7): RSS stop distance, simulator DEFAULT_H2H safe_*
    safe_gap=1.0,          # [m] centre-to-centre gap left at standstill
    vs_tau=0.0,            # (12/16 22:50, P32) [s] low-pass of each track's speed along the line before the RSS law (0 = off)
    safe_gap_static=0.0,   # (12/16 21:15, P27 spec 4) [m] added to safe_gap for a target slower than static_v_gap (a stopped box /
    static_v_gap=0.3,      # car / person): the STOP + low-speed roll-out left 0.44 m body gap behind a box seen from 12 m
    safe_a_ego=3.0, safe_a_opp=4.5, safe_t_react=0.2,
    safe_range=10.0,       # [m] cap from obstacles up to this far ahead
    safe_lat=0.30,         # [m] ... whose edge is within this of the planned path centre (ego half width + 0.15)
    v_blind=1.5,           # [m/s] floor when the obstacle is not seen in the current frame (ForzaETH blind_trailing_speed)
    blind_gap=1.5,         # [m] ... and farther than this
    # (12/12) obstacles that were NEVER seen moving (pushed barriers, ghosts of moved walls) are planned around only if
    # their edge is within this of the race line; None = every confirmed obstacle (ForzaETH). Final: no obstacles on the
    # course, the walls move between matches -> a pushed wall must not make the car trail / stop; the policy drives around
    # walls itself (trained on wall-shift variants). Objects on the line (e.g. a crashed car) still count.
    static_line_tol=None,
    # (12/12) SWEPT LATERAL PREDICTION (Predictive Spliner idea, no GP): an obstacle counts as on the line / blocks the
    # path if it does so now OR at the time we reach it (gap / closing speed, at most pred_lat_t s; pred_lat_t when not
    # closing), using its lateral speed (at most pred_lat_max m of motion). 0 = off (ForzaETH, simulator parity default)
    pred_lat_t=0.0,
    pred_lat_max=0.4,
    # (12/13) from the switching probes (113): contacts came when the planner returned to the race line while the car was
    # still beside the opponent, or trailed on a stale path without a cap; walls when the cap fell below ~1 m/s.
    pass_back=0.0,         # [m] TRAIL / OT -> GB only once on-line obstacles are this far behind (0 = ForzaETH: gap <= 0)
    ego_lat_cap=False,     # trailing cap also for obstacles ahead in front of the car's CURRENT lateral position
    stop_below=0.0,        # [m/s] a trailing cap below this becomes 0 (wait) instead of a crawl the policy cannot drive
    trail_cap_all=False,   # (12/13) in TRAIL every on-line obstacle ahead caps the speed, even when the (stale) path passes
                           # beside it: TRAIL on the last spline was an unvalidated overtake (sim contacts at 2-3 m/s closing)
    # (12/16 19:20) TWO-STAGE EGO BRAKING in the RSS law: below safe_v_low [m/s] the car brakes at most safe_a_low [m/s^2] (the node's
    # VESC guard slew_low_down 3.0 below slew_low_v 3.0 m/s stays on under a cap > 0 with h2h_keep_guard), above it safe_a_ego.
    # None / 0 = one rate (safe_a_ego) as before
    safe_a_low=None,
    safe_v_low=3.0,
    # (12/16 19:20) GAP-HOLDING FOLLOW LAW (planner.H2H, a moving target only): cap = min(RSS, smoothed(v_opp + follow_k (gap - gap_ref))),
    # gap_ref = max(follow_gap_min, RSS equilibrium gap at v_opp + follow_margin); the smoothed value rises at most follow_up and falls
    # at most follow_dn [m/s^2], and changes direction only past follow_db [m/s] (no up / down chatter). 0 = off (RSS alone)
    # (12/16 20:30 v2, car 1940 P25) the leader speed is wheel speed + d(gap)/dt of MEASURED gaps (Theil-Sen over follow_win s, EMA
    # follow_tau s; a gap jump > follow_jump m restarts it), moving above follow_vmin (stopped again below follow_vmin_off); the cap
    # is >= follow_vfloor while it moves, 0 below follow_stop_gap, bounded by the RSS law with follow_safe_gap (no stop_below); the
    # node allows the start kick past the cap when cap >= follow_kick_min and gap >= follow_kick_gap
    follow_k=0.0,          # [1/s]
    follow_margin=0.3,     # [m]
    follow_gap_min=1.5,    # [m]
    follow_vmin=0.35,      # [m/s]
    follow_vmin_off=0.2,   # [m/s]
    follow_up=1.5, follow_dn=2.5, follow_db=0.1,
    follow_win=0.8, follow_tau=0.3, follow_jump=0.6,
    follow_vfloor=0.4, follow_stop_gap=0.8, follow_safe_gap=0.9,
    follow_cont=False, follow_cont_dd=0.5, follow_hard_gap=0.0, new_inherit_r=0.0, follow_t_react=0.0, follow_kf=False, follow_init_bound=False, follow_floor_v=0.0, follow_appr=False, static_pass=None, sp_car_w=0.30, side_hold=False,
    # (12/17 P43 side_hold: NO SIDE BY SIDE, planner._side_rule) lateral [m, centres], zone ahead / alongside [m], fall-back speed below the
    # car [m/s], decel / rise [m/s^2], follow gap and gain, hold out of view [s], min speed to engage [m/s], stopped release [s], react [s]
    side_lat=1.2, side_lat_hold=1.5, side_gap=10.0, side_back=2.0, side_dv=0.3, side_dn=2.5, side_up=1.5, side_ref=2.2, side_k=0.5,
    side_hold_t=1.5, side_vmin=0.3, side_stop_t=2.0, side_t_react=0.55, side_pred=0.6,
    # (12/17 P44) planner._stop_curve [a_min, a_max, gap_stop, t_react, hold_s] (None = off); follow_gap_slow [v_below, gap] (None = off);
    # follow_cont_vmin: the follow law's measured speed above which a 'static' label does not stop a followed target (old 0.5)
    side_age=0.0, side_lost_gap=None, side_pass=None, side_pass_win=None, ghost_zone=None, cap_confirm=None, cap_persist=None, cap_persist_thin=None,   # (12/17 P45) side latch: min confirmed track age [s] (0 = off); release when lost > side_pred s ahead by > this [m] (None = off)
    stop_curve=None, stop_hold_gap=5.0, stop_curve_vlow=1.5, stop_ghost_free=False, blind_slow=None, follow_gap_slow=None, follow_cont_vmin=0.5,   # (12/17 P41 / r196 v18) planner.follow; off = old
    follow_kick_min=0.3, follow_kick_gap=1.3,
    static_line_ego=0.0,   # (12/17 r191 #8) [m] a never-moving object off the line still counts when |d - d_e| - size/2 < this (planner)
    static_line_pred=0.0,  # (12/17) [s] ... or when its lateral motion brings it within static_line_tol in this time (a person walking in)
    # (12/17 Codex r192 E: P38 0024 the five speed features went flat to the cap 2.67 / 1.47 while the policy steered left) True = old:
    # the trailing cap also replaces the policy's preview speeds (min with the cap); False = the speed features are left as they are and
    # only the command cap slows the car (the offset path's curvature speeds still apply)
    feat_cap=True,
    # (12/17 P51, car 0853 t 180.6 loop exit: the car ahead at d -0.39, our real path there d -0.25 .. -0.38, the race line d 0 -> dropped
    # as a wall piece until it moved) path_prof: lateral offset [m] we really drive, uniform bins over the lap (planner._path_d); path_tol:
    # a never-moving object counts when its edge is within this of that path (besides static_line_tol about the line); path_lat: the same for
    # the trailing cap (besides safe_lat); near_confirm: planner._near_car; launch_confirm (P56): planner._launch_car. None / 0 = old
    path_prof=None, path_tol=0.0, path_lat=0.0, near_confirm=None, launch_confirm=None,
    follow_strict=False,   # (12/17 h2h-verify, GPT r191 #10A) follow state per target id; a static target gets no follow credit (planner.follow)
)


def ego_stop_dist(v, cfg):
    '''(12/16) braking distance [m] from v with the two-stage ego braking (safe_a_low below safe_v_low, safe_a_ego above), no reaction'''
    ae = cfg['safe_a_ego']
    al, vl = cfg.get('safe_a_low') or ae, cfg.get('safe_v_low') or 0.0
    v = max(float(v), 0.0)
    if al >= ae or vl <= 0.0 or v <= vl:
        return v * v / (2.0 * (al if (al < ae and vl > 0.0) else ae))
    return vl * vl / (2.0 * al) + (v * v - vl * vl) / (2.0 * ae)


def follow_gap(vo, cfg):
    '''(12/16) centre gap at which the RSS cap equals the target's speed vo (the closest steady following distance)'''
    vo = max(float(vo), 0.0)
    return cfg['safe_gap'] + vo * cfg['safe_t_react'] + ego_stop_dist(vo, cfg) - vo * vo / (2.0 * cfg['safe_a_opp'])


def predicted_d(o, v_e, cfg):
    '''(12/12) lateral position of obstacle o (dict gap, d, vs, vd) when the ego reaches it (see pred_lat_t)'''
    T = cfg.get('pred_lat_t', 0.0) or 0.0
    if T <= 0:
        return o['d']
    close = float(v_e) - float(o['vs'])
    t = min(max(float(o['gap']), 0.0) / close, T) if close > 0.3 else T
    m = cfg.get('pred_lat_max', 0.4)
    return o['d'] + float(np.clip(o['vd'] * t, -m, m))


def trailing_speed(gap, v_opp, visible, cfg=SM_DEFAULT):
    '''THE trailing speed law (car and simulator must use the same one, design B2.7): the highest speed from which
    the ego, braking at safe_a_ego after safe_t_react, still stops safe_gap behind an obstacle `gap` m ahead (centre
    to centre along the line) that brakes at safe_a_opp from v_opp; at least v_blind when it is not seen and
    farther than blind_gap.'''
    vo = max(float(v_opp), 0.0)
    ae, ao, tr = cfg['safe_a_ego'], cfg['safe_a_opp'], cfg['safe_t_react']
    # (12/10) RSS with the EGO's reaction time: v*tr + v^2 / (2 ae) <= gap - safe_gap + vo^2 / (2 ao). The first version
    # subtracted vo*tr (the opponent's speed), so a standing box (vo = 0) had no reaction term and the sim stopped
    # 0.47 m centre-to-centre (4 cm to the box) instead of safe_gap 1.0 m
    sg_ = cfg['safe_gap'] + (float(cfg.get('safe_gap_static', 0.0) or 0.0) if vo < float(cfg.get('static_v_gap', 0.3)) else 0.0)
    room = max(float(gap) - sg_, 0.0)
    v = max(float(np.sqrt((ae * tr) ** 2 + 2.0 * ae * room + (ae / ao) * vo * vo)) - ae * tr, 0.0)
    al, vl = cfg.get('safe_a_low') or ae, cfg.get('safe_v_low') or 0.0
    if al < ae and vl > 0.0:
        # (12/16 19:20) two-stage braking: v tr + d_stop(v) <= room + vo^2 / (2 ao), d_stop with al below vl and ae above
        R = room + vo * vo / (2.0 * ao)
        v = max(float(np.sqrt((al * tr) ** 2 + 2.0 * al * R)) - al * tr, 0.0)
        if v > vl:
            R2 = R - vl * vl * (1.0 / (2.0 * al) - 1.0 / (2.0 * ae))
            v = max(float(np.sqrt((ae * tr) ** 2 + 2.0 * ae * R2)) - ae * tr, 0.0)
    if not visible and gap > cfg['blind_gap'] and vo > 0.3:
        # (12/16, r131 P0) the blind floor only for a MOVING target (occluded opponent); a stopped one that drops out of sight at
        # 1.5 m raised the cap from 0 to v_blind 1.5 m/s toward it
        v = max(v, cfg['v_blind'])
    if v < (cfg.get('stop_below', 0.0) or 0.0):
        v = 0.0                          # (12/13) wait instead of an undrivable crawl
    return v


class StateMachine:
    def __init__(self, cfg=None):
        self.cfg = dict(SM_DEFAULT, **(cfg or {}))
        self.reset()

    def reset(self):
        self.mode = GB
        self.side, self.t_side = 0, -1e9
        self.last_plan, self.t_plan = None, -1e9
        self.frozen = None
        self.stop_since = {}            # (12/17) track id -> time its speed fell below ot_stopped_v (static-only pass)

    def _in_sector(self, s):
        sec = self.cfg['ot_sectors']
        return sec is None or any(a <= s <= b if a <= b else (s >= a or s <= b) for a, b in sec)

    def step(self, t, lf, spl, obs, s_e, d_e, v_e):
        '''obs: reported tracks (dicts s, d, vs, vd, size, gap, visible, id, kind). -> result dict (mode, path plan
        driven now or None, v_trail, reason, target, plan)'''
        c = self.cfg
        on_line = [o for o in obs if 0.0 < o['gap'] <= c['gb_horizon']
                   and min(abs(o['d']), abs(predicted_d(o, v_e, c))) - 0.5 * o['size'] < c['edge_tresh']]
        line_free = not on_line
        pb = c.get('pass_back', 0.0) or 0.0
        beside = [o for o in obs if pb > 0 and -pb < o['gap'] <= 0.0
                  and min(abs(o['d']), abs(predicted_d(o, v_e, c))) - 0.5 * o['size'] < c['edge_tresh']]
        line_free_back = line_free and not beside
        cons = [o for o in obs if spl.considered(o, o['gap'])]
        target = min(cons, key=lambda o: o['gap']) if cons else None
        plan, reason = None, ''
        stopped_ok = False
        ost = float(c.get('ot_stopped_t', 0.0) or 0.0)
        if ost > 0:                     # (12/17) static-only pass: stopped for ot_stopped_t s
            seen = set()
            for o in obs:
                k_ = o.get('id')
                seen.add(k_)
                if o.get('kind') == 'static' or abs(float(o.get('vs', 9.0))) < float(c.get('ot_stopped_v', 0.3)):
                    self.stop_since.setdefault(k_, t)
                else:
                    self.stop_since.pop(k_, None)
            for k_ in [q for q in self.stop_since if q not in seen]:
                self.stop_since.pop(k_, None)
            if target is not None and t - self.stop_since.get(target.get('id'), t) >= ost:
                stopped_ok = True
        tonly = bool(c.get('trail_only')) and not stopped_ok and self.mode != OT
        if tonly:                       # (12/17) TRAIL ONLY: nothing planned, nothing cached
            self.last_plan, self.frozen = None, None
            if target is not None:
                reason = 'trail_only'
        if target is not None and not tonly:
            lock = self.side if (self.side and abs(d_e) > c['side_lock_d']) else 0
            plan = spl.plan(lf, target, v_e, force_side=lock)
            if plan['side'] != self.side:
                self.side, self.t_side = plan['side'], t
            if plan['valid']:
                # o_free: no obstacle on the spline within the horizon
                for o in obs:
                    if -0.5 < o['gap'] <= c['gb_horizon']:
                        dp = float(spl.offset(lf, plan, o['s']))
                        dq = predicted_d(o, v_e, c)
                        if min(abs(dp - o['d']), abs(dp - dq)) - 0.5 * o['size'] < c['ofree_lat']:
                            plan['valid'], plan['reason'] = False, 'ofree'
                            break
            reason = plan['reason']
        hyst_ok = t - self.t_side >= c['side_hyst']
        sector_ok = self._in_sector(s_e) or (bool(c.get('ot_static_anywhere')) and target is not None
                                             and target.get('kind') == 'static')
        if stopped_ok:
            sector_ok = True
        ot_ok = plan is not None and plan['valid'] and hyst_ok and sector_ok
        if plan is not None and plan['valid'] and not ot_ok:
            reason = 'hyst' if not hyst_ok else 'sector'
        if plan is not None and plan['valid']:
            self.last_plan, self.t_plan = plan, t
        prev = self.mode
        if self.mode == GB:
            if not line_free:
                self.mode = TRAIL
        elif self.mode == TRAIL:
            if line_free_back and abs(d_e) < c['ey_back']:
                self.mode = GB
            elif not line_free and ot_ok:
                self.mode = OT
        elif self.mode == OT:
            if line_free_back:
                self.mode = GB
                self.frozen = (self.last_plan, t) if self.last_plan is not None else None
            elif not line_free and not (plan is not None and plan['valid']):
                self.mode = TRAIL
        if self.mode == OT and prev != OT:
            self.frozen = None
        # path driven now
        path = None
        if self.mode == OT and plan is not None and plan['valid']:
            path = plan
        elif self.mode == OT and beside and self.last_plan is not None and t - self.t_plan <= c['ttl']:
            path = self.last_plan                # (12/13) target beside us (no new plan): hold the last offset
        elif self.mode == OT:
            path = None                          # (OT stays without a valid plan only while the target is beside us)
        else:
            if self.frozen is not None:
                fp, t0 = self.frozen
                if t - t0 > c['ttl'] or lf.gap(s_e, fp['s_apex']) > 4.0 * fp['c']:
                    self.frozen = None
            if self.mode == GB and self.frozen is not None:
                path = self.frozen[0]
            elif self.mode == TRAIL and (abs(d_e) > c['ey_back'] or beside) and self.last_plan is not None \
                    and t - self.t_plan <= c['ttl']:
                path = self.last_plan            # (12/13) also while an on-line obstacle is still beside us
        # trailing cap: obstacles ahead whose edge is near the path driven now
        v_trail, cap_by = None, None
        trail_all = bool(c.get('trail_cap_all')) and self.mode == TRAIL
        for o in obs:
            if 0.0 < o['gap'] <= c['safe_range']:
                dp = float(spl.offset(lf, path, o['s'])) if path is not None else 0.0
                near = abs(dp - o['d']) - 0.5 * o['size'] < c['safe_lat']
                if c.get('ego_lat_cap'):          # (12/13) also what is in front of the car where it is now
                    near = near or abs(d_e - o['d']) - 0.5 * o['size'] < c['safe_lat']
                if trail_all and any(o is q for q in on_line):
                    near = True
                if float(c.get('path_lat') or 0.0) > 0 and o.get('d_path') is not None:     # (12/17 P51) the path we really drive
                    near = near or abs(float(o['d_path']) - o['d']) - 0.5 * o['size'] < float(c['path_lat'])
                if near:
                    v = trailing_speed(o['gap'], o['vs'], o['visible'], c)
                    if v_trail is None or v < v_trail:
                        v_trail, cap_by = v, o
        return dict(mode=self.mode, path=path, plan=plan, target=target, reason=reason, v_trail=v_trail,
                    cap_by=cap_by, line_free=line_free)


def preview_mod(feat, lf, spl, i, path, ck, cv, v_trail=None, to_policy=None):
    '''numpy twin of the simulator's GpuH2HEnv._preview_mod: the preview features [e_y, e_psi, kk(8), vv(4), valid]
    of the race line -> those of the offset path (+ curvature speed limit) and the trailing cap on the speeds.
    ck / cv: index offsets of the curvature / speed samples (TrackPreview.ck / .cv). -> (features, min vlim)'''
    f = np.array(feat, np.float32, copy=True)
    vmin = None
    conv = to_policy or (lambda v: v)
    if path is not None:
        ds, n = lf.ds, lf.n
        d3 = spl.offset(lf, path, (i + np.array([-1, 0, 1])) * ds)
        f[0] = np.clip(f[0] - d3[1], -2.0, 2.0)
        f[1] = f[1] - np.arctan((d3[2] - d3[0]) / (2.0 * ds))
        jk = i + np.asarray(ck)
        dk = [spl.offset(lf, path, (jk + q) * ds) for q in (-1, 0, 1)]
        kk = f[2:2 + len(ck)].astype(float)
        f[2:2 + len(ck)] = np.clip(kk / np.maximum(1.0 - kk * dk[1], 0.2) + (dk[2] - 2.0 * dk[1] + dk[0]) / (ds * ds),
                                   -3.0, 3.0)
        jv = (i + np.asarray(cv)) % n
        kv2, _, _, _ = spl.path_curv(lf, path, jv)
        vlim = spl.v_limit(kv2)
        vmin = float(vlim.min())
        a = 2 + len(ck)
        f[a:a + len(cv)] = np.minimum(f[a:a + len(cv)], [conv(v) for v in vlim])
    if v_trail is not None:
        a = 2 + len(ck)
        f[a:a + len(cv)] = np.minimum(f[a:a + len(cv)], conv(v_trail))
    return f, vmin
