'''
Obstacle tracking along the race line (docs/H2H_PORT_DESIGN_1210.md, A1 tracking.py).

Ported from ForzaETH race_stack (github.com/ForzaETH/race_stack, branch ros2-humble, MIT License, Copyright (c) 2024
ForzaETH, full text in src/f1tenth/third_party/ForzaETH_race_stack_LICENSE), perception/perception/tracking.py:
  - every detection is an obstacle in (s, d) of the race line with a measurement buffer; association to the nearest
    track in (s, d), max_dist 0.5 m (doubled for a dynamic track)
  - static / dynamic vote (isStatic): after more than 5 measurements a static vote if std_s and std_d < 0.16, a reset
    if either is > 0.2; static if at least 50 % of the votes are static; a dynamic track whose mean |vs| stays below
    0.1 over more than 10 updates is static again
  - linear KF, state [s, vs, d, vd], H = I with finite-difference vs / vd as the speed measurements,
    R = diag(.002, .2, .002, .2), process variance 2 (s) and 8 (d) (Q_discrete_white_noise), out of sight vs is driven
    toward 0.6 x the race-line speed and d, vd toward 0 (gains P_vs .2, P_d .02, P_vd .2), dropped after 1 s unseen
  - static obstacles keep the mean of their measurements; deleted after 3 updates in which they should have been
    seen (in range, in the field of view, line of sight free) but were not
Changes (design A1 / A3 / C):
  - plain numpy KF (filterpy not needed), one KF per track (few tracks; ForzaETH keeps one dynamic KF)
  - Frenet frame: the car's preview race line (utils/preview.TrackPreview), a window around the ego index instead of
    a global FrenetConverter; s wraps at the lap length (ForzaETH's `s - size/2 % L` precedence bug not ported)
  - a track triggers nothing before `confirm` consecutive associations and `confirm_n` measurements in all (ghost
    suppression, design C1; confirm_n from the 12/08 shadow replay)
  - not yet classified tracks report the finite-difference speed (least squares over the last measurements), not 0
    (design A3.5: the first-sight static vote braked hard when catching a moving car); a young "static" track whose
    KF speed says it moves (> young_v) reports the KF speed too
'''
from collections import deque

import numpy as np
import os as _os
_DBG = _os.environ.get('H2H_DBG') == '1'

