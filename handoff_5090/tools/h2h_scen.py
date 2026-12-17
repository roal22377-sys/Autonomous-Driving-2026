#!/usr/bin/env python3
'''(5090 12/16 18:25, NEWS 17:55 / 18:05 = docs/H2H_SCENARIOS_1216.md) H2H SCENARIOS as a RUN-TIME PATCH of utils/gpu_h2h.GpuH2HEnv
(claude/1215-h2h stays unchanged; the 5090 does not push there). Settings: env H2H_SCEN="k=v,k=lo:hi,..." (everything off by default):
  a5=0.4        share of STATIC spawns put into a corner window when it is 1.5-20 m ahead (race-line s, a5_win: hairpin 7.5-10.5, S 12-16.5,
                loop exit 35-38.5)                                                         -> A5 stopped car in the hairpin / S / loop exit
  a6=0.3        share of STATIC spawns that are a crashed car: pushed toward a wall (offset +-0.65, the env's wall check pulls it back until
                it fits) and rotated +-0.6 rad                                             -> A6 crashed car against a wall
  b3=0.08       [1/s] rate of hard-braking events of a moving opponent: target speed 0 at b3_a (6 m/s^2) for b3_hold (0.5-2.0) s -> B3
  b4=0.1        share of first spawns that come from BEHIND (b4_gap 1.0-2.5 m) faster (b4_scale 1.1-1.3 x plan) on a fixed side offset
                (b4_off 0.5 m) = a car passing / beside us                                 -> B4 / B5
  a3=0.15       share of episode starts at STANDSTILL behind a static obstacle (a3_gap 1.2-1.8 m ahead) with heading error +-a3_head (0.6 rad),
                lateral offset +-a3_lat (0.45 m) and a random steering angle (+-0.4 rad); footprint kept off the walls; the obstacle is
                removed after a3_hold (1-3 s) -> restart; held at v 0 while it is there (the car's race mode)  -> A3 / A4
  ws=0.02       cost per step x |steer| / lock while v < 0.3 m/s (keep the wheels straight while stopped, A4)
  yr=0.01       cost per step x |yaw rate| [rad/s] while v < 1.0 m/s (do not rotate when braking to 0, NEWS 17:55 c)
  (21:15, NEWS 21:05 B1: loop inside-wall crashes right after a standstill / stop-and-go / standing start on the car)
  hold=0.5      share of episodes with ONE race-mode hold: when the car first enters race-line s hold_s (20-28 = straight before the loop) it is held at
                v 0 for hold_len (2-20) s while the policy keeps commanding (= 'command but no motion' in the RMA history), then released
  sg=0.3        share of episodes with ONE stop-and-go stretch at sg_s: sg_len (5-20) s of alternating 0.8-2.5 s phases held at v 0 / capped at sg_cap (2.5)
  ss=0.2        share of episode starts at standstill (v 0, wherever the start put the car, incl. mid-straight before the loop)
  rp=0.3        (22:20, NEWS 22:00) share of RE-PLACEMENTS: standing start off the line, heading +-rp_head (0.52 rad = 30 deg), offset +-rp_lat (0.5 m), anywhere
  acap=3.0      (23:10, NEWS 22:50 launch) car-measured current-limited acceleration: below acap_v (4 m/s) the speed may rise at most acap m/s^2
                (car ~30 A launch: 4 m/s at ~1.2 s; the sim reached it in 0.83 s)
  cc=1          (23:40, NEWS 23:55 / Codex r187 section 8) CONNECTED-CORNER costs on l1207 (race-line s): extra time cost cc_t1 (6) per s in s 4-29 and cc_t2 (3)
                per s in s 13.5-22; small one-shot costs cc_w (0.5, ~one miss = 0.02-0.04 s) x normalised miss for: heading at s 14 outside +4.5 +-2.5 deg,
                hairpin steering zero crossing outside s 9.58 +-0.12, S2 steering zero outside s 12.35 +-0.10, S2 speed command back to 2.5 m/s later than
                0.48 s after s 13.5. No apex-speed or yaw reward. cc_win1 / cc_win2 = the two time-cost windows.
  cc_t3 / cc_win3 (01:30, Codex r188 8.5) a third time-cost window (e.g. s 4-29 next to the zone); cc_y1=(9.95, 0.05): yaw-rate zero crossing after the
                hairpin (window s 9.3-10.6) at s 9.90-10.00; cc_vex=4.0: S2 exit speed - cost cc_w x min(1, (cc_vex - v) / 1 m/s) when passing cc_vex_s (16.9)
  cc_s1w=2.0    (01:10, NEWS 01:20 / Codex r190: 2350 hit the INSIDE wall in the right-hand S1) cost per second x min(1, excess / 0.1 m) while in race-line
                s cc_s1 (11.0-13.2), at RIGHT lock (steer < -0.8 x lock), accelerating, and more than cc_s1[2] (0.12 m) INSIDE (right of) the line
  shchg=c       (01:30) cost c x |shaped - policy command| [m/s] per step below 4.5 m/s (teach braking the shaper does not change)
  sagr=p        (08:05, NEWS 07:47 r200 lap fade) WITHIN-episode pack sag: with probability p per episode a_max (a_acc) and speed_gain fall linearly by
                k ~ U(sagr_k) (0-10 %, car 16.6 -> 15.1 V) over T ~ U(sagr_t) (20-80) s of the episode, on top of the per-episode ranges; the RMA
                privileged extrinsics see the drifting a_acc
  hyblap=1      (05:45, NEWS 05:30 r198) the hybrid window counts laps (s + 100 x laps): hyblo 0 / hybhi 19 = 738 only on the FIRST lap's s 0-19 (standing start)
  hs_prog=f / hs_crash=f / cc_cwhs=f  (11:15, NEWS 11:06 818 / 819) inside race-line s [hs_lo, hs_hi) (4.0-17.3): progress reward x hs_prog, crash
                penalty x hs_crash, and the sector wall-clearance cost (cc_cw) of the windows starting below hs_hi x cc_cwhs
  hs_pace=f     (13:05, NEWS 12:52 ask 2) inside race-line s [hs_lo, hs_hi): the dense pace reward (gpu_sim pace_reward, already floored) x hs_pace
  hybmid=s / hybs2=w  (13:05, NEWS 12:52) with hyb: the BC weight inside [hybmid, hybhi) is hybs2 instead of hyb (rest of the window keeps hyb)
  hybout=1      (13:05, NEWS 13:02) swap the two BC targets: INSIDE [hyblo, hybhi) the start policy (bc_ref start = parent, weight hyb, split by hybmid/hybs2),
                OUTSIDE the teacher hybrun@hybck (e.g. 767@38M, weight hyb x hyba) = anchor the loop + straights to 767, the hairpin + S to the parent
  lbr_lo / lbr_hi  (13:05, NEWS 12:52) braking load scale per episode uniform [lbr_lo, lbr_hi] WITHOUT modefix (only the brake is randomised)
  modefix=1     (10:15, NEWS 09:57 BUG) GpuH2HEnv.__init__ overwrites the base class's string self.mode ('train') with its per-env H2H mode tensor, so
                every `self.mode == 'train'` in gpu_sim is False in --h2h runs (no s2r randomisation, no start mix / approach starts, no hpe). With
                modefix the tensor is kept as a tensor subclass that compares to STRINGS like the base mode -> randomisation + starts ON again
  hpe_force=1   (10:15) hpe fires even when the mode check fails (= hairpin starts with the old nominal physics, NEWS 09:57 run 404)
  hybself=1     (10:10, NEWS 09:46 r202 ask 2) with hyb=w: the BC target is the START policy's own action PLUS an additive wheel-angle steer profile
                (trapezoids hybadd1 / hybadd2 = a0:a1:b0:b1:rad on race-line s, converted to action units / hyblock 0.45) where the profile is non-zero,
                and the start policy (weight w x hyba) elsewhere = distil e.g. Codex's +0.025 rad S1->S2 left steer into the model
  hyb=w         (05:35, NEWS 05:22, needs --set bc_ref=start) HYBRID distillation: BC (weight w) toward results/rma_final/<hybrun>/adapt/eval<hybck>M.pt
                in race-line s [hyblo, hybhi) and toward the start policy elsewhere (weight w x hyba)
  hpe=p         (08:55, NEWS 08:41 recipe D) share of TRAINING episode starts at the HAIRPIN ENTRY: race-line s U(hpe_s) (4-7), offset d U(hpe_d)
                (-0.15..+0.10, + = left = inside of the left hairpin), heading +-hpe_h (0.12 rad), MOVING at U(hpe_v) (4.6-5.6 m/s); footprint kept off the walls
  cc_apw=w      (08:55, needs cc=1) hairpin APEX term: cost w per s x min(1, (target - d) / 0.05) in race-line s cc_ap[0:2] (8-9.5), target cc_ap[2]
                (+0.05 m inside; the car's fast laps +0.07..+0.13, slow laps -0.05..-0.14)
  cc_lkw=w      (08:55, needs cc=1) LOCK-TIME cost: w per s while |steer| >= cc_lk[2] (0.9) x lock in race-line s cc_lk[0:2] (7-17.3)
  cc_vlpw=w     (08:40, needs cc=1) loop-ENTRY speed FLOOR: cost w per s x min(1, (vref - v) / 0.3 m/s) in race-line s cc_vlp[0:2] (29-31) with vref
                cc_vlp[2] (6.50 = 755@49M, car-proven; r199 allows up to 675 + 0.10) - the mirror of the cc_lpv ceiling
  cc_cw=w       (04:40, needs cc=1) SECTOR wall clearance: cost w per s x min(1, (thr - centre wall distance) / 0.05) in cc_cwin triplets (lo, hi, thr)
  pfz=r         (04:40) stale-preview bursts: rate r per s in the first 6 s (x pfz_late after), length pfz_len s, pose jumps back pfz_back m on recovery
  cc_hpw=w      (03:30, needs cc=1) hairpin wall margin: cost w per s x min(1, (cc_hp[2] - centre wall distance) / 0.05) in race-line s cc_hp[0:2]
  cc_lpw=w      (02:15, NEWS 02:15 r194 ask 3, needs cc=1) LOOP constraint: cost w per s x [min(1, (v - vref) / 0.3 m/s) in cc_lpv windows
                (s 29-31 6.60, 31-32 5.58 = 675@50M) + min(1, (dref - d) / 0.05 m) in cc_lpd windows (s 33-34 -0.16, 34-35.5 -0.12; d + = left)]
  shanc=1       (02:00) with shbc: ANCHORED distillation (needs --set bc_ref=start): speed target = shaped on shaper-changed steps (x5 weight),
                the frozen START policy's mean elsewhere, steering anchored to the start policy (713: plain shbc drifted, 53.5 s, hairpin +15 cm)
  shbc=w        (01:55) shaper distillation: policy mean pulled toward the shaped speed on shaper-changed steps (weight w, PPO actor loss)
  shhist=0      (01:45, NEWS 01:35) with shape=1: the RMA history keeps the RAW policy action (as the car node; deployable without a node change)
  shape=2       (01:40, NEWS 01:35) CAR-PARITY: the team's exact node shaper AFTER the env's slew / brake-onset stages, RMA history = raw action
  shape=1       (01:20, NEWS 01:25 / 01:35) the car node's VESC fault-4 SHAPER on the speed command after the policy (GpuF1Env.step, so training AND
                evaluation): below 4.5 m/s wheel (= true speed here) a brake starts when cmd < wheel - 0.05 (re-armed if cmd rises 0.15); for 0.3 s cmd >=
                wheel - 0.7 and falls <= 0.3 m/s per step; then decel <= 9 / 3 (< 3 m/s) / 2 (< 1 m/s) m/s^2; any cmd above wheel + 0.1 passes at once. The
                SHAPED action enters the RMA history (train_rma_gpu patched). Counters sh_low (steps < 4.5 m/s) / sh_chg (changed by > 0.02 m/s).
  shrev=0.5     cost per DRIVE -> BRAKE reversal below 4 m/s: a command > wheel + 0.1 followed within 0.3 s by a command > 0.7 m/s below the wheel
  cc_dip=0.5    (00:20, NEWS 00:05) cost per COMMAND DIP in cc_dipwin (s 4.8-16.9): the speed command falls >= 0.5 m/s below its recent peak and rises
                >= 0.5 m/s again within 1.5 m of travel (brake-then-accelerate)
  freeze=1      (22:20, node rma_hold_freeze) held steps are NOT pushed into the RMA history (train_rma_gpu.py patched at run time)
  every env has s_rel = time since its last release (-1 = none) for 'crash in the corners after a hold' metrics
Reward scale for reference: progress 10 per m. Counters are printed as "[scen] ..." every 2000 steps.
Usage: python h2h_scen.py -u train_rma_gpu.py ...  (or any script that builds GpuH2HEnv, e.g. h2h_probe_final.py); keeper: ENV WRAP=<this> SCEN=<H2H_SCEN>'''
import math
import os
import runpy
import sys

