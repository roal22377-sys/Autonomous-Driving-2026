#!/usr/bin/env python3
'''
(12/16) CLOSED-LOOP head-to-head test of the REAL car stack in the simulator.

The car's agent_node (src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py, with the ROS stand-ins of
tools/agent_replay.py) drives a simulated car: every 25 ms step it gets a LaserScan in the car's layout (UST-10LX,
1081 beams from -135 deg, 0.25 deg) rendered by the GPU simulator with the opponent's body box in it, and /odom from
the simulated state. Everything on the car runs as on the car: its own particle-filter localization on the real map
(maps/run_1215_2022), the policy, the head-to-head stack (utils/h2h: LiDAR detection -> tracking -> Spliner -> state
machine GB / TRAIL / OT -> trailing cap h2hClamp + preview change) and the speed guards. Its /drive command goes back
into the simulator (steering angle -> the policy's normalized steering, so the simulator's linkage / servo delay act on
it as in training; the simulator's own command filters (slew, low-speed / braking-onset guards, start kick) are OFF
because the node already applies them).

The simulator runs in a child process (ad_h2h15 tree: utils/gpu_sim.py + utils/gpu_h2h.py, CB1 sim + cornering drag)
because both trees have a `utils` package. The opponent is gpu_h2h's kinematic car on the race line (or a static
obstacle); contact = the two footprints overlap (or the gym's TTC on the opponent).

    python3 tools/agent_sim_h2h.py --scenario solo|dyn|static|behind [--runs 4] [--laps 3] [--seed 1]
        [--config src/f1tenth_ros/f1tenth_stack/config/agent_preview_race161g_finL_vg.yaml]
        [--h2h_cfg src/f1tenth_ros/f1tenth_stack/config/h2h_final_L.yaml] [--set k=v ...] [--self_returns 0.35]
        [--out DIR] [--tag NAME]

Writes DIR/<tag>_<scenario>.json (per-run metrics) + .npz (per-step traces) and prints a summary. Metrics include the
user's straight-line concern: PHANTOM braking (an H2H cap below the policy's command with no opponent within 6 m ahead),
the first frames after a new track (tracked vs true opponent speed, the cap), the approach to a slower car on the upper
straight (s 16.9-29.3 of Final1215L_l1207: commanded / actual deceleration), and false detections in solo runs.
'''
import argparse
import json
import math
import os
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM_TREE = os.environ.get('SIM_TREE', '/home/daehyeok/projects/ad_h2h15/src/f1tenth')   # (12/17) env: other machines (tools/h2h_suite_5090.sh)
CB1 = '/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/cal/cfg/CB1_p50.yaml'
CAR = os.environ.get('SIM_CFG', '/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/cal/cfg/REAL_p50.yaml')   # (12/16 15:10) REAL = fit on the afternoon car runs (wheel slip, low grip); was CAR_p50     # (12/16 r159) fit on the car logs
TRACK = os.environ.get('SIM_TRACK', '/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/tset16/maps_real/Final1215L_l1207.npz')   # (12/16) SIM_TRACK overrides
CAR_A0, CAR_INC, CAR_N = -0.75 * np.pi, np.radians(0.25), 1081      # UST-10LX layout the node checks
UPPER = (16.9, 29.3)                                                # upper straight of Final1215L_l1207 [m]

SCENARIOS = {
    # opponent settings for gpu_h2h (DEFAULT_H2H keys); 'behind' moves the opponent behind the ego after the spawn
    'solo': dict(prob=0.0),
    'dyn': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.5, gap_near=(3.0, 10.0), speed_scale=(0.6, 0.85),
                fast_prob=0.0, offset_prob=0.3, offset_max=0.25),
    # (12/17 5090 probe E1 on the real node) trailing a moving car 3-10 m ahead at 0.6-0.9 x our plan speed, the whole lap
    'e1': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 10.0), speed_scale=(0.6, 0.9),
               fast_prob=0.0, offset_prob=0.3, offset_max=0.25),
    'static': dict(prob=1.0, static_prob=1.0, static_offset=0.30, gap_half_prob=0.5, gap_near=(6.0, 14.0),
                   speed_scale=(0.6, 0.85), fast_prob=0.0),
    'behind': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(1.05, 1.15),
                   fast_prob=0.0, offset_prob=0.3, offset_max=0.25),
    # (12/16) RACE SITUATIONS (run_sit): the opponent is scripted after the spawn (set_opp / opp_mod)
    'reloc': dict(prob=0.0),                       # relocation after a stop: heading offsets, node keeps running (odom continuous)
    'reloc_fresh': dict(prob=0.0),                 # ... node restarted at the new pose + initial-pose click
    'rearstart': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(0.6, 0.8),
                      fast_prob=0.0, offset_prob=0.0, offset_max=0.0),
    'modesw': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(0.6, 0.8),
                   fast_prob=0.0, offset_prob=0.0, offset_max=0.0),
    'passby': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(1.2, 1.4),
                   fast_prob=0.0, offset_prob=0.0, offset_max=0.0),
    'grid': dict(prob=0.0),                        # race start: standing on the grid (s ~0 or ~L/2), keyboard hold 2 s, release, 2 laps
    'racecrash': dict(prob=0.0),                   # (12/16 race mode) crash -> stuck -> carried 3-15 s -> put down -> must restart by itself
    # (12/16 19:30 H2H B3) trailing a car that BRAKES HARD: spawned 3-6 m ahead at 0.6-0.8 x the plan, every ~6 s while it is 1-5 m ahead it
    # brakes to a standstill at a_brake 5.4 m/s^2 (the RSS law's safe_a_opp, locked-wheel stop of our hardware), stands 2 s, drives on
    'hardbrake': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(0.6, 0.8),
                      fast_prob=0.0, offset_prob=0.0, offset_max=0.0, a_brake=5.4),
    # (12/16 20:20, car 1940 P25) a SLOW LEADER (box pulled at walking pace / slow car): constant --lead_v m/s (or 'replay' = the car's
    # pulled box t 393-414: stands, ~0.9 m/s, stands, ~1.0 m/s, ...) from 2.5 m ahead, box-sized (0.45 x 0.30 m); runs cycle the start
    # S2 exit -> straight / straight / straight -> loop / loop -> exit
    'slowlead': dict(prob=0.0, a_brake=3.0),
    'obst': dict(prob=0.0),                        # (12/16 18:30 H2H_SCENARIOS A1/A5/A6/C2/C3/C5) a STOPPED object placed by --obst_set (where / size /
                                                   # yaw / against a wall), approached from 25 m before at race speed; removed 3 s after we stopped
    # (12/17 h2h-verify) a PERSON (two legs, 0.12 m circles 0.2 m apart, LiDAR only: no sim body) standing off the line at the
    # edge (PERSON_D m from the race line, side cycled) or walking ONTO the line (PERSON_WALK=v m/s, starts when we are
    # PERSON_TRIG m away); approached from --obst_run_in m at race speed. Measures caps / speed loss / stop clearance / leg hits
    'person': dict(prob=0.0),
    # (12/17 h2h-verify) an opponent PUT DOWN by marshals (static) at DROP_GAP m ahead (DROP_D m to the side) while we drive at speed;
    # it drives off (0.6-0.8 x plan) DROP_LEAVE s later. Contacts / wall hits / min gap
    'dropin': dict(prob=0.0),
    # (12/17 h2h-verify) race start: both cars on the line half a lap apart (opponent at GRID2_SCALE x the plan speed), 5 laps
    'grid2': dict(prob=0.0),
    # (12/17 E1 run 12) trailing a car into the hairpin / S that pulls away inside the S: ego standing at STRAIL_S0 (cycled), the
    # opponent STRAIL_GAP m ahead at STRAIL_SCALE x plan speed (cycled), STRAIL_DUR s. The hand-back after TRAIL near the S2 exit
    'strail': dict(prob=0.0),
    # (12/17 674 E1 run 15 / B3) standing start OFF the line: OFF_S x OFF_D (d) x OFF_YAW (deg) cycled, solo, OFF_DUR s
    'offstart': dict(prob=0.0),
}
SIT = ('reloc', 'reloc_fresh', 'rearstart', 'modesw', 'passby', 'grid', 'racecrash', 'obst', 'hardbrake', 'slowlead', 'person', 'dropin',
       'grid2', 'strail', 'offstart')
SL_STARTS = [12.0, 17.5, 25.0, 34.0]
# the car's pulled box (run 1940, t 393-414 from the h2h log): (duration s, speed m/s), cycled
SL_REPLAY = [(2.0, 0.0), (6.0, 0.9), (3.0, 0.0), (3.5, 1.0), (4.5, 0.0), (6.0, 0.8)]


# the real opponent car of run 2002 (t 191-230, 1 s steps from the h2h log): hairpin + S at 0.6-1.3 m/s, straight 1.2-1.8, loop ~2,
# stops at the loop exit s ~40.5 for 5 s, drives on. Ego starts at s 44.5 with the car 2.3 m ahead (as at t 191)
SL_REPLAY2002 = [0.7, 0.7, 1.16, 1.11, 1.16, 0.9, 1.15, 1.32, 1.0, 0.76, 0.69, 0.72, 0.79, 0.78, 0.63, 0.56, 0.6, 0.9, 1.31, 1.52, 1.12,
                 1.24, 1.53, 1.36, 1.44, 1.26, 1.79, 1.85, 1.47, 2.0, 2.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2, 0.66, 1.32, 1.5, 1.5]


SL_MIX = [(4.0, 0.5), (5.0, 1.5), (3.0, 0.0), (6.0, 3.0), (4.0, 1.0), (2.5, 0.0), (5.0, 2.0), (3.0, 0.8), (2.0, 0.0), (5.0, 2.5)]


def lead_speed(spec, te):
    if spec == 'mix':                             # (12/17 h2h-verify) 0.5-3 m/s with stops and restarts (cycled, ~40 s)
        T_ = sum(d for d, _ in SL_MIX)
        x = te % T_
        for d, v in SL_MIX:
            if x < d:
                return v
            x -= d
        return 0.0
    if spec.startswith('standwalk'):              # (12/16 20:45, car 2018 P27) 'standwalk:T:V': stands T s (a person / marshal), then V m/s away
        _, t_, v_ = spec.split(':')
        return 0.0 if te < float(t_) else float(v_)
    if spec == 'replay2002':
        return SL_REPLAY2002[min(int(te), len(SL_REPLAY2002) - 1)]
    if spec != 'replay':
        return float(spec)
    T_ = sum(d for d, _ in SL_REPLAY)
    x = te % T_
    for d, v in SL_REPLAY:
        if x < d:
            return v
        x -= d
    return 0.0
# (12/16 18:30) --obst_set NAME: per run index (cycled) s [m on the line], d [m] ('wl'/'wr' = touching the left / right wall, 'wl5' = 5 cm
# off it), yaw offset [deg], LiDAR box length x width [m]
OBST_SETS = {
    'straight': [(23.5, 0.0, 0, 0.45, 0.27), (23.5, 0.2, 0, 0.45, 0.27), (26.0, 0.0, 0, 0.45, 0.27), (23.5, -0.2, 0, 0.30, 0.25)],
    'c5': [(26.0, 0.0, 0, 0.45, 0.27), (28.0, 0.0, 0, 0.45, 0.27), (29.0, 0.0, 0, 0.45, 0.27), (30.0, 0.0, 0, 0.45, 0.27)],
    'corner': [(7.0, 0.0, 0, 0.45, 0.27), (8.5, 0.0, 0, 0.45, 0.27), (10.0, 0.0, 0, 0.45, 0.27), (12.0, 0.0, 0, 0.45, 0.27),
               (14.0, 0.0, 0, 0.45, 0.27), (16.0, 0.0, 0, 0.45, 0.27), (38.5, 0.0, 0, 0.45, 0.27), (40.5, 0.0, 0, 0.45, 0.27)],
    'sizes': [(23.5, 0.0, 0, 0.30, 0.25), (23.5, 0.0, 0, 0.60, 0.45), (23.5, 0.0, 0, 0.60, 0.60), (23.5, 0.0, 45, 0.60, 0.45),
              (10.0, 0.0, 0, 0.30, 0.25), (10.0, 0.0, 0, 0.60, 0.60), (39.0, 0.0, 0, 0.30, 0.25), (39.0, 0.0, 0, 0.60, 0.60)],
    'wall': [(23.5, 'wl', 0, 0.45, 0.27), (23.5, 'wr', 0, 0.45, 0.27), (23.5, 'wl5', 0, 0.45, 0.27), (13.0, 'wl', 0, 0.45, 0.27),
             (13.0, 'wr', 0, 0.45, 0.27), (39.0, 'wl', 0, 0.45, 0.27), (39.0, 'wr', 0, 0.45, 0.27), (8.0, 'wr', 0, 0.45, 0.27)],
    'nearwall': [(18.1, -0.14, 0, 0.25, 0.22), (18.1, 'wr10', 0, 0.45, 0.27), (23.5, 'wl10', 0, 0.45, 0.27), (23.5, 'wr15', 0, 0.45, 0.27),
                 (13.0, 'wl10', 0, 0.45, 0.27), (39.0, 'wr10', 0, 0.45, 0.27), (39.0, 'wl15', 0, 0.45, 0.27), (8.0, 'wl10', 0, 0.45, 0.27)],
    # (12/17 h2h-verify) a CRASHED CAR resting against a wall at an angle, its nose sticking onto the track
    'wallcar': [(13.0, 'wl', 45, 0.50, 0.28), (35.0, 'wr', 40, 0.50, 0.28), (39.0, 'wl', 45, 0.50, 0.28), (9.5, 'wr', 45, 0.50, 0.28),
                (43.0, 'wl', 45, 0.50, 0.28), (23.5, 'wl', 30, 0.50, 0.28), (13.0, 'wr', 60, 0.50, 0.28), (31.0, 'wr', 50, 0.50, 0.28)],
    # (12/17 car 1217_0024 P38) a box 0.3-0.4 m LEFT of the line on the upper straight (s 19.5-21.6), the car coming out of the S
    # (12/17 blind spots, map line-of-sight: a stopped car on the line seen late) hairpin apex 8.0, loop entry 29.8-31.2, inside the
    # loop 33.4 / 34.0, S1 12.4, last corner exit 47.2 / start 0.2: car-sized 0.50 x 0.30
    'blind': [(8.0, 0.0, 0, 0.50, 0.30), (30.5, 0.0, 0, 0.50, 0.30), (33.4, 0.0, 0, 0.50, 0.30), (12.4, 0.0, 0, 0.50, 0.30),
              (31.2, 0.0, 0, 0.50, 0.30), (34.0, 0.0, 0, 0.50, 0.30), (47.2, 0.0, 0, 0.50, 0.30), (7.8, 0.0, 0, 0.50, 0.30)],
    # (12/17 car 0139 A19) a REAL car stopped at the hairpin apex (where the car's phantom stood): see-through deletion must not drop it
    'apex': [(8.7, 0.0, 0, 0.50, 0.30), (8.7, 0.15, 0, 0.50, 0.30), (8.7, -0.15, 0, 0.50, 0.30), (8.4, 0.0, 0, 0.50, 0.30),
             (9.0, 0.0, 0, 0.50, 0.30), (8.7, 0.0, 30, 0.50, 0.30), (8.7, 0.0, -30, 0.50, 0.30), (8.7, 0.0, 0, 0.30, 0.25)],
    'p38': [(21.6, 0.35, 0, 0.45, 0.27), (21.6, 0.42, 0, 0.45, 0.27), (23.5, 0.35, 0, 0.45, 0.27), (21.6, -0.35, 0, 0.45, 0.27),
            (20.5, 0.30, 0, 0.30, 0.25), (22.5, 0.45, 0, 0.45, 0.27), (21.6, 0.25, 0, 0.45, 0.27), (24.5, -0.40, 0, 0.45, 0.27)],
    # (12/17 v18a static pass) a car-sized object resting ON the line: straight, hairpin exit, loop (OBST_RM=999:999 keeps it)
    'spass': [(23.5, 0.0, 0, 0.50, 0.30), (10.8, 0.0, 0, 0.50, 0.30), (33.4, 0.0, 0, 0.50, 0.30), (25.0, 0.15, 0, 0.50, 0.30),
              (11.5, -0.15, 0, 0.50, 0.30), (32.5, 0.0, 0, 0.50, 0.30)],
    'across': [(23.5, 0.0, 90, 0.72, 0.30), (23.5, 0.0, 45, 0.50, 0.27), (10.0, 0.0, 90, 0.50, 0.27), (39.0, 0.0, 90, 0.50, 0.27),
               (23.5, 'wl', 60, 0.50, 0.27), (13.0, 0.0, 90, 0.50, 0.27), (41.0, 0.0, 45, 0.50, 0.27), (7.5, 0.0, 90, 0.50, 0.27)],
}