TRACK_DEFAULT = dict(
    gate=0.5, gate_dyn_mult=2.0,      # [m] association distance in (s, d) (ForzaETH max_dist)
    view_fwd_far=0.0,                 # (12/17 P52) [m] > view_fwd: up to this gap for objects at the stations detect.far_obj. 0 = off
    view_back=-1.0, view_fwd=8.0,     # [m] detections considered: along-line gap to the ego in this range
    hist=40,                          # measurements kept per track (1 s at 40 Hz)
    vote_min=5, std_static=0.16, std_reset=0.2,
    dyn_static_v=0.1, dyn_static_n=10,
    confirm=3,                        # consecutive associations before a track counts (triggers anything) ...
    confirm_n=8,                      # ... and at least this many measurements in all. 12/08 shadow replay (3 runs,
                                      # 25 laps, map of 12/02): false tracks at barrier ends were seen in at most 5
                                      # frames (sync replay, 40 Hz); confirm 3 alone gave 0.1-0.6 false TRAIL per lap
    near_n=0,                         # (12/16) > 0: an unconfirmed track with this many consecutive measurements already counts when it is
    near_t=0.30,                      # on the line inside the braking distance (safe_gap + v near_t + v^2 / (2 safe_a_ego)): ~0.1 s earlier
    near_d=0.30,                      # ... |d| below this [m]. 0 = off (a car standing behind a blind corner)
    tent_miss=2,                      # unconfirmed track: dropped after this many missed detection frames
    ttl_dyn=1.0,                      # [s] dynamic track: dropped after this long unseen
    no_det_s=1.5,                     # (12/17 A17) [s] no detection OUTPUT at all this long (not: an empty one): old tracks dropped (H2H.step); 0 = off
    ttl_new=0.25,                     # [s] not yet classified track: dropped after this long unseen (and not moved on
                                      # meanwhile: 12/08 shadow replay, short-lived false clusters got a finite-difference
                                      # speed of 2-4 m/s and were carried ahead of the car for 1 s)
    fov_miss=3,                       # static: dropped after this many frames it should have been seen in
    fov_hold=0.0,                     # (12/16 18:30, car 1746) [s] ... and only once it has been unseen this long (0 = old: 3 frames = 0.15 s
                                      # at 20 Hz). On the car a stopped box gave NO returns for 0.3-0.6 s at 4-7 m while accelerating out of
                                      # the S: a confirmed static track was deleted there and the cap released toward it
    ttl_static=0.0,                   # (12/16 closed-loop sim; GPT r149: default OFF, enabled in the race config) [s] static: also dropped after this long unseen, field of view or not
                                      # (a nose-level static ghost outside the 'should have been seen' test held the car 10-11 s)
    reid_t=0.0,                       # (12/16 19:40) [s] RE-IDENTIFICATION: a confirmed moving track deleted less than this ago (unseen behind
    reid_gate=1.5,                    # the hairpin / S walls > ttl) takes back a new detection within reid_gate [m] of its predicted (s, d): same id,
                                      # still confirmed, its speed estimate kept (closed-loop dyn: 4-10 ids per run, every one re-confirmed and
                                      # reporting a few-sample speed while the cap was missing). 0 = off
    fov_range=7.5, fov_ang=2.2,       # [m], [rad] "should have been seen": range from the laser, |bearing|
    # (12/17 h2h-verify, car 0139 run 56 lap 1: a 'static' object on the line at the hairpin apex s 8.7 that was never there (an unmapped
    # low return seen from 2.5-5 m, gone from closer) held the trailing cap 1.2 s unseen: the 'should have been seen' test used the
    # drifting Kalman state (pushed into the inner wall -> line of sight 'blocked'), ttl_static 1.5 s let it drive the cap to 0 at 3.6 m/s
    # in the hairpin -> VESC cut -> S1 wall) SEE-THROUGH: a STATIC track not detected in a frame whose scan beams toward its
    # position (+-see_w [m] wide) pass BEYOND it (range > distance + see_m) with no beam ending at it (|range - distance| <= see_m, share
    # <= see_hit of the unoccluded beams) is deleted after see_n such frames (a solid object stops the beams at itself; dropouts /
    # no-return beams and beams ending before it (occluded) are no evidence). 0 = off
    see_n=0, see_m=0.25, see_w=0.15, see_hit=0.0, see_min=3,
    # (12/17 Codex r194 6.2) 'through' needs NO beam ending at / in front of the position (see_hit 0: any hit = 'hit', was 0.2),
    #   >= see_cover of the beams across +-see_w valid and beyond, consecutive fresh scans within see_gap [s], the laser position
    #   within see_jump [m] (and 0.15 rad) of the constant-velocity prediction (else inconclusive: the count restarts)
    see_cover=0.7, see_gap=0.25, see_jump=0.15,
    # (12/17 h2h-verify, hardbrake suite: 2/8 contacts, leader braking to a stop in the hairpin / loop) a STOPPED CAR's track (static now,
    # dynamic before) was deleted by the fov_miss test (map line of sight free) while the inner wall hid it from the scan -> cap released
    # 0.3-0.6 s, re-detected 1.6-2.0 m ahead -> contact. fov_see: such a track counts a fov miss only when the scan sees THROUGH its place
    # (see_n test; beams ending before it = occluded = no miss). False = old
    fov_see=False,
    # occl_hold [s] > 0: the planner keeps the last seen LEADER (a car ahead on the line within occl_gap [m], moving or stopped after
    # moving) after its track is lost / unseen as a worst-case ghost: it may have braked at safe_a_opp from its last speed the moment it
    # was hidden (s0 + v0 t - a t^2 / 2, then stopped). The ghost caps like a seen car; it ends when a track is seen within 1.5 m of it,
    # when the scan sees through its place (2 frames), when we passed it, or after occl_hold. 0 = off (old: no memory)
    # (12/17 v17d, sim hardbrake in the loop: the leader went unseen at 6-8 m behind the loop's inner wall, its track expired (ttl_dyn) and
    # no ghost was kept (occl_gap 6) -> re-seen at 2.9 m at 4.5 m/s -> contact) occl_beyond: the ghost also ends when a moving car is seen
    # at / up to 4 m beyond it (so a larger occl_gap does not hold us behind a leader that went on). False = old
    occl_hold=0.0, occl_gap=6.0, occl_beyond=False,
    # (12/17 v17e, sim hardbrake debug: a leader that stopped (track -> static) and drove off again stayed 'static' while its 2 s
    # history std was < 0.2 m; a static track reports the MEAN of that history -> 1.4 m BEHIND the car, behind us while we followed
    # at 1.1 m -> no cap at all -> the policy accelerated into it at the next stop (2.6 m/s contact). static_move_d [m] > 0: a static
    # track whose newest measurement is this far ahead of the history mean moves again: history cut to its last 3 measurements,
    # dynamic (Kalman state) at once. 0 = off (old)
    static_move_d=0.0,
    R=(0.002, 0.2, 0.002, 0.2),
    q_vs=2.0, q_vd=8.0,
    P0=(0.05, 2.0, 0.05, 0.5),
    p_vs=0.2, p_d=0.02, p_vd=0.2, blind_frac=0.6,
    fd_n=6,                           # finite-difference speed: least squares over the last fd_n measurements
    young_t=1.0, young_v=0.5,
    # (12/17 h2h-verify, sim hardbrake: a leader stopping at 5.4 m/s^2 from 3 m/s - the Kalman speed (q_vs 2) still said ~3 m/s 0.3 s after
    # it stood -> the RSS cap allowed 3.4 m/s at 3.0 m gap -> contact at 0.1-1.5 m/s in 5 of 8 runs, 53 3 of 8) FAST SPEED CHECK: a moving
    # track reports min(Kalman speed, least-squares slope of its measurements of the last vs_fast_win s + vs_fast_m) (>= vs_fast_n
    # measurements; it can only LOWER the speed the RSS law sees). 0 = off (old)
    vs_fast_win=0.0, vs_fast_m=0.5, vs_fast_n=4,
)