import torch

sys.path.insert(0, os.getcwd())
from utils import gpu_h2h                       # noqa: E402
from utils.gpu_sim import F64                   # noqa: E402

E = gpu_h2h.GpuH2HEnv
S = dict(a5=0.0, a5_win=(7.5, 10.5, 12.0, 16.5, 35.0, 38.5), a6=0.0, b3=0.0, b3_a=6.0, b3_hold=(0.5, 2.0),
         b4=0.0, b4_gap=(1.0, 2.5), b4_scale=(1.1, 1.3), b4_off=0.5,
         a3=0.0, a3_gap=(1.2, 1.8), a3_hold=(1.0, 3.0), a3_head=0.6, a3_lat=0.45, ws=0.0, yr=0.0,
         hold=0.0, hold_len=(2.0, 20.0), hold_s=(20.0, 28.0), sg=0.0, sg_len=(5.0, 20.0), sg_cap=2.5, sg_s=(20.0, 28.0), ss=0.0, rp=0.0, rp_head=0.52, rp_lat=0.5, freeze=1.0, acap=0.0, acap_v=4.0,
         cc=0.0, cc_w=0.5, cc_t1=6.0, cc_t2=3.0, cc_h=(4.5, 2.5), cc_z1=(9.58, 0.12), cc_z2=(12.35, 0.10), cc_rec=0.48,
         cc_win1=(4.0, 29.0), cc_win2=(13.5, 22.0), cc_dip=0.0, cc_dipwin=(4.8, 16.9),
         cc_t3=0.0, cc_win3=(4.0, 29.0), cc_y1=(0.0, 0.05), cc_vex=0.0, cc_vex_s=16.9,
         cc_vlpw=0.0, cc_vlp=(29.0, 31.0, 6.50),
         hpe=0.0, hpe_s=(4.0, 7.0), hpe_d=(-0.15, 0.10), hpe_h=0.12, hpe_v=(4.6, 5.6), cc_apw=0.0, cc_ap=(8.0, 9.5, 0.05), cc_lkw=0.0, cc_lk=(7.0, 17.3, 0.9),
         sagr=0.0, sagr_k=(0.0, 0.10), sagr_t=(20.0, 80.0),
         cc_s1w=0.0, cc_s1=(11.0, 13.2, 0.12), shape=0.0, shrev=0.0, shchg=0.0, shhist=1.0, shbc=0.0, shanc=0.0,
         cc_lpw=0.0, cc_lpv=(29.0, 31.0, 6.60, 31.0, 32.0, 5.58), cc_lpd=(33.0, 34.0, -0.16, 34.0, 35.5, -0.12), cc_lpi=0.0, cc_hpw=0.0, cc_hp=(6.5, 10.5, 0.27),
         cc_cw=0.0, cc_cwin=(5.0, 8.0, 0.30, 8.6, 13.0, 0.30, 30.0, 41.0, 0.30), pfz=0.0, pfz_late=0.2, pfz_len=(0.2, 0.6), pfz_back=(0.15, 0.25),
         hyb=0.0, hyba=0.5, hyblo=4.8, hybhi=17.3, hybrun=738.0, hybck=49.0, hyblap=0.0,
         modefix=0.0, hpe_force=0.0, hs_prog=1.0, hs_crash=1.0, hs_lo=4.0, hs_hi=17.3, cc_cwhs=1.0, hs_pace=1.0, hybmid=0.0, hybs2=0.0, lbr_lo=0.0, lbr_hi=0.0, hybout=0.0,
         hybself=0.0, hybadd1=(0.0, 0.0, 0.0, 0.0, 0.0), hybadd2=(0.0, 0.0, 0.0, 0.0, 0.0), hyblock=0.45)
for kv in filter(None, os.environ.get('H2H_SCEN', '').split(',')):
    k, v = kv.split('=')
    assert k in S, f'h2h_scen: unknown key {k}'
    S[k] = tuple(float(q) for q in v.split(':')) if ':' in v else float(v)
CNT = dict(a5=0, a6=0, b3=0, b4=0, a3=0, hold=0, sg=0, ss=0, rp=0, hpe=0, steps=0, sh_low=0, sh_chg=0, sh_rev=0)
print(f'[scen] H2H scenarios (run-time patch): {S}', flush=True)
import atexit                                                    # noqa: E402
atexit.register(lambda: print('[scen] final ' + ' '.join(f'{k} {v}' for k, v in CNT.items()) + (f' | shaper changed {100.0 * CNT["sh_chg"] / max(CNT["sh_low"], 1):.1f} % of the steps < 4.5 m/s' if S['shape'] > 0 else ''), flush=True))

_init, _spawn, _adv, _reset, _step, _rew, _pose = E.__init__, E._spawn, E._opp_advance, E.reset, E.step, E._reward, E._opp_pose_update


def __init__(self, *a, **k):
    N, dev = None, None
    self.s_ok = False
    _init(self, *a, **k)
    N, dev = self.N, self.device
    z = lambda: torch.zeros(N, dtype=F64, device=dev)          # noqa: E731
    self.s_yoff, self.s_brk, self.s_poff, self.s_rm = z(), z(), z(), z()
    self.s_pass = torch.zeros(N, dtype=torch.bool, device=dev)
    self.s_hold, self.s_hlen, self.s_sg, self.s_sglen, self.s_ph, self.s_rel = z(), z(), z(), z(), z(), z() - 1.0
    self.s_harm = torch.zeros(N, dtype=torch.bool, device=dev); self.s_sgarm = torch.zeros(N, dtype=torch.bool, device=dev)
    self.s_stop = torch.zeros(N, dtype=torch.bool, device=dev)
    self.cc_ps, self.cc_pst, self.cc_t = z() - 1.0, z(), z() - 1.0           # (23:40) previous line s, previous steer, S2 recovery timer
    self.cc_f = torch.zeros(N, 3, dtype=torch.bool, device=dev)                # done this lap: heading@14, zero1, zero2
    self.cc_pk, self.cc_pks, self.cc_mn, self.cc_in = z(), z(), z(), torch.zeros(N, dtype=torch.bool, device=dev)   # dip: peak cmd, s at peak, dip min, in a dip
    self.s_ok = True


