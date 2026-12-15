'''
12/09 head-to-head extension of the GPU simulator (opt-in subclass: utils/gpu_sim.py is unchanged).

Race format (user, 12/09): 1 vs 1, the two cars start on opposite sides of the lap and chase each other; passing the
other car wins, following it safely is fine; no obstacles.

One opponent car per env (share `prob` of the episodes):
  - a kinematic follower of the track's race line (the preview line, bank.pv): progress along the line at speed
    v = scale x the line's speed plan (accel / brake limited), a slowly changing lateral offset (blocking / other
    lines), and it brakes behind the ego car instead of ramming it;
  - spawned half a lap ahead (race start) or 1.5-12 m ahead (practice of catching up);
  - seen by the LiDAR: every beam is intersected with the opponent's body box at the scan height (size randomised,
    the race rules ask for a >= 12 x 12 cm box at 10-30 cm); the box is in the TTC check like a wall;
  - contact = ego footprint overlaps the opponent footprint (same car size) -> collision (crash, episode ends);
  - info / reward: overtake event (ego gets a car length ahead of an opponent it was behind), proximity cost,
    along-line gap.
'''
import math

import torch

from utils.gpu_sim import GpuF1Env, F64, nearest_point

F32 = torch.float32

DEFAULT_H2H = dict(
    prob=1.0,                    # share of episodes with an opponent
    # (12/15 user: meet as many cars / obstacles as possible) static obstacles + respawns
    static_prob=0.0,             # share of opponents that are STATIC (stopped car / object), placed off the line by up to static_offset
    static_offset=0.30,          # [m]
    respawn=False,               # a passed (> respawn_behind behind) or far-away (> respawn_far ahead) opponent is re-spawned
    respawn_behind=3.0,          # respawn_gap ahead of the ego as a new random static / dynamic opponent (episode continues)
    respawn_far=15.0,
    respawn_gap=(2.0, 8.0),
    # (12/15 r106/r107) OVERTAKING SECTORS + pass-feasibility gate (car state_machine sm.ot_sectors): OVERTAKE may start only while the
    # ego is inside a sector (lap fraction lo..hi of the race line) AND the pass is predicted to finish inside it: distance to the sector
    # end >= ego speed x (gap + pass_back + car length) / max(ego - opponent speed, 0.2) + ot_brake_margin; else TRAIL. An overtake that
    # leaves the sector while still behind falls back to TRAIL. None = everywhere (old behaviour).
    ot_sectors=None,             # (lo, hi) lap fraction, e.g. (0.42, 0.59) = s 16.8-23.5 m of Final1215S_l1207
    pass_back=1.0,               # [m] the pass counts as done this far ahead of the opponent (car sm.pass_back)
    trail_expert_below=0.0,      # (12/16) [m/s] expert steering while trailing below this speed (car h2h_trail_pp_below); 0 = off
    trail_expert_stanley=True,   # ... with the car's Stanley tracker (else the pure-pursuit expert)
    ot_static_anywhere=False,    # (12/16) static obstacles may be evaded outside ot_sectors (car sm.ot_static_anywhere)
    ot_brake_margin=2.0,         # [m] left before the sector end to merge and brake
    gap_half_prob=0.4,           # opponent half a lap ahead (the race start), else gap_near [m] ahead
    gap_near=(1.5, 12.0),
    speed_scale=(0.6, 0.95),     # x the line's speed plan
    fast_prob=0.1,               # share of opponents about as fast as the plan
    fast_scale=(0.95, 1.05),
    a_acc=4.0, a_brake=4.5,      # opponent accel / brake limits [m/s^2]
    offset_prob=0.3,             # share of offset holds off the line
    offset_max=0.25,             # [m] lateral offset from the line
    offset_rate=0.4,             # [m/s] lateral speed toward the target offset
    offset_hold=(1.0, 4.0),      # [s] between target changes
    box_len=(0.30, 0.50),        # [m] LiDAR-visible body at the scan height (randomised per episode)
    box_wid=(0.15, 0.27),
    overtake_bonus=0.0,          # reward per pass
    prox_cost=0.0,               # per step, x (prox_dist - free distance) when closer than prox_dist
    prox_dist=0.25,              # [m] free distance between the two footprints
    window=40,                   # [points] local search window for the ego's line index
    # hybrid local planner (ForzaETH race_stack state machine + spline planner, simplified): the preview line the
    # policy follows is the race line, an offset around the opponent (OVERTAKE) or the race line with a speed cap
    # that holds a gap (TRAILING)
    planner=True,
    ot_trigger=(3.0, 8.0),       # [m] start planning when the opponent is this close ahead (grows with closing speed)
    ot_width=0.65,               # [m] lateral distance of the pass from the opponent's centre (2 half widths + margin)
    ot_ramp_in=3.0, ot_hold_before=1.0, ot_hold_after=1.5, ot_ramp_out=3.0,   # [m] offset profile around it
    free_margin=0.10,            # [m] wall clearance of the ego footprint on the pass (EDT >= half width + margin)
    plan_alat=6.0,               # [m/s^2] speed limit on the offset path's extra curvature
    # safe-following speed cap (whenever the planned path overlaps the opponent laterally): the ego can stop behind
    # the opponent even if the opponent brakes at safe_a_opp, braking itself at safe_a_ego after safe_t_react
    safe_gap=1.0,                # [m] centre-to-centre gap left at standstill (car length 0.6 + 0.4)
    safe_a_ego=3.0, safe_a_opp=4.5, safe_t_react=0.2,
    safe_range=10.0,             # [m] apply within this gap
    safe_lat=0.45,               # [m] lateral overlap: |path offset - opponent offset| below this
)
GB, OT, TRAIL = 0, 1, 2