# ====================================================================== simulator process
def sim_worker(conn, scenario, seed, laps):
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    os.chdir(SIM_TREE)
    sys.path.insert(0, SIM_TREE)
    import torch
    torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '2')))
    from train_ppo_s2r import merge_sim_override
    tmp = os.path.join(os.environ.get('SIM_TMP', '/tmp/claude-1000/s/822700645467/scratchpad/h2hsim'), f'cfg_{os.getpid()}')
    os.makedirs(tmp, exist_ok=True)
    car = os.environ.get('SIM_PHYS', 'car') == 'car'
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', CAR if car else CB1, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuTrackBank, F64
    from utils.gpu_h2h import GpuH2HEnv
    from utils.observation import get_obs_config
    args = IL.get_args([])
    dev = torch.device('cpu')
    bank = GpuTrackBank([TRACK], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)

    ghost = os.environ.get('SP_GHOST') == '1'       # (12/17 P46) the opponent is seen by the LiDAR but has no body: overlaps are counted

    class Env(GpuH2HEnv):
        def _sim_step(self, idx, steer, speed):
            if ghost and bool(self.o_on[idx].any()):
                on_ = self.o_on[idx].clone()
                self.o_on[idx] = False
                try:
                    scan, coll = super()._sim_step(idx, steer, speed)
                finally:
                    self.o_on[idx] = on_
                st_ = self.state[idx]
                yw_ = st_[:, 4]
                lx_ = st_[:, 0] + self.P['lidar_pos_offset'] * torch.cos(yw_)
                ly_ = st_[:, 1] + self.P['lidar_pos_offset'] * torch.sin(yw_)
                scan = torch.minimum(scan, self._opp_ranges(idx, lx_, ly_, yw_))
                ov_, fd_ = self._rect_overlap(st_[:, 0], st_[:, 1], yw_, self.o_x[idx], self.o_y[idx], self.o_yaw[idx])
                self.contact[idx] = ov_ & on_
                self.free_d[idx] = fd_
                self.raw_scan = scan.clone()
                sc = getattr(self, 'step_contact', None)
                self.step_contact = self.contact.clone() if sc is None else (sc | self.contact)
                self.step_coll = coll.clone()
                return scan, coll
            scan, coll = super()._sim_step(idx, steer, speed)
            self.raw_scan = scan.clone()
            sc = getattr(self, 'step_contact', None)      # sticky until read: the auto-reset's own _sim_step must not clear it
            self.step_contact = self.contact.clone() if sc is None else (sc | self.contact)
            self.step_coll = coll.clone()
            return scan, coll

    h2h = dict(SCENARIOS[scenario], planner=False, respawn=False)
    env = Env(args, {'all': bank.paths}, np.zeros(1, int), 1, dev,
              reward=dict(CORNER_DRAG=(0.5 if car else 1.0), START_FREE_CHECK=True, LOADX_BRAKE=0.2, LOADX_ACC=1.0, LOADX_LEFT_ONLY=False,
                          **(dict(PROC_NOISE=(0.025, 0.005, 0.015, 0.1, 0.2)) if car else {})), mode='eval', obs_noise=False, seed=seed, bank=bank, h2h=h2h)
    # the node applies the command filters: off here (no double slew / guards / kick)
    env.slew, env.kick = None, None
    env.SLEW_LOW_DOWN, env.BRAKE_ONSET_RATE, env.LOCK_VFLOOR, env.PUSH_DV = 0.0, 0.0, 0.0, 0.0
    if not car:
        env.hold_prob = 0.0      # car: action_hold_prob_eval 0.17 stands for the scans the real node loses (the command is held)
    env.min_speed = 0.0          # the car can be told 0 m/s (trailing stop, braking); the policy's floor 0.5 is the node's business
    ln = env.line
    P = ln['xy'][0, :int(ln['n'][0])].numpy().astype(float)
    ds_line = float(ln['ds'][0])
    freeze = [True]
    pin = [False]                  # (12/16 obst) a pinned object never moves (no pull-back off the walls, keeps its yaw)
    orig_adv = env._opp_advance
    sp = [None]                    # (12/17 P46 sidepass) a scripted car that keeps 0.6-0.9 m beside OUR path and never rams us

    def sp_feasible(tid, op, d, m=0.06):
        x, y, h, _ = env._line_pose(tid, op)
        px, py = x - d * torch.sin(h), y + d * torch.cos(h)
        cs, sn = torch.cos(h), torch.sin(h)
        hl, hw = 0.5 * float(env.o_bl[0]), 0.5 * float(env.o_bw[0])
        for u, w in ((hl, hw), (hl, -hw), (-hl, hw), (-hl, -hw), (0.0, hw), (0.0, -hw)):
            if float(env.bank.dt_lookup(tid, px + u * cs - w * sn, py + u * sn + w * cs)[0]) < m:
                return False
        return True

    def sp_advance():
        '''mode pass: target speed scale x plan speed; beside us (gap -5..+3 m) it holds d = ey + side x sep (sep_hi, shrinking to sep_lo
        at the walls; the other side if this one has no room), ahead > 3 m it merges back to the line; it never closes in on our rear
        when it cannot get sep_lo beside us (speed <= 0.8 x ours within 1.5 m). mode lead: constant speed vc at d_line from the line
        (clamped at the walls), keeps >= sep_lo from us when we come alongside'''
        c = sp[0]
        idx = torch.arange(1)
        tid = env.tid[idx]
        _, _, _, i0 = env._line_pose(tid, env.o_p[idx])
        vt = float(c['vc']) if c['mode'] == 'lead' else float(c['scale']) * float(ln['v'][tid, i0][0])
        g = float(env.gap[0])                       # + = it is ahead of us
        ey = float(env.ey_line(idx)[0])
        ve = float(env.state[0, 3])
        od = float(env.o_d[0])
        lo, hi = c['sep']
        side = float(c['side'])
        near = -5.0 < g < 3.0
        if c['mode'] == 'lead':
            tgt = side * float(c['d_line'])
            if -2.0 < g < 1.5 and side * (tgt - ey) < lo:
                tgt = ey + side * lo
        else:
            tgt = ey + side * hi if near else (0.0 if g >= 3.0 else ey + side * hi)
        best = None
        for sd in ((side, -side) if (c['mode'] == 'pass' and near) else (side,)):
            for k in range(13):                     # from the target toward our path / the line, first footprint clear of the walls
                if c['mode'] == 'pass' and near:
                    sep_ = hi - k * (hi - lo) / 6.0 if k <= 6 else None
                    if sep_ is None:
                        break
                    d_ = ey + sd * sep_
                else:
                    d_ = tgt * (1.0 - k / 12.0)
                if sp_feasible(tid, env.o_p[idx], torch.tensor([d_], dtype=F64)):
                    best = d_
                    break
            if best is not None:
                if sd != side and c.get('switch', True):
                    c['side'] = sd
                break
        roomy = best is not None
        if best is None:                            # no room for sep_lo: the widest gap to us the walls allow on its side (>= 0.30)
            side = float(c['side'])
            best = od
            for k in range(13):
                sep_ = lo - k * (lo - 0.30) / 12.0
                d_ = ey + side * sep_
                if sp_feasible(tid, env.o_p[idx], torch.tensor([d_], dtype=F64), m=0.03):
                    best = d_
                    break
            else:
                for k in range(13):
                    d_ = od * (1.0 - k / 12.0)
                    if sp_feasible(tid, env.o_p[idx], torch.tensor([d_], dtype=F64)):
                        best = d_
                        break
        sep_now = abs(od - ey)
        if c['mode'] == 'pass':                     # room for sep_lo beside us over the next 2 m (its side)?
            ahead_ok = roomy and all(sp_feasible(tid, env.o_p[idx] + du / float(ln['ds'][tid][0]),
                                                 torch.tensor([ey + float(c['side']) * lo], dtype=F64), m=0.03) for du in (0.6, 1.2, 1.8, 2.4))
            if g < 0.9 and not ahead_ok:            # it does not fit beside us here: drop back / hold behind, never squeeze
                vt = min(vt, (0.6 if g > -0.7 else 0.95 if g > -1.3 else 1.1) * ve)
                c['held'] = c.get('held', 0) + 1
            elif g < 0.0 and sep_now < 0.40:
                vt = min(vt, 0.8 * ve)              # behind and overlapping: never rams our rear
            if g < 0.0 and sep_now < 0.40:
                vt = min(vt, max(0.0, ve + 2.0 * (-g - 1.2)))   # overlapping behind: keeps 1.2 m
        if c['mode'] == 'pass' and -0.9 < g < 0.9 and not roomy:
            c['squeezed'] = c.get('squeezed', 0) + 1
        dv = max(-6.0 * env.dt, min(float(c.get('acc', 4.0)) * env.dt, vt - float(env.o_v[0])))
        env.o_v[0] = max(0.0, float(env.o_v[0]) + dv)
        env.o_p[0] = env.o_p[0] + float(env.o_v[0]) * env.dt / float(ln['ds'][tid][0])
        step = float(c.get('rate', 1.2)) * env.dt
        env.o_d[0] = od + max(-step, min(step, best - od))
        env.o_dt[0] = best
        env._opp_pose_update(idx)

    env._opp_advance = lambda: None if (freeze[0] or pin[0]) else (sp_advance() if sp[0] is not None else orig_adv())

    def read_contact():
        sc = getattr(env, 'step_contact', None)
        if sc is None:
            return False
        v = bool(sc[0])
        env.step_contact = torch.zeros_like(sc)
        return v

    def state():
        st = env.state[0].numpy().astype(float)
        env.e_i[:1] = env._ego_index(torch.arange(1), full=False) if env.o_on[0] else env._ego_index(torch.arange(1), full=True)
        e_i = int(env.e_i[0])
        o = dict(on=bool(env.o_on[0]), x=float(env.o_x[0]), y=float(env.o_y[0]), yaw=float(env.o_yaw[0]), v=float(env.o_v[0]),
                 d=float(env.o_d[0]), static=bool(env.o_static[0]), p=float(env.o_p[0]), fd=float(env.free_d[0]))
        hit = None
        if o['on'] and pin[0]:                    # (12/16 obst) beams that hit the object (to blank them: car-like dropouts)
            yw = torch.tensor([st[4]], dtype=F64)
            lx = torch.tensor([st[0]], dtype=F64) + env.P['lidar_pos_offset'] * torch.cos(yw)
            ly = torch.tensor([st[1]], dtype=F64) + env.P['lidar_pos_offset'] * torch.sin(yw)
            ro = env._opp_ranges(torch.arange(1), lx, ly, yw)[0].numpy()
            hit = np.isfinite(ro) & (ro <= env.raw_scan[0].numpy() + 1e-4)
        o.update(bl=float(env.o_bl[0]), bw=float(env.o_bw[0]))
        return dict(x=st[0], y=st[1], yaw=st[4], v=st[3], vo=st[3] * (1.0 - float(env.kap[0])), steer=st[2],   # vo = wheel speed (slips under braking, REAL physics)
                    opp_hit=hit, rect=tuple(float(q) for q in env._rect),
                    e_i=e_i, s=e_i * ds_line, gap=float(env.gap[0]),
                    contact=read_contact(), opp=o, scan=env.raw_scan[0].numpy().astype(np.float32),
                    beam0=float(env._beam_ang[0]), inc=float(env._beam_ang[1] - env._beam_ang[0]))

    conn.send(dict(ok=True, dt=float(env.dt), min_speed=float(env.min_speed), max_speed=float(env.max_speed), L=float(ds_line * len(P)),
                   line=P, scale_l=float(env.scale_l[0]) if torch.is_tensor(env.scale_l) else float(env.scale_l),
                   scale_r=float(env.scale_r[0]) if torch.is_tensor(env.scale_r) else float(env.scale_r),
                   lock_l=float(env.steer_left_max[0]), lock_r=float(env.steer_right_max[0])))
    while True:
        msg = conn.recv()
        cmd = msg['cmd']
        if cmd == 'reset':
            freeze[0] = True
            if msg.get('reseed') is not None:            # (12/16 19:00 --paired) the same spawn / opponent behaviour per run index
                env.gen.manual_seed(int(msg['reseed']))
            env.reset(tracks=torch.zeros(1, dtype=torch.int64), start_modes=torch.zeros(1, dtype=torch.int64))
            env.fixed_cap[:] = 8.0
            env.laps = laps + 1
            env.max_steps[:] = 10 ** 7
            if scenario == 'behind' and bool(env.o_on[0]):         # opponent 3-6 m BEHIND, faster
                g = float(env.gap[0])
                env.o_p[0] = env.e_i[0].to(F64) - g / ds_line
                env.gap[0] = -g
                env._opp_pose_update(torch.arange(1))
            conn.send(state())
        elif cmd == 'go':
            freeze[0] = False
            conn.send(True)
        elif cmd == 'step':
            if msg.get('o_vc') is not None and bool(env.o_on[0]):     # (12/16 slowlead) a constant-speed leader: scale = v / plan speed there
                i0_ = int(float(env.o_p[0])) % int(ln['n'][0])
                env.o_scale[0] = float(msg['o_vc']) / max(float(ln['v'][0, i0_]), 0.3)
            a = torch.tensor([msg['a']], dtype=torch.float32)
            _, _, _, te, tr, info = env.step(a)
            out = state()
            out.update(done=bool((te | tr)[0]), success=bool(info['success'][0]), lap_count=float(info['lap_count'][0]),
                       elapsed=float(info['elapsed'][0]), collision=bool(env.collision[0]) if hasattr(env, 'collision') else False,
                       overtake=bool(env.overtake[0]), passed=bool(env.passed[0]))
            conn.send(out)
        elif cmd == 'reset_at':                                     # (12/16) episode reset at a pose on / near the line
            freeze[0] = True
            if msg.get('reseed') is not None:            # (12/16 --paired)
                env.gen.manual_seed(int(msg['reseed']))
            i = int(round(msg['s'] / ds_line)) % len(P)
            j = (i + 1) % len(P)
            hx, hy = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1]
            hl = math.atan2(hy, hx)
            x0 = P[i, 0] - math.sin(hl) * msg.get('d', 0.0)
            y0 = P[i, 1] + math.cos(hl) * msg.get('d', 0.0)
            pose = torch.tensor([[x0, y0, hl + math.radians(msg.get('dyaw_deg', 0.0))]], dtype=F64)
            env.reset(tracks=torch.zeros(1, dtype=torch.int64), poses=pose, start_modes=torch.zeros(1, dtype=torch.int64))
            env.fixed_cap[:] = 8.0
            env.laps = laps + 1
            env.max_steps[:] = 10 ** 7
            if not msg.get('keep_opp', False):
                env.o_on[0] = False
            conn.send(state())
        elif cmd == 'set_opp':                                      # (12/16) scripted opponent: gap [m] along the line from the ego
            e = int(env._ego_index(torch.arange(1), full=True)[0])
            env.e_i[0] = e
            env.o_on[0] = bool(msg.get('on', True))
            env.o_p[0] = float(e) + float(msg['gap']) / ds_line
            env.o_static[0] = bool(msg.get('static', False))
            env.o_scale[0] = 0.0 if env.o_static[0] else float(msg.get('scale', 0.7))
            env.o_v[0] = float(msg.get('v', 0.0))
            env.o_d[0] = float(msg.get('d', 0.0))
            env.o_dt[0] = float(msg.get('d_target', msg.get('d', 0.0)))
            env.o_hold[0] = 1e9
            env.gap[0] = float(msg['gap'])
            env.passed[0] = False
            env.behind[0] = False
            env._opp_pose_update(torch.arange(1))
            pin[0] = bool(msg.get('pin', False))
            if 'bl' in msg:
                env.o_bl[0], env.o_bw[0] = float(msg['bl']), float(msg['bw'])
            env.o_yaw[0] = env.o_yaw[0] + math.radians(float(msg.get('yaw_deg', 0.0)))
            conn.send(state())
        elif cmd == 'sp_set':                                       # (12/17 P46) side-pass opponent behaviour (None = the old one)
            sp[0] = msg.get('cfg')
            conn.send(dict(ok=True))
        elif cmd == 'sp_get':
            conn.send(dict(sp=None if sp[0] is None else dict(sp[0])))
        elif cmd == 'opp_mod':                                      # (12/16) change the scripted opponent mid-run
            if 'on' in msg:
                env.o_on[0] = bool(msg['on'])
            if 'pin' in msg:
                pin[0] = bool(msg['pin'])
            if 'static' in msg:
                env.o_static[0] = bool(msg['static'])
            if 'scale' in msg:
                env.o_scale[0] = float(msg['scale'])
            if 'd_target' in msg:
                env.o_dt[0] = float(msg['d_target'])
                env.o_hold[0] = 1e9
            conn.send(state())
        elif cmd == 'quit':
            conn.send(True)
            return