def _opp_pose_update(self, idx):
    _pose(self, idx)
    if getattr(self, 's_ok', False):
        self.o_yaw[idx] = self.o_yaw[idx] + self.s_yoff[idx]        # A6: a crashed car stands rotated


def _spawn_p(self, idx, respawn=False, gmin=None):
    _spawn(self, idx, respawn, gmin)
    if not getattr(self, 's_ok', False):
        return
    n, dev, ln, tid = idx.numel(), self.device, self.line, self.tid[idx]
    self.s_yoff[idx] = 0.0
    self.s_brk[idx] = 0.0
    self.s_pass[idx] = False
    self.s_rm[idx] = 0.0
    on, st = self.o_on[idx], self.o_static[idx] & self.o_on[idx]
    ds = ln['ds'][tid]
    L = ds * ln['n'][tid].to(F64)
    ei = self.e_i[idx].to(F64)
    if S['a5'] > 0 and bool(st.any()):
        w = torch.tensor(S['a5_win'], dtype=F64, device=dev).view(-1, 2)
        k = torch.randint(0, w.shape[0], (n,), device=dev)
        s_t = w[k, 0] + self._u(n) * (w[k, 1] - w[k, 0])
        g = torch.remainder(s_t - ei * ds, L)
        v = self.state[idx, 3].clamp(min=0.0)                    # never closer than the car can stop (safe caps)
        c = self.h2h
        lo = (v * v / (2.0 * float(c['safe_a_ego'])) + v * float(c['safe_t_react']) + float(c['safe_gap'])).clamp(min=1.5)
        if gmin is not None:
            lo = torch.maximum(lo, gmin)
        ok = st & (self._u(n) < S['a5']) & (g >= lo) & (g <= 20.0)
        if bool(ok.any()):
            self.o_p[idx] = torch.where(ok, ei + g / ds, self.o_p[idx])
            self.gap[idx] = torch.where(ok, g, self.gap[idx])
            CNT['a5'] += int(ok.sum())
    if S['a6'] > 0 and bool(st.any()):
        c6 = st & (self._u(n) < S['a6'])
        if bool(c6.any()):
            sg = torch.where(self._u(n) < 0.5, -torch.ones(n, dtype=F64, device=dev), torch.ones(n, dtype=F64, device=dev))
            self.o_d[idx] = torch.where(c6, 0.65 * sg, self.o_d[idx])
            self.o_dt[idx] = self.o_d[idx]
            self.s_yoff[idx] = torch.where(c6, self._u(n, -0.6, 0.6), self.s_yoff[idx])
            CNT['a6'] += int(c6.sum())
    if S['b4'] > 0 and not respawn:
        c4 = on & ~self.o_static[idx] & (self._u(n) < S['b4'])
        if bool(c4.any()):
            g = -self._u(n, *S['b4_gap'])
            self.o_p[idx] = torch.where(c4, ei + g / ds, self.o_p[idx])
            self.gap[idx] = torch.where(c4, g, self.gap[idx])
            self.o_scale[idx] = torch.where(c4, self._u(n, *S['b4_scale']), self.o_scale[idx])
            _, _, _, i0 = self._line_pose(tid, self.o_p[idx])
            self.o_v[idx] = torch.where(c4, torch.maximum(self.state[idx, 3], 0.5 * self.o_scale[idx] * ln['v'][tid, i0]), self.o_v[idx])
            off = torch.where(self._u(n) < 0.5, -torch.full((n,), S['b4_off'], dtype=F64, device=dev), torch.full((n,), S['b4_off'], dtype=F64, device=dev))
            self.s_pass[idx] = c4
            self.s_poff[idx] = torch.where(c4, off, self.s_poff[idx])
            self.o_d[idx] = torch.where(c4, off, self.o_d[idx])
            self.o_dt[idx] = self.o_d[idx]
            CNT['b4'] += int(c4.sum())
    self._opp_pose_update(idx)


def _opp_advance_p(self):
    if not getattr(self, 's_ok', False):
        return _adv(self)
    dt = self.dt
    br = None
    if S['b3'] > 0:
        mv = self.o_on & ~self.o_static & ~self.s_pass
        start = mv & (self.s_brk <= 0) & (self._u(self.N) < S['b3'] * dt)
        if bool(start.any()):
            CNT['b3'] += int(start.sum())
        self.s_brk = torch.where(start, self._u(self.N, *S['b3_hold']), self.s_brk)
        br = mv & (self.s_brk > 0)
        sc = self.o_scale.clone()
        self.o_scale = torch.where(br, torch.zeros_like(sc), sc)
    if bool(self.s_pass.any()):
        self.o_dt = torch.where(self.s_pass, self.s_poff, self.o_dt)          # B4: keep the passing side
    _adv(self)
    if br is not None:
        self.o_scale = torch.where(br, sc, self.o_scale)
        extra = max(float(S['b3_a']) - float(self.h2h['a_brake']), 0.0) * dt
        self.o_v = torch.where(br, (self.o_v - extra).clamp(min=0.0), self.o_v)
        self.s_brk = torch.where(br, self.s_brk - dt, self.s_brk)
    if bool(self.s_pass.any()):
        self.o_dt = torch.where(self.s_pass, self.s_poff, self.o_dt)
        # a passing car that is still behind us and not clear sideways yields at once (scripted car; no rear-end contacts)
        ey = torch.zeros_like(self.o_d)
        ii = torch.nonzero(self.s_pass).squeeze(1)
        ey[ii] = self.ey_line(ii)
        y_ = self.s_pass & (self.gap < 0.0) & (self.gap > -2.0) & ((self.o_d - ey).abs() < 0.5)
        self.o_v = torch.where(y_, torch.minimum(self.o_v, 0.7 * self.state[:, 3].clamp(min=0.0)), self.o_v)


def _free(self, tid, x, y, yaw, margin=0.05):
    cs, sn = torch.cos(yaw), torch.sin(yaw)
    ok = torch.ones_like(x, dtype=torch.bool)
    for u, v in zip(self.fp_u.tolist(), self.fp_v.tolist()):
        u2 = u + (margin if u > 0 else -margin if u < 0 else 0.0)
        v2 = v + (margin if v > 0 else -margin if v < 0 else 0.0)
        ok &= self.bank.free_cell(tid, x + u2 * cs - v2 * sn, y + u2 * sn + v2 * cs)
    return ok


def _arm(self, idx):
    """(21:15) per-episode hold / stop-and-go arming and standing starts"""
    n = idx.numel()
    self.s_hold[idx] = 0.0; self.s_sg[idx] = 0.0; self.s_rel[idx] = -1.0; self.s_stop[idx] = False
    self.s_harm[idx] = self._u(n) < S['hold']; self.s_hlen[idx] = self._u(n, *S['hold_len'])
    self.s_sgarm[idx] = self._u(n) < S['sg']; self.s_sglen[idx] = self._u(n, *S['sg_len'])
    if S['ss'] > 0:
        c = self._u(n) < S['ss']
        if bool(c.any()):
            j = idx[c]
            self.state[j, 3] = 0.0; self.state[j, 5] = 0.0; self.state[j, 6] = 0.0
            self.prev_speed_cmd[j] = 0.0; self.has_prev_speed[j] = False; self.prev_speed_out[j] = 0.0
            if hasattr(self, 'speed_q'):
                self.speed_q[j] = 0.0
            CNT['ss'] += int(c.sum())


def _line_s(self):
    return self.e_i.to(F64) * self.line['ds'][self.tid]


def reset_p(self, idx=None, tracks=None, poses=None, start_modes=None):
    out = _reset(self, idx, tracks=tracks, poses=poses, start_modes=start_modes)
    if S['lbr_hi'] > 0 and getattr(self, 'loadx_b', None) is not None:
        i_ = torch.arange(self.N, device=self.device) if idx is None else idx
        self.loadx_b[i_] = float(S['lbr_lo']) + (float(S['lbr_hi']) - float(S['lbr_lo'])) * torch.rand(i_.numel(), device=self.device, dtype=self.loadx_b.dtype)
        if not getattr(self, '_lbr_said', False):
            self._lbr_said = True
            print(f'[scen] lbr: braking load scale per episode uniform [{S["lbr_lo"]}, {S["lbr_hi"]}] -> mean {float(self.loadx_b.mean()):.3f} sd {float(self.loadx_b.std()):.3f}', flush=True)
    if S['modefix'] > 0 and getattr(self, 's_ok', False) and not getattr(self, '_mf_said', False):
        self._mf_said = True
        print(f"[scen] modefix: mode == 'train' -> {self.mode == 'train'} | type {type(self.mode).__name__} | mu std {float(self.mu.std()):.4f} | a_acc std {float(self.a_acc.std()):.4f} | speed_gain std {float(self.speed_gain.std()):.4f}", flush=True)
    if not getattr(self, 's_ok', False):
        return out
    if idx is None:
        idx = torch.arange(self.N, device=self.device)
    n = idx.numel()
    if n == 0:
        return out
    _arm(self, idx)
    if S['rp'] > 0:
        cr = self._u(n) < S['rp']
        if bool(cr.any()):
            _place(self, idx[cr], S['rp_head'], S['rp_lat'], obstacle=False)
    if S['a3'] <= 0:
        return out
    c3 = self._u(n) < S['a3']
    if not bool(c3.any()):
        return out
    _place(self, idx[c3], S['a3_head'], S['a3_lat'], obstacle=True)
    return out