class GpuH2HEnv(GpuF1Env):
    '''GpuF1Env + one opponent car per env (see the module docstring). h2h: dict overriding DEFAULT_H2H.'''

    def __init__(self, *args, h2h=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.h2h = {**DEFAULT_H2H, **(h2h or {})}
        N, dev = self.N, self.device
        z = lambda: torch.zeros(N, dtype=F64, device=dev)          # noqa: E731
        self.o_on = torch.zeros(N, dtype=torch.bool, device=dev)
        self.o_p, self.o_v, self.o_scale, self.o_d, self.o_dt, self.o_hold = z(), z(), z(), z(), z(), z()
        self.o_bl, self.o_bw = z(), z()
        self.o_x, self.o_y, self.o_yaw = z(), z(), z()
        self.e_i = torch.zeros(N, dtype=torch.int64, device=dev)    # ego's index on the line (true pose)
        self.gap = z()                                              # [m] along the line, opponent ahead > 0
        self.passed = torch.zeros(N, dtype=torch.bool, device=dev)
        self.o_static = torch.zeros(N, dtype=torch.bool, device=dev)   # (12/15) static obstacle
        self.respawns = 0
        self.behind = torch.zeros(N, dtype=torch.bool, device=dev)   # (12/15) latched: was behind the opponent (pass detection)
        self.pace_cap = z()                                         # (12/15) safe-following cap for the pace reward, 0 = none
        self.contact = torch.zeros(N, dtype=torch.bool, device=dev)
        self.overtake = torch.zeros(N, dtype=torch.bool, device=dev)
        self.free_d = torch.full((N,), float('inf'), dtype=F64, device=dev)
        self.mode = torch.zeros(N, dtype=torch.int64, device=dev)
        self.ot_d = z()                                             # OVERTAKE: lateral offset from the line [m]
        fr = float(self.fp_u.max())
        rr = float(-self.fp_u.min())
        hw = float(self.fp_v.max())
        self._rect = (rr, fr, hw)                                   # footprint: u in [-rr, fr], v in [-hw, hw]
        inc = self.FOV / (self.NUM_BEAMS - 1)
        self._beam_ang = (-self.FOV / 2.0 + torch.arange(self.NUM_BEAMS, dtype=F64, device=dev) * inc)

    # ------------------------------------------------------------------ opponent on the line
    def _line_pose(self, tid, p):
        '''pose on the line at fractional index p (wrapped): x, y, heading'''
        ln = self.line
        n = ln['n'][tid]
        p = torch.remainder(p, n.to(F64))
        i0 = p.floor().to(torch.int64)
        i1 = torch.remainder(i0 + 1, n)
        f = p - i0.to(F64)
        xy0, xy1 = ln['xy'][tid, i0], ln['xy'][tid, i1]
        xy = xy0 + (xy1 - xy0) * f[:, None]
        h = torch.atan2(xy1[:, 1] - xy0[:, 1], xy1[:, 0] - xy0[:, 0])
        return xy[:, 0], xy[:, 1], h, i0

    def _opp_pose_update(self, idx):
        x, y, h, _ = self._line_pose(self.tid[idx], self.o_p[idx])
        d = self.o_d[idx]
        self.o_x[idx] = x - d * torch.sin(h)
        self.o_y[idx] = y + d * torch.cos(h)
        self.o_yaw[idx] = h

    def _ego_index(self, idx, full=False):
        '''ego's nearest line index from the true pose: full search at reset, a window around the last one after'''
        st = self.state[idx]
        tid = self.tid[idx]
        ln = self.line
        if full:
            return nearest_point(ln['xy'], ln['n'], tid, st[:, 0].contiguous(), st[:, 1].contiguous())
        w = int(self.h2h['window'])
        n = ln['n'][tid]
        j = torch.remainder(self.e_i[idx, None] + torch.arange(-w, w + 1, device=self.device)[None, :], n[:, None])
        P = ln['xy'][tid[:, None], j]
        d2 = (P[..., 0] - st[:, 0, None]) ** 2 + (P[..., 1] - st[:, 1, None]) ** 2
        return j.gather(1, d2.argmin(1, keepdim=True)).squeeze(1)

    def _spawn(self, idx, respawn=False, gmin=None):
        c = self.h2h
        n = idx.numel()
        dev = self.device
        tid = self.tid[idx]
        ln = self.line
        self.e_i[idx] = self._ego_index(idx, full=True)
        on = torch.ones(n, dtype=torch.bool, device=dev) if respawn else self._u(n) < float(c['prob'])
        self.o_on[idx] = on
        L = ln['ds'][tid] * ln['n'][tid].to(F64)
        half = self._u(n) < (0.0 if respawn else float(c['gap_half_prob']))
        gap = torch.where(half, L / 2.0, self._u(n, *(c['respawn_gap'] if respawn else c['gap_near'])))
        if gmin is not None:
            gap = torch.maximum(gap, gmin)
        self.o_p[idx] = self.e_i[idx].to(F64) + gap / ln['ds'][tid]
        fast = self._u(n) < float(c['fast_prob'])
        self.o_scale[idx] = torch.where(fast, self._u(n, *c['fast_scale']), self._u(n, *c['speed_scale']))
        _, _, _, i0 = self._line_pose(tid, self.o_p[idx])
        self.o_v[idx] = self.o_scale[idx] * ln['v'][tid, i0]
        st_ = on & (self._u(n) < float(c.get('static_prob', 0.0)))     # (12/15) static obstacle: stopped, off the line
        self.o_static[idx] = st_
        self.o_scale[idx] = torch.where(st_, torch.zeros_like(self.o_scale[idx]), self.o_scale[idx])
        self.o_v[idx] = torch.where(st_, torch.zeros_like(self.o_v[idx]), self.o_v[idx])
        sd = self._u(n, -float(c.get('static_offset', 0.3)), float(c.get('static_offset', 0.3)))
        self.o_d[idx] = torch.where(st_, sd, torch.zeros_like(sd))
        self.o_dt[idx] = self.o_d[idx]
        self.o_hold[idx] = self._u(n, *c['offset_hold'])
        self.o_bl[idx] = self._u(n, *c['box_len'])
        self.o_bw[idx] = self._u(n, *c['box_wid'])
        self.gap[idx] = torch.where(on, gap, torch.zeros_like(gap))
        self.passed[idx] = False
        self.behind[idx] = False
        self.pace_cap[idx] = 0.0
        self.contact[idx] = False
        self.overtake[idx] = False
        self.free_d[idx] = float('inf')
        self.mode[idx] = GB
        self.ot_d[idx] = 0.0
        self._opp_pose_update(idx)
        del dev

    def _opp_advance(self):
        '''one control step of every opponent (before the ego's physics step)'''
        c = self.h2h
        dt = self.dt
        idx = torch.nonzero(self.o_on).squeeze(1)
        if idx.numel() == 0:
            return
        n = idx.numel()
        tid = self.tid[idx]
        ln = self.line
        _, _, _, i0 = self._line_pose(tid, self.o_p[idx])
        vt = self.o_scale[idx] * ln['v'][tid, i0]
        # do not ram the ego car: it is ahead within ~1.2 m along the line and laterally overlapping -> slow down
        g = -self.gap[idx]                                          # ego ahead of the opponent > 0
        dl = (self.o_d[idx] - self.ey_line(idx)).abs()
        behind = (g > 0.0) & (g < 1.2) & (dl < 0.45)
        vt = torch.where(behind, torch.minimum(vt, 0.8 * self.state[idx, 3]), vt)
        dv = torch.clamp(vt - self.o_v[idx], -c['a_brake'] * dt, c['a_acc'] * dt)
        self.o_v[idx] = torch.clamp(self.o_v[idx] + dv, min=0.0)
        self.o_p[idx] = self.o_p[idx] + self.o_v[idx] * dt / ln['ds'][tid]
        # lateral offset: hold a target for a while, move toward it
        hold = self.o_hold[idx] - dt
        new = hold <= 0
        off = torch.where(self._u(n) < float(c['offset_prob']), self._u(n, -c['offset_max'], c['offset_max']),
                          torch.zeros(n, dtype=F64, device=self.device))
        off = torch.where(self.o_static[idx], self.o_d[idx], off)          # (12/15) static: stays where it is
        self.o_dt[idx] = torch.where(new, off, self.o_dt[idx])
        self.o_hold[idx] = torch.where(new, self._u(n, *c['offset_hold']), hold)
        step = c['offset_rate'] * dt
        self.o_d[idx] = self.o_d[idx] + torch.clamp(self.o_dt[idx] - self.o_d[idx], -step, step)
        self._opp_pose_update(idx)
        # keep the opponent's footprint off the walls: pull it back toward the line where a corner is in a wall
        rr, fr, hw = self._rect
        cs, sn = torch.cos(self.o_yaw[idx]), torch.sin(self.o_yaw[idx])
        bad = torch.zeros(n, dtype=torch.bool, device=self.device)
        for u, v in ((fr, hw), (fr, -hw), (-rr, hw), (-rr, -hw)):
            px = self.o_x[idx] + u * cs - v * sn
            py = self.o_y[idx] + u * sn + v * cs
            bad |= ~self.bank.free_cell(tid, px, py)
        if bool(bad.any()):
            b = idx[bad]
            self.o_d[b] = 0.5 * self.o_d[b]
            self.o_dt[b] = 0.0
            self._opp_pose_update(b)

    def ey_line(self, idx):
        '''ego's signed lateral offset from the line at its line index (true pose)'''
        tid = self.tid[idx]
        x, y, h, _ = self._line_pose(tid, self.e_i[idx].to(F64))
        st = self.state[idx]
        return -(st[:, 0] - x) * torch.sin(h) + (st[:, 1] - y) * torch.cos(h)

    # ------------------------------------------------------------------ hybrid local planner
    def _profile(self, u):
        '''offset profile in [0, 1] vs u = position relative to the opponent along the line [m]'''
        c = self.h2h
        r1, h1, h2, r2 = c['ot_ramp_in'], c['ot_hold_before'], c['ot_hold_after'], c['ot_ramp_out']
        sm = lambda x: x * x * (3.0 - 2.0 * x)            # noqa: E731
        a = torch.clamp((u + r1 + h1) / r1, 0.0, 1.0)
        b = torch.clamp((u - h2) / r2, 0.0, 1.0)
        return sm(a) * (1.0 - sm(b))

    def _offset_at(self, idx, j):
        '''lateral offset [m] of the local path at line indices j [n, m] (0 where not overtaking)'''
        tid = self.tid[idx]
        n = self.line['n'][tid].to(F64)[:, None]
        rel = torch.remainder(j.to(F64) - self.o_p[idx, None] + n / 2.0, n) - n / 2.0
        u = rel * self.line['ds'][tid][:, None]
        ot = (self.mode[idx] == OT)[:, None]
        return torch.where(ot, self.ot_d[idx, None] * self._profile(u), torch.zeros_like(u))

    def _side_clear(self, idx, off):
        '''min wall distance [m] of the pass at lateral offset off [n] around the opponent (-1..+2 m)'''
        tid = self.tid[idx]
        ln = self.line
        ds = ln['ds'][tid]
        m = None
        for du in (-1.0, 0.0, 1.0, 2.0, 3.0, 4.0):
            x, y, h, _ = self._line_pose(tid, self.o_p[idx] + du / ds)
            px, py = x - off * torch.sin(h), y + off * torch.cos(h)
            d = self.bank.dt_lookup(tid, px, py)
            m = d if m is None else torch.minimum(m, d)
        return m

    def _plan(self, idx):
        '''state machine per env: GB (race line) / OT (offset pass on the freer side) / TRAIL (gap-holding cap)'''
        c = self.h2h
        on = self.o_on[idx]
        g = self.gap[idx]
        mode = self.mode[idx]
        mode = torch.where(on, mode, torch.full_like(mode, GB))
        lo, hi = c['ot_trigger']
        trig = torch.clamp(lo + 1.5 * (self.state[idx, 3] - self.o_v[idx]), lo, hi)
        near = on & (g > -0.5) & (g < trig)
        od = self.o_d[idx]
        w = c['ot_width']
        need = self._rect[2] + c['free_margin']
        cl_l, cl_r = self._side_clear(idx, od + w), self._side_clear(idx, od - w)
        free_l, free_r = cl_l >= need, cl_r >= need
        # passed -> race line; overtaking side blocked -> trail
        r = c['ot_hold_after'] + c['ot_ramp_out']
        ot_side_free = torch.where(self.ot_d[idx] > 0, free_l, free_r)
        mode = torch.where((mode == OT) & (g < -r), torch.full_like(mode, GB), mode)
        mode = torch.where((mode == OT) & (g > 0) & ~ot_side_free, torch.full_like(mode, TRAIL), mode)
        # (12/15) overtaking sectors + feasibility gate
        sec = c.get('ot_sectors')
        if sec is not None:
            lo_s, hi_s = float(sec[0]), float(sec[1])
            n_l = self.line['n'][self.tid[idx]].to(F64)
            frac = self.e_i[idx].to(F64) / n_l
            L_l = n_l * self.line['ds'][self.tid[idx]]
            in_sec = (frac >= lo_s) & (frac <= hi_s)
            if c.get('ot_static_anywhere'):            # (12/16, car sm.ot_static_anywhere) a static target may be evaded anywhere
                in_sec = in_sec | self.o_static[idx]
            ve = torch.clamp(self.state[idx, 3], min=0.5)
            dv = torch.clamp(ve - self.o_v[idx], min=0.2)
            car_len = self._rect[0] + self._rect[1]
            d_need = ve * (torch.clamp(g, min=0.0) + float(c.get('pass_back', 1.0)) + car_len) / dv + float(c.get('ot_brake_margin', 2.0))
            feasible = in_sec & ((hi_s - frac) * L_l >= d_need)
            mode = torch.where((mode == OT) & (g > 0) & ~in_sec, torch.full_like(mode, TRAIL), mode)   # left the sector still behind
        else:
            feasible = torch.ones_like(near)
        # new encounter (or trailing and a side opened): pass on the freer side if allowed here, else trail
        start = near & (mode != OT)
        any_free = (free_l | free_r) & feasible
        left = free_l & (~free_r | (cl_l >= cl_r))
        self.ot_d[idx] = torch.where(start & any_free, torch.where(left, od + w, od - w), self.ot_d[idx])
        mode = torch.where(start, torch.where(any_free, torch.full_like(mode, OT), torch.full_like(mode, TRAIL)), mode)
        mode = torch.where((mode == TRAIL) & ~near, torch.full_like(mode, GB), mode)
        self.mode[idx] = mode

    def _preview_mod(self, idx, tid, i, e_y, e_psi, kk, vv):
        self.pace_cap[idx] = 0.0
        if not self.h2h['planner'] or not bool(self.o_on[idx].any()):
            return e_y, e_psi, kk, vv
        self._plan(idx)
        c = self.h2h
        ln = self.line
        n = ln['n'][tid]
        ds = ln['ds'][tid]
        mode = self.mode[idx]
        ot = mode == OT
        if bool(ot.any()):
            jj = torch.remainder(i[:, None] + torch.tensor([-1, 0, 1], device=self.device)[None, :], n[:, None])
            d3 = self._offset_at(idx, jj)
            e_y = torch.where(ot, e_y - d3[:, 1], e_y)
            e_psi = torch.where(ot, e_psi - torch.atan((d3[:, 2] - d3[:, 0]) / (2.0 * ds)), e_psi)
            jk = torch.remainder(i[:, None] + ln['ck'][tid], n[:, None])
            dk = [self._offset_at(idx, torch.remainder(jk + q, n[:, None])) for q in (-1, 0, 1)]
            d2 = (dk[2] - 2.0 * dk[1] + dk[0]) / (ds * ds)[:, None]
            k2 = torch.clamp(kk / torch.clamp(1.0 - kk * dk[1], min=0.2) + d2, -3.0, 3.0)
            kk = torch.where(ot[:, None], k2, kk)
            jv = torch.remainder(i[:, None] + ln['cv'][tid], n[:, None])
            dv = [self._offset_at(idx, torch.remainder(jv + q, n[:, None])) for q in (-1, 0, 1)]
            kv = ln['k'][tid[:, None], jv]
            kv2 = kv / torch.clamp(1.0 - kv * dv[1], min=0.2) + (dv[2] - 2.0 * dv[1] + dv[0]) / (ds * ds)[:, None]
            vlim = torch.sqrt(c['plan_alat'] / torch.clamp(kv2.abs(), min=1e-3))
            vv = torch.where(ot[:, None], torch.minimum(vv, vlim), vv)
        # safe following: stop behind the opponent if it brakes hard (RSS-style longitudinal distance)
        g = self.gap[idx]
        path_d = torch.where(ot, self.ot_d[idx], torch.zeros_like(g))
        overlap = (path_d - self.o_d[idx]).abs() < c['safe_lat']
        ahead = self.o_on[idx] & (g > 0.0) & (g < c['safe_range']) & overlap
        if bool(ahead.any()):
            ae, ao = c['safe_a_ego'], c['safe_a_opp']
            vo = self.o_v[idx]
            # (12/16, GPT r147) the CAR's law (utils/h2h/state_machine.trailing_speed): EGO reaction distance, not the opponent's:
            # v t_r + v^2 / (2 a_e) <= gap - safe_gap + v_o^2 / (2 a_o)  ->  v = sqrt((a_e t_r)^2 + 2 a_e room + (a_e / a_o) v_o^2) - a_e t_r
            tr_ = c['safe_t_react']
            room = torch.clamp(g - c['safe_gap'], min=0.0)
            vsafe = torch.clamp(torch.sqrt((ae * tr_) ** 2 + 2.0 * ae * room + (ae / ao) * vo * vo) - ae * tr_, min=0.0)
            vv = torch.where(ahead[:, None], torch.minimum(vv, vsafe[:, None]), vv)
            # (12/16, 5090 23:30 fix 1) 0 means "no cap" downstream: a stopped obstacle inside safe_gap gave vsafe 0 -> no cap at all
            self.pace_cap[idx] = torch.where(ahead, torch.clamp(vsafe, min=1e-3), torch.zeros_like(vsafe))
        return e_y, e_psi, kk, vv

    # ------------------------------------------------------------------ LiDAR and contact
    def _opp_ranges(self, idx, lx, ly, yaw, chunk=2048):
        '''[n, nb] range to the opponent's box per beam (inf where missed)'''
        n = idx.numel()
        out = torch.full((n, self.NUM_BEAMS), float('inf'), dtype=F64, device=self.device)
        near = self.o_on[idx] & (torch.hypot(self.o_x[idx] - lx, self.o_y[idx] - ly) < 12.0)
        sel = torch.nonzero(near).squeeze(1)
        for a in range(0, sel.numel(), chunk):
            s = sel[a:a + chunk]
            e = idx[s]
            cy, sy = torch.cos(self.o_yaw[e]), torch.sin(self.o_yaw[e])
            rx, ry = lx[s] - self.o_x[e], ly[s] - self.o_y[e]
            px = rx * cy + ry * sy                                   # ray origin in the box frame
            py = -rx * sy + ry * cy
            ang = yaw[s, None] + self._beam_ang[None, :] - self.o_yaw[e, None]
            dx, dy = torch.cos(ang), torch.sin(ang)
            hl, hw = (self.o_bl[e] / 2.0)[:, None], (self.o_bw[e] / 2.0)[:, None]
            eps = 1e-12
            dxs = torch.where(dx.abs() < eps, torch.full_like(dx, eps), dx)
            dys = torch.where(dy.abs() < eps, torch.full_like(dy, eps), dy)
            t1, t2 = (-hl - px[:, None]) / dxs, (hl - px[:, None]) / dxs
            t3, t4 = (-hw - py[:, None]) / dys, (hw - py[:, None]) / dys
            tmin = torch.maximum(torch.minimum(t1, t2), torch.minimum(t3, t4))
            tmax = torch.minimum(torch.maximum(t1, t2), torch.maximum(t3, t4))
            hit = (tmax >= tmin) & (tmin > 0.0)
            out[s] = torch.where(hit, tmin, out[s])
        return out

    def _rect_overlap(self, ax, ay, ayaw, bx, by, byaw):
        '''separating-axis test of two footprints (same car size); also returns an approximate free distance'''
        rr, fr, hw = self._rect

        def corners(x, y, h):
            cs, sn = torch.cos(h), torch.sin(h)
            us = torch.tensor([fr, fr, -rr, -rr], dtype=F64, device=self.device)
            vs = torch.tensor([hw, -hw, -hw, hw], dtype=F64, device=self.device)
            return (x[:, None] + us[None] * cs[:, None] - vs[None] * sn[:, None],
                    y[:, None] + us[None] * sn[:, None] + vs[None] * cs[:, None])
        Ax, Ay = corners(ax, ay, ayaw)
        Bx, By = corners(bx, by, byaw)
        sep = torch.zeros_like(ax, dtype=torch.bool)
        gapmax = torch.full_like(ax, -float('inf'))
        for h in (ayaw, ayaw + math.pi / 2, byaw, byaw + math.pi / 2):
            nx, ny = torch.cos(h)[:, None], torch.sin(h)[:, None]
            pa, pb = Ax * nx + Ay * ny, Bx * nx + By * ny
            g = torch.maximum(pb.min(1).values - pa.max(1).values, pa.min(1).values - pb.max(1).values)
            sep |= g > 0
            gapmax = torch.maximum(gapmax, g)
        return ~sep, torch.clamp(gapmax, min=0.0)

    def _sim_step(self, idx, steer, speed):
        '''GpuF1Env._sim_step with the opponent in the scan, in the TTC check and in a footprint contact check'''
        prm = self._dyn_prm(idx)       # (12/16, GPT r151) same physics as GpuF1Env (rear friction circle, loadx_b, fcf_b, lowv_scale)
        P = self.P
        st, accl, sv = self.integrate(self.state[idx], steer, speed, prm, self.speed_gain[idx])
        yaw = st[:, 4]
        dt = self.dt
        lx = st[:, 0] + P['lidar_pos_offset'] * torch.cos(yaw)
        ly = st[:, 1] + P['lidar_pos_offset'] * torch.sin(yaw)
        scan = self._scan(self.tid[idx], lx, ly, yaw)
        r_opp = None
        if bool(self.o_on[idx].any()):
            r_opp = self._opp_ranges(idx, lx, ly, yaw)
            scan = torch.minimum(scan, r_opp)
            ov, fd = self._rect_overlap(st[:, 0], st[:, 1], yaw, self.o_x[idx], self.o_y[idx], self.o_yaw[idx])
            ov = ov & self.o_on[idx]
            self.free_d[idx] = torch.where(self.o_on[idx], fd, torch.full_like(fd, float('inf')))
        else:
            ov = torch.zeros(idx.numel(), dtype=torch.bool, device=self.device)
        vel = st[:, 3]
        proj = vel[:, None] * self.ttc_cos[None, :]
        ttc = (scan - self.ttc_side[None, :]) / proj
        if r_opp is not None:                          # the gym's TTC crash caused by the opponent = contact too
            tto = (r_opp - self.ttc_side[None, :]) / proj
            ov = ov | (((tto < self.TTC_THRESH) & (tto >= 0.0)).any(1) & (vel != 0.0))
        self.contact[idx] = ov
        coll = (((ttc < self.TTC_THRESH) & (ttc >= 0.0)).any(1) & (vel != 0.0)) | ov
        st[:, 3:] = torch.where(coll[:, None], torch.zeros_like(st[:, 3:]), st[:, 3:])
        self.accel[idx] = torch.where(coll, torch.zeros_like(accl), accl)
        self.sv[idx] = torch.where(coll, torch.zeros_like(sv), sv)
        self.state[idx] = st
        self.current_time[idx] = self.current_time[idx] + dt
        return scan, coll

    # ------------------------------------------------------------------ episode / step hooks
    def reset(self, idx=None, tracks=None, poses=None, start_modes=None):
        if idx is None:
            idx = torch.arange(self.N, device=self.device)
        if idx.numel():
            self.o_on[idx] = False                     # no opponent in the reset scan; spawned right after
        out = super().reset(idx, tracks=tracks, poses=poses, start_modes=start_modes)
        if idx.numel():
            self._spawn(idx)
        return out

    def step(self, action):
        self._opp_advance()
        if self.h2h.get('respawn', False):                              # (12/15) meet as many as possible
            on = self.o_on
            r = on & ((self.gap < -float(self.h2h['respawn_behind'])) | (self.gap > float(self.h2h['respawn_far'])))
            # (r105) only where the car can still stop behind a new STATIC obstacle placed at the far end of respawn_gap:
            # stopping distance v^2 / (2 safe_a_ego) + v safe_t_react + safe_gap; else defer (try again next step)
            v = self.state[:, 3].clamp(min=0.0)
            c = self.h2h
            dstop = v * v / (2.0 * float(c['safe_a_ego'])) + v * float(c['safe_t_react']) + float(c['safe_gap'])
            r = r & (dstop <= float(c['respawn_gap'][1]))
            ridx = torch.nonzero(r).squeeze(1)
            if ridx.numel() > 0:
                self._spawn(ridx, respawn=True, gmin=dstop[ridx])
                self.respawns += int(ridx.numel())
        tb = float(self.h2h.get('trail_expert_below', 0.0) or 0.0)
        if tb > 0 and self.h2h.get('trail_expert_stanley', True) and self.EXPERT_STANLEY is None:
            # same tracker as the car (agent_node trail steering): Stanley 2.0 / 0.6, curvature feedforward, 0.15 s delay compensation
            self.EXPERT_STANLEY, self.EXPERT_DELAY, self.EXPERT_INVERT = (2.0, 0.6, 1.0), 0.15, True
        if tb > 0:
            # (12/16, car agent_node h2h_trail_pp_below; 5090 F5) while TRAILING with a hard cap below tb (+0.5 blend) the expert
            # (race-line tracker, EXPERT_* settings) steers; the policy keeps the speed command (the cap still clamps it)
            pc = getattr(self, 'pace_cap', None)
            if pc is not None:
                v = self.state[:, 3]
                w = torch.clamp((tb + 0.5 - v) / 0.5, 0.0, 1.0)
                m = (self.mode == TRAIL) & (pc > 0) & (w > 0)
                if bool(m.any()):
                    ex = self.expert_action().to(action.device)
                    a = action.clone()
                    w_ = (w * m.to(w.dtype)).to(a.dtype).to(a.device)
                    a[:, 0] = w_ * ex[:, 0].to(a.dtype) + (1.0 - w_) * a[:, 0]
                    action = a
        return super().step(action)

    def _reward(self, idx, cmd, lap_done):
        rew, comps = super()._reward(idx, cmd, lap_done)
        c = self.h2h
        on = self.o_on[idx]
        self.e_i[idx] = self._ego_index(idx)
        ln = self.line
        tid = self.tid[idx]
        n = ln['n'][tid].to(F64)
        g = torch.remainder(self.o_p[idx] - self.e_i[idx].to(F64) + n / 2.0, n) - n / 2.0
        gap = g * ln['ds'][tid]
        car = self._rect[0] + self._rect[1]
        prev = self.gap[idx]
        # (12/15, debate r79) a pass = was behind (latched, any earlier step) and is now a car length ahead; the old test needed
        # gap > 0 in the previous step and < -car in this one (a car length in one step) -> passes were never counted
        beh = on & (self.behind[idx] | ((prev > 0.0) & (prev < 5.0)))
        ot = beh & ~self.passed[idx] & (gap < -car) & (gap > -5.0)
        self.behind[idx] = beh & ~ot & (gap > -car)
        self.passed[idx] = torch.where(on & (gap > car), torch.zeros_like(ot), self.passed[idx] | ot)
        self.overtake[idx] = ot
        self.gap[idx] = torch.where(on, gap, prev)
        prox = torch.where(on, torch.clamp(c['prox_dist'] - self.free_d[idx], min=0.0), torch.zeros_like(gap))
        extra = c['overtake_bonus'] * ot.to(F64) - c['prox_cost'] * prox
        comps = dict(comps)
        comps['h2h_overtake'] = ot.to(F64)
        comps['h2h_contact'] = (self.contact[idx] & on).to(F64)
        comps['h2h_gap'] = torch.where(on, gap, torch.zeros_like(gap))
        comps['h2h_free'] = torch.where(on, torch.clamp(self.free_d[idx], max=10.0), torch.zeros_like(gap))
        comps['h2h_mode'] = self.mode[idx].to(F64)
        return rew + extra, comps