# ====================================================================== node side
def load_node(config, sets, h2h_cfg, h2h_log):
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import agent_replay as AR
    from ruamel.yaml import YAML
    params = dict(YAML().load(open(config))['agent_node']['ros__parameters'])
    params.update(h2h_mode='active', h2h_log=h2h_log,
                  h2h_cfg=h2h_cfg or params.get('h2h_cfg') or 'src/f1tenth_ros/f1tenth_stack/config/h2h_final_L.yaml')
    if params.get('odom_yaw_fit'):
        params['odom_yaw_fit'] = ''            # the simulator's odometry is exact: no correction of the car's wheel odometry here
    print('[sim] h2h_cfg', params['h2h_cfg'], '| physics', os.environ.get('SIM_PHYS', 'car'), flush=True)
    if os.environ.get('AGENT_SIM_SYNC') == '1':
        params['loc_async'] = False
    for kv in sets:
        k, v = kv.split('=', 1)
        params[k] = type(params[k])(v) if k in params and not isinstance(params[k], (str, bool)) and params[k] is not None else (
            v.lower() in ('1', 'true') if isinstance(params.get(k), bool) else v)
    os.chdir(REPO)
    if os.environ.get('AGENT_NODE'):           # (12/16) test another copy of agent_node.py (e.g. HEAD while the tree has edits)
        AR.NODE = os.environ['AGENT_NODE']
    AR.install_ros_stubs()
    AR._Node.PARAMS = params
    import importlib.util
    spec = importlib.util.spec_from_file_location('agent_node', AR.NODE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.TELEOP_HOLD = -1.0

    class SimClock:
        def __init__(self):
            self.now, self.t_call = 0.0, time.perf_counter()

        def monotonic(self):
            return self.now + (time.perf_counter() - self.t_call)

        def __getattr__(self, k):
            return getattr(time, k)
    clock = SimClock()
    mod.time = clock
    return AR, mod, clock, params


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def run(a):
    import multiprocessing as mp
    out_dir = a.out
    os.makedirs(out_dir, exist_ok=True)
    h2h_log = os.path.join(out_dir, f'{a.tag}_{a.scenario}_h2h.csv') if a.h2h_csv else 'none'
    AR, mod, clock, params = load_node(a.config, a.set, a.h2h_cfg, h2h_log)
    ctx = mp.get_context('spawn')
    pa, pb = ctx.Pipe()
    proc = ctx.Process(target=sim_worker, args=(pb, a.scenario, a.seed, a.laps), daemon=True)
    proc.start()
    info0 = pa.recv()
    dt, L, line = info0['dt'], info0['L'], info0['line']
    vmid, vhalf = (info0['max_speed'] + info0['min_speed']) / 2.0, (info0['max_speed'] - info0['min_speed']) / 2.0
    rng = np.random.default_rng(a.seed + 1000)
    car_ang = CAR_A0 + np.arange(CAR_N) * CAR_INC
    LXO = 0.17 - float(params.get('laser_x', 0.13))       # sim LiDAR at CG + 0.17; the node assumes base_link + laser_x
    results, traces = [], []
    for r in range(a.runs):
        if a.h2h_csv:                                  # one node CSV per run (the node opens it at start)
            params['h2h_log'] = os.path.join(out_dir, f'{a.tag}_{a.scenario}_h2h_run{r}.csv')
        node = mod.AgentNode()
        rows = []
        orig_wl = node.h2h.write_log

        def wl(before=None, after=None, applied=False, _o=orig_wl):
            if node.h2h.row is not None:
                rw = dict(node.h2h.row)
                rw.update(act_v_before=before, act_v_after=after, applied=int(bool(applied)))
                rows.append(rw)
            _o(before, after, applied)
        node.h2h.write_log = wl
        install_filters(node, a, dt)
        install_ghost(node)
        hs = install_hold(node, a, clock, mod)          # (12/16 B1) --hold: one injected hold / stop-and-go (None = off)
        zt = install_ztrace(node) if a.ztrace else None
        odom_cb = node.subs.get('odom') or node.subs.get(params.get('odom_topic', 'odom'))
        scan_cb = node.subs[params.get('scan_topic', 'scan')]
        drive_pub = node.pubs[params.get('drive_topic', 'drive')]
        Odom = AR._msg(pose=AR._msg(pose=AR._msg(position=AR._msg(x=0.0, y=0.0, z=0.0), orientation=AR._msg(x=0.0, y=0.0, z=0.0, w=1.0))),
                       twist=AR._msg(twist=AR._msg(linear=AR._msg(x=0.0))))
        Scan = AR._msg(header=AR._msg(stamp=0.0), ranges=None, angle_min=float(CAR_A0), angle_increment=float(CAR_INC), range_max=30.0)

        def feed(st, t):
            clock.now, clock.t_call = float(t), time.perf_counter()
            o = Odom()
            bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
            o.pose.pose.position.x, o.pose.pose.position.y = bx, by
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(st['yaw'] / 2), math.cos(st['yaw'] / 2)
            o.twist.twist.linear.x = float(st.get('vo', st['v']))
            odom_cb(o)
            sim_ang = st['beam0'] + np.arange(len(st['scan'])) * st['inc']
            j = np.clip(np.round((car_ang - sim_ang[0]) / st['inc']).astype(int), 0, len(sim_ang) - 1)
            rr = st['scan'][j].astype(float) + rng.normal(0.0, 0.01, CAR_N)
            rr[rr > 10.0] = np.inf                       # UST-10LX: no returns beyond 10 m
            rr[rng.random(CAR_N) < 0.003] = np.inf       # dropouts
            if a.self_returns > 0 and rng.random() < a.self_returns:     # our detection box on the right rear
                m = (car_ang >= np.radians(-130)) & (car_ang <= np.radians(-50)) & (rng.random(CAR_N) < 0.35)
                rr[m] = rng.uniform(0.22, 0.31, int(m.sum()))
            s = Scan()
            s.header.stamp = float(t)
            s.ranges = list(rr)
            n0 = len(drive_pub.msgs)
            scan_cb(s)
            return drive_pub.msgs[-1] if len(drive_pub.msgs) > n0 else None

        if a.paired:
            rng = np.random.default_rng(a.seed * 1000 + r)
        pa.send(dict(cmd='reset', reseed=(a.seed * 1000 + r) if a.paired else None))
        st = pa.recv()
        # localize at the start: click the true pose (as the team does at the grid), wait for the background start search
        t = 0.0
        feed(st, t)
        click = AR._msg(header=AR._msg(frame_id='sim_click'), pose=AR._msg(pose=AR._msg(
            position=AR._msg(x=st['x'] + LXO * math.cos(st['yaw']), y=st['y'] + LXO * math.sin(st['yaw']), z=0.0),
            orientation=AR._msg(x=0.0, y=0.0, z=math.sin(st['yaw'] / 2), w=math.cos(st['yaw'] / 2)))))()
        node.subs['initialpose'](click)
        w0 = time.perf_counter()
        while time.perf_counter() - w0 < 30.0:
            t += dt
            d = feed(st, t)
            if d is not None:
                break
            time.sleep(0.02)
        if d is None:
            results.append(dict(run=r, error='no localization in 30 s'))
            continue
        rel_t = None
        if os.environ.get('SIM_START_TELEOP') == '1':
            # (12/17 fast release) the car standing on the grid is held by the keyboard (s) for 1 s, then released (r) at the
            # start: the node gets the release; with fast_release the mux ack comes 2 ms later, else the mux passes /drive 0.2 s
            # after the last /teleop (below: commands before node.handoverAt() are not executed, as in the mux)
            mod.TELEOP_HOLD = 0.25
            for _ in range(int(1.0 / dt)):
                t += dt
                clock.now, clock.t_call = float(t), time.perf_counter()
                node.teleopCallback(None)
                dd = feed(st, t)
                d = dd if dd is not None else d
            clock.now, clock.t_call = float(t), time.perf_counter()
            Hd = AR._msg(stamp=0.0, frame_id='')
            node.teleopReleaseCallback(Hd(frame_id=f'release {r + 1}'))
            rel_t = float(t)
            if bool(params.get('fast_release')):
                clock.now = float(t) + 0.002
                node.muxAckCallback(Hd(frame_id=f'release {r + 1}'))
            d = None
        pa.send(dict(cmd='go'))
        pa.recv()
        steer_cmd, speed_cmd = 0.0, 0.0
        tr = []
        pcdbg, ppdbg = [], []
        k = 0
        t_start = t
        max_t = a.laps * 16.0 + 10.0 + (hs['dur'] if hs else 0.0)
        done = False
        last = None
        wall0 = time.perf_counter()
        nd_run_, gaps60_, wmin_ = 0, 0, 9.0
        while not done and (t - t_start) < max_t:
            if params.get('loc_async'):               # car timing: the localization thread runs in real time -> pace the loop
                lag = (t - t_start) - (time.perf_counter() - wall0)
                if lag > 0:
                    time.sleep(lag)
            if d is not None:
                steer_cmd, speed_cmd = float(d.drive.steering_angle), float(d.drive.speed)
            if rel_t is not None:
                ho_ = node.handoverAt()
                if ho_ is not None and clock.monotonic() < ho_:
                    steer_cmd, speed_cmd = 0.0, 0.0         # (12/17) the mux still gives the car to the keyboard (stop)
            if hs is not None:
                hold_tick(hs, st, t - t_start, node, clock, t)
                if hs['state'] == 'on' and hs.get('standing'):
                    steer_cmd, speed_cmd = 0.0, 0.0         # the keyboard holds the car (mux): the node's command is not executed
            g = node.prim.cmd_gain[0] if steer_cmd > 0 else node.prim.cmd_gain[1]
            sg = node.gain_left if steer_cmd > 0 else node.gain_right
            x = float(np.clip(steer_cmd / (node.prim.args.max_steer * g * sg), -1.0, 1.0))
            vp = float(node.car_to_policy_speed(speed_cmd))
            s_ = float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))
            pa.send(dict(cmd='step', a=[x, s_]))
            st = pa.recv()
            t += dt
            k += 1
            row = rows[-1] if rows else {}
            tr.append((t - t_start, st['x'], st['y'], st['v'], st['s'], st['gap'] if st['opp']['on'] else np.nan,
                       st['opp']['v'] if st['opp']['on'] else np.nan, st['opp']['x'], st['opp']['y'], speed_cmd, steer_cmd,
                       {'GB': 0, 'TRAIL': 1, 'OT': 2}.get(row.get('mode'), -1) if row.get('valid') else -1,
                       row.get('v_cap') if row.get('v_cap') is not None else np.nan,
                       row.get('act_v_before') if row.get('act_v_before') is not None else np.nan,
                       row.get('act_v_after') if row.get('act_v_after') is not None else np.nan,
                       row.get('opp_vs') if row.get('opp_vs') is not None else np.nan,
                       row.get('gap') if row.get('gap') is not None else np.nan,
                       row.get('opp_id') if row.get('opp_id') is not None else -1,
                       int(row.get('n_tracks') or 0), int(st['contact']), st['lap_count'],
                       row.get('opp_d') if row.get('opp_d') is not None else np.nan, st['opp']['d'] if st['opp']['on'] else np.nan,
                       float(row.get('ego_d') or np.nan) if row.get('valid') else np.nan))
            last = st
            if os.environ.get('SIM_PP_DBG'):         # (12/17 P49) steering-source trace: Stanley / straight clamp / hand-back per step
                ppd_ = getattr(node, 'pp_dbg', None) or (np.nan, np.nan, np.nan, False, False)
                hbr_ = getattr(node, 'hb_ramp', None)
                ppdbg.append([t - t_start, st['x'], st['y'], st['yaw'], st['v'], st['s'], steer_cmd, speed_cmd,
                              float(getattr(node, 'trail_pp_hits', 0)), float(getattr(node, 'h2h_straight_hits', 0)),
                              float(ppd_[0]), float(ppd_[1]), float(ppd_[2]), float(bool(ppd_[3])), float(bool(ppd_[4])),
                              float(bool(getattr(node, 'pps_latch', False))), float(bool(getattr(node, 'hb_ok', True))),
                              float(getattr(node, 'hb_n', 0)), float(hbr_[0]) if hbr_ else np.nan,
                              float(row.get('v_cap')) if row.get('v_cap') is not None else np.nan,
                              {'GB': 0, 'TRAIL': 1, 'OT': 2}.get(row.get('mode'), -1),
                              float(row.get('ego_d') or np.nan) if row.get('valid') else np.nan, float(st.get('steer', np.nan))]
                             + [float(v_) for _, v_ in (list(getattr(node, 'sdbg', []) or []) + [('x', np.nan)] * 8)[:8]])
            if os.environ.get('PC_DEBUG'):            # (12/16) passage-controller debug trace (default off)
                pp = getattr(node, 'pc_pose', None); pr = getattr(node, 'pc_dbg', {}) or {}
                pcdbg.append([t - t_start, st['x'], st['y'], st['yaw'], st['v'], st['steer'], st['s'], steer_cmd, speed_cmd,
                              pp[0] if pp else np.nan, pp[1] if pp else np.nan, pp[2] if pp else np.nan,
                              pr.get('raw', (np.nan,) * 3)[0], pr.get('raw', (np.nan,) * 3)[1], pr.get('raw', (np.nan,) * 3)[2],
                              float(pr.get('okA', np.nan)), float(getattr(node, 'pc_hits', 0)), float(pr.get('ey', np.nan)),
                              float(pr.get('epsi', np.nan)), float(pr.get('delta', np.nan)), float(pr.get('v_t', np.nan)),
                              float(pr.get('engaged', 0))])
            if st['done']:
                done = True
                break
            d = feed(st, t)
            nd_run_ = nd_run_ + 1 if d is None else 0              # (12/17 h2h-verify) /drive gaps > 60 ms (2+ scans without one)
            gaps60_ += int(nd_run_ == 2)
            wmin_ = min(wmin_, fp_clear(st))
        T = np.array(tr, dtype=float)
        if zt is not None:
            np.save(os.path.join(out_dir, f'{a.tag}_{a.scenario}_z_run{r}.npy'), np.array(zt, dtype=float))
        if os.environ.get('PC_DEBUG'):
            np.save(os.path.join(out_dir, f'{a.tag}_pcdbg_run{r}.npy'), np.array(pcdbg, dtype=float))
        if os.environ.get('SIM_PP_DBG'):
            np.save(os.path.join(out_dir, f'{a.tag}_ppdbg_run{r}.npy'), np.array(ppdbg, dtype=float))
        res = summarize(T, last, dt, L, a.scenario, done)
        from collections import Counter              # why no overtake: state-machine reasons while trailing
        cu = Counter(str(rw.get('reason') or 'none') for rw in rows if rw.get('mode') == 'TRAIL' and rw.get('ego_s') is not None
                     and UPPER[0] <= float(rw['ego_s']) <= UPPER[1])
        ca = Counter(str(rw.get('reason') or 'none') for rw in rows if rw.get('mode') == 'TRAIL')
        res['trail_reasons_upper'] = dict(cu.most_common(6))
        res['trail_reasons_all'] = dict(ca.most_common(6))
        res['node_n'] = {k_: int(getattr(node, k_, 0) or 0) for k_ in ('h2h_straight_hits', 'trail_pp_hits', 'h2h_stop_gentle_n',
                                                                         'h2h_mid_release_n', 'tc_release_n', 'pps_release_n', 'rma_hold_n',
                                                                         's2_trim_hits', 's2_trim_n', 'loop_trim_hits', 'loop_trim_n', 'launch_hits',
                                                                         'steer_lead_hits', 'steer_lead_n', 'ab_seg')}
        res['node_n'].update({k_: int(getattr(node, k_, 0) or 0) for k_ in ('vs_hits', 'vs_big', 'hb_hold_n', 'hb_ramp_hits',
                                                                             'h2h_static_hold_n', 'h2h_lost_hold_n', 'race_restart_pp_n', 'race_wall_soft_n')})   # (12/16 P32) VESC brake shaper
        res['drive_gaps60'], res['wall_min'] = gaps60_, round(float(wmin_), 3)
        if hs is not None:
            res['hold'] = dict(kind=hs['kind'], s_on=hs['s_on'], t_on=hs['t_on'], s_off=hs['s_off'], t_off=hs['t_off'])
        res.update(run=r, seed=a.seed, steps=k, h2h_stats=dict(trail_trig=node.h2h.stats['trail_trig'], ot_trig=node.h2h.stats['ot_trig'],
                                                               modes={str(kk): int(v) for kk, v in node.h2h.stats['modes'].items()}),
                   loc_valid=float(node.carpv.n_valid / max(node.carpv.n, 1)))
        results.append(res)
        traces.append(T)
        print(f"[{a.tag} {a.scenario} run {r}] " + ', '.join(f'{kk} {v}' for kk, v in res.items() if kk not in ('first_det', 'approach', 'phantom_events', 'h2h_stats', 'trail_reasons_all')), flush=True)
        try:
            node.h2h.close()
        except Exception:      # noqa: BLE001
            pass
    pa.send(dict(cmd='quit'))
    pa.recv()
    proc.join(5)
    base = os.path.join(out_dir, f'{a.tag}_{a.scenario}')
    json.dump(results, open(base + '.json', 'w'), indent=1, default=float)
    np.savez_compressed(base + '.npz', **{f'run{i}': T for i, T in enumerate(traces)})
    print(f'-> {base}.json / .npz')
    return results