def _place(self, j, head, lat, obstacle):
    m, dev, tid = j.numel(), self.device, self.tid[j]
    st = self.state[j].clone()
    dh, dl = self._u(m, -head, head), self._u(m, -lat, lat)
    sa = self._u(m, -0.4, 0.4)
    for it in range(5):
        if it == 4:
            dh, dl = torch.where(ok, dh, torch.zeros_like(dh)), torch.where(ok, dl, torch.zeros_like(dl))
        x = st[:, 0] - dl * torch.sin(st[:, 4])
        y = st[:, 1] + dl * torch.cos(st[:, 4])
        ok = _free(self, tid, x, y, st[:, 4] + dh)
        if bool(ok.all()) or it == 4:
            break
        dh, dl = torch.where(ok, dh, 0.5 * dh), torch.where(ok, dl, 0.5 * dl)
    st[:, 0], st[:, 1], st[:, 4] = x, y, st[:, 4] + dh
    st[:, 2], st[:, 3], st[:, 5], st[:, 6] = sa, 0.0, 0.0, 0.0
    self.state[j] = st
    self.prev_speed_cmd[j] = 0.0
    self.has_prev_speed[j] = False
    self.prev_speed_out[j] = 0.0
    self.prev_steer_out[j] = sa
    if hasattr(self, 'speed_q'):
        self.speed_q[j] = 0.0
        self.steer_q[j] = sa[:, None].to(self.steer_q.dtype)
    ns = (0.0 - (self.max_speed + self.min_speed) / 2.0) / ((self.max_speed - self.min_speed) / 2.0)
    if torch.is_tensor(ns) and ns.numel() == self.N:
        ns = ns[j]
    ns = torch.as_tensor(ns, dtype=F64, device=dev).expand(m)
    if getattr(self, 'H_hist', 0) > 0:
        self.hist[j, :, 1] = ns.to(self.hist.dtype)[:, None]
    self.last_action[j, 1] = ns.to(self.last_action.dtype)
    if not obstacle:
        CNT['rp'] += m
        return
    # the obstacle right ahead (static, on the car's side of the line), removed after a3_hold
    ln = self.line
    self.e_i[j] = self._ego_index(j, full=True)
    g = self._u(m, *S['a3_gap'])
    self.o_on[j] = True
    self.o_static[j] = True
    self.o_scale[j] = 0.0
    self.o_v[j] = 0.0
    self.o_p[j] = self.e_i[j].to(F64) + g / ln['ds'][tid]
    self.o_d[j] = dl.clamp(-0.3, 0.3)
    self.o_dt[j] = self.o_d[j]
    self.s_yoff[j] = 0.0
    self.s_pass[j] = False
    self.s_brk[j] = 0.0
    self.gap[j] = g
    self.s_rm[j] = self._u(m, *S['a3_hold'])
    self._opp_pose_update(j)
    CNT['a3'] += m


def step_p(self, action):
    hold = None; cap = None
    if getattr(self, 's_ok', False):
        t = self.s_rm > 0
        hold = t.clone() if bool(t.any()) else None    # A3: the car's race mode holds it (v_cap 0) while the obstacle is there
        if S['hold'] > 0 or S['sg'] > 0:              # (21:15) B1 holds / stop-and-go at race-line s windows
            dt = self.dt; ls = _line_s(self)
            th = self.s_harm & (ls >= S['hold_s'][0]) & (ls < S['hold_s'][1])
            if bool(th.any()):
                self.s_hold = torch.where(th, self.s_hlen, self.s_hold); self.s_harm = self.s_harm & ~th; CNT['hold'] += int(th.sum())
            tg = self.s_sgarm & (ls >= S['sg_s'][0]) & (ls < S['sg_s'][1])
            if bool(tg.any()):
                self.s_sg = torch.where(tg, self.s_sglen, self.s_sg); self.s_sgarm = self.s_sgarm & ~tg; CNT['sg'] += int(tg.sum())
                self.s_ph = torch.where(tg, torch.zeros_like(self.s_ph), self.s_ph); self.s_stop = self.s_stop | tg
            hh = self.s_hold > 0
            ph_end = (self.s_sg > 0) & (self.s_ph <= 0)
            self.s_stop = torch.where(ph_end, ~self.s_stop, self.s_stop)
            self.s_ph = torch.where(ph_end, self._u(self.N, 0.8, 2.5), self.s_ph - dt)
            sgo = self.s_sg > 0
            rel = ((self.s_hold > 0) & (self.s_hold - dt <= 0)) | ((self.s_sg > 0) & (self.s_sg - dt <= 0))
            self.s_hold = (self.s_hold - dt).clamp(min=0.0); self.s_sg = (self.s_sg - dt).clamp(min=0.0)
            self.s_rel = torch.where(rel, torch.zeros_like(self.s_rel), torch.where(self.s_rel >= 0, self.s_rel + dt, self.s_rel))
            hs = hh | (sgo & self.s_stop)
            hold = hs if hold is None else (hold | hs)
            cap = sgo & ~self.s_stop
        if bool(t.any()):
            self.s_rm = torch.where(t, self.s_rm - self.dt, self.s_rm)
            gone = t & (self.s_rm <= 0)
            if bool(gone.any()):
                self.o_on = self.o_on & ~gone                  # A3: the obstacle is taken away -> restart from standstill
        CNT['steps'] += 1
        if CNT['steps'] % 2000 == 0:
            print('[scen] ' + ' '.join(f'{k} {v}' for k, v in CNT.items()), flush=True)
    self.s_freeze = hold if (hold is not None and S['freeze'] > 0) else None
    v_prev = self.state[:, 3].clone() if S['acap'] > 0 else None
    out = _step(self, action)
    if v_prev is not None:                              # (23:10) low-speed acceleration cap (car current limit)
        lim = v_prev + float(S['acap']) * self.dt
        low = (v_prev < float(S['acap_v'])) & (self.state[:, 3] > lim) & (self.elapsed > self.dt * 1.5)
        self.state[:, 3] = torch.where(low, lim, self.state[:, 3])
    if hold is not None:                                # the sim's speed floor would creep into the obstacle; the car stands still
        self.state[:, 3] = torch.where(hold, torch.zeros_like(self.state[:, 3]), self.state[:, 3])
        self.state[:, 5] = torch.where(hold, torch.zeros_like(self.state[:, 5]), self.state[:, 5])
        if hasattr(self, 'stuck_t'):                    # (21:35) a held car is not 'stuck' (stuck_time 3 s would end the episode as a crash)
            self.stuck_t = torch.where(hold, self.elapsed.to(self.stuck_t.dtype), self.stuck_t)
    if cap is not None and bool(cap.any()):             # stop-and-go 'go' phase: capped like the H2H cap
        self.state[:, 3] = torch.where(cap, self.state[:, 3].clamp(max=float(S['sg_cap'])), self.state[:, 3])
    return out