def wrap_s(ds, L):
    return (ds + 0.5 * L) % L - 0.5 * L


class LineFrame:
    '''Frenet frame of a TrackPreview race line (+ wall distances along its normals from the course map)'''

    def __init__(self, tp, cmap=None):
        self.tp = tp
        self.xy = np.asarray(tp.xy, float)
        self.n, self.ds, self.L = int(tp.n), float(tp.ds), float(tp.L)
        h = np.asarray(tp.heading, float)
        self.tx, self.ty = np.cos(h), np.sin(h)
        self.k = np.asarray(tp.k, float)
        self.v = np.asarray(tp.v, float)
        self.bl = self.br = None
        if cmap is not None:
            # wall distance from the line along its left / right normal (the race line's d_left / d_right)
            t = np.arange(0.0, 3.0, 0.02)
            for side in (1.0, -1.0):
                X = self.xy[:, :1] + side * (-self.ty[:, None]) * t
                Y = self.xy[:, 1:] + side * (self.tx[:, None]) * t
                occ = cmap.dist(X, Y) <= 0.0
                first = np.where(occ.any(1), occ.argmax(1), len(t) - 1)
                b = t[first]
                if side > 0:
                    self.bl = b
                else:
                    self.br = b

    def ego(self, x, y, i):
        '''s [m] (fractional, wraps) and signed lateral d of a point near line index i'''
        i = int(i) % self.n
        dx, dy = x - self.xy[i, 0], y - self.xy[i, 1]
        return (i * self.ds + self.tx[i] * dx + self.ty[i] * dy) % self.L, -self.ty[i] * dx + self.tx[i] * dy

    def sd(self, X, Y, i0, back=2.0, fwd=12.0):
        '''points -> (s, d, index), nearest line point within [i0 - back, i0 + fwd] m (one corridor)'''
        X, Y = np.atleast_1d(np.asarray(X, float)), np.atleast_1d(np.asarray(Y, float))
        idx = (int(i0) + np.arange(-int(back / self.ds), int(fwd / self.ds) + 1)) % self.n
        d2 = (self.xy[idx, 0][None, :] - X[:, None]) ** 2 + (self.xy[idx, 1][None, :] - Y[:, None]) ** 2
        j = idx[np.argmin(d2, axis=1)]
        dx, dy = X - self.xy[j, 0], Y - self.xy[j, 1]
        s = (j * self.ds + self.tx[j] * dx + self.ty[j] * dy) % self.L
        return s, -self.ty[j] * dx + self.tx[j] * dy, j

    def index(self, s):
        return np.round(np.asarray(s, float) / self.ds).astype(np.int64) % self.n

    def xy_at(self, s, d):
        '''map point at (s, d): line interpolated between its points, normal of the nearer point'''
        s = np.asarray(s, float) % self.L
        f = s / self.ds
        i0 = np.floor(f).astype(np.int64) % self.n
        i1 = (i0 + 1) % self.n
        w = f - np.floor(f)
        j = np.where(w < 0.5, i0, i1)
        x = self.xy[i0, 0] * (1 - w) + self.xy[i1, 0] * w - self.ty[j] * d
        y = self.xy[i0, 1] * (1 - w) + self.xy[i1, 1] * w + self.tx[j] * d
        return x, y

    def gap(self, s, s_ego):
        return wrap_s(np.asarray(s, float) - s_ego, self.L)


