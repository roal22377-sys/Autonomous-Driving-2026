'''
H2H glue for agent_node (docs/H2H_PORT_DESIGN_1210.md A2): detection in the localization thread on the (scan, pose)
pair of the particle filter, tracking + Spliner + state machine at every policy step on the preview's race line,
the modified preview features, the trailing speed cap and a per-scan CSV log.

    h2h = H2H(course_npz, mode='shadow' | 'active', laser_x=0.13, log_path=...)
    h2h.detect(ranges, angles, pose, stamp)              # loc thread, right after the localization step (valid pose)
    feat = h2h.step(feat, tp, i, ref, v, t)              # policy step, after the preview features (valid pose)
    h2h.lost(t)                                          # policy step without a valid pose (nothing is modified)
    h2h.v_cap                                            # [m/s] car speed cap or None (applied by the node if active)
    h2h.write_log(act_before, act_after, applied)        # once per scan after the node's caps

Shadow: everything is computed and logged, `step` returns the features unchanged and `active` is False (the node
does not clamp). The algorithms come from ForzaETH race_stack (MIT, see the docstrings of detect / tracking /
spliner / state_machine and src/f1tenth/third_party/ForzaETH_race_stack_LICENSE).
'''
import os
import time
from collections import deque

import numpy as np
import os as _os
_DBG = _os.environ.get('H2H_DBG') == '1'

from utils.h2h.detect import CourseMap, Detector, DETECT_DEFAULT
from utils.h2h.detect_proc import cand_str, csv_row, drops_str
from utils.h2h.tracking import LineFrame, Tracker, TRACK_DEFAULT, wrap_s
from utils.h2h.spliner import Spliner, SPLINE_DEFAULT
from utils.h2h.state_machine import StateMachine, SM_DEFAULT, preview_mod, GB, follow_gap, trailing_speed

H2H_DEFAULT = dict(detect=DETECT_DEFAULT, track=TRACK_DEFAULT, spline=SPLINE_DEFAULT, sm=SM_DEFAULT)

LOG_FIELDS = ('t valid pose_x pose_y pose_yaw ego_s ego_d ego_v det_stamp det_age det_ms det_x det_y det_yaw n_raw n_obs drops '
              'align_dx align_dy align_dth align_ok cand n_tracks tracks opp_id opp_kind opp_s opp_d opp_vs opp_size '
              'opp_visible gap closing mode side D c s_apex spl_valid reason path v_trail v_cap vlim_min step_ms '
              'feat_before feat_after act_v_before act_v_after applied').split()


def load_cfg(path):
    '''optional yaml with overrides per block (detect / track / spline / sm)'''
    cfg = {k: dict(v) for k, v in H2H_DEFAULT.items()}
    if path:
        from ruamel.yaml import YAML
        user = YAML(typ='safe').load(open(path)) or {}
        for blk, kv in user.items():
            if blk not in cfg:
                raise KeyError(f'h2h cfg {path}: unknown block {blk!r} (detect / track / spline / sm)')
            for k, v in (kv or {}).items():
                if k not in cfg[blk]:
                    raise KeyError(f'h2h cfg {path}: unknown key {blk}.{k}')
                cfg[blk][k] = tuple(v) if isinstance(v, list) and k != 'ot_sectors' else v
    return cfg