def _cc_cost(self, idx):
    '''(23:40) connected-corner costs (Codex r187 section 8), per step for envs idx'''
    dt, dev = self.dt, self.device
    tid = self.tid[idx]; ln = self.line
    ei = self.e_i[idx]; ds = ln['ds'][tid]; ls = ei.to(F64) * ds
    ps = self.cc_ps[idx]
    newlap = (ps >= 0) & (ls < ps - 10.0)
    first = ps < 0
    f = self.cc_f[idx].clone(); f[newlap | first] = False
    t = torch.where(newlap | first, torch.full_like(ls, -1.0), self.cc_t[idx])
    ps = torch.where(newlap | first, ls, ps)
    w = float(S['cc_w'])
    c = torch.zeros_like(ls)
    a1, b1 = S['cc_win1']; a2, b2 = S['cc_win2']
    c = c + float(S['cc_t1']) * dt * ((ls >= a1) & (ls < b1)).to(F64) + float(S['cc_t2']) * dt * ((ls >= a2) & (ls < b2)).to(F64)
    if S['cc_t3'] > 0:
        a3_, b3_ = S['cc_win3']; c = c + float(S['cc_t3']) * dt * ((ls >= a3_) & (ls < b3_)).to(F64)
    if S['cc_y1'][0] > 0:                    # (01:30) yaw-rate zero after the hairpin
        yr_ = self.state[idx, 5]; pyr = getattr(self, 'cc_pyr', None)
        if pyr is None:
            self.cc_pyr = torch.zeros(self.N, dtype=F64, device=dev); self.cc_fy = torch.zeros(self.N, dtype=torch.bool, device=dev); pyr = self.cc_pyr
        fy = self.cc_fy[idx] & ~(newlap | first); pyr_i = pyr[idx]
        tgt, tol = S['cc_y1']
        hit = (torch.sign(yr_) != torch.sign(pyr_i)) & (pyr_i != 0) & (ls >= 9.3) & (ls < 10.6) & ~fy
        late = (ps < 10.6) & (ls >= 10.6) & ~fy & ~hit
        c = c + torch.where(hit, w * (((ls - tgt).abs() - tol).clamp(min=0.0) / 0.3).clamp(max=1.0), torch.zeros_like(c)) + torch.where(late, torch.full_like(c, w), torch.zeros_like(c))
        self.cc_fy[idx] = fy | hit | late; self.cc_pyr[idx] = yr_
    if S['cc_vex'] > 0:                      # (01:30) S2 exit speed
        xv = (ps < S['cc_vex_s']) & (ls >= S['cc_vex_s'])
        c = c + torch.where(xv, w * ((float(S['cc_vex']) - self.state[idx, 3]).clamp(min=0.0) / 1.0).clamp(max=1.0), torch.zeros_like(c))
    if S['cc_vlpw'] > 0:                     # (08:40) loop-entry speed floor (the 767 line enters the loop 0.2 m/s slower than 755)
        lo_, hi_, vr_ = S['cc_vlp']
        mv_ = (ls >= lo_) & (ls < hi_)
        c = c + float(S['cc_vlpw']) * dt * torch.where(mv_, ((float(vr_) - self.state[idx, 3]) / 0.3).clamp(min=0.0, max=1.0), torch.zeros_like(c))
    if S['cc_apw'] > 0:                      # (08:55, NEWS 08:41 recipe D) hairpin apex toward the inside (left, d +)
        lo_, hi_, tg_ = S['cc_ap']
        ma_ = (ls >= lo_) & (ls < hi_)
        if bool(ma_.any()):
            eya_ = self.ey_line(idx)
            c = c + float(S['cc_apw']) * dt * torch.where(ma_, ((float(tg_) - eya_) / 0.05).clamp(min=0.0, max=1.0), torch.zeros_like(c))
    if S['cc_lkw'] > 0:                      # (08:55) time at >= 90 % steering lock in s 7-17.3
        lo_, hi_, fr_ = S['cc_lk']
        mk_ = (ls >= lo_) & (ls < hi_)
        if bool(mk_.any()):
            stk_ = self.state[idx, 2]
            ll_ = self.steer_left_max[idx] if torch.is_tensor(self.steer_left_max) and self.steer_left_max.numel() == self.N else torch.full_like(stk_, 0.43)
            lr_ = self.steer_right_max[idx] if torch.is_tensor(self.steer_right_max) and self.steer_right_max.numel() == self.N else torch.full_like(stk_, 0.43)
            atl_ = (stk_ >= float(fr_) * ll_) | (stk_ <= -float(fr_) * lr_)
            c = c + float(S['cc_lkw']) * dt * (mk_ & atl_).to(F64)
    if S['cc_s1w'] > 0:                      # (01:10) inward (right) drift while accelerating at right lock in S1
        pv = getattr(self, 'cc_pv', None)
        if pv is None:
            self.cc_pv = torch.zeros(self.N, dtype=F64, device=dev); pv = self.cc_pv
        v_ = self.state[idx, 3]; st_ = self.state[idx, 2]
        lockr = self.steer_right_max[idx] if torch.is_tensor(self.steer_right_max) and self.steer_right_max.numel() == self.N else torch.full_like(v_, 0.43)
        ey_ = self.ey_line(idx)
        a1_, b1_, thr_ = S['cc_s1']
        cond = (ls >= a1_) & (ls < b1_) & (st_ < -0.8 * lockr) & (v_ > pv[idx]) & (ey_ < -thr_)
        c = c + float(S['cc_s1w']) * dt * torch.where(cond, ((-ey_ - thr_) / 0.1).clamp(max=1.0), torch.zeros_like(c))
        self.cc_pv[idx] = v_
    if S['cc_lpw'] > 0:                      # (02:15, NEWS 02:15 r194 ask 3) LOOP CONSTRAINT vs 675@50M (REAL_p50 loop table)
        v_ = self.state[idx, 3]; ey_ = self.ey_line(idx)
        ex_ = torch.zeros_like(c); lv_, ld_ = S['cc_lpv'], S['cc_lpd']
        for k_ in range(0, len(lv_), 3):         # entry speed not above 675's (s 29-31 6.60, s 31-32 5.58 m/s)
            m_ = (ls >= lv_[k_]) & (ls < lv_[k_ + 1])
            ex_ = ex_ + torch.where(m_, ((v_ - lv_[k_ + 2]) / 0.3).clamp(min=0.0, max=1.0), torch.zeros_like(c))
        for k_ in range(0, len(ld_), 3):         # not wider (more negative = outside of the left loop) than 675 (s 33-34 -0.16, s 34-35.5 -0.12 m)
            m_ = (ls >= ld_[k_]) & (ls < ld_[k_ + 1])
            ex_ = ex_ + torch.where(m_, ((ld_[k_ + 2] - ey_) / 0.05).clamp(min=0.0, max=1.0), torch.zeros_like(c))
            if S['cc_lpi'] > 0:                  # (02:48) INSIDE bound: not more than cc_lpi inside 675's offset (724@49M hit the loop at s 31.5 / 40.9)
                ex_ = ex_ + torch.where(m_, ((ey_ - ld_[k_ + 2] - float(S['cc_lpi'])) / 0.05).clamp(min=0.0, max=1.0), torch.zeros_like(c))
        c = c + float(S['cc_lpw']) * dt * ex_
    if S['cc_hpw'] > 0:                      # (03:30) HAIRPIN wall margin: car centre closer than cc_hp[2] to a wall in race-line s cc_hp[0]-cc_hp[1]
        a_h, b_h, thr_h = S['cc_hp']             # (centre 0.27 m ~ body 0.10-0.12 m; the 726 / 730 lineage runs a 6 cm body p10 there)
        m_h = (ls >= a_h) & (ls < b_h)
        if bool(m_h.any()):
            dw_ = self.bank.dt_lookup(tid, self.state[idx, 0], self.state[idx, 1]).to(F64)
            c = c + float(S['cc_hpw']) * dt * torch.where(m_h, ((thr_h - dw_) / 0.05).clamp(min=0.0, max=1.0), torch.zeros_like(c))
    if S['cc_cw'] > 0:                       # (04:40, NEWS 04:30 / 04:35) SECTOR wall clearance: car centre closer than thr to a wall inside the windows
        cw_ = S['cc_cwin']                       # (triplets lo, hi, thr in race-line s; hairpin entry / hairpin exit + S1 / loop - NOT the straight or the last corner)
        mw_ = torch.zeros_like(c, dtype=torch.bool); th_ = torch.zeros_like(c); wsc_ = torch.ones_like(c)
        for k_ in range(0, len(cw_), 3):
            m_ = (ls >= cw_[k_]) & (ls < cw_[k_ + 1])
            mw_ = mw_ | m_; th_ = torch.where(m_, torch.full_like(th_, float(cw_[k_ + 2])), th_)
            if S['cc_cwhs'] != 1.0 and float(cw_[k_]) < float(S['hs_hi']):
                wsc_ = torch.where(m_, torch.full_like(c, float(S['cc_cwhs'])), wsc_)
        if bool(mw_.any()):
            dw_ = self.bank.dt_lookup(tid, self.state[idx, 0], self.state[idx, 1]).to(F64)
            c = c + float(S['cc_cw']) * dt * wsc_ * torch.where(mw_, ((th_ - dw_) / 0.05).clamp(min=0.0, max=1.0), torch.zeros_like(c))
    if S['cc_dip'] > 0:                      # (00:20) brake-then-accelerate within 1.5 m in the zone
        vc = self.prev_speed_cmd[idx]; pk, pks, mn, din = self.cc_pk[idx], self.cc_pks[idx], self.cc_mn[idx], self.cc_in[idx]
        zone = (ls >= S['cc_dipwin'][0]) & (ls < S['cc_dipwin'][1])
        up = ~din & (vc >= pk)
        pk = torch.where(up | newlap | first, vc, pk); pks = torch.where(up | newlap | first, ls, pks)
        start_d = ~din & (vc < pk - 0.5)
        din = din | start_d; mn = torch.where(start_d, vc, torch.where(din, torch.minimum(mn, vc), mn))
        end_d = din & (vc > mn + 0.5)
        dip = end_d & zone & ((ls - pks) < 1.5) & ((ls - pks) >= 0)
        c = c + float(S['cc_dip']) * dip.to(F64)
        din = din & ~end_d; pk = torch.where(end_d, vc, pk); pks = torch.where(end_d, ls, pks)
        self.cc_pk[idx], self.cc_pks[idx], self.cc_mn[idx], self.cc_in[idx] = pk, pks, mn, din
    # heading at s 14 (yaw relative to the line tangent, + = left)
    x14 = (ps < 14.0) & (ls >= 14.0) & ~f[:, 0]
    if bool(x14.any()):
        n = ln['n'][tid]; i1 = torch.remainder(ei + 1, n)
        p0, p1 = ln['xy'][tid, ei], ln['xy'][tid, i1]
        hl = torch.atan2(p1[:, 1] - p0[:, 1], p1[:, 0] - p0[:, 0])
        err = torch.rad2deg(torch.remainder(self.state[idx, 4] - hl + math.pi, 2 * math.pi) - math.pi)
        miss = ((err - S['cc_h'][0]).abs() - S['cc_h'][1]).clamp(min=0.0) / S['cc_h'][1]
        c = c + torch.where(x14, w * miss.clamp(max=1.0), torch.zeros_like(c)); f[:, 0] |= x14
    # steering zero crossings (hairpin exit, S2)
    st = self.state[idx, 2]; pst = self.cc_pst[idx]
    zc = (torch.sign(st) != torch.sign(pst)) & (pst != 0)
    for k, (tgt, tol), lo, hi in ((1, S['cc_z1'], 8.8, 10.4), (2, S['cc_z2'], 11.6, 13.0)):
        hit = zc & (ls >= lo) & (ls < hi) & ~f[:, k]
        late = (ps < hi) & (ls >= hi) & ~f[:, k] & ~hit
        miss = ((ls - tgt).abs() - tol).clamp(min=0.0) / 0.3
        c = c + torch.where(hit, w * miss.clamp(max=1.0), torch.zeros_like(c)) + torch.where(late, torch.full_like(c, w), torch.zeros_like(c))
        f[:, k] |= hit | late
    # S2 command recovery to 2.5 m/s after s 13.5
    start = (ps < 13.5) & (ls >= 13.5)
    t = torch.where(start, torch.zeros_like(t), torch.where(t >= 0, t + dt, t))
    rec = (t >= 0) & (self.prev_speed_cmd[idx] >= 2.5)
    give = (t >= 0) & ~rec & (ls >= 16.0)
    c = c + torch.where(rec, w * ((t - S['cc_rec']).clamp(min=0.0) / 0.3).clamp(max=1.0), torch.zeros_like(c)) + torch.where(give, torch.full_like(c, w), torch.zeros_like(c))
    t = torch.where(rec | give, torch.full_like(t, -1.0), t)
    self.cc_ps[idx] = ls; self.cc_pst[idx] = st; self.cc_t[idx] = t; self.cc_f[idx] = f
    return c