def _q2(dt, var):
    return var * np.array([[dt ** 4 / 4, dt ** 3 / 2], [dt ** 3 / 2, dt ** 2]])


class Track:
    def __init__(self, tid, t, s, d, size, cfg):
        self.id, self.cfg = tid, cfg
        self.x = np.array([s, 0.0, d, 0.0])
        self.P = np.diag(cfg['P0']).astype(float)
        self.t_kf = self.t_first = self.t_seen = t
        self.ht, self.hs, self.hd = deque([t], cfg['hist']), deque([s], cfg['hist']), deque([d], cfg['hist'])
        self.n, self.consec, self.miss, self.fov_miss = 1, 1, 0, 0
        self.see_cnt = 0
        self.confirmed = cfg['confirm'] <= 1 and cfg['confirm_n'] <= 1
        self.static = None
        self.ever_dynamic = False          # (12/12) classified dynamic at least once (a car that stopped stays relevant)
        self.n_static = self.n_vote = 0
        self.vs_hist = deque(maxlen=cfg['dyn_static_n'])
        self.size = float(size)
        self.visible = True

    # --------------------------------------------------------------- KF (H = I)
    def predict(self, t, L, v_line):
        dt = t - self.t_kf
        if dt <= 0:
            return
        c = self.cfg
        F = np.array([[1, dt, 0, 0], [0, 1, 0, 0], [0, 0, 1, dt], [0, 0, 0, 1]], float)
        x = F @ self.x
        if not self.visible:            # out of sight: vs -> blind_frac x line speed, d / vd -> 0 (ForzaETH u-term)
            x[1] += c['p_vs'] * (c['blind_frac'] * v_line - x[1])
            x[2] -= c['p_d'] * x[2]
            x[3] -= c['p_vd'] * x[3]
        x[0] %= L
        Q = np.zeros((4, 4))
        Q[:2, :2], Q[2:, 2:] = _q2(dt, c['q_vs']), _q2(dt, c['q_vd'])
        self.x, self.P = x, F @ self.P @ F.T + Q
        self.t_kf = t

    def fd_speed(self, L):
        '''least-squares slope of the last fd_n measurements (vs, vd); 0 with one measurement'''
        n = min(len(self.ht), self.cfg['fd_n'])
        if n < 2:
            return 0.0, 0.0
        t = np.array(list(self.ht)[-n:])
        s = np.array(list(self.hs)[-n:])
        d = np.array(list(self.hd)[-n:])
        s = s[-1] + wrap_s(s - s[-1], L)
        tc = t - t.mean()
        den = float((tc * tc).sum())
        if den < 1e-9:
            return 0.0, 0.0
        return float((tc * (s - s.mean())).sum() / den), float((tc * (d - d.mean())).sum() / den)

    def update(self, t, s, d, size, L):
        c = self.cfg
        self.ht.append(t)
        self.hs.append(s)
        self.hd.append(d)
        self.n += 1
        self.consec += 1
        self.miss = self.fov_miss = self.see_cnt = 0
        self.t_seen = t
        self.visible = True
        self.size = 0.8 * self.size + 0.2 * float(size)
        if self.consec >= c['confirm'] and self.n >= c['confirm_n']:
            self.confirmed = True
        vs, vd = self.fd_speed(L)
        z = np.array([s, vs, d, vd])
        y = z - self.x
        y[0] = wrap_s(y[0], L)
        S = self.P + np.diag(c['R'])
        K = self.P @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.x[0] %= L
        self.P = (np.eye(4) - K) @ self.P
        self.vs_hist.append(self.x[1])
        # static / dynamic vote (ForzaETH isStatic)
        if self.n > c['vote_min'] and self.n > getattr(self, 'no_vote_until', 0):
            hs = np.array(self.hs)
            hs = hs[-1] + wrap_s(hs - hs[-1], L)
            ss, sd_ = float(hs.std()), float(np.std(self.hd))
            if ss < c['std_static'] and sd_ < c['std_static']:
                self.n_static += 1
            elif ss > c['std_reset'] or sd_ > c['std_reset']:
                self.n_static = 0
            self.n_vote += 1
            self.static = self.n_static / self.n_vote >= 0.5
            if not self.static:
                self.ever_dynamic = True
            if (not self.static and len(self.vs_hist) >= c['dyn_static_n']
                    and float(np.mean(np.abs(self.vs_hist))) < c['dyn_static_v']):
                self.static = True
                self.n_static = self.n_vote = 1
            smd_ = float(c.get('static_move_d') or 0.0)
            if smd_ > 0.0 and self.static and float(hs[-1] - hs.mean()) > smd_:
                for q_ in (self.ht, self.hs, self.hd):
                    while len(q_) > 3:
                        q_.popleft()
                self.static = False
                self.ever_dynamic = True
                self.n_static, self.n_vote = 0, 0
                self.vs_hist.clear()
                self.no_vote_until = self.n + int(c['hist']) // 2      # no static vote for ~1 s of fresh measurements
                self.n_moved = getattr(self, 'n_moved', 0) + 1

    def where(self, L):
        '''(12/17) position used by the see-through test: the static mean (as planned), else the last measurement'''
        if self.static:
            hs = np.array(self.hs)
            return (hs[-1] + float(np.mean(wrap_s(hs - hs[-1], L)))) % L, float(np.mean(self.hd))
        return float(self.hs[-1]), float(self.hd[-1])

    def report(self, t, L):
        '''(s, d, vs, vd, kind) for planning at time t; kind 'static' / 'dynamic' / 'new' (not classified)'''
        c = self.cfg
        young = (t - self.t_first) < c['young_t']
        if self.static and not (young and abs(self.x[1]) > c['young_v']):
            hs = np.array(self.hs)
            s = (hs[-1] + float(np.mean(wrap_s(hs - hs[-1], L)))) % L
            return s, float(np.mean(self.hd)), 0.0, 0.0, 'static'
        dt = max(t - self.t_kf, 0.0)
        if self.static is None:
            vs, vd = self.fd_speed(L)
            kind = 'new'
            if not self.visible:            # unseen and not classified: where it was last seen, not moved on
                return self.hs[-1], self.hd[-1], vs, vd, kind
        else:
            vs, vd = float(self.x[1]), float(self.x[3])
            kind = 'dynamic' if not self.static else 'new'
            w_ = float(c.get('vs_fast_win') or 0.0)
            if w_ > 0.0 and len(self.ht) >= int(c.get('vs_fast_n', 4)):
                ht_ = np.array(self.ht)
                k_ = ht_ >= ht_[-1] - w_
                if int(k_.sum()) >= int(c.get('vs_fast_n', 4)):
                    tt_ = ht_[k_]
                    ss_ = np.array(self.hs)[k_]
                    ss_ = ss_[-1] + wrap_s(ss_ - ss_[-1], L)
                    tc_ = tt_ - tt_.mean()
                    den_ = float((tc_ * tc_).sum())
                    if den_ > 1e-9:
                        vf_ = float((tc_ * (ss_ - ss_.mean())).sum() / den_) + float(c.get('vs_fast_m', 0.5))
                        if vf_ < vs:
                            vs = max(vf_, 0.0)
                            self.n_fast = getattr(self, 'n_fast', 0) + 1
        return (self.x[0] + vs * dt) % L, float(self.x[2] + vd * dt), vs, vd, kind