def run_sit(a):
    '''(12/16) RACE SITUATIONS with scripted events (new code path; run() is unchanged):
       reloc        drive, then the car is put back near the line at a random s with a heading offset (0 / +-15 / +-30 / +-45 deg),
                    held 2 s, released; the node keeps running and the ODOMETRY STAYS CONTINUOUS (carried, wheels still)
       reloc_fresh  same placement, but a fresh node at the new pose + an initial-pose click (team restart)
       rearstart    our car stopped 0.8-2.0 m (centre gap) behind a STOPPED opponent; it leaves after 2 s (half the runs) or 10 s
       modesw       events every ~6 s: cut-in from the side 2-3 m ahead, opponent disappears, opponent stops in the S-complex
       passby       a 1.2-1.4x faster opponent from 3 m behind, held 0.5 m to the side, passes us'''
    import multiprocessing as mp
    out_dir = a.out
    os.makedirs(out_dir, exist_ok=True)
    AR, mod, clock, params = load_node(a.config, a.set, a.h2h_cfg, 'none')
    mod.TELEOP_HOLD = 0.25                 # (run_sit) holds use the keyboard as on the car
    ctx = mp.get_context('spawn')
    pa, pb = ctx.Pipe()
    proc = ctx.Process(target=sim_worker, args=(pb, a.scenario, a.seed, 50), daemon=True)
    proc.start()
    info0 = pa.recv()
    dt, L, line = info0['dt'], info0['L'], info0['line']
    vmid, vhalf = (info0['max_speed'] + info0['min_speed']) / 2.0, (info0['max_speed'] - info0['min_speed']) / 2.0
    rng = np.random.default_rng(a.seed + 2000)
    car_ang = CAR_A0 + np.arange(CAR_N) * CAR_INC
    LXO = 0.17 - float(params.get('laser_x', 0.13))
    Odom = AR._msg(pose=AR._msg(pose=AR._msg(position=AR._msg(x=0.0, y=0.0, z=0.0), orientation=AR._msg(x=0.0, y=0.0, z=0.0, w=1.0))),
                   twist=AR._msg(twist=AR._msg(linear=AR._msg(x=0.0))))
    Scan = AR._msg(header=AR._msg(stamp=0.0), ranges=None, angle_min=float(CAR_A0), angle_increment=float(CAR_INC), range_max=30.0)
    S_LIST = [1.0, 5.0, 7.5, 9.0, 11.0, 13.5, 15.0, 17.0, 22.0, 28.0, 31.0, 34.0, 37.0, 40.0, 43.0, 46.0]
    results = []
    for r in range(a.runs):
        ctx_ = dict(node=None, drive_pub=None, odom_cb=None, scan_cb=None, off=np.zeros(3), rows=[], line=line)
        if a.paired:                                # (12/16) run r starts the same in every config
            rng = np.random.default_rng(a.seed * 1000 + r)

        def new_node():
            node = mod.AgentNode()
            rows = []
            orig_wl = node.h2h.write_log if node.h2h is not None else None
            if orig_wl is not None:
                def wl(before=None, after=None, applied=False, _o=orig_wl, _n=node):
                    if _n.h2h.row is not None:
                        rw = dict(_n.h2h.row)
                        rw.update(act_v_before=before, act_v_after=after, applied=int(bool(applied)))
                        rows.append(rw)
                    _o(before, after, applied)
                node.h2h.write_log = wl
            install_filters(node, a, dt)
            install_ghost(node)
            ctx_.update(node=node, rows=rows, odom_cb=node.subs.get('odom') or node.subs.get(params.get('odom_topic', 'odom')),
                        scan_cb=node.subs[params.get('scan_topic', 'scan')], drive_pub=node.pubs[params.get('drive_topic', 'drive')])

        def odom_pose(st):                 # odometry = OFF transform o true pose (continuous across a carried relocation)
            ox, oy, oth = ctx_['off']
            bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
            c, s_ = math.cos(oth), math.sin(oth)
            return ox + c * bx - s_ * by, oy + s_ * bx + c * by, st['yaw'] + oth

        def feed(st, t, mod=None):
            clock.now, clock.t_call = float(t), time.perf_counter()
            o = Odom()
            x_, y_, yw_ = odom_pose(st)
            o.pose.pose.position.x, o.pose.pose.position.y = x_, y_
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(yw_ / 2), math.cos(yw_ / 2)
            o.twist.twist.linear.x = float(st.get('vo', st['v']))
            ctx_['odom_cb'](o)
            sim_ang = st['beam0'] + np.arange(len(st['scan'])) * st['inc']
            j = np.clip(np.round((car_ang - sim_ang[0]) / st['inc']).astype(int), 0, len(sim_ang) - 1)
            rr = st['scan'][j].astype(float) + rng.normal(0.0, 0.01, CAR_N)
            if mod is not None:
                rr = mod(rr, st)                  # (racecrash) people / occlusion / a lifted LiDAR
            rr[rr > 10.0] = np.inf
            rr[rng.random(CAR_N) < 0.003] = np.inf
            sc = Scan()
            sc.header.stamp = float(t)
            sc.ranges = list(rr)
            n0 = len(ctx_['drive_pub'].msgs)
            ctx_['scan_cb'](sc)
            return ctx_['drive_pub'].msgs[-1] if len(ctx_['drive_pub'].msgs) > n0 else None

        def pose_err(node, st):
            try:
                p = np.asarray(node.carpv.loc.pose, float)
                bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
                return float(math.hypot(p[0] - bx, p[1] - by)), float(abs(wrap(p[2] - st['yaw'])))
            except Exception:      # noqa: BLE001
                return float('nan'), float('nan')

        def trk_n(node, st):        # tracks < 8 m ahead: all, confirmed (detection / confirmation latency)
            try:
                h, e = node.h2h, st['s']
                g = [(((float(tr.x[0]) - e + L / 2) % L) - L / 2, tr.confirmed) for tr in list(h.trk.tracks)]
                return float(sum(0 < a < 8 for a, _ in g)), float(sum(0 < a < 8 and c for a, c in g))
            except Exception:      # noqa: BLE001
                return np.nan, np.nan

        def click(st):
            c = AR._msg(header=AR._msg(frame_id='sim_click'), pose=AR._msg(pose=AR._msg(
                position=AR._msg(x=st['x'] + LXO * math.cos(st['yaw']), y=st['y'] + LXO * math.sin(st['yaw']), z=0.0),
                orientation=AR._msg(x=0.0, y=0.0, z=math.sin(st['yaw'] / 2), w=math.cos(st['yaw'] / 2)))))()
            ctx_['node'].subs['initialpose'](c)

        def hold(st, t, secs, need_drive=False):
            '''feed the standing car for secs (the car does not move); returns t, the first drive msg, time to a valid pose.
            As on the car, the car is held with the keyboard (TELEOP 's': /teleop messages -> the node does not drive / push
            histories) unless HOLD_TELEOP=0; need_drive waits (without teleop) for the node's first drive command.'''
            w0, t0, d, t_valid = time.perf_counter(), t, None, None
            tele = os.environ.get('HOLD_TELEOP', '1') == '1'
            while time.perf_counter() - w0 < max(secs, 0.0) + (30.0 if need_drive else 0.0):
                t += dt
                if tele and time.perf_counter() - w0 < secs:
                    clock.now, clock.t_call = float(t), time.perf_counter()
                    ctx_['node'].teleopCallback(None)
                dd = feed(st, t)
                if dd is not None:
                    d = dd
                if t_valid is None and bool(getattr(ctx_['node'].carpv, 'was_valid', False)):
                    t_valid = t - t0
                if time.perf_counter() - w0 >= secs and (not need_drive or d is not None):
                    break
                time.sleep(0.02)
            return t, d, t_valid

        new_node()
        sc_ = a.scenario
        s0 = float(rng.choice(S_LIST))
        if sc_ == 'slowlead':
            sls_ = [float(q) for q in os.environ.get('SL_STARTS', '').split(',') if q] or SL_STARTS
            s0 = 44.5 if a.lead_v == 'replay2002' else sls_[r % len(sls_)]
        if sc_ == 'passby' and os.environ.get('PB_STARTS'):
            pbl_ = [float(q) for q in os.environ['PB_STARTS'].split(',') if q]
            s0 = pbl_[r % len(pbl_)]
        if sc_ == 'grid':
            s0 = ((0.0 if r % 2 == 0 else L / 2.0) + float(rng.uniform(-1.0, 1.0))) % L
        if sc_ == 'obst':
            ov_ = OBST_SETS[a.obst_set][obst_pick(a, r)]
            s0 = (ov_[0] - a.obst_run_in) % L
        if sc_ == 'person':
            ps_ = [float(q) for q in (os.environ.get('PERSON_S') or '23.5,26.0,12.0,40.0,4.0,30.0,9.5,18.5').split(',')]
            s0 = (ps_[r % len(ps_)] - a.obst_run_in) % L
        if sc_ == 'dropin':
            dsp_ = [float(q) for q in (os.environ.get('DROP_SPAWN') or '14.0,30.0,40.0,2.0').split(',')]
            s0 = dsp_[r % len(dsp_)]
        if sc_ == 'grid2':
            s0 = (L - 0.5 + float(rng.uniform(-0.3, 0.3))) % L
        d_spawn, y_spawn = 0.0, 0.0
        if sc_ == 'strail':
            ss_ = [float(q) for q in (os.environ.get('STRAIL_S0') or '0.5,2.0,3.5,1.0').split(',')]
            s0 = ss_[r % len(ss_)]
        if sc_ == 'offstart':
            os_ = [float(q) for q in (os.environ.get('OFF_S') or '16.5,10.0').split(',')]
            od_ = [float(q) for q in (os.environ.get('OFF_D') or '0.43,-0.4,0.3,-0.5,0.5,-0.3').split(',')]
            oy_ = [float(q) for q in (os.environ.get('OFF_YAW') or '0').split(',')]
            s0, d_spawn = os_[r % len(os_)], od_[(r // len(os_)) % len(od_)]      # every place x every offset
            y_spawn = oy_[(r // (len(os_) * len(od_))) % len(oy_)]
        s_spawn = s0 if (sc_ in ('rearstart', 'grid', 'obst', 'slowlead', 'person', 'dropin', 'grid2', 'strail', 'offstart')
                         or (sc_ == 'passby' and os.environ.get('SP_MODE'))) else float(rng.uniform(0, L))
        if sc_ == 'racecrash' and os.environ.get('RC_CRASH_S'):      # (12/16 21:00) crash inside a window: spawn 6-10 m before it
            w_ = [tuple(float(q) for q in x.split(':')) for x in os.environ['RC_CRASH_S'].split(',')][r % len(os.environ['RC_CRASH_S'].split(','))]
            s_spawn = (w_[0] - float(rng.uniform(6.0, 10.0))) % L
        pa.send(dict(cmd='reset_at', s=s_spawn, d=d_spawn, dyaw_deg=y_spawn, reseed=(a.seed * 1000 + r) if a.paired else None))
        st = pa.recv()
        if sc_ == 'rearstart':
            rsd_ = [float(q) for q in (os.environ.get('RS_D') or '0').split(',')]     # (12/17) the stopped car's lateral offset (beside a wall)
            rsg_ = [float(q) for q in os.environ['RS_GAP'].split(',')] if os.environ.get('RS_GAP') else None     # fixed centre gaps [m]
            g_rs = float(rng.uniform(0.8, 2.0))
            pa.send(dict(cmd='set_opp', gap=rsg_[r % len(rsg_)] if rsg_ else g_rs, d=rsd_[r % len(rsd_)], static=True))
            st = pa.recv()
        if sc_ == 'slowlead' and a.lead_v == 'replay2002':        # a real car (the simulator's opponent body)
            pa.send(dict(cmd='set_opp', gap=2.3, d=0.0, static=False, scale=0.0, v=0.0))
            st = pa.recv()
        elif sc_ == 'slowlead':
            # SL_GAP: the box's start gap (2.5 m; 'standwalk' runs use ~12 m: we arrive at race speed and stop behind it)
            # (12/17 P43) SL_D: the leader's lateral offset [m] from the line (+ left; a slower car OFF our line, side-by-side test)
            sld_ = float(os.environ.get('SL_D', '0') or 0.0)
            pa.send(dict(cmd='set_opp', gap=float(os.environ.get('SL_GAP', '2.5') or 2.5), d=sld_, d_target=sld_, static=False, scale=0.0,
                         v=0.0, bl=float(os.environ.get('SL_BL', '0.45')), bw=float(os.environ.get('SL_BW', '0.30'))))
            st = pa.recv()
        if sc_ == 'hardbrake':                     # (12/16) a moving car 3-6 m ahead (frozen until 'go')
            pa.send(dict(cmd='set_opp', gap=float(rng.uniform(3.0, 6.0)), d=0.0, static=False, scale=float(rng.uniform(0.6, 0.8)), v=0.0))
            st = pa.recv()
        t = 0.0
        feed(st, t)
        click(st)
        t, d, t_valid0 = hold(st, t, 2.0 if sc_ == 'grid' else 1.0, need_drive=True)
        if d is None:
            results.append(dict(run=r, error='no localization in 30 s'))
            continue
        pa.send(dict(cmd='go'))
        pa.recv()
        if sc_ in ('obst', 'person', 'dropin'):
            n0_ = node_counts(ctx_['node'])
            if sc_ == 'obst':
                res = obst_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang)
            elif sc_ == 'person':
                res = person_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang, LXO)
            else:
                res = dropin_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang, LXO)
            n1_ = node_counts(ctx_['node'])
            res['node_d'] = {k_: n1_[k_] - n0_.get(k_, 0) for k_ in n1_}
            results.append(res)
            print(f'[{a.tag} {sc_} run {r}] ' + ', '.join(f'{kk} {vv}' for kk, vv in res.items()), flush=True)
            try:
                if ctx_['node'].h2h is not None:
                    ctx_['node'].h2h.close()
            except Exception:      # noqa: BLE001
                pass
            continue
        if sc_ == 'racecrash':
            n0_ = node_counts(ctx_['node'])
            res = race_crash_episode(a, r, pa, rng, ctx_, feed, odom_pose, pose_err, dt, L, st, t, vmid, vhalf, LXO, car_ang)
            n1_ = node_counts(ctx_['node'])
            res['node_d'] = {k_: n1_[k_] - n0_.get(k_, 0) for k_ in n1_}
            res['t_valid_start'] = None if t_valid0 is None else round(t_valid0, 2)
            results.append(res)
            print(f'[{a.tag} {sc_} run {r}] ' + ', '.join(f'{kk} {vv}' for kk, vv in res.items()), flush=True)
            try:
                if ctx_['node'].h2h is not None:
                    ctx_['node'].h2h.close()
            except Exception:      # noqa: BLE001
                pass
            continue
        ev_t = {'reloc': float(rng.uniform(5.0, 12.0)), 'reloc_fresh': float(rng.uniform(5.0, 12.0))}.get(sc_, None)
        leave_t = (2.0 if r % 2 == 0 else 10.0) if sc_ == 'rearstart' else None
        if sc_ == 'rearstart' and os.environ.get('RS_LEAVE'):       # (12/17) e.g. '30' (the start-gate deadlock check)
            rl_ = [float(q) for q in os.environ['RS_LEAVE'].split(',')]
            leave_t = rl_[r % len(rl_)]
        reloc_info = {}
        events, next_ev = [], 3.0
        dur = {'reloc': ev_t + 2.0 + 14.0 if ev_t else 30.0, 'reloc_fresh': (ev_t or 8.0) + 2.0 + 14.0, 'rearstart': (leave_t or 2) + 20.0,
               'modesw': 45.0, 'passby': 18.0, 'grid': 25.0, 'hardbrake': 40.0,
               'slowlead': 42.0 if a.lead_v == 'replay2002' else 30.0, 'grid2': float(os.environ.get('GRID2_DUR', '58') or 58.0),
               'strail': float(os.environ.get('STRAIL_DUR', '16') or 16.0), 'offstart': float(os.environ.get('OFF_DUR', '8') or 8.0)}[sc_]
        sl_rel = float(os.environ.get('SL_RELEASE', '0') or 0.0) if sc_ == 'slowlead' else 0.0
        if sl_rel > 0:                             # (12/16 P25c) the leader leaves after sl_rel s: free driving for 25 s more
            dur = sl_rel + 25.0
        if sc_ == 'slowlead' and os.environ.get('SL_DUR'):     # (12/17 h2h-verify) long following (2+ min)
            dur = float(os.environ['SL_DUR'])
        sl_done = False
        if sc_ == 'grid2':                         # (12/17) the other car half a lap ahead, both start now
            g2s_ = [float(q) for q in (os.environ.get('GRID2_SCALE') or '0.95,0.85').split(',')]
            pa.send(dict(cmd='set_opp', gap=L / 2.0, d=0.0, static=False, scale=g2s_[r % len(g2s_)], v=0.0))
            st = pa.recv()
            events.append(('opp_scale', g2s_[r % len(g2s_)]))
        if sc_ == 'strail':                        # (12/17) leader ahead, standing start for both
            sg_ = [float(q) for q in (os.environ.get('STRAIL_GAP') or '3:6').split(':')]
            sc2_ = [float(q) for q in (os.environ.get('STRAIL_SCALE') or '0.75,0.85,0.95,0.8,0.9').split(',')]
            pa.send(dict(cmd='set_opp', gap=float(rng.uniform(sg_[0], sg_[-1])), d=0.0, static=False, scale=sc2_[r % len(sc2_)], v=0.0))
            st = pa.recv()
            events.append(('opp_scale', sc2_[r % len(sc2_)]))
        if sc_ == 'passby':
            # (12/17 P44, USER: no yield) PB_D: the passer's side offset [m] (default 0.5, alternating sides); PB_SCALE fixed speed scale;
            # PB_OFF=1: the same start without the passer (lap-loss baseline)
            pbd_ = float(os.environ.get('PB_D', '0.5') or 0.5)
            pbs_ = os.environ.get('PB_SCALE')
            pbk_ = dict(d_target=pbd_ * (1 if r % 2 == 0 else -1)) if os.environ.get('PB_KEEP') else {}   # PB_KEEP=1: it keeps that offset
            spm_ = os.environ.get('SP_MODE')        # (12/17 P46) 'pass' / 'lead': the side-pass opponent (sp_advance)
            if spm_:
                sep_ = tuple(float(q) for q in (os.environ.get('SP_SEP') or '0.6:0.9').split(':'))
                sdl_ = [float(q) for q in (os.environ.get('SP_SIDES') or '1,-1').split(',')]
                spc_ = dict(mode=spm_, sep=sep_, side=sdl_[r % len(sdl_)], scale=float(os.environ.get('SP_SCALE', '1.3')),
                            vc=float(os.environ.get('SP_VC', '2.5')), d_line=float(os.environ.get('SP_DLINE', '0.75')),
                            rate=float(os.environ.get('SP_RATE', '1.2')), acc=float(os.environ.get('SP_ACC', '4.0')))
                pa.send(dict(cmd='sp_set', cfg=spc_))
                pa.recv()
                g0_ = float(os.environ.get('SP_GAP', '-3.0' if spm_ == 'pass' else '5.0'))
                pa.send(dict(cmd='set_opp', gap=g0_, d=spc_['side'] * (sep_[1] if spm_ == 'pass' else spc_['d_line']),
                             scale=1.0, v=float(os.environ.get('SP_V0', '2.0'))))
                events.append(('sidepass', spc_))
            else:
                pa.send(dict(cmd='sp_set', cfg=None))
                pa.recv()
                pa.send(dict(cmd='set_opp', gap=-3.0, d=pbd_ * (1 if r % 2 == 0 else -1),
                             scale=float(pbs_) if pbs_ else float(rng.uniform(1.2, 1.4)), v=2.0, **pbk_))
            st = pa.recv()
            if os.environ.get('PB_OFF'):
                pa.send(dict(cmd='opp_mod', on=False))
                st = pa.recv()
        steer_cmd, speed_cmd = 0.0, 0.0
        T, t_start, wall0, done, crash, contact_any = [], t, time.perf_counter(), False, False, False
        reloc_done = False
        last_drive_t = t
        X = []                                     # (12/17 h2h-verify) per step: wheel speed, no /drive this scan, race state hold
        n0_ = node_counts(ctx_['node'])
        while (t - t_start) < dur:
            if params.get('loc_async'):
                lag = (t - t_start) - (time.perf_counter() - wall0)
                if lag > 0:
                    time.sleep(lag)
            te = t - t_start
            # ---- scripted events
            if sc_ in ('reloc', 'reloc_fresh') and not reloc_done and te >= ev_t:
                s_new = (float(st['s']) - 0.5) % L                                # put back 0.5 m behind where it stopped (marshal relocation)
                dy = [0.0, 15.0, -15.0, 30.0, -30.0, 45.0, -45.0, 30.0][r % 8]     # fixed per run index (paired comparisons)
                dd_ = 0.0
                old = odom_pose(st)
                pa.send(dict(cmd='reset_at', s=s_new, d=dd_, dyaw_deg=dy))
                st = pa.recv()
                # odometry continuity: OFF_new o true_new = OFF_old o true_old (carried, wheels still)
                bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
                oth = old[2] - st['yaw']
                c, s_ = math.cos(oth), math.sin(oth)
                ctx_['off'] = np.array([old[0] - (c * bx - s_ * by), old[1] - (s_ * bx + c * by), oth])
                if sc_ == 'reloc_fresh':
                    ctx_['off'] = np.zeros(3)
                    new_node()
                    feed(st, t)
                    click(st)
                t, d, t_valid = hold(st, t, 2.0, need_drive=(sc_ == 'reloc_fresh'))
                reloc_info = dict(s_new=round(s_new, 1), dyaw=dy, d=round(dd_, 2), t_valid_in_hold=None if t_valid is None else round(t_valid, 2))
                pa.send(dict(cmd='go'))
                pa.recv()
                t_rel = t
                wall0 = time.perf_counter() - (t - t_start)
                reloc_done = True
                te = t - t_start
            if sc_ == 'rearstart' and leave_t is not None and te >= leave_t:
                pa.send(dict(cmd='opp_mod', static=False, scale=float(rng.uniform(0.6, 0.8))))
                st = pa.recv()
                events.append(('opp leaves', round(te, 1)))
                leave_t = None
            if sc_ == 'hardbrake' and st['opp']['on']:
                gb_ = float(st['gap'])
                hb_ = ctx_.setdefault('hb', dict(state='run', t_stand=None))
                if hb_['state'] == 'run' and te >= next_ev and 1.0 < gb_ < 5.0 and float(st['opp']['v']) > 1.0:
                    pa.send(dict(cmd='opp_mod', scale=0.0))
                    st = pa.recv()
                    hb_['state'], hb_['t_stand'] = 'brake', None
                    events.append(('brake', round(te, 1), round(float(st['s']), 1), round(gb_, 2), round(float(st['opp']['v']), 2), round(float(st['v']), 2)))
                elif hb_['state'] == 'brake' and float(st['opp']['v']) < 0.05:
                    hb_['t_stand'] = hb_['t_stand'] if hb_['t_stand'] is not None else te
                    if te - hb_['t_stand'] >= 2.0:
                        pa.send(dict(cmd='opp_mod', scale=float(rng.uniform(0.6, 0.8))))
                        st = pa.recv()
                        hb_['state'] = 'run'
                        events.append(('go', round(te, 1)))
                        next_ev = te + 4.0
            if sl_rel > 0 and not sl_done and te >= sl_rel:
                pa.send(dict(cmd='opp_mod', on=False))
                st = pa.recv()
                sl_done = True
                events.append(('leader gone', round(te, 1), round(float(st['s']), 1)))
            if sc_ == 'modesw' and te >= next_ev:
                kind = ['cutin', 'vanish', 'stop_in_S'][len(events) % 3]
                if kind == 'cutin':
                    side = 0.55 * (1 if rng.random() < 0.5 else -1)
                    pa.send(dict(cmd='set_opp', gap=float(rng.uniform(2.0, 3.0)), d=side, d_target=0.0, scale=float(rng.uniform(0.6, 0.8)),
                                 v=max(float(st['v']) * 0.7, 0.5)))
                elif kind == 'vanish':
                    pa.send(dict(cmd='opp_mod', on=False))
                else:                                       # a car stops ahead: placed where it is visible / stoppable (v^2/8 + 3 m)
                    pa.send(dict(cmd='set_opp', gap=max(3.0, float(st['v']) ** 2 / 8.0 + 3.0), d=0.0, static=True))
                st = pa.recv()
                events.append((kind, round(te, 1), round(float(st['s']), 1)))
                next_ev = te + 6.0
                if kind == 'stop_in_S':
                    next_ev = te + 4.0
            if sc_ == 'modesw' and events and events[-1][0] == 'stop_in_S' and te >= events[-1][1] + 3.5 and not any(e[0] == 'go' and e[1] > events[-1][1] for e in events):
                pa.send(dict(cmd='opp_mod', static=False, scale=0.7))
                st = pa.recv()
                events.append(('go', round(te, 1)))
            if d is not None:
                steer_cmd, speed_cmd = float(d.drive.steering_angle), float(d.drive.speed)
                last_drive_t = t
            elif t - last_drive_t > 0.1:                          # car: drive_watchdog sends 0 m/s when /drive stops
                speed_cmd = 0.0
            node = ctx_['node']
            g = node.prim.cmd_gain[0] if steer_cmd > 0 else node.prim.cmd_gain[1]
            sg = node.gain_left if steer_cmd > 0 else node.gain_right
            x = float(np.clip(steer_cmd / (node.prim.args.max_steer * g * sg), -1.0, 1.0))
            vp = float(node.car_to_policy_speed(speed_cmd))
            s_v = float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))
            pa.send(dict(cmd='step', a=[x, s_v], o_vc=lead_speed(a.lead_v, te) if sc_ == 'slowlead' else None))
            st = pa.recv()
            t += dt
            rows = ctx_['rows']
            row = rows[-1] if rows else {}
            contact_any |= bool(st['contact'])
            X.append((float(st.get('vo', st['v'])), float(d is None),
                      float(getattr(getattr(node, 'race', None), 'state', 'drive') == 'hold'), float(fp_clear(st, LXO))))
            T.append((t - t_start, st['x'], st['y'], st['v'], st['s'], st['gap'] if st['opp']['on'] else np.nan, speed_cmd, steer_cmd,
                      {'GB': 0, 'TRAIL': 1, 'OT': 2}.get(row.get('mode'), -1), row.get('v_cap') if row.get('v_cap') is not None else np.nan,
                      float(bool(getattr(node.carpv, 'was_valid', False))), int(st['contact']), st['opp']['d'] if st['opp']['on'] else np.nan,
                      *pose_err(node, st), *trk_n(node, st), st['opp']['v'] if st['opp']['on'] else np.nan,
                      float(bool(getattr(getattr(node, 'h2h', None), 'follow_on', False))),
                      float(st['opp'].get('fd', np.nan)) if st['opp']['on'] else np.nan))     # last: footprint free distance to the opponent
            if st['done']:
                done = True
                crash = not st['success']
                break
            d = feed(st, t)
        T = np.array(T, dtype=float)
        res = dict(run=r, scenario=sc_, seed=a.seed, s0=round(s0, 1), sim_time=round(float(T[-1, 0]), 1) if len(T) else 0.0,
                   crash=bool(crash), contact=bool(contact_any), events=events, t_valid_start=None if t_valid0 is None else round(t_valid0, 2))
        res.update(reloc_info)
        try:                                       # (12/17 h2h-verify) VESC-risk onsets, /drive gaps, swerves, wall clearance, node counters
            res.update(step_metrics(T, X, dt, L, line, t_from=float(os.environ.get('METRIC_FROM', '0') or 0.0)))
            n1_ = node_counts(ctx_['node'])
            res['node_d'] = {k_: n1_[k_] - n0_.get(k_, 0) for k_ in n1_}
        except Exception as e_:      # noqa: BLE001
            res['metrics_err'] = repr(e_)
        if len(T):
            v = T[:, 3]
            acc = np.diff(v) / dt
            acc = acc[np.abs(acc) < 20.0]                    # the relocation step is a teleport, not a deceleration
            res['max_decel'] = round(float(-acc.min()), 2) if len(acc) else 0.0
            Tm = T[:-1] if (crash and len(T) > 1) else T     # the row after a crash is the sim's auto-reset state, not a pose error
            ev_ = Tm[:, 13]
            vm = Tm[:, 10] > 0.5
            res['pose_err_valid_p95'] = round(float(np.nanpercentile(ev_[vm], 95)), 3) if vm.any() else None
            res['pose_err_valid_max'] = round(float(np.nanmax(ev_[vm])), 3) if vm.any() else None
            res['loc_valid'] = round(float(T[:, 10].mean()), 3)
            res['dist'] = round(float(np.sum(np.hypot(np.diff(T[:, 1]), np.diff(T[:, 2])))), 1)
            if crash:
                j = max(len(T) - 2, 0)
                res['crash_s'] = round(float(T[j, 4]), 1)
                res['crash_v'] = round(float(T[j, 3]), 2)
                res['crash_kind'] = 'contact' if contact_any else 'wall'
            cap = T[:, 9]
            zc = np.isfinite(cap) & (cap < 0.5)
            res['stopgo_toggles'] = int(np.sum(np.diff(zc.astype(int)) != 0))
            big_drop = (np.diff(T[:, 6]) < -0.8) & (v[1:] > 0.3)
            res['cmd_drops_moving'] = int(big_drop.sum())
            gap = T[:, 5]
            ah = np.isfinite(gap) & (gap > 0)
            res['min_gap_ahead'] = round(float(gap[ah].min()), 2) if ah.any() else None
            res['t_trail'] = round(float(np.sum(T[:, 8] == 1) * dt), 1)
            if sc_ in ('reloc', 'reloc_fresh') and reloc_done:
                after = T[:, 0] >= (t_rel - t_start)
                va = T[after, 10]
                k_ = np.where(va > 0.5)[0]
                res['t_valid_after_release'] = round(float(k_[0] * dt), 2) if len(k_) else None
                res['dist_after_reloc'] = round(float(np.sum(np.hypot(np.diff(T[after, 1]), np.diff(T[after, 2])))), 1)
                res['loc_valid_after'] = round(float(va.mean()), 3) if len(va) else None
                ea = T[after, 13]
                good = np.where(ea < 0.15)[0]
                res['t_pose_ok_after'] = round(float(good[0] * dt), 2) if len(good) else None
                res['pose_err_after_max_while_valid'] = round(float(np.nanmax(np.where(va > 0.5, ea, np.nan))), 3) if (va > 0.5).any() else None
            if sc_ == 'rearstart':
                k_ = np.where(v > 0.3)[0]
                res['t_first_move'] = round(float(T[k_[0], 0]), 2) if len(k_) else None
            if sc_ == 'hardbrake':                         # per brake event: min centre gap / min ego speed at that moment within 5 s
                bm = []
                for e in events:
                    if e[0] == 'brake':
                        w_ = (T[:, 0] >= e[1]) & (T[:, 0] <= e[1] + 5.0) & np.isfinite(gap)
                        if w_.any():
                            bm.append(round(float(gap[w_].min()), 2))
                res['brake_min_gaps'] = bm
                res['n_brakes'] = len(bm)
            if sc_ == 'slowlead':                          # (12/16 20:20) following quality behind a slow leader
                vo_ = T[:, 17]
                mv = np.isfinite(vo_) & (vo_ > 0.3)
                stops, was_moving = 0, False
                for k_ in range(len(T)):
                    if v[k_] > 0.4:
                        was_moving = True
                    elif v[k_] < 0.15 and was_moving:
                        was_moving = False
                        if mv[k_]:
                            stops += 1
                res['stops_leader_moving'] = stops
                res['stops_per_min'] = round(stops / max(float(T[-1, 0]), 1e-3) * 60.0, 2)
                fo = mv & np.isfinite(gap) & (gap > 0) & (gap < 6.0) & (T[:, 0] > 5.0)
                res['gap_mean'] = round(float(gap[fo].mean()), 2) if fo.any() else None
                res['gap_std'] = round(float(gap[fo].std()), 2) if fo.any() else None
                res['dv_rms'] = round(float(np.sqrt(np.mean((v[fo] - vo_[fo]) ** 2))), 2) if fo.any() else None
                cm_ = T[:, 6]
                n3 = int(round(0.3 / dt))
                lsb = 0
                k_ = 0
                while k_ < len(T) - n3:          # P22 trigger: command drop >= 1.0 m/s within 0.3 s at 1.5-5.5 m/s (and >= 0.5 at 0.5-3.4)
                    dd_ = cm_[k_] - cm_[k_ + 1:k_ + n3 + 1].min()
                    if (dd_ >= 1.0 and 1.5 <= v[k_] <= 5.5) or (dd_ >= 0.5 and 0.5 <= v[k_] <= 3.4):
                        lsb += 1
                        k_ += n3
                    k_ += 1
                res['low_speed_brakes'] = lsb
                # (12/16 20:45, P27) restart: the leader starts walking ('standwalk:T:V') or leaves (SL_RELEASE) at t_go; we stood
                # before it -> seconds until our wheels pass 0.5 m/s again (None = never: the car stood to the end)
                t_go = sl_rel if sl_rel > 0 else (float(a.lead_v.split(':')[1]) if a.lead_v.startswith('standwalk') else None)
                if t_go is not None:
                    stood = (T[:, 0] < t_go + 0.5) & (v < 0.1) & (T[:, 0] > 2.0)
                    res['stood_before_go'] = bool(stood.any())
                    w_go = (T[:, 0] >= t_go) & (v > 0.5)
                    res['restart_delay'] = round(float(T[w_go, 0][0] - t_go), 2) if w_go.any() else None
                    res['dist_after_go'] = round(float(np.sum(np.hypot(np.diff(T[T[:, 0] >= t_go, 1]), np.diff(T[T[:, 0] >= t_go, 2])))), 1) \
                        if (T[:, 0] >= t_go).sum() > 1 else 0.0
                res['follow_share'] = round(float(np.mean(T[fo, 18])), 2) if fo.any() else None
                stp = (v < 0.1) & np.isfinite(gap) & (gap > 0) & (gap < 4.0)
                bl_ = float(st['opp'].get('bl', 0.5))
                res['min_gap_stopped'] = round(float(gap[stp].min()), 2) if stp.any() else None
                res['min_clear_stopped'] = round(float(gap[stp].min()) - 0.335 - 0.5 * bl_, 2) if stp.any() else None   # body gap (ego front 0.335 m)
                res['min_clear'] = round(float(gap[ah].min()) - 0.335 - 0.5 * bl_, 2) if ah.any() else None
                if sl_rel > 0:                             # free driving after the leader left: wall crash, line deviation, speed
                    af = T[:, 0] >= sl_rel
                    Pl = np.asarray(line, float)[:, :2]
                    dmin = np.array([np.min(np.hypot(Pl[:, 0] - x_, Pl[:, 1] - y_)) for x_, y_ in T[af, 1:3]]) if af.any() else np.zeros(0)
                    res['post_crash'] = bool(crash and len(T) and T[-1, 0] >= sl_rel)
                    res['post_dmax'] = round(float(dmin.max()), 2) if len(dmin) else None
                    res['post_dp90'] = round(float(np.percentile(dmin, 90)), 2) if len(dmin) else None
                    res['post_dist'] = round(float(np.sum(np.hypot(np.diff(T[af, 1]), np.diff(T[af, 2])))), 1) if af.sum() > 1 else 0.0
                res['dist'] = round(float(np.sum(np.hypot(np.diff(T[:, 1]), np.diff(T[:, 2])))), 1)
            if sc_ == 'passby':
                od = T[:, 12]
                res['passed'] = bool(np.isfinite(gap).any() and np.nanmin(gap) < -0.0 and np.nanmax(gap) > 0.5)
        try:                                       # PF work done vs simulated time (loc_async starves under CPU load)
            stt = dict(getattr(ctx_['node'].carpv.loc, 'stats', {}) or {})
            res['pf_stats'] = {k: int(v) for k, v in stt.items() if isinstance(v, (int, float))}
            res['pf_steps_per_s'] = round(int(stt.get('steps', 0)) / max(res['sim_time'], 1e-3), 1)
        except Exception:      # noqa: BLE001
            pass
        if len(T):
            big = np.where((T[:-1] if (crash and len(T) > 1) else T)[:, 13] > 1.0)[0]
            res['first_big_pose_err'] = None if not len(big) else dict(t=round(float(T[big[0], 0]), 2), s=round(float(T[big[0], 4]), 1),
                                                                        err=round(float(T[big[0], 13]), 2), valid=int(T[big[0], 10]))
        np.save(os.path.join(out_dir, f'{a.tag}_{sc_}_run{r}.npy'), T)       # t x y v s gap cmd_v cmd_st mode cap valid contact o_d err_xy err_yaw
        results.append(res)
        print(f'[{a.tag} {sc_} run {r}] ' + ', '.join(f'{kk} {vv}' for kk, vv in res.items()), flush=True)
        try:
            if ctx_['node'].h2h is not None:
                ctx_['node'].h2h.close()
        except Exception:      # noqa: BLE001
            pass
    pa.send(dict(cmd='quit'))
    pa.recv()
    proc.join(5)
    base = os.path.join(out_dir, f'{a.tag}_{a.scenario}')
    json.dump(results, open(base + '.json', 'w'), indent=1, default=float)
    print(f'-> {base}.json')
    return results