def _reward_p(self, idx, cmd, lap_done):
    rew, comps = _rew(self, idx, cmd, lap_done)
    if S['cc'] > 0 and getattr(self, 's_ok', False):
        rew = rew - _cc_cost(self, idx)
    if S['ws'] > 0 or S['yr'] > 0:
        v = self.state[idx, 3].abs()
        if S['ws'] > 0:
            lock = torch.where(self.state[idx, 2] > 0, self.steer_left_max[idx], self.steer_right_max[idx]).clamp(min=0.1)
            rew = rew - S['ws'] * (self.state[idx, 2].abs() / lock).clamp(max=1.0) * (v < 0.3).to(F64)
        if S['yr'] > 0:
            rew = rew - S['yr'] * self.state[idx, 5].abs() * (v < 1.0).to(F64)
    return rew, comps


from utils.gpu_sim import GpuF1Env as _F                       # noqa: E402
_fstep, _frew = _F.step, _F._reward
if S['shape'] >= 2:
    # (01:40, NEWS 01:35 lab fidelity notes) CAR-PARITY shaper: the team's exact port of the node vescShape (tools/vesc_shaper_gpu.py) placed where
    # the node has it = AFTER the env's own slew_low / brake onset / push stages (GpuF1Env.step patched at run time), wheel speed = state v;
    # the RMA history keeps the RAW policy action (as the node today); costs: shchg x lift [m/s] per step, shrev per drive->brake reversal step
    import inspect, textwrap                                     # noqa: E401,E402
    from utils import gpu_sim as _gs                             # noqa: E402
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from vesc_shaper_gpu import VescShaper                       # noqa: E402

    def _vesc_hook(self, speed, hold):
        if getattr(self, 'vsh', None) is None:
            self.vsh = VescShaper(self.N, self.device)
            self.vsh_el = torch.zeros(self.N, dtype=F64, device=self.device) - 1.0
            self.vsh_drv = torch.zeros(self.N, dtype=F64, device=self.device) + 9.0
        el = self.elapsed.to(F64)
        vw = self.state[:, 3].to(F64)
        new = el <= self.vsh_el
        if bool(new.any()):
            ii = torch.nonzero(new).squeeze(1)
            self.vsh.reset(ii)
            mv = ii[vw[ii] > 0.15]
            if mv.numel() > 0:
                self.vsh.start_moving(mv, vw[mv])
        self.vsh_el = el.clone()
        req = speed.to(F64)
        out = self.vsh(req, vw, el, hold)
        low = (vw >= 0.15) & (vw < 4.5) & ~hold
        drv = torch.where((req > vw + 0.1) & (vw < 4.0), torch.zeros_like(vw), self.vsh_drv + self.dt)
        self.sh_rev = ((drv < 0.3) & (req < vw - 0.7) & (vw < 4.0)).to(F64)
        self.vsh_drv = drv
        self.sh_diff = self.vsh.dv.clone()
        CNT['sh_low'] += int(low.sum()); CNT['sh_chg'] += int((low & (self.vsh.dv > 0.02)).sum()); CNT['sh_rev'] += int(self.sh_rev.sum())
        return out.to(speed.dtype)

    _src = textwrap.dedent(inspect.getsource(_F.step))
    _a = "    new_rate = torch.where(self.has_prev_speed, (speed - self.prev_speed_cmd) / self.dt, torch.zeros_like(speed))\n"
    assert _src.count(_a) == 1, 'h2h_scen shape=2: GpuF1Env.step changed'
    _src = _src.replace(_a, "    speed = _VESC_HOOK(self, speed, hold)\n" + _a)
    _gs._VESC_HOOK = _vesc_hook
    exec(compile(_src, _gs.__file__, 'exec'), _gs.__dict__)
    _fstep = _gs.__dict__['step']
    print('[scen] shape=2: car-parity VESC shaper after the env command stages (tools/vesc_shaper_gpu.py), RMA history = raw policy action', flush=True)


def _shape(self, action):
    """(01:20) node VESC shaper on the speed command; returns the shaped action, keeps self.s_act_hist for the RMA history"""
    N, dev, dt = self.N, self.device, self.dt
    if getattr(self, 'sh_on', None) is None:
        z = lambda: torch.zeros(N, dtype=F64, device=dev)          # noqa: E731
        self.sh_on = torch.zeros(N, dtype=torch.bool, device=dev); self.sh_t, self.sh_prev, self.sh_drv = z(), z(), z() + 9.0
        self.sh_rev = z()
    mid = (float(self.max_speed) + float(self.min_speed)) / 2.0; half = (float(self.max_speed) - float(self.min_speed)) / 2.0
    a = action.clone(); a1 = a[:, 1].clamp(-1.0, 1.0).to(F64)
    cmd = mid + half * a1
    w = self.state[:, 3].to(F64)
    new = ~(self.elapsed > 0)
    self.sh_on = self.sh_on & ~new; self.sh_prev = torch.where(new, w, self.sh_prev)
    low = w < 4.5
    rearm = self.sh_on & (cmd > self.sh_prev + 0.15)
    on = self.sh_on & ~rearm & low
    start = low & ~on & (cmd < w - 0.05)
    on = on | start
    t = torch.where(start, torch.zeros_like(w), self.sh_t + dt)
    sh = cmd.clone()
    first = on & (t < 0.3)
    sh = torch.where(first, torch.maximum(sh, torch.maximum(w - 0.7, self.sh_prev - 0.3)), sh)
    rate = torch.where(w >= 3.0, torch.full_like(w, 9.0), torch.where(w >= 1.0, torch.full_like(w, 3.0), torch.full_like(w, 2.0)))
    later = on & (t >= 0.3)
    sh = torch.where(later, torch.maximum(sh, self.sh_prev - rate * dt), sh)
    up = cmd > w + 0.1
    sh = torch.where(up, cmd, sh); on = on & ~up
    sh = torch.where(low, sh, cmd); on = on & low
    # drive -> brake reversal below 4 m/s (cost added in _reward)
    drv = torch.where(up & (w < 4.0), torch.zeros_like(w), self.sh_drv + dt)
    self.sh_rev = ((drv < 0.3) & (cmd < w - 0.7) & (w < 4.0)).to(F64)
    self.sh_drv = drv
    CNT['sh_low'] += int(low.sum()); CNT['sh_chg'] += int((low & ((sh - cmd).abs() > 0.02)).sum()); CNT['sh_rev'] += int(self.sh_rev.sum())
    self.sh_on, self.sh_t, self.sh_prev = on, t, sh
    self.sh_diff = torch.where(low, (sh - cmd).abs(), torch.zeros_like(sh))     # (01:30) shchg cost: how much the shaper changed the command [m/s]
    a[:, 1] = ((sh - mid) / half).clamp(-1.0, 1.0).to(a.dtype)
    self.s_act_hist = a.clamp(-1.0, 1.0)
    return a


def _sag(self):
    # (08:05) within-episode pack sag: a fresh episode (elapsed 0, just reset) captures its sampled a_acc / speed_gain as the base
    if getattr(self, 'sag_k', None) is None:
        self.sag_k = torch.zeros(self.N, dtype=F64, device=self.device)
        self.sag_T = torch.full((self.N,), 50.0, dtype=F64, device=self.device)
        self.sag_a0 = self.a_acc.clone(); self.sag_g0 = self.speed_gain.clone(); self.sag_cnt = 0
    fresh = self.elapsed <= 0.5 * self.dt
    if bool(fresh.any()):
        j = torch.nonzero(fresh).flatten(); m = j.numel()
        self.sag_a0[j] = self.a_acc[j]; self.sag_g0[j] = self.speed_gain[j]
        on = self._u(m) < float(S['sagr'])
        self.sag_k[j] = torch.where(on, self._u(m, float(S['sagr_k'][0]), float(S['sagr_k'][1])).to(F64), torch.zeros(m, dtype=F64, device=self.device))
        self.sag_T[j] = self._u(m, float(S['sagr_t'][0]), float(S['sagr_t'][1])).to(F64)
        self.sag_cnt += int(on.sum())
    f = 1.0 - self.sag_k * (self.elapsed.to(F64) / self.sag_T).clamp(0.0, 1.0)
    self.a_acc.copy_((self.sag_a0.to(F64) * f).to(self.a_acc.dtype))
    self.speed_gain.copy_((self.sag_g0.to(F64) * f).to(self.speed_gain.dtype))


def _fstep_p(self, action):
    if S['sagr'] > 0:
        _sag(self)
    if 0 < S['shape'] < 2:
        action = _shape(self, action)
    return _fstep(self, action)