class Tracker:
    def __init__(self, cfg=None):
        self.cfg = dict(TRACK_DEFAULT, **(cfg or {}))
        self.tracks, self.next_id = [], 0
        self.n_see, self.see_log = 0, []
        self.gone = []                     # (12/16) recently deleted confirmed moving tracks: (t deleted, track) for reid_t
        self.n_reid = 0

    def reset(self):
        self.tracks = []
        self.gone = []

    def update(self, t, dets, L, v_line, in_fov, soft=None, see=None):
        '''one detection frame at time t. dets (m, 3): s, d, size (already gated by the caller's view window).
        v_line(s) -> race-line speed; in_fov(track) -> bool (it should have been seen in this frame).
        soft (k, 3): (12/16) hysteresis detections (near a wall): they update a track not associated in this frame, never start one'''
        c = self.cfg
        for tr in self.tracks:
            tr.predict(t, L, float(v_line(tr.x[0])))
        m = len(dets)
        used = np.zeros(m, bool)
        if m and self.tracks:
            S = np.array([tr.x[0] for tr in self.tracks])
            Dd = np.array([tr.x[2] for tr in self.tracks])
            cost = np.hypot(wrap_s(dets[None, :, 0] - S[:, None], L), dets[None, :, 1] - Dd[:, None])
            gate = np.array([c['gate'] * (c['gate_dyn_mult'] if tr.static is False else 1.0) for tr in self.tracks])
            cost = np.where(cost <= gate[:, None], cost, np.inf)
            done = np.zeros(len(self.tracks), bool)
            while np.isfinite(cost).any():
                a, b = np.unravel_index(np.argmin(cost), cost.shape)
                self.tracks[a].update(t, dets[b, 0], dets[b, 1], dets[b, 2], L)
                done[a], used[b] = True, True
                cost[a, :] = np.inf
                cost[:, b] = np.inf
        else:
            done = np.zeros(len(self.tracks), bool)
        if soft is not None and len(soft) and self.tracks and not done.all():
            S = np.array([tr.x[0] for tr in self.tracks])
            Dd = np.array([tr.x[2] for tr in self.tracks])
            cost = np.hypot(wrap_s(soft[None, :, 0] - S[:, None], L), soft[None, :, 1] - Dd[:, None])
            gate = np.array([c['gate'] * (c['gate_dyn_mult'] if tr.static is False else 1.0) for tr in self.tracks])
            cost = np.where((cost <= gate[:, None]) & ~done[:, None], cost, np.inf)
            while np.isfinite(cost).any():
                a, b = np.unravel_index(np.argmin(cost), cost.shape)
                self.tracks[a].update(t, soft[b, 0], soft[b, 1], soft[b, 2], L)
                done[a] = True
                cost[a, :] = np.inf
                cost[:, b] = np.inf
        keep = []
        for tr, ok in zip(self.tracks, done):
            if not ok:
                tr.visible = False
                tr.consec = 0
                tr.miss += 1
                if int(c.get('see_n') or 0) > 0 and see is not None and tr.static:
                    v_ = see(tr)                  # (12/17) see-through evidence (see_n)
                    # (Codex r194 6.2) consecutive FRESH scans only: an inconclusive frame, a repeated stamp or a gap > see_gap s
                    #   restarts the count (no evidence adds up over occluded / jumped / sparse frames)
                    t_l = getattr(tr, 'see_t', None)
                    if v_ != 'through' or (t_l is not None and t - t_l > float(c.get('see_gap', 0.25))):
                        tr.see_cnt = 0
                    if v_ == 'through' and (t_l is None or t > t_l + 1e-6):
                        tr.see_t = t
                        tr.see_cnt += 1
                        if tr.see_cnt >= int(c['see_n']):
                            self.n_see += 1
                            sw_ = tr.where(L)
                            self.see_log.append((round(float(t), 2), round(sw_[0], 2), round(sw_[1], 2), tr.static, tr.ever_dynamic, tr.n, tr.confirmed))
                            del self.see_log[:-20]
                            continue
                if not tr.confirmed:
                    if tr.miss >= c['tent_miss']:
                        continue
                elif tr.static:
                    if in_fov(tr) and not (c.get('fov_see') and tr.ever_dynamic and see is not None and see(tr) != 'through'):
                        tr.fov_miss += 1
                        if tr.fov_miss >= c['fov_miss'] and t - tr.t_seen >= (c.get('fov_hold') or 0.0):
                            continue
                    if (c.get('ttl_static') or 0) > 0 and t - tr.t_seen > c['ttl_static']:
                        continue
                elif t - tr.t_seen > (c['ttl_new'] if tr.static is None else c['ttl_dyn']):
                    continue
            keep.append(tr)
        if _DBG:
            kd_ = set(id(q) for q in keep)
            for q in self.tracks:
                if id(q) not in kd_:
                    print(f'[trk-dbg] t {t:.2f} DELETE id {q.id} static {q.static} everdyn {q.ever_dynamic} conf {q.confirmed} miss {q.miss} '
                          f'fov_miss {getattr(q, "fov_miss", 0)} unseen {t - q.t_seen:.2f} s {q.x[0]:.2f} vs {q.x[1]:.2f}', flush=True)
        rt = float(c.get('reid_t') or 0.0)
        if rt > 0:
            kept = set(id(q) for q in keep)
            for tr in self.tracks:
                if id(tr) not in kept and tr.confirmed and (tr.static is False or tr.ever_dynamic):
                    self.gone.append((t, tr))
            self.gone = [(td, q) for td, q in self.gone if t - td <= rt]
        for b in np.flatnonzero(~used):
            rv = None
            if rt > 0 and self.gone:
                best = None
                for k_, (td, q) in enumerate(self.gone):
                    q.predict(t, L, float(v_line(q.x[0])))
                    e_ = float(np.hypot(wrap_s(dets[b, 0] - q.x[0], L), dets[b, 1] - q.x[2]))
                    if e_ <= float(c.get('reid_gate', 1.5)) and (best is None or e_ < best[0]):
                        best = (e_, k_)
                if best is not None:
                    rv = self.gone.pop(best[1])[1]
                    rv.update(t, dets[b, 0], dets[b, 1], dets[b, 2], L)
                    self.n_reid += 1
            if rv is not None:
                keep.append(rv)
            else:
                keep.append(Track(self.next_id, t, dets[b, 0], dets[b, 1], dets[b, 2], c))
                self.next_id += 1
        self.tracks = keep