_CM = {}


def course_map():
    '''(12/17) the SIMULATOR's walls (today's) as a CourseMap, cached'''
    if 'cm' not in _CM:
        from utils.h2h.detect import CourseMap
        _CM['cm'] = CourseMap(TRACK)
    return _CM['cm']


def fp_clear(st, LXO=0.04):
    '''(12/17) ego footprint (the sim's rectangle: rear, front, half width; corners + side mid-points) -> min signed distance to
    today's walls [m] (< 0 = inside a wall)'''
    try:
        rr_, fr_, hw_ = st['rect']
        fx = np.array([-rr_, -rr_, fr_, fr_, 0.5 * (fr_ - rr_), 0.5 * (fr_ - rr_), fr_])
        fy = np.array([-hw_, hw_, -hw_, hw_, -hw_, hw_, 0.0])
        c, s_ = math.cos(st['yaw']), math.sin(st['yaw'])
        px, py = st['x'] + fx * c - fy * s_, st['y'] + fx * s_ + fy * c
        return float(np.min(course_map().signed(px, py)[0]))
    except Exception:      # noqa: BLE001
        return float('nan')


def node_counts(node):
    '''(12/17) node counters for per-run deltas'''
    out = {k_: int(getattr(node, k_, 0) or 0) for k_ in ('vs_hits', 'vs_big', 'h2h_straight_hits', 'trail_pp_hits', 'rma_hold_n',
                                                          'pps_release_n', 'h2h_stop_gentle_n', 'h2h_static_hold_n', 'race_inhibit_n',
                                                          'h2h_lost_hold_n', 'h2h_mid_release_n', 'hb_hold_n', 'hb_ramp_hits',
                                                          'tc_release_n', 'start_align_n', 'race_push_n', 'race_wall_n', 'race_wall_hold_n', 'race_wall_esc_n', 'race_wall_soft_n', 'race_restart_pp_n', 'h2h_kick_block_n',
                                                          'mask_n', 'mask_beams', 'ghost_inj', 'blip_rel_n', 'tc_release_n', 'hb_hold_n', 'straight_pp_n', 'pp_guard_n')}
    hh_ = getattr(node, 'h2h', None)
    if hh_ is not None and getattr(hh_, 'trk', None) is not None:
        out['see_del'] = int(getattr(hh_.trk, 'n_see', 0) or 0)       # (12/17 A19) see-through deletions
    R = getattr(node, 'race', None)
    if R is not None:
        out.update(race_holds=int(R.n_hold), race_restarts=int(R.n_restart))
    return out


def line_curv(line):
    P = np.asarray(line, float)[:, :2]
    d = np.diff(np.vstack([P, P[:1]]), axis=0)
    h = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    ds = np.hypot(d[:, 0], d[:, 1])
    k = np.gradient(h) / np.maximum(ds, 1e-3)
    return np.convolve(np.r_[k[-3:], k, k[:3]], np.ones(5) / 5.0, 'same')[3:-3]


def step_metrics(T, X, dt, L, line, t_from=0.0):
    '''(12/17 h2h-verify) per run from the generic run_sit trace T (t x y v s gap cmd_v cmd_st mode cap valid ...) + X (wheel v,
    no-drive, race hold, footprint wall clearance):
      vrisk_onsets   brake onsets (command < wheel - 0.3) with the wheel < 4.5 m/s where the command goes > 1.0 m/s below the wheel
                     within 0.2 s (the VESC fault-4 pattern)
      drive_gaps60   scans without a /drive in a row making a > 60 ms gap (2+ missing scans)
      swerves        steering episodes (>= 0.1 s) more than 0.15 rad off the race line's own angle on a straight (|k| < 0.15 1 m
                     back .. 3 m ahead) at > 1 m/s
      wall_min       min footprint clearance to today's walls [m]; wall_near10 steps under 0.10 m'''
    out = {}
    if not len(T) or not len(X):
        return out
    X = np.asarray(X, float)
    n = min(len(T), len(X))
    T, X = T[:n], X[:n]
    m0 = T[:, 0] >= t_from
    vo, cmd = X[:, 0], T[:, 6]
    k_ = 0
    ons, risk = 0, 0
    nb = int(round(0.2 / dt))
    while k_ < n - 1:
        if cmd[k_ + 1] < vo[k_ + 1] - 0.3 and not cmd[k_] < vo[k_] - 0.3 and 0.3 < vo[k_ + 1] < 4.5 and m0[k_]:
            ons += 1
            w_ = slice(k_ + 1, min(k_ + 1 + nb, n))
            if float(np.min(cmd[w_] - vo[w_])) < -1.0:
                risk += 1
            k_ += nb
        k_ += 1
    out['brake_onsets'], out['vrisk_onsets'] = ons, risk
    nd = X[:, 1] > 0.5
    g = 0
    run_ = 0
    for q in nd:
        if q:
            run_ += 1
        else:
            if run_ >= 2:
                g += 1
            run_ = 0
    out['drive_gaps60'] = g
    out['nodrive_share'] = round(float(nd.mean()), 3)
    ks = line_curv(line)
    nl = len(ks)
    ds_ = L / nl
    idx = (np.round(T[:, 4] / ds_).astype(int)) % nl
    win = np.arange(-int(round(1.0 / ds_)), int(round(3.0 / ds_)) + 1)
    kmax = np.max(np.abs(ks[(idx[:, None] + win[None, :]) % nl]), axis=1)
    dev = np.abs(T[:, 7] - np.arctan(0.33 * ks[idx]))
    sw = (kmax < 0.15) & (T[:, 3] > 1.0) & (dev > 0.15) & m0
    e, run_ = 0, 0
    for q in sw:
        if q:
            run_ += 1
        else:
            if run_ >= int(round(0.1 / dt)):
                e += 1
            run_ = 0
    out['swerves'] = e
    out['steer_dev_straight_max'] = round(float(np.max(np.where((kmax < 0.15) & (T[:, 3] > 1.0) & m0, dev, 0.0))), 3)
    wc = X[:, 3]
    wcm = wc[m0 & np.isfinite(wc)]
    out['wall_min'] = round(float(wcm.min()), 3) if len(wcm) else None
    out['wall_near10'] = int(np.sum(wcm < 0.10))
    out['race_hold_t'] = round(float(np.sum(X[m0, 2] > 0.5) * dt), 2)
    out['loc_invalid_t'] = round(float(np.sum(T[m0, 10] < 0.5) * dt), 2)
    wraps = np.where(np.diff(T[:, 4]) < -L / 2)[0]
    if len(wraps) > 1:
        out['lap_times'] = [round(float(x), 2) for x in np.diff(T[wraps, 0])]
    return out


def legs_scan_mod(legs_fn, LXO, car_ang):
    '''(12/17) scan modifier: circles (cx, cy, r) from legs_fn(st) hit by the beams (LiDAR at base + 0.13 m)'''
    def f(rr, st):
        circ = legs_fn(st)
        if not circ:
            return rr
        yw = st['yaw']
        bx, by = st['x'] + LXO * math.cos(yw), st['y'] + LXO * math.sin(yw)
        lx, ly = bx + 0.13 * math.cos(yw), by + 0.13 * math.sin(yw)
        ux, uy = np.cos(car_ang + yw), np.sin(car_ang + yw)
        for cx, cy, rad in circ:
            px, py = cx - lx, cy - ly
            tproj = ux * px + uy * py
            d2 = px * px + py * py - tproj * tproj
            hit = (tproj > 0) & (d2 < rad * rad)
            tt = tproj - np.sqrt(np.maximum(rad * rad - d2, 0.0))
            rr = np.where(hit & (tt < rr), tt, rr)
        return rr
    return f


def line_pose(line, L, s, d):
    n = len(line)
    i = int(round(s / (L / n))) % n
    j = (i + 1) % n
    h = math.atan2(line[j, 1] - line[i, 1], line[j, 0] - line[i, 0])
    return line[i, 0] - math.sin(h) * d, line[i, 1] + math.cos(h) * d, h


def drive_step(node, pa, cmd, vmid, vhalf, extra=None):
    sc_, sp_ = cmd
    g_ = node.prim.cmd_gain[0] if sc_ > 0 else node.prim.cmd_gain[1]
    sg = node.gain_left if sc_ > 0 else node.gain_right
    x_ = float(np.clip(sc_ / (node.prim.args.max_steer * g_ * sg), -1.0, 1.0))
    vp = float(node.car_to_policy_speed(sp_))
    m = dict(cmd='step', a=[x_, float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))])
    if extra:
        m.update(extra)
    pa.send(m)
    return pa.recv()