def _frew_p(self, idx, cmd, lap_done):
    rew, comps = _frew(self, idx, cmd, lap_done)
    if (S['hs_prog'] != 1.0 or S['hs_crash'] != 1.0 or S['hs_pace'] != 1.0) and getattr(self, 's_ok', False) and isinstance(comps, dict):
        ls_ = _line_s(self)[idx]
        w_ = ((ls_ >= float(S['hs_lo'])) & (ls_ < float(S['hs_hi']))).to(rew.dtype)
        if S['hs_prog'] != 1.0 and 'forward_reward' in comps:
            rew = rew + (float(S['hs_prog']) - 1.0) * comps['forward_reward'].to(rew.dtype) * w_
        if S['hs_pace'] != 1.0 and 'pace_reward' in comps:
            rew = rew + (float(S['hs_pace']) - 1.0) * comps['pace_reward'].to(rew.dtype) * w_
        if S['hs_crash'] != 1.0 and 'collision_cost' in comps:
            rew = rew + (1.0 - float(S['hs_crash'])) * comps['collision_cost'].to(rew.dtype) * w_
    if S['shrev'] > 0 and getattr(self, 'sh_rev', None) is not None:
        rew = rew - float(S['shrev']) * self.sh_rev[idx]
    if S['shchg'] > 0 and getattr(self, 'sh_diff', None) is not None:
        rew = rew - float(S['shchg']) * self.sh_diff[idx]
    return rew, comps


_F.step, _F._reward = _fstep_p, _frew_p

# (04:40, NEWS 04:28 r196) STALE PREVIEW bursts: the preview features freeze for pfz_len s (rate pfz per s in the first 6 s of an episode, pfz x pfz_late
# later), and on recovery the localised pose jumps BACK pfz_back m along the heading for 0.3 s (the car: PF age 0.2-0.6 s, pose back 0.15-0.25 m).
_pfo = _F._preview_features


def _pf_p(self, idx):
    f = _pfo(self, idx)
    if S['pfz'] <= 0:
        return f
    if getattr(self, 'pfz_left', None) is None:
        self.pfz_left = torch.zeros(self.N, dtype=F64, device=self.device)
        self.pfz_cache = torch.zeros(self.N, f.shape[1], dtype=f.dtype, device=f.device)
        self.pfz_cnt = 0
    n = idx.numel(); el = self.elapsed[idx].to(F64)
    rate = torch.where(el < 6.0, torch.full_like(el, float(S['pfz'])), torch.full_like(el, float(S['pfz']) * float(S['pfz_late'])))
    left = self.pfz_left[idx]
    new_ep = el <= self.dt * 1.5
    left = torch.where(new_ep, torch.zeros_like(left), left)
    start = (left <= 0) & (self._u(n) < rate * self.dt) & ~new_ep
    lo_, hi_ = S['pfz_len']
    nl = torch.where(start, self._u(n, float(lo_), float(hi_)), left - self.dt)
    ended = (left > 0) & (nl <= 0)
    frozen = nl > 0
    out = torch.where(frozen[:, None] & ~start[:, None], self.pfz_cache[idx], f)
    self.pfz_cache[idx] = torch.where(frozen[:, None] & ~start[:, None], self.pfz_cache[idx], f)
    self.pfz_left[idx] = nl
    self.pfz_cnt += int(start.sum())
    if bool(ended.any()) and hasattr(self, 'loc_jump'):
        j = idx[ended]; m = j.numel()
        b = self._u(m, float(S['pfz_back'][0]), float(S['pfz_back'][1]))
        yaw = self.state[j, 4]
        self.loc_jump[j] = torch.stack([-b * torch.cos(yaw), -b * torch.sin(yaw)], 1).to(self.loc_jump.dtype)
        self.jump_left[j] = 0.3
    return out


_F._preview_features = _pf_p

# (08:55, NEWS 08:41 recipe D) HAIRPIN-ENTRY starts: a share hpe of the training starts is moved to race-line s 4-7, off the line, moving 4.6-5.6 m/s
_spo = _F._start_pose


def _start_pose_p(self, tid, modes=None):
    pose = _spo(self, tid, modes)
    if S['hpe'] <= 0 or (self.mode != 'train' and S['hpe_force'] <= 0) or not getattr(self, 's_ok', False) or getattr(self, 'line', None) is None:
        return pose
    n = tid.numel()
    sel = self._u(n) < float(S['hpe'])
    if not bool(sel.any()):
        return pose
    j = torch.nonzero(sel).flatten(); t = tid[j]; m = j.numel()
    p = self._u(m, float(S['hpe_s'][0]), float(S['hpe_s'][1])).to(F64) / self.line['ds'][t]
    x, y, h, _ = self._line_pose(t, p)
    d = self._u(m, float(S['hpe_d'][0]), float(S['hpe_d'][1])).to(F64)
    yaw = h + self._u(m, -float(S['hpe_h']), float(S['hpe_h'])).to(F64)
    x2, y2 = x - d * torch.sin(h), y + d * torch.cos(h)
    ok = _free(self, t, x2, y2, yaw)
    if not bool(ok.any()):
        return pose
    jj = j[ok]; k = int(ok.sum())
    pose = pose.clone()
    pose[jj, 0], pose[jj, 1], pose[jj, 2] = x2[ok].to(pose.dtype), y2[ok].to(pose.dtype), yaw[ok].to(pose.dtype)
    self._start_v[jj] = self._u(k, float(S['hpe_v'][0]), float(S['hpe_v'][1])).to(self._start_v.dtype)
    self._start_delta[jj] = 0.0
    CNT['hpe'] += k
    return pose


E._start_pose = _start_pose_p

# (10:15, NEWS 09:57 BUG) modefix: keep GpuH2HEnv's mode TENSOR, but make it compare to strings like the base class's mode string
class _ModeT(torch.Tensor):
    _ms = 'train'

    def __eq__(self, o):
        if isinstance(o, str):
            return type(self)._ms == o
        return super().__eq__(o)

    def __ne__(self, o):
        if isinstance(o, str):
            return type(self)._ms != o
        return super().__ne__(o)

    __hash__ = torch.Tensor.__hash__


def _mode_get(self):
    d = self.__dict__
    return d['_mode_t'] if '_mode_t' in d else d.get('_mode_s')


def _mode_set(self, v):
    d = self.__dict__
    if isinstance(v, str):
        d['_mode_s'] = v; d.pop('_mode_t', None)
    else:
        ms = d.get('_mode_s', 'train')
        cls = type('_ModeT_' + str(ms), (_ModeT,), {'_ms': ms})
        d['_mode_t'] = v.as_subclass(cls)


if S['modefix'] > 0:
    E.mode = property(_mode_get, _mode_set)

E.__init__, E._opp_pose_update, E._spawn, E._opp_advance, E.reset, E.step, E._reward = \
    __init__, _opp_pose_update, _spawn_p, _opp_advance_p, reset_p, step_p, _reward_p