class H2H:
    def __init__(self, course_npz, mode='shadow', cfg=None, laser_x=0.13, log_path=None, to_policy=None):
        if mode not in ('shadow', 'active'):
            raise ValueError(f"h2h mode {mode!r}: 'shadow' or 'active'")
        cfg = cfg or {k: dict(v) for k, v in H2H_DEFAULT.items()}
        self.cfg = cfg
        self.mode, self.active = mode, mode == 'active'
        self.laser_x = float(laser_x)
        self.cmap = CourseMap(course_npz)
        self.det = Detector(self.cmap, laser_x, cfg['detect'])
        self.trk = Tracker(cfg['track'])
        self.spl = Spliner(self.cmap, cfg['spline'])
        self.sm = StateMachine(cfg['sm'])
        self.to_policy = to_policy
        self.frames = {}
        self.lf = None
        self.last_det, self.det_used = None, None
        self.det_hist = deque()              # (12/17 P46b sm.cap_persist) recent gated detections (stamp, [[s, d, size]])
        self.v_cap = None
        self.f_state = None                  # (12/16) follow law: (smoothed cap, time, last direction)
        self.f_hist, self.f_vs, self.f_moving, self.follow_on = deque(maxlen=64), None, False, False   # (12/16 20:20)
        self.vs_ema = {}   # (12/16 22:50) low-passed track speeds (sm.vs_tau)
        self.res = None
        self.row = None
        self.stats = dict(steps=0, det=0, det_ms=deque(maxlen=20000), step_ms=deque(maxlen=20000), modes={GB: 0},
                          trail_trig=0, ot_trig=0)
        self.log_f = None
        if log_path:
            d = os.path.dirname(log_path)
            if d:
                os.makedirs(d, exist_ok=True)
            self.log_f = open(log_path, 'a', buffering=1 << 16)
            self.log_f.write(','.join(LOG_FIELDS) + '\n')
            self.log_f.flush()               # the detection process appends to the same file
            self.log_n = 0
        self.proc, self.proc_bad, self.n_results = None, 0, 0
        self.idle, self.idle_n = False, 0
        self.closed = False
        if cfg['detect'].get('process'):
            from utils.h2h.detect_proc import DetectProcess
            mk = lambda: DetectProcess(course_npz, laser_x, cfg['detect'], cfg['detect']['proc_hz'], cfg['detect']['proc_nice'])
            self._mk_proc = mk
            try:
                self.proc = mk()
            except Exception as e:      # noqa: BLE001 (no /dev/shm, no python: the detection stays in the node)
                print(f'[h2h] detection process not started ({e!r}): detection stays in the node', flush=True)

    # ------------------------------------------------------------------ loc thread
    def poll(self):
        '''newest result of the detection process (called by the policy step: ~20 us)'''
        if self.proc is not None:
            r = self.proc.poll()
            if r is not None:
                self.last_det = r
                self.n_results += 1

    def detect(self, ranges, angles, pose, stamp):
        if self.closed:
            return
        if int(self.trk.cfg.get('see_n') or 0) > 0:      # (12/17) the scan of each detection, for the tracker's see-through test
            if not hasattr(self, 'see_buf'):
                self.see_buf = deque(maxlen=8)
            self.see_buf.append((float(stamp), np.asarray(ranges, float), np.asarray(angles, float)))
        if self.proc is not None:
            self.proc.submit(ranges, angles, pose, stamp)
            if self.proc.ok():
                self.proc_bad = 0
                return
            # starting up, dead or not answering for 1 s: detect here (as before 12/16); a dead child is started again (3 x)
            if self.proc.ready or self.proc.p.poll() is not None:
                self.proc_bad += 1
                if self.proc.p.poll() is not None and getattr(self, 'proc_restarts', 0) < 3:
                    self.proc_restarts = getattr(self, 'proc_restarts', 0) + 1
                    print(f'[h2h] detection process ended (code {self.proc.p.returncode}): restart {self.proc_restarts}', flush=True)
                    self.proc.close()
                    self.proc = self._mk_proc()
        t0 = time.perf_counter()
        r = self.det.detect(ranges, angles, pose)
        r['stamp'], r['pose'] = float(stamp), np.array(pose[:3], float)
        r['ms'] = (time.perf_counter() - t0) * 1e3
        self.last_det = r                   # one assignment: the policy thread takes the newest

    # ------------------------------------------------------------------ policy step
    def frame(self, tp):
        lf = self.frames.get(id(tp))
        if lf is None or lf.tp is not tp:
            lf = LineFrame(tp, self.cmap)
            self.frames[id(tp)] = lf
        return lf

    def reset(self):
        self.trk.reset()
        self.idle = False
        self.sm.reset()
        self.v_cap = None
        self.sd, self.sd_cap = None, None
        self.f_state = None
        self.f_hist.clear()
        self.vs_ema = {}
        self.f_vs, self.f_moving, self.follow_on = None, False, False
        self.occl, self.bl = None, None

    def follow(self, res, t, v_e):
        '''(12/16 20:20, car run 1940 P25) SPEED-MATCHING FOLLOW LAW (sm.follow_k > 0) for a MOVING target (the obstacle that sets the RSS
        cap): cap = min(bound, max(follow_vfloor, v_lead + k (gap - gap_ref))), rate-limited (follow_up / follow_dn m/s^2, < the VESC
        guard 3.0) with a direction deadband; 0 only when gap < follow_stop_gap.
        - v_lead = ego speed + d(gap)/dt (Theil-Sen slope over follow_win s, EMA follow_tau): immune to pose steps (the gap is relative)
          and to the KF speed noise (car 1940: opp_vs -0.95 ... +4.5 m/s for a 0.8 m/s box). A gap jump > follow_jump m restarts it.
        - moving: v_lead > follow_vmin (off again below follow_vmin_off): otherwise the RSS law + stop latch as before.
        - bound: the RSS law with follow_safe_gap, no stop_below, the opponent speed min(v_lead, KF vs).
        - gap_ref = max(follow_gap_min, RSS equilibrium gap at v_lead + follow_margin).
        Before: the RSS cap < stop_below 1.0 -> STOP below ~1.45 m behind a 0.8 m/s leader, restart only at a 2.0 m/s cap (2.4 m):
        4 full stops in 20 s (each a low-speed brake = the VESC fault trigger).'''
        c = self.sm.cfg
        v_rss, o = res.get('v_trail'), res.get('cap_by')
        k = float(c.get('follow_k') or 0.0)
        self.follow_on = False
        if k <= 0.0 or o is None:
            self.f_state, self.f_vs, self.f_moving = None, None, False
            self.f_hist.clear()
            return v_rss
        gap = float(o['gap'])
        h = self.f_hist
        if c.get('follow_strict'):
            # (12/17 h2h-verify, GPT r191 #10A) the follow state belongs to ONE target: a new target id restarts it (a static box at the
            # same gap inherited the old leader's speed: follow cap 0.85 m/s + follow kick against an RSS cap of 0); a target classified
            # static gets no moving-leader credit (RSS law + stop latch)
            if getattr(self, 'f_id', None) != o.get('id'):
                # (12/17 P41, sm.follow_cont) a walking person / a car seen as 2 tracks (legs + box) or re-created under a new id: the
                # cap target flipped between ids every few frames and each flip restarted the follow law -> RSS + stop latch -> cap 0
                # at gap 1.0-1.4 m behind a 1.5-2 m/s target (6 VESC cuts). Same object = a non-static target within follow_jump of the
                # last measured gap, measured < 0.5 s ago: the follow state is kept. Off (old) = restart on every id change
                same_ = bool(c.get('follow_cont')) and o.get('kind') != 'static' and len(h) > 0 and t - h[-1][0] < 0.5 \
                    and abs(float(o['gap']) - float(h[-1][1])) < float(c.get('follow_jump', 0.6)) \
                    and abs(float(o['d']) - float(getattr(self, 'f_d', o['d']))) < float(c.get('follow_cont_dd', 0.5))
                if same_:
                    self.f_cont_n = getattr(self, 'f_cont_n', 0) + 1
                    self.f_state = None      # the speed estimate is kept; the output restarts from min(ego, RSS) (replay 0403 fault 2:
                    #                          a kept output of 0 from the last stop rose at follow_up while RSS allowed 1.3 m/s)
                else:
                    h.clear()
                    self.f_state, self.f_vs, self.f_moving = None, None, False
            self.f_id = o.get('id')
            self.f_d = float(o['d'])
            if o.get('kind') == 'static' and not (bool(c.get('follow_cont')) and self.f_vs is not None
                                                  and float(self.f_vs) > max(float(c.get('follow_floor_v') or 0.0),
                                                                             float(c.get('follow_cont_vmin', 0.5)))):
                # (v18: follow_cont) a target the follow law still MEASURES moving > 0.5 m/s (gap slope, same object) is not stopped
                # for by a static label alone (replay 0403 t 93.24: new -> static after 0.3 s while the slope said 1.65 m/s)
                self.f_state, self.f_vs, self.f_moving = None, None, False
                return v_rss
        # a MEASURED gap of the target (its track updated by the detection used in this step) -> history; KF-predicted gaps carry the
        # KF speed and are not used
        fd = getattr(self, 'f_det', None)
        tr = next((q for q in self.trk.tracks if q.id == o.get('id')), None)
        if fd is not None and tr is not None and abs(float(tr.t_seen) - fd[0]) < 1e-6 and (not h or fd[0] > h[-1][0]):
            L_ = fd[2]
            gm = (float(tr.hs[-1]) - fd[1] + 0.5 * L_) % L_ - 0.5 * L_
            if h and (abs(gm - h[-1][1]) > float(c.get('follow_jump', 0.6)) or fd[0] - h[-1][0] > 0.5):
                h.clear()
                self.f_vs = None
            h.append((fd[0], gm, float(v_e)))
        win = float(c.get('follow_win', 0.8))
        while h and t - h[0][0] > win + 0.5:
            h.popleft()
        while len(h) > 2 and h[-1][0] - h[0][0] > win:
            h.popleft()
        vkf = 0.0 if o.get('kind') == 'static' else max(float(o['vs']), 0.0)
        if len(h) >= 5 and h[-1][0] - h[0][0] >= 0.4 * win and t - h[-1][0] < 0.5:
            a_ = np.asarray(h, float)
            dt_ = a_[None, :, 0] - a_[:, None, 0]
            dg_ = a_[None, :, 1] - a_[:, None, 1]
            m_ = dt_ > 0.05
            vg = float(np.mean(a_[:, 2]) + np.median(dg_[m_] / dt_[m_]))
            tau = float(c.get('follow_tau', 0.3))
            prev_t = getattr(self, 'f_t', t)
            al = min(max(t - prev_t, 0.0) / max(tau, 1e-3), 1.0)
            self.f_vs = vg if self.f_vs is None else self.f_vs + al * (vg - self.f_vs)
        self.f_t = t
        if h and t - h[-1][0] >= 0.5:          # the target not measured for 0.5 s: no speed estimate (RSS alone)
            self.f_vs = None
        vl = self.f_vs
        pv_ = getattr(self, 'f_vl_prev', None)
        if vl is None and bool(c.get('follow_kf')) and o.get('ghost') and pv_ is not None and t - pv_[0] < 0.5 and pv_[2] == o.get('id'):
            # (v18a) one or a few frames without the leader: its occlusion ghost (same id, speed decayed at safe_a_opp) keeps the follow
            # law on with the last lead speed; the bound below uses the ghost's decayed speed (replay 0403 t 184.2: ghost vs 0.08 -> 0)
            vl = float(pv_[1])
        elif vl is None and bool(c.get('follow_kf')) and o.get('kind') == 'dynamic' and vkf > float(c.get('follow_vmin', 0.35)):
            # (12/17 r196 v18, sm.follow_kf) a VOTED dynamic target (never a NEW one) without a gap-slope estimate yet (history reset /
            # < 5 measurements): its KF speed drives the follow law (replay 0403 t 184.2: dynamic, KF 0.6 m/s, RSS + stop latch -> 0)
            vl = vkf
            self.f_kf_n = getattr(self, 'f_kf_n', 0) + 1
        if vl is None:
            self.f_moving = False
        elif vl > float(c.get('follow_vmin', 0.35)):
            self.f_moving = True
        elif vl < float(c.get('follow_vmin_off', 0.2)):
            self.f_moving = False
        if not self.f_moving:
            self.f_state = None
            return v_rss
        vl = max(float(vl), 0.0)
        cb = getattr(self, 'f_cfg', None)
        if cb is None or cb[0] is not c:
            cb = self.f_cfg = (c, dict(c, safe_gap=float(c.get('follow_safe_gap', 0.9)), stop_below=0.0, v_blind=0.0))
        ftr_ = float(c.get('follow_t_react') or 0.0)
        if ftr_ > 0.0:
            # (12/17 r196 v18) the follow bound's reaction time >= follow_t_react (detection -> /drive age was 0.275 s p95 on the car)
            # plus the age of the last gap measurement (stale data); 0 = safe_t_react (old)
            st_ = max(t - float(h[-1][0]), 0.0) if h else 0.0
            cbx = dict(cb[1], safe_t_react=max(float(c['safe_t_react']), ftr_) + st_)
        else:
            cbx = cb[1]
        vo_b = min(vl, max(float(o['vs']), 0.0)) if (o.get('ghost') or o.get('kind') == 'static') else (min(vl, vkf) if vkf > 0.0 else vl)
        bound = trailing_speed(gap, vo_b, True, cbx)
        gref = max(float(c.get('follow_gap_min', 1.5)), follow_gap(vl, c) + float(c.get('follow_margin', 0.3)))
        gs_ = c.get('follow_gap_slow')
        if gs_ and vl < float(gs_[0]):
            gref = float(gs_[1])             # (P44, sm.follow_gap_slow [v, gap]) a slow lead: a fixed gap, speed matched (no stop-go)
        fhg_ = float(c.get('follow_hard_gap') or 0.0)
        em_ = False
        if gap < float(c.get('follow_stop_gap', 0.8)):
            # (12/17 P41, sm.follow_hard_gap) between follow_hard_gap and follow_stop_gap the follow cap FALLS to 0 at follow_dn
            # (a moving target 1.0 m ahead stepped the cap 1.5 -> 0 at 2-3 m/s = VESC cut); below follow_hard_gap: 0 at once (old)
            em_ = fhg_ <= 0.0 or gap < fhg_
            tgt = 0.0 if em_ else -1.0
        else:
            # (v18: follow_vfloor 0 -> a slowing lead's target reaches 0 through the follow_dn ramp, no creeping at the floor)
            fl_ = float(c.get('follow_vfloor', 0.4))
            fv_ = float(c.get('follow_floor_v') or 0.0)
            if fv_ > 0.0 and min(vl, vkf if vkf > 0.0 else vl) <= fv_:
                fl_ = 0.0                    # (v18, sm.follow_floor_v) the floor only behind a lead still moving > follow_floor_v (KF and slope)
            tgt = max(vl + k * (gap - gref), fl_, 0.0)
        tgt = min(tgt, bound)
        if self.f_state is None:
            cap0 = float(v_rss) if v_rss is not None else float(v_e)
            if bool(c.get('follow_init_bound')):
                cap0 = float(bound)          # (v18) start from the physical bound, not from an RSS + stop_below 0 (a 3.2 -> 0.4 step)
            self.f_state = (min(max(float(v_e), 0.0), max(cap0, tgt)), t, 0)
        cur, t0, dn = self.f_state
        dt = min(max(t - t0, 0.0), 0.1)
        db = float(c.get('follow_db', 0.1))
        if tgt < cur - (db if dn > 0 else 0.0):
            cur, dn = max(tgt, 0.0, cur - float(c.get('follow_dn', 2.5)) * dt), -1
        elif tgt > cur + (db if dn < 0 else 0.0):
            cur, dn = min(tgt, cur + float(c.get('follow_up', 1.5)) * dt), 1
        cur = min(cur, bound)
        if bool(c.get('follow_appr')):
            # (12/17 v18a, sm.follow_appr) APPROACH profile: the highest speed from which braking at follow_dn (after the follow bound's
            # reaction time) reaches the lead's speed exactly at the gap target -> matching starts early enough that the approach never
            # undercuts gref (the follow_dn ramp alone started too late: 5 m/s at a 3.4 m gap behind 0.6 m/s ended at 1.4 m)
            tr_ = max(float(c['safe_t_react']), float(c.get('follow_t_react') or 0.0))
            ad_ = float(c.get('follow_dn', 2.5))
            va_ = float(np.sqrt(vl * vl + 2.0 * ad_ * max(gap - gref - float(v_e) * tr_, 0.0)))
            if cur > va_:
                cur = max(va_, min(cur, tgt) if tgt >= 0.0 else va_)
                self.f_appr_n = getattr(self, 'f_appr_n', 0) + 1
        if em_ or (tgt == 0.0 and float(c.get('follow_vfloor', 0.4)) > 0.0 and not float(c.get('follow_floor_v') or 0.0) > 0.0):
            cur = 0.0                        # emergency gap (old: also every tgt 0, which only the floor-free v18 law can reach slowly)
        tgt = max(tgt, 0.0)
        self.f_state = (cur, t, dn)
        if not o.get('ghost'):
            self.f_vl_prev = (t, float(vl), o.get('id'))
        self.follow_on = True
        self.f_gap, self.f_ref = gap, gref
        return cur

    def _stop_curve(self, res, obs, t, v, s_e, d_e, v_cap, lf):
        '''(12/17 P44, car 0537, sm.stop_curve = [a_min, a_max, gap_stop, t_react, hold_s]) STOP CURVE for an object on our path that
        the follow law does not follow (static / new / not moving): from its first sighting a CONSTANT deceleration
        a = v^2 / (2 (gap - gap_stop - v t_react)), clipped to a_min..a_max, latched for the episode; cap = sqrt(2 a (gap - gap_stop)).
        It replaces the RSS law's stop_below cut (RSS < 1 m/s -> 0) by the curve's positive values down to gap_stop: on the car a 0 m/s
        command COASTS at 1.2 m/s^2 (0537 vesc log, sent < 1 m/s), a positive one brakes at ~4 (median 4.26), so the curve keeps the
        motor braking (the node's floor / ramp shapes the command). The RSS law without stop_below stays the bound (never above it).
        The object vanishing for a frame (a new track dropped, 0537 t 173.4: 4 cap gaps -> policy 7.5 m/s): the curve holds toward
        its last position for hold_s s while it is ahead. follow_on is set while the curve binds (no node STOP latch from it).'''
        c = self.sm.cfg
        a_min, a_max, gs, tr, hold = (float(q) for q in c['stop_curve'])
        o = res.get('cap_by')
        S = getattr(self, 'sc', None)
        v = max(float(v), 0.0)
        if S is not None and t - S['t'] > 1.0:
            S = self.sc = None
        if o is not None and getattr(self, 'follow_on', False) and not getattr(self, 'sd_cap', None):
            self.sc = None                       # a moving leader: the follow law has it
            return v_cap
        if o is not None:
            g = float(o['gap'])
            same = S is not None and (S['id'] == o.get('id') or abs(g - (S['gap'] - v * (t - S['t']))) < 0.8)
            if not same:
                a_req = v * v / (2.0 * max(g - gs - v * tr, 0.05))
                S = self.sc = dict(id=o.get('id'), a=min(max(a_req, a_min), a_max), t0=t)
            S['real'] = bool(S.get('real')) or not o.get('ghost')     # (P55) a measured object set this stop (at least once)
            S.update(id=o.get('id'), gap=g, s=float(o['s']), t=t, vs=max(float(o['vs']), 0.0) if o.get('kind') == 'dynamic' else 0.0,
                     n=(int(S.get('n', 0)) + 1) if same else 1)     # planner steps with this object as the cap target
            vo = S['vs']
        elif S is not None and c.get('stop_ghost_free') and not S.get('real') and S['t'] - 0.1 <= getattr(self, 'occl_gone', (-1e9,))[0] \
                and not any(q['visible'] and not q.get('ghost') and 0.0 < float(q['gap']) < S['gap'] + 1.0 and float(q['vs']) < 1.0
                            and abs(float(q['d'])) - 0.5 * float(q['size']) < 0.45 for q in obs):
            # (12/17 P55, b83 catch-up: cap 0 for exactly 1.0 s more in 7 of 7 hairpin stops) only the memory of a hidden leader set this stop and
            # the scan showed that the car is not there: no hold. Not when anything slow is seen on our path up to 1 m beyond that place
            self.sc = None
            self.stats['sc_ghost_free'] = self.stats.get('sc_ghost_free', 0) + 1
            return v_cap
        elif S is not None and t - S['t'] < hold and S.get('n', 0) >= 3 and S['gap'] <= float(c.get('stop_hold_gap', 5.0)):
            # (held only for an object that set the cap in >= 3 steps within stop_hold_gap m: solo 0534 / 0236 phantoms at 4-10 m seen once or
            # far away (loop entry s 33, hairpin apex) would have braked the car for 1 s)
            g = S['gap'] - v * (t - S['t'])     # (the object is taken as standing where it was last seen)
            if g <= 0.3:
                self.sc = None
                return v_cap
            vo = 0.0
            self.stats['sc_hold'] = self.stats.get('sc_hold', 0) + 1
        else:
            self.sc = None
            return v_cap
        curve = float(np.sqrt(2.0 * S['a'] * max(g - gs, 0.0) + vo * vo))
        cfg_ = getattr(self, 'sc_cfg', None)
        if cfg_ is None or cfg_[0] is not c:
            # the bound = the old RSS law without stop_below (positive down to its stop gap): equal to the old law wherever that was
            # >= stop_below (solo phantoms 0534 / 0236 unchanged; an RSS with a_ego 3 lowered them by 0.3-1.1 m/s)
            cfg_ = self.sc_cfg = (c, dict(c, stop_below=0.0))
        sb_ = float(c.get('stop_below') or 0.0)
        if o is not None and v_cap is not None and v_cap >= max(sb_, 1e-3):
            bound = float(v_cap)                 # the old cap where it was positive (solo phantoms unchanged unless the curve is lower)
        elif v_cap is not None and v < float(c.get('stop_curve_vlow', 1.5)):
            return v_cap                         # slow already: the old law's stop (a positive crawl at 0.5 m/s toward a box 1.4 m
            #                                      ahead = drive <-> brake toggles at low speed, the VESC fault trigger; replay 0403 t 63.7)
        else:
            bound = trailing_speed(g, vo, True, cfg_[1])
        cap = min(curve, bound)
        if v_cap is None or cap < v_cap or (o is None) or (v_cap is not None and v_cap <= 0.0 and cap > 0.0 and not getattr(self, 'sd_cap', None)):
            self.sc_cap = cap
            self.follow_on = True               # smooth: no node STOP latch from this cap (0 only at gap_stop)
            self.stats['sc_bind'] = self.stats.get('sc_bind', 0) + 1
            return cap
        return v_cap

    def _side_pass_ok(self, o, t, v, d_e, s_e, lf):
        '''(12/17 P47, sm.side_pass = [s_lo, s_hi, d_min, dv_min, v_slow], default None = never) a moving car OFF our corridor that we may
        pass instead of the side latch (USER decision pending; e.g. a slow opponent restarting after its crash beside our line): ALL of
        - we are inside a pass window (s_lo..s_hi; sm.side_pass_win [[lo, hi], ...] replaces it), race-line s
        - centre-to-centre lateral |d - d_e| >= d_min now AND predicted side_pred s ahead (0.2 m less once the pass has started)
        - it is slower than us by >= dv_min, or slower than v_slow (our speed = max(v, plan speed here))
        - the pass completes (our rear 0.3 m past its front) before the window ends, at our speed, with 1 m to spare
        else None (the side latch takes it, smooth decel as before)'''
        c = self.sm.cfg
        sp = c.get('side_pass')
        if not sp or s_e is None or lf is None:
            return False
        s_lo, s_hi, d_min, dv_min, v_slow = (float(q) for q in sp)
        wins = c.get('side_pass_win') or [[s_lo, s_hi]]
        L = float(lf.L)
        s0 = float(s_e) % L
        win = next(((float(a), float(b)) for a, b in wins if 0.0 <= (s0 - float(a)) % L <= (float(b) - float(a)) % L), None)
        if win is None:
            return False
        st_ = getattr(self, 'spass', None) or {}
        started = st_.get('id') == o.get('id') and t - st_.get('t', -9.0) < 0.3
        dmin_ = d_min - (0.2 if started else 0.0)
        dd = float(o['d']) - float(d_e)
        ddp = dd + float(o.get('vd', 0.0)) * float(c.get('side_pred', 0.6))
        if abs(dd) < dmin_ or abs(ddp) < dmin_ or dd * ddp < 0.0:
            return False
        vs = max(float(o['vs']), 0.0)
        try:
            vplan = float(lf.v[int(lf.index(s0))])
        except Exception:                        # noqa: BLE001
            vplan = float(v)
        vref = max(float(v), vplan)
        if not (vref - vs >= dv_min or vs < v_slow):
            return False
        g = float(o['gap'])
        clos = max(vref - vs, 0.1)
        rel = max(g, 0.0) + 0.5 * float(o.get('size', 0.5)) + 0.3 + 0.335     # our rear past its front (ego front 0.335 m)
        s_done = s0 + vref * rel / clos + 1.0
        to_end = (win[1] - s0) % L
        if s_done - s0 > to_end:
            return False
        self.spass = dict(id=o.get('id'), t=t)
        self.stats['side_pass'] = self.stats.get('side_pass', 0) + 1
        return True

    def _side_rule(self, res, obs, t, v, d_e, s_e=None, lf=None):
        '''(12/17 P43 + Codex r198 sec. 2, sm.side_hold) NO SIDE BY SIDE = an encounter latch beside the trailing cap. Car 0458 t 180.5:
        the opponent at d +1.0 (we -0.3) went from 1.5 m ahead to 1.6 m behind with H2H in GB without a cap at 6.4 m/s (TRAIL released
        1.5 s before, target id 19 -> 33 just before the overlap); the policy then flinched into the loop-entry wall. r196: never pass.
        - acquire: a MOVING car (dynamic, >= side_vmin) ahead within side_lat m across (centres) now or in side_pred s; not the trailing
          cap's target (on our path: the follow law has it) nor a part of it; identity kept across id changes (a track where the
          latched car is predicted, within 1.0 m along / 0.6 m across, takes over with the filtered speed)
        - approach: cap = vs + sqrt(2 side_dn (gap - side_ref - side_t_react c)), c = closing speed: matching starts at
          gap = side_ref + side_t_react c + c^2 / (2 side_dn) (2.2 + 0.55 c + c^2/5: 5.65 m at c = 3)
        - yield: closer than side_ref -> its filtered speed - side_dv (and less the closer), the cap falls <= side_dn m/s^2
        - hold: latched while alongside (gap down to -side_back) with side_lat_hold m across; lost from view: the predicted gap
          (filtered speed) is used for side_pred s, then the cap stays (no acceleration) until it is seen ahead or side_hold_t s
        - being overtaken (USER 06:00, r198 yield rejected): a car from behind / alongside or faster than us -> no cap, no steering
          change (only a car ahead that we catch is latched; a latched car pulling away > 0.5 m/s faster releases it)
        - released with a rise of <= side_up m/s^2 (no step back to the policy); a stale latch (no step for 1 s) is forgotten'''
        c = self.sm.cfg
        lat, lat_h = float(c.get('side_lat', 1.2)), float(c.get('side_lat_hold', 1.5))
        gmax, back = float(c.get('side_gap', 10.0)), float(c.get('side_back', 2.0))
        dv, dn, up = float(c.get('side_dv', 0.3)), float(c.get('side_dn', 2.5)), float(c.get('side_up', 1.5))
        ref, k, hold = float(c.get('side_ref', 2.2)), float(c.get('side_k', 0.5)), float(c.get('side_hold_t', 1.5))
        vmin, tstop = float(c.get('side_vmin', 0.3)), float(c.get('side_stop_t', 2.0))
        tpred, trc = float(c.get('side_pred', 0.6)), float(c.get('side_t_react', 0.55))
        S = getattr(self, 'sd', None)
        if S is not None and t - S['t'] > 1.0:
            S = self.sd = None                   # stale (no H2H step for 1 s: idle / lost / restart): forgotten
        dt = min(max(t - S['t'], 0.0), 0.2) if S else 0.0
        v = float(v)
        cb = res.get('cap_by')

        def part_of_cb(o):
            g = float(o['gap'])
            return cb is not None and g > 0.0 and (cb.get('id') == o.get('id') or (abs(float(cb['gap']) - g) < 0.8
                                                                                and abs(float(cb['d']) - float(o['d'])) < 0.6))
        pick, mode, from_latch = None, 'side', False
        if S is not None and not S.get('rel'):
            gp_ = S['gap'] + (S['vf'] - v) * (t - S['t_last'])          # where the latched car is now (predicted)
            same = [o for o in obs if o.get('id') == S['id']]
            if not same:                                                # id changed: the track where it is predicted
                same = [o for o in obs if o.get('kind') != 'static' and abs(float(o['gap']) - gp_) < 1.0
                        and abs(float(o['d']) - S['d']) < 0.6]
                if same:
                    self.stats['side_stitch'] = self.stats.get('side_stitch', 0) + 1
            for o in sorted(same, key=lambda q: abs(float(q['gap']) - gp_)):
                g = float(o['gap'])
                if abs(float(o['d']) - d_e) < lat_h and -back < g <= gmax + 1.5 and not part_of_cb(o):
                    if float(o['vs']) < vmin and t - S.get('t_move', t) > tstop:
                        break                    # it stopped for side_stop_t s (crashed / parked): released (static rules as before)
                    if g > 0.0 and float(o['vs']) > v + 0.5:
                        break                    # it pulls away (faster than us): released, no cap behind a faster car
                    if self._side_pass_ok(o, t, v, d_e, s_e, lf):
                        S['rel'] = True          # (P47 side_pass) released for the pass: the cap rises at side_up (no hold)
                        break
                    pick, mode, from_latch = o, S.get('mode', 'side'), True
                    break
        age_ = float(c.get('side_age') or 0.0)
        if pick is None:
            for o in obs:
                if not o.get('dyn') or o.get('kind') in ('new', 'static') or float(o['vs']) < vmin or part_of_cb(o):
                    continue
                if age_ > 0.0:
                    # (12/17 P45, sm.side_age) a REAL car only: a confirmed track seen for >= side_age s with a car-like size (car 0615
                    # t 101.2: a floor return at the loop entry voted 'dynamic' -> latched, cap 3.0 held 4.4 s on nothing)
                    tr_ = next((q for q in self.trk.tracks if q.id == o.get('id')), None)
                    if tr_ is None or not tr_.confirmed or t - float(tr_.t_first) < age_ or not 0.15 <= float(o.get('size', 0.4)) <= 0.8:
                        self.stats['side_young'] = self.stats.get('side_young', 0) + 1
                        continue
                g, dd = float(o['gap']), float(o['d']) - d_e
                near = abs(dd) <= lat or abs(dd + float(o.get('vd', 0.0)) * tpred) <= lat
                # (USER 06:00: no yield) only a car AHEAD that we are CATCHING (closing speed > 0); a faster car / one coming from
                # behind or alongside causes no cap and no steering change: we keep our line and speed
                if near and 0.0 < g <= gmax and v > float(o['vs']) and (pick is None or g < float(pick['gap'])):
                    if self._side_pass_ok(o, t, v, d_e, s_e, lf):
                        continue                 # (P47 side_pass) off our corridor in a pass window: no latch, we pass it
                    pick, mode = o, 'side'
        if pick is not None:
            o = pick
            vf = S['vf'] if from_latch else float(o['vs'])
            vo_ = float(o['vs']) if o.get('kind') != 'new' else vf          # a stitched NEW track: no speed credit of its own
            vf = vf + min(dt / (0.3 + dt), 1.0) * (vo_ - vf) if (from_latch and dt > 0) else vo_
            vs_, g_ = max(vf, 0.0), float(o['gap'])
            if True:
                mode = 'side'
                if g_ >= ref:
                    tgt = vs_ + float(np.sqrt(2.0 * dn * max(g_ - ref - max(v - vs_, 0.0) * trc, 0.0)))
                else:
                    tgt = max(min(vs_ - dv, vs_ + k * (g_ - ref)), 0.0)
                if (S is None or S.get('rel')) and tgt > v + 1.5:
                    return None                  # not needed yet (nothing latched)
            if S is None or S.get('rel'):
                pv_ = getattr(self, 'sd_last', None)
                cur = v if S is None else float(S['cur'])
                if pv_ is not None and 0.0 <= t - pv_[0] < 0.3 and pv_[1] is not None:
                    cur = min(cur, float(pv_[1]))       # continues from the last H2H cap (no step up)
            else:
                cur = float(S['cur'])
            cur = max(tgt, cur - dn * dt) if cur > tgt else min(tgt, cur + up * dt)
            tm_ = t if (S is None or S.get('rel') or vs_ >= vmin) else S.get('t_move', t)
            v0_ = v
            self.sd = dict(id=o.get('id'), t=t, t_last=t, cur=cur, rel=False, gap=g_, d=float(o['d']), vf=vf, t_move=tm_, mode=mode, v0=v0_)
            return cur
        if S is None:
            return None
        lg_ = c.get('side_lost_gap')
        if lg_ is not None and not S.get('rel') and t - S['t_last'] >= tpred and float(S['gap']) > float(lg_):
            # (12/17 P45, sm.side_lost_gap) lost from view while still AHEAD by more than side_lost_gap (not alongside, where the
            # LiDAR cannot see it): no hold and no slow release (a car ahead that went out of view is the occlusion ghost's job)
            self.stats['side_lost_rel'] = self.stats.get('side_lost_rel', 0) + 1
            self.sd = None
            return None
        if not S.get('rel') and t - S['t_last'] < hold:
            gp_ = S['gap'] + (S['vf'] - v) * (t - S['t_last'])
            if t - S['t_last'] < tpred and gp_ >= ref:
                tgt = max(S['vf'], 0.0) + float(np.sqrt(2.0 * dn * max(gp_ - ref - max(v - S['vf'], 0.0) * trc, 0.0)))
                S['cur'] = max(tgt, S['cur'] - dn * dt) if S['cur'] > tgt else S['cur']   # predicted: may fall, never rises
            S['t'] = t                           # out of view (alongside / behind / lost): the cap holds, no acceleration
            return float(S['cur'])
        cur = float(S['cur']) + up * dt          # released: the cap rises at side_up until the policy is below it
        if cur > v + 1.0:
            self.sd = None
            return None
        S.update(t=t, cur=cur, rel=True)
        return cur

    def _static_pass(self, res, obs, t, lf):
        '''(12/17 v18a, sm.static_pass = [hold_s, v_pass, margin]) a VERIFIED STATIC target on our line (cap_by, not a ghost) that has
        not moved > 0.1 m for hold_s s, with a free side >= car width (sp_car_w) + margin on the map (course EDT outward from its edge)
        and no other observed object in that corridor -> dict(side +1 left / -1 right, width, age); else None. The node then allows
        the policy's own driving at <= v_pass (no H2H steering)'''
        c = self.sm.cfg
        hold_s, v_pass, mrg = (float(q) for q in c['static_pass'])
        o = res.get('cap_by')
        S = getattr(self, 'sp_st', None)
        if o is None or o.get('kind') != 'static' or o.get('ghost'):
            self.sp_st = None
            return None
        if S is None or S['id'] != o.get('id') or abs(((o['s'] - S['s'] + 0.5 * lf.L) % lf.L) - 0.5 * lf.L) > 0.1 \
           or abs(o['d'] - S['d']) > 0.1:
            self.sp_st = S = dict(id=o.get('id'), s=float(o['s']), d=float(o['d']), t0=t)
        need = float(c.get('sp_car_w', 0.30)) + mrg
        best = None
        for sg in (1.0, -1.0):
            e0 = float(o['d']) + sg * 0.5 * float(o['size'])
            w = 0.0
            while w < 1.5:
                x, y = lf.xy_at(o['s'], e0 + sg * (w + 0.05))
                if float(self.cmap.dist(float(x), float(y))) < 0.03:
                    break
                w += 0.05
            if w < need:
                continue
            busy = [q for q in obs if q is not o and abs(((q['s'] - o['s'] + 0.5 * lf.L) % lf.L) - 0.5 * lf.L) < 0.6
                    and min(e0, e0 + sg * need) <= q['d'] - 0.0 * sg <= max(e0, e0 + sg * need)]
            if busy:
                continue
            if best is None or w > best[1]:
                best = (sg, w)
        if best is None:
            return None
        return dict(side=best[0], width=round(best[1], 2), age=t - S['t0'], ok=t - S['t0'] >= hold_s, v=v_pass, id=o.get('id'),
                    gap=float(o['gap']))

    def _in_fov(self, lf, pose):
        c = self.trk.cfg
        lx, ly = pose[0] + self.laser_x * np.cos(pose[2]), pose[1] + self.laser_x * np.sin(pose[2])

        def f(tr):
            x, y = lf.xy_at(tr.x[0], tr.x[2])
            x, y = float(x), float(y)
            r = np.hypot(x - lx, y - ly)
            b = np.arctan2(y - ly, x - lx) - pose[2]
            b = (b + np.pi) % (2 * np.pi) - np.pi
            return r < c['fov_range'] and abs(b) < c['fov_ang'] and self.cmap.ray_free(lx, ly, x, y)
        return f

    def _occl(self, obs, t, lf, s_e):
        '''(12/17, track occl_hold) worst-case memory of the last seen leader (see TRACK_DEFAULT occl_hold)'''
        c = self.trk.cfg
        L = lf.L
        g = getattr(self, 'occl', None)
        if g is not None:
            tau = t - g['t']
            a = float(self.sm.cfg['safe_a_opp'])
            v0 = max(float(g['vs']), 0.0)
            if tau < v0 / a:
                s_g, v_g = g['s'] + v0 * tau - 0.5 * a * tau * tau, v0 - a * tau
            else:
                s_g, v_g = g['s'] + v0 * v0 / (2.0 * a), 0.0
            s_g %= L
            gap_g = float(lf.gap(s_g, s_e))
            near_ = [o for o in obs if o['visible'] and abs((o['s'] - s_g + 0.5 * L) % L - 0.5 * L) < 1.5]
            if c.get('occl_beyond'):          # (12/17 v17d) a moving car seen at / beyond the ghost (up to 4 m): the leader went on
                near_ += [o for o in obs if o['visible'] and o.get('dyn') and not o.get('ghost')
                          and gap_g - 0.3 <= float(o['gap']) < gap_g + 4.0]
            det = self.last_det
            if det is not None and det.get('stamp') != g.get('see_t'):
                g['see_t'] = det.get('stamp')
                f_ = self._see_sd(lf, det)
                if f_ is not None and f_(s_g, g['d']) == 'through':
                    g['see_n'] = g.get('see_n', 0) + 1
            if near_ or tau > float(c['occl_hold']) or gap_g < -0.3 or g.get('see_n', 0) >= 2:
                if _DBG:
                    print(f'[occl-dbg] t {t:.2f} ghost END near {len(near_)} tau {tau:.2f} gap_g {gap_g:.2f} see_n {g.get("see_n", 0)}', flush=True)
                if g.get('see_n', 0) >= 2 or any(o.get('dyn') and not o.get('ghost') and float(o['vs']) > 1.0 for o in near_):
                    self.occl_gone = (t, g['id'])    # (12/17 P55) ended on evidence: the scan passes through it / the car is seen driving
                self.occl = None
            else:
                mine = [o for o in obs if o['id'] == g['id']]
                if not mine or (not mine[0]['visible'] and float(lf.gap(mine[0]['s'], s_e)) > gap_g):
                    obs = [o for o in obs if o['id'] != g['id']]
                    obs.append(dict(id=g['id'], s=s_g, d=g['d'], vs=v_g, vd=0.0, size=g['size'], kind='dynamic' if v_g > 0.05 else 'static',
                                    visible=False, dyn=True, gap=gap_g, ghost=True))
                    self.stats['ghost'] = self.stats.get('ghost', 0) + 1
        lead = [o for o in obs if o['visible'] and o.get('dyn') and not o.get('ghost') and 0.0 < o['gap'] < float(c['occl_gap'])
                and abs(o['d']) - 0.5 * o['size'] < 0.45]
        if _DBG and not lead and self.occl is None:
            for o in obs:
                if 0.0 < o['gap'] < 8.0:
                    print(f"[occl-dbg] t {t:.2f} no lead: id {o['id']} vis {o['visible']} dyn {o.get('dyn')} ghost {o.get('ghost')} gap {o['gap']:.2f} d {o['d']:.2f} vs {o['vs']:.2f} kind {o['kind']}", flush=True)
        if lead:
            o = min(lead, key=lambda q: q['gap'])
            self.occl = dict(id=o['id'], s=float(o['s']), vs=float(o['vs']), d=float(o['d']), size=float(o['size']), t=t)
        return obs

    def _see_sd(self, lf, det):
        '''(12/17) -> g(s, d): 'through' / 'hit' / None for a line position (the see-through test of _see)'''
        f = self._see(lf, det)
        if f is None:
            return None

        class _P:
            def __init__(self, s, d):
                self.s, self.d = s, d

            def where(self, L):
                return self.s, self.d
        return lambda s, d: f(_P(s, d))

    def _see(self, lf, det):
        '''(12/17, track see_n) -> f(track): 'through' (the scan passes beyond its position), 'hit' (a beam ends at it) or None
        (inconclusive: a beam ends in front of it = occluded, too few valid beams across its footprint, the laser pose jumped).
        (Codex r194 6.2) 'through' only when NO beam ends at it or in front of it and >= see_cover of the beams across its footprint
        (+-see_w) are valid and pass beyond it (and >= see_min of them)'''
        c = self.trk.cfg
        if int(c.get('see_n') or 0) <= 0:
            return None
        sc = None
        for e in list(getattr(self, 'see_buf', ())):
            if abs(e[0] - float(det['stamp'])) < 1e-6:
                sc = e
        if sc is None:
            return None
        _, rr, aa = sc
        lx, ly, yaw = (det.get('laser') if det.get('laser') is not None else
                       (det['pose'][0] + self.laser_x * np.cos(det['pose'][2]), det['pose'][1] + self.laser_x * np.sin(det['pose'][2]),
                        det['pose'][2]))
        lx, ly, yaw = float(lx), float(ly), float(yaw)
        # pose consistency: the laser position against a constant-velocity prediction from the two previous detections
        hist = getattr(self, 'see_pose', [])
        st = float(det['stamp'])
        jump = False
        if len(hist) >= 2 and st > hist[-1][0] > hist[-2][0]:
            (t1, x1, y1, h1), (t2, x2, y2, h2) = hist[-2], hist[-1]
            k = (st - t2) / (t2 - t1)
            px, py = x2 + k * (x2 - x1), y2 + k * (y2 - y1)
            jump = (np.hypot(lx - px, ly - py) > float(c.get('see_jump', 0.15))
                    or abs((yaw - h2 - k * ((h2 - h1 + np.pi) % (2 * np.pi) - np.pi) + np.pi) % (2 * np.pi) - np.pi) > 0.15)
        if not hist or st > hist[-1][0]:
            hist = (hist + [(st, lx, ly, yaw)])[-3:]
            self.see_pose = hist
        if jump:
            self.n_see_jump = getattr(self, 'n_see_jump', 0) + 1
            return lambda tr: None
        ok = np.isfinite(rr) & (rr > 0.05) & (rr < float(self.cfg['detect'].get('r_max', 10.0)) + 2.0)

        def f(tr):
            s, d = tr.where(lf.L)
            x, y = lf.xy_at(s, d)
            x, y = float(x), float(y)
            D = float(np.hypot(x - lx, y - ly))
            if D < 0.3 or D > c['fov_range']:
                return None
            b = (np.arctan2(y - ly, x - lx) - yaw + np.pi) % (2 * np.pi) - np.pi
            w = np.abs((aa - b + np.pi) % (2 * np.pi) - np.pi) <= np.arctan2(c['see_w'], D)
            n_all = int(w.sum())
            r = rr[w & ok]
            th = int((r > D + c['see_m']).sum())
            hit = int((np.abs(r - D) <= c['see_m']).sum())
            front = int((r < D - c['see_m']).sum())
            if hit > float(c.get('see_hit', 0.0)) * max(th + hit, 1):
                return 'hit'
            if hit == 0 and front == 0 and th >= int(c['see_min']) and th >= float(c.get('see_cover', 0.0)) * n_all:
                return 'through'
            return None
        return f

    def lost(self, t, feat=None):
        '''no valid pose: nothing modified, no cap (the simulator zeroes the preview then); tracks are kept'''
        self.poll()
        self.v_cap = None
        self.idle = False
        self.res = None
        self.row = dict(t=t, valid=0, feat_before=feat, feat_after=feat)
        return feat

    def _persist_ok(self, tr, t, L, gap=None):
        """(12/17 P46b) sm.cap_persist [n_scans, window s, radius s m, radius d m, span s, size_min m, gap_min m, fill_min]: an object also
        counts (with sm.cap_confirm) when detections >= size_min m within the radii of the SAME course position (the track's last
        measurement) appear in >= n_scans scans of the last window s spanning >= span s, whatever track they were associated with
        (a static box whose track breaks into a new one every scan: 0537 173.3 / 233.3, obst run 2 at 8 m/s). First only >= gap_min
        ahead (closer: the confirmed-track path, cap_confirm; a return first seen 1.2-2 m ahead at 6.5 m/s cannot be stopped for
        anyway: 0615 / 0610 loop exit s 41.2); once counted, that position stays counted for 2 s (refreshed while seen)"""
        pc_ = self.sm.cfg.get('cap_persist')
        if not pc_ or not tr.visible:
            return False
        q_ = [float(x) for x in pc_]
        n_, win_, rs_, rd_, span_, smin_ = q_[:6]
        gmin_ = q_[6] if len(q_) > 6 else 0.0
        fmin_ = q_[7] if len(q_) > 7 else 0.0
        s0, d0 = float(tr.hs[-1]), float(tr.hd[-1])
        th_ = self.sm.cfg.get('cap_persist_thin')       # (P49) [size_min thin, radius m] or None
        thin_ = (float(th_[0]), float(th_[1])) if th_ else None
        lat_ = getattr(self, 'persist_lat', [])
        lat_ = [z for z in lat_ if t - z[2] <= 2.0]
        for k_, z in enumerate(lat_):
            if abs(float(wrap_s(s0 - z[0], L))) <= rs_ and abs(d0 - z[1]) <= rd_:
                lat_[k_] = (s0, d0, t)
                self.persist_lat = lat_
                return True
        self.persist_lat = lat_
        if gap is not None and float(gap) < gmin_:
            return False
        ts_ = []
        for st_, D in self.det_hist:
            if t - st_ > win_ or not len(D):
                continue
            m = (np.abs(wrap_s(D[:, 0] - s0, L)) <= rs_) & (np.abs(D[:, 1] - d0) <= rd_) & (D[:, 2] >= smin_) & (D[:, 3] >= fmin_)
            if thin_ is not None:
                # (12/17 P49 person) a thin object (a leg: track size 0.09) counts when it stands STILL: dets thin_[0]..size_min
                # within thin_[1] m of the track's position (the 0716 loop-entry ghost, size 0.16, jumped 0.3-0.6 m per scan)
                ds_ = np.abs(wrap_s(D[:, 0] - s0, L))
                m = m | ((ds_ <= thin_[1]) & (np.abs(D[:, 1] - d0) <= thin_[1]) & (D[:, 2] >= thin_[0]) & (D[:, 3] >= fmin_))
            if m.any():
                ts_.append(st_)
        ok_ = len(ts_) >= n_ and (max(ts_) - min(ts_)) >= span_ if ts_ else False
        if ok_:
            self.persist_lat.append((s0, d0, t))
            self.stats['persist_new'] = self.stats.get('persist_new', 0) + 1
        return ok_

    def _view_fwd(self, s, L):
        '''(12/17 P52) the farthest gap counted per detection: view_fwd, or view_fwd_far at the stations detect.far_obj'''
        v0, v1 = float(self.trk.cfg['view_fwd']), float(self.trk.cfg.get('view_fwd_far') or 0.0)
        wins = self.cfg['detect'].get('far_obj')
        if v1 <= v0 or not wins:
            return v0
        sm_ = np.asarray(s, float) % L
        far = np.zeros(sm_.shape, bool)
        for a, b in wins:
            a, b = float(a), float(b)
            far |= ((sm_ >= a) & (sm_ <= b)) if a <= b else ((sm_ >= a) | (sm_ <= b))
        return np.where(far, v1, v0)

    def _path_d(self, s, L):
        '''(12/17 P51, sm.path_prof) the lateral offset we really drive at station s (median of clean solo laps, uniform bins over the lap;
        the policy leaves the race line by up to 0.4 m on purpose, the same every lap) or None'''
        pp_ = self.sm.cfg.get('path_prof')
        if not pp_:
            return None
        n_ = len(pp_)
        x_ = (float(s) % L) / L * n_ - 0.5
        k_ = int(np.floor(x_))
        f_ = x_ - k_
        return float((1.0 - f_) * float(pp_[k_ % n_]) + f_ * float(pp_[(k_ + 1) % n_]))

    def _near_car(self, tr, t, L, gap):
        '''(12/17 P51) sm.near_confirm [n_scans, window s, size_min, size_max, fill_min, lat m, gap_max m]: an object first seen CLOSE (behind
        a blind exit) counts after n_scans scans instead of cap_confirm's time when it is car-sized, solid (fill) and on the path we really
        drive (path_prof) or on the line: |d - path| - size/2 < lat. Once counted it stays counted while the track lives and keeps >= 0.75 size_min'''
        nc_ = self.sm.cfg.get('near_confirm')
        if not nc_:
            return False
        ids_ = self.__dict__.setdefault('near_ids', {})
        n_, win_, smin_, smax_, fmin_, lat_, gmax_ = (float(x) for x in nc_[:7])
        if tr.id in ids_:
            if float(tr.size) >= 0.75 * smin_:
                return True
            del ids_[tr.id]                  # (P57) the track shrank to a small remnant (the car left): the normal confirmation again
        if not tr.visible or not 0.0 < float(gap) <= gmax_:
            return False
        s0, d0 = float(tr.hs[-1]), float(tr.hd[-1])
        dp_ = self._path_d(s0, L)
        k_, own_ = 0, False
        for st_, D in self.det_hist:
            if t - st_ > win_ or not len(D):
                continue
            off_ = np.abs(D[:, 1]) if dp_ is None else np.minimum(np.abs(D[:, 1]), np.abs(D[:, 1] - dp_))
            m = (np.abs(wrap_s(D[:, 0] - s0, L)) <= 0.5) & (np.abs(D[:, 1] - d0) <= 0.35) & (D[:, 2] >= smin_) & (D[:, 2] <= smax_) \
                & (D[:, 3] >= fmin_) & (off_ - 0.5 * D[:, 2] < lat_)
            k_ += int(m.any())
            own_ = own_ or bool((m & (np.abs(wrap_s(D[:, 0] - s0, L)) <= 0.05) & (np.abs(D[:, 1] - d0) <= 0.05)).any())
        if k_ < n_ or not own_:              # (P57, r208 no. 4) THIS track's own last measurement must be one of them, not a neighbour's
            return False
        if len(ids_) > 200:
            ids_.clear()
        ids_[tr.id] = t
        self.stats['near_car'] = self.stats.get('near_car', 0) + 1
        return True

    def _launch_car(self, tr, t, gap, d_e, v):
        '''(12/17 P56) sm.launch_confirm [v_max, gap_max m, size_min m, n_scans, lat m]: while we stand or drive off slowly (v < v_max) an
        object this close in front of the body (|d - d_e| - size/2 < lat) or on the line counts after n_scans measurements. cap_confirm's
        size 0.20 m left a car seen at 0.18 m without a cap for ever, its 0.3 s was too late from a 1.4 m gap. Counted while it lives'''
        lc_ = self.sm.cfg.get('launch_confirm')
        if not lc_:
            return False
        ids_ = self.__dict__.setdefault('launch_ids', {})
        if tr.id in ids_:
            return True
        vm_, gm_, sm_, n_, lat_ = (float(x) for x in lc_[:5])
        if v >= vm_ or not tr.visible or not 0.0 < float(gap) <= gm_ or tr.n < n_ or not sm_ <= float(tr.size) <= 0.8:
            return False
        if min(abs(float(tr.x[2]) - float(d_e)), abs(float(tr.x[2]))) - 0.5 * float(tr.size) >= lat_:
            return False
        if len(ids_) > 200:
            ids_.clear()
        ids_[tr.id] = t
        self.stats['launch_car'] = self.stats.get('launch_car', 0) + 1
        return True

    def _blind_slow(self, obs, t, s_e, lf, v=0.0, v_cap=None):
        '''(12/17 P51 no. 1, car 1045 t 267.5) sm.blind_slow [s0, s1, v, s_end, hold s, age s, decel, share, v_fast]: the loop exit hides a car until ~1.7-3 m.
        Speed limit v at the stations s0..s1 (reached with decel before s0) ONLY while a leader that was really seen (confirmed track, on
        the line, >= age s old, moving or car-sized) was lost from view in front of us < hold s ago and can still be before s_end: its last
        position + last speed * time is not past s_end (a fast opponent costs nothing; a prediction behind us = it is between us and
        s_end, unless it was last seen < 1 m ahead and we are past that place = passed). Ends at once when the scan passes through every line position up to s_end. No leader seen =
        no limit (solo laps). -> limit [m/s] or None'''
        s0, s1, vl, s9, hold, age, dec = (float(x) for x in self.sm.cfg['blind_slow'][:7])
        L = lf.L
        age_ = {tr.id: t - float(tr.t_first) for tr in self.trk.tracks if tr.confirmed}
        for o in sorted(obs, key=lambda q: -q['gap']):           # the nearest one wins
            if o.get('ghost') or not o['visible'] or not 0.0 < o['gap'] < 12.0 or age_.get(o['id'], 0.0) < age:
                continue
            if abs(o['d']) - 0.5 * o['size'] >= 0.6 or not (o.get('dyn') or 0.2 <= o['size'] <= 0.8):
                continue
            self.bl = dict(t=t, s=float(o['s']) % L, vs=max(float(o['vs']), 0.0), gap=float(o['gap']), free=0, det=None)
        b = getattr(self, 'bl', None)
        if b is None:
            return None
        tau, s_ego = t - b['t'], float(s_e) % L
        if tau > hold:
            self.bl = None
            return None
        if tau < 0.2 or s_ego > s1:                              # in view: the follow law drives
            return None
        left = (s9 - b['s'] + 0.5 * L) % L - 0.5 * L              # way from its last position to the end of the blind stretch
        c_ = self.sm.cfg['blind_slow']                           # [.., share, v_fast]: a leader slower than v_fast may have braked out of sight:
        k_ = float(c_[7]) if len(c_) > 8 and b['vs'] < float(c_[8]) else 1.0      # only this share of its last speed counts (sim blon run 1)
        if left <= 0.0 or k_ * b['vs'] * tau > left:
            self.bl = None
            return None
        if b['gap'] < 1.0 and (s_ego - b['s'] + 0.5 * L) % L - 0.5 * L > -0.3:     # (review) it was right at us and we are past the place: passed
            self.bl = None
            return None
        if v_cap is None and v < 0.3:                            # (review) standing: never a running limit that could open the STOP latch
            return None
        v_ = vl if s_ego >= s0 else float(np.sqrt(vl * vl + 2.0 * dec * (s0 - s_ego)))
        if v_ > 6.5:
            return None
        det = self.last_det
        if det is not None and det.get('stamp') != b['det']:
            b['det'] = det.get('stamp')
            f_ = self._see_sd(lf, det)
            b['free'] = b['free'] + 1 if f_ is not None and all(f_(float(q), 0.0) == 'through' for q in np.arange(s_ego + 1.0, s9, 0.4)) else 0
            if b['free'] >= 2:
                self.bl = None
                return None
        self.stats['blind_slow'] = self.stats.get('blind_slow', 0) + 1
        return v_

    def step(self, feat, tp, i, ref, v, t):
        t0 = time.perf_counter()
        lf = self.frame(tp)
        if lf is not self.lf:                    # first step or the course direction switched: new frame
            if self.lf is not None:
                self.reset()
            self.lf = lf
        self.poll()
        det = self.last_det
        if det is not None and det['stamp'] < getattr(self, 'det_floor', -1e18):
            det = None                           # (12/16 race mode) a detection from before the restart (old pose)
        # (12/16) ALONE on the track: the last full step was plain GB without any track and nothing new was detected -> the same result, no work
        # and no log row (the full step costs the node ~10 % of its time per scan on the car). Every 4th step runs in full (log ~10 Hz).
        if det is not None and det['stamp'] != self.det_used and not len(det['obs']) and not self.trk.tracks and self.idle:
            self.det_used = det['stamp']
            self.stats['det'] += 1
        if self.idle and not self.trk.tracks and (det is None or det['stamp'] == self.det_used) and self.idle_n < 3:
            self.idle_n += 1
            self.row = None
            self.stats['steps'] += 1
            self.stats['modes'][GB] += 1
            return np.asarray(feat, np.float32) if self.active else feat      # = preview_mod without a path and a cap
        self.idle_n = 0
        # (12/17 edge case A17) tracks expire only inside trk.update = when a NEW detection comes. A dead / hung detection process is
        # replaced by the node's own detection within ~1 s (detect), but with no output at all (that fails too) the last opponent stayed
        # for good = a ghost cap / STOP. No new detection over track.no_det_s s of steps in a row with a valid pose: tracks unseen that
        # long are dropped, as empty detections would do. The time starts again after a step gap (pose lost): a track from before the
        # loss can still be matched by the first detection after it, as before
        nd_ = float(self.trk.cfg.get('no_det_s') or 0.0)
        if nd_ > 0:
            if t - getattr(self, 'nd_step_t', -1e18) > 0.5 or t < getattr(self, 'nd_step_t', -1e18) \
               or (det is not None and det['stamp'] != self.det_used):
                self.nd_t0 = t
            self.nd_step_t = t
            if self.trk.tracks and t - self.nd_t0 > nd_:
                old_ = [tr for tr in self.trk.tracks if t - tr.t_seen > nd_]
                if old_:
                    self.trk.tracks = [tr for tr in self.trk.tracks if t - tr.t_seen <= nd_]
                    self.stats['no_det_drop'] = self.stats.get('no_det_drop', 0) + len(old_)
                    print(f'[h2h] NO DETECTION OUTPUT for {t - self.nd_t0:.1f} s: {len(old_)} old track(s) dropped, driving without '
                          'opponent detection', flush=True)
        s_e, d_e = lf.ego(ref[0], ref[1], i)
        row = dict(t=t, valid=1, pose_x=ref[0], pose_y=ref[1], pose_yaw=ref[2], ego_s=s_e, ego_d=d_e, ego_v=v)
        if det is not None:
            row.update(det_stamp=det['stamp'], det_age=t - det['stamp'], det_ms=det['ms'], det_x=det['laser'][0],
                       det_y=det['laser'][1], det_yaw=det['laser'][2], n_raw=det['n_raw'],
                       n_obs=len(det['obs']), drops=det['drops_s'] if 'drops_s' in det else drops_str(det['drops']),
                       align_dx=det['align'][0], align_dy=det['align'][1], align_dth=det['align'][2],
                       align_ok=int(det['align_ok']),
                       cand=det['cand_s'] if 'cand_s' in det else cand_str(det['cand']))
        if det is not None and det['stamp'] != self.det_used:
            self.det_used = det['stamp']
            def gate_(O):
                if not len(O):
                    return np.zeros((0, 3))
                s, d, j = lf.sd(O[:, 0], O[:, 1], i, back=2.0, fwd=12.0)
                g = lf.gap(s, s_e)
                c = self.trk.cfg
                inside = (d <= lf.bl[j] + 0.3) & (d >= -lf.br[j] - 0.3)
                m = (g >= c['view_back']) & (g <= self._view_fwd(s, lf.L)) & inside
                return np.column_stack([s[m], d[m], O[m, 2]])
            dets = gate_(det['obs'])
            if self.sm.cfg.get('cap_persist') or self.sm.cfg.get('near_confirm'):
                # [s, d, size, fill] of the gated detections; fill = points / beams the cluster's width spans at its range (car LiDAR
                # 1081 beams over 270 deg): a solid box / car 1.0-1.4, the loop-entry floor ghost median 0.55 (0610 / 0716: 39 hits)
                O_ = np.asarray(det['obs'], float).reshape(-1, 7) if len(det['obs']) else np.zeros((0, 7))
                H_ = np.zeros((0, 4))
                if len(O_):
                    s_, d_, j_ = lf.sd(O_[:, 0], O_[:, 1], i, back=2.0, fwd=12.0)
                    g_ = lf.gap(s_, s_e)
                    m_ = (g_ >= self.trk.cfg['view_back']) & (g_ <= self._view_fwd(s_, lf.L)) \
                        & (d_ <= lf.bl[j_] + 0.3) & (d_ >= -lf.br[j_] - 0.3)
                    f_ = O_[:, 3] * 0.0043633 * O_[:, 4] / np.maximum(O_[:, 2], 0.05)
                    H_ = np.column_stack([s_[m_], d_[m_], O_[m_, 2], f_[m_]])
                self.det_hist.append((float(det['stamp']), H_))
                while self.det_hist and float(det['stamp']) - self.det_hist[0][0] > 1.0:
                    self.det_hist.popleft()
            soft = gate_(np.asarray(det.get('soft', np.zeros((0, 7))), float).reshape(-1, 7))     # (12/16) hysteresis: update only
            self.trk.update(det['stamp'], dets, lf.L, lambda s: lf.v[int(lf.index(s))], self._in_fov(lf, det['pose']), soft=soft,
                            see=self._see(lf, det))
            try:                                 # (12/16 20:20 follow law) the ego's s at this detection: measured gaps for the leader speed
                self.f_det = (float(det['stamp']), float(lf.ego(det['pose'][0], det['pose'][1], i)[0]), lf.L)
            except Exception:                    # noqa: BLE001
                self.f_det = None
            self.stats['det'] += 1
            self.stats['det_ms'].append(det['ms'])
        obs = []
        for tr in self.trk.tracks:
            if not tr.confirmed:
                nn = int(self.trk.cfg.get('near_n') or 0)
                if nn <= 0 or tr.n < nn or tr.consec < nn or not tr.visible or abs(tr.x[2]) > self.trk.cfg['near_d'] \
                   or not 0.0 < float(lf.gap(tr.x[0], s_e)) <= self.sm.cfg['safe_gap'] + v * self.trk.cfg['near_t'] \
                   + v * v / (2.0 * self.sm.cfg['safe_a_ego']):
                    if not (self.sm.cfg.get('cap_persist') and self._persist_ok(tr, t, lf.L, float(lf.gap(tr.x[0], s_e)))) \
                       and not self._near_car(tr, t, lf.L, float(lf.gap(tr.x[0], s_e))) \
                       and not self._launch_car(tr, t, float(lf.gap(tr.x[0], s_e)), d_e, v):
                        continue             # (12/16) else: near fast path, see TRACK_DEFAULT near_n; (P46b) or seen in place
                else:
                    self.stats['near'] = self.stats.get('near', 0) + 1
            s, d, vs, vd, kind = tr.report(t, lf.L)
            cc_ = self.sm.cfg.get('cap_confirm')
            if cc_:
                # (12/17 USER RULE 07:45, P46: 'no rule may slow the car unless a real car is confirmed in front of it') sm.cap_confirm
                # [t_min, size_min]: an object counts (cap, trail, side latch, stop curve) only as a CONFIRMED track seen >= t_min s,
                # >= size_min m, voted (not 'new'); the near fast path for unconfirmed tracks is off; never-moving objects off the line
                # stay out by static_line_tol as before. Third value 0: a confirmed track not voted yet ('new') counts too
                strict_ = len(cc_) < 3 or bool(cc_[2])
                if not tr.confirmed or (strict_ and kind == 'new') or t - float(tr.t_first) < float(cc_[0]) or float(tr.size) < float(cc_[1]):
                    if not self._persist_ok(tr, t, lf.L, float(lf.gap(s, s_e))) and not self._near_car(tr, t, lf.L, float(lf.gap(s, s_e))) \
                       and not self._launch_car(tr, t, float(lf.gap(s, s_e)), d_e, v):
                        self.stats['unconfirmed'] = self.stats.get('unconfirmed', 0) + 1
                        continue
                    self.stats['persist'] = self.stats.get('persist', 0) + 1
            gz_ = self.sm.cfg.get('ghost_zone')
            if gz_ and not tr.ever_dynamic and kind in ('new', 'static'):
                # (12/17 P46, sm.ghost_zone [[s_lo, s_hi, |d| max, gap_min, v_min], ...]) a FIXED floor return on this map: the loop entry
                # s 32.5-33.6 seen from the straight's end (s 25-28) at 5.5-7.6 m and > 7.7 m/s, 2-4 scans, never closer (cars 0537 / 0610
                # / 0615 / 0716 / 0720: 15 ghost caps 4.6-6.9 m/s at 8.4 m/s). A never-moving object there counts once it is within gap_min
                # or we are slower than v_min (a real box there: capped from gap_min on); 'dynamic' tracks always count
                g0_ = float(lf.gap(s, s_e))
                if any((float(z[0]) <= float(s) % lf.L <= float(z[1])) and abs(float(d)) <= float(z[2]) and g0_ > float(z[3])
                       and v > float(z[4]) for z in gz_):
                    self.stats['ghost_zone'] = self.stats.get('ghost_zone', 0) + 1
                    continue
            tol = self.sm.cfg.get('static_line_tol')
            if tol is not None and not tr.ever_dynamic and abs(d) - 0.5 * tr.size > tol:
                # (12/17 h2h-verify, GPT r191 #8 / person walking in) still counted when it is in front of the car where it IS
                # (static_line_ego: |d - d_e| - size/2 < this; ego 0.30 m off the line, object 0.42 m: skipped at a 1.3 m gap) or
                # moving onto the line (static_line_pred [s]: |d + vd * t| - size/2 < tol). 0 = old
                le_ = float(self.sm.cfg.get('static_line_ego') or 0.0)
                lp_ = float(self.sm.cfg.get('static_line_pred') or 0.0)
                keep_ = (le_ > 0 and abs(d - d_e) - 0.5 * tr.size < le_) or \
                        (lp_ > 0 and abs(d + float(vd) * lp_) - 0.5 * tr.size < tol)
                pt_, dp_ = float(self.sm.cfg.get('path_tol') or 0.0), self._path_d(s, lf.L)
                keep_ = keep_ or (pt_ > 0 and dp_ is not None and abs(d - dp_) - 0.5 * tr.size < pt_)    # (P51) on the path we really drive
                if not keep_:
                    self.stats['static_skip'] = self.stats.get('static_skip', 0) + 1
                    continue                 # (12/12) never moved and off the line: a wall piece, not a car
            tau_ = float(self.sm.cfg.get('vs_tau', 0.0) or 0.0)
            if tau_ > 0:                     # (12/16 22:50, car 2204 P32) opp_vs 1.8 -> -0.1 in one frame made the RSS cap jump 2.7 -> 1.36
                e_ = self.vs_ema.get(tr.id)
                if e_ is not None and 0.0 <= t - e_[0] < 1.0:
                    a_ = min(max(t - e_[0], 0.0) / (tau_ + max(t - e_[0], 1e-3)), 1.0)
                    vs = e_[1] + a_ * (float(vs) - e_[1])
                self.vs_ema[tr.id] = (t, float(vs))
                if len(self.vs_ema) > 200:
                    self.vs_ema = {k: e for k, e in self.vs_ema.items() if t - e[0] < 2.0}
            obs.append(dict(id=tr.id, s=s, d=d, vs=vs, vd=vd, size=tr.size, kind=kind, visible=tr.visible,
                            dyn=bool(tr.ever_dynamic or kind == 'dynamic'), d_path=self._path_d(s, lf.L),
                            gap=float(lf.gap(s, s_e))))
        self.obs_last = (t, obs, float(s_e), float(d_e), lf)     # (12/17 P46) for the node's policy-input masking (h2h_mask_side)
        nr_ = float(self.sm.cfg.get('new_inherit_r') or 0.0)
        if nr_ > 0:
            # (12/17 P41, sm.new_inherit_r) new/dynamic hysteresis: a NEW track (not yet voted, KF speed from 0: vs -0.4..-1.0 for a
            # person walking away at 1.5 m/s) within new_inherit_r m (along and across) of a dynamic track moving > 0.5 m/s is a part
            # of that object (legs / box): it takes that track's speed. Old: its own KF speed -> RSS cap 0 -> STOP latch
            mov_ = [o for o in obs if o['kind'] == 'dynamic' and float(o['vs']) > 0.5]
            for o in obs:
                if o['kind'] != 'new' or not mov_:
                    continue
                nb_ = min(mov_, key=lambda q: abs(q['gap'] - o['gap']))
                if abs(nb_['gap'] - o['gap']) < nr_ and abs(nb_['d'] - o['d']) < nr_ and float(o['vs']) < float(nb_['vs']):
                    o['vs'], o['kind'], o['dyn'] = float(nb_['vs']), 'dynamic', True
                    self.stats['new_inherit'] = self.stats.get('new_inherit', 0) + 1
        if float(self.trk.cfg.get('occl_hold') or 0.0) > 0:
            obs = self._occl(obs, t, lf, s_e)
        prev = self.sm.mode
        res = self.sm.step(t, lf, self.spl, obs, s_e, d_e, v)
        self.res = res
        self.sp = None
        if self.sm.cfg.get('static_pass'):
            try:
                self.sp = self._static_pass(res, obs, t, lf)
            except Exception:                # noqa: BLE001 (never stop the step)
                self.sp = None
        if _DBG and res.get('v_trail') is None:
            for tr in self.trk.tracks:
                g_ = float(lf.gap(tr.x[0], s_e))
                if 0.0 < g_ < 4.0:
                    ob_ = [o for o in obs if o['id'] == tr.id]
                    print(f"[cap-dbg] t {t:.2f} NO CAP: track {tr.id} conf {tr.confirmed} static {tr.static} everdyn {tr.ever_dynamic} vis {tr.visible} "
                          f"kf_gap {g_:.2f} d {tr.x[2]:.2f} rep {tuple(round(float(q), 2) if not isinstance(q, str) else q for q in tr.report(t, lf.L))} "
                          f"in_obs {[(round(o['gap'], 2), round(o['d'], 2), o.get('ghost')) for o in ob_]} mode {res.get('mode')} "
                          f"ghosts {[(round(o['gap'], 2), o['id']) for o in obs if o.get('ghost')]}", flush=True)
        v_cap = self.follow(res, t, v)
        self.sd_cap = None
        if self.sm.cfg.get('side_hold'):
            try:
                sc_ = self._side_rule(res, obs, t, v, d_e, s_e=s_e, lf=lf)
            except Exception:                    # noqa: BLE001 (never stop the step)
                sc_, self.sd = None, None
            if sc_ is not None and (v_cap is None or sc_ < v_cap):
                v_cap = sc_
                self.follow_on = True            # smooth speed matching: no STOP latch in the node (as the follow law)
                self.stats['side_hold'] = self.stats.get('side_hold', 0) + 1
            self.sd_cap = sc_
        self.sc_cap = None
        if self.sm.cfg.get('stop_curve'):
            try:
                v_cap = self._stop_curve(res, obs, t, v, s_e, d_e, v_cap, lf)
            except Exception:                    # noqa: BLE001 (never stop the step)
                self.sc = None
        self.bl_cap = None
        if self.sm.cfg.get('blind_slow'):
            try:
                self.bl_cap = self._blind_slow(obs, t, s_e, lf, v, v_cap)
            except Exception:                    # noqa: BLE001 (never stop the step)
                self.bl = None
            if self.bl_cap is not None and (v_cap is None or self.bl_cap < v_cap):
                v_cap = self.bl_cap
                self.follow_on = True            # a running limit, never a STOP latch in the node
        self.sd_last = (t, v_cap)
        f2, vmin = preview_mod(feat, lf, self.spl, int(i), res['path'], tp.ck, tp.cv,
                               v_cap if self.cfg['sm'].get('feat_cap', True) else None, self.to_policy)
        self.v_cap = v_cap
        self.idle = not self.trk.tracks and res['mode'] == GB and res['path'] is None and res['v_trail'] is None and self.sm.frozen is None \
            and (v_cap is None or not self.sm.cfg.get('side_hold')) and getattr(self, 'bl', None) is None     # (side_hold) its hold / release ramp needs full steps
        st = self.stats
        st['steps'] += 1
        st['modes'][res['mode']] = st['modes'].get(res['mode'], 0) + 1
        if res['mode'] != prev:
            st['trail_trig'] += int(res['mode'] == 'TRAIL' and prev == GB)
            st['ot_trig'] += int(res['mode'] == 'OT')
        tg = res['target'] or res['cap_by'] or (min(obs, key=lambda o: abs(o['gap'])) if obs else None)
        p = res['plan']
        row.update(n_tracks=len(self.trk.tracks),
                   tracks=';'.join(f"{tr.id}:{tr.x[0]:.2f}:{tr.x[2]:.2f}:{tr.x[1]:.2f}:{tr.x[3]:.2f}:"
                                   f"{'n' if tr.static is None else ('s' if tr.static else 'd')}:{tr.P[0, 0]:.4f}:"
                                   f"{int(tr.visible)}:{t - tr.t_first:.2f}:{int(tr.confirmed)}" for tr in self.trk.tracks[:6]),
                   mode=res['mode'], reason=res['reason'], v_trail=res['v_trail'], v_cap=self.v_cap, vlim_min=vmin,
                   path=int(res['path'] is not None), feat_before=feat, feat_after=f2)
        if tg is not None:
            row.update(opp_id=tg['id'], opp_kind=tg['kind'], opp_s=tg['s'], opp_d=tg['d'], opp_vs=tg['vs'],
                       opp_size=tg['size'], opp_visible=int(tg['visible']), gap=tg['gap'], closing=v - tg['vs'])
        if p is not None:
            row.update(side=p['side'], D=p['D'], c=p['c'], s_apex=p['s_apex'], spl_valid=int(p['valid']))
        ms = (time.perf_counter() - t0) * 1e3
        row['step_ms'] = ms
        st['step_ms'].append(ms)
        self.row = row
        return f2 if self.active else feat

    # ------------------------------------------------------------------ log
    def write_log(self, act_before=None, act_after=None, applied=False):
        if self.log_f is None or self.row is None:
            return
        r = self.row
        r['act_v_before'], r['act_v_after'], r['applied'] = act_before, act_after, int(bool(applied))

        self.row = None
        try:
            self.log_f.write(csv_row(r, LOG_FIELDS))
            self.log_n += 1
            if self.log_n % 40 == 0:
                self.log_f.flush()
        except Exception as e:               # noqa: BLE001 (12/17 r191 sec. 5: a full disk / I/O error must not leave the scan callback)
            print(f'[h2h] log write failed ({e!r}): H2H CSV log off', flush=True)
            try:
                self.log_f.close()
            except Exception:                # noqa: BLE001
                pass
            self.log_f = None

    def close(self):
        self.closed = True
        if self.proc is not None:
            self.proc.close()
        if self.log_f is not None:
            self.log_f.close()
            self.log_f = None

    def summary(self):
        st = self.stats
        dm, sm = np.array(list(st['det_ms']) or [0.0]), np.array(list(st['step_ms']) or [0.0])
        return (f"h2h {self.mode}: {st['steps']} steps, {st['det']} detection frames, modes "
                + ' '.join(f'{k} {n}' for k, n in st['modes'].items())
                + f", GB->TRAIL {st['trail_trig']}, ->OT {st['ot_trig']}; detect median {np.median(dm):.2f} ms "
                f"p99 {np.percentile(dm, 99):.2f}, step median {np.median(sm):.2f} ms p99 {np.percentile(sm, 99):.2f}")