def person_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang, LXO):
    '''(12/17 h2h-verify) a PERSON (two legs) at s_p: PERSON_D (default 0.45) m off the race line (side cycled +, - per pass over
    PERSON_S), or (PERSON_WALK=v > 0) walking from there onto the line at v m/s once we are PERSON_TRIG (8) m away; on the line
    the walker stays until we stood 2 s, then walks off (PERSON_GONE=1: gone). Legs = LiDAR only (no sim body): hit = a leg
    inside our footprint.'''
    node = ctx_['node']
    ps_ = [float(q) for q in (os.environ.get('PERSON_S') or '23.5,26.0,12.0,40.0,4.0,30.0,9.5,18.5').split(',')]
    s_p = ps_[r % len(ps_)]
    side = 1.0 if (r // len(ps_)) % 2 == 0 else -1.0
    if os.environ.get('PERSON_SIDE'):
        side = float(os.environ['PERSON_SIDE']) * (1.0 if r % 2 == 0 else -1.0)
    d0 = side * float(os.environ.get('PERSON_D', '0.45') or 0.45)
    walk = float(os.environ.get('PERSON_WALK', '0') or 0.0)
    trig = float(os.environ.get('PERSON_TRIG', '8') or 8.0)
    hp = line_pose(line, L, s_p, 0.0)[2]
    ref = os.environ.get('OBST_REF') == '1'
    P = dict(d=d0, walking=False, done=False, leave=False)

    def legs(st_):
        if ref or P['done']:
            return []
        cx, cy = line_pose(line, L, s_p, P['d'])[:2]
        return [(cx + 0.1 * math.cos(hp), cy + 0.1 * math.sin(hp), 0.06), (cx - 0.1 * math.cos(hp), cy - 0.1 * math.sin(hp), 0.06)]
    mod = legs_scan_mod(legs, LXO, car_ang)
    res = dict(run=r, scenario='person', s_p=s_p, d0=round(d0, 2), walk=walk, ref=ref)
    t0, wall0 = t, time.perf_counter()
    cmd, d = (0.0, 0.0), None
    T = []
    hit, crash, t_cap0, v_cap_min = False, False, None, None
    t_stop, stop_clear, t_go = None, None, None
    still = 0.0
    while t - t0 < 40.0:
        lag = (t - t0) - (time.perf_counter() - wall0)
        if lag > 0:
            time.sleep(lag)
        if d is not None:
            cmd = (float(d.drive.steering_angle), float(d.drive.speed))
        st = drive_step(node, pa, cmd, vmid, vhalf)
        t += dt
        tt = t - t0
        gap = (s_p - float(st['s']) + L / 2) % L - L / 2
        if walk > 0 and not P['walking'] and not P['leave'] and not P['done'] and 0 < gap < trig:
            P['walking'] = True
            res['walk_start_gap'] = round(gap, 2)
            res['walk_start_v'] = round(float(st['v']), 2)
        if P['walking']:
            tgt = -0.6 * np.sign(d0) if P['leave'] else 0.0
            step_ = walk * dt
            P['d'] = P['d'] + float(np.clip(tgt - P['d'], -step_, step_))
            if P['leave'] and abs(P['d'] - tgt) < 1e-3:
                P['walking'] = False
                P['done'] = os.environ.get('PERSON_GONE', '1') == '1'
        lg = legs(st)
        cl = 9.0
        if lg:
            yw = st['yaw']
            rr_, fr_, hw_ = st['rect']
            for cx, cy, rad in lg:
                lxp = (cx - st['x']) * math.cos(yw) + (cy - st['y']) * math.sin(yw)
                lyp = -(cx - st['x']) * math.sin(yw) + (cy - st['y']) * math.cos(yw)
                dx_ = max(lxp - fr_, -rr_ - lxp, 0.0)
                dy_ = max(abs(lyp) - hw_, 0.0)
                cl = min(cl, math.hypot(dx_, dy_) - rad)
            hit |= cl <= 0.0
        h2 = node.h2h
        vc = None if h2 is None else h2.v_cap
        if vc is not None and 0 < gap < 8.0 and t_cap0 is None:
            t_cap0 = (round(gap, 2), round(float(st['v']), 2), round(float(vc), 2))
        if vc is not None and 0 < gap < 8.0:
            v_cap_min = vc if v_cap_min is None else min(v_cap_min, vc)
        T.append((tt, float(st['v']), cmd[1], gap, cl, np.nan if vc is None else float(vc), P['d'], fp_clear(st, LXO)))
        if 0 < gap < 4 and float(st['v']) < 0.05 and lg:
            still += dt
            if still >= 0.5 and t_stop is None:
                t_stop, stop_clear = tt, round(cl, 3)
            if still >= 2.0 and walk > 0 and not P['leave']:
                P['leave'], P['walking'] = True, True       # the person sees the car stopped and walks off
        else:
            still = 0.0
        if t_stop is not None and t_go is None and P['done'] and float(st['v']) > 0.3:
            t_go = tt
        if st['done']:
            crash = not st['success']
            break
        if gap < -4.0:
            break
        d = feed(st, t, mod=mod)
    T = np.array(T, float)
    near = (T[:, 3] > 0) & (T[:, 3] < 8.0) if len(T) else np.zeros(0, bool)
    cl_ = T[:, 4] if len(T) else np.zeros(0)
    res.update(hit=bool(hit), crash=bool(crash), crash_s=round(float(st['s']), 1) if crash else None, first_cap=t_cap0,
               v_cap_min=None if v_cap_min is None else round(float(v_cap_min), 2),
               v_min_near=round(float(T[near, 1].min()), 2) if near.any() else None,
               v_in=round(float(T[near, 1][0]), 2) if near.any() else None,
               clear_min=round(float(cl_.min()), 3) if len(cl_) and cl_.min() < 9 else None,
               stopped=t_stop is not None, stop_clear=stop_clear,
               t_go_after_stop=None if t_go is None or t_stop is None else round(t_go - t_stop, 2),
               t_pass=round(float(T[-1, 0]), 2) if len(T) else None, wall_min=round(float(np.nanmin(T[:, 7])), 3) if len(T) else None)
    np.save(os.path.join(a.out, f'{a.tag}_person_run{r}.npy'), T)
    return res


def dropin_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang, LXO):
    '''(12/17 h2h-verify) drive DROP_AFTER (3-6) s from the spawn, then a stopped car is PUT DOWN at DROP_GAP (cycled '1.5,2.5,3.0')
    m (centre gap) ahead, DROP_D (cycled '0,0.45,-0.45') m to the side of the race line; it drives off (0.6-0.8 x plan) after
    DROP_LEAVE (3) s. Contact / wall / min gap / our speed at the drop'''
    node = ctx_['node']
    gs_ = [float(q) for q in (os.environ.get('DROP_GAP') or '1.5,2.5,3.0').split(',')]
    dd_ = [float(q) for q in (os.environ.get('DROP_D') or '0.0,0.45,-0.45').split(',')]
    g_drop, d_side = gs_[r % len(gs_)], dd_[(r // len(gs_)) % len(dd_)]
    t_drop = float(rng.uniform(*[float(q) for q in (os.environ.get('DROP_AFTER') or '3:6').split(':')]))
    t_leave = float(os.environ.get('DROP_LEAVE', '3') or 3.0)
    res = dict(run=r, scenario='dropin', gap=g_drop, d=d_side, t_drop=round(t_drop, 2))
    t0, wall0 = t, time.perf_counter()
    cmd, d = (0.0, 0.0), None
    dropped, t_d, left = False, None, False
    contact, crash, gmin = False, False, None
    T = []
    while t - t0 < t_drop + 20.0:
        lag = (t - t0) - (time.perf_counter() - wall0)
        if lag > 0:
            time.sleep(lag)
        tt = t - t0
        if not dropped and tt >= t_drop:
            pa.send(dict(cmd='set_opp', gap=g_drop, d=d_side, static=True))
            pa.recv()
            dropped, t_d = True, tt
            res.update(v_at_drop=round(float(st['v']), 2), s_drop=round(float(st['s']), 1))
        if dropped and not left and tt - t_d >= t_leave:
            pa.send(dict(cmd='opp_mod', static=False, scale=float(rng.uniform(0.6, 0.8))))
            pa.recv()
            left = True
        if d is not None:
            cmd = (float(d.drive.steering_angle), float(d.drive.speed))
        st = drive_step(node, pa, cmd, vmid, vhalf)
        t += dt
        contact |= bool(st['contact'])
        if dropped and st['opp']['on']:
            gmin = st['gap'] if gmin is None else min(gmin, st['gap'])
        T.append((tt, float(st['v']), cmd[1], float(st['gap']) if st['opp']['on'] else np.nan, fp_clear(st, LXO), float(cmd[0])))
        if st['done']:
            crash = not st['success']
            break
        d = feed(st, t)
    T = np.array(T, float)
    af = T[:, 0] >= (t_d if t_d is not None else 1e9)
    res.update(contact=bool(contact), crash=bool(crash), crash_kind=('contact' if contact else 'wall') if crash else None,
               crash_s=round(float(st['s']), 1) if crash else None, gap_min=None if gmin is None else round(float(gmin), 2),
               v_min_after=round(float(T[af, 1].min()), 2) if af.any() else None,
               wall_min_after=round(float(np.nanmin(T[af, 4])), 3) if af.any() else None,
               dist_after=round(float(np.sum(T[af, 1]) * dt), 1) if af.any() else 0.0)
    np.save(os.path.join(a.out, f'{a.tag}_dropin_run{r}.npy'), T)
    return res


def rect_gap(ax, ay, ayaw, au, av, bx, by, byaw, bu, bv):
    '''separating-axis gap [m] between two rectangles (centre, yaw, half extents u along / v across; a: u = (-rr, fr) given as a pair);
    <= 0 = overlap'''
    def corners(x, y, h, u, v):
        us = np.array([u[1], u[1], u[0], u[0]])
        vs = np.array([v, -v, -v, v])
        c, s_ = math.cos(h), math.sin(h)
        return x + us * c - vs * s_, y + us * s_ + vs * c
    Ax, Ay = corners(ax, ay, ayaw, au, av)
    Bx, By = corners(bx, by, byaw, (-bu, bu), bv)
    g = -1e9
    for h in (ayaw, ayaw + math.pi / 2, byaw, byaw + math.pi / 2):
        nx, ny = math.cos(h), math.sin(h)
        pa_, pb_ = Ax * nx + Ay * ny, Bx * nx + By * ny
        g = max(g, pb_.min() - pa_.max(), pa_.min() - pb_.max())
    return g


def obst_pick(a, r):
    '''(12/16 19:00) placement index of run r: OBST_IDX=i,j,... picks these placements of the set (cycled), else all in order'''
    idx = [int(q) for q in os.environ.get('OBST_IDX', '').split(',') if q.strip()]
    return idx[r % len(idx)] if idx else r % len(OBST_SETS[a.obst_set])


def obst_episode(a, r, pa, rng, ctx_, feed, dt, L, line, st, t, vmid, vhalf, car_ang):
    '''(12/16 18:30) one stopped object (OBST_SETS[a.obst_set][r]) a.obst_run_in m (< L/2) ahead of the standing ego; drive at it. Measures:
    first sighting / first counted track / first cap (true centre gap, speed), stop clearance (ego footprint to the object's LiDAR box),
    min clearance, contacts (sim footprint test and the box test), walls; the object is removed 3 s after the ego stood behind it
    (restart time). OBST_REF=1: the same run without the object (time reference). OBST_BLIND=r_lo,r_hi blanks the object's
    returns while it is r_lo..r_hi m from the LiDAR (car 1746: no returns 4.3-6.9 m while accelerating), OBST_DROP=p blanks them in a
    share p of the scans.'''
    from utils.h2h.detect import CourseMap
    node = ctx_['node']
    s_obj, d_spec, yaw_deg, bl, bw = OBST_SETS[a.obst_set][obst_pick(a, r)]
    cm = getattr(obst_episode, 'cm', None)
    if cm is None:
        cm = obst_episode.cm = CourseMap(TRACK)
    n = len(line)
    i = int(round(s_obj / (L / n))) % n
    j = (i + 1) % n
    h = math.atan2(line[j, 1] - line[i, 1], line[j, 0] - line[i, 0])
    def wall_t(side):
        for tt in np.arange(0.0, 3.0, 0.01):
            if float(cm.dist(np.array([line[i, 0] - side * math.sin(h) * tt]), np.array([line[i, 1] + side * math.cos(h) * tt]))[0]) <= 0.0:
                return float(tt)
        return 3.0
    if isinstance(d_spec, str):
        side = 1.0 if d_spec.startswith('wl') else -1.0
        extra = float(d_spec[2:]) / 100.0 if len(d_spec) > 2 else 0.0
        half = 0.5 * (bw * abs(math.cos(math.radians(yaw_deg))) + bl * abs(math.sin(math.radians(yaw_deg))))
        d_obj = side * (wall_t(side) - half - 0.03 - extra)      # 3 cm: the course map cell / the wall surface
    else:
        d_obj = float(d_spec)
    ref = os.environ.get('OBST_REF') == '1'
    gap0 = (s_obj - float(st['s']) + L / 2) % L - L / 2
    pa.send(dict(cmd='set_opp', gap=gap0, d=d_obj, static=True, pin=True, bl=bl, bw=bw, yaw_deg=yaw_deg, on=not ref))
    st = pa.recv()
    o0 = dict(st['opp'])
    blind = [float(q) for q in os.environ.get('OBST_BLIND', '').split(',') if q]
    pdrop = float(os.environ.get('OBST_DROP', '0') or 0)
    def mod(rr, st_):
        hit = st_.get('opp_hit')
        if hit is None or not st_['opp']['on']:
            return rr
        rng_o = math.hypot(st_['opp']['x'] - st_['x'], st_['opp']['y'] - st_['y'])
        drop = (len(blind) == 2 and blind[0] <= rng_o <= blind[1]) or (pdrop > 0 and rng.random() < pdrop)
        if not drop:
            return rr
        sim_ang = st_['beam0'] + np.arange(len(st_['scan'])) * st_['inc']
        jj = np.clip(np.round((car_ang - sim_ang[0]) / st_['inc']).astype(int), 0, len(sim_ang) - 1)
        return np.where(hit[jj], np.inf, rr)
    rr_, fr_, hw_ = st['rect']
    res = dict(run=r, scenario='obst', set=a.obst_set, s_obj=s_obj, d_obj=round(d_obj, 2), yaw=yaw_deg, box=f'{bl}x{bw}', ref=ref)
    # (12/16 20:50, P27) OBST_RM="a:b": the object is removed a..b s after we stood (default 3 s)
    rm_ = [float(q) for q in os.environ.get('OBST_RM', '3:3').split(':')]
    res['rm_after'] = round(float(np.random.default_rng(1000 + r).uniform(rm_[0], rm_[-1])), 1)
    t0, wall0 = t, time.perf_counter()
    cmd, d = (0.0, 0.0), None
    first_any = first_cnt = first_cap = None
    t_stop = t_rm = t_rs = None
    still = 0.0
    creep_n, creep_m = 0, 0.0
    obst_episode._was_still = False
    clear_min, stop_clear, stop_gap = 9.0, None, None
    contact_v = None                        # (12/17) ego speed at the first contact with the object
    v_last_ = 0.0
    contact = box_hit = crash = passed = False
    t_reach = None
    vmax_after_rm = 0.0
    caps = []
    W_ = []
    kl_ = getattr(obst_episode, 'kl', None)
    if kl_ is None:
        kl_ = obst_episode.kl = line_curv(line)
    trc = []                                       # OBST_TRACE=1: t, v, cmd, h2h cap, node cap (policy units), true gap, clearance, cap gap, mode, s
    while t - t0 < 45.0:
        lag = (t - t0) - (time.perf_counter() - wall0)
        if lag > 0:
            time.sleep(lag)
        if d is not None:
            cmd = (float(d.drive.steering_angle), float(d.drive.speed))
        sc_, sp_ = cmd
        g_ = node.prim.cmd_gain[0] if sc_ > 0 else node.prim.cmd_gain[1]
        sg = node.gain_left if sc_ > 0 else node.gain_right
        x_ = float(np.clip(sc_ / (node.prim.args.max_steer * g_ * sg), -1.0, 1.0))
        vp = float(node.car_to_policy_speed(sp_))
        pa.send(dict(cmd='step', a=[x_, float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))]))
        st = pa.recv()
        t += dt
        tt = t - t0
        gap_true = (s_obj - float(st['s']) + L / 2) % L - L / 2
        on = st['opp']['on']
        if not st['done']:                      # (12/17 h2h-verify) our footprint to today's walls / steering off the line near it
            v_last_ = float(st['v'])
            fc_ = fp_clear(st)
            W_.append((tt, fc_, gap_true, float(st['v']), float(cmd[0]), float(np.arctan(0.33 * kl_[int(round(float(st['s']) / (L / len(kl_)))) % len(kl_)]))))
        contact |= bool(st['contact'])          # (also on the crash step: the auto-reset turns the object off)
        if st['done'] and not st['success'] and clear_min < 0.25:
            box_hit = True                        # the sim's TTC crash fired on the object (its returns are in the scan)
            if contact_v is None:
                contact_v = round(v_last_, 2)     # (12/17) the speed of the last step before the crash
        if on:
            cg = rect_gap(st['x'], st['y'], st['yaw'], (-rr_, fr_), hw_, st['opp']['x'], st['opp']['y'], st['opp']['yaw'], bl / 2, bw / 2)
            clear_min = min(clear_min, cg)
            box_hit |= cg <= 0.0
            contact |= bool(st['contact'])
            if (box_hit or contact) and contact_v is None:
                contact_v = round(float(st['v']), 2)
            h2 = node.h2h
            for tr in list(h2.trk.tracks):
                if abs((float(tr.x[0]) - s_obj + L / 2) % L - L / 2) < 1.0 and abs(float(tr.x[2]) - d_obj) < 0.8:
                    if first_any is None:
                        first_any = (round(gap_true, 2), round(float(st['v']), 2), round(tt, 2))
                    break
            cb = (h2.res or {}).get('cap_by') if h2.res else None
            if cb is not None and abs((float(cb['s']) - s_obj + L / 2) % L - L / 2) < 1.0:
                if first_cnt is None:
                    first_cnt = (round(gap_true, 2), round(float(st['v']), 2), round(tt, 2))
                if h2.v_cap is not None and h2.v_cap < float(st['v']) - 0.3 and first_cap is None:
                    first_cap = (round(gap_true, 2), round(float(st['v']), 2), round(float(h2.v_cap), 2))
            if os.environ.get('OBST_TRACE'):
                trc.append((tt, float(st['v']), cmd[1], np.nan if h2.v_cap is None else float(h2.v_cap),
                            np.nan if getattr(node, 'h2h_vc', None) is None else float(node.h2h_vc), gap_true, cg,
                            np.nan if cb is None else float(cb['gap']), {'GB': 0, 'TRAIL': 1, 'OT': 2}.get((h2.res or {}).get('mode'), -1),
                            float(st['s'])))
            if 0 < gap_true < 4 and float(st['v']) < 0.05:
                still += dt
                if still >= 0.5 and t_stop is None:
                    t_stop, stop_clear, stop_gap = tt, round(cg, 3), round(gap_true, 2)
            else:
                still = 0.0
            if t_stop is not None:                # (12/17 P38) after the first stop, while the box is there: starts toward it
                vv_ = float(st['v'])
                if vv_ > 0.3 and getattr(obst_episode, '_was_still', False):
                    creep_n += 1
                obst_episode._was_still = vv_ < 0.05
                if vv_ > 0.05:
                    creep_m += vv_ * dt
            if t_stop is not None and t_rm is None and tt - t_stop >= res['rm_after']:
                pa.send(dict(cmd='opp_mod', on=False))
                st = dict(pa.recv(), done=st['done'], success=st['success'])
                t_rm = tt
        elif t_rm is not None:
            vmax_after_rm = max(vmax_after_rm, float(st['v']))
            if t_rs is None and float(st['v']) > 0.3:
                t_rs = round(tt - t_rm, 2)
        if t_reach is None and -12.0 < gap_true < -3.0:
            t_reach = round(tt, 2)
            passed = t_rm is None and not ref
        if st['done']:
            crash = not st['success']
            break
        if t_reach is not None or (t_rm is not None and tt - t_rm > 12.0):
            break
        d = feed(st, t, mod=mod)
    res.update(creep_starts=creep_n, creep_m=round(creep_m, 2))
    res.update(first_seen=first_any, first_counted=first_cnt, first_cap=first_cap, stopped=t_stop is not None, stop_gap=stop_gap,
               stop_clear=stop_clear, clear_min=round(clear_min, 3) if clear_min < 9 else None, box_contact=bool(box_hit), contact_v=contact_v,
               sim_contact=bool(contact), crash=bool(crash), crash_s=round(float(st['s']), 1) if crash else None, passed=bool(passed),
               t_restart_after_removal=t_rs, t_reach=t_reach,
               node_n={k_: int(getattr(node, k_, 0) or 0) for k_ in ('h2h_straight_hits', 'trail_pp_hits', 'pps_release_n')})
    if W_:                                        # (12/17 h2h-verify) wall hits by OUR steering vs box contacts
        W = np.array(W_, float)
        nr = (W[:, 2] > -1.0) & (W[:, 2] < 8.0)
        res['wall_min'] = round(float(np.nanmin(W[:, 1])), 3)
        res['wall_min_near'] = round(float(np.nanmin(W[nr, 1])), 3) if nr.any() else None
        res['steer_dev_near'] = round(float(np.max(np.abs(W[nr, 4] - W[nr, 5]))), 3) if nr.any() else None
        res['wall_hit'] = bool(crash and not box_hit)
        res['wall_near10'] = int(np.sum(W[:, 1] < 0.10))
        res['stand_t'] = None if t_stop is None else round((t_rm if t_rm is not None else float(W[-1, 0])) - t_stop, 2)
    if os.environ.get('OBST_TRACE') and trc:
        np.save(os.path.join(a.out, f'{a.tag}_obst_trace_run{r}.npy'), np.array(trc, float))
    return res