if __name__ == '__main__':          # (22:30) spawned worker processes (track bank) re-import this file as __mp_main__: do not run the script there
    args = sys.argv[1:]
    if args and args[0] == '-u':
        args = args[1:]
        sys.stdout.reconfigure(line_buffering=True)
    sys.argv = args
    if os.path.basename(args[0]) == 'train_rma_gpu.py' and (S['freeze'] > 0 or (0 < S['shape'] < 2 and (S['shhist'] > 0 or S['shbc'] > 0)) or S['hyb'] > 0):
        # (22:20) rma_hold_freeze: steps the scenario patch held at v 0 do not enter the RMA adaptation history (as the car node now does)
        src = open(args[0]).read()
        a_ = "                hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), torch.clamp(a, -1, 1)], 1)[:, None]], 1)\n"
        assert src.count(a_) == 1, 'h2h_scen: train_rma_gpu.py history line changed'
        if 0 < S['shape'] < 2 and S['shhist'] > 0:  # (01:40) the SHAPED command (env.s_act_hist, after the node shaper) enters the RMA history, as on the car
            b_ = a_.replace("torch.clamp(a, -1, 1)], 1)[:, None]", "(env.s_act_hist.to(a.dtype) if getattr(env, 's_act_hist', None) is not None else torch.clamp(a, -1, 1))], 1)[:, None]")
            assert b_ != a_
            e_ = "torch.cat([act_fn.norm(obs), a], 1)"
            src = src.replace(e_, "torch.cat([act_fn.norm(obs), (env.s_act_hist.to(a.dtype) if getattr(env, 's_act_hist', None) is not None else a)], 1)")
        else:
            b_ = a_
        src = src.replace(a_, "                _hprev = hist\n" + b_ +
                          "                _fz = getattr(env, 's_freeze', None)\n"
                          "                if _fz is not None:\n"
                          "                    hist = torch.where(_fz[:, None, None], _hprev, hist)\n")
        if 0 < S['shape'] < 2 and S['shbc'] > 0:
            # (01:55) SHAPER DISTILLATION: on the steps where the shaper changed the speed command, the policy MEAN is pulled toward the shaped
            # command (squared error in action units, weight shbc, added to the PPO actor loss) -> the policy learns to output what the shaper
            # would send (the shaper then changes ~nothing, the executed commands stay the same). RL alone cannot do it: 80 % of the braking
            # commands sit at the speed-action floor (mean <= -1, clamped), where neither a cost nor a higher lr gives a gradient (708-712: flat 20 %).
            for a_, b_ in (("            nobs, npriv, rew, term, trunc, info = env.step(torch.clamp(a, -1, 1))\n",
                            "            nobs, npriv, rew, term, trunc, info = env.step(torch.clamp(a, -1, 1))\n"
                            "            if getattr(env, 's_act_hist', None) is not None:\n"
                            "                _SHL.append(torch.stack([env.s_act_hist[:, 1].float(), torch.clamp(a[:, 1], -1, 1).float()], -1))\n"),
                           ("        rows, dmom = [], torch.empty(T, 2, dtype=F64, device=dev)\n",
                            "        rows, dmom = [], torch.empty(T, 2, dtype=F64, device=dev)\n        _SHL.clear()\n"),
                           ("        A, LP, OM = B['act'].reshape(M, 2), B['logp'].reshape(M), B['mean'].reshape(M, 2)\n",
                            "        A, LP, OM = B['act'].reshape(M, 2), B['logp'].reshape(M), B['mean'].reshape(M, 2)\n"
                            "        if len(_SHL) == T:\n"
                            "            _shx = torch.stack(_SHL).reshape(M, 2)\n"
                            "            SHREF, SHM = _shx[:, 0], ((_shx[:, 0] - _shx[:, 1]).abs() > 0.005).float()\n"
                            "            if it % 5 == 0:\n"
                            "                print(f'[shbc] shaper changed {100 * float(SHM.mean()):.2f} % of the rollout steps', flush=True)\n"
                            "        else:\n"
                            "            SHREF = SHM = None\n"),
                           ("                    ((pg + bc_w * bc) * w_).backward()\n",
                            ("                    _shl = (((d.mean[:, 1] - torch.where(SHM[idx] > 0, SHREF[idx], REF[idx][:, 1])) ** 2) * (1.0 + 4.0 * SHM[idx])).mean()"
                             " + ((d.mean[:, 0] - REF[idx][:, 0]) ** 2).mean() if SHREF is not None else 0.0\n" if S['shanc'] > 0 else
                             "                    _shl = (((d.mean[:, 1] - SHREF[idx]) ** 2) * SHM[idx]).sum() / SHM[idx].sum().clamp(min=1.0) if SHREF is not None else 0.0\n")
                            + "                    ((pg + bc_w * bc + _SHBC_W * _shl) * w_).backward()\n")):
                assert src.count(a_) == 1, 'h2h_scen shbc: trainer line changed: ' + a_[:50]
                src = src.replace(a_, b_)
        _hyb = {}
        if S['hyb'] > 0:
            # (05:35, NEWS 05:22) HYBRID DISTILLATION: BC toward the teacher's (results/rma_final/<hybrun>/adapt/eval<hybck>M.pt) actions inside race-line
            # s [hyblo, hybhi) (738's hairpin / S) and toward the frozen START policy (bc_ref start, e.g. 675) elsewhere (weight hyb x hyba); the teacher
            # base gets the current policy's adaptation latent (738's base on 675's latent drives 32/32 50.39 s = 738's own lap, checked 05:28)
            if S['hybself'] <= 0:
                _tp = 'results/rma_final/%d/adapt/eval%dM.pt' % (int(S['hybrun']), int(S['hybck']))
                _hyb['net'] = torch.load(_tp, map_location='cpu', weights_only=False)['base_module'].eval()
                for _p in _hyb['net'].parameters():
                    _p.requires_grad_(False)
            a_ = "            nobs, npriv, rew, term, trunc, info = env.step(torch.clamp(a, -1, 1))\n"
            assert src.count(a_) == 1; src = src.replace(a_, "            _HYS.append(_HYLS(env).float())\n" + a_)
            a_ = "        rows, dmom = [], torch.empty(T, 2, dtype=F64, device=dev)\n"
            assert src.count(a_) == 1; src = src.replace(a_, a_ + "        _HYS.clear()\n")
            a_ = "        ZB = B['z'].reshape(M, Z_DIM) if phi is not None else None\n"
            assert src.count(a_) == 1
            src = src.replace(a_, a_ + "        if len(_HYS) == T:\n"
                              "            _hs = torch.stack(_HYS).reshape(M)\n"
                              "            HYM = ((_hs >= _HYB_LO) & (_hs < _HYB_HI)).float()\n"
                              "            HYW = torch.where(_hs >= _HYB_MID, torch.full_like(_hs, _HYB_W2R), torch.ones_like(_hs))\n"
                              "            if _HYB_SELF:\n"
                              "                _dl = torch.zeros_like(_hs)\n"
                              "                for (_a0, _a1, _b0, _b1, _v) in _HYB_ADD:\n"
                              "                    if _v != 0.0:\n"
                              "                        _dl = _dl + _v * torch.minimum(((_hs - _a0) / max(_a1 - _a0, 1e-6)).clamp(0, 1), ((_b1 - _hs) / max(_b1 - _b0, 1e-6)).clamp(0, 1)) * ((_hs >= _a0) & (_hs < _b1)).float()\n"
                              "                HYM = (_dl != 0).float()\n"
                              "                HYT = torch.stack([_dl / _HYB_LOCK, torch.zeros_like(_dl)], 1)\n"
                              "            else:\n"
                              "                _HYB['net'] = _HYB['net'].to(S.device)\n"
                              "                with torch.no_grad():\n"
                              "                    HYT = torch.cat([_HYB['net'](torch.cat([S[i:i + 262144], ZB[i:i + 262144]], -1)).mean for i in range(0, M, 262144)])\n"
                              "            if it % 5 == 0:\n"
                              "                print(f'[hyb] teacher window share {100 * float(HYM.mean()):.1f} % of the rollout steps', flush=True)\n"
                              "        else:\n"
                              "            HYM = HYT = HYW = None\n")
            import re as _re
            m_ = _re.search(r"\n( +)(\(\(pg \+ bc_w \* bc[^\n]*\* w_\)\.backward\(\)\n)", src)
            assert m_ is not None, 'h2h_scen hyb: loss line not found'
            ind_, line_ = m_.group(1), m_.group(2)
            new_ = (ind_ + "_hyl = (_HYB_W * ((((d.mean - ((REF[idx] + HYT[idx]) if _HYB_SELF else HYT[idx])) ** 2).sum(-1) * HYM[idx] * HYW[idx]).mean() + _HYB_A * (((d.mean - REF[idx]) ** 2).sum(-1) * (1 - HYM[idx])).mean())) if (HYM is not None and not _HYB_OUT) else ((_HYB_W * ((((d.mean - REF[idx]) ** 2).sum(-1) * HYM[idx] * HYW[idx]).mean() + _HYB_A * (((d.mean - HYT[idx]) ** 2).sum(-1) * (1 - HYM[idx])).mean())) if HYM is not None else 0.0)\n"
                    + ind_ + line_.replace("(pg + bc_w * bc", "(pg + bc_w * bc + _hyl", 1))
            src = src.replace(ind_ + line_, new_, 1)
        g = {'__name__': '__main__', '__file__': os.path.abspath(args[0]), '_SHL': [], '_SHBC_W': float(S['shbc']),
             '_HYS': [], '_HYB': _hyb, '_HYB_SELF': S['hybself'] > 0, '_HYB_ADD': [tuple(float(q) for q in S['hybadd1']), tuple(float(q) for q in S['hybadd2'])], '_HYB_LOCK': float(S['hyblock']), '_HYB_W': float(S['hyb']), '_HYB_A': float(S['hyba']), '_HYB_LO': float(S['hyblo']), '_HYB_HI': float(S['hybhi']), '_HYB_OUT': S['hybout'] > 0, '_HYB_MID': (float(S['hybmid']) if S['hybmid'] > 0 else 1e9), '_HYB_W2R': ((float(S['hybs2']) / float(S['hyb'])) if (S['hybmid'] > 0 and S['hyb'] > 0) else 1.0),
             '_HYLS': ((lambda e_: _line_s(e_) + 100.0 * e_.n_laps.to(F64)) if S['hyblap'] > 0 else _line_s)}
        print('[scen] train_rma_gpu.py patched: held steps are not pushed into the RMA history' + (' | SHAPED command into the RMA history' if 0 < S['shape'] < 2 and S['shhist'] > 0 else '') + (f' | shaper distillation shbc {S["shbc"]}' if S['shbc'] > 0 else ''), flush=True)
        exec(compile(src, os.path.abspath(args[0]), 'exec'), g)
    elif os.path.basename(args[0]) == 'lap5_traj_lock.py' and 0 < S['shape'] < 2 and S['shhist'] > 0:
        # (01:40) eval: the history entry of this step gets the shaped command after env.step (the car node feeds the shaped command back)
        src = open(args[0]).read()
        a_ = "                obs, _, _, te, tr, info = env.step(act)\n"
        assert src.count(a_) == 1, 'h2h_scen: lap5_traj_lock.py step line changed'
        src = src.replace(a_, a_ + "                if getattr(env, 's_act_hist', None) is not None:\n"
                                   "                    hist[:, -1, -1] = env.s_act_hist[:, 1].to(hist.dtype)\n")
        g = {'__name__': '__main__', '__file__': os.path.abspath(args[0])}
        sys.path.insert(0, os.path.dirname(os.path.abspath(args[0])))
        print('[scen] lap5_traj_lock.py patched: SHAPED command into the RMA history', flush=True)
        exec(compile(src, os.path.abspath(args[0]), 'exec'), g)
    elif os.path.basename(args[0]) == 'lap5_traj_lock.py' and S['shape'] >= 2:
        # (01:45) eval with the car-parity shaper: the dump rows get the shaper lift [m/s] as an extra column (shaper_zone.py reads it)
        src = open(args[0]).read()
        a_ = "act.float().clamp(-1, 1)], 1).cpu().numpy())"
        assert src.count(a_) == 1, 'h2h_scen: lap5_traj_lock.py TR line changed'
        src = src.replace(a_, "act.float().clamp(-1, 1), env.sh_diff.float()[:, None]], 1).cpu().numpy())")
        g = {'__name__': '__main__', '__file__': os.path.abspath(args[0])}
        sys.path.insert(0, os.path.dirname(os.path.abspath(args[0])))
        print('[scen] lap5_traj_lock.py patched: shaper lift column in the dump', flush=True)
        exec(compile(src, os.path.abspath(args[0]), 'exec'), g)
    else:
        runpy.run_path(args[0], run_name='__main__')