def race_crash_episode(a, r, pa, rng, ctx_, feed, odom_pose, pose_err, dt, L, st, t, vmid, vhalf, LXO, car_ang):
    '''(12/16 race mode) one run: drive 3-10 s -> CRASH (the car stops where it is; its wheels spin at up to 1.2 m/s while the node
    commands > 0.3 m/s, the scan is frozen) -> marshal 1-4 s after the node holds -> carried 3-15 s (intermediate poses every 0.3 s,
    a person occluding 60-120 deg at 0.15-0.5 m, 30 % of the scans "lifted": 20 % of the beams 1-3x longer) -> put down (run % 4:
    near = 3 m behind to 1 m ahead of the crash place, near_behind = near + 1-2 m behind a stopped car that leaves after 2-6 s,
    anywhere on the track, near_wall = near with 10-16 cm to a wall; RC_PLACE forces one; +-40 deg), the marshal's legs
    beside the car for 0.5-3 s -> the node must restart by itself (no teleop, no click); then 15 s of driving.
    Odometry stays continuous (carried: the wheels do not turn).'''
    import math as m_
    node = ctx_['node']
    R = node.race
    if R is None:
        raise SystemExit('racecrash needs race_mode (--set race_mode=true or a race config)')
    from utils.h2h.detect import CourseMap
    cm = getattr(race_crash_episode, 'cm', None)
    if cm is None:
        cm = race_crash_episode.cm = CourseMap(TRACK)          # the SIMULATOR's walls (today's)
    res = dict(run=r, scenario='racecrash', seed=a.seed)
    t0, wall0 = t, time.perf_counter()

    def pace(t):
        lag = (t - t0) - (time.perf_counter() - wall0)
        if lag > 0:
            time.sleep(lag)

    def act(d, keep):
        if d is None:
            return keep
        sc, sp = float(d.drive.steering_angle), float(d.drive.speed)
        return sc, sp

    def to_sim(cmd):
        sc, sp = cmd
        g = node.prim.cmd_gain[0] if sc > 0 else node.prim.cmd_gain[1]
        sg = node.gain_left if sc > 0 else node.gain_right
        x = float(np.clip(sc / (node.prim.args.max_steer * g * sg), -1.0, 1.0))
        vp = float(node.car_to_policy_speed(sp))
        return [x, float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))]

    def base(st):
        return st['x'] + LXO * m_.cos(st['yaw']), st['y'] + LXO * m_.sin(st['yaw']), st['yaw']

    def keep_odom(st_new, od):             # OFF so that odom_pose(st_new) == od (carried, wheels still)
        bx, by, _ = base(st_new)
        oth = od[2] - st_new['yaw']
        c, s_ = m_.cos(oth), m_.sin(oth)
        ctx_['off'] = np.array([od[0] - (c * bx - s_ * by), od[1] - (s_ * bx + c * by), oth])

    def circles_mod(circ):
        def f(rr, st):
            if not circ:
                return rr
            bx, by, yw = base(st)
            lx, ly = bx + 0.13 * m_.cos(yw), by + 0.13 * m_.sin(yw)
            ux, uy = np.cos(car_ang + yw), np.sin(car_ang + yw)
            for cx, cy, rad in circ:
                px, py = cx - lx, cy - ly
                tproj = ux * px + uy * py
                d2 = px * px + py * py - tproj * tproj
                hit = (tproj > 0) & (d2 < rad * rad)
                tt = tproj - np.sqrt(np.maximum(rad * rad - d2, 0.0))
                rr = np.where(hit & (tt < rr), tt, rr)
            return rr
        return f

    cmd = (0.0, 0.0)
    d = None
    # ---- A. drive 3-10 s
    t_crash = float(rng.uniform(3.0, 10.0))
    win_c = None
    if os.environ.get('RC_CRASH_S'):        # (12/16 21:00) crash at the first s inside this window (after >= 1.5 s), else at 25 s
        ws_ = os.environ['RC_CRASH_S'].split(',')
        win_c = tuple(float(q) for q in ws_[r % len(ws_)].split(':'))
        t_crash = 25.0
    prev = st
    while t - t0 < t_crash:
        if win_c is not None and t - t0 >= 1.5 and win_c[0] <= float(prev['s']) <= win_c[1]:
            break
        pace(t)
        cmd = act(d, cmd)
        pa.send(dict(cmd='step', a=to_sim(cmd)))
        st2 = pa.recv()
        t += dt
        if st2['done']:
            res['natural_crash'] = round(float(prev['s']), 1)   # the car crashed by itself: that is the crash
            break
        prev = st = st2
        d = feed(st, t)
    st_c = dict(prev)
    od_c = odom_pose(st_c)
    res['crash_s'] = round(float(st_c['s']), 1)
    # ---- B. stuck: frozen car, wheels spin with the command
    tc0, t_hold, t_marshal, push = t, None, None, 0.0
    n_hold0, n_restart0 = R.n_hold, R.n_restart
    no_stuck = os.environ.get('RC_NO_STUCK') == '1'    # (12/17 h2h-verify) a hit that throws the car at once (no stuck phase)
    while not no_stuck:
        pace(t)
        cmd = act(d, cmd)
        spin = float(np.clip(0.8 * cmd[1], 0.0, 1.2)) if cmd[1] > 0.3 else 0.0
        push += dt if cmd[1] > 0.3 else 0.0
        t += dt
        d = feed(dict(st_c, v=0.0, vo=spin), t)
        if t_hold is None and R.n_hold > n_hold0:
            t_hold = t
            t_marshal = t + float(rng.uniform(1.0, 4.0))
        if t_marshal is None and t - tc0 > 6.0:
            t_marshal = t                          # never held: the marshals come anyway
        if t_marshal is not None and t >= t_marshal:
            break
    res['t_to_hold'] = None if t_hold is None else round(t_hold - tc0, 2)
    res['push_s'] = round(push, 2)
    res['hold_why'] = R.why if t_hold is not None else None
    # ---- C. target pose (today's walls: footprint >= 6 cm from them), carried 3-15 s
    place = os.environ.get('RC_PLACE') or ['near', 'near_behind', 'anywhere', 'near_wall'][r % 4]
    if ',' in place:
        place = place.split(',')[r % len(place.split(','))]
    behind = place.endswith('behind') and place != 'back_behind'
    s_c = float(st_c['s'])
    # (12/16 21:00) crash = at the crash place +-0.3 m / +-30 deg; back = 2-4 m behind it near the line; lookalike = the best OTHER place
    # (> 1.5 m away) of a global search on the crash place's scan (the scan look-alike); far = > 10 m away
    P_ = np.asarray(ctx_.get('line'), float) if ctx_.get('line') is not None else None
    ds_l = L / len(P_) if P_ is not None else None
    hl_c = 0.0
    d_c = 0.0
    if P_ is not None:
        i_ = int(round(s_c / ds_l)) % len(P_); j_ = (i_ + 1) % len(P_)
        hl_c = m_.atan2(P_[j_, 1] - P_[i_, 1], P_[j_, 0] - P_[i_, 0])
        d_c = -m_.sin(hl_c) * (st_c['x'] - P_[i_, 0]) + m_.cos(hl_c) * (st_c['y'] - P_[i_, 1])
    la = None
    if place == 'lookalike':
        try:
            bx_c, by_c, yw_c = base(st_c)
            ang_ = car_ang
            sim_ang = st_c['beam0'] + np.arange(len(st_c['scan'])) * st_c['inc']
            jj = np.clip(np.round((ang_ - sim_ang[0]) / st_c['inc']).astype(int), 0, len(sim_ang) - 1)
            rr_ = st_c['scan'][jj].astype(float)
            rr_[rr_ > 10.0] = np.inf
            hy_ = R.rel.gs.search(rr_, ang_)
            for h_ in hy_:
                if m_.hypot(h_['pose'][0] - bx_c, h_['pose'][1] - by_c) > 1.5:
                    la = h_
                    break
            res['lookalike'] = None if la is None else (round(float(la['pose'][0]), 2), round(float(la['pose'][1]), 2),
                                                         round(float(np.degrees(la['pose'][2])), 0), round(float(la['score']), 3),
                                                         round(float(hy_[0]['score']), 3))
        except Exception as e_:      # noqa: BLE001
            res['lookalike_err'] = repr(e_)
    dyl_ = [float(q) for q in (os.environ.get('RC_DYAW') or '20,-20,45,-45,90,-90,180').split(',')]
    yaw_c = float(wrap(st_c['yaw'] - hl_c))          # the car's heading at the crash relative to the line
    kid_ = None
    for it_ in range(400):
        if place == 'spin':                          # (12/17 h2h-verify) same place, only the heading turned (RC_DYAW, cycled)
            s_t = (s_c + (float(rng.uniform(-0.3, 0.3)) if it_ >= 120 else 0.0)) % L
            d_t = float(np.clip(d_c * (1.0 - min(it_, 60) / 60.0), -0.9, 0.9)) + (float(rng.uniform(-0.25, 0.25)) if it_ >= 60 else 0.0)
            dy_t = dyl_[r % len(dyl_)]
        elif place == 'hand':                        # (12/17 user: OUR operator runs over and turns the car by hand) near the crash
            s_t = (s_c + float(rng.uniform(-1.0, 0.5))) % L     # spot, toward the line, heading roughly along the line: 0-20 deg
            d_t = float(np.clip(d_c * float(rng.uniform(0.0, 0.6)), -0.9, 0.9)) + float(rng.uniform(-0.2, 0.2))   # (half) or 20-60 deg off
            dy_t = float(rng.choice([-1.0, 1.0])) * (float(rng.uniform(0.0, 20.0)) if r % 2 == 0 else float(rng.uniform(20.0, 60.0)))
        elif place == 'kidnap':                      # (12/17 h2h-verify) thrown 0.5-2 m (any direction) + heading error 10-RC_KID_YAW deg
            if kid_ is None or it_ % 20 == 0:
                kid_ = (float(rng.uniform(0.5, 2.0)), float(rng.uniform(-np.pi, np.pi)),
                        float(rng.choice([-1.0, 1.0])) * float(rng.uniform(10.0, float(os.environ.get('RC_KID_YAW', '60') or 60.0))))
            dist_, ph_, ye_ = kid_
            s_t = (s_c + dist_ * m_.cos(ph_)) % L
            d_t = float(np.clip(d_c + dist_ * m_.sin(ph_) * (1.0 - (it_ % 20) / 25.0), -0.9, 0.9))
            dy_t = float(np.degrees(yaw_c)) + ye_
        elif place == 'crash':
            s_t = (s_c + float(rng.uniform(-0.3, 0.3))) % L
            d_t = float(np.clip(d_c * (1.0 - min(it_, 40) / 40.0), -0.9, 0.9)) + float(rng.uniform(-0.3, 0.3))
            dy_t = float(rng.uniform(-30.0, 30.0))
        elif place == 'back':
            s_t = (s_c - float(rng.uniform(2.0, 4.0))) % L
            d_t = float(rng.uniform(-0.3, 0.3))
            dy_t = float(rng.uniform(-30.0, 30.0))
        elif place == 'far':
            s_t = (s_c + float(rng.uniform(10.0, L - 10.0))) % L
            d_t = float(rng.uniform(-0.5, 0.5))
            dy_t = float(rng.uniform(-30.0, 30.0))
        elif place == 'lookalike' and la is not None and P_ is not None:
            lx_, ly_, lyw_ = float(la['pose'][0]), float(la['pose'][1]), float(la['pose'][2])
            lx_, ly_ = lx_ - LXO * m_.cos(lyw_), ly_ - LXO * m_.sin(lyw_)          # base point -> the simulator's reference
            i_ = int(np.argmin((P_[:, 0] - lx_) ** 2 + (P_[:, 1] - ly_) ** 2)); j_ = (i_ + 1) % len(P_)
            hl_ = m_.atan2(P_[j_, 1] - P_[i_, 1], P_[j_, 0] - P_[i_, 0])
            s_t = i_ * ds_l
            d_t = -m_.sin(hl_) * (lx_ - P_[i_, 0]) + m_.cos(hl_) * (ly_ - P_[i_, 1]) + (float(rng.uniform(-0.1, 0.1)) if it_ else 0.0)
            dy_t = float(np.degrees(wrap(lyw_ - hl_))) + (float(rng.uniform(-5, 5)) if it_ else 0.0)
        else:
            s_t = float(rng.uniform(0.0, L)) if place in ('anywhere', 'lookalike') else (s_c + float(rng.uniform(-3.0, 1.0))) % L
            d_t = float(rng.uniform(-0.9, 0.9))
            dy_t = float(rng.uniform(-40.0, 40.0))
        if os.environ.get('RC_PUT'):            # (12/17 h2h-verify) fixed put-down spots 's:d:dyaw_deg,...' (run r takes entry r): same spot in every config
            pt_ = os.environ['RC_PUT'].split(',')
            s_t, d_t, dy_t = (float(q) for q in pt_[r % len(pt_)].split(':'))
        pa.send(dict(cmd='reset_at', s=s_t, d=d_t, dyaw_deg=dy_t))
        st_t = pa.recv()
        bx, by, yw = base(st_t)
        fx = np.array([-0.18, 0.0, 0.18, 0.36, 0.36, -0.18, 0.18])
        fy = np.array([-0.15, 0.15, -0.15, 0.15, -0.15, 0.15, 0.15])
        px = bx - LXO * m_.cos(yw) + fx * m_.cos(yw) - fy * m_.sin(yw)
        py = by - LXO * m_.sin(yw) + fx * m_.sin(yw) + fy * m_.cos(yw)
        clr = float(np.min(cm.signed(px, py)[0]))
        ok = clr > 0.10 and bool(cm.corridor(np.array([bx]), np.array([by]))[1][0])   # (the sim's own footprint test ends
        if place == 'near_wall' and it_ < 390:                                          #  the run at once below ~0.09 m)
            rw_ = [float(q) for q in (os.environ.get('RC_WALL') or '0.10:0.16').split(':')]   # (12/17) wall clearance range
            ok = ok and rw_[0] <= clr < rw_[1]
        if ok and behind:
            ok = float(np.min(cm.signed(np.array([st_t['x'] + 1.6 * m_.cos(yw)]), np.array([st_t['y'] + 1.6 * m_.sin(yw)]))[0])) > 0.3
        if ok:
            break
    res.update(place=place, put_s=round(s_t, 1), put_d=round(d_t, 2), put_dyaw=round(dy_t, 0), put_wall=round(clr, 2), behind=behind)
    cr_ = [float(q) for q in (os.environ.get('RC_CARRY') or '3:15').split(':')]
    carry = float(rng.uniform(cr_[0], cr_[1]))
    n_i = max(int(carry / 0.3), 1)
    ds_ = ((s_t - s_c + L / 2) % L) - L / 2
    for k in range(1, n_i + 1):
        f_ = k / n_i
        pa.send(dict(cmd='reset_at', s=(s_c + f_ * ds_) % L, d=f_ * d_t + float(rng.normal(0, 0.2)) * (1 - f_),
                     dyaw_deg=f_ * dy_t + float(rng.uniform(-60, 60)) * (1 - f_)))
        st_i = pa.recv()
        keep_odom(st_i, od_c)
        for _ in range(12):
            pace(t)
            t += dt
            a0, w_ = float(rng.uniform(-np.pi, np.pi)), np.radians(float(rng.uniform(60, 120)))
            lift = rng.random() < 0.3

            def occ(rr, st, a0=a0, w_=w_, lift=lift):
                m = np.abs(((car_ang - a0 + np.pi) % (2 * np.pi)) - np.pi) < w_ / 2
                rr = np.where(m, rng.uniform(0.15, 0.5, len(rr)), rr)
                if lift:
                    q = rng.random(len(rr)) < 0.2
                    rr = np.where(q, rr * rng.uniform(1.0, 3.0, len(rr)), rr)
                return rr
            if os.environ.get('RC_CARRY_FROZEN') == '1':   # (12/17) the scan stays frozen during the hit (odometry continuous)
                d = feed(dict(st_i, v=0.0, vo=0.0, scan=st_c['scan'], beam0=st_c['beam0'], inc=st_c['inc']), t)
            else:
                d = feed(dict(st_i, v=0.0, vo=0.0), t, mod=occ)
            if os.environ.get('RC_DEBUG') and _ == 0:
                print(f'[dbg carry] t {t - t0:.1f} state {R.state} still_since {R.rel.still_since} ok_hist {len(R.rel.ok_hist)} '
                      f'last {(R.rel.last or {}).get("why")} n_restart {R.n_restart}', flush=True)
    # ---- D. put down; legs beside the car; (every 3rd run) a stopped car 1-2 m ahead that leaves after 2-6 s
    pa.send(dict(cmd='reset_at', s=s_t, d=d_t, dyaw_deg=dy_t))
    st = pa.recv()
    keep_odom(st, od_c)
    t_leave = None
    if behind:
        pa.send(dict(cmd='set_opp', gap=float(rng.uniform(1.0, 2.0)), d=float(d_t), static=True))
        st = pa.recv()
        t_leave = float(rng.uniform(2.0, 6.0))
    if os.environ.get('RC_OPP_FRONT'):      # (12/16 21:00) a parked car RC_OPP_FRONT m (bumper gap) in front, leaves after 2-6 s
        pa.send(dict(cmd='set_opp', gap=0.5, d=float(d_t), static=True))
        st = pa.recv()
        g_c = float(os.environ['RC_OPP_FRONT']) + 0.36 + 0.5 * float(st['opp'].get('bl', 0.5))
        pa.send(dict(cmd='set_opp', gap=g_c, d=float(d_t), static=True))
        st = pa.recv()
        ol_ = [float(q) for q in (os.environ.get('RC_OPP_LEAVE') or '2:6').split(':')]
        t_leave = float(rng.uniform(ol_[0], ol_[-1]))
        res["opp_leave_s"] = round(t_leave, 2)
        behind = True
        res['opp_front_gap'] = round(g_c, 2)
    pa.send(dict(cmd='go'))
    pa.recv()
    bx, by, yw = base(st)
    res['put_dist'] = round(float(m_.hypot(bx - base(st_c)[0], by - base(st_c)[1])), 2)
    if os.environ.get('RC_REJECT_TRUTH'):   # (12/16 21:20) test of the LAST-RESORT abort: the true place counts as rejected
        R.rejected = [(float(bx), float(by), float(yw))]
        with R.lock:
            R.rel.rejected = list(R.rejected)
    legs = []
    a_l = float(rng.uniform(-np.pi, np.pi))
    rl = float(rng.uniform(0.4, 1.0))
    for q in (-0.1, 0.1):
        legs.append((bx + rl * m_.cos(yw + a_l) + q * m_.cos(yw + a_l + np.pi / 2), by + rl * m_.sin(yw + a_l) + q * m_.sin(yw + a_l + np.pi / 2), 0.06))
    legs_t = float(rng.uniform(0.5, 3.0))
    # (12/16 21:50) RC_LEGS_MOVE=T: two people walk around the put-down car for T s (legs 0.4-1.2 m away, a random walk of
    # ~0.6 m/s, the second person on the other side): the scan keeps changing a little while the car stands
    lm_ = float(os.environ.get('RC_LEGS_MOVE', '0') or 0.0)
    walkers = []
    if lm_ > 0:
        legs_t = lm_
        for a_w in (a_l, a_l + np.pi):
            walkers.append([a_w, float(rng.uniform(0.5, 1.0))])
    res.update(legs_bearing=round(float(np.degrees(a_l)), 0), legs_r=round(rl, 2), legs_t=round(legs_t, 1))
    tp0 = t
    t_rs, err_rs, n_hold_rs = None, None, None
    n_restart0 = R.n_restart          # (an in-place restart before the carry is not the restart after the put-down)
    T = []
    crash2, contact, gap_min, gap_rs = False, False, None, None
    cmd = (0.0, 0.0)
    d = None
    while t - tp0 < 60.0:
        pace(t)
        tt = t - tp0
        if t_leave is not None and tt >= t_leave:
            pa.send(dict(cmd='opp_mod', static=False, scale=float(rng.uniform(0.6, 0.8))))
            st = pa.recv()
            t_leave = None
        if d is not None:
            if t_rs is not None and float(d.drive.speed) > 0.3 and ctx_.get('last_d_t') is not None:
                ctx_['max_gap'] = max(ctx_.get('max_gap', 0.0), t - ctx_['last_d_t'])
            ctx_['last_d_t'] = t
        cmd = act(d, cmd)
        if t_rs is None and R.n_restart > n_restart0:
            t_rs = tt
            e_xy, e_yaw = pose_err(node, st)
            err_rs = (round(e_xy, 3), round(float(np.degrees(e_yaw)), 1))
            n_hold_rs = R.n_hold
        pa.send(dict(cmd='step', a=to_sim(cmd)))
        st = pa.recv()
        t += dt
        contact |= bool(st['contact'])
        if st['opp']['on'] and st['gap'] > 0:
            gap_min = st['gap'] if gap_min is None else min(gap_min, st['gap'])
            if t_rs is not None:
                gap_rs = st['gap'] if gap_rs is None else min(gap_rs, st['gap'])
        T.append((tt, st['x'], st['y'], st['v'], st['s'], cmd[1], R.state == 'hold',
                  st['gap'] if st['opp']['on'] else np.nan, fp_clear(st, LXO), cmd[0], float(st.get('vo', st['v']))))
        if st['done']:
            crash2 = not st['success']
            res['end'] = (f"sim episode ended {tt:.2f} s after the put-down (collision {st.get('collision')}, "
                          f"{'before' if t_rs is None else 'after'} the restart)")
            if t_rs is None and tt < 0.1:    # (12/16 21:55, mrg2140 #3) the put-down pose collides in the sim: not a node result
                res['invalid'] = 'sim ended at the put-down (the placement collides in the sim)'
            break
        if t_rs is not None and tt - t_rs > 15.0:
            break
        if walkers and tt < legs_t:
            legs = []
            for w in walkers:
                w[0] += float(rng.normal(0.0, 0.6 * dt / max(w[1], 0.4)))
                w[1] = float(np.clip(w[1] + rng.normal(0.0, 0.3 * dt), 0.4, 1.2))
                for q in (-0.1, 0.1):
                    legs.append((bx + w[1] * m_.cos(yw + w[0]) + q * m_.cos(yw + w[0] + np.pi / 2),
                                 by + w[1] * m_.sin(yw + w[0]) + q * m_.sin(yw + w[0] + np.pi / 2), 0.06))
        d = feed(st, t, mod=circles_mod(legs if tt < legs_t else []))
        if os.environ.get('RC_DEBUG') and int(tt / dt) % 20 == 0:
            rr_ = np.asarray(node.race.rel.ref if node.race.rel.ref is not None else [0.0], float)
            print(f'[dbg put] tt {tt:.1f} state {R.state} still_since {R.rel.still_since} last {(R.rel.last or {}).get("why")} '
                  f'ref<1m {np.mean(rr_[np.isfinite(rr_)] < 1.0):.2f} scan<1m {np.mean(st["scan"] < 1.0):.2f} v {st["v"]:.2f}', flush=True)
    T = np.array(T, float)
    mv = np.where(T[:, 3] > 0.3)[0] if len(T) else []
    res.update(restarted=t_rs is not None, t_restart=None if t_rs is None else round(t_rs, 2),
               t_move=None if not len(mv) else round(float(T[mv[0], 0]), 2), pose_err_at_restart=err_rs,
               wrong_pose=bool(err_rs is not None and (err_rs[0] > 0.3 or abs(err_rs[1]) > 12.0)),
               crash2=crash2, contact=contact, gap_min=None if gap_min is None else round(gap_min, 2),
               gap_after_restart=None if gap_rs is None else round(gap_rs, 2),
               holds_after=None if n_hold_rs is None else R.n_hold - n_hold_rs, searches=R.rel.n_search,
               last_verdict=(R.rel.last or {}).get('why'), tier=(R.rel.last or {}).get('tier'),
               max_drive_gap=round(float(ctx_.get('max_gap', 0.0)), 3),

               dist_after=round(float(np.sum(np.hypot(np.diff(T[:, 1]), np.diff(T[:, 2])))), 1) if len(T) > 1 else 0.0)
    try:                                          # (12/17 h2h-verify) after the put-down: progress along the line, walls, speed
        if len(T) > 1:
            dsp = (np.diff(T[:, 4]) + L / 2) % L - L / 2
            res['progress'] = round(float(np.sum(dsp[np.abs(dsp) < 1.0])), 1)
            res['wall_min_after'] = round(float(np.nanmin(T[:, 8])), 3)
            res['wall_near10'] = int(np.sum(T[:, 8] < 0.10))
            res['v_max_after'] = round(float(T[:, 3].max()), 2)
            if crash2:
                res['crash2_v'] = round(float(T[max(len(T) - 2, 0), 3]), 2)
                res['crash2_s'] = round(float(T[max(len(T) - 2, 0), 4]), 1)
            dd_ = np.cumsum(np.r_[0.0, np.hypot(np.diff(T[:, 1]), np.diff(T[:, 2]))])
            f2 = dd_ <= 2.0
            res['v_max_first2m'] = round(float(T[f2, 3].max()), 2)
            res['ok'] = bool(t_rs is not None and not crash2 and res['progress'] > 10.0)
    except Exception as e_:      # noqa: BLE001
        res['metrics_err'] = repr(e_)
    np.save(os.path.join(a.out, f'{a.tag}_racecrash_run{r}.npy'), T)
    return res


def install_filters(node, a, dt):
    '''PROTOTYPE filters (monkeypatched here only; the car code is unchanged):
       f_prior     a not yet classified ('new') track reports at least f_prior x the race-line plan speed at its position
                   (car: utils/h2h/tracking.py Track.report, the `kind = 'new'` branch)
       f_capslew   the H2H speed cap may fall at most f_capslew m/s^2 unless the tracked gap is inside the RSS distance
                   safe_gap + v * safe_t_react (car: agent_node.py h2hClamp, before `vc = self.car_to_policy_speed(h.v_cap)`)
       f_farconfirm a confirmed track farther than 5 m ahead must have >= f_farconfirm measurements before it counts
                   (car: utils/h2h/planner.py H2H.step, the `if not tr.confirmed: continue` loop)'''
    h = node.h2h
    import utils.h2h.tracking as TR
    if a.f_prior > 0:
        prior = {'f': None}
        orig_report = TR.Track.report

        def report(self, t, L, _o=orig_report):
            s, d, vs, vd, kind = _o(self, t, L)
            if kind == 'new' and prior['f'] is not None:
                vs = max(vs, prior['f'](s))
            return s, d, vs, vd, kind
        TR.Track.report = report
        orig_step0 = h.step

        def step_p(feat, tp, i, ref, v, t, _o=orig_step0):
            lf = h.frame(tp)
            prior['f'] = lambda s_: a.f_prior * float(lf.v[int(lf.index(s_))])
            return _o(feat, tp, i, ref, v, t)
        h.step = step_p
    if a.f_farconfirm > 0:
        orig_step1 = h.step

        def step_c(feat, tp, i, ref, v, t, _o=orig_step1):
            lf = h.frame(tp)
            s_e, _ = lf.ego(ref[0], ref[1], i)
            held = []
            for tr in h.trk.tracks:
                if tr.confirmed and len(tr.hs) < a.f_farconfirm and float(lf.gap(tr.x[0], s_e)) > 5.0:
                    tr.confirmed = False
                    held.append(tr)
            out = _o(feat, tp, i, ref, v, t)
            for tr in held:
                tr.confirmed = True
            return out
        h.step = step_c
    if a.f_capslew > 0:
        sm = h.sm.cfg
        st = {'eff': None}
        orig_clamp = node.h2hClamp

        def clamp(action, fb_now, preview, _o=orig_clamp):
            vc = h.v_cap
            if vc is None:
                st['eff'] = None
            else:
                v = float(node.odom_speed or 0.0)
                g = (h.row or {}).get('gap')
                rss = g is not None and g < float(sm.get('safe_gap', 1.0)) + v * float(sm.get('safe_t_react', 0.2))
                if st['eff'] is not None and not rss:
                    vc = max(vc, st['eff'] - a.f_capslew * dt)
                st['eff'] = vc
                h.v_cap = vc
            return _o(action, fb_now, preview)
        node.h2hClamp = clamp


GHOST_NODE = [None]


def install_ghost(node):
    """(12/17 P46) SIM_GHOST='s_lo:s_hi:cap[:v_min]': once per lap, the first H2H step with our s in [s_lo, s_hi] and v > v_min becomes a
    ONE-STEP TRAIL with v_cap = cap (a single-scan ghost as car 0716 lap 7: TRAIL trail_only, kind new, cap 4.95 at 8.45 m/s).
    Wraps the H2H class (the node creates its H2H after the course is loaded)"""
    spec = os.environ.get('SIM_GHOST')
    if not spec:
        return
    GHOST_NODE[0] = node
    from utils.h2h import H2H
    if getattr(H2H, '_ghost_wrapped', False):
        return
    q = [float(x) for x in spec.split(':')]
    s_lo, s_hi, cap = q[:3]
    vmin = q[3] if len(q) > 3 else 6.0
    orig = H2H.step
    st = dict(armed=True)

    def step(self, *args, **kw):
        out = orig(self, *args, **kw)
        try:
            nd = GHOST_NODE[0]
            s_e = float((getattr(self, 'row', None) or {}).get('ego_s', np.nan))
            v = float((nd.odom_speed if nd is not None else 0.0) or 0.0)
            if np.isfinite(s_e) and s_lo <= s_e <= s_hi and v > vmin and st['armed']:
                st['armed'] = False
                self.res = dict(self.res or {}, mode='TRAIL', reason='trail_only')
                self.v_cap = float(cap)
                if nd is not None:
                    nd.ghost_inj = int(getattr(nd, 'ghost_inj', 0)) + 1
            elif np.isfinite(s_e) and not (s_lo - 5.0 <= s_e <= s_hi + 1.0):
                st['armed'] = True
        except Exception as e:      # noqa: BLE001
            print('[ghost] inject failed', repr(e), flush=True)
        return out
    H2H.step = step
    H2H._ghost_wrapped = True


def install_hold(node, a, clock, mod):
    '''(12/16 B1) --hold KIND:S:DUR -- once, the first time the ego passes s = S after 3 s of driving, hold the car for DUR s:
       stop  the H2H STOP path (the node's h2hClamp sees a cap of 0 m/s: hysteresis / ramp / kick suppression as on the car)
       sg    stop-and-go through the same path: cap 0 m/s for 2.0 s, then 2.5 m/s for 0.8 s, repeated
       tele  stopped like `stop`, then (standing) the keyboard holds the car (teleop: the node resets its histories every scan)
    The node keeps running the policy every scan in all three (as on the car).'''
    if not a.hold:
        return None
    kind, s_at, dur = a.hold.split(':')
    hs = dict(kind=kind, s_at=float(s_at), dur=float(dur), state='wait', t0=None, s_on=None, t_on=None, s_off=None, t_off=None)
    if kind == 'tele':
        mod.TELEOP_HOLD = 0.25
    if node.h2h is not None:
        orig = node.h2hClamp

        def clamp(action, fb_now, preview, _o=orig):
            if hs['state'] != 'on' or hs.get('standing'):
                return _o(action, fb_now, preview)
            te = clock.now - hs['t0']
            cap = 0.0 if (kind in ('stop', 'tele') or (te % 2.8) < 2.0) else 2.5
            prev = node.h2h.v_cap
            node.h2h.v_cap = cap if prev is None else min(float(prev), cap)
            try:
                return _o(action, fb_now, preview)
            finally:
                node.h2h.v_cap = prev
        node.h2hClamp = clamp
    return hs


def hold_tick(hs, st, te, node, clock, t):
    if hs['state'] == 'wait' and te > 3.0 and abs(((float(st['s']) - hs['s_at'] + 24.0) % 48.0) - 24.0) < 0.3 and float(st['v']) > 0.5:
        hs.update(state='on', t0=clock.now, s_on=round(float(st['s']), 2), t_on=round(te, 2))
    elif hs['state'] == 'on':
        if clock.now - hs['t0'] >= hs['dur']:
            hs.update(state='done', s_off=round(float(st['s']), 2), t_off=round(te, 2))
        elif hs['kind'] == 'tele' and (hs.get('standing') or abs(float(st['v'])) < 0.05):
            hs['standing'] = True
            clock.now = float(t)
            node.teleopCallback(None)


def install_ztrace(node):
    '''(12/16 B1) per policy call: [sim t, z (phi of the history BEFORE this step), policy action (2), 1 if the step was pushed]'''
    pol = node.actor
    if not hasattr(pol, 'phi'):
        return None
    out = []
    import torch
    orig = pol.__call__

    class Wrap:
        def __init__(self, p):
            self.p = p

        def __getattr__(self, k):
            return getattr(self.p, k)

        def __call__(self, state):
            with torch.no_grad():
                z = self.p.phi(self.p.hist)[0].cpu().numpy()
            n0 = float(self.p.hist.abs().sum())
            r = orig(state)
            out.append([float(node_time[0]())] + list(map(float, z)) + list(map(float, r.loc.cpu().numpy())) +
                       [float(float(self.p.hist.abs().sum()) != n0)])
            return r
    node_time = [lambda: getattr(node, 'scan_now_t', 0.0) or 0.0]
    w = Wrap(pol)
    node.actor = w
    node.prim.actor = w
    return out


COLS = ('t x y v s gap o_v o_x o_y cmd_v cmd_steer mode v_cap act_before act_after trk_vs trk_gap opp_id n_tracks contact '
        'laps trk_d o_d ego_d').split()


def summarize(T, last, dt, L, scenario, done):
    c = {k: i for i, k in enumerate(COLS)}
    if len(T) == 0:
        return dict(error='no steps')
    t, v, s = T[:, c['t']], T[:, c['v']], T[:, c['s']]
    gap, ov, mode = T[:, c['gap']], T[:, c['o_v']], T[:, c['mode']]
    cap_on = (T[:, c['act_after']] < T[:, c['act_before']] - 0.05)
    res = dict(sim_time=round(float(t[-1]), 2), laps=float(T[-1, c['laps']]), done=bool(done),
               contact=bool(T[:, c['contact']].max() > 0) if len(T) else False,
               crash=bool(done and not (last or {}).get('success', False)),
               success=bool((last or {}).get('success', False)))
    # lap times (s wraps)
    wraps = np.where(np.diff(s) < -L / 2)[0]
    lt = np.diff(t[wraps]) if len(wraps) > 1 else []
    res['lap_times'] = [round(float(x), 2) for x in lt]
    res['t_GB'], res['t_TRAIL'], res['t_OT'] = [round(float(np.sum(mode == m) * dt), 2) for m in (0, 1, 2)]
    res['t_invalid'] = round(float(np.sum(mode < 0) * dt), 2)
    res['t_capped'] = round(float(np.sum(cap_on) * dt), 2)
    # contact classification at the first contact step
    ci = np.where(T[:, c['contact']] > 0)[0]
    if len(ci):
        i = max(ci[0] - 1, 0)
        g0 = gap[max(i - 3, 0)]
        res['contact_kind'] = 'rear-end (ours)' if (np.isfinite(g0) and g0 > 0 and abs(T[i, c['ego_d']] - T[i, c['o_d']]) < 0.25) else (
            'side' if np.isfinite(g0) and abs(g0) < 0.7 else ('hit from behind' if np.isfinite(g0) and g0 < 0 else 'other'))
        res['contact_s'] = round(float(s[i]), 1)
        res['contact_v'] = round(float(v[i]), 2)
    if res['crash'] and not len(ci):           # the last row is the simulator's auto-reset state: use the one before
        j = max(len(s) - 2, 0)
        res['wall_crash_s'] = round(float(s[j]), 1)
        res['wall_crash_mode'] = int(mode[j])
        res['wall_crash_v'] = round(float(v[j]), 2)
        res['wall_crash_vcap'] = None if not np.isfinite(T[j, c['v_cap']]) else round(float(T[j, c['v_cap']]), 2)
    ahead = np.isfinite(gap) & (gap > 0)
    res['min_gap_ahead'] = round(float(np.min(gap[ahead])), 2) if ahead.any() else None
    # (a) PHANTOM braking: cap below the policy's command while no real opponent is within 6 m ahead
    real_near = np.isfinite(gap) & (gap > -1.0) & (gap < 6.0)
    ph = cap_on & ~real_near
    ev = []
    i = 0
    while i < len(ph):
        if ph[i]:
            j = i
            while j + 1 < len(ph) and ph[j + 1]:
                j += 1
            drop = float(np.nanmax(T[i:j + 1, c['act_before']] - T[i:j + 1, c['act_after']]))
            vdrop = float(v[max(i - 1, 0)] - np.min(v[i:min(j + 20, len(v))]))
            ev.append(dict(s=round(float(s[i]), 1), dur=round(float((j - i + 1) * dt), 2), cmd_drop=round(drop, 2),
                           speed_drop=round(vdrop, 2), true_gap=None if not np.isfinite(gap[i]) else round(float(gap[i]), 1),
                           trk_gap=None if not np.isfinite(T[i, c['trk_gap']]) else round(float(T[i, c['trk_gap']]), 1),
                           trk_vs=None if not np.isfinite(T[i, c['trk_vs']]) else round(float(T[i, c['trk_vs']]), 2)))
            i = j + 1
        else:
            i += 1
    res['phantom_n'] = len(ev)
    res['phantom_t'] = round(float(np.sum(ph) * dt), 2)
    res['phantom_max_speed_drop'] = round(max([e['speed_drop'] for e in ev], default=0.0), 2)
    res['phantom_events'] = ev[:12]
    # false tracks: confirmed tracks while no opponent (solo) / non-GB time in solo
    if scenario == 'solo':
        res['solo_tracks_steps'] = int(np.sum(T[:, c['n_tracks']] > 0))
        res['solo_nonGB_t'] = round(float(np.sum(mode > 0) * dt), 2)
    # (b) first frames after a new target id
    fd = []
    ids = T[:, c['opp_id']]
    for oid in [x for x in np.unique(ids) if x >= 0][:6]:
        j = np.where(ids == oid)[0][:12]
        fd.append(dict(id=int(oid), s=round(float(s[j[0]]), 1), true_gap=[round(float(x), 1) for x in gap[j[::3]]],
                       trk_gap=[round(float(x), 1) for x in T[j[::3], c['trk_gap']]],
                       true_v=[round(float(x), 2) for x in ov[j[::3]]], trk_v=[round(float(x), 2) for x in T[j[::3], c['trk_vs']]],
                       v_cap=[None if not np.isfinite(x) else round(float(x), 2) for x in T[j[::3], c['v_cap']]],
                       ego_v=[round(float(x), 2) for x in v[j[::3]]]))
    res['first_det'] = fd
    # (c) approach on the upper straight with the opponent 0-10 m ahead
    m = (s >= UPPER[0]) & (s <= UPPER[1]) & np.isfinite(gap) & (gap > 0) & (gap < 10.0)
    if m.sum() > 8:
        cv = T[m, c['cmd_v']]
        vv = v[m]
        dcmd = np.diff(cv) / dt
        dv = np.diff(vv) / dt
        res['approach'] = dict(n=int(m.sum()), v_in=round(float(vv[0]), 2), v_min=round(float(vv.min()), 2),
                               cmd_decel_max=round(float(-dcmd.min()), 2) if len(dcmd) else 0.0,
                               speed_decel_max=round(float(-dv.min()), 2) if len(dv) else 0.0,
                               cmd_reversals=int(np.sum(np.diff(np.sign(np.round(dcmd, 1))) != 0)) if len(dcmd) > 2 else 0,
                               t_trail=round(float(np.sum(mode[m] == 1) * dt), 2), t_ot=round(float(np.sum(mode[m] == 2) * dt), 2))
    res['passes'] = int(np.sum(np.diff((np.isfinite(gap) & (gap < -1.0)).astype(int)) == 1)) if np.isfinite(gap).any() else 0
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--scenario', default='solo', choices=list(SCENARIOS))
    ap.add_argument('--runs', type=int, default=4)
    ap.add_argument('--laps', type=int, default=3)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--config', default=os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config/agent_preview_race161g_finL_vg.yaml'))
    ap.add_argument('--h2h_cfg', default=None, help="default: the config's own h2h_cfg, else h2h_final_L.yaml (until 12/16 11:20 the default REPLACED "
                    "the race configs' h2h_final_L_trail.yaml by the overtaking one)")
    ap.add_argument('--set', nargs='*', default=[])
    ap.add_argument('--self_returns', type=float, default=0.0, help='share of scans with our box at 0.22-0.31 m, -130..-50 deg')
    ap.add_argument('--f_prior', type=float, default=0.0, help='filter prototype: new-track speed prior x plan speed')
    ap.add_argument('--f_capslew', type=float, default=0.0, help='filter prototype: cap fall limit [m/s^2] outside the RSS gap')
    ap.add_argument('--f_farconfirm', type=int, default=0, help='filter prototype: measurements needed for a track > 5 m ahead')
    ap.add_argument('--phys', default=os.environ.get('SIM_PHYS', 'car'), choices=['car', 'cb1'], help='car = fit on the car logs (12/16 r159: CAR_p50 '
                    '+ process noise + held commands for lost scans), cb1 = the older calibration (yaw inertia ~4x too small)')
    ap.add_argument('--h2h_csv', action='store_true', help='also write the node\'s h2h CSV log')
    ap.add_argument('--paired', action='store_true', help='(12/16 19:00) solo/dyn/static/behind: reseed the simulator and the scan noise per run '
                    '(seed x 1000 + run): run r starts the same in every config (without it a longer run shifts every later spawn)')
    ap.add_argument('--lead_v', default='0.8', help="(12/16 20:20) slowlead: the leader's constant speed [m/s] or 'replay' (car 1940 pulled box)")
    ap.add_argument('--obst_set', default='straight', choices=list(OBST_SETS), help='(12/16) obst scenario: which object list')
    ap.add_argument('--obst_run_in', type=float, default=18.0, help='(12/16) obst: ego starts this far [m] before the object')
    ap.add_argument('--hold', default='', help='(12/16 B1) KIND:S:DUR, KIND stop|sg|tele: one hold of DUR s when the ego first passes s = S '
                    'after 3 s (solo/dyn/static/behind); see install_hold')
    ap.add_argument('--ztrace', action='store_true', help='(12/16 B1) save per policy call [t, z, action, pushed] (RMA models)')
    ap.add_argument('--out', default='/tmp/claude-1000/s/822700645467/scratchpad/h2hsim/out')
    ap.add_argument('--tag', default='t')
    a = ap.parse_args()
    os.environ['SIM_PHYS'] = a.phys                                 # read by the simulator child process
    if a.scenario in SIT:
        run_sit(a)
    else:
        run(a)


if __name__ == '__main__':
    main()
