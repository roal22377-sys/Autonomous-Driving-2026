#!/usr/bin/env python

import os
import sys
import time
_SDBG = bool(__import__('os').environ.get('AGENT_STAGE_DBG'))   # (12/17 P49) speed-stage trace for the simulator (default off)
import threading
sim_path = 'src/f1tenth'
sys.path.append(sim_path)
from utils.vectorize import RunningMeanStd
from utils.race_mode import scan_moved      # (12/17) loc_still: share of beams changed between two scans
from utils.observation import get_obs_config, make_observation, ActionHistory, get_kick_config, apply_start_kick, \
    apply_speed_slew, get_slew_config, apply_speed_jerk, \
    get_pulse_config, pulse_cap_profile, apply_pulse_cap

import rclpy
import rclpy.duration
from rclpy.time import Time
from rclpy.node import Node
import torch
from easydict import EasyDict
from ruamel.yaml import YAML
from collections import deque

from sensor_msgs.msg import LaserScan
from nav_msgs.msg import Odometry
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
try:
  from std_msgs.msg import Header as StdHeader       # (12/17 fast release) /teleop_release, /teleop_release_mux, /teleop_release_ack
except ImportError:                                  # (simulator stubs without std_msgs)
  StdHeader = None
import numpy as np


class AsyncLog:
  '''(12/17 ready) a CSV log written by a background thread: the scan callback only appends a string (never waits for the disk).
  The car's start-up stall ~30 s after the session start (bag + node) is a BLOCKED process, not a starved one (process CPU falls to
  ~53 %, load rises, FEWER involuntary switches); a file write in the callback must never be part of it'''

  def __init__(self, path, period=0.5):
    self.f = open(path, 'w', buffering=1 << 16)
    self.q, self.lock, self.closed, self.period = [], threading.Lock(), False, period
    self.ev = threading.Event()
    self.th = threading.Thread(target=self._run, daemon=True, name='asynclog')
    self.th.start()

  def write(self, s):
    with self.lock:
      self.q.append(s)

  def flush(self):
    self.ev.set()

  def _drain(self):
    with self.lock:
      q_, self.q = self.q, []
    if q_:
      self.f.write(''.join(q_))
      self.f.flush()

  def _run(self):
    while not self.closed:
      self.ev.wait(self.period)
      self.ev.clear()
      try:
        self._drain()
      except Exception:                   # noqa: BLE001 (a full disk must not stop the car)
        pass

  def close(self):
    if self.closed:
      return
    self.closed = True
    self.ev.set()
    try:
      self._drain()
      self.f.close()
    except Exception:                     # noqa: BLE001
      pass


class RmaPolicy:
  '''RMA (gpu-sim branch): z = phi(history of [normalized obs, clamped action], `hist` steps), action = pi([obs, z]).
  Called like actor.pt (normalized obs in, .loc out); every call pushes this step into the history.'''

  def __init__(self, path, obs_dim, device, jit=False, fuse=True):
    import utils.rma_nets  # noqa: F401  (the pickled Adaptation / Encoder classes)
    self.fuse = fuse
    t0_ = time.perf_counter()
    ck = torch.load(path, map_location='cpu', weights_only=False)
    t1_ = time.perf_counter()
    self.base, self.phi = ck['base_module'].to(device).eval(), ck['phi_module'].to(device).eval()
    if device.type == 'cuda':
      torch.cuda.synchronize()
    t2_ = time.perf_counter()
    self.phases = {'torch.load': t1_ - t0_, 'to_device': t2_ - t1_}     # (12/17 ready <= 10 s) where the model load time goes
    self.H, self.z_dim, self.obs_dim, self.device = int(ck['hist']), int(ck['z_dim']), obs_dim, device
    if self.base.fc1.in_features != obs_dim + self.z_dim:
      raise RuntimeError(f'RMA pi takes {self.base.fc1.in_features} inputs, obs_dim {obs_dim} + z {self.z_dim}')
    self.fn, self.jit_note = None, 'eager'
    if jit:
      try:
        self.fn, self.jit_note = self.trace()
      except Exception as e:              # noqa: BLE001 (an old torch / an odd checkpoint: eager as before)
        self.fn, self.jit_note = None, f'eager (TorchScript failed: {e!r})'
    self.reset()
    self.phase_note = ', '.join(f'{k_} {v_:.2f}' for k_, v_ in self.phases.items()) + ' s'

  def step(self, s, hist):
    '''one eager step: (action, the history with this step pushed)'''
    z = self.phi(hist)
    a = torch.clamp(self.base(torch.cat([s, z], -1)).mean, -1, 1)
    return a, torch.cat([hist[:, 1:], torch.cat([s, a], 1)[:, None]], 1)

  def trace(self):
    '''(12/16 23:20, car 2204: 11 /drive gaps > 100 ms while following) the same step as ONE TorchScript call. Every eager torch
    op releases the GIL and must take it back: with the PF thread busy in Python each of the ~50 ops of this step can wait up to
    the switch interval (PC test, one Python thread busy, 5 ms switch: eager 240 ms median, TorchScript 16 ms; idle: 0.27 / 0.22
    ms). Kept only if it gives the eager result (to 1e-5) on random inputs (else eager, as before)'''
    import warnings
    if not self.fuse:                     # (12/17 ready) no runtime kernel fusion: no NVRTC compiles at start-up (same results)
      for f_ in ('_jit_override_can_fuse_on_gpu', '_jit_set_texpr_fuser_enabled'):
        try:
          getattr(torch._C, f_)(False)
        except Exception:                 # noqa: BLE001
          pass
    for p_ in list(self.base.parameters()) + list(self.phi.parameters()):
      p_.requires_grad_(False)          # inference only; a traced function cannot hold tensors that require grad
    s0 = torch.zeros(1, self.obs_dim, dtype=torch.float32, device=self.device)
    h0 = torch.zeros(1, self.H, self.obs_dim + 2, dtype=torch.float32, device=self.device)
    with torch.no_grad(), warnings.catch_warnings():
      warnings.simplefilter('ignore')     # TracerWarning: the Normal's argument check becomes a constant
      t_ = time.perf_counter()
      self.step(s0, h0)                   # first eager call (CUDA kernels / cuBLAS load)
      self.phases['first_call'] = time.perf_counter() - t_
      t_ = time.perf_counter()
      fn = torch.jit.trace(self.step, (s0, h0), check_trace=False)
      self.phases['trace'] = time.perf_counter() - t_
      t_ = time.perf_counter()
      g = torch.Generator(device='cpu').manual_seed(0)
      d = 0.0
      for k_ in range(3):                 # (12/17 ready: 8 -> 3 checks)
        s_ = torch.randn(1, self.obs_dim, generator=g).to(self.device)
        h_ = torch.randn(1, self.H, self.obs_dim + 2, generator=g).to(self.device) * (0.0 if k_ == 0 else 1.0)
        a1, h1 = self.step(s_, h_)
        a2, h2 = fn(s_, h_)
        d = max(d, float((a1 - a2).abs().max()), float((h1 - h2).abs().max()))
      if not d <= 1e-5:                   # (PC: 0 exactly; a fused kernel on the car may round differently in the 7th digit)
        raise RuntimeError(f'TorchScript differs from eager by {d:.2e}')
      self.phases['check'] = time.perf_counter() - t_
      t_ = time.perf_counter()
      for _ in range(4):                  # the profiling executor optimizes during the first calls: not while driving
        fn(s_, h_)
      if self.device.type == 'cuda':
        torch.cuda.synchronize()
      self.phases['warm'] = time.perf_counter() - t_
      t_ = time.perf_counter()
      for _ in range(5):
        fn(s_, h_)
      if self.device.type == 'cuda':
        torch.cuda.synchronize()
      t_j = (time.perf_counter() - t_) / 5   # (12/17 ready: the 20 + 20 call eager / script benchmark is gone)
    return fn, f'TorchScript (one call per step, = eager to {d:.0e}; {t_j * 1e3:.2f} ms here{"" if self.fuse else ", no fusion"})'

  def reset(self):
    self.hist = torch.zeros(1, self.H, self.obs_dim + 2, dtype=torch.float32, device=self.device)
    self.prev_hist = None

  def __call__(self, state):
    s = state.reshape(1, -1)
    with torch.no_grad():
      if self.fn is not None:
        a, h_new = self.fn(s, self.hist)
        if not bool(torch.isfinite(a).all()):
          raise ValueError(f'RMA action not finite: {a}')   # (eager: the Normal's argument check raised here)
      else:
        a, h_new = self.step(s, self.hist)
      self.prev_hist = self.hist
      self.hist = h_new
    return EasyDict(loc=a[0])

  def undo_last(self):
    '''(12/16 B1) take this step back out of the history (a HELD step: the car did not do what the policy asked)'''
    if getattr(self, 'prev_hist', None) is not None:
      self.hist, self.prev_hist = self.prev_hist, None

  def override_last(self, a):
    '''(12/12) switching: the action actually executed replaces this step's own action in the history'''
    a = torch.as_tensor(np.asarray(a, dtype=np.float32), device=self.device).reshape(1, -1)
    self.hist[:, -1, self.obs_dim:] = torch.clamp(a, -1, 1)

ODOM_TIMEOUT = 0.5      # [s] don't drive if the speed reading is older than this
TELEOP_HOLD = 0.25      # [s] a /teleop message newer than this = the keyboard (mux priority 100, timeout 0.2 s) has the car
MUX_TELEOP_TIMEOUT = 0.2   # [s] mux.yaml joystick timeout: without an explicit release the mux passes /drive this long after the last /teleop
VESC_SERVO_RANGE = (0.0, 1.0)   # VESC firmware clamps the servo output to this, whatever vesc.yaml says

def steering_command_limits(vesc_config):
    '''
      Steering commands the servo can actually reach: servo = gain*cmd + offset, clipped by
      vesc_driver to [servo_min, servo_max] and by the VESC to [0, 1]. With the straight-ahead
      offset 0.558 the left end is 1.0 - 0.558 = 0.442, less than the policy's 0.497.
      Returns (min_cmd, max_cmd), or None if the file can't be read.
    '''
    with open(vesc_config, 'r') as f:
      cfg = YAML().load(f)
    p = next(iter(cfg.values()))['ros__parameters']
    gain = float(p['steering_angle_to_servo_gain'])
    offset = float(p['steering_angle_to_servo_offset'])
    lo = max(float(p.get('servo_min', 0.0)), VESC_SERVO_RANGE[0])
    hi = min(float(p.get('servo_max', 1.0)), VESC_SERVO_RANGE[1])
    a, b = (lo - offset) / gain, (hi - offset) / gain
    # small margin: the command is float32, and 0.442 + 0.558 can land a hair above 1.0
    margin = 5e-4
    return min(a, b) + margin, max(a, b) - margin

def normalize_speed(speed, minimum, maximum):
    return (speed - (maximum + minimum)/2.0) / ((maximum - minimum)/2.0)

def unnormalize_speed(value, minimum, maximum):
    temp_a = (maximum - minimum)/2.0
    temp_b = (maximum + minimum)/2.0
    temp_a = np.ones_like(value)*temp_a
    temp_b = np.ones_like(value)*temp_b
    return temp_a*value + temp_b

class AgentNode(Node):

  def _pf_args(self):
    a = {'method': 'pf', 'n_particles': int(self.get_parameter('pf_particles').value)}
    if self.odom_yaw_fit is not None:        # the odometry is already scaled: the filter's own turn factors are around 1 now
      a.update(yaw_scale=(0.6, 1.5), gate_yaw_scale=1.0, stuck_yaw_scales=(1.0, 1.3, 0.7))
    for k in ('confirm_path', 'inject_odom'):
      v = float(self.get_parameter('pf_' + k).value)
      if v >= 0:
        a[k] = v
    om_ = str(self.get_parameter('pf_offmap_mask').value or '').strip()
    if om_:                                  # (12/17 P49) leave object-sized off-map points near the car out of the filter
      a['offmap_mask'] = tuple(float(q) for q in om_.split(','))
    for k in ('stuck_test', 'dir_prior', 'ms_check', 'gate'):
      st = str(self.get_parameter('pf_' + k).value).lower()
      if st in ('true', 'false'):
        a[k] = st == 'true'
    ar_ = float(self.get_parameter('loc_amb_refine').value or 0.0)
    if ar_ > 0:
      a['amb_refine'] = ar_                  # (12/17 P49) the first start search decides look-alike places by a full fit (localizer)
    self.get_logger().info(f'[preview] particle filter {a}')
    return a
  def __init__(self):
    super().__init__('agent_node')
    self.declare_parameter('name', 'il?ppo?sac?')
    self.declare_parameter('algo_idx', 1)
    self.declare_parameter('scan_topic', 'scan')
    self.declare_parameter('drive_topic', 'drive')
    self.declare_parameter('odom_topic', 'odom')
    self.declare_parameter('teleop_topic', 'teleop')   # keyboard commands (mux, higher priority than the agent)
    self.declare_parameter('speed_limit', 0.0)     # [m/s] cap on commanded speed for practice runs; <= 0 disables
    # [m/s] low-speed test mode (> 0 enables, needs speed_limit): the policy's capped range
    # [min_speed, speed_limit] is stretched to [speed_min, speed_limit] on the car, and /odom is mapped
    # back the other way, so the policy keeps seeing the speeds it was trained on. <= 0 disables.
    self.declare_parameter('speed_min', 0.0)
    # extra steering on the car, per side (1.0 = as calibrated). The real car turns less than the sim
    # for the same command (11/23 log: left 0.74, right 0.89 of the sim's yaw rate), so the command is
    # multiplied by these before the servo clip. The action history gets the command divided back, so
    # the policy still sees the steering it asked for.
    self.declare_parameter('steer_gain_left', 1.0)
    self.declare_parameter('steer_gain_right', 1.0)
    # (12/04) per-side steering map, applied after the gains and the clip: "in:out,in:out,..." in servo-command units
    # (magnitudes, increasing), linear in between, identity beyond the table ends. Makes the real turn per command
    # match the old link when the linkage is not linear (e.g. "0.2:0.3,0.3:0.38"). '' = off. The history keeps the
    # unmapped command (what the policy asked for).
    self.declare_parameter('steer_map_left', '')
    self.declare_parameter('steer_map_right', '')
    # servo calibration, to clip steering to what the servo can reach (relative to ~/ros2_ws like sim_path)
    self.declare_parameter('vesc_config', 'src/f1tenth_ros/f1tenth_stack/config/vesc.yaml')
    # plan B (MAP_TOOL.md): models with the track-preview input need the course and its map (tools/map_session.sh)
    self.declare_parameter('course', '')          # e.g. src/f1tenth/installation/maps_real/Practice1126.npz
    self.declare_parameter('map_dir', '')         # e.g. maps/run_1126_1030 (map.yaml / map.pgm of the same run)
    self.declare_parameter('laser_x', 0.13)       # [m] base_link -> laser (bringup_launch.py static transform)
    self.declare_parameter('loc_stride', 3)       # every n-th beam for the scan matching (4 if a step takes > 10 ms)
    # (12/03) 'icp': utils/localizer.ScanLocalizer (one pose, odom + ICP); 'pf': utils/localizer_pf.ParticleLocalizer
    # (particle filter after ForzaETH SynPF + ICP refinement). Offline on the 12/02 logs: pf 93-99 % valid vs icp 76-89 %
    self.declare_parameter('loc_method', 'icp')
    self.declare_parameter('pf_particles', 1500)
    # (12/05) particle-filter switches (utils/localizer_pf.py PF_DEFAULT; docs/CAR_LOC_1205.md). Negative / 'default' =
    # the code's default: pf_confirm_path 1.0 m re-find probation, pf_inject_odom 0.05, pf_stuck_test true,
    # (12/07) pf_dir_prior true (poses facing against the racing direction are unlikely), pf_ms_check true (the
    # scans of the last 2.4 m must fit the map behind the pose too)
    self.declare_parameter('pf_confirm_path', -1.0)
    self.declare_parameter('pf_inject_odom', -1.0)
    self.declare_parameter('pf_stuck_test', 'default')
    self.declare_parameter('pf_dir_prior', 'default')
    self.declare_parameter('pf_ms_check', 'default')
    # (12/13) pf_gate (default true in the code): while lost for < 15 m, re-finds only near the pose dead-reckoned from the
    # last valid one (run 1900: the course-wide search took the 180 deg look-alike pose on a stale map -> wall)
    self.declare_parameter('pf_gate', 'default')
    # (12/17 P49, car 0811: the opponent car's points pulled the PF, 101 'localization lost' in bursts while it was close)
    # pf_offmap_mask 'r_near,d_off,min_run,max_span,frac_max' (utils/localizer_pf.py PF_DEFAULT offmap_mask); '' = off
    self.declare_parameter('pf_offmap_mask', '')
    # (12/13) localization lost longer than lost_cap_after [s] -> speed at most lost_cap [m/s] (the model keeps driving on
    # LiDAR with a zero preview). 0 = off
    self.declare_parameter('lost_cap', 0.0)
    # (12/13) no braking below nobrake_below [m/s]: a speed command below the speed while slower than this becomes
    # 'coast' (no negative motor current). The VESC (sensorless) faults (ABS_OVER_CURRENT, motor off ~1.5 s) came from
    # braking at 1.0-2.0 m/s in the hairpins (12/13: 11 of 12). Commands below nobrake_min_cmd (a deliberate stop) and
    # H2H trailing / overtaking are not changed. The simulator has the same rule (gpu_sim NOBRAKE_V). 0 = off
    self.declare_parameter('nobrake_below', 0.0)
    self.declare_parameter('nobrake_min_cmd', 0.6)
    # (12/13) gentle braking onset at low speed: below slew_low_v [m/s] the speed command falls at most slew_low_down
    # [m/s^2] (acceleration untouched). 12/13 + 12/11 logs: low-speed drive->brake switches faulted 0.5 % with gentle and
    # 4.6 % with sharp command drops; sim (model 91, Qualify1213): 5 laps 72.25 -> 72.28 s, low-grip finish 7 -> 9 / 16.
    # The simulator has the same rule (gpu_sim SLEW_LOW_DOWN). H2H trailing / overtaking excepted. 0 = off
    self.declare_parameter('slew_low_down', 0.0)
    self.declare_parameter('slew_low_v', 2.5)
    # (12/15, user idea, debate_1214 r82-r85) speed FLOOR near full steering lock: when the policy's raw steering |a0| >= lock_cmd
    # (fraction of max_steer, 0.88 ~ 0.44 rad) the speed command is raised to at least lock_vfloor [m/s, policy units]. The car
    # crawled the hairpins at 1.2-1.4 m/s (cmd < 1.8 in 30-55 % of full-lock time, 12/15 1643). Sim (91, Qualify1214, N02):
    # 1.8 -> 80.22 s 31/32 (none 81.10 31/32), 2.0 -> 80.75 30/32, >= 2.2 -> 0/32 (outer wall). Not while localization is lost,
    # the fallback drives, the command is a stop, or H2H trails / overtakes. The simulator has the same rule (gpu_sim LOCK_VFLOOR).
    # 0 = off (default)
    # (12/15, debate r114/r115) LiDAR SELF-MASK for our own detection box: 'deg_lo:deg_hi:r_max;...' -> returns closer than r_max [m] in
    # [deg_lo, deg_hi] (0 = straight ahead, + = left) are replaced by range_max before the policy, the localization and the H2H detector
    # see the scan (1658 / 1713: the box at 0.22-0.31 m on the right, -130..-50 deg, in 13-52 % of moving scans). '' = off
    self.declare_parameter('self_mask', '')
    self.declare_parameter('lock_vfloor', 0.0)
    # (12/16, user: use the maximum acceleration; debate r122) THROTTLE FLOOR: car run 2140 drew >= 27 A only 40 % of the accelerating
    # time (cmd only +0.55 m/s above odom; 10-18 A mean after the apexes). While the policy is NOT braking (cmd >= odom - push_eps) and
    # |policy steer| <= push_steer, the command is raised to min(odom + push_dv, braking envelope of the preview plan x push_scale over
    # push_win_m at push_abrake, cap) -> full motor current out of corners. Braking stays the policy's. Not while localization is lost, the
    # fallback drives, teleop, or H2H trails / overtakes. Same rule in the simulator (gpu_sim PUSH_DV). 0 = off (default)
    # (12/16, user: corners far too slow) SECTION SPEED FLOOR: 's0:s1:scale;...' [m along the course line]: inside a section the speed
    # command is at least scale x the braking envelope of the preview plan (min over section_win_m ahead of sqrt(v_j^2 + 2 a d_j), a =
    # section_abrake) -> a true minimum speed (also while the policy brakes) that never exceeds what the plan can still brake for.
    # Not while localization is lost, the fallback drives, teleop, or H2H trails / overtakes. Same rule in the sim (SECTION_FLOOR). '' = off
    # (12/16 shortcut) PASSAGE CONTROLLER: 's0:s1:vscale' [m along the course line]: inside the window a race-line Stanley tracker
    # (delay-compensated, passage_gains 'k_e,k_psi,delay') steers and the speed is vscale x the plan's braking envelope, both from a
    # pose corrected by scan-to-map alignment on every scan (passage_align; the PF pose is 4-9 cm off, the passage leaves 0.11 m).
    # Not while localization is lost / the fallback drives / teleop / H2H is busy. '' = off
    self.declare_parameter('passage_ctrl', '')
    self.declare_parameter('passage_gains', '2.0,0.6,0.15')
    self.declare_parameter('passage_align', True)
    self.declare_parameter('passage_noalign_v', 1.2)   # (12/16 r149) passage speed cap when the scan-to-map alignment was rejected
    self.declare_parameter('passage_alat', 0.0)        # > 0: passage speed = min(plan, sqrt(alat / |k|)) (curvature-limited) instead of vscale x plan
    self.declare_parameter('passage_pre', 6.0)
    self.declare_parameter('passage_lowv', 0.0)        # [m/s] below this the passage steering starts already in the braking zone (0 = off; 3.0 fixed 1 of 4 near-passage standing starts)          # [m] before s0: the passage speed envelope already applies (braking zone)
    self.declare_parameter('passage_link', '0.46,0.46,1.05,0.90')   # lock_l, lock_r, k_l, k_r of the calibrated steering linkage
                                                        # (wheel = lock x (k + (1 - k) x^2)) inverted for the command; '' = linear
    # (12/16 hairpin rule, branch claude/1216-hairpin-rule) extras for driving the HAIRPIN + S with the passage controller. All
    # defaults = the shortcut behaviour above (off):
    #   passage_line   course npz whose race line the controller tracks (and whose curvature sets the speed) instead of the
    #                  policy's course line ('' = the course line). The policy's preview keeps `course`; the window bounds and
    #                  passage_vtab stay in the course line's s. Meant for a line that differs from the course line only inside
    #                  the window (e.g. Final1216L_cx178: hairpin apex radii ~1.03 m instead of 0.85 m)
    #   passage_abrake [m/s^2] deceleration of the speed envelope (braking into the window and into the apexes; was 3.5)
    #   passage_vfree  with passage_alat > 0: speed = sqrt(alat / |k|) only (capped by speed_limit), NOT also the preview plan's
    #                  acceleration-limited speed -> the command rises at once on the corner exits (full motor current out)
    #   passage_vtab   's:v;s:v;...' [m along the course line : m/s] hard-coded speed table, linearly interpolated: inside its s
    #                  range the speed is at most the table (also below the curvature speed; braking envelope at passage_abrake)
    #   passage_kus    [rad s^2/m] understeer feed-forward: delta += kus x v^2 x k (the car needs more steering than tan(L k) at speed)
    self.declare_parameter('passage_line', '')
    self.declare_parameter('passage_abrake', 3.5)
    self.declare_parameter('passage_vfree', False)
    self.declare_parameter('passage_vtab', '')
    self.declare_parameter('passage_kus', 0.0)
    self.declare_parameter('passage_lead', 0.0)         # [s] (12/16 hairpin) speed command = envelope this far ahead (v x lead); 0 = off
    self.declare_parameter('passage_eyhold', 0.0)       # [m] (12/16 hairpin) on the outside of the line by more than this: no acceleration (0 = off)
    self.declare_parameter('passage_h2h', False)        # (12/16 hairpin) True: keep the controller while H2H trails / caps (speed capped by h2hClamp)
    self.declare_parameter('passage_ffla', 0.0)         # [s] (12/16 hairpin) feed-forward curvature taken v x ffla further ahead (0 = off)
    self.declare_parameter('passage_lead_acc', 0.0)     # [s] (12/16 hairpin) on the exits the command = envelope v x lead_acc ahead (0 = off)
    self.declare_parameter('passage_blend', 0.0)        # [m] (12/16 hairpin) last metres of the window: linear blend back to the policy (0 = switch)
    self.declare_parameter('passage_hist', False)       # (12/16 hairpin) True: the RMA history records the controller's action (see override_last)
    self.declare_parameter('passage_bz_m', 3.0)         # [m] window points the braking zone (s0 - pre .. s0) brakes for (was 3.0)
    # (12/17 00:30, branch claude/1216-hairpin-s-ctrl, Codex r187 s5 / r188) HAIRPIN + S CONTROLLER (hsc), default OFF. Inside hsc_win
    # (course race-line s) it owns steering AND speed through the hairpin and BOTH reversals (hairpin exit, S1 -> S2), from a table
    # of the car's own measured passes (Codex r188 tables A / B / C: offset d, command speed v, published steering u, body speed vb,
    # yaw rate r, body heading - line tangent e, per course s):
    #   pose = scan-to-map aligned PF pose, propagated by the scan age; station = continuous projection of base_link - 0.04 m
    #   steering = u(s + v x hsc_phase) + clip(-atan(k_e ed' / (v + 0.5)) - k_psi eh' - k_r er, +-max), ed / eh / er = actual -
    #              reference (offset, body heading incl. the table's e, yaw rate), ' = predicted T ahead (ed + v T (eh + T er / 2), eh + T er)
    #   speed = DIRECT command table v(s) x hsc_vscale (not a min() cap: it can rise) + clip(turn x (2 eh + 0.5 ed + 0.2 er), hsc_dv);
    #           outward of the turn by > hsc_ey_out, near a wall (predicted 0.25 s footprint < 0.15 m) or on a held alignment: no
    #           positive correction; outward: never above the wheels, k x (outward - ey_out) below them (>= min(v, 1.2))
    #   blends with the policy over hsc_blend at the window ends (the policy keeps running; hsc_hist: its RMA history gets the
    #   TRANSMITTED action). Every downstream guard still acts on the result (slew, low-speed / onset, H2H cap, emergency stop, kick).
    #   Engages only inside the entry blend (+0.3 m) and only with |ed| / |eh| <= hsc_entry; hands back to the policy for the rest of
    #   the pass (latched) on: localization lost / fallback / teleop, stale scan (> hsc_age twice), no scan-to-map alignment (held at
    #   most hsc_align_hold), H2H cap / trail / OT (now or < 1 s ago), race hold / restart / relocation / start gate / restart steering /
    #   trackers, wheel speed below hsc_vmin, |ed| / |eh| beyond hsc_abort. One [hsc] pass line per traversal (zone time s 4.8-16.9,
    #   reversal stations, clearance); per-step [hsc] lines every hsc_log steps.
    #   While it drives, the other zone rules (s2_trim, loop_trim, passage_ctrl, S2 lead / floor, hairpin H/V) stand aside.
    self.declare_parameter('hsc', False)
    self.declare_parameter('hsc_tab', '')                # 's,d,v,u,vb,r,e;...' course s [m]: offset d [m, + left of the course line], DIRECT speed
                                                         # command v [m/s], steering FF u [rad, published], body speed vb, yaw rate r [rad/s],
                                                         # body heading - line tangent e [rad] (Codex r188 tables, scan-refined car poses)
    self.declare_parameter('hsc_win', '4.0:17.5')        # [m] course s: controller window (engages only inside the entry blend + 0.3 m)
    self.declare_parameter('hsc_blend', '0.5,0.6')       # [m] entry, exit blend with the policy
    self.declare_parameter('hsc_gains', '2.0,0.8,0.145,0.035,0.14')   # k_e, k_psi, T (prediction) [s], k_r [s], max |correction| [rad]
    self.declare_parameter('hsc_phase', 0.006)           # [s] FF / speed lookup v x phase ahead of the propagated station
    self.declare_parameter('hsc_vscale', 1.0)            # x the speed table (and the body-speed reference)
    self.declare_parameter('hsc_slow', '0,1.0')          # 'n,scale': the first n engaged passes of this node at speed x scale (car commissioning)
    self.declare_parameter('hsc_kv', 0.0)                # [1/s] speed correction from the body-speed error (0: wheel odometry is not body speed)
    self.declare_parameter('hsc_dv', '-0.80,0.10')       # [m/s] bounds of the speed correction (turn x (2 eh + 0.5 ed + 0.2 er) + kv (vb - v))
    self.declare_parameter('hsc_ey_out', 0.08)           # [m] outward of the turn by more: no positive correction, never above the wheels
    self.declare_parameter('hsc_ey_k', 4.0)              # [m/s per m] ... and the speed command below the wheel speed by k x (outward - ey_out)
    self.declare_parameter('hsc_abort', '0.15,0.25')     # |ed| [m], |eh| [rad] beyond -> policy for the rest of the pass
    self.declare_parameter('hsc_entry', '0.10,0.12')     # |ed| [m], |eh| [rad] at most to engage (else 675 drives this pass)
    self.declare_parameter('hsc_age', 0.06)              # [s] scan age (car clock) above this on 2 steps in a row -> policy
    self.declare_parameter('hsc_align', True)            # scan-to-map aligned pose (as passage_align)
    self.declare_parameter('hsc_align_hold', 0.10)       # [s] a rejected alignment: PF pose + the last correction for at most this long
    self.declare_parameter('hsc_vmin', 1.0)              # [m/s] wheel speed below: no controller (standing start / restart in the zone)
    self.declare_parameter('hsc_stand', 6.0)             # [s] no controller within this time after the car stood (standing lap -> 675)
    self.declare_parameter('hsc_hist', True)             # the RMA history records the transmitted action on controller steps
    self.declare_parameter('hsc_log', 2)                 # per-step [hsc] log line every n-th controller step (0 = pass summary only)
    self.declare_parameter('section_floor', '')
    self.declare_parameter('section_abrake', 3.5)
    self.declare_parameter('section_cap', '')          # (12/16) 's0:s1:v,...' speed caps along the race line ('' = off)
    # (12/17 P40, run 60) hairpin apex: 'start the throttle earlier and gentler'. section_vfloor 's0:s1:v,...' = command >= v [car m/s]
    # (the name section_floor is taken: scale x braking envelope); section_rise 's0:s1:a,...' = the sent command rises <= a [m/s^2].
    # Solo / plain racing only: not under any H2H cap or mode, teleop, lost, race hold / restart, relocation / start gate, within
    # section_vf_stand s of a standstill, or below section_vf_wheel wheel speed; never above the speed limit. '' = off
    self.declare_parameter('section_vfloor', '')
    self.declare_parameter('section_rise', '')
    self.declare_parameter('section_vf_wheel', 1.0)
    self.declare_parameter('section_vf_stand', 2.0)
    self.declare_parameter('section_win_m', 12.0)
    # (12/16 22:50, Codex r186 A5) S2 TROUGH TRIM, off by default: in the S2 trough (course s window, near the line, left lock,
    # wheels 1.90-2.55 m/s, fresh pose / scan, nothing else intervening) the guarded command u0 becomes
    # u0 + min(dv, max(0, target - u0)); after the window the raised floor falls at s2_trim_taper (no new downward step)
    self.declare_parameter('s2_trim', False)
    self.declare_parameter('s2_trim_win', '14.15:14.75')   # [m] course race-line s (moves with the line if the line is moved rigidly)
    self.declare_parameter('s2_trim_ey', 0.10)             # [m] |lateral error to the race line| at most
    self.declare_parameter('s2_trim_epsi', 10.0)           # [deg] |heading error to the race line| at most
    self.declare_parameter('s2_trim_steer', 0.45)          # sent steering command above this (left = +)
    self.declare_parameter('s2_trim_v', '1.90:2.55')       # [m/s] wheel speed (odom) range
    self.declare_parameter('s2_trim_target', 1.75)         # [m/s] the command is raised toward this ...
    self.declare_parameter('s2_trim_dv', 0.15)             # [m/s] ... by at most this
    self.declare_parameter('s2_trim_age', 0.06)            # [s] max scan age (car clock) and control step
    self.declare_parameter('s2_trim_taper', 1.5)           # [m/s^2] fall of the raised floor after the window
    self.declare_parameter('s2_trim_hist', True)           # the RMA history records the speed actually sent on trimmed steps
    # (12/16 22:50, Codex r186 B2) LOOP-ENTRY TRIM, off by default: the speed request - loop_trim_dv x w(s), w = 0 -> 1 over s0..s1
    # (cosine), 1 to s2, 1 -> 0 over s2..s3; steering untouched, the guards act on the result as on the policy's own braking
    self.declare_parameter('loop_trim', '')                # 's0:s1:s2:s3' [m, course race-line s] ('' = off)
    self.declare_parameter('loop_trim_dv', 0.15)           # [m/s]
    # (12/16 22:50, Codex r186 C2) LAUNCH TRACTION TEST, off by default: the FIRST launch of this node only (never a race-mode
    # restart / recovery): command <= launch_hold_v for launch_hold_t after the first sent positive command, then the ceiling
    # rises at launch_ramp until the policy's command is below it. Start kick, start gate and every VESC guard unchanged
    self.declare_parameter('launch_test', False)
    self.declare_parameter('launch_hold_v', 2.0)           # [m/s, car]
    self.declare_parameter('launch_hold_t', 0.20)          # [s]
    self.declare_parameter('launch_ramp', 6.0)             # [m/s^2] (= speed_slew_up)
    # (12/17 00:00, Codex r187 7.3) launch_mode 'slip' (launch B): ceiling max(2.0 - 2.0 max(t - 0.10, 0), launch_body_acc x
    # max(t - 0.12, 0) + launch_margin, wheels + 0.12), rate-limited +6 / -2 m/s^2; after launch_hold_t (0.6) +launch_ramp to the policy
    self.declare_parameter('launch_mode', 'hold')          # 'hold' (run 34) | 'slip' (run 41)
    self.declare_parameter('launch_body_acc', 3.0)         # [m/s^2] assumed body acceleration (slip mode)
    self.declare_parameter('launch_margin', 0.45)          # [m/s] allowed wheel speed above the body estimate (slip mode)
    self.declare_parameter('launch_wheel_margin', 0.12)    # [m/s] (12/17) slip mode: ceiling >= wheels + this (Codex softer candidate 0.42)
    # (12/17 fast release, Codex r189 4) the keyboard's `r` (s -> r) is announced by key_teleop on teleop_release_topic. With
    # fast_release the node forwards it to the mux (mux_release_topic): the mux drops the teleop input at once (instead of its
    # 0.2 s timeout) and acknowledges on mux_release_ack_topic; from that ack the node drives (teleop no longer active, the
    # launch_test arms). Any later /teleop message (s, space, arrows) takes the car back at once, in the mux and here; /teleop
    # messages arriving < release_grace s after the release were sent before `r` and are ignored. Without the ack (old mux
    # binary) everything stays as before. The release / mux ack / first command / first wheel motion are logged ([launch]).
    self.declare_parameter('fast_release', False)
    self.declare_parameter('teleop_release_topic', 'teleop_release')
    self.declare_parameter('mux_release_topic', 'teleop_release_mux')
    self.declare_parameter('mux_release_ack_topic', 'teleop_release_ack')
    self.declare_parameter('release_grace', 0.05)          # [s] (= mux.yaml release_grace)
    # (12/17 00:00, Codex r187 4.2) S1 -> S2 STEERING LEAD, off by default (steer_lead 0): on a right -> left steering transition in the
    # window the policy's steering angle d0 [rad] becomes d0 + w(s) x min(steer_lead_max, steer_lead x rate), rate = max(0, (d0 -
    # d0 70 ms ago) / 0.07) from the UNMODIFIED policy steering; w = 0 -> 1 -> 1 -> 0 over the 4 window points
    # (12/17 r202 sec. 2) additive steering 'rad:s0:s1:s2:s3[,...]' [rad physical, + = left; course race-line s: ramp s0 -> s1, full, ramp
    # s2 -> s3], at most 0.04 rad, the sent command goes into the model history. Same checks as steer_lead: solo clear, steer_lead_ey,
    # steer_lead_epsi, steer_lead_v, steer_lead_clear, ab_pattern. An entry may carry its own limits instead: ...:s3:ey:epsi:v0:v1:clear
    # (|e_y| m, heading deg left at most, speed range m/s, left clearance m at least), e.g. for the hairpin approach at 4-6 m/s. '' = off
    self.declare_parameter('steer_add', '')
    # (12/17 11:10) earlier, gentler braking before the hairpin: 's0:s1:v,...' [m course race-line s, car m/s] speed caps as section_cap, but SOLO
    # only (ruleClear: no H2H cap / following / restart / hold / lost / teleop) and switched per lap by ab_pattern ('-BAABBA' with ab_gate 20:
    # lap 1 off, laps 2-7 on off off on on off; no pattern = always on). Only lowers the command, before every speed guard; one [acap] line
    # per pass. The speed actually sent goes into the model history. '' = off
    self.declare_parameter('approach_cap', '')
    self.declare_parameter('steer_lead', 0.0)              # [s] lead time (0.015 / 0.025; 0 = off)
    self.declare_parameter('steer_lead_win', '11.90:12.15:12.65:12.90')   # [m] course race-line s
    self.declare_parameter('steer_lead_max', 0.09)         # [rad] largest added angle
    self.declare_parameter('steer_lead_ey', 0.12)          # [m] |ey| at most
    self.declare_parameter('steer_lead_v', '1.9:3.2')      # [m/s] wheel speed range
    self.declare_parameter('steer_lead_clear', 0.10)       # [m] LiDAR clearance on the left of the body (and 0.4 m ahead) at least
    self.declare_parameter('steer_lead_epsi', 8.0)         # [deg] no lead when already this far left of the line heading
    # (12/17 00:00, Codex r187 4.3) s2_trim candidate C: a rising floor table instead of the single target, latched per pass on the
    # heading error at s2_trim_latch_s ('' = no latch)
    self.declare_parameter('s2_trim_floor', '')            # 's:v,...' [m, m/s] ('' = run-32 rule: s2_trim_target)
    self.declare_parameter('s2_trim_latch', '')            # 'lo:hi' [deg] node heading error (preview e_psi, + = left) at latch_s
    self.declare_parameter('s2_trim_latch_s', 14.0)
    # (12/17 00:00, Codex r187 6.2) IN-RUN A/B: segments between crossings of the course s ab_gate (on the long straight, outside every
    # rule window); segment 0 = from the start (standing lap), segment k = pattern[k]: 'B' = this config's rule(s) on, 'A' / '-' = off;
    # after the pattern: off. '' = no A/B (the rules are on whenever their own parameters say so)
    self.declare_parameter('ab_pattern', '')
    self.declare_parameter('ab_gate', 20.0)
    self.declare_parameter('push_dv', 0.0)
    self.declare_parameter('push_eps', -0.05)          # -0.05: engage only on a positive speed demand (cmd >= odom + 0.05, r123)
    self.declare_parameter('push_sectors', '')        # 's0:s1;...' [m along the course line] where the floor may act; '' = everywhere
    self.declare_parameter('push_steer', 0.6)
    self.declare_parameter('push_scale', 0.9)
    self.declare_parameter('push_abrake', 3.5)
    self.declare_parameter('push_win_m', 9.0)
    self.declare_parameter('lock_cmd', 0.88)
    # (12/15, debate r98/r99) VESC cut-out guard (ABS_OVER_CURRENT at drive->brake 2.2-3.4 m/s on 12/15), VESC limits untouched:
    # slew_low_cmd: the low-speed fall limit (slew_low_down below slew_low_v) is applied when min(odom, previous command) < slew_low_v
    # (12/15 logs: 2-5 % of low-speed steps fell faster than the limit, 76-96 % of them at odom 2.0-2.5 m/s).
    # brake_onset_rate / brake_onset_t: for brake_onset_t [s] after a braking onset (command drops below odom - 0.3 m/s after not
    # braking) the command falls at most brake_onset_rate [m/s^2], at any speed. Not for stops (command 0), lost localization,
    # the fallback, teleop or H2H trailing. The simulator has the same rules (gpu_sim SLEW_LOW_CMD / BRAKE_ONSET_*). 0 / False = off
    self.declare_parameter('slew_low_cmd', False)
    self.declare_parameter('brake_onset_rate', 0.0)
    self.declare_parameter('brake_onset_t', 0.2)
    self.declare_parameter('brake_onset_vmax', 4.0)   # (12/15 user: 0.1 s matters) onset limit only below this speed (cut-outs 2.2-3.4 m/s)
    self.declare_parameter('lost_cap_after', 0.2)
    # (12/05) localization in its own thread: the policy runs at every scan (40 Hz, as in the simulator) with the
    # newest pose moved on to this scan by the wheel odometry. Inline (False) the particle filter (~41 ms on the
    # Jetson) runs before the policy and the node skips scans: 23-26 policy commands per second on 12/03-12/04
    # (12/02 icp 36, simulator 40). loc_max_age [s]: an older pose counts as not valid.
    self.declare_parameter('loc_async', False)
    # (12/16 14:45) 'a,b': the heading changes of the wheel odometry are multiplied by a / (1 + b v^2) before the localization uses them.
    # vesc_to_odom turns by v tan(steer) / 0.35 m; on the final floor the car turns 0.71 x that at 1.2 m/s, 0.56 at 2.6, 0.37 at 4.5, 0.22 at
    # 7.5 (4 runs of 12/15-16, against the scan-matched pose; fit '0.72,0.05'). The pose is moved on with this odometry from its scan to the
    # current one (30-60 ms): that made the heading jump 10-20 deg and lost the pose on the start straight (runs 1331, 1342). '' = off.
    # Only for the real car: the closed-loop simulator's odometry is exact.
    self.declare_parameter('odom_yaw_fit', '')
    self.declare_parameter('loc_max_age', 0.25)
    # (12/17 P39) standing exception to loc_max_age: an accepted PF result up to loc_still_age s old stays valid while the wheel odometry
    # moved <= loc_still_m m (and <= 3 deg) since its scan (no drift to bound). 0 = off (the plain age gate)
    self.declare_parameter('loc_still_m', 0.0)
    self.declare_parameter('loc_still_age', 1.0)
    self.declare_parameter('loc_still_scan', 0.12)   # ... and <= this share of the beams changed since that scan (not carried)
    self.declare_parameter('loc_still_expl', 0.75)   # ... and the PF result explains >= this share of its scan
    # localization lost longer than this [s] -> speed 0 (brake, the model keeps steering) until it is valid again.
    # The 11/25 preview model drives poorly on LiDAR alone (IL 13 r3, whole run without localization: 9 % of the
    # eval tracks at cap 8, 53 % of the short courses). <= 0: keep driving
    self.declare_parameter('lost_stop', 0.3)
    # (12/17 00:30, Codex r187 2.3 / 2.4) HAIRPIN SPEED RULES H and V, both off by default. The policy's STEERING is never touched (the
    # 12/16 hpa rule held a constant apex speed with its own steering and lost 0.13 s on the exit); only the speed command, right after
    # the unnormalization and BEFORE H2H and every VESC guard (slew +6/-9, low-speed -3, brake onset, final cap / stop act on the result).
    # s = course race-line s [m] (as s2_trim / section_cap). Left hairpin: outward = to the right (preview e_y falling).
    #   H: u = u_pol + du(s) (hp_h_table) while the policy steers left > hp_h_steer, wheels in hp_h_v, |ey| / |epsi| small, fresh pose /
    #      scan / control step (<= hp_age) and solo-clear; suppressed while the wheels are > hp_h_vfast above the good trajectory
    #      (hp_h_vref = 2122 F1/F2 wheel speed) or the car drifts outward (ey falling faster than hp_out_rate)
    #   V: u = u_pol + w(s) clip(u_tab(s) - u_pol, -hp_v_dmax, +hp_v_dmax), w = 0 -> 1 -> 1 -> 0 over hp_v_blend; the table minimum
    #      (8.95 in hp_v_table) is moved to hp_v_release. Raising needs a fresh pose / scan and no outward drift
    # A closing gate (not intervened) fades the correction at hp_taper [m/s^2] (no new brake step); H2H / restart / lost / start-stop
    # -> 0 at once (that stage shapes the command). ab_pattern (in-run A/B, see the pace rules): the rule acts only in arm B.
    self.declare_parameter('hp_h', False)
    self.declare_parameter('hp_h_table', '7.15:0,7.45:0.08,7.75:0.16,8.00:0.20,8.30:0.18,8.60:0.14,8.90:0.05,9.15:0')   # [m:m/s]
    self.declare_parameter('hp_h_steer', 0.42)       # [rad] policy steering angle left above this
    self.declare_parameter('hp_h_v', '1.8:3.4')      # [m/s] wheel speed (odom)
    self.declare_parameter('hp_h_ey', 0.12)          # [m] |e_y| at most
    self.declare_parameter('hp_h_epsi', 18.0)        # [deg] |e_psi| at most
    self.declare_parameter('hp_h_vref', '7.15:2.94,7.45:2.61,7.75:2.72,8.00:2.72,8.30:2.55,8.60:2.49,8.90:2.07,9.15:1.83')
    self.declare_parameter('hp_h_vfast', 0.15)       # [m/s] suppress while the wheels are this much above hp_h_vref(s)
    self.declare_parameter('hp_v', False)
    self.declare_parameter('hp_v_table', '6.20:3.80,6.70:3.35,7.20:2.77,7.55:2.55,8.00:2.33,8.35:2.05,8.65:1.80,8.95:1.60,'
                                         '9.20:2.05,9.45:2.65,9.70:3.25,10.10:3.45')   # [m : car m/s] speed COMMANDS
    self.declare_parameter('hp_v_blend', '6.2:6.7:9.45:9.85')   # [m] w = 0 -> 1 -> 1 -> 0
    self.declare_parameter('hp_v_dmax', 0.25)        # [m/s] largest change of the policy's command
    self.declare_parameter('hp_v_release', 8.95)     # [m] s of the table minimum (arms 8.85 / 9.05)
    self.declare_parameter('hp_v_exit_raise', True)  # after the release only raise (never hold back the policy's exit acceleration:
                                                     # Codex r187 5: the hpa exit table restricting the recovery was one of its 3 faults)
    self.declare_parameter('hp_v_ey', 0.15)          # [m] |e_y| at most (V)
    self.declare_parameter('hp_v_epsi', 25.0)        # [deg] |e_psi| at most (V)
    # (12/17 01:20, user / coordinator) ZONE FLOOR Z (runs 49 / 50), off by default (hp_z 0): over the whole hairpin + S zone the speed
    # command u = u_pol + w(s) min(hp_z_dmax, max(0, hp_z x raceline_v(s) - u_pol)) (raceline_v of the course npz; only raises, the policy
    # steers), w = 0 -> 1 -> 1 -> 0 over hp_z_win. Released at once (back to the policy, the guards shape the fall) when the car is
    # >= hp_z_out OUTSIDE the line (outside = away from the line's turn centre 0.5 m ahead; both sides on the straight bits), |e_psi| >
    # hp_z_epsi, the nearest LiDAR return in the forward-side sectors (hp_z_sector |angle| [deg]) < hp_z_wall, stale pose / scan / step
    # (hp_age), or anything else intervenes (H2H cap / trail, restart, race hold, start / stop: hpClear)
    self.declare_parameter('hp_z', 0.0)              # floor factor f (0.85 run 49, 0.75 run 50); 0 = off
    self.declare_parameter('hp_z_win', '6.5:7.0:16.0:16.5')   # [m] course race-line s
    self.declare_parameter('hp_z_dmax', 0.40)        # [m/s] largest raise
    self.declare_parameter('hp_z_out', 0.10)         # [m] release when this far outside the line
    self.declare_parameter('hp_z_epsi', 15.0)        # [deg] release when |e_psi| above
    self.declare_parameter('hp_z_wall', 0.20)        # [m] release when a LiDAR return in the forward-side sectors is nearer
    self.declare_parameter('hp_z_sector', '15:110')  # [deg] |beam angle| range of the forward-side sectors
    # (12/17 02:00, Codex r190 E1) Z veto: the zone floor is also released at strong steering (|published steer| >= hp_z_vsteer rad)
    # or when the body footprint gap on the INSIDE of the turn (grip guard footprint, grip_fp) is <= hp_z_vgap [m]. 2350 hit 3: the
    # car went INSIDE at S1 (negative e_y in a right turn = not 'outside'), and the 20 cm laser-distance wall test left ~no body room
    self.declare_parameter('hp_z_veto', False)
    self.declare_parameter('hp_z_vsteer', 0.40)
    self.declare_parameter('hp_z_vgap', 0.30)
    # (12/17 02:00, Codex r190 B6) GRIP GUARD: a speed CEILING (never braking below the wheels) on the otherwise-final command, before
    # the VESC shaper (which stays the final layer). 0 = off, 1 = shadow (computed + logged, not applied), 2 = on.
    #  R dangerous right exit: steer <= grip_r_steer, request >= grip_r_u, wheel in grip_r_wheel, right body gap <= grip_r_gap ->
    #    ceiling grip_r_ceil for grip_r_hold s while steer <= grip_r_keep (2350 hit 3 + the near-contact before it, S1 inside wall)
    #  L left recovery: steer >= grip_l_steer, wheel >= grip_l_wheel, steer <= grip_l_prev within grip_l_win s -> grip_l_ceil
    #  H automatic restart: the first grip_h_t s after the first positive command after a race-mode RESTART (not the `r` launch),
    #    wheel >= grip_h_wheel, max |steer| over grip_h_win s >= grip_h_steer -> grip_h_ceil (2350 hit 2)
    #  T two successive invalid previews at a wheel speed in grip_t_wheel -> grip_t_ceil (2350 hit 1, timing disturbance)
    #  applied as u = min(u, max(ceiling, wheel + max(grip_allow_min, grip_allow_k x odom age))), only with odom age <= grip_odom_max
    #  Body gap: k-th (grip_kth) smallest distance of the scan points (grip_rmin..grip_rmax m) to the rectangle grip_fp
    #  'x_back:x_front:half_width' [m] in the vehicle frame, laser at grip_laser_x (Codex r188 footprint). Log: '[grip]' lines + ctl csv
    self.declare_parameter('grip_guard', 0)
    # (12/17 Codex r195 3) WHEEL-SPIKE THROTTLE SHAPING at the hairpin exit (utils/slip_shape.py): a raw /odom wheel jump >= 0.20 m/s
    # between consecutive messages (header dt 0.013-0.030 s, wheel before 1.0-2.7 m/s) = the rear wheels spinning up 360-430 ms before
    # the S1 wall approach (0240 L6-L11). Once per pass in slip_shape_win 'a:b:end' (stations) with the spike <= 60 ms old, the last
    # sent command >= pre-spike wheel + 0.5 and the steering >= +0.43 rad within 0.35 s, solo / GB only (ruleClear): for 0.24 s (or up
    # to `end`) the speed command rises at most 2 -> 6 m/s^2 from the last sent command, never below wheel + 0.10. 0 = off, 1 = shadow
    # ('[slip] WOULD shape' log only), 2 = on (the RMA history gets the transmitted speed, as the grip guard)
    self.declare_parameter('slip_shape', 0)
    self.declare_parameter('slip_shape_win', '8.8:9.8:10.6')
    self.declare_parameter('grip_rules', 'RLHT')     # (12/17 P39) the rules that may act (shadow logs only these too)
    self.declare_parameter('grip_laser_x', 0.17)
    self.declare_parameter('grip_fp', '-0.31:0.29:0.15')
    self.declare_parameter('grip_rmin', 0.045)
    self.declare_parameter('grip_rmax', 3.0)
    self.declare_parameter('grip_kth', 5)
    self.declare_parameter('grip_r_steer', -0.43)
    self.declare_parameter('grip_r_u', 3.60)
    self.declare_parameter('grip_r_wheel', '2.35:4.5')
    self.declare_parameter('grip_r_gap', 0.35)
    self.declare_parameter('grip_r_hold', 0.25)
    self.declare_parameter('grip_r_keep', -0.30)
    self.declare_parameter('grip_r_ceil', 2.80)
    self.declare_parameter('grip_l_steer', 0.40)
    self.declare_parameter('grip_l_wheel', 3.15)
    self.declare_parameter('grip_l_prev', -0.25)
    self.declare_parameter('grip_l_win', 0.25)
    self.declare_parameter('grip_l_ceil', 3.10)
    self.declare_parameter('grip_h_t', 2.0)
    self.declare_parameter('grip_h_wheel', 2.0)
    self.declare_parameter('grip_h_steer', 0.35)
    self.declare_parameter('grip_h_win', 0.25)
    self.declare_parameter('grip_h_ceil', 2.50)
    # (12/17 P39) H is armed by ANY standstill (wheels < grip_h_stand_v for grip_h_stand s) once the car has driven (>= 1 m/s), not only
    # by a race restart: 0139 stood 3 s at s 10.3 after a VESC cut, started at full right lock with 3.2-3.6 m/s asked -> S1 wall. The
    # window starts when the wheels turn again (>= grip_h_stand_v) with a positive command. The grid start (never driven) is exempt
    self.declare_parameter('grip_h_any', True)
    self.declare_parameter('grip_h_stand', 0.5)
    self.declare_parameter('grip_h_stand_v', 0.3)
    self.declare_parameter('grip_t_wheel', '3.0:4.5')
    self.declare_parameter('grip_t_ceil', 3.00)
    self.declare_parameter('grip_allow_min', 0.10)
    self.declare_parameter('grip_allow_k', 6.0)
    self.declare_parameter('grip_odom_max', 0.100)
    # (12/17 02:00, Codex r190 C) readiness line while the keyboard holds the car before the first release: once per second
    # '[ready] PF x Hz, cmd y Hz, invalid n, gaps m'; '[ready] OK to release' after ready_n windows in a row with PF >= ready_pf Hz,
    # /drive >= ready_cmd Hz, 0 invalid previews, 0 /drive gaps > ready_gap s. 0 = off
    self.declare_parameter('ready_n', 5)
    self.declare_parameter('ready_pf', 12.0)
    self.declare_parameter('ready_cmd', 35.0)
    self.declare_parameter('ready_gap', 0.060)
    self.declare_parameter('ready_min_s', 30.0)
    self.declare_parameter('diag_top', 0)            # (12/17 05:15) [diag]: the N busiest processes of the car (0 = off)
    self.declare_parameter('ready_gaps', 0)          # (12/17 05:15) /drive gaps > ready_gap allowed per good second (0 = old)
    # (12/17 edge-case audit) PREFLIGHT lines while the keyboard holds the car before the first release (with the [ready] lines, every
    # preflight_s): battery (the VESC's own /sensors/core voltage reading; nothing is sent to the VESC) with a loud warning below
    # preflight_bat_min V, and a FOREIGN PUBLISHER check: more publishers than ours on /scan /drive /teleop /odom /ackermann_cmd /key_vel
    # /initialpose = another car / laptop on the same Wi-Fi with the same ROS_DOMAIN_ID (6) feeding this car (another LiDAR's scans,
    # another team's /drive or keyboard stop, an RViz pose click). Log only; the battery subscription (raw, no decode) is removed at the
    # release (nothing while driving). 0 = off
    # (12/17 P49, car 0849: the start search said 'ambiguous' at the usual start spot, nobody was told a click was needed -> 23 s lost)
    # > 0: a start the first search calls ambiguous is accepted when the best place leads every other one by this much after a full fit
    # and explains >= 95 % of the scan. 0 = off (click, as before). Check on 12 car logs (cold search on 1715 driving scans round the
    # course): >= 0.05 took 3 wrong places of 42, >= 0.08 0 of 11 -> not below 0.08; a loc_gui click always wins
    self.declare_parameter('loc_amb_refine', 0.0)
    self.declare_parameter('preflight_s', 5.0)
    self.declare_parameter('preflight_bat_min', 16.4)
    # (12/17 Codex r190 C) torch intra-op threads for the policy (0 = torch default = all cores; the start-up window 10-24 s after the
    # first /drive is a whole-computer CPU shortage: the H2H detection process and the mux slow down too). Not set in any config yet
    self.declare_parameter('torch_threads', 0)      # no 'OK' before this long after the first /drive (start-up window +10..24 s)
    self.declare_parameter('hp_out_rate', 0.30)      # [m/s] outward drift: e_y falling faster than this over ~0.1 s -> no raise
    self.declare_parameter('hp_age', 0.06)           # [s] max scan age (car clock) and control step for a raise
    self.declare_parameter('hp_taper', 1.5)          # [m/s^2] fade of the correction when the gate closes
    self.declare_parameter('hp_hist', True)          # the RMA history records the speed actually sent on rule steps
    self.declare_parameter('hp_log', '')             # per-step CSV in the hairpin: '' = logs/h2h_hp_<date>_<time>.csv, 'none' = off
    try:                                             # in-run A/B: declared by the pace rules (abUpdate / abOn) when they are in
      self.get_parameter('ab_pattern')
    except Exception:                                # noqa: BLE001 (rclpy ParameterNotDeclaredException / replay KeyError)
      self.declare_parameter('ab_pattern', '')       # '-ABBA': segment k between crossings of ab_gate uses pattern[k]; B = rule on
      self.declare_parameter('ab_gate', 20.0)        # [m] course s on the long straight
    # (12/02) speed command slew limit [m/s per s], 0 = off: a sudden command step jumps the VESC current to its
    # limit (battery-checker alarm on straights with any battery, fault 4 at accel -> brake). Same as utils/env.py.
    self.declare_parameter('speed_slew_up', 0.0)
    self.declare_parameter('speed_slew_down', 0.0)
    # (12/04) speed command jerk limit [m/s^3], 0 = off: the command's rate changes smoothly, so drive -> brake
    # switches ramp the motor current through zero (VESC fault 4 came at those switches). 40 -> +6 to -6 in 0.3 s
    self.declare_parameter('speed_jerk', 0.0)
    # (12/05) low-speed pulse cap (utils/observation.py pulse_cap_profile): short low-speed bumps of the race-line plan
    # (accelerate between two hairpins, then brake again) are flattened, so the car does not push and then brake at
    # 2-3 m/s, where the VESC lost the rotor (fault 4) 8 % of the time on 12/04. Needs the track preview (localized).
    self.declare_parameter('pulse_cap', False)
    self.declare_parameter('pulse_v_low', 4.4)
    self.declare_parameter('pulse_len', 5.0)
    self.declare_parameter('pulse_margin', 0.2)
    # localization lost longer than lost_switch [s] -> a LiDAR-only model drives instead (fallback_name / _algo_idx, at
    # most fallback_speed_limit) while the localization keeps searching; back to this model once the pose is valid again.
    # Set -> lost_stop is not used. '' = no fallback (lost_stop applies). 11/26: PPO 12 u190 drove 143 m clean at cap 4
    self.declare_parameter('fallback_name', '')
    # RMA model (gpu-sim branch, train_rma_gpu.py): checkpoint path relative to src/f1tenth, e.g.
    # results/rma/9/adapt/eval302M.pt. Then a = pi(norm(obs), phi(last `hist` [norm(obs), a])).mean replaces actor.pt
    self.declare_parameter('rma_ckpt', '')
    self.declare_parameter('fallback_algo_idx', 0)
    self.declare_parameter('fallback_speed_limit', 4.0)
    self.declare_parameter('lost_switch', 0.3)
    # speed ramp for limit tests (grip): speed_limit = start + step x (driving time // every), up to max. Driving time
    # counts only while this node drives the car (not behind the keyboard hold, odom > 0.3 m/s). start <= 0: off
    self.declare_parameter('speed_ramp_start', 0.0)
    # straight / curve caps (12/02): with a valid pose, the cap is zone_cap_curve when the race line ahead (the distance
    # needed to brake from the current speed to the curve cap, + zone_margin) has a curvature above zone_curv
    # (radius below 1/zone_curv), else zone_cap_straight. zone_cap_curve <= 0: off (speed_limit as set)
    self.declare_parameter('zone_cap_straight', 0.0)
    self.declare_parameter('zone_cap_curve', 0.0)
    self.declare_parameter('zone_curv', 0.35)
    self.declare_parameter('zone_brake', 3.0)
    self.declare_parameter('zone_margin', 1.5)
    self.declare_parameter('speed_ramp_step', 0.5)
    self.declare_parameter('speed_ramp_every', 15.0)
    self.declare_parameter('speed_ramp_max', 8.0)
    # > 0: the ramp steps every this many laps (counted from the localized race-line index) instead of every N seconds
    self.declare_parameter('speed_ramp_laps', 0)
    # (12/10) head-to-head (docs/H2H_CAR_1210.md; utils/h2h = ForzaETH race_stack detection / tracking / Spliner / state
    # machine, MIT). '' = off (nothing runs), 'shadow' = computed and logged, the policy input and the speed are
    # unchanged, 'active' = the preview follows the evasion path and the trailing speed cap clamps the command.
    # Needs the track preview (a valid pose); with the LiDAR-only fallback driving nothing is applied.
    self.declare_parameter('h2h_mode', '')
    self.declare_parameter('h2h_cfg', '')       # optional yaml with overrides per block (detect / track / spline / sm)
    # (12/12) ENCOUNTER controller: RMA checkpoint (like rma_ckpt) that drives only while h2h is active and the state machine
    # trails / overtakes (+ h2h_hold s); the main model drives otherwise. '' = off (the main model always drives)
    self.declare_parameter('h2h_encounter', '')
    self.declare_parameter('h2h_hold', 1.0)
    # (12/16 closed-loop sim) the trailing cap may FALL at most h2h_cap_fall m/s^2 (per 40 Hz scan) unless it is below 1 m/s (close
    # obstacle: the full cap at once): no abrupt command steps when a car is first confirmed. 0 = off
    self.declare_parameter('h2h_cap_fall', 0.0)
    # (12/16) localization under H2H: run the H2H detection in its own thread (newest scan only) at most h2h_detect_hz, instead of inside
    # the localization worker after every PF step (loc valid fell to 32-67 % with H2H active, 98-100 % without). False = old behaviour
    self.declare_parameter('h2h_detect_thread', False)
    self.declare_parameter('h2h_detect_hz', 20.0)
    self.declare_parameter('h2h_stop_below', 0.0)    # (12/16 r139) stop/go hysteresis (m/s): 0 = off; race: 1.0
    self.declare_parameter('h2h_go_above', 2.0)
    self.declare_parameter('h2h_go_time', 0.25)
    # (12/17 P41, 6 VESC cuts behind a walking person) a target the follow law tracked as MOVING within h2h_move_hold s: when the
    # follow law drops out (track flip / no speed estimate) the cap is not latched to STOP; it falls at most h2h_move_decel m/s^2
    # from the last cap while the target gap >= h2h_move_hard_gap (closer: the old STOP at once). 0 = off (old)
    self.declare_parameter('h2h_move_hold', 0.0)
    # (12/17 v18a, P41: 39 localization losses with a person / box next to the car, most late detections came from them) for up to
    # h2h_dr_lost s after the pose went invalid H2H keeps detecting and capping with the DEAD-RECKONED pose (last valid pose moved
    # on by the wheel odometry) for the map subtraction; the policy's features are not touched. 0 = off (old: no H2H while lost)
    self.declare_parameter('h2h_dr_lost', 0.0)
    # (12/17 v18a, coordinator item 5 - TEST, default off) a VERIFIED STATIC target on the line (a crashed car waiting for its team):
    # 'hold_s,v_pass,margin' -> after hold_s s standing behind it, with a free side >= 0.30 + margin m (course map, no other object
    # there), the H2H STOP is lifted to v_pass m/s and the POLICY drives (its own steering, no H2H path); aborted when the target
    # moves, the side closes or the car is closer than 0.10 m to a wall (map). '' = off (old: wait behind it)
    self.declare_parameter('h2h_static_pass', '')
    self.declare_parameter('h2h_move_decel', 2.5)
    self.declare_parameter('h2h_move_hard_gap', 0.8)
    # (12/16 r139) apply the low-speed slew / braking-onset VESC guard also while H2H trails (default False = old behaviour: skipped)
    self.declare_parameter('h2h_keep_guard', False)
    # (12/16 17:55, P19 / Codex r171) with h2h_keep_guard: an H2H STOP (cap 0) falls at most h2h_stop_decel [m/s^2] while the wheels
    # turn above h2h_ramp_above [m/s] (about the car's own braking, ~4.5 m/s^2: the stop distance hardly changes; a step to 0 asks
    # the VESC for full braking at low speed -> fault 4); a cap > 0 keeps the slew_low / brake onset ramp
    self.declare_parameter('h2h_stop_decel', 4.5)
    self.declare_parameter('h2h_ramp_above', 1.0)
    # (12/16 19:30, H2H A/B after r174 E1) URGENT H2H braking: the 4.5 m/s^2 ramp of a cut (E1) started from the last command (8 m/s
    # at 7.3 m/s wheel) and braked ~0.3 s late: the car-physics sim hit a stopped box at 7.3 / 7.5 m/s (old node stopped 0.21-0.28 m
    # before it). Level 1: the wheel speed is above the RSS speed with h2h_stop_decel braking (the ramp cannot stop in time) -> no
    # ramp (speed slew only, as before E1). Level 2: even that stop would end closer than h2h_urgent_contact [m] (centre gap) with
    # the guards' gentle braking below slew_low_v -> the VESC guards (slew_low / brake onset) are skipped too (contact is certain
    # otherwise; VESC fault 4 risk accepted). False = E1 behaviour (ramp always)
    self.declare_parameter('h2h_urgent', True)
    self.declare_parameter('h2h_urgent_contact', 0.7)
    # (12/16 20:20, car 1940 P25 fault #1) a STOP below h2h_ramp_above falls at slew_low_down (3 m/s^2) unless urgency level 2; level 2
    # needs the obstacle straight ahead (|d_obs - d_ego| < size / 2 + h2h_urgent_lat): the box at d +0.30 that the car passed beside
    # was a full-rate stop. The latched STOP is released at once when its obstacle was last beside / behind us (gap < 0.3 m)
    self.declare_parameter('h2h_stop_gentle', True)
    # (12/16 20:45, P27 "every hold ends by itself") the H2H STOP latch is released after h2h_stop_nocap_max s without any H2H cap
    # (whatever fallback / preview / mode), and after h2h_stop_mid_max s with a cap between h2h_stop_below and h2h_go_above
    # (an object 1.5-2.4 m ahead that does not leave); each release and every 5 s of a held STOP is logged. 0 = off
    self.declare_parameter('h2h_stop_nocap_max', 1.0)
    self.declare_parameter('h2h_stop_mid_max', 4.0)
    self.declare_parameter('h2h_stop_leave_d', 0.4)    # (20:55) ... at once when the gap grew this much since we stopped [m]
    # (12/17 h2h-verify, car 1217_0024 P38 t 118.26: a STATIC box at a constant 1.85 m gap; its box fit jumped (d 0.33 -> 0.17) and the
    # gap read 2.22 m -> "it moves away" -> start kick 2.0 m/s at full lock -> 30 A, braked at once -> VESC fault 4.) 'moves away'
    # also needs the target's speed >= h2h_stop_leave_vs [m/s] and the grown gap for h2h_stop_leave_t [s]; a STOPPED target
    # (kind static or |vs| < h2h_stop_leave_vs) is held h2h_stop_static_max [s] instead of h2h_stop_mid_max (no creeping
    # toward it with start kicks; it ends when it leaves / moves, or its track goes = no cap). 0 = old behaviour
    # (12/17 h2h-verify, GPT r191 #2) a localization dropout cleared the H2H cap at once (H2H.lost) while the policy accelerated toward
    # the leader (car 2204: 2.07 -> 2.37 -> 2.79 m/s in 3 invalid scans behind a target 2.6 m ahead; 11 such moments in 2204).
    # h2h_lost_hold [s]: with the pose lost / fallback / preview invalid, the last applied cap stays a ceiling this long. 0 = off
    self.declare_parameter('h2h_lost_hold', 0.0)
    self.declare_parameter('h2h_stop_leave_vs', 0.0)
    self.declare_parameter('h2h_stop_leave_t', 0.0)
    self.declare_parameter('h2h_stop_static_max', 0.0)
    self.declare_parameter('h2h_trail_curv_release', 1.0)   # (12/16 20:30) [s] the trailing curvature ceiling ends this long after TRAIL / the cap ended; 0 = held to the window end
    self.declare_parameter('h2h_urgent_lat', 0.2)
    # (12/16 23:00, car 2204 P32 + Codex r186 E: 5 x VESC fault 4 in 2.5 min of H2H following, at brake starts / steps below 4.5 m/s;
    # the old guards (slew_low / brake onset) skip H2H STOP / cap 0 / urgent braking / stops to 0 / lost pose, and a 121 ms /drive
    # gap let one message fall 0.9 m/s) VESC BRAKE SHAPER on EVERY /drive message (a wrapper on drive_pub.publish: policy, H2H cap /
    # STOP, kick, race HOLD, tracker holdover), wheels below vesc_shape_vmax only. All 40 logs of 12/16 (1115 brake starts below
    # 4.5 m/s, 17 x fault 4): the fault follows how far the command goes BELOW THE WHEEL SPEED in the first 0.2 s of a brake:
    # >= 1.5 m/s 7 of 18, 1.0-1.5 4 of 82, < 1.0 6 of 1015 (flat ~0.6 % from 0 to 1.0); the solo hairpin brakes stay <= 0.60.
    # So: for vesc_shape_on_t s after a brake starts (command < wheel - 0.05; re-armed when the command rose 0.15 during a brake) the
    # command stays >= wheel - vesc_shape_on_err and falls <= vesc_shape_step per message (a late message gets no bigger step);
    # then <= vesc_shape_rate_mid m/s^2 (>= vesc_shape_low_v), vesc_shape_rate_low below it, vesc_shape_crawl_rate below
    # vesc_shape_crawl_v (stops to 0 ramp). The part above the wheel speed + 0.1 is cut at once (no braking current). H2H urgent
    # level 2 (contact otherwise): no rate limits, only command >= wheel - vesc_shape_urg_err (1.0: fault 4 rate ~0.6 % below it)
    # and the per-message step.
    # Log: logs/vesc_*.csv (requested vs sent command, publication interval, scan / odom age, cap, urgency, onset state)
    self.declare_parameter('vesc_shape', True)
    self.declare_parameter('vesc_shape_vmax', 4.5)    # (12/17 v2: kept at 4.5, see vesc_shape_taper)
    self.declare_parameter('vesc_shape_on_rate', 0.0)        # [m/s^2] brake start rate limit (0 = off: on_err / step instead)
    self.declare_parameter('vesc_shape_on_err', 0.7)         # [m/s] brake start: command >= wheel - on_err
    self.declare_parameter('vesc_shape_step', 0.3)           # [m/s] brake start: fall per message
    self.declare_parameter('vesc_shape_urg_err', 1.0)        # [m/s] H2H urgent level 2 (contact otherwise): command >= wheel - urg_err
    self.declare_parameter('vesc_shape_on_t', 0.3)
    self.declare_parameter('vesc_shape_rate_mid', 9.0)
    # (12/17 05:00, 0358 lap 1, v2 only) 0.05 -> 0.10: with 50-90 ms messages (lap 1, CPU busy) 0.05 cut the mid rate 9 -> ~6 m/s^2 (the shaper
    # held speed into the hairpin); 0.10 = the node's own dt clamp. Flying laps 0130 / 0236: no message > 0.05 s (no change)
    self.declare_parameter('vesc_shape_dt_max', 0.05)        # v1 (the car build); v2 uses vesc_shape_v2_dt_max
    self.declare_parameter('vesc_shape_v2_dt_max', 0.10)
    # (12/17 05:00, 0358 lap 1 t 6.21: the request rose 3.30 -> 3.59 while 0.96 below the wheels = still braking current) a rise
    # during a brake is a new onset (on_err window again) only when the output came within vesc_shape_reon_gap of the wheels (a real
    # drive pulse: the current reversed). Before: any rise > 0.15 re-armed it and held the command at wheel - 0.7 for 0.3 s
    # (+1.27 m/s above the policy request into the hairpin)
    self.declare_parameter('vesc_shape_reon_gap', 0.3)
    # (12/17 05:00 OPTION, default off = -1) the shaped command never more than this above the request [m/s] (0 = never above the
    # request = no brake shaping). 12 car logs 12/16-17: v2 raises 5.3 % of moving messages, median +0.11, p95 +0.84 m/s; without the
    # raises the low-speed brake onsets >= 1.0 / >= 1.2 m/s below the wheels go 2 -> 9 / 0 -> 2 (fault 4: 6-12 % per onset >= 1.2)
    self.declare_parameter('vesc_shape_raise_max', -1.0)
    # (12/17 P43, v2 only) while driving (last output > wheels + 0.3) below vesc_shape_vmax the output falls at most this much per
    # message [m/s] (0 = off): a one-message set-point drop >= 0.9 at +30 A = fault 4 in 4 of 40 car cases (0 of 13 at 0.5-0.9)
    self.declare_parameter('vesc_shape_drive_drop', 0.7)
    # (12/17 P48, car 0853 t 84.86 + all 23 logs of 12/17) LOW-SPEED BRAKE GAP 'v,gap' (v2 only; '' = off): below v m/s wheel speed,
    # while a NODE stop brakes (race HOLD, the H2H cap / stop, a zeroing stage; never the policy's own braking: solo laps untouched)
    # and not an H2H emergency (urgent 2 / cap_emerg), the set point stays >= wheel - gap. The VESC speed PID brakes
    # with a current that grows with (wheel - set point): the 12 low-speed fault-4 cuts of 12/17 all came 0.2-1.2 s into a held brake
    # with the set point 0.52-1.01 below the wheels (median ~0.9; 0853 race HOLD 2: 2 m/s^2 set-point ramp, wheel 1.35 / set 0.57),
    # fault-free braking at 1.0-2.5 m/s: p50 0.40, p90 0.72. Solo laps: hairpin braking stays above 2.0 m/s (0 / 0 / 9 messages
    # touched in 0610 / 0716 / 0454). Slew / rate limits do not bound this gap (0403: 4 faults in the 3 m/s^2 'low' stage)
    self.declare_parameter('vesc_shape_low_gap', '')
    # (12/17 P44, run 70) H2H CAP RAMP in the VESC shaper v2 (opt-in, default off = 66b): while the H2H cap binds (cap < the command it
    # cuts) the published set point never steps down: it falls at h2h_cap_ramp_a from min(last output, wheel + 0.1) (the drive part
    # above the wheels <= vesc_shape_drive_drop per message), never below h2h_cap_ramp_floor while the wheels turn above
    # h2h_cap_ramp_stop_v (car 0537: a 0 m/s command COASTS at ~1.2 m/s^2, a set point >= 1 m/s and >= 1 m/s below the wheels brakes at
    # ~4.3 m/s^2; 5 fault-4 cuts at one-message cap steps 5.8 -> 4.2, 5.9 -> 2.7, 0.8 -> 0.5, 0.2 -> 0, kick end 2.0 -> 1.3).
    # Emergency: when stopping at that rate (+ the reaction lag) does not fit in the cap obstacle's gap - h2h_urgent_contact, the
    # set point falls at the deceleration that still fits (still with the floor, never a 0 step). After a cap STOP (h2h_cap_ramp_rel_t s)
    # the command rises <= h2h_cap_ramp_up above max(last output, wheel + 0.3, the start kick when standing) and does not fall back
    # faster than h2h_cap_ramp_a (no kick-end drop). Solo driving (no cap) is untouched.
    self.declare_parameter('h2h_cap_ramp', False)
    self.declare_parameter('h2h_cap_ramp_a', 3.0)          # [m/s^2] set-point fall while the cap binds, wheels below _v (P19 rule)
    self.declare_parameter('h2h_cap_ramp_step_hi', 1.0)    # [m/s per message] wheels at / above _v: fall below the wheels
    self.declare_parameter('h2h_cap_ramp_v', 3.0)          # [m/s]
    self.declare_parameter('h2h_cap_ramp_amax', 12.0)      # [m/s^2] emergency fall limit below _v (and <= 0.3 m/s per message)
    self.declare_parameter('h2h_cap_ramp_floor', 1.0)      # [m/s] lowest set point while the wheels turn above stop_v (0 coasts)
    self.declare_parameter('h2h_cap_ramp_stop_v', 1.5)     # [m/s] below this wheel speed the set point may fall (at _a) to 0
    self.declare_parameter('h2h_cap_ramp_lag', 0.15)       # [s] reaction lag in the emergency stop-distance check
    self.declare_parameter('h2h_cap_ramp_up', 1.5)         # [m/s^2] release after a cap STOP
    self.declare_parameter('h2h_cap_ramp_rel_t', 1.5)      # [s] release window after the cap was a STOP
    self.declare_parameter('vesc_shape_log', '')       # '' = logs/vesc_%m%d_%H%M%S.csv unless h2h_log is 'none' (simulator); 'none' = off
    self.declare_parameter('vesc_shape_low_v', 3.0)
    self.declare_parameter('vesc_shape_rate_low', 3.0)
    self.declare_parameter('vesc_shape_crawl_v', 1.0)
    self.declare_parameter('vesc_shape_crawl_rate', 2.0)
    # below vesc_shape_crawl_v and within vesc_shape_crawl_hold s after braking the command may rise at most to the wheel speed
    # + 0.2 (2204 t 142.8: crawl behind a person, cap 0.40 -> 1.0 -> 0.46 in 0.25 s = drive +10 A then brake -31 A, fault 4)
    self.declare_parameter('vesc_shape_crawl_hold', 0.4)
    # (12/17 01:20, Codex r191 #5 + car P38: 4 fault-4 cuts in H2H TRAIL with the shaper on) SHAPER v2:
    # - taper (OPTION, default 0 = the old cliff at vesc_shape_vmax): full shaping below vesc_shape_vmax - vesc_shape_taper,
    #   none at vesc_shape_vmax, linear between. Tested: vmax 5.0 + taper 0.5 (adds shaping 4.5-5.0 only): sim solo 8x3 +0.006 s
    #   per lap (noise), but on the 0130 car laps (50.40 s) it raises 60 hairpin-entry commands (s 6-8) by +0.14-0.27 m/s =
    #   later braking into the hairpin (12/16 P23: braking delayed there -> drifted out, +0.2 s / lap) -> not the default
    # - stale wheel: a wheel reading older than vesc_shape_stale_t (receipt, monotonic) or unchanged that long keeps no
    #   wheel-based floor: only the per-message step from the last output remains (a stale / repeated / spinning-in-the-air
    #   reading cannot hold propulsion against a zero request)
    # - coast (car P38 0024 t118.4: standing start +30 A, then the first brake step -> cut): a brake onset below vesc_shape_coast_v
    #   within vesc_shape_coast_win s of driving (output above the wheels + 0.1) first lets the command coast down for
    #   vesc_shape_coast_t s: from the motor speed at the onset (wheel + its recent rise x 0.05 s) at rate_low, never below the
    #   wheel reading - vesc_shape_coast_err (~0 A instead of +30 -> -13 A in one VESC sample); then the brake onset as before.
    #   H2H urgent level 2 (contact otherwise) skips it. 0 = off. DEFAULT OFF (Codex r192 C3: commanding the wheel speed gives
    #   median +6 A, not 0 A; acts on every solo lap; longer stops where obstacles are seen late) -- not in any race config
    # - debounce: a start (output rising from <= 0.05 below vesc_shape_deb_v) that is stopped again within vesc_shape_deb_t ->
    #   the next start waits until the stop request has held vesc_shape_deb_t (v_cap flicker 0 -> 1.1 -> 0.1 -> 1.6 in 0.8 s).
    #   DEFAULT OFF (0): the flicker is fixed at its source (H2H departure detection / kick, r192)
    # - step_keep (Codex r192 C4): the per-message step bound vesc_shape_step also after the onset period, in the ordinary
    #   mid / low braking (0024 t123.09: onset timer expired -> 2.225 -> 1.775 -> 1.505 in two messages -> cut). DEFAULT OFF;
    #   A/B config ..._fastrel_vstep
    # - ownership: teleop, a /drive gap > vesc_shape_gap (the watchdog had the car) -> brake state reset; urgency counts only
    #   when the H2H clamp set it this scan (race HOLD skips the clamp: a stale level 2 removed the rate limits)
    # (12/17 05:30) OPT-IN: false (default) = the v1 shaper of the 12/17 00:00 car build, verbatim (run 53 and every config without the
    # key); true = v2 (all of the above, vesc_shape_reon_gap / _v2_dt_max / _raise_max, and vescFeedback). Set in run 62 / 65
    self.declare_parameter('vesc_shape_v2', False)
    self.declare_parameter('vesc_shape_taper', 0.0)          # [m/s] 0 = cliff at vmax (as the 12/17 01:20 car build)
    self.declare_parameter('vesc_shape_stale_t', 0.15)
    self.declare_parameter('vesc_shape_coast_t', 0.0)        # [s] 0 = off (default; was 0.25 in the first v2 draft)
    self.declare_parameter('vesc_shape_coast_v', 4.0)
    self.declare_parameter('vesc_shape_coast_err', 0.05)
    self.declare_parameter('vesc_shape_coast_win', 0.4)
    # which brakes coast first: 'h2h' = while an H2H cap / STOP is active (or was < 0.5 s ago) or the request is a stop (<= 0.05:
    # STOP / HOLD / start gate) -- all 4 P38 cuts were H2H TRAIL; the policy's own slewed solo brakes are left as validated;
    # 'all' = every brake below coast_v (solo sim 8 x 3 laps: +0.05-0.1 s per lap)
    self.declare_parameter('vesc_shape_coast_src', 'h2h')
    self.declare_parameter('vesc_shape_deb_t', 0.0)          # [s] 0 = off (default); 0.5 = the tested setting
    self.declare_parameter('vesc_shape_deb_v', 2.0)
    self.declare_parameter('vesc_shape_gap', 0.15)
    self.declare_parameter('vesc_shape_step_keep', False)
    self.declare_parameter('h2h_straight_steer', 0.12)   # (12/16 21:10) [rad] steering clamp while trailing / capped on a straight; 0 = off
    self.declare_parameter('h2h_straight_k', 0.15)       # [1/m] 'straight' = |race-line curvature| below this around the car
    self.declare_parameter('h2h_straight_v', 3.0)        # [m/s] only above this wheel speed
    self.declare_parameter('h2h_straight_vs', 1.0)       # [m/s] ... only behind a target moving at least this fast (not a stopped box)
    # (12/17 h2h-verify, car 1217_0024 P38 t 116.4-117.2: a STATIC box 0.3-0.4 m left of the line on the straight s 19.5-21, braking
    # 4.3 -> 2.7 m/s: the clamp was off (static target / urgent) and the policy steered +0.42..+0.46 -> heading far left -> stopped
    # 0.35 m from the wall at d +0.85, then restarted at full lock). h2h_straight_vs <= 0: the clamp also behind a stopped target;
    # h2h_straight_urgent: also while the braking is urgent (TRAIL ONLY: stay on the line, brake, never steer around). False = old
    self.declare_parameter('h2h_straight_urgent', False)
    self.declare_parameter('h2h_straight_look', 2.0)     # [m] ... over 1 m behind to this far ahead (2002: the loop's k 0.15 at s 29, swerve at s 22.6-26.4)
    # (12/16 r132/r133) TRAIL steering at low speed: while H2H trails (no evasion path), the pose is valid and the car is slower than
    # h2h_trail_pp_below [m/s], a race-line Stanley tracker (delay-compensated) steers instead of the policy (blended out up to +0.5 m/s);
    # speed stays the policy's under the cap. The closed-loop sim: trailing a slow car into the S-complex hairpin hit the inner wall in
    # ~55 % (the policy drifted 0.3 m inside at ~1 m/s). 0 = off
    self.declare_parameter('h2h_trail_pp_below', 0.0)
    self.declare_parameter('h2h_trail_pp_gains', '2.0,0.6,0.15')   # k_e, k_psi, delay [s]
    self.declare_parameter('h2h_trail_yaw_v', 99.0)     # (12/16) above this speed the trail steering uses the measured yaw rate
    # (12/16 GPT r153) CURVATURE CEILING after trailing: while TRAIL in h2h_trail_curv_sec (line s [m] 'a:b,c:d', race-line specific)
    # latch, until the car leaves that window (also when the car ahead / TRAIL is gone), a speed ceiling over the next 5 m of line:
    # min_j sqrt(alat / max(|k_j|, 0.01) + 2 * abrake * d_j). The following cap rose fast when the leader left the last left of the
    # S and the car accelerated before its steering unwound -> outside wall at s 16-17.5. alat 0 = off
    # (12/16) and in h2h_trail_pp_sec (line s [m] 'a:b,c:d'; '' = off) the race-line Stanley also steers up to h2h_trail_pp_sec_v m/s,
    # latched the same way: the policy turned in early behind a slower car (4.5 -> 2 m/s, s 3-7) and hit the first hairpin's inside
    # wall. ONLY together with the curvature ceiling (Stanley alone at speed was worse: 8/8 walls at the S exit)
    self.declare_parameter('h2h_stop_lost_max', 0.0)    # (12/16) a latched H2H STOP is released after this long without localization [s] (0 = never)
    self.declare_parameter('h2h_trail_kus', 0.0)
    self.declare_parameter('h2h_trail_pp_sec', '')
    self.declare_parameter('h2h_trail_pp_sec_v', 6.0)
    # (12/17 h2h-verify, E1 run 12: the leader pulled away inside the S -> GB -> 1 s later the section Stanley AND the curvature ceiling
    # were released with the car 0.18 m off the line at 1.4 m/s -> the policy accelerated to 4.5 m/s and hit the S2 exit wall s 17)
    # h2h_handback 'd,psi,n': both latches are released only after n scans with |lateral error| < d [m] and |heading error| < psi
    # [rad] to the race line ('' = old: by time alone); h2h_handback_ramp [m/s^2]: after the release the speed is capped at the
    # release speed + ramp * t for 1.5 s (0 = off)
    self.declare_parameter('h2h_handback', '')
    # (12/17) true: the TRAIL steering latch is set only inside h2h_trail_pp_sec. false = old: outside it (s 19-24) the latch was set and
    # dropped on EVERY scan while trailing, each time restarting the hand-back ramp = the command pinned to the wheel speed (behind a
    # car driving away: 1.5 m/s for 1.5 s while the cap rose to 3.8)
    self.declare_parameter('h2h_latch_in_sec', False)
    self.declare_parameter('h2h_away_keep', '')      # see leadAway ('' = off), e.g. '1.0,2.5'
    self.declare_parameter('h2h_handback_ramp', 0.0)
    # (12/17 v17b, Codex r194 6.7) h2h_handback counts only consecutive valid samples after TRAIL / the cap ended (no pose / lost /
    # TRAIL again restart it; no pose = not ok) and the ramp starts at EVERY return to the policy (latch release, leaving the
    # section, curvature ceiling release). False = the 12/17 v17 behaviour
    self.declare_parameter('h2h_handback_fix', False)
    # (12/17 P46, car 0716 lap 7/8) a ONE-STEP TRAIL (ghost) latched the curvature ceiling (alat 4.2: the loop at 3.3 m/s instead of
    # 4.5-5) and the hand-back gate (h2h_handback: on the line +-0.15 m) kept it 2.7 s, then the ramp started at the WHEEL speed.
    # h2h_blip_release 'trail_max,quiet,dur': a latch whose TRAIL / cap episode lasted <= trail_max s, with no target now (no cap,
    # no TRAIL, no object the planner counts 0-8 m ahead) for quiet s, is released WITHOUT the hand-back gate and the speed returns to the policy within
    # dur s from the last OUTPUT ('' = old). h2h_handback_from_out: every hand-back ramp starts at max(wheel, last output) (old: wheel)
    self.declare_parameter('h2h_blip_release', '')
    self.declare_parameter('h2h_handback_from_out', False)
    # (12/17 r83, car 0853: stop -> go 0.8-1.4 s after the leader left, cap steps 0 <-> 2 m/s while following) three node stages, '' = off:
    # h2h_follow_smooth 'tau,a_up,a_dn,g_stop,v_move': the cap of a MOVING target (followSmooth): low-pass tau s and <= a_up up, <= a_dn
    #   down while the physical stop fits; no drop to 0 above g_stop m; urgent 2 and static targets: the planner cap unchanged
    # h2h_quick_go 'vs_min,rise,t,gap_min': standing behind a target that moves away (vs > vs_min for t s, gap grew rise m, the kick's
    #   stop fits behind it): STOP latch / crawl hold / start_clear gate released at once. A static target still holds
    # h2h_away_release 'dist,open,quiet,d,psi': no cap / TRAIL for quiet s and no counted object within dist m (or it opens > open m/s)
    #   and |d| / |heading error| to the line small: steering latch + curvature ceiling released, policy speed within the blip ramp
    self.declare_parameter('h2h_follow_smooth', '')
    self.declare_parameter('h2h_quick_go', '')
    self.declare_parameter('h2h_away_release', '')
    # (12/17 v17b, Codex r194 6.7) [m] the start kick after a standing hold timed out needs the corridor this far ahead of the bumper
    # free of scan returns (raceFrontClear; 0 = old: no check)
    self.declare_parameter('h2h_kick_clear', 0.0)
    # (12/17 v17b, Codex r194 6.7) standing behind a target: the 'moves away' reference gap and timer restart when the target id,
    # its kind or the STOP latch changes or no target sets the cap (False = old)
    self.declare_parameter('h2h_leave_reset', False)
    # (12/17 Codex r198 anti-flinch, with sm.side_hold) while the side latch has a car ALONGSIDE (gap <= 0.5 m, alongside / overlapping)
    # below h2h_trail_pp_sec_v the race-line Stanley tracker steers, and it (and any trail Stanley then) tracks the line moved by the
    # car's lateral offset when the overlap began (curvature tracking at the current d: no recentring into the opponent, no steering
    # freeze); the offset returns to 0 at 0.5 m/s once the latch ends. False = old (Stanley only in TRAIL, always to d = 0)
    self.declare_parameter('h2h_side_pp', False)
    # (12/17 P46 prototype, coordinator: 'drive our own race') OPPONENT MASKING for the POLICY INPUT only: the beams that hit a tracked
    # moving car beside / behind us (gap -2.0..+0.5 m from our reference) or ahead but off our corridor (|d - d_ego| > 0.6 m, gap
    # <= 6 m) are replaced by the map's expected range at the localization pose, so the policy sees the empty track (overtaken sim:
    # steer 0.36-0.95 off the no-opponent run). Never a car ahead in our corridor, never without a valid pose; H2H / PF keep the
    # raw scan. False = old
    self.declare_parameter('h2h_mask_side', False)
    # (12/17 P48 tests, car 0720 HOLD 1 / 2 + 0458: the policy steered toward a wall while H2H slowed / stopped it for an object ahead)
    # h2h_mask_trail [m]: while TRAIL / a cap / the STOP latch binds, the policy input also loses every tracked object <= this far
    # ahead that the cap can stop for (v^2 / 6 + 0.3 < gap) (0 = off). h2h_trail_pp_guard [m/s]: the race-line Stanley steering
    # (h2h_trail_pp_gains) also while TRAIL / a cap binds with its target <= 8 m ahead, or the STOP latch, below this speed (blend
    # to the policy over +0.5 m/s), anywhere on the track (0 = off: only TRAIL < h2h_trail_pp_below or the section latch)
    self.declare_parameter('h2h_mask_trail', 0.0)
    # (P48, car 0720 HOLD 2) h2h_straight_pp: the straight steering clamp (h2h_straight_steer) window = the line's angle +- margin (as
    # before) JOINED with the race-line Stanley command (h2h_trail_pp_gains, this step's if it ran) +- margin: steering back to the line
    # is never cut, a swerve away stays clamped (False = the line's angle only)
    self.declare_parameter('h2h_straight_pp', False)
    self.declare_parameter('h2h_trail_pp_guard', 0.0)
    self.declare_parameter('h2h_trail_pp_release', 1.0)   # (12/16 21:20) [s] the section Stanley latch ends this long after TRAIL / the cap ended; 0 = held
    self.declare_parameter('h2h_trail_curv_alat', 0.0)
    self.declare_parameter('h2h_trail_curv_abrake', 3.5)
    self.declare_parameter('h2h_trail_curv_sec', '5.5:18.0')
    self.declare_parameter('h2h_trail_out', 0.0)        # (12/16) trail/restart Stanley: target this far OUTSIDE the line at |k| >= 1/m (0 = line)
    self.declare_parameter('h2h_reset_hist_exit', False) # (12/16) reset the policy histories when TRAIL ends (the trailing history is off-distribution)
    # (12/16 B1) RMA: steps where the car is HELD (H2H cap / STOP cut the policy's speed by > rma_hold_dv, the start gate holds it,
    # or the trailing / restart Stanley steering drives) are NOT pushed into the adaptation history: after a stop-and-go the 6 s
    # history was full of "policy asks 4-8 m/s, the car stands" and z was off for the next corners (loop inside-wall crashes)
    self.declare_parameter('rma_hold_freeze', True)     # default ON (every race config); false = push every step as before
    self.declare_parameter('rma_hold_dv', 0.5)          # [m/s] a cap counts as a hold when it cuts the policy's command by more
    # (12/16 23:20, car 2204: 11 /drive gaps of 103-134 ms while following a person, 0 in the solo runs 2122 / 2159) ONE Python
    # process: the scan callback shares the GIL with the PF thread (busy all the time on the Jetson, 70-140 ms per step). Every torch
    # op and every big numpy op releases the GIL and has to wait for it again, up to the switch interval (5 ms by default) each
    # time ("convoy"): the policy step alone has ~50 such ops. Measured on the PC with one busy Python thread: policy step 240 ms
    # (eager, 5 ms) -> 16 ms (one TorchScript call) -> about 3 ms with a 1 ms switch interval as well
    # (12/17 ready <= 10 s) the model loads in a thread from node start (parallel with the map / PF / race init); policy_fuse
    # False = no runtime kernel fusion (no NVRTC compiles at start-up; the eager-equality check is unchanged)
    self.declare_parameter('model_early', True)
    self.declare_parameter('policy_fuse', False)
    self.declare_parameter('policy_jit', True)          # the RMA step as one TorchScript call (kept only if = eager; else eager)
    self.declare_parameter('gil_switch_ms', 1.0)        # Python GIL switch interval [ms] for this process (0 = Python's 5 ms)
    self.declare_parameter('ctl_log', '')               # per /drive message timing log: '' = logs/ctl_<date>_<time>.csv unless h2h_log is
                                                        # 'none' (simulator), 'none' = off
    self.declare_parameter('ctl_gap_warn', 0.1)         # [s] a /drive gap longer than this while moving -> one log line with the breakdown
    try:
      gs_ = float(self.get_parameter('gil_switch_ms').value or 0.0)
      if gs_ > 0:
        sys.setswitchinterval(gs_ * 1e-3)
    except Exception:                     # noqa: BLE001
      pass
    self.declare_parameter('h2h_trail_link', '')        # (12/16) 'lock_l,lock_r,k_l,k_r' steering linkage inversion ('' = linear)
    self.declare_parameter('start_clear_m', 0.0)       # (12/16) standing + an obstacle closer than this ahead (raw LiDAR) -> do not start
    self.declare_parameter('start_clear_match', 0.0)   # ... only with a pose that explains this share of the scan (0 = no check; 0.6)
    self.declare_parameter('start_clear_max', 15.0)    # ... at most this long in one block [s]
    # (12/17 h2h-verify, GPT r191 #1: replay of P27 2018 t 144-172 / 2204 t 63-74: the frozen standstill pose put 3-6 cone returns
    # 0.16 m off the mapped walls on EVERY scan (1073/1073, 295/295) -> 'not a mapped wall' -> 15-30 s standing; with the detector's
    # scan-to-map alignment 0 of them) start_clear_align: the gate's wall test uses the laser pose aligned onto the map walls
    # (Detector._align on this scan); start_clear_det_age [s]: H2H detections older than this are not used by the gate (0 = no check);
    # start_clear_reset [s]: a block episode ends after this long clear, and while the keyboard holds the car (the timeout counts from
    # the handover, not from the grid). False / 0 = old behaviour
    self.declare_parameter('start_clear_align', False)
    self.declare_parameter('start_clear_det_age', 0.0)
    self.declare_parameter('start_clear_reset', 0.0)
    # (12/16 19:10, r174 A7) ... but an OBJECT (an H2H detection, or >= 3 raw returns > start_clear_obj_d from every mapped wall) holds
    # up to start_clear_obj_max s (0 = until it is gone): a 0.85 m panel 0.65 m ahead was driven into after 15 s. The 15 s release
    # stays for returns 0.15-0.3 m off the map (a wall board pushed by a crash must not hold the car forever)
    self.declare_parameter('start_clear_obj_d', 0.3)
    self.declare_parameter('start_clear_obj_max', 60.0)
    self.declare_parameter('start_clear_deg', 20.0)    # ... in this +- cone around straight ahead (H2H detections; raw LiDAR without H2H)
    self.declare_parameter('start_clear_go', 0.0)      # (12/16 race mode) ... and only after the cone was clear this long [s] (a person
                                                       # walking away clears it beam by beam; 0 = at once, as before)
    self.declare_parameter('relocate_search', 0.0)     # (12/16) lost for this long while standing -> search near the last valid pose (0 = off)
    self.declare_parameter('relocate_yaws', '0.0,0.6,-0.6')   # heading offsets [rad] from the course direction, cycled per try
    self.declare_parameter('restart_pp_below', 0.0)    # (12/16) Stanley steering below this speed after a standstill (0 = off)
    self.declare_parameter('restart_pp_dist', 3.0)     # ... for this many metres after the car stood still
    # (12/16 race rule: after the start only one `r`; after a crash the marshals put the car back and it must restart by itself)
    # RACE MODE (utils/race_mode.py, utils/relocalize.py): stuck (wheels turn, scan frozen) or localization lost while standing
    # -> HOLD (speed ramped to 0, steering 0, /drive keeps coming so the watchdog stays quiet) -> global relocalization on every
    # standing scan without any previous pose -> accepted (still, agreeing searches, limits) -> everything with a history reset
    # (PF, H2H tracks, policy history, slews, start gate) -> normal standing start. Teleop (s) always wins (mux priority).
    self.declare_parameter('race_mode', False)
    self.declare_parameter('race_lost_hold', 1.0)      # standing (< 0.3 m/s) with the localization lost this long -> HOLD [s] (0 = off)
    self.declare_parameter('race_min_hold', 2.0)       # a HOLD lasts at least this long [s]
    self.declare_parameter('race_hold_decel', 2.0)     # (12/16 17:35, P19) the HOLD speed command falls at most this fast [m/s^2]
    # (12/16 18:30, P20 box test 1746) STANDSTILL POSE HOLD: wheels still (< 0.05 m/s) for 0.3 s -> the last valid pose is kept
    # (valid, no scan matching) up to stand_hold_max s: behind a box 0.2 m ahead with people around (700+ of 1081 beams < 1 m)
    # the PF drifted 0.6 m / 37 deg and went invalid -> race mode HOLD -> no restart for 36 s. Released when the wheels turn or
    # the wheel odometry moves > 5 cm / 3 deg (PF restarts at the held pose), or when the share of beams that see through the
    # map walls at the held pose rose by > stand_hold_through over its value when the hold began, for 0.5 s (a coarse carried
    # check: lifted / carried far; people and boxes only shorten beams) -> invalid. Only a pose after 0.5 s of good matches
    # (ICP residual < 3 cm) is held, and none whose scan sees through the walls (> 30 %): after the 1746 115.5 s node stall the
    # PF flickered valid on garbage poses for 0.1 s.
    self.declare_parameter('stand_hold_max', 60.0)     # 0 = off
    self.declare_parameter('stand_hold_through', 0.45)   # 1746 box + people: rise up to 0.33 (held pose 0.3 m off along the straight)
    # (12/16 18:30, P20) speed command 0 and |v| < 0.1 m/s: steering 0 (19:10, r174 A4: was the last steering while moving)
    # instead of the policy's swings behind an obstacle (-0.5 <-> +0.45 in 1746; it set off at full lock). Race HOLD: 0 too
    self.declare_parameter('stand_steer_hold', True)
    # (12/16 21:00, run 2002 P26 t 230-243: pose invalid, the car drove 13 s on LiDAR only at 3.5 m/s on full lock) race mode only:
    # standing (|v| < race_lost_stand m/s) with the localization lost -> speed 0 (no blind start; the race HOLD relocalizes after
    # race_lost_hold s); lost longer than race_lost_slow s while moving -> the speed ramps to 0 at race_hold_decel (then the HOLD)
    self.declare_parameter('race_lost_stand', 0.3)     # 0 = off
    # (12/17 h2h-verify, GPT r191 #2) the race_lost_stand 0 is final: the low-speed slew floor (prev command - rate * dt) and the start kick
    # after it turned it into 0.9 -> 2.0 m/s (blind start). True: re-applied after the kick. False = old
    self.declare_parameter('race_lost_inhibit', False)
    # (12/17 P41, Codex r196) START GATE HYSTERESIS (race mode). 0358 launched 20 ms after '[race] standing with the localization lost'
    # on the first valid pose (the PF flickered for 3.5 s -> lap-1 hairpin crash); its first two commands after the mux handover
    # (7.18, 6.88 m/s) went out with the pose invalid: the race_lost_stand zero is skipped while teleop_active (TELEOP_HOLD after the
    # last key, the mux ack came within that callback) and the slew floor undid it on the next one (race_lost_inhibit False).
    # From the node start / any keyboard hold (and a race RESTART, see below) until the car drives (wheels >= 0.5 m/s): one tick with
    # the preview invalid (lost / map_lost / older than race_start_gate_age) closes the gate; it opens once the preview was valid
    # (and fresh) continuously for race_start_gate s. Applied last (after the kick and the wall guard) and also while the keyboard
    # holds the car: the first command after the handover is then 0. Every hold ends by itself after race_start_gate_max s
    # (keyboard time not counted). 0 = off
    # (12/17 scope) race_start_gate acts at the `r` launch (armed while the keyboard holds the car). At a race RESTART the same
    # hysteresis needs race_start_gate_restart > 0 (owned by the restart logic, claude/1217-restart); with 0 a restart is not held,
    # but until the car drives a command with the pose invalid is capped at race_restart_cap (no blind start above the restart cap)
    self.declare_parameter('race_start_gate', 0.0)
    self.declare_parameter('race_start_gate_restart', 0.0)
    self.declare_parameter('race_start_gate_age', 0.0)   # [s] 0 = the validity age gate only (loc_max_age)
    self.declare_parameter('race_start_gate_max', 10.0)
    # (12/17 P47, car 0811 + user: 'in the final the car must start on r at once') race_start_gate_recent [s]: at the `r` LAUNCH, standing,
    # with a valid pose seen within this many seconds, the pose hold ends after race_start_gate_recent_max s (a PF that just dropped one
    # tick near the opponent car does not hold the start up to race_start_gate_max). A pose lost for longer keeps the full hold. 0 = old
    self.declare_parameter('race_start_gate_recent', 0.0)
    self.declare_parameter('race_start_gate_recent_max', 1.0)
    # (12/17 P41) LOST HOLD: in the race-line windows lost_hold_win 'a:b,...' [m of s] the speed command may not rise above the last
    # command sent with a valid preview not older than lost_hold_age s, while the preview is invalid or older (0358 lap 1: a 0.3 s
    # PF dropout at s 5.8 -> the PF flickered valid / invalid every other scan and the policy re-accelerated 1.9 -> 4.2 m/s into the
    # hairpin entry, on the valid scans too). Not settled = any invalid / old preview within lost_hold_t s; the ceiling is the last
    # settled command, then the lowest command since (never rising). A ceiling only, before the slew. '' = off
    self.declare_parameter('lost_hold_win', '')
    self.declare_parameter('lost_hold_age', 0.25)
    self.declare_parameter('lost_hold_t', 0.3)          # [s] valid and fresh this long in a row = settled (the hold ends)
    # (12/17 P45) STALE-BUT-GOOD: a tick that is not fresh only because the PF result is old (loc_diag why 'age', PF valid, age <=
    # lost_hold_stale s, explained >= lost_hold_expl) counts as fresh for the hold. 0610 / 0615: every hold (s 6.2 / 7.7 / 4.6 / 4.5,
    # 2.90 -> 1.60 m/s) began with ONE such tick (age 0.250-0.251 s at CPU load, explained 0.87-0.98). 0358 lap 1 (the crash the hold
    # is for): its stale ticks explained 0.75-0.79 -> still held (tools/lost_hold_replay.py: 11 -> 8 cut ticks, same 1.28 m/s max cut;
    # 0610 / 0615 cuts -> 0; 0454 / 0130 / 0236 / 0352 0 -> 0). 0 = off (old)
    self.declare_parameter('lost_hold_stale', 0.0)
    self.declare_parameter('lost_hold_expl', 0.85)
    # (12/17 h2h-verify, r191 B5, car 2350 log: "car faces the other way: using Final1216L_l1207_rev.npz") race mode: the course
    # direction is locked (a car put down backwards must not drive the reversed line into the field). False = old
    self.declare_parameter('race_lock_dir', False)
    self.declare_parameter('race_lost_slow', 1.5)      # [s] 0 = off
    # (12/16 20:45, user P26: "take the crash-place pose and go, gentle start") after a race RESTART the speed is capped at
    # race_restart_cap m/s for the first race_restart_m metres (wheel odometry): a wrong relocation shows itself slowly
    self.declare_parameter('race_restart_cap', 2.5)    # [m/s] 0 = off
    self.declare_parameter('race_restart_m', 1.5)
    # (12/17 restart, car 0358 RESTART 1: put down 0.31 m from the right wall, the cap ended after 1.6 m with the body 0.12 m from the
    # wall, then 5.25 m/s into it) the gentle cap stays on past race_restart_m while the corridor ahead of the bumper
    # (raceFrontClear, race_restart_clear m long) has a return in it or the pose is invalid, at most race_restart_mmax m. 0 = off
    self.declare_parameter('race_restart_clear', 0.0)
    self.declare_parameter('race_restart_mmax', 4.0)
    # (12/17 restart) a WEAK PRIOR start (relocalize pt_weak_s, tier 'prior weak': best crash-place pose on a minimal fit) drives
    # like a last-resort start (raceLastResortCheck: aborted -> hold when the pose is lost / the scan goes through the walls, that
    # place excluded) but at most race_weak_cap m/s over race_lr_m metres. 0 = race_lr_cap
    self.declare_parameter('race_weak_cap', 0.0)
    # (12/16 21:20) a LAST-RESORT start (Relocator last_s: no accept after 30 s standing, best full-course place taken) drives at
    # most race_lr_cap m/s for race_lr_m metres; within race_lr_check m it is aborted (stop, hold, search again, that place
    # excluded) when the pose is lost or > race_lr_through of the beams pass through the map walls for race_lr_t s
    self.declare_parameter('race_lr_cap', 2.5)
    self.declare_parameter('race_lr_m', 4.0)
    self.declare_parameter('race_lr_check', 4.0)
    self.declare_parameter('race_lr_through', 0.15)
    self.declare_parameter('race_lr_t', 0.3)
    # (12/16 20:45, P27 run 2018: speed 0 for 30 s with no log line) every hold of this node ends by itself and is named:
    # hold_log_s: command 0 while the policy asks to drive (standing) -> one line every hold_log_s naming the stages that zeroed it
    # lost_stop_max: a lost_stop brake is released after this long [s] (0 = never; lost_stop is off in the race configs)
    # race_start_obj_max: in race mode the start gate holds an OBJECT at most this long [s] (start_clear_obj_max otherwise)
    self.declare_parameter('hold_log_s', 2.0)
    self.declare_parameter('lost_stop_max', 5.0)
    self.declare_parameter('race_start_obj_max', 15.0)
    # (12/17 P47, car 0811 + user: 'in the final the car must start on r at once, even with the opponent nearby') race mode, the `r`
    # LAUNCH only (the keyboard handed over and the car has not driven yet: start gate armed 'launch'): the forward-clearance hold
    # (object or not) ends after race_launch_clear_max s; the H2H stop / trailing cap still holds behind a car. Restarts after a crash
    # and standstills in the race keep start_clear_max / race_start_obj_max. 0 = off (old)
    self.declare_parameter('race_launch_clear_max', 0.0)
    self.declare_parameter('race_retry_s', 8.0)        # after a crash: not lifted / moved by the marshals -> restart in place after this [s]
    self.declare_parameter('race_retries', 1)          # ... at most this many times in a row (then only after being moved)
    # (12/17 restart, car 0403 HOLD 1: stuck next to a box, the pose was found after 2 s, the in-place restart came at 8 s) in place,
    # not moved, hold reason 'driving command, no motion' (not a wall push): restart already after race_retry_clear_s [s] when the
    # corridor ahead of the bumper is free (raceFrontClear). 0 = off
    self.declare_parameter('race_retry_clear_s', 0.0)
    # (12/17 user 05:15: ready <= 10 s after the car is put on the grid; the node is started at the pit and the car carried) GRID
    # PRIOR, race mode, until the car first drove itself (>= 1 m/s, keyboard released): while the pose is not found / lost / the car
    # was carried (scan changed with the wheels still), standing searches look only around the start spots race_grid
    # 's,d;s,d' (centerline progress s [m], d [m] left of the centerline of the course), counter-clockwise headings
    # (utils/relocalize prior tier, race_grid_reloc overrides), at most one every race_grid_every s. An accepted pose resets the
    # localization (or confirms a valid PF pose within 0.3 m / 11 deg). '' = off
    self.declare_parameter('race_grid', '')
    self.declare_parameter('race_grid_reloc', 'pt=1,pt_r=1.0,pt_rmax=1.5,pt_head=0.6,pt_head_max=0.8,pt_grow_s=1.0,pt_full_s=1e9,'
                                              'pt_still=0.3,win_top=8,win_iters=6')
    self.declare_parameter('race_grid_every', 0.3)
    # (12/17 placement, start point not fixed yet) race_grid may hold the token 'auto' (e.g. 'auto' or '0.6,0.1;auto'): the pose where
    # the car stood localized >= 1 s before the first drive becomes a start spot too (a later carry / re-placement there locks at once).
    # race_grid_fallback [s]: standing this long with the pose lost and no start spot fitting -> the course-wide start search
    # (CarPreview.start, counter-clockwise candidates first; car 2.1-2.6 s) is started. 0 = off
    self.declare_parameter('race_grid_fallback', 1.0)
    # (12/17 08:03 run 76 bug, grid fix) a click always wins over the grid prior; a grid pose replaces the course-wide start search's
    # pose only with a share >= race_grid_share_margin higher; 'auto' learns a start spot only from a click / start search fix or a
    # grid pose with share >= race_grid_auto_share, after the car stood there >= 1 s
    self.declare_parameter('race_grid_share_margin', 0.03)
    self.declare_parameter('race_grid_auto_share', 0.95)
    # GlobalSearch overrides of the grid passes (12/17 grid replay 0130: 8 ICP seeds x 6 iterations took a place 0.6 m along the start
    # straight; 16 x 10: 0.05-0.26 m from the PF / course-wide start pose in 0130 / 0236 / 0442 / 0454 / 0458)
    self.declare_parameter('race_grid_gs', 'win_top=16,win_iters=10')
    # (12/17 P44, 0534: r inside a CPU stall, PF results 250-380 ms old while the car stood still with a 1 cm match -> the start gate held
    # 0.2 + 3.4 + 1.1 s, wheels +4.1 s) True: the start gate's age check (race_start_gate_age) accepts a pose the standing exception
    # (loc_still_m > 0: wheels <= loc_still_m / 3 deg and the scan unchanged since that PF scan, explained >= loc_still_expl) kept valid
    # = the last good pose is held while the car has not moved. Replay (tools/start_gate_replay.py, gate 1.0 s): 0534 hold 5.1 -> 0.06 s,
    # 0537 0.45 -> 0.0 s, 0130 / 0236 / 0454 unchanged. False = old (needs loc_still_m > 0 to do anything)
    self.declare_parameter('race_start_gate_still', False)
    # (12/17 14:00, sim on 94926554: put down at s 42.7 turned -60 deg -> NEVER restarted, 5 of 5) the search after a crash measures the
    # HEADING of a place against: '' = the course centerline (old), 'race' = the race line (GlobalSearch.set_head_line; places, distances
    # and progress stay on the centerline). Only the race hold's search; the start (click, start search, grid prior) is unchanged
    self.declare_parameter('race_head_line', '')
    self.declare_parameter('race_reloc', '')           # Relocator / GlobalSearch overrides 'key=value,...' (utils/relocalize.py)
    self.declare_parameter('race_stuck', '')           # StuckDetector overrides 'key=value,...' (utils/race_mode.py)
    # (12/17 h2h-verify, car 0139 run 56) 'pushing a wall' test (race_stuck push_gap > 0): a return within race_push_r [m] in the front
    # half (|angle| <= 100 deg, our own box -132..-48 deg excluded)
    self.declare_parameter('race_push_r', 0.30)
    # (12/17 v17b, car 0139 run 56 + Codex r194 6.5: put down 0.14-0.18 m from the S1 inside wall, the restart / the launch after a
    # VESC-cut standstill steered full lock toward it at 1-2 m/s and hit it again) WALL GUARD, armed by an automatic RESTART and by any
    # standstill >= race_wall_stand s once the car has driven (not the grid `r` start): the body (race_wall_body 'x_rear,x_front,half
    # width' [m] about the base) is swept along the arc of the steering command for race_wall_look m (bicycle about the rear axle
    # race_wall_axle, wheelbase race_wall_wb); the clearance to the scan points (2nd beam, inside the body = own returns, ignored)
    # must stay >= min(race_wall_clear, the clearance now - 1 cm) (steering that brings the body closer to a wall that is already
    # close gets no authority). Else the steering nearest the command that does is taken; none (blocked / boxed in) -> speed 0.
    # Speed <= race_wall_v while the body is within race_wall_near of a return or the steering was changed (the start kick from rest
    # stays possible: the motor needs it). Applied after every other speed stage (start kick included). The window ends once the
    # LOCALIZED pose moved race_wall_m from where it was armed and the body was race_wall_near clear for 5 scans. 0 = off
    self.declare_parameter('race_wall_clear', 0.0)
    self.declare_parameter('race_wall_m', 2.0)
    self.declare_parameter('race_wall_v', 1.0)
    self.declare_parameter('race_wall_near', 0.30)
    self.declare_parameter('race_wall_look', 0.5)
    self.declare_parameter('race_wall_stand', 0.5)
    self.declare_parameter('race_wall_body', '-0.18,0.36,0.15')
    self.declare_parameter('race_wall_axle', -0.10)
    self.declare_parameter('race_wall_wb', 0.33)
    # race_wall_front / race_wall_side: the corridor ahead of the bumper that must be free for an in-place retry after 'pushing a wall'
    self.declare_parameter('race_wall_front', 0.30)
    self.declare_parameter('race_wall_side', 0.03)
    # (12/17 v17b, sim w_rcwB2 run 2: put down 0.10 m from the S1 wall facing it at 62 deg -> every arc hit the wall -> BLOCKED for
    # the rest of the run = the car never restarted) after race_wall_block_t s BLOCKED the steering with the LARGEST swept clearance
    # is taken at <= race_wall_v (a touch at walking pace instead of standing forever; every hold must end by itself). 0 = blocked forever (default; 12/17 restart: cherry-picked from h2h-verify e192f646, default off)
    self.declare_parameter('race_wall_block_t', 0.0)
    # (12/17 P50, car 0853 t 55.9-57.6 / 0720 t 262.6-265.6 + sim dyn s 16.4) race_wall_h2h 'd,psi': a standstill made by the H2H cap / STOP
    # (normal stop behind the car ahead: localized, within d [m] of the race line and psi [rad] of its heading) arms only the STEERING check:
    # no speed limit from a wall nearby (in the hairpin the walls are always < race_wall_near -> 1.0 m/s for 2 m + 5 scans after the leader
    # had gone), and the window ends once the car rolls (>= 0.8 m/s) with the arc of the policy's own steering clear for 3 scans. Every
    # other standstill and every restart after a crash: as before. '' = old
    self.declare_parameter('race_wall_h2h', '')
    # (12/17 P54, sim: put down in the loop at s 37.5 +0.23 m -25 deg -> second crash at s 41-42 in 6 of 6) race_restart_pp 'v,m[,s0:s1]': only after an
    # AUTOMATIC restart the race-line Stanley steers below v m/s for the first m metres (= restart_pp_below / _dist, which also act on the
    # race start and H2H stops). At 1.1 m/s on the line at the loop exit the policy steered full RIGHT. '' = off
    self.declare_parameter('race_restart_pp', '')
    # h2h_onset_soft 'drop m/s,n cycles' [,level[,gap m]] (e.g. '0.3,2,3,2.0'; '' = off): see h2hOnset. Exempt from urgency `level` on (default 2; 3 = never
    # exempt: the car's fault at 1045 t 339.9 WAS level 2) and below `gap` m (centre gap, default 2.0; more when the stop from this speed needs more) / without a measured gap. Only softens the first n commands of a new H2H limit
    self.declare_parameter('h2h_onset_soft', '')
    on_ = str(self.get_parameter('h2h_onset_soft').value or '').strip()
    self.on_cfg = (float(on_.split(',')[0]), int(on_.split(',')[1]), int((on_.split(',') + ['2'])[2]), float((on_.split(',') + ['2', '2.0'])[3])) if on_ else None
    self.declare_parameter('race_map_dir', '')         # the global search on this map (same frame as map_dir, e.g. made from a lap
                                                       # on today's walls); '' = map_dir. The PF keeps map_dir
    self.declare_parameter('h2h_log', '')       # per-scan CSV; '' = logs/h2h_<date>_<time>.csv, 'none' = no log

    self.scan_topic = self.get_parameter('scan_topic').value
    self.drive_topic = self.get_parameter('drive_topic').value
    self.odom_topic = self.get_parameter('odom_topic').value
    self.speed_limit = float(self.get_parameter('speed_limit').value)
    if 0 < self.speed_limit < 2.0:
      # trained with caps 2-8 m/s (speed-limit input) and a 2.0 m/s start kick: below 2.0 both are outside training
      self.get_logger().warn(f'[drive] speed_limit {self.speed_limit} < 2.0 m/s: outside the trained caps (2-8) and below '
                             'the start kick (2.0 m/s); use speed_min (low-speed mode) for slower runs')
    self.speed_min = float(self.get_parameter('speed_min').value)
    self.gain_left = float(self.get_parameter('steer_gain_left').value)
    self.gain_right = float(self.get_parameter('steer_gain_right').value)
    def parse_map(txt):
      pts = sorted((float(a), float(b)) for a, b in (kv.split(':') for kv in txt.replace(' ', '').split(',') if kv))
      return (np.r_[0.0, [a for a, _ in pts]], np.r_[0.0, [b for _, b in pts]]) if pts else None
    self.steer_map = (parse_map(self.get_parameter('steer_map_left').value),
                      parse_map(self.get_parameter('steer_map_right').value))
    for side, m in zip(('left', 'right'), self.steer_map):
      if m is not None:
        self.get_logger().warn(f'[drive] STEER MAP {side}: ' + ', '.join(f'{a:.3f}->{b:.3f}' for a, b in zip(*m)))
    if (self.gain_left, self.gain_right) != (1.0, 1.0):
      self.get_logger().warn(f'[drive] STEER GAIN on: left x{self.gain_left:.2f}, right x{self.gain_right:.2f}')
    self.ramp = None
    r0 = float(self.get_parameter('speed_ramp_start').value)
    if r0 > 0:
      self.ramp = dict(start=r0, step=float(self.get_parameter('speed_ramp_step').value),
                       every=float(self.get_parameter('speed_ramp_every').value),
                       max=float(self.get_parameter('speed_ramp_max').value), t=0.0, last=None,
                       laps=int(self.get_parameter('speed_ramp_laps').value))
      self.lap_count, self.lap_last_i = 0, None
      self.speed_limit = r0
      every = (f"{self.ramp['laps']} lap(s)" if self.ramp['laps'] > 0 else f"{self.ramp['every']:.0f} s of driving")
      self.get_logger().warn(f"[ramp] SPEED RAMP on: cap {r0:.1f} m/s, +{self.ramp['step']:.1f} every {every}, "
                             f"up to {self.ramp['max']:.1f}")
    if self.speed_limit > 0:
      self.get_logger().info(f'[drive] speed limited to {self.speed_limit} m/s')

    # steering limits the servo can reach. Commands beyond them would be clipped by the VESC anyway;
    # clipping here keeps the action history (model input) equal to what the car really did.
    vesc_config = self.get_parameter('vesc_config').value
    try:
      self.steer_min, self.steer_max = steering_command_limits(vesc_config)
      self.get_logger().info(f'[drive] steering command limits from {vesc_config}: '
                             f'right {self.steer_min:+.3f}, left {self.steer_max:+.3f}')
    except Exception as e:
      self.steer_min, self.steer_max = -np.inf, np.inf
      self.get_logger().warn(f'[drive] could not read servo limits from {vesc_config} ({e}); '
                             'steering is not clipped here (the VESC still clips at the servo end)')

    # fix seed
    seed = 123
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

    # device
    if torch.cuda.is_available():
      self.device = torch.device('cuda:0')
      self.get_logger().info('[torch] cuda is used.')
    else:
      self.device = torch.device('cpu')
      self.get_logger().info('[torch] cpu is used.')
    
    # load parameters
    name = self.get_parameter('name').value
    algo_idx = self.get_parameter('algo_idx').value
    save_dir = os.path.join(sim_path, f"results/{name}/{algo_idx}/sim2real")
    backup_dir = os.path.join(sim_path, f"results/{name}/{algo_idx}/backup")
    with open(f'{backup_dir}/f1tenth.yaml', 'r') as f:
      self.args = EasyDict(YAML().load(f))

    # low-speed test mode: policy speed v in [min_speed, cap] <-> car speed in [speed_min, cap]
    self.remap = None
    if self.speed_min > 0:
      lo, cap = float(self.args.min_speed), self.speed_limit
      if cap > lo and 0 < self.speed_min < lo:
        self.remap = (lo, cap, self.speed_min)
        self.get_logger().warn(f'[drive] SPEED REMAP on: policy {lo:.2f}-{cap:.2f} m/s -> car '
                               f'{self.speed_min:.2f}-{cap:.2f} m/s (odom mapped back for the policy)')
      else:
        self.get_logger().error(f'[drive] speed_min {self.speed_min} ignored: needs 0 < speed_min < model '
                                f'min_speed {lo} < speed_limit {cap}')

    # observation
    '''
      obs_dim, lidar processing and speed input come from the model's backup
      f1tenth.yaml, so the real car builds observations exactly like in training.
    '''
    self.obs_dim = self.args.obs_dim
    # policy angle [rad] -> servo command, per side (models from 11/23 on); older models: one gain
    g = float(self.args.get('steer_cmd_gain', 1.0))
    self.cmd_gain = (float(self.args.get('steer_cmd_gain_left', g)), float(self.args.get('steer_cmd_gain_right', g)))
    self.get_logger().info(f'[drive] max_steer {self.args.max_steer} rad, command gain left {self.cmd_gain[0]:.3f} '
                           f'right {self.cmd_gain[1]:.3f}')
    # start kick from the model's config (same as the sim); models without it (up to IL run 8) get none
    self.kick_cfg = get_kick_config(self.args)
    self.slew_cfg = get_slew_config({k: self.get_parameter(k).value for k in ('speed_slew_up', 'speed_slew_down')})
    self.prev_speed_cmd, self.prev_cmd_time, self.prev_speed_rate = None, None, 0.0
    self.speed_jerk = float(self.get_parameter('speed_jerk').value)
    self.nobrake_below = float(self.get_parameter('nobrake_below').value)     # (12/13)
    self.nobrake_min_cmd = float(self.get_parameter('nobrake_min_cmd').value)
    self.nobrake_hits = 0
    self.hpInit()                         # (12/17 r187 2.3 / 2.4) hairpin speed rules H / V (off by default)
    self.ggInit()                         # (12/17 Codex r190 B6) grip guard (off by default) + readiness line
    self.slipInit()                       # (12/17 Codex r195 3) wheel-spike throttle shaping (off by default)
    self.slew_low_down = float(self.get_parameter('slew_low_down').value)     # (12/13)
    # (12/16 shortcut) PASSAGE TRACKER (utils/passage_tracker.py, docs/SHORTCUT_TRACKER_1216.md): an optimized trajectory through the
    # shortcut + delay-aware tracking drives while the car is inside passage_track_win ('s0:s1' [m] of the tables' line coordinate, past
    # the lap end: + lap length). passage_track = tables npz ('' = off). passage_track_align: the tracker localizes itself by aligning every
    # scan to the course map from its own prediction (the particle filter only starts it: its yaw jitters by 7-8 deg on the car).
    # passage_track_vs: speed scale of the trajectory (< 1 = slower). Not while teleop / the fallback drives / H2H overtakes; while H2H
    # trails it steers and the trailing cap keeps limiting the speed. passage_track_slow 's0:s1:v': the policies cannot drive the passage:
    # where the tracker should drive but cannot (no pose), the speed is capped at v.
    self.declare_parameter('passage_track', '')
    self.declare_parameter('passage_track_win', '21.0:43.0')
    self.declare_parameter('passage_track_align', True)
    self.declare_parameter('passage_track_vs', 1.0)
    self.declare_parameter('passage_track_slow', '26.6:34.8:1.2')
    self.declare_parameter('passage_track_holdover', True)   # a lost scan (16-36 % on the car): send the command predicted for it, not the old one
    self.ptk, self.ptk_pose, self.ptk_t, self.ptk_hits, self.ptk_on, self.ptk_scan, self.ptk_sent = None, None, None, 0, False, None, (0.0, 0.0)
    self.ptk_next, self.ptk_held, self.ptk_seq, self.ptk_thread, self.ptk_hold_n, self.ptk_auto = None, None, 0, None, 0, True
    self.ptk_pass, self.ptk_passes = None, 0
    if str(self.get_parameter('passage_track').value or ''):
      from utils.passage_tracker import PassageTracker
      w_ = tuple(float(q) for q in str(self.get_parameter('passage_track_win').value).split(':'))
      self.ptk = PassageTracker(str(self.get_parameter('passage_track').value), w_, vs=float(self.get_parameter('passage_track_vs').value))
      self.get_logger().warn(f"[passage] TRACKER {self.get_parameter('passage_track').value} drives in s {w_[0]:.1f}-{w_[1]:.1f} m")
    self.slew_low_v = float(self.get_parameter('slew_low_v').value)
    self.lock_vfloor = float(self.get_parameter('lock_vfloor').value)       # (12/15)
    self.push = {k: float(self.get_parameter('push_' + k).value) for k in ('dv', 'eps', 'steer', 'scale', 'abrake', 'win_m')}   # (12/16)
    self.push_hits, self.push_env = 0, {}
    self.sec_floor = [tuple(float(q) for q in p.split(':')) for p in str(self.get_parameter('section_floor').value or '').split(';') if p.strip()]
    self.sec_env, self.sec_hits = {}, 0
    def win_(k):                          # 's0:s1:x,...' -> [(s0, s1, x)]
      return [tuple(float(q) for q in w.split(':')) for w in str(self.get_parameter(k).value or '').split(',') if w.strip()]
    vfl_, vri_ = win_('section_vfloor'), win_('section_rise')
    self.vf = None if not (vfl_ or vri_) else dict(fl=vfl_, ri=vri_, n=0, mx=0.0, rn=0, rmx=0.0, inw=False, st_t=-1e9,
                                                   blocked=0, why='', laps=0, sa=float('nan'), sb=float('nan'))
    if self.vf is not None:
      self.get_logger().warn(f'[rule] APEX FLOOR {vfl_} (cmd >= v m/s) + RISE {vri_} (sent cmd up <= a m/s^2): solo only, wheels >= '
                             f"{float(self.get_parameter('section_vf_wheel').value):.1f} m/s, not within "
                             f"{float(self.get_parameter('section_vf_stand').value):.1f} s of a standstill")
    # (12/16 r186) s2_trim / loop_trim / launch_test state + counters (steps, episodes)
    self.s2_floor, self.s2_on, self.s2_now, self.s2_trim_hits, self.s2_trim_n, self.s2_trim_dv_max = 0.0, False, False, 0, 0, 0.0
    self.s2_block = {}
    self.loop_on, self.loop_trim_hits, self.loop_trim_n = False, 0, 0
    self.launch = None if not bool(self.get_parameter('launch_test').value) else dict(state='wait', t0=None)
    self.launch_hits = 0
    self.lead_hist, self.lead_on, self.lead_now, self.steer_lead_hits, self.steer_lead_n, self.lead_max = deque(maxlen=40), False, False, 0, 0, 0.0
    self.lead_steer = None
    self.acap, self.acap_now, self.acap_p = [], False, None
    for q_ in str(self.get_parameter('approach_cap').value or '').split(','):
      if q_.strip():
        v_ = [float(z_) for z_ in q_.split(':')]
        if len(v_) != 3 or not v_[0] < v_[1] or not 4.0 <= v_[2] <= 8.0:
          raise RuntimeError(f"approach_cap '{q_}': needs s0:s1:v with s0 < s1 and v 4-8 m/s")
        self.acap.append(v_)
    self.sadd, self.sadd_hits, self.sadd_blk, self.sadd_in, self.sadd_w = [], 0, {}, False, 0
    for q_ in str(self.get_parameter('steer_add').value or '').split(','):
      if q_.strip():
        v_ = [float(z_) for z_ in q_.split(':')]
        if len(v_) not in (5, 10) or abs(v_[0]) > 0.04 or not v_[1] < v_[2] <= v_[3] < v_[4]:
          raise RuntimeError(f"steer_add '{q_}': needs rad:s0:s1:s2:s3[:ey:epsi:v0:v1:clear] with |rad| <= 0.04 and rising s")
        self.sadd.append(v_)
    self.ab_seg, self.ab_prev_s, self.ab_arm = 0, None, '-'
    self.s2_latch = None
    for k_, on_ in (('s2_trim', bool(self.get_parameter('s2_trim').value)), ('loop_trim', bool(self.get_parameter('loop_trim').value)),
                    ('launch_test', self.launch is not None), ('steer_lead', float(self.get_parameter('steer_lead').value) > 0),
                    ('ab_pattern ' + str(self.get_parameter('ab_pattern').value), bool(self.get_parameter('ab_pattern').value))):
      if on_:
        self.get_logger().warn(f'[rule] {k_} ON (r186 test rule)')
    self.pc_win = [tuple(float(q) for q in p.split(':')) for p in str(self.get_parameter('passage_ctrl').value or '').split(';') if p.strip()]
    self.pc_pose, self.pc_t, self.pc_hits, self.pc_align_ok = None, -1e9, 0, 0
    self.pc_det = None
    self.hsc, self.hsc_on = None, False                  # (12/17) hairpin + S controller (hscParse after the course is loaded)
    self.push_sectors = [tuple(float(q) for q in p.split(':')) for p in str(self.get_parameter('push_sectors').value or '').split(';') if p.strip()]
    self.self_mask = []
    for part in str(self.get_parameter('self_mask').value or '').split(';'):
      if part.strip():
        lo_, hi_, rm_ = (float(q) for q in part.split(':'))
        self.self_mask.append((np.radians(lo_), np.radians(hi_), rm_))
    self.self_mask_hits = 0
    self.mask_side_on = bool(self.get_parameter('h2h_mask_side').value)    # (P46) policy-input opponent masking
    self.mask_trail = float(self.get_parameter('h2h_mask_trail').value or 0.0)    # (P48)
    if self.self_mask:
      self.get_logger().warn(f'[scan] SELF-MASK {self.get_parameter("self_mask").value}: own-box returns ignored')
    self.lock_cmd = float(self.get_parameter('lock_cmd').value)
    self.lock_hits = 0
    self.slew_low_cmd = bool(self.get_parameter('slew_low_cmd').value)            # (12/15)
    self.brake_onset_rate = float(self.get_parameter('brake_onset_rate').value)
    self.brake_onset_t = float(self.get_parameter('brake_onset_t').value)
    self.brake_onset_vmax = float(self.get_parameter('brake_onset_vmax').value)
    self.braking, self.brake_since, self.onset_hits = False, -1e9, 0
    if self.slew_low_cmd or self.brake_onset_rate > 0:
      self.get_logger().warn(f'[speed] VESC GUARD: low-speed limit on min(odom, prev cmd) {self.slew_low_cmd}, braking onset '
                             f'<= {self.brake_onset_rate:.1f} m/s^2 for {self.brake_onset_t:.2f} s')
    if bool(self.get_parameter('vesc_shape').value):
      gp_ = lambda k: float(self.get_parameter(k).value)
      if not bool(self.get_parameter('vesc_shape_v2').value):
        self.get_logger().warn('[speed] VESC BRAKE SHAPER v1 (the 12/17 00:00 car build; vesc_shape_v2 false)')
      else:
        self.get_logger().warn(f"[speed] VESC BRAKE SHAPER v2 (12/17, vesc_shape_v2): taper {gp_('vesc_shape_vmax') - gp_('vesc_shape_taper'):.1f}-"
                               f"{gp_('vesc_shape_vmax'):.1f} m/s, stale wheel {gp_('vesc_shape_stale_t'):.2f} s, coast {gp_('vesc_shape_coast_t'):.2f} s "
                               f"below {gp_('vesc_shape_coast_v'):.1f} m/s (0 = off), debounce {gp_('vesc_shape_deb_t'):.2f} s (0 = off), "
                               f"step kept after the onset: {'ON' if bool(self.get_parameter('vesc_shape_step_keep').value) else 'off'}, "
                               f"re-onset only within {gp_('vesc_shape_reon_gap'):.2f} m/s of the wheels, dt max {gp_('vesc_shape_v2_dt_max'):.2f} s, "
                               f"raise cap {'off' if gp_('vesc_shape_raise_max') < 0 else str(gp_('vesc_shape_raise_max')) + ' m/s'}, "
                               f"drive drop <= {gp_('vesc_shape_drive_drop'):.2f} m/s per message (0 = off)")
      self.get_logger().warn(f"[speed] VESC BRAKE SHAPER (all sources, last stage) below {gp_('vesc_shape_vmax'):.1f} m/s: brake onset "
                             f"<= {gp_('vesc_shape_on_err'):.1f} m/s below the wheels, <= {gp_('vesc_shape_step'):.2f} m/s per message for {gp_('vesc_shape_on_t'):.2f} s, then "
                             f"{gp_('vesc_shape_rate_mid'):.1f} / {gp_('vesc_shape_rate_low'):.1f} (< {gp_('vesc_shape_low_v'):.1f} m/s) / "
                             f"{gp_('vesc_shape_crawl_rate'):.1f} (< {gp_('vesc_shape_crawl_v'):.1f} m/s) m/s^2, crawl hold "
                             f"{gp_('vesc_shape_crawl_hold'):.1f} s")
    if self.sec_floor:
      self.get_logger().warn(f'[speed] SECTION FLOOR {self.sec_floor}: cmd >= scale x plan braking envelope inside the sections')
    if self.push['dv'] > 0:
      self.get_logger().warn(f"[speed] THROTTLE FLOOR: not braking and |steer| <= {self.push['steer']:.2f} -> cmd >= min(odom + "
                             f"{self.push['dv']:.1f}, plan x {self.push['scale']:.2f} braking envelope at {self.push['abrake']:.1f} m/s^2)")
    if self.lock_vfloor > 0:
      self.get_logger().warn(f'[speed] FULL-LOCK FLOOR: |policy steer| >= {self.lock_cmd:.2f} -> speed >= {self.lock_vfloor:.2f} m/s')
    if self.slew_low_down > 0:
      self.get_logger().warn(f'[speed] gentle braking below {self.slew_low_v:.1f} m/s: command falls at most {self.slew_low_down:.1f} m/s^2')
    if self.nobrake_below > 0:
      self.get_logger().warn(f'[speed] no braking below {self.nobrake_below:.1f} m/s (coast; commands < {self.nobrake_min_cmd:.1f} m/s and H2H caps excepted)')
    if self.speed_jerk > 0:
      self.get_logger().info(f'[slew] speed command jerk limited to {self.speed_jerk:.0f} m/s^3')
    self.pulse_cfg = get_pulse_config({k: self.get_parameter(k).value
                                       for k in ('pulse_cap', 'pulse_v_low', 'pulse_len', 'pulse_margin')})
    self.pulse_caps, self.pulse_hits = {}, 0          # race-line plan (TrackPreview) -> cap array
    if self.pulse_cfg is not None:
      self.get_logger().info(f"[pulse] low-speed bumps of the plan flattened (below {self.pulse_cfg['v_low']:.1f} m/s, "
                             f"<= {self.pulse_cfg['max_len']:.1f} m, margin {self.pulse_cfg['margin']:.2f} m/s)")
    if self.slew_cfg is not None:
      self.get_logger().info(f'[slew] speed command limited to +{self.slew_cfg[0]:.1f} / -{self.slew_cfg[1]:.1f} m/s per s')
    if self.kick_cfg:
      self.get_logger().info(f"[drive] start kick: commands < {self.kick_cfg['speed']} m/s become "
                             f"{self.kick_cfg['speed']} m/s while odom < {self.kick_cfg['below']} m/s")
    self.obs_cfg = get_obs_config(self.args)       # raises if obs_dim doesn't match
    self.use_speed = self.obs_cfg['speed']['enabled']
    lidar_cfg = self.obs_cfg['lidar']
    self.get_logger().info(f"[obs] lidar 1080 -> {lidar_cfg['num_beams']} ({lidar_cfg['pooling']} pooling"
                           f"{', zones ' + str(lidar_cfg['zones']) if lidar_cfg.get('zones') else ''}), "
                           f"max_range {lidar_cfg['max_range']} m, "
                           f"speed input: {'/' + self.odom_topic if self.use_speed else 'off'}, "
                           f"action history: {self.obs_cfg['history']['length']}, "
                           f"speed-limit input: {'on' if self.obs_cfg['speed_limit']['enabled'] else 'off'} (obs_dim {self.obs_dim})")
    # last commands this node sent (normalized), same as ActionHistory in utils/env.py
    self.history = ActionHistory(self.obs_cfg['history']['length'])
    self.model_th, self.model_res = None, None
    if self.get_parameter('rma_ckpt').value and bool(self.get_parameter('model_early').value):
      self.model_t0 = time.monotonic()
      self.model_th = threading.Thread(target=self.loadMain, args=(save_dir,), daemon=True, name='model_load')
      self.model_th.start()

    # track preview (plan B): localization on the course map -> race line / speed plan ahead (utils/localizer.py)
    self.carpv, self.odom_pose = None, None
    yf_ = str(self.get_parameter('odom_yaw_fit').value or '').strip()
    self.odom_yaw_fit = tuple(float(q) for q in yf_.split(',')) if yf_ else None
    self.odom_raw = self.odom_fit = None
    self.loc_pub = None
    self.h2h = None
    if self.obs_cfg['preview']['enabled']:
      course, map_dir = self.get_parameter('course').value, self.get_parameter('map_dir').value
      if not course or not map_dir:
        raise RuntimeError('this model uses the track preview: set the course (.npz) and map_dir parameters '
                           '(agent_preview.yaml, MAP_TOOL.md)')
      from utils.localizer import CarPreview
      dyn = os.path.join(backup_dir, 'dynamic.yaml')
      lidar_off = 0.17
      if os.path.exists(dyn):
        with open(dyn) as f:
          lidar_off = float(YAML().load(f).get('lidar_pos_offset', 0.17))
      t0 = time.monotonic()
      if getattr(self, 'pc_win', None) and bool(self.get_parameter('passage_align').value):
        from utils.h2h.detect import CourseMap, Detector
        self.pc_det = Detector(CourseMap(course), float(self.get_parameter('laser_x').value), {'align_iters': 4})
        self.get_logger().warn(f'[passage] CONTROLLER {self.pc_win} with scan-to-map aligned pose')
      self.pc_tp = None
      pl_ = str(self.get_parameter('passage_line').value or '')
      if getattr(self, 'pc_win', None) and pl_:          # (12/16 hairpin rule) the controller's own line
        from utils.preview import TrackPreview
        self.pc_tp = TrackPreview(np.asarray(np.load(pl_)['raceline'], float), self.obs_cfg['preview'])
        self.get_logger().warn(f'[passage] tracks the line of {pl_} (L {self.pc_tp.L:.2f} m)')
      if self.ptk is not None and bool(self.get_parameter('passage_track_align').value):
        self.ptk.use_map(course)
      if bool(self.get_parameter('hsc').value):
        self.hsc = self.hscParse(course)                 # (12/17) hairpin + S controller
      self.carpv = CarPreview(course, map_dir, self.obs_cfg['preview'], laser_x=float(self.get_parameter('laser_x').value),
                              lidar_pos_offset=lidar_off, log=self.get_logger().info,
                              stride=int(self.get_parameter('loc_stride').value),
                              **(self._pf_args() if self.get_parameter('loc_method').value == 'pf' else {}))
      self.get_logger().info(f'[preview] course {course}, map {map_dir} ({len(self.carpv.loc.pts)} wall cells, '
                             f'{time.monotonic() - t0:.1f} s); the start pose is searched at the first scan')
      if bool(self.get_parameter('race_lock_dir').value) and bool(self.get_parameter('race_mode').value):
        self.carpv.lock_dir = True        # (12/17 r191 B5) race: never switch to the _rev line (wrong-way driving)
        self.get_logger().info('[preview] race direction locked (race_lock_dir): no switch to the reversed course')
      self.loc_pub = self.create_publisher(PoseStamped, 'loc_pose', 10)
      self.loc_async = bool(self.get_parameter('loc_async').value)
      self.loc_max_age = float(self.get_parameter('loc_max_age').value)
      # (12/17 P39 / Codex r194 6.9) standing exception to the age gate (loc_still_m 0 = off) and its recent scans
      self.loc_still_m = float(self.get_parameter('loc_still_m').value or 0.0)
      self.loc_still_age = float(self.get_parameter('loc_still_age').value)
      self.loc_still_scan = float(self.get_parameter('loc_still_scan').value)
      self.loc_still_expl = float(self.get_parameter('loc_still_expl').value)
      self.loc_scans, self.loc_still_last = deque(), None
      self.loc_lock = threading.Lock()        # carpv.loc: one user at a time (worker / start search)
      self.loc_job, self.loc_result, self.loc_thread = None, None, None
      self.sh, self.sh_last, self.sh_still0 = None, None, None     # (12/16 P20) standstill pose hold
      self.loc_cv = threading.Condition()
      # RViz "2D Pose Estimate" (or tools/loc_gui.py on a PC without ROS): search the start pose again, near this pose
      self.pose_hint = None
      self.create_subscription(PoseWithCovarianceStamped, 'initialpose', self.onInitialPose, 10)
      self.loc_last_report = time.monotonic()
      self.start_try = -1e9               # last start search (they take 0.3 s+ each: at most every 0.5 s)
      self.lost_since = None
      self.lost_stop = float(self.get_parameter('lost_stop').value)
      self.lost_cap = float(self.get_parameter('lost_cap').value)
      self.lost_cap_after = float(self.get_parameter('lost_cap_after').value)
      if self.get_parameter('h2h_mode').value:
        self.initH2H(course)
      self.race = None
      if bool(self.get_parameter('race_mode').value):
        self.initRace(course)
    elif self.get_parameter('h2h_mode').value:
      raise RuntimeError('h2h_mode needs a model with the track preview (the course race line and a localized pose)')

    # load algorithm
    rma_ckpt = self.get_parameter('rma_ckpt').value
    if self.model_th is not None:         # (12/17 ready) loaded in a thread since the obs set-up: wait for it here
      tw_ = time.monotonic()
      self.model_th.join()
      if isinstance(self.model_res, Exception):
        self.get_logger().error(f'[model] agent load failed from {save_dir}: {self.model_res!r}')
        raise self.model_res
      self.get_logger().info(f'[model] loaded in a thread from node start: ready {time.monotonic() - self.model_t0:.1f} s after it '
                             f'started, the init waited {time.monotonic() - tw_:.1f} s for it')
    else:
      self.loadMain(save_dir)
      if isinstance(self.model_res, Exception):
        self.get_logger().error(f'[model] agent load failed from {save_dir}: {self.model_res!r}')
        raise self.model_res
    self.prim = EasyDict(args=self.args, obs_cfg=self.obs_cfg, history=self.history, rms=self.obs_rms, actor=self.actor,
                         cmd_gain=self.cmd_gain, name=f'{name}/{algo_idx}')
    self.enc_actor, self.enc_t, self.enc_steps = None, -1e9, 0
    enc_ckpt = self.get_parameter('h2h_encounter').value
    if enc_ckpt:
      if self.h2h is None or not rma_ckpt:
        raise RuntimeError('h2h_encounter needs h2h_mode and an RMA main model (rma_ckpt)')
      self.enc_actor = RmaPolicy(os.path.join(sim_path, enc_ckpt), self.obs_dim, self.device,
                                 jit=bool(self.get_parameter('policy_jit').value))
      with torch.no_grad():
        self.enc_actor(torch.zeros(self.obs_dim, dtype=torch.float32, device=self.device))
      self.enc_actor.reset()
      self.enc_hold = float(self.get_parameter('h2h_hold').value)
      self.get_logger().warn(f'[h2h] ENCOUNTER controller {enc_ckpt}: drives while TRAIL / OT (+{self.enc_hold:.1f} s) in '
                             f'active mode; {name}/{algo_idx} otherwise')
    self.fb, self.fb_on = None, False
    fb_name = self.get_parameter('fallback_name').value
    if self.carpv is not None and fb_name:
      self.fb = self.loadPolicy(fb_name, int(self.get_parameter('fallback_algo_idx').value))
      self.fb_cap = float(self.get_parameter('fallback_speed_limit').value)
      self.lost_switch = float(self.get_parameter('lost_switch').value)
      self.get_logger().info(f'[fallback] localization lost > {self.lost_switch:.1f} s -> {self.fb.name} drives '
                             f'(LiDAR only, cap {self.fb_cap:.1f} m/s) until the pose is valid again; lost_stop not used')

    # subscribe
    # newest scan only (a slow callback must not work through a backlog of old scans)
    scan_qos = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.BEST_EFFORT)
    self.laser_sub = self.create_subscription(LaserScan, self.scan_topic, self.scanCallback, scan_qos)
    self.scan_checked = False
    # while the keyboard holds or drives the car, the commands sent here are not executed: keep the action history
    # empty then (like a simulator reset) instead of filling it with commands the car never ran. 11/24 run 1515: behind
    # the hold the history fed back on itself (steering 0 -> 0.42 rad with the car standing) and the car set off at 0.40 rad
    self.teleop_time = None
    # (12/17, Codex r189 4) newest only: a queued backlog processed after a slow scan callback extended the hold
    self.teleop_sub = self.create_subscription(AckermannDriveStamped, self.get_parameter('teleop_topic').value,
                                               self.teleopCallback, 1)
    self.releaseInit()
    self.preflightInit()
    self.odom_speed, self.odom_time = None, None
    if self.use_speed or self.obs_cfg['preview']['enabled']:
      # (12/16 18:30, Codex r172) newest only: with depth 10 a backlog after an executor stall was processed in a burst and the PF
      # took the whole accumulated wheel travel as the motion between two recent scans (1648: 0.91 m for 0.20 m real; 1626: 1.88
      # for 0.67 -> the PF ran 1-2 m ahead at the loop entry). Reliable as before, but only the latest message is kept.
      odom_qos = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.RELIABLE)
      self.odom_sub = self.create_subscription(Odometry, self.odom_topic, self.odomCallback, odom_qos)

    # publish
    self.drive_pub = self.create_publisher(AckermannDriveStamped, self.drive_topic, 10)
    
    self.speed = 0.0
    self.steering_angle = 0.0
    self.stallInit()
    self.vescInit()

  # (12/16 23:20) section times of the running scan callback: every `self.cb_sec = ...` on the callback thread closes the section
  # before it (sec_acc, for the ctl log and the gap line) and notes the speed command at that point once the policy has run
  @property
  def cb_sec(self):
    return self.__dict__.get('_cb_sec', '-')

  @cb_sec.setter
  def cb_sec(self, v):
    d_ = self.__dict__
    acc_ = d_.get('sec_acc')
    if acc_ is not None and d_.get('cb_in') is not None and d_.get('cb_tid') == threading.get_ident():
      t_ = time.perf_counter()
      k_ = d_.get('_cb_sec', '-')
      acc_[k_] = acc_.get(k_, 0.0) + t_ - d_['sec_t0']
      d_['sec_t0'] = t_
      ck_, act_ = d_.get('ctl_ck'), d_.get('ctl_act')
      if ck_ is not None and act_ is not None:
        try:
          ck_.append((v, float(act_[1])))
        except Exception:                 # noqa: BLE001
          pass
    d_['_cb_sec'] = v

  CTL_SECS = (('start', 'start'), ('race', 'race'), ('preview', 'preview'), ('h2h step', 'h2h'), ('obs', 'obs'), ('policy', 'policy'),
              ('h2h clamp', 'clamp'), ('speed stages', 'speed'), ('publish', 'publish'))
  CTL_FIELDS = ('t,mono,pub_dt,idle,n_skip,scan_age_in,scan_age,odom_age,loc_age,pf_ms,cb_ms,cpu_ms,'
                + ','.join(n for _, n in CTL_SECS) + ',other,wheel,pol_v,node_v,sent,cap_src,drops,bg,sec'
                + ',pf_age,pf_valid,pf_sxy,pf_syaw,pf_expl,pf_why,gg_u,gg_ceil,gg_lim,gg_out,gg_why,gg_gap')

  def ctlCapSource(self):
    '''which stage cut the policy's speed most: (name, 'name-drop ...') in policy speed units; zero_why names a zeroing stage'''
    ck_ = self.__dict__.get('ctl_ck')
    if not ck_:
      return ('-' if self.cb_sec != 'race' else 'race hold'), ''
    names = {'h2h clamp': 'cap', 'speed stages': 'h2h', 'publish': 'stages'}   # entering X closes the stage before it
    drops, prev = [], ck_[0][1]
    zp_ = self.__dict__.get('zero_pol_v')
    for sec_, v_ in ck_[1:]:
      if sec_ == 'publish' and zp_ is not None and 'speed stages' in (q[0] for q in ck_):
        drops.append(('pulse', prev - float(zp_)))       # 'speed stages' .. zero_pol_v: the pulse cap
        prev = float(zp_)
      if sec_ in names:
        drops.append((names[sec_], prev - v_))
        prev = v_
    zw_ = list(self.__dict__.get('zero_why') or [])
    drops = [(('zero:' + zw_[0].split(' ')[0].split(':')[0]) if (n_ == 'stages' and zw_) else n_, d_) for n_, d_ in drops]
    big = max(drops, key=lambda q: q[1]) if drops else None
    src = big[0] if big is not None and big[1] > 0.03 else 'none'
    return src, ' '.join(f'{n_}{-d_:+.2f}' for n_, d_ in drops if abs(d_) > 0.03)

  def ctlLog(self, m, prev_t, now_m):
    '''(12/16 23:20) one row per /drive message (logs/ctl_*.csv) and a log line for a gap > ctl_gap_warn while moving: where the
    time went (idle between callbacks / waiting for the GIL / which section), scan / odom / pose age, policy request vs sent, cap'''
    d_ = self.__dict__
    on_cb = d_.get('cb_in') is not None and d_.get('cb_tid') == threading.get_ident()
    pdt_ = (now_m - prev_t) if prev_t is not None else float('nan')
    st_ = d_.get('scan_now_t')
    scan_age = (time.time() - st_) if st_ is not None else float('nan')
    ot_ = d_.get('odom_time')
    odom_age = (now_m - ot_) if ot_ is not None else float('nan')
    lt_ = d_.get('loc_res_t')
    loc_age = (now_m - lt_) if lt_ is not None else float('nan')
    pf_ms = float(d_.get('loc_res_ms', float('nan')))
    secs, cb_ms, cpu_ms, other = {}, float('nan'), float('nan'), float('nan')
    if on_cb:
      acc_ = dict(d_.get('sec_acc') or {})
      t_ = time.perf_counter()
      acc_[self.cb_sec] = acc_.get(self.cb_sec, 0.0) + t_ - d_.get('sec_t0', t_)
      cb_ms = (now_m - d_['cb_in']) * 1e3
      cpu_ms = (time.thread_time() - d_.get('cb_cpu0', time.thread_time())) * 1e3
      known = {k for k, _ in self.CTL_SECS}
      secs = {n: acc_.get(k, 0.0) * 1e3 for k, n in self.CTL_SECS}
      other = sum(v for k, v in acc_.items() if k not in known) * 1e3
    idle = float(d_.get('cb_idle', float('nan'))) * 1e3
    n_skip = int(self.scan_in_n - d_.get('scan_in_at_pub', self.scan_in_n)) - 1 if on_cb else -1
    wheel = abs(float(self.odom_speed or 0.0))
    req_ = d_.get('ctl_req')
    pol_v = float(self.policy_to_car_speed(req_)) if (on_cb and req_ is not None and d_.get('ctl_ck')) else float('nan')
    node_v = float(d_.get('ctl_node_v', float('nan'))) if on_cb else float('nan')
    sent = float(getattr(getattr(m, 'drive', None), 'speed', float('nan')))
    src, drops = self.ctlCapSource() if on_cb else ('thread:' + threading.current_thread().name, '')
    bg = ''
    rc_ = d_.get('race')
    if rc_ is not None and getattr(rc_, 'thread', None) is not None and rc_.thread.is_alive():
      bg += 'R'                           # a race-mode global search is running
    th_ = d_.get('start_thread')
    if th_ is not None and th_.is_alive():
      bg += 'S'                           # a start search (click / first pose) is running
    lg_ = d_.get('ctl_f')
    if lg_ is None:
      lg_ = False
      p_ = str(self.get_parameter('ctl_log').value or '').strip()
      h_ = str(self.get_parameter('h2h_log').value or '').strip().lower()
      if p_.lower() != 'none' and (p_ or h_ != 'none'):
        p_ = p_ or os.path.join('logs', time.strftime('ctl_%m%d_%H%M%S.csv'))
        try:
          if os.path.dirname(p_):
            os.makedirs(os.path.dirname(p_), exist_ok=True)
          lg_ = AsyncLog(p_)                # (12/17 ready) the disk write is off the callback
          lg_.write(self.CTL_FIELDS + '\n')
          import atexit
          atexit.register(lg_.close)
          self.get_logger().info(f'[timing] per-message timing log -> {p_}')
        except Exception as e:            # noqa: BLE001
          lg_ = False
          self.get_logger().error(f'[timing] ctl log off: {e!r}')
      self.ctl_f = lg_
    f_ = lambda x, n=1: '' if x is None or x != x else f'{x:.{n}f}'
    ld_ = d_.get('loc_diag') if on_cb else None    # (12/17) PF result used for this scan: age, raw valid, spread, explained, why invalid
    if ld_ is not None and (st_ is None or abs(ld_[6] - st_) > 1e-4):
      ld_ = None
    gr_ = d_.get('gg_row') if on_cb else None      # (12/17) grip guard row of this callback
    if gr_ is not None and (st_ is None or abs(gr_[0] - st_) > 1e-4):
      gr_ = None
    if on_cb:
      try:
        self.readyTick(pdt_)              # (12/17) [ready] line while held before the first release
      except Exception as e:              # noqa: BLE001
        self.get_logger().error(f'[ready] {e!r}', throttle_duration_sec=10.0)
    if lg_:
      lg_.write(f"{f_(st_, 4)},{now_m:.4f},{f_(pdt_ * 1e3)},{f_(idle)},{n_skip},{f_(d_.get('scan_age_in', float('nan')) * 1e3)},"
                f"{f_(scan_age * 1e3)},{f_(odom_age * 1e3)},{f_(loc_age * 1e3)},{f_(pf_ms)},{f_(cb_ms)},{f_(cpu_ms)},"
                + ','.join(f_(secs.get(n)) for _, n in self.CTL_SECS)
                + f",{f_(other)},{wheel:.3f},{f_(pol_v, 3)},{f_(node_v, 3)},{f_(sent, 3)},{src},{drops},{bg},{self.cb_sec}"
                + (f",{f_(ld_[0] * 1e3)},{ld_[1]},{f_(ld_[2], 3)},{f_(ld_[3], 3)},{f_(ld_[4], 3)},{ld_[5]}" if ld_ else ',,,,,,')
                + (f",{f_(gr_[1], 3)},{f_(gr_[2], 2)},{f_(gr_[3], 3)},{f_(gr_[4], 3)},{gr_[5]},{f_(gr_[6], 3)}" if gr_ else ',,,,,,')
                + '\n')
      self.ctl_n = d_.get('ctl_n', 0) + 1
      if self.ctl_n % 40 == 0:
        lg_.flush()                       # ~1 s of rows: a killed node loses at most that
    gw_ = float(self.get_parameter('ctl_gap_warn').value or 0.0)
    if gw_ > 0 and pdt_ == pdt_ and pdt_ > gw_ and wheel > 0.3:
      self.ctl_gap_n = d_.get('ctl_gap_n', 0) + 1
      sec_s = ' '.join(f'{n} {v:.0f}' for n, v in secs.items() if v >= 1.0) or '-'
      self.get_logger().warn(
        f'[timing] /drive {pdt_ * 1e3:.0f} ms after the previous one at {wheel:.1f} m/s (#{self.ctl_gap_n}): '
        f'{n_skip} scan(s) without a command since, idle before this callback {f_(idle, 0)} ms, scan {f_(d_.get("scan_age_in", float("nan")) * 1e3, 0)} '
        f'ms old at its start; this callback {f_(cb_ms, 0)} ms (CPU {f_(cpu_ms, 0)}, waiting {f_(cb_ms - cpu_ms, 0)}): {sec_s} | PF step '
        f'{f_(pf_ms, 0)} ms, pose {f_(loc_age * 1e3, 0)} ms old, odom {f_(odom_age * 1e3, 0)} ms | cap {src} {drops} | background '
        f'{bg or "-"}', throttle_duration_sec=0.5)

  def stallInit(self):
    '''(12/16 19:10) node stalls: /drive stopped for 1.5-3 s while the scans kept coming in 11 of today's runs (1404 x3, 1422 x2,
    1449 x2, 1626, 1631 x2, 1648, 1746 at 5 m/s -> the watchdog braked; the odom backlog after them moved the PF 1-2 m ahead).
    The cause is not in the logs: a watcher thread names it on the car. (a) the scan callback busy > 0.4 s: its section and
    the main thread's stack + every other thread's top line; (b) the watcher itself woke late (> 0.3 s: the whole process was
    frozen: a C call holding the GIL, a garbage collection, no CPU); (c) garbage collections > 50 ms. gc.freeze(): everything
    built at the start (torch, the model, maps) is left out of the collections from now on (a full collection walks it all)'''
    import gc
    self.cb_in, self.cb_sec, self.cb_tid, self.gc_slow, self.gc_t0 = None, '-', None, None, None
    # (12/16 21:00, run 2002 t 124: a 0.22 s /drive gap tripped the watchdog; nothing was printed) (d) /drive silent > 0.3 s
    # while the car was being driven: what the scan callback did meanwhile (scans entered / ended without a command, section)
    self.drive_pub_t, self.scan_in_n, self.scan_out_n, self.cb_ret = None, 0, 0, '-'
    try:
      pub_ = self.drive_pub.publish

      def pub_t(m, _p=pub_):
        prev_ = self.drive_pub_t
        self.drive_pub_t = time.monotonic()
        self.drive_pub_v = float(getattr(getattr(m, 'drive', None), 'speed', 0.0) or 0.0)
        r_ = _p(m)
        try:
          if getattr(self, 'rel_info', None) is not None:
            self.releasePubHook(self.drive_pub_v, self.drive_pub_t)     # (12/17) [launch] first command after the release
        except Exception as e:            # noqa: BLE001
          self.get_logger().error(f'[launch] {e!r}', throttle_duration_sec=10.0)
        try:
          self.ctlLog(m, prev_, self.drive_pub_t)     # (12/16 23:20) per-message timing row + the gap line (after sending)
        except Exception as e:            # noqa: BLE001 (never block a command)
          self.get_logger().error(f'[timing] ctl log: {e!r}', throttle_duration_sec=10.0)
        return r_
      self.drive_pub.publish = pub_t
    except Exception as e:                # noqa: BLE001 (a publisher without instance attributes: no /drive gap check)
      self.get_logger().warn(f'[timing] /drive gap check off: {e!r}')
    try:
      gc.collect()
      gc.freeze()
      n_fz = gc.get_freeze_count()
    except Exception:                     # noqa: BLE001 (Python < 3.7)
      n_fz = -1

    def gc_cb(phase, info):
      if phase == 'start':
        self.gc_t0 = time.perf_counter()
      elif self.gc_t0 is not None:
        d_ = time.perf_counter() - self.gc_t0
        if d_ > 0.05:
          self.gc_slow = (time.monotonic(), int(info.get('generation', -1)), d_)
    try:
      gc.callbacks.append(gc_cb)
    except Exception:                     # noqa: BLE001
      pass
    self.stall_thread = threading.Thread(target=self.stallWatch, daemon=True)
    self.stall_thread.start()
    self.get_logger().info(f'[timing] stall watcher on; {n_fz} objects frozen out of the garbage collection')

  def threadTops(self, skip=None):
    '''one line per thread: name + its innermost frames in our code (not threading.py / queue waits)'''
    import traceback
    names = {t.ident: t.name for t in threading.enumerate()}
    out = []
    for tid, fr in sys._current_frames().items():
      if tid == skip or tid == threading.get_ident():
        continue
      st = [f for f in traceback.extract_stack(fr) if 'threading.py' not in f.filename]
      if st:
        out.append(f"{names.get(tid, tid)}: " + ' < '.join(f'{os.path.basename(f.filename)}:{f.lineno} {f.name}' for f in st[-2:][::-1]))
    return ' | '.join(out)

  def stallWatch(self):
    '''see stallInit'''
    import traceback
    period, rep_in, gc_rep, rep_pub = 0.05, None, None, None
    t_exp = time.monotonic() + period
    while True:
      time.sleep(period)
      try:
        now = time.monotonic()
        late, t_exp = now - t_exp, now + period
        g_ = self.gc_slow
        if g_ is not None and g_ is not gc_rep:
          gc_rep = g_
          self.get_logger().warn(f'[timing] garbage collection gen {g_[1]} took {g_[2]:.2f} s')
        cin = self.cb_in
        if late > 0.25:
          self.get_logger().warn(f'[timing] whole node frozen {late:.2f} s (watcher could not run: GIL held by a C call, '
                                 f'GC or no CPU); scan callback in {self.cb_sec if cin is not None else "-"}; {self.threadTops()}')
        pt_ = self.drive_pub_t
        if (pt_ is not None and now - pt_ > 0.3 and rep_pub != pt_ and getattr(self, 'drive_pub_v', 0.0) > 0.3
                and not (self.teleop_time is not None and now - self.teleop_time < 1.0)):
          rep_pub = pt_
          n_in, n_out = self.scan_in_n - getattr(self, 'scan_in_at_pub', 0), self.scan_out_n - getattr(self, 'scan_out_at_pub', 0)
          self.get_logger().warn(f'[timing] no /drive for {now - pt_:.2f} s while driving: {n_in} scans entered the callback, '
                                 f'{n_out} ended, last ended in {self.cb_ret}; callback now '
                                 f'{"in " + self.cb_sec + f" for {now - cin:.2f} s" if cin is not None else "idle"} || {self.threadTops()}')
        if cin is not None and now - cin > 0.25 and rep_in != cin:
          rep_in = cin
          fr = sys._current_frames().get(self.cb_tid)
          st = traceback.extract_stack(fr)[-5:] if fr is not None else []
          where = ' < '.join(f'{os.path.basename(f.filename)}:{f.lineno} {f.name}' for f in st[::-1])
          self.get_logger().warn(f'[timing] scan callback busy {now - cin:.2f} s in section {self.cb_sec}: {where} || '
                                 f'{self.threadTops(skip=self.cb_tid)}')
      except Exception as e:              # noqa: BLE001 (never kill the node from this thread)
        self.get_logger().error(f'[timing] stall watcher: {e!r}', throttle_duration_sec=10.0)

  def loadPolicy(self, name, algo_idx):
    '''a second, LiDAR-only model (no preview input) with its own observation config, normalizer and history'''
    save_dir = os.path.join(sim_path, f'results/{name}/{algo_idx}/sim2real')
    backup_dir = os.path.join(sim_path, f'results/{name}/{algo_idx}/backup')
    with open(f'{backup_dir}/f1tenth.yaml', 'r') as f:
      args = EasyDict(YAML().load(f))
    obs_cfg = get_obs_config(args)
    if obs_cfg['preview']['enabled']:
      raise RuntimeError(f'fallback {name}/{algo_idx} uses the track preview: it must be a LiDAR-only model')
    rms = RunningMeanStd('agent_obs', args.obs_dim)
    rms.load(save_dir, required=True)
    actor = torch.load(f'{save_dir}/actor.pt').to(self.device)
    with torch.no_grad():
      actor(torch.zeros(args.obs_dim, dtype=torch.float32, device=self.device))
    g = float(args.get('steer_cmd_gain', 1.0))
    cmd_gain = (float(args.get('steer_cmd_gain_left', g)), float(args.get('steer_cmd_gain_right', g)))
    self.get_logger().info(f'[fallback] loaded {name}/{algo_idx} (obs_dim {args.obs_dim})')
    return EasyDict(args=args, obs_cfg=obs_cfg, history=ActionHistory(obs_cfg['history']['length']), rms=rms,
                    actor=actor, cmd_gain=cmd_gain, name=f'{name}/{algo_idx}')

  def teleopCallback(self, msg: AckermannDriveStamped):
    t_ = time.monotonic()
    g_ = float(self.get_parameter('release_grace').value)
    for r_ in (getattr(self, 'rel_t', None), getattr(self, 'rel_ack_t', None)):
      if getattr(self, 'fast_release', False) and r_ is not None and 0.0 <= t_ - r_ < g_:
        self.rel_stragglers = getattr(self, 'rel_stragglers', 0) + 1
        return                    # (12/17) sent before the `r`: not a new key press (the mux ignores it the same way)
    self.teleop_time = t_

  def teleopActive(self, now=None):
    '''the keyboard has the car: a /teleop message newer than TELEOP_HOLD and (12/17 fast release) no mux release ack after it'''
    tt_ = self.teleop_time
    if tt_ is None:
      return False
    now = time.monotonic() if now is None else now
    if now - tt_ >= TELEOP_HOLD:
      return False
    ra_ = getattr(self, 'rel_ack_t', None)
    return not (ra_ is not None and ra_ >= tt_)

  def releaseAcked(self):
    '''(12/17) the mux acknowledged a release after the last /teleop (fast release handover)'''
    tt_, ra_ = self.teleop_time, getattr(self, 'rel_ack_t', None)
    return tt_ is not None and ra_ is not None and ra_ >= tt_

  def handoverAt(self):
    '''(12/17) monotonic time from which this node's /drive reaches the car after the last keyboard hold: the mux release ack
    (fast release), else the last /teleop + the mux timeout. None = never held by the keyboard'''
    tt_ = self.teleop_time
    if tt_ is None:
      return None
    ra_ = getattr(self, 'rel_ack_t', None)
    if ra_ is not None and ra_ >= tt_:
      return ra_
    return tt_ + MUX_TELEOP_TIMEOUT

  # ------------------------------------------------------------------ (12/17) explicit teleop release (fast_release)
  def releaseInit(self):
    self.fast_release = bool(self.get_parameter('fast_release').value)
    self.rel_t, self.rel_ack_t, self.rel_seq, self.rel_stragglers = None, None, '', 0
    self.rel_info = None                # the last release: dict(t, seq, v, ack, first_cmd, wheels, fwd)
    self.rel_mux_pub = None
    if StdHeader is None:
      return
    q_ = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.RELIABLE)
    self.create_subscription(StdHeader, self.get_parameter('teleop_release_topic').value, self.teleopReleaseCallback, q_)
    if self.fast_release:
      self.rel_mux_pub = self.create_publisher(StdHeader, self.get_parameter('mux_release_topic').value, q_)
      self.create_subscription(StdHeader, self.get_parameter('mux_release_ack_topic').value, self.muxAckCallback, q_)
      self.get_logger().warn(f"[launch] FAST RELEASE: the keyboard's r ({self.get_parameter('teleop_release_topic').value}) is "
                             f"forwarded to the mux ({self.get_parameter('mux_release_topic').value}); this node drives from the "
                             f"mux ack, not {MUX_TELEOP_TIMEOUT:.2f} s after the last /teleop")

  def teleopReleaseCallback(self, msg):
    t_ = time.monotonic()
    seq_ = str(getattr(msg, 'frame_id', '') or '')
    held_ = self.teleop_time is not None and t_ - self.teleop_time < 1.0
    self.rel_t, self.rel_seq = t_, seq_
    v_ = float(self.odom_speed or 0.0)
    fwd_ = False
    if self.fast_release and self.rel_mux_pub is not None:
      try:
        h_ = StdHeader()
        h_.stamp = msg.stamp
        h_.frame_id = seq_
        self.rel_mux_pub.publish(h_)
        fwd_ = True
      except Exception as e:            # noqa: BLE001 (the mux then hands over after its timeout, as before)
        self.get_logger().error(f'[launch] release forward failed: {e!r}')
    self.rel_info = dict(t=t_, seq=seq_, v=v_, ack=None, first_cmd=None, wheels=None, fwd=fwd_, held=held_)
    L_ = self.launch
    self.get_logger().warn(f"[launch] release '{seq_}' (keyboard r): {'forwarded to the mux' if fwd_ else 'not forwarded (fast_release off)'}, "
                           f"last /teleop {(t_ - self.teleop_time) * 1e3 if self.teleop_time is not None else float('nan'):.0f} ms before, "
                           f"wheels {v_:.2f} m/s, launch {L_['state'] if L_ is not None else 'off'}")

  def muxAckCallback(self, msg):
    t_ = time.monotonic()
    self.rel_ack_t = t_
    ri_ = self.rel_info
    if ri_ is not None and ri_['ack'] is None:
      ri_['ack'] = t_
    self.get_logger().warn(f"[launch] mux handover (ack '{getattr(msg, 'frame_id', '')}') "
                           f"+{(t_ - ri_['t']) * 1e3 if ri_ is not None else float('nan'):.0f} ms after the release: this node drives now")

  def releasePubHook(self, v_cmd, t_pub):
    '''(12/17) every /drive message: the first positive command after a release (and after the handover) is logged'''
    ri_ = self.rel_info
    if ri_ is None or ri_['first_cmd'] is not None or v_cmd <= 0.0:
      return
    ho_ = self.handoverAt()
    if ho_ is None or t_pub < ho_ - 1e-3:
      return                        # still held by the keyboard (dropped by the mux)
    ri_['first_cmd'] = t_pub
    L_ = self.launch
    self.get_logger().warn(f"[launch] first command {v_cmd:.2f} m/s +{(t_pub - ri_['t']) * 1e3:.0f} ms after the release "
                           f"({'mux ack' if ri_['ack'] is not None else 'mux timeout ' + format(MUX_TELEOP_TIMEOUT, '.2f') + ' s'}"
                           f"{', ack +%.0f ms' % ((ri_['ack'] - ri_['t']) * 1e3) if ri_['ack'] is not None else ''}), launch "
                           f"{L_['state'] if L_ is not None else 'off'}")

  def releaseWheelHook(self):
    '''(12/17) every scan: first wheel motion (odom > 0.1 m/s) after a release'''
    ri_ = self.rel_info
    if ri_ is None or ri_['wheels'] is not None or abs(float(self.odom_speed or 0.0)) < 0.1:
      return
    t_ = time.monotonic()
    ri_['wheels'] = t_
    if t_ - ri_['t'] < 5.0:
      self.get_logger().warn(f"[launch] wheels moving +{(t_ - ri_['t']) * 1e3:.0f} ms after the release '{ri_['seq']}' (first command "
                             f"+{(ri_['first_cmd'] - ri_['t']) * 1e3 if ri_['first_cmd'] is not None else float('nan'):.0f} ms, "
                             f"stragglers ignored {self.rel_stragglers})")

  def odomCallback(self, odom_msg: Odometry):
    if not np.isfinite(odom_msg.twist.twist.linear.x):   # (12/17 r191) a NaN speed must not reach the shaper / fitOdom (NaN forever)
      self.odom_bad = getattr(self, 'odom_bad', 0) + 1
      return
    self.odom_speed = odom_msg.twist.twist.linear.x
    self.odom_time = time.monotonic()
    try:
      so_ = odom_msg.header.stamp
      self.odom_stamp = float(so_) if isinstance(so_, (int, float)) else so_.sec + 1e-9 * so_.nanosec
    except Exception:                     # noqa: BLE001 (a message without a header stamp: no age check)
      self.odom_stamp = None
    if getattr(self, 'slip', None) is not None:
      try:                                # (12/17 r195 3) raw wheel spikes (header stamps; without one the receive time)
        self.slip.odom(self.odom_stamp if self.odom_stamp else self.odom_time, float(self.odom_speed), self.odom_time)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[slip] odom failed: {e!r}', throttle_duration_sec=5.0)
    if self.carpv is not None:
      q = odom_msg.pose.pose.orientation
      pose = (odom_msg.pose.pose.position.x, odom_msg.pose.pose.position.y,
              float(np.arctan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))))
      if np.all(np.isfinite(pose)):          # a broken message must not reach the localization
        if self.odom_yaw_fit is not None:
          pose = self.fitOdom(pose, float(self.odom_speed or 0.0))
        self.odom_pose = pose

  def fitOdom(self, raw, v):
    '''odometry with its heading changes scaled (odom_yaw_fit); displacements are turned with the corrected heading'''
    if self.odom_raw is None:
      self.odom_raw, self.odom_fit = raw, raw
      return raw
    r0, f0 = self.odom_raw, self.odom_fit
    c, s_ = np.cos(r0[2]), np.sin(r0[2])
    dx, dy = raw[0] - r0[0], raw[1] - r0[1]
    lx, ly = c * dx + s_ * dy, -s_ * dx + c * dy
    dth = (raw[2] - r0[2] + np.pi) % (2 * np.pi) - np.pi
    k = self.odom_yaw_fit[0] / (1.0 + self.odom_yaw_fit[1] * v * v)
    a = f0[2] - 0.5 * dth * (1.0 - k)                # the arc's chord: raw dx, dy are already turned by half of dth
    ca, sa = np.cos(a), np.sin(a)
    self.odom_raw = raw
    self.odom_fit = (f0[0] + ca * lx - sa * ly, f0[1] + sa * lx + ca * ly, (f0[2] + k * dth + np.pi) % (2 * np.pi) - np.pi)
    return tuple(float(q) for q in self.odom_fit)

  def scanCallback(self, scan_msg: LaserScan):
    '''(12/16 19:10) the scan callback with its busy time for the stall watcher (stallInit)'''
    t_in = time.monotonic()
    self.cb_idle = t_in - self.cb_end if getattr(self, 'cb_end', None) is not None else float('nan')
    try:                                  # (12/16 23:20) ctl log: scan age at the start, section times, CPU of this callback
      st_i = scan_msg.header.stamp
      self.scan_age_in = time.time() - (float(st_i) if isinstance(st_i, (int, float)) else st_i.sec + 1e-9 * st_i.nanosec)
    except Exception:                     # noqa: BLE001
      self.scan_age_in = float('nan')
    self.sec_acc, self.sec_t0, self.cb_cpu0, self.ctl_ck, self.ctl_act = {}, time.perf_counter(), time.thread_time(), None, None
    self.gg_row = None                    # (12/17 grip guard) this callback's guard row for the ctl log
    self.slip_row = None                  # (12/17 r195 3) this callback's slip-shaping step (mode 2: RMA history)
    self.cb_tid, self.cb_sec, self.cb_in = threading.get_ident(), 'start', t_in
    self.scan_in_n = getattr(self, 'scan_in_n', 0) + 1
    if getattr(self, 'drive_pub_t', None) is not None and self.drive_pub_t >= getattr(self, 'cb_pub_mark', -1.0):
      self.cb_pub_mark = self.drive_pub_t + 1e-9        # counters from the last /drive on (stall watcher, (d))
      self.scan_in_at_pub, self.scan_out_at_pub = self.scan_in_n - 1, getattr(self, 'scan_out_n', 0)
    try:
      # (12/17 Codex r191 5) a malformed scan (fewer than 1080 beams, non-finite layout) never reaches the policy / race mode /
      # H2H: hold (speed 0 through the VESC shaper's ramp) and wait for the next good scan
      n_r = len(scan_msg.ranges)
      if n_r < 1080 or not (np.isfinite(scan_msg.angle_min) and np.isfinite(scan_msg.angle_increment)):
        self.scanFailSafe(f'malformed scan ({n_r} beams)')
      else:
        self.scanCallbackImpl(scan_msg)
        self.scan_fail_n = 0
    except Exception as e:                # noqa: BLE001 (12/17 r191 5: never kill the node; hold and recover)
      # a /drive already sent in this callback (the failure came after it, e.g. in a log): no extra 0 (no stop pulses)
      sent_ = getattr(self, 'drive_pub_t', None) is not None and self.drive_pub_t >= t_in
      self.scanFailSafe(f'scan callback failed: {e!r}', exc=e, publish=not sent_)
    finally:
      self.cb_in = None
      self.cb_end = time.monotonic()
      self.scan_out_n = getattr(self, 'scan_out_n', 0) + 1
      self.cb_ret = self.cb_sec
      d_cb = time.monotonic() - t_in
      if d_cb > 0.3:
        self.get_logger().warn(f'[timing] scan callback took {d_cb:.2f} s (last section {self.cb_sec})')

  def scanFailSafe(self, why, exc=None, publish=True):
    '''(12/17 Codex r191 5) one failed / rejected scan: speed request 0 (the VESC shaper ramps it: no deep brake step, no
    propulsion held), steering kept while moving (no swerve), straight when slow. After 3 failures in a row the policy
    histories are reset (a non-finite action / history must not repeat forever). The next good scan drives normally.'''
    self.scan_fail_n = getattr(self, 'scan_fail_n', 0) + 1
    self.scan_fail_tot = getattr(self, 'scan_fail_tot', 0) + 1
    try:
      import traceback
      tb_ = (' | ' + traceback.format_exc(limit=3).replace('\n', ' / ')) if exc is not None else ''
      self.get_logger().error(f'[failsafe] {why} -> speed 0 (n {self.scan_fail_n} in a row, {self.scan_fail_tot} total){tb_}',
                              throttle_duration_sec=1.0)
      if self.scan_fail_n >= 3 and self.scan_fail_n % 3 == 0:
        self.resetHistories()
      if not publish:
        return
      m = AckermannDriveStamped()
      m.header.stamp = self.get_clock().now().to_msg()
      vw_ = abs(float(self.odom_speed or 0.0)) if self.odom_speed is not None and np.isfinite(self.odom_speed) else 0.0
      st_ = float(getattr(self, 'vs_last_steer', 0.0) or 0.0)
      m.drive.steering_angle = st_ if (vw_ > 1.0 and np.isfinite(st_)) else 0.0
      m.drive.speed = 0.0
      self.drive_pub.publish(m)
    except Exception as e2:               # noqa: BLE001
      self.get_logger().error(f'[failsafe] hold publish failed: {e2!r}', throttle_duration_sec=2.0)

  def scanCallbackImpl(self, scan_msg: LaserScan):
    now_cb = time.monotonic()                     # (12/16 P20) 1746 115.5 s: no /drive for 1.9 s while the scans kept coming
    gap_cb, self.cb_last = now_cb - (getattr(self, 'cb_last', None) or now_cb), now_cb
    if gap_cb > 0.3:
      self.get_logger().warn(f'[timing] no scan processed for {gap_cb:.2f} s (node stalled; the watchdog stops the car)')
    st_n = scan_msg.header.stamp
    self.scan_now_t = float(st_n) if isinstance(st_n, (int, float)) else st_n.sec + 1e-9 * st_n.nanosec
    os_ = getattr(self, 'odom_stamp', None)
    if os_ is not None:
      st_c = scan_msg.header.stamp
      age_o = (float(st_c) if isinstance(st_c, (int, float)) else st_c.sec + 1e-9 * st_c.nanosec) - os_
      if abs(age_o) > 0.1:
        self.get_logger().warn(f'[timing] scan - odom stamp {age_o:+.2f} s', throttle_duration_sec=2.0)
    if self.self_mask:                            # (12/15) ignore our own detection box (see the parameter)
      r_ = np.asarray(scan_msg.ranges, np.float32).copy()
      ang_ = scan_msg.angle_min + np.arange(len(r_)) * scan_msg.angle_increment
      for lo_, hi_, rm_ in self.self_mask:
        m_ = (ang_ >= lo_) & (ang_ <= hi_) & (r_ < rm_)
        if m_.any():
          r_[m_] = scan_msg.range_max
          self.self_mask_hits += int(m_.sum())
      scan_msg.ranges = r_.tolist()
    # the model needs the current speed; without a fresh reading, don't drive
    if self.use_speed and (self.odom_time is None or time.monotonic() - self.odom_time > ODOM_TIMEOUT):
      self.get_logger().warn(f'no /{self.odom_topic} in the last {ODOM_TIMEOUT}s, not publishing drive. '
                             'is vesc_to_odom_node running?', throttle_duration_sec=1.0)
      self.resetHistories()
      return

    if not self.scan_checked:
      # the observation bins assume the UST-10LX layout: 1081 beams from -135 deg in 0.25 deg steps
      if (abs(scan_msg.angle_min + 0.75 * np.pi) > 0.01 or abs(scan_msg.angle_increment - np.radians(0.25)) > 1e-4
              or len(scan_msg.ranges) < 1080):
        self.get_logger().error(f'[scan] unexpected layout: angle_min {scan_msg.angle_min:.4f}, increment '
                                f'{scan_msg.angle_increment:.6f}, {len(scan_msg.ranges)} beams (expected -2.3562, 0.004363, 1081)')
      self.scan_checked = True
    teleop_active = self.teleopActive()
    if teleop_active:
      self.resetHistories()
    if getattr(self, 'rel_info', None) is not None:
      try:
        self.releaseWheelHook()
      except Exception as e:      # noqa: BLE001
        self.get_logger().error(f'[launch] {e!r}', throttle_duration_sec=5.0)
    self.cb_sec = 'race'
    if getattr(self, 'race', None) is not None and self.raceStep(scan_msg, teleop_active):
      return                      # (12/16) race mode HOLD: a zero command was published, the car waits for its pose
    if self.ramp is not None:
      now = time.monotonic()
      if self.ramp['last'] is not None and not teleop_active and (self.odom_speed or 0.0) > 0.3:
        self.ramp['t'] += min(now - self.ramp['last'], 0.2)
      self.ramp['last'] = now
      if self.ramp['laps'] > 0:
        steps = self.lap_count // self.ramp['laps']
        why = f"after lap {self.lap_count}"
      else:
        steps = int(self.ramp['t'] // self.ramp['every'])
        why = f"after {self.ramp['t']:.0f} s of driving"
      cap = min(self.ramp['max'], self.ramp['start'] + self.ramp['step'] * steps)
      if cap != self.speed_limit:
        self.speed_limit = cap
        self.get_logger().warn(f"[ramp] speed limit {cap:.1f} m/s ({why})")

    # make obs
    raw_scan = np.array(scan_msg.ranges[:1080])
    preview = None
    if self.carpv is not None:
      rs_t = float(self.get_parameter('relocate_search').value or 0.0)
      if getattr(self, 'race', None) is not None:
        rs_t = 0.0                # race mode relocalizes globally while held (raceStep)
      if rs_t > 0 and (self.carpv.started or getattr(self, 'reloc_active', False)) and self.lost_since is not None \
         and getattr(self, 'last_valid_pose', None) is not None and int(getattr(self, 'reloc_k', 0)) < 12 \
         and time.monotonic() - self.lost_since > rs_t and (self.odom_speed or 0.0) < 0.15 \
         and time.monotonic() - getattr(self, 'reloc_t', -1e9) > 1.5:
        # (12/16 race situations) lost while STANDING (carried and put back after a crash, odometry unchanged): search again near
        # the last valid pose like a click, heading = the course direction there + an offset that cycles (0, +-0.6 rad); the node
        # does not drive until the pose is found (no drive -> the watchdog holds the car)
        try:
          xy = np.asarray(self.carpv.tp.xy, float); lp = self.last_valid_pose
          i = int(np.argmin((xy[:, 0] - lp[0]) ** 2 + (xy[:, 1] - lp[1]) ** 2)); j = (i + 1) % len(xy)
          hl = float(np.arctan2(xy[j, 1] - xy[i, 1], xy[j, 0] - xy[i, 0]))
          offs = [float(q) for q in str(self.get_parameter('relocate_yaws').value).split(',')]
          k = int(getattr(self, 'reloc_k', 0)); self.reloc_k = k + 1
          self.pose_hint = (float(lp[0]), float(lp[1]), float(np.arctan2(np.sin(hl + offs[k % len(offs)]), np.cos(hl + offs[k % len(offs)]))))
          self.pose_hint_odom = self.odom_pose
          self.start_gen = getattr(self, 'start_gen', 0) + 1
          self.carpv.started = False
          self.start_try = -1e9
          self.reloc_t = time.monotonic()
          self.reloc_active = True
          self.get_logger().warn(f'[preview] lost while standing: searching again near the last valid pose (try {k + 1})',
                                 throttle_duration_sec=1.0)
        except Exception as e:      # noqa: BLE001
          self.get_logger().error(f'[preview] relocate search failed: {e!r}', throttle_duration_sec=2.0)
      self.cb_sec = 'preview'
      preview = self.trackPreview(scan_msg)
      if preview is None and self.fb is None:
        self.resetHistories()
        return                    # no start pose yet and no LiDAR-only fallback: don't drive
    # localization lost too long and a LiDAR-only fallback is loaded: it drives (the localization keeps searching)
    lost_for = (time.monotonic() - self.lost_since) if (self.carpv is not None and self.lost_since is not None) else 0.0
    not_started = self.carpv is not None and not self.carpv.started
    fb_now = self.fb is not None and (lost_for > self.lost_switch or not_started or preview is None)
    if fb_now != self.fb_on:
      self.fb_on = fb_now
      if fb_now:
        why = 'not localized yet' if (not_started or preview is None) else f'localization lost {lost_for:.1f} s'
        self.get_logger().warn(f'[fallback] {why}: {self.fb.name} drives (LiDAR only, '
                               f'cap {self.fb_cap:.1f} m/s); still searching the pose')
      else:
        self.get_logger().info(f'[fallback] localization valid again: {self.prim.name} drives')
    pol = self.fb if fb_now else self.prim
    cap = self.speed_limit
    if fb_now:
      cap = min(cap, self.fb_cap) if cap > 0 else self.fb_cap
      speed = self.odom_speed if self.odom_speed is not None else 0.0
      obs = make_observation(raw_scan, speed, pol.obs_cfg, pol.history, cap if cap > 0 else None, None)
    else:
      self.cb_sec = 'obs'
      pol_scan = raw_scan
      if self.mask_side_on or self.mask_trail > 0:
        try:
          pol_scan = self.maskSide(raw_scan, scan_msg)
        except Exception as e:      # noqa: BLE001 (the raw scan then)
          pol_scan = raw_scan
          self.get_logger().error(f'[mask] {e!r}', throttle_duration_sec=5.0)
      obs = self.getObs(pol_scan, self.odom_speed, preview)

    # model inference
    self.cb_sec = 'policy'
    with torch.no_grad():
      state_tensor = torch.tensor(pol.rms.normalize(obs), dtype=torch.float32, device=self.device)
      action = pol.actor(state_tensor).loc.cpu().numpy()
      if self.enc_actor is not None and not fb_now:       # (12/12) switching (see h2h_encounter)
        a_e = self.enc_actor(state_tensor).loc.cpu().numpy()
        if self.encounterActive():
          self.actor.override_last(a_e)
          action = a_e.copy()
          self.enc_steps += 1
        else:
          self.enc_actor.override_last(action)
    hold_v0, hold_gate0, self.hold_pp_w = float(action[1]), getattr(self, 'start_hold_hits', 0), 0.0   # (B1 rma_hold_freeze)
    
    self.pc_steer_on = False
    if getattr(self, 'pc_win', None) and not fb_now and lost_for <= 0.0 and self.pc_pose is not None \
       and time.monotonic() - self.pc_t < 0.1 and self.carpv is not None and self.carpv.hint is not None and self.odom_speed is not None:
      hh = getattr(self, 'h2h', None)
      busy_ = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      if busy_ and bool(self.get_parameter('passage_h2h').value) and (hh.res or {}).get('mode') != 'OT':
        # (12/16 hairpin rule, passage_h2h) TRAIL / a cap: the controller keeps steering and its speed profile; h2hClamp below then
        # caps that speed (RSS cap, STOP hysteresis, ramp, trailing ceiling) exactly as it caps the policy's -> no hand-over at full
        # lock. Only an overtake (OT: the H2H path in the preview) still goes back to the policy
        busy_ = False
      tp = self.carpv.tp
      s_now = int(self.carpv.hint) * tp.ds
      pre_ = float(self.get_parameter('passage_pre').value)
      win = [w_ for w_ in self.pc_win if w_[0] - pre_ <= s_now <= w_[1]]
      if win and not busy_:
        try:                                             # (12/16) passage controller: speed from s0 - pre, steering from s0
          a_pol = (float(action[0]), float(action[1]))   # (12/16 hairpin) the policy's own action, for the hand-back blend
          ey_c = kl_c = None                             # (12/16 hairpin) this step's lateral error / line curvature (passage_eyhold)
          gq = [float(q) for q in str(self.get_parameter('passage_gains').value).split(',')]
          ke, kpsi, tdel = gq[:3]
          kd = gq[3] if len(gq) > 3 else 0.0             # yaw-rate damping [s] (optional 4th gain)
          v = float(self.odom_speed); x, y, yaw = self.pc_pose; Lwb = 0.33
          h0 = int(self.carpv.hint)
          tq = self.pc_tp if getattr(self, 'pc_tp', None) is not None else tp   # (12/16 hairpin rule) the tracked line (passage_line) or the course line
          if tq is tp:
            q0 = h0
          else:                                         # index on the tracked line nearest the car (lines equal outside the window)
            iq_ = (int(round(h0 * tp.ds / tq.ds)) + np.arange(-30, 31)) % tq.n
            q0 = int(iq_[np.argmin((tq.xy[iq_, 0] - x) ** 2 + (tq.xy[iq_, 1] - y) ** 2)])
          if s_now >= win[0][0] or v < float(self.get_parameter('passage_lowv').value):
            # (steering also in the braking zone while slow: a standing start just before the passage left the policy, which cannot
            # steer below ~2.5 m/s, off the line at the window start) delay compensation from the MEASURED yaw rate (kinematic tan(delta) prediction exploded at speed)
            r_ = float(np.clip(getattr(self, 'pc_r', 0.0), -7.0 / max(v, 0.5), 7.0 / max(v, 0.5)))
            x, y, yaw = x + v * np.cos(yaw) * tdel, y + v * np.sin(yaw) * tdel, yaw + r_ * tdel
            xy = np.asarray(tq.xy, float); n = len(xy)
            idx = (q0 + np.arange(-20, 40)) % n
            i = int(idx[np.argmin((xy[idx, 0] - x) ** 2 + (xy[idx, 1] - y) ** 2)])
            t_ = xy[(i + 1) % n] - xy[i]; hl = np.arctan2(t_[1], t_[0])
            ey = -np.sin(hl) * (x - xy[i, 0]) + np.cos(hl) * (y - xy[i, 1])
            epsi = (yaw - hl + np.pi) % (2 * np.pi) - np.pi
            j0, j1 = (i + 2) % n, (i + 5) % n
            h1 = np.arctan2(*(xy[(j0 + 1) % n] - xy[j0])[::-1]); h2 = np.arctan2(*(xy[(j1 + 1) % n] - xy[j1])[::-1])
            kl = ((h2 - h1 + np.pi) % (2 * np.pi) - np.pi) / max(np.linalg.norm(xy[j1] - xy[j0]), 1e-3)
            kff = kl
            fla_ = float(self.get_parameter('passage_ffla').value or 0.0)
            if fla_ > 0:                                   # (12/16 hairpin) feed-forward curvature v x ffla further ahead: the S
              j0 = (i + 2 + int(round(v * fla_ / tq.ds))) % n; j1 = (j0 + 3) % n     # reversals need the wheel turned ~0.3 s early
              h1 = np.arctan2(*(xy[(j0 + 1) % n] - xy[j0])[::-1]); h2 = np.arctan2(*(xy[(j1 + 1) % n] - xy[j1])[::-1])
              kff = ((h2 - h1 + np.pi) % (2 * np.pi) - np.pi) / max(np.linalg.norm(xy[j1] - xy[j0]), 1e-3)
            delta = np.arctan(Lwb * kff) - kpsi * epsi - np.arctan(ke * ey / (v + 0.5)) - kd * (r_ - v * kl)
            delta += float(self.get_parameter('passage_kus').value or 0.0) * v * v * kff    # (12/16 hairpin) understeer ff (0 = off)
            lk = str(self.get_parameter('passage_link').value or '')
            if lk:                                         # invert wheel = lock x (k + (1 - k) x^2) -> command x
              lock_l, lock_r, k_l, k_r = (float(q) for q in lk.split(','))
              lock_, k_ = (lock_l, k_l) if delta > 0 else (lock_r, k_r)
              rr_ = min(abs(delta) / lock_, 1.0); xq = rr_
              for _ in range(6):
                xq = float(np.clip(xq - (xq * (k_ + (1 - k_) * xq * xq) - rr_) / max(k_ + 3 * (1 - k_) * xq * xq, 1e-3), 0.0, 1.0))
              action[0] = float(np.sign(delta) * xq)
            else:
              action[0] = float(np.clip(delta / pol.args.max_steer, -1.0, 1.0))
            if isinstance(getattr(self, 'pc_dbg', None), dict):
              self.pc_dbg.update(ey=float(ey), epsi=float(epsi), delta=float(delta), engaged=1, kl=float(kl))
            self.pc_steer_on = True                       # (12/16 hairpin) the trailing Stanley below must not override this
            ey_c, kl_c = float(ey), float(kl)
          alat = float(self.get_parameter('passage_alat').value or 0.0)
          ab_ = float(self.get_parameter('passage_abrake').value or 3.5)
          vfree = bool(self.get_parameter('passage_vfree').value) and alat > 0
          vtab = str(self.get_parameter('passage_vtab').value or '').strip()
          ekey = ('pc', id(tq), alat, ab_, vfree, vtab, cap)
          env = self.sec_env.get(ekey)
          if env is None:
            w = max(int(round(12.0 / tq.ds)), 1); vv = np.asarray(tq.v, float).copy(); d = np.arange(w) * tq.ds
            if vfree:                                      # (12/16 hairpin) curvature limit only: no acceleration limit of the plan
              vv[:] = cap if cap > 0 else 8.0
            if alat > 0:                                   # curvature-limited speed profile along the line
              xy_ = np.asarray(tq.xy, float); hd = np.unwrap(np.arctan2(np.gradient(xy_[:, 1]), np.gradient(xy_[:, 0])))
              kv = np.abs(np.convolve(np.gradient(hd) / tq.ds, np.ones(5) / 5, 'same'))
              vv = np.minimum(vv, np.sqrt(alat / np.maximum(kv, 1e-3)))
            if vtab:                                       # (12/16 hairpin) hard-coded speed table in course-line s
              S_, V_ = np.array([[float(q) for q in p_.split(':')] for p_ in vtab.split(';') if p_.strip()]).T
              ic_ = (np.round(np.arange(tq.n) * tq.ds / tp.ds).astype(int)[:, None] + np.arange(-30, 31)[None, :]) % tp.n
              dc_ = ((tp.xy[ic_, 0] - tq.xy[:, None, 0]) ** 2 + (tp.xy[ic_, 1] - tq.xy[:, None, 1]) ** 2)
              sq_ = ic_[np.arange(tq.n), np.argmin(dc_, 1)] * tp.ds          # course-line s of every tracked-line point
              m_ = (sq_ >= S_.min()) & (sq_ <= S_.max())
              vv[m_] = np.minimum(vv[m_], np.interp(sq_[m_], S_, V_))
            env = np.sqrt(vv[(np.arange(tq.n)[:, None] + np.arange(w)[None, :]) % tq.n] ** 2 + 2.0 * ab_ * d[None, :]).min(1)
            self.sec_env[ekey] = env
            self.pc_vv = vv
          # speed: vscale x the plan's own braking envelope; before s0 the envelope of the WINDOW speeds (braking into it)
          vsc = win[0][2]
          # (12/16 hairpin) speed-loop lead: the envelope `passage_lead` seconds ahead (car / sim speed loop ~4 /s: braking at a
          # needs the command ~a / 4 below the speed; without the lead the car came 1-1.5 m/s too fast into the turn-in, v1 sim)
          ld_ = int(round(float(self.get_parameter('passage_lead').value or 0.0) * v / tq.ds))
          if s_now >= win[0][0]:
            e0_, eb_ = env[q0 % len(env)], env[(q0 + ld_) % len(env)]
            ea_ = env[(q0 + int(round(float(self.get_parameter('passage_lead_acc').value or 0.0) * v / tq.ds))) % len(env)]
            v_t = float(vsc * (eb_ if eb_ < e0_ else max(e0_, ea_)))    # braking: lead; exits: passage_lead_acc ahead (0 = none)
            eyh = float(self.get_parameter('passage_eyhold').value or 0.0)
            if eyh > 0 and ey_c is not None and abs(ey_c) > eyh and ey_c * kl_c < 0:
              v_t = min(v_t, v)                         # (12/16 hairpin) outside the line by > eyhold: no acceleration until back
            if not getattr(self, 'pc_aligned', True):
              v_t = min(v_t, float(self.get_parameter('passage_noalign_v').value))   # (r149 P0) unaligned pose: crawl
          else:                                         # braking zone: only the WINDOW points (scaled), at their distance
            d0 = win[0][0] - s_now
            kk = np.arange(max(int(round(float(self.get_parameter('passage_bz_m').value) / tq.ds)), 1))
            jj = (q0 + int(round(d0 / tq.ds)) + kk) % len(env)
            vbase = getattr(self, 'pc_vv', np.asarray(tq.v, float))
            v_t = float(np.min(np.sqrt((vsc * vbase[jj]) ** 2 + 2.0 * ab_ * np.maximum(d0 - ld_ * tq.ds + kk * tq.ds, 0.0))))
          if cap > 0:
            v_t = min(v_t, cap)
          if s_now >= win[0][0] or normalize_speed(v_t, pol.args.min_speed, pol.args.max_speed) < float(action[1]):
            action[1] = normalize_speed(v_t, pol.args.min_speed, pol.args.max_speed)
          self.pc_hits += 1
          bl_ = float(self.get_parameter('passage_blend').value or 0.0)
          if bl_ > 0 and s_now > win[0][1] - bl_:        # (12/16 hairpin) last passage_blend m: linear hand-back to the policy
            w_ = float(np.clip((win[0][1] - s_now) / bl_, 0.0, 1.0))
            action[0] = w_ * float(action[0]) + (1.0 - w_) * a_pol[0]
            action[1] = w_ * float(action[1]) + (1.0 - w_) * a_pol[1]
          if bool(self.get_parameter('passage_hist').value) and hasattr(pol.actor, 'override_last'):
            # (12/16 hairpin) the RMA adaptation history gets the action actually driven (as the encounter switching does) instead of
            # the policy's unused one (sim: no measurable effect on the policy's S after the hand-back, kept for consistency)
            pol.actor.override_last(np.clip(np.asarray(action[:2], dtype=np.float32), -1.0, 1.0))
          if isinstance(getattr(self, 'pc_dbg', None), dict):
            self.pc_dbg['v_t'] = float(v_t)
        except Exception as e:                           # noqa: BLE001
          self.get_logger().error(f'[passage] control failed: {e!r}', throttle_duration_sec=2.0)
    self.hsc_on = False
    if getattr(self, 'hsc', None) is not None:
      try:                                               # (12/17) hairpin + S controller (own block: hscStep)
        st_h = scan_msg.header.stamp
        self.hsc_on = self.hscStep(action, pol, cap, fb_now, teleop_active, lost_for,
                                   float(st_h) if isinstance(st_h, (int, float)) else st_h.sec + 1e-9 * st_h.nanosec)
      except Exception as e:                             # noqa: BLE001 (never stop driving: the policy's action stays)
        self.hsc_on = False
        self.hsc['latch'] = 'error'
        self.get_logger().error(f'[hsc] control failed: {e!r}', throttle_duration_sec=2.0)
    self.ptk_on = False
    if self.ptk is not None and self.odom_speed is not None:
      try:
        st_p = scan_msg.header.stamp
        self.ptk_on = self.ptkStep(float(st_p) if isinstance(st_p, (int, float)) else st_p.sec + 1e-9 * st_p.nanosec, action, pol, cap, fb_now,
                                   teleop_active)
      except Exception as e:                             # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[passage] tracker failed: {e!r}', throttle_duration_sec=2.0)
    tpb = float(self.get_parameter('h2h_trail_pp_below').value or 0.0)
    # (12/16 race situations) RESTART steering: for restart_pp_dist metres after the car stood still (a relocation / a stop behind a
    # car), below restart_pp_below m/s the same race-line Stanley tracker steers (the policy cannot steer at low speed; relocated
    # with a 45 deg heading error it drove into the wall at 0.9-1.1 m/s). 0 = off
    rpb = float(self.get_parameter('restart_pp_below').value or 0.0)
    restart_ok = False
    if rpb > 0 and self.odom_speed is not None:
      if float(self.odom_speed) < 0.2:
        self.rs_dist = 0.0
      else:
        self.rs_dist = float(getattr(self, 'rs_dist', 1e9)) + float(self.odom_speed) * 0.025
      restart_ok = float(getattr(self, 'rs_dist', 1e9)) < float(self.get_parameter('restart_pp_dist').value) \
        and float(self.odom_speed) < rpb + 0.5
    rrp_ = str(self.get_parameter('race_restart_pp').value or '')
    rr_w = None                            # (P54) hand-back over the last metre
    if rrp_ and self.odom_speed is not None and getattr(self, 'rr_dist', None) is not None:
      rq_ = rrp_.split(',')
      rv_, rm_p = float(rq_[0]), float(rq_[1])
      if self.rr_dist == 0.0 and len(rq_) > 2:     # 's0:s1': only for a restart inside this part of the lap (sim: loop 4 -> 0 of 6, S no gain)
        s_rr = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds) if self.carpv is not None and self.carpv.hint is not None else -1.0
        in_ = float(rq_[2].split(':')[0]) <= s_rr <= float(rq_[2].split(':')[1])
        self.get_logger().info(f"[race] restart at s {s_rr:.1f}: line-following steering {'ON' if in_ else 'off (outside ' + rq_[2] + ')'}")
        if not in_:
          self.rr_dist = None
    if rrp_ and self.odom_speed is not None and getattr(self, 'rr_dist', None) is not None:
      now_rr = time.monotonic()              # (r208 no. 6) the real step time: a fixed 25 ms made 5 m 6.7 m at 30 Hz
      dt_rr = min(max(now_rr - getattr(self, 'rr_t', now_rr), 0.0), 0.2) if self.rr_dist > 0.0 else 0.0
      self.rr_t = now_rr
      self.rr_dist += max(abs(float(self.odom_speed)) * dt_rr, 1e-6)
      if self.rr_dist >= rm_p:
        self.rr_dist = None                # done until the next automatic restart
      elif float(self.odom_speed) < rv_ + 0.5:
        rr_w = float(np.clip(rm_p - self.rr_dist, 0.0, 1.0)) if not restart_ok else None
        restart_ok, rpb = True, max(rpb, rv_)
        self.race_restart_pp_n = getattr(self, 'race_restart_pp_n', 0) + 1
    pp_pose_ = getattr(self, 'h2h_pose', None) if getattr(self, 'h2h_pose', None) is not None else getattr(self, 'pp_pose', None)
    away_ = self.leadAway()                # (12/17 h2h_away_keep) the policy steers and the target drives away from us: no take-over
    trail_ok = tpb > 0 and not away_ and self.h2h is not None and self.h2h.active and (self.h2h.res or {}).get('mode') == 'TRAIL' \
       and (self.h2h.res or {}).get('path') is None and self.odom_speed is not None and self.odom_speed < tpb + 0.5
    gv_ = float(self.get_parameter('h2h_trail_pp_guard').value or 0.0)
    if gv_ > 0 and not trail_ok and self.h2h is not None and self.h2h.active and self.odom_speed is not None \
       and (self.h2h.res or {}).get('path') is None and float(self.odom_speed) < gv_ + 0.5:
      md_g = (self.h2h.res or {}).get('mode')
      cb_g = (self.h2h.res or {}).get('cap_by') or {}
      try:
        near_g = 0.0 < float(cb_g.get('gap', 99.0)) <= 8.0
      except Exception:                    # noqa: BLE001
        near_g = False
      if ((md_g == 'TRAIL' or self.h2h.v_cap is not None) and near_g) or getattr(self, 'h2h_stopped', False):
        trail_ok, tpb = True, gv_          # (P48 h2h_trail_pp_guard) the line steering while H2H slows / stops us for a target
        self.pp_guard_n = getattr(self, 'pp_guard_n', 0) + 1
    sec_ok = False
    sec_s = str(self.get_parameter('h2h_trail_pp_sec').value or '')
    if sec_s and self.h2h is not None and self.h2h.active and self.carpv is not None and self.carpv.hint is not None \
       and self.odom_speed is not None:
      s_now = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
      in_sec = any(float(w.split(':')[0]) <= s_now <= float(w.split(':')[1]) for w in sec_s.split(',') if ':' in w)
      now_p = time.monotonic()
      if (self.h2h.res or {}).get('mode') == 'TRAIL' or self.h2h.v_cap is not None:
        if now_p - getattr(self, 'pps_trail_t', -1e9) > 0.3:
          self.pps_ep_t0 = now_p             # (P46 h2h_blip_release) start of this TRAIL / cap episode
        self.pps_trail_t = now_p
      if (self.h2h.res or {}).get('mode') == 'TRAIL' and (self.h2h.res or {}).get('path') is None \
         and not away_ and (not bool(self.get_parameter('h2h_latch_in_sec').value)
              or (in_sec and float(self.odom_speed) <= float(self.get_parameter('h2h_trail_pp_sec_v').value) + 0.5)):
        if not getattr(self, 'pps_latch', False):
          self.pps_latch_t = now_p             # (h2h_away_keep) the take-over from the policy
        self.pps_latch = True
      if not in_sec or float(self.odom_speed) > float(self.get_parameter('h2h_trail_pp_sec_v').value) + 0.5:
        if getattr(self, 'pps_latch', False) and bool(self.get_parameter('h2h_handback_fix').value):
          self.hbRampStart(now_p)            # (12/17 v17b, Codex r194 6.7) every return to the policy is ramped
        self.pps_latch = False
      prl_ = float(self.get_parameter('h2h_trail_pp_release').value or 0.0)
      hb_s = str(self.get_parameter('h2h_handback').value or '')
      self.hb_ok = True
      hb_fix = bool(self.get_parameter('h2h_handback_fix').value)
      if hb_s and hb_fix:
        # (12/17 v17b, Codex r194 6.7) n CONSECUTIVE valid samples AFTER TRAIL / the cap ended (prl_ s): no pose, a lost localization,
        # TRAIL or a cap again restart the count; no pose = not ok (was: ok)
        post_ = prl_ <= 0 or now_p - getattr(self, 'pps_trail_t', now_p) > prl_
        if pp_pose_ is None or lost_for > 0.0 or not post_:
          self.hb_n = 0
          self.hb_ok = False
      if hb_s and pp_pose_ is not None and (not hb_fix or (lost_for <= 0.0 and (prl_ <= 0 or now_p - getattr(self, 'pps_trail_t', now_p) > prl_))):
        try:                                 # (12/17) hand back to the policy only on the line and aligned with it
          hd_, hp_, hn_ = (float(q) for q in hb_s.split(','))
          tp_h = self.carpv.tp
          i_h = int(self.carpv.hint) % int(tp_h.n)
          hh_ = float(tp_h.heading[i_h])
          dx_h, dy_h = float(pp_pose_[0]) - float(tp_h.xy[i_h][0]), float(pp_pose_[1]) - float(tp_h.xy[i_h][1])
          ed_h = -np.sin(hh_) * dx_h + np.cos(hh_) * dy_h
          ep_h = (float(pp_pose_[2]) - hh_ + np.pi) % (2 * np.pi) - np.pi
          self.hb_n = getattr(self, 'hb_n', 0) + 1 if (abs(ed_h) < hd_ and abs(ep_h) < hp_) else 0
          self.hb_ok = self.hb_n >= hn_
        except Exception as e:               # noqa: BLE001
          self.get_logger().error(f'[h2h] hand-back check failed: {e!r}', throttle_duration_sec=5.0)
      bl_ = self.blipRelease(getattr(self, 'pps_ep_t0', None), getattr(self, 'pps_trail_t', None), now_p) \
        if getattr(self, 'pps_latch', False) else False
      self.away_ok_t = getattr(self, 'away_ok_t', -1e9)
      if not bl_ and (getattr(self, 'pps_latch', False) or getattr(self, 'tc_latch', False)) and self.awayRelease(now_p, pp_pose_, lost_for):
        self.away_ok_t = now_p               # (12/17 h2h_away_release) the leader is gone: back to the policy now
        self.away_n = getattr(self, 'away_n', 0) + 1
        bl_ = getattr(self, 'pps_latch', False)
      if bl_:                                # (P46) a ghost blip: Stanley handed back without the line / alignment gate
        self.pps_latch = False
        self.blip_rel_n = getattr(self, 'blip_rel_n', 0) + 1
        self.hbRampStart(now_p, blip=True)
      elif prl_ > 0 and getattr(self, 'pps_latch', False) and now_p - getattr(self, 'pps_trail_t', now_p) > prl_ and not self.hb_ok:
        self.hb_hold_n = getattr(self, 'hb_hold_n', 0) + 1
      elif prl_ > 0 and getattr(self, 'pps_latch', False) and now_p - getattr(self, 'pps_trail_t', now_p) > prl_:
        self.hbRampStart(now_p)
        # (12/16 21:20, sim dyn run 0 on the 21:15 merge: TRAIL stop in the hairpin, the opponent left, GB, but the latch kept the race-line
        # Stanley steering through the whole S at 1-3 m/s (sec_v 6.0) -> handed back to the policy at 3.2 m/s at s 16.4 -> wall) released
        # prl_ s after TRAIL and the H2H cap ended, like the curvature ceiling (h2h_trail_curv_release)
        self.pps_latch = False
        self.pps_release_n = getattr(self, 'pps_release_n', 0) + 1
      sec_ok = bool(getattr(self, 'pps_latch', False))
    side_pp_ = False
    if bool(self.get_parameter('h2h_side_pp').value) and self.h2h is not None and self.h2h.active and self.odom_speed is not None:
      sd_ = getattr(self.h2h, 'sd', None)
      side_pp_ = sd_ is not None and not sd_.get('rel') and float(sd_.get('gap', 9.0)) <= 0.5 \
        and float(self.odom_speed) < float(self.get_parameter('h2h_trail_pp_sec_v').value) + 0.5
      if side_pp_:
        self.side_pp_n = getattr(self, 'side_pp_n', 0) + 1
    if (trail_ok or restart_ok or sec_ok or side_pp_) and not self.ptk_on and not getattr(self, 'pc_steer_on', False) and not getattr(self, 'hsc_on', False) and not fb_now and lost_for <= 0.0 and pp_pose_ is not None \
       and self.carpv is not None and self.carpv.hint is not None and self.odom_speed is not None:
      if sec_ok or (side_pp_ and not trail_ok):
        tpb = float(self.get_parameter('h2h_trail_pp_sec_v').value)
      elif not trail_ok:
        tpb = rpb
      try:                                   # (12/16) race-line Stanley steering while trailing slowly / restarting
        ke, kpsi, tdel = (float(q) for q in str(self.get_parameter('h2h_trail_pp_gains').value).split(','))
        v = float(self.odom_speed)
        x, y, yaw = pp_pose_
        Lwb = 0.33
        dprev = float(getattr(self, 'prev_steer_rad', 0.0))
        # kinematic yaw prediction from the previous steering command below h2h_trail_yaw_v (validated: wall 0-2/10; the measured-yaw-rate
        # variant was WORSE below 2.5 m/s: pose-noise yaw rate) and the MEASURED yaw rate above it (the kinematic prediction oscillates at
        # speed, as found for the passage controller)
        if v >= float(self.get_parameter('h2h_trail_yaw_v').value):
          r_m = float(np.clip(getattr(self, 'h2h_r', 0.0), -7.0 / max(v, 0.5), 7.0 / max(v, 0.5)))
        else:
          r_m = v * np.tan(dprev) / Lwb
        x, y, yaw = x + v * np.cos(yaw) * tdel, y + v * np.sin(yaw) * tdel, yaw + r_m * tdel
        xy = np.asarray(self.carpv.tp.xy, float); n = len(xy); h0 = int(self.carpv.hint)
        idx = (h0 + np.arange(-20, 40)) % n
        i = int(idx[np.argmin((xy[idx, 0] - x) ** 2 + (xy[idx, 1] - y) ** 2)])
        t_ = xy[(i + 1) % n] - xy[i]; hl = np.arctan2(t_[1], t_[0])
        ey = -np.sin(hl) * (x - xy[i, 0]) + np.cos(hl) * (y - xy[i, 1])
        epsi = (yaw - hl + np.pi) % (2 * np.pi) - np.pi
        if bool(self.get_parameter('h2h_side_pp').value):
          # (r198 anti-flinch) the offset to hold: the car's d when the overlap began, back to 0 at 0.5 m/s after it
          now_o = time.monotonic()
          ofs_ = getattr(self, 'pp_ofs', None)
          if side_pp_:
            if ofs_ is None or getattr(self, 'pp_ofs_rel', False):
              ofs_ = float(np.clip(ey, -0.8, 0.8))
            self.pp_ofs_rel = False
          elif ofs_ is not None:
            self.pp_ofs_rel = True
            ofs_ = float(np.sign(ofs_) * max(abs(ofs_) - 0.5 * min(max(now_o - getattr(self, 'pp_ofs_t', now_o), 0.0), 0.1), 0.0))
            ofs_ = None if abs(ofs_) < 1e-3 else ofs_
          self.pp_ofs, self.pp_ofs_t = ofs_, now_o
          if ofs_ is not None:
            ey = ey - ofs_
        j0, j1 = (i + 2) % n, (i + 5) % n
        h1 = np.arctan2(*(xy[(j0 + 1) % n] - xy[j0])[::-1]); h2 = np.arctan2(*(xy[(j1 + 1) % n] - xy[j1])[::-1])
        kl = ((h2 - h1 + np.pi) % (2 * np.pi) - np.pi) / max(np.linalg.norm(xy[j1] - xy[j0]), 1e-3)
        out_ = float(self.get_parameter('h2h_trail_out').value or 0.0)
        if out_ > 0:
          # (12/16 race situations) track a line moved OUTWARD in tight corners (|k| -> 1/m): slow behind a car the race line's
          # apex (0.30 m wall margin) put the inner body corner on the hairpin wall at 1-2 m/s (closed loop, s 7.4-8.2 and 33)
          ey = ey + float(np.sign(kl)) * out_ * float(np.clip(abs(kl), 0.0, 1.0))
        # understeer feedforward (h2h_trail_kus, 0 = off; CB1 traces: 0.02 rad s2/m below the grip limit): the kinematic one left the
        # car 0.15-0.24 m outside the line through the long right at 4-5 m/s -> left wall at s 0.4-0.7. |k| clipped at 0.35: in the
        # hairpins (k ~ 1.1) the full term cut 0.2 m inside (walls at s 8.0-8.2)
        delta = np.arctan(Lwb * kl) + float(self.get_parameter('h2h_trail_kus').value or 0.0) * v * v * float(np.clip(kl, -0.35, 0.35)) \
          - kpsi * epsi - np.arctan(ke * ey / (v + 0.5))
        w = float(np.clip((tpb + 0.5 - v) / 0.5, 0.0, 1.0))
        if rr_w is not None and not (trail_ok or sec_ok or side_pp_):
          w = min(w, rr_w)
        lk_t = str(self.get_parameter('h2h_trail_link').value or '')
        if lk_t:                                   # (12/16) invert the steering linkage (as the passage controller)
          lock_l, lock_r, k_l, k_r = (float(q) for q in lk_t.split(','))
          lock_, k_ = (lock_l, k_l) if delta > 0 else (lock_r, k_r)
          rr_ = min(abs(delta) / lock_, 1.0); xq = rr_
          for _ in range(6):
            xq = float(np.clip(xq - (xq * (k_ + (1 - k_) * xq * xq) - rr_) / max(k_ + 3 * (1 - k_) * xq * xq, 1e-3), 0.0, 1.0))
          a_pp = float(np.sign(delta) * xq)
        else:
          a_pp = float(np.clip(delta / pol.args.max_steer, -1.0, 1.0))
        self.pp_dbg = (float(action[0]), float(w * a_pp + (1.0 - w) * float(action[0])), float(w), bool(trail_ok), bool(sec_ok))   # (diagnostic)
        if os.environ.get('REPLAY_PP_OUT'):            # (tools/agent_replay.py diagnostic only)
          self.pp_rows = getattr(self, 'pp_rows', [])
          self.pp_rows.append((float(getattr(self, 'scan_now_t', 0.0) or 0.0),) + self.pp_dbg[:3] + (float(trail_ok), float(sec_ok),
                              (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)))
        action[0] = w * a_pp + (1.0 - w) * float(action[0])
        self.pp_ref = (getattr(self, 'scan_now_t', None), float(a_pp))     # (P48 h2h_straight_pp) this step's line-tracking command
        self.hold_pp_w = float(w)
        self.trail_pp_hits = getattr(self, 'trail_pp_hits', 0) + 1
      except Exception as e:                  # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[h2h] trail steering failed: {e!r}', throttle_duration_sec=2.0)
    # (12/16 21:10, car 2002 P26 item 3: a car seen on the straight -> TRAIL cut 7.6 -> 3.8 m/s, the policy steered +0.33 / -0.39 / -0.49
    # / -0.50 on the STRAIGHT within 0.5 s while the pose jittered 0.3-0.5 m and the H2H cap changed its speed-limit inputs every scan
    # -> d +0.04 -> +0.53 m, loop-entry wall) while the H2H caps / trails on a straight (|race-line k| < h2h_straight_k from 1 m behind
    # to h2h_straight_look m ahead, wheels above h2h_straight_v): the policy's steering angle is clamped to the line's own angle +-
    # h2h_straight_steer rad (0.12 rad at 5 m/s = 9 m/s^2 lateral: every real correction fits, a full-lock swerve does not). Not in OT
    sst = float(self.get_parameter('h2h_straight_steer').value or 0.0)
    if self.h2h is not None and self.h2h.active and ((self.h2h.res or {}).get('mode') == 'TRAIL' or self.h2h.v_cap is not None):
      self.h2h_tc_seen_t = time.monotonic()
      cb0_ = (self.h2h.res or {}).get('cap_by') or {}
      self.h2h_tc_vs = float(cb0_.get('vs', 9.0)) if cb0_ else 9.0
    if sst > 0 and self.h2h is not None and self.h2h.active and not fb_now and lost_for <= 0.5 and self.carpv is not None \
       and self.carpv.hint is not None and self.odom_speed is not None \
       and float(self.odom_speed) > float(self.get_parameter('h2h_straight_v').value):
      try:
        res_ = self.h2h.res or {}
        # trailing / capped now or within the last 1 s (a 0.1-0.5 s localization gap drops the H2H mode: 2002 replay, the policy
        # swung +0.9 / -0.99 of full lock on the straight in exactly that gap); the last race-line index is used for 0.5 s lost
        # never against a STOPPED / slow obstacle or while braking is urgent (c5 sim: a box at s 29 seen 7.3 m ahead at 7.5 m/s, a
        # straight-line stop is impossible: clamped -> hit, free -> the policy steered past and stopped 0.42 m beside it)
        svs_ = float(self.get_parameter('h2h_straight_vs').value)
        moving_ = svs_ <= 0.0 or float(getattr(self, 'h2h_tc_vs', 9.0)) >= svs_
        if res_.get('mode') != 'OT' and time.monotonic() - getattr(self, 'h2h_tc_seen_t', -1e9) < 1.0 and moving_ \
           and (not getattr(self, 'h2h_urgent', 0) or bool(self.get_parameter('h2h_straight_urgent').value)):
          tp_ = self.carpv.tp
          n_, i_, ds_ = int(tp_.n), int(self.carpv.hint) % int(tp_.n), float(tp_.ds)
          look_ = float(self.get_parameter('h2h_straight_look').value) + float(self.odom_speed) * max(lost_for, 0.0)   # + the way driven while lost
          j_ = np.arange(-int(round(1.0 / ds_)), int(round(look_ / ds_)) + 1)
          kk_ = np.asarray(tp_.k, float)[(i_ + j_) % n_]
          if float(np.max(np.abs(kk_))) < float(self.get_parameter('h2h_straight_k').value):
            d0_ = float(np.arctan(0.33 * float(tp_.k[i_])))
            lo_, hi_ = (d0_ - sst) / pol.args.max_steer, (d0_ + sst) / pol.args.max_steer
            if bool(self.get_parameter('h2h_straight_pp').value) and lost_for <= 0.0:
              # (P48, car 0720 HOLD 2) the window also covers the race-line Stanley command +- the same margin: a steer BACK to the
              # line is never cut (Stanley +0.32 rad and then the policy +0.43 rad at heading -0.38 rad were cut to +0.12 -> the car
              # went on to the right wall); a swerve away from the line stays clamped as before
              pr_ = getattr(self, 'pp_ref', None)
              ref_ = None
              if pr_ is not None and pr_[0] is not None and pr_[0] == getattr(self, 'scan_now_t', None):
                ref_ = float(pr_[1])                 # the Stanley block ran this step
              else:
                ps_ = getattr(self, 'h2h_pose', None) if getattr(self, 'h2h_pose', None) is not None else getattr(self, 'pp_pose', None)
                if ps_ is not None:
                  ke_, kpsi_ = (float(q) for q in str(self.get_parameter('h2h_trail_pp_gains').value).split(',')[:2])
                  xy_ = np.asarray(tp_.xy, float)
                  ii_ = (i_ + np.arange(-20, 40)) % n_
                  ic_ = int(ii_[np.argmin((xy_[ii_, 0] - ps_[0]) ** 2 + (xy_[ii_, 1] - ps_[1]) ** 2)])
                  tt_ = xy_[(ic_ + 1) % n_] - xy_[ic_]; hl_ = float(np.arctan2(tt_[1], tt_[0]))
                  ey_ = -np.sin(hl_) * (ps_[0] - xy_[ic_, 0]) + np.cos(hl_) * (ps_[1] - xy_[ic_, 1])
                  ep_ = (float(ps_[2]) - hl_ + np.pi) % (2 * np.pi) - np.pi
                  dr_ = float(np.arctan(0.33 * float(tp_.k[ic_])) - kpsi_ * ep_ - np.arctan(ke_ * ey_ / (float(self.odom_speed) + 0.5)))
                  ref_ = float(np.clip(dr_ / pol.args.max_steer, -1.0, 1.0))
              if ref_ is not None:
                lo_, hi_ = min(lo_, ref_ - sst / pol.args.max_steer), max(hi_, ref_ + sst / pol.args.max_steer)
                self.straight_pp_n = getattr(self, 'straight_pp_n', 0) + 1
            if not lo_ <= float(action[0]) <= hi_:
              action[0] = float(np.clip(action[0], lo_, hi_))
              self.h2h_straight_hits = getattr(self, 'h2h_straight_hits', 0) + 1
      except Exception as e:                  # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[h2h] straight steering clamp failed: {e!r}', throttle_duration_sec=2.0)
    if bool(self.get_parameter('ab_pattern').value):
      try:
        self.abUpdate(lost_for)           # (12/17 r187 6.2) in-run A/B segment at the straight gate
      except Exception as e:              # noqa: BLE001 (never stop driving; the arm stays as it was)
        self.get_logger().error(f'[ab] update failed: {e!r}', throttle_duration_sec=2.0)
    self.lead_now = False
    if float(self.get_parameter('steer_lead').value) > 0:
      try:                                # (12/17 r187 4.2) S1 -> S2 steering lead (before the steering transform / servo clip)
        self.steerLead(action, preview, fb_now, teleop_active, lost_for, scan_msg, pol)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[rule] steer_lead failed: {e!r}', throttle_duration_sec=2.0)
    if self.sadd:
      try:                                # (12/17 r202) additive steering window
        self.steerAdd(action, preview, fb_now, teleop_active, lost_for, scan_msg, pol)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[rule] steer_add failed: {e!r}', throttle_duration_sec=2.0)
    # transform action
    raw_steer = float(np.clip(action[0], -1.0, 1.0))     # (12/15) policy steering in [-1, 1] for the full-lock floor
    # policy angle [rad] -> servo command: calibration says command = angle * steer_cmd_gain
    cmd_gain = pol.cmd_gain[0] if action[0] > 0 else pol.cmd_gain[1]
    action[0] *= pol.args.max_steer * cmd_gain
    # per-side extra steering (steer_gain_left/right), then the servo limits
    # (the left end is short of the policy's range with offset 0.558)
    side_gain = self.gain_left if action[0] > 0 else self.gain_right
    action[0] = np.clip(action[0] * side_gain, self.steer_min, self.steer_max)
    steer_unmapped = float(action[0])
    self.prev_steer_rad = steer_unmapped                 # (12/16) for the trail steering delay compensation
    smap = self.steer_map[0] if action[0] > 0 else self.steer_map[1]
    if smap is not None:
      mag = abs(action[0])
      out = np.interp(mag, smap[0], smap[1]) if mag <= smap[0][-1] else mag - smap[0][-1] + smap[1][-1]
      action[0] = np.clip(np.sign(action[0]) * out, self.steer_min, self.steer_max)
    action[1] = unnormalize_speed(action[1], pol.args.min_speed, pol.args.max_speed)
    self.ctl_req, self.ctl_act, self.ctl_ck = float(action[1]), action, [('policy', float(action[1]))]   # (ctl log: cap source)
    if cap > 0:
      # cap after unnormalizing, so the model's output mapping stays as trained
      action[1] = min(action[1], cap)
    sc_s = str(self.get_parameter('section_cap').value or '')
    if sc_s and not fb_now and self.carpv is not None and self.carpv.hint is not None and lost_for <= 0.0:
      # (12/16) speed cap in windows of the race line, 's0:s1:v,...' [m, car m/s]: blind corners where a standing car is seen too late
      s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
      for w_ in sc_s.split(','):
        q_ = [float(q) for q in w_.split(':') if q]
        if len(q_) == 3 and q_[0] <= s_c <= q_[1]:
          action[1] = min(float(action[1]), float(self.car_to_policy_speed(q_[2])))
    lt_s = str(self.get_parameter('loop_trim').value or '')
    lt_on = False
    if lt_s and not fb_now and not teleop_active and lost_for <= 0.0 and self.carpv is not None and self.carpv.hint is not None \
       and not getattr(self, 'hsc_on', False) \
       and float(self.odom_speed or 0.0) >= 1.0:
      # (12/16 r186 B2) loop-entry trim: a smooth reduction of the speed request (see loop_trim); a reduction only, so it may act
      # under the H2H caps too; the slew / onset guards below shape it like the policy's own braking
      try:
        a_, b_, c_, d_ = (float(q) for q in lt_s.split(':'))
        s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
        w_ = 0.0
        if a_ <= s_c < b_:
          w_ = 0.5 - 0.5 * np.cos(np.pi * (s_c - a_) / max(b_ - a_, 1e-3))
        elif b_ <= s_c <= c_:
          w_ = 1.0
        elif c_ < s_c <= d_:
          w_ = 0.5 + 0.5 * np.cos(np.pi * (s_c - c_) / max(d_ - c_, 1e-3))
        if w_ > 0.0 and float(action[1]) > 0.0 and self.abOn():
          action[1] = max(float(action[1]) - float(self.get_parameter('loop_trim_dv').value) * w_, 0.0)
          lt_on = True
          self.loop_trim_hits += 1
      except Exception as e:                  # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[rule] loop_trim failed: {e!r}', throttle_duration_sec=2.0)
    if lt_on and not self.loop_on:
      self.loop_trim_n += 1
    self.loop_on = lt_on

    self.hp_now, self.hp_row = False, None
    if self.hp is not None:
      try:                                # (12/17 r187 2.3 / 2.4) hairpin speed rule H / V (speed only, before H2H and the guards)
        self.hpRule(action, preview, fb_now, teleop_active, lost_for, scan_msg, raw_steer, pol)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.hp['d'], self.hp_now, self.hp_row = 0.0, False, None
        self.get_logger().error(f'[rule] hairpin {self.hp["mode"]} failed: {e!r}', throttle_duration_sec=2.0)
    if self.h2h is not None:
      self.cb_sec = 'h2h clamp'
      self.h2hClamp(action, fb_now, preview)      # (12/10) head-to-head trailing cap (active) + the per-scan log
      self.cb_sec = 'speed stages'
    self.acap_now = False
    if self.acap:
      try:                                # (12/17) solo approach cap with the per-lap A/B, before all speed guards
        self.approachCap(action, preview, fb_now, teleop_active, lost_for)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[acap] failed: {e!r}', throttle_duration_sec=2.0)
    if _SDBG:
      self.sdbg = ([] if 'in' == 'in' else getattr(self, 'sdbg', [])) + [('in', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    # (12/05) low-speed pulse cap: only with the preview model driving and a valid pose
    if self.pulse_cfg is not None and not fb_now and preview is not None and preview[-1] > 0.5 \
       and self.carpv is not None and self.carpv.hint is not None:
      tp = self.carpv.tp
      caps = self.pulse_caps.get(id(tp))
      if caps is None:
        caps = pulse_cap_profile(tp.v, tp.ds, self.pulse_cfg['v_low'], self.pulse_cfg['max_len'])
        self.pulse_caps[id(tp)] = caps
        self.get_logger().info(f'[pulse] {int(np.isfinite(caps).sum() * tp.ds * 10) / 10:.1f} m of '
                               f'{tp.L:.1f} m capped on this course')
      before = float(action[1])
      action[1] = apply_pulse_cap(action[1], float(caps[int(self.carpv.hint)]), self.odom_speed, self.pulse_cfg['margin'])
      self.pulse_hits += int(action[1] < before - 1e-6)
    # plan B without a fallback: localization lost too long -> brake (speed 0), keep the model's steering
    self.zero_why, self.zero_pol_v = [], float(action[1])      # (12/16 20:45, P27) stages that set the command to 0 (hold log)
    if self.fb is None and self.carpv is not None and self.lost_stop > 0 and lost_for > self.lost_stop:
      lsm_ = float(self.get_parameter('lost_stop_max').value or 0.0)
      if lsm_ <= 0 or lost_for < self.lost_stop + lsm_:
        action[1] = 0.0
        self.zero_why.append(f'lost_stop (lost {lost_for:.1f} s)')
      elif not getattr(self, 'lost_stop_rel_warned', False):
        self.lost_stop_rel_warned = True
        self.get_logger().warn(f'[hold] lost_stop released after {lsm_:.0f} s (localization still lost): driving on LiDAR only')
    if lost_for <= 0.0:
      self.lost_stop_rel_warned = False
    # (12/13) lost -> speed cap (lost_cap; off by default)
    if self.fb is None and self.carpv is not None and self.lost_cap > 0 and lost_for > self.lost_cap_after:
      action[1] = min(float(action[1]), self.lost_cap)
    R_ = getattr(self, 'race', None)
    self.race_inhibit_now = False
    if R_ is not None and R_.armed and self.carpv is not None and not teleop_active:
      # (12/16 21:00, P26) race mode: no blind driving with the localization lost (see race_lost_stand / race_lost_slow)
      lost_r = lost_for > 0.0 or not self.carpv.started
      v_r = abs(float(self.odom_speed or 0.0))
      if not lost_r:
        R_.lost_slow_v0 = None
      else:
        rls_ = float(self.get_parameter('race_lost_stand').value or 0.0)
        rlm_ = float(self.get_parameter('race_lost_slow').value or 0.0)
        if rls_ > 0 and v_r < rls_ and R_.get('lost_slow_v0') is None:
          action[1] = 0.0
          self.race_inhibit_now = bool(self.get_parameter('race_lost_inhibit').value)
          self.zero_why.append('race: standing with the localization lost (race hold follows)')
          if not R_.get('lost_stand_warned'):
            R_.lost_stand_warned = True
            self.get_logger().warn('[race] standing with the localization lost: no start until the pose is back (race hold searches it)')
        elif rlm_ > 0 and lost_for > rlm_:
          if R_.get('lost_slow_v0') is None:
            R_.lost_slow_v0 = (float(self.car_to_policy_speed(v_r)), lost_for)
            self.get_logger().warn(f'[race] localization lost {lost_for:.1f} s while driving: slowing to a stop '
                                   f'({float(self.get_parameter("race_hold_decel").value):.1f} m/s^2), then the race hold relocalizes')
          v0_, l0_ = R_.lost_slow_v0
          action[1] = min(float(action[1]), max(0.0, v0_ - float(self.get_parameter('race_hold_decel').value) * (lost_for - l0_)))
      if not lost_r or v_r >= 0.5:
        R_.lost_stand_warned = False
      rc_ = float(self.get_parameter('race_restart_cap').value or 0.0)
      rm_ = float(self.get_parameter('race_restart_m').value)
      if R_.get('lr') is not None:      # a last-resort start: capped over the whole check (path length, see raceLastResortCheck)
        rc_ = float(self.get_parameter('race_lr_cap').value)
        if R_.lr.get('weak') and float(self.get_parameter('race_weak_cap').value or 0.0) > 0:
          rc_ = float(self.get_parameter('race_weak_cap').value)     # (12/17) weak prior start
        if R_.lr.get('path', 0.0) < float(self.get_parameter('race_lr_m').value):
          action[1] = min(float(action[1]), float(self.car_to_policy_speed(rc_)))
      if R_.get('rs_odom') is not None and rc_ > 0 and self.odom_pose is not None:
        d_rs = float(np.hypot(self.odom_pose[0] - R_.rs_odom[0], self.odom_pose[1] - R_.rs_odom[1]))
        rcl_ = float(self.get_parameter('race_restart_clear').value or 0.0)
        if rcl_ > 0 and rm_ <= d_rs < float(self.get_parameter('race_restart_mmax').value) \
           and (lost_r or not self.raceFrontClear(np.asarray(scan_msg.ranges, float), scan_msg, length=rcl_)):
          d_rs = min(d_rs, rm_ - 1e-3)  # (12/17) not clear yet: the gentle cap stays
          if not R_.get('rs_clear_warned'):
            R_.rs_clear_warned = True
            self.get_logger().info(f'[race] gentle restart extended: ' + ('pose invalid' if lost_r else f'a return within {rcl_:.2f} m ahead'))
        if d_rs >= rm_:
          R_.rs_odom = None
          self.get_logger().info(f'[race] gentle restart done after {d_rs:.1f} m')
        else:
          action[1] = min(float(action[1]), float(self.car_to_policy_speed(rc_)))
    if _SDBG:
      self.sdbg = ([] if 'race' == 'in' else getattr(self, 'sdbg', [])) + [('race', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    # (12/13) no braking below nobrake_below (coast instead; off by default)
    if self.nobrake_below > 0 and self.odom_speed is not None:
      hh = getattr(self, 'h2h', None)
      h2h_busy = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      vo = float(self.car_to_policy_speed(self.odom_speed))
      if not h2h_busy and vo < self.nobrake_below and self.nobrake_min_cmd < float(action[1]) < vo - 0.02:
        action[1] = max(vo - 0.02, 0.0)
        self.nobrake_hits += 1
    # command slew limit (speed_slew_up / _down; off by default)
    st_ = scan_msg.header.stamp                   # scan time (ROS stamp on the car, a float in tools/agent_replay.py)
    now_t = float(st_) if isinstance(st_, (int, float)) else st_.sec + 1e-9 * st_.nanosec
    dt = min(max(now_t - self.prev_cmd_time, 0.005), 0.1) if self.prev_cmd_time is not None else 0.025
    if self.slew_low_down > 0 and self.prev_cmd_time is not None and self.odom_speed is not None:     # (12/13)
      hh = getattr(self, 'h2h', None)
      h2h_busy = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      vref = float(self.car_to_policy_speed(self.odom_speed))
      if self.slew_low_cmd:                       # (12/15) a stale / high odom cannot bypass the limit
        vref = min(vref, float(self.prev_speed_cmd))
      keep_ = bool(self.get_parameter('h2h_keep_guard').value) and float(getattr(self, 'h2h_vc', None) or 1.0) > 0.0 \
        and getattr(self, 'h2h_urgent', 0) < 2
      if (not h2h_busy or keep_) and vref < self.slew_low_v:
        action[1] = max(float(action[1]), self.prev_speed_cmd - self.slew_low_down * dt)
    if self.brake_onset_rate > 0 and self.prev_cmd_time is not None and self.odom_speed is not None:   # (12/15) braking onset
      vo = float(self.car_to_policy_speed(self.odom_speed))
      brk = float(action[1]) < vo - 0.3
      if brk and not self.braking:
        self.brake_since = now_t
      self.braking = brk
      hh = getattr(self, 'h2h', None)
      h2h_busy2 = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      keep2_ = bool(self.get_parameter('h2h_keep_guard').value) and float(getattr(self, 'h2h_vc', None) or 1.0) > 0.0 \
        and getattr(self, 'h2h_urgent', 0) < 2
      if brk and now_t - self.brake_since < self.brake_onset_t and float(action[1]) > 0.0 and lost_for <= 0.0 and vo < self.brake_onset_vmax \
         and not fb_now and not teleop_active and (not h2h_busy2 or keep2_):
        lim = self.prev_speed_cmd - self.brake_onset_rate * dt
        if float(action[1]) < lim:
          action[1] = lim
          self.onset_hits += 1
    if _SDBG:
      self.sdbg = ([] if 'guards' == 'in' else getattr(self, 'sdbg', [])) + [('guards', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    v_guard = float(action[1])            # the command after the VESC guards (the stages below may only raise it)
    self.s2_now = False
    if bool(self.get_parameter('s2_trim').value):
      try:
        self.s2Trim(action, preview, fb_now, teleop_active, lost_for, now_t, dt, st_)
      except Exception as e:                  # noqa: BLE001 (never stop driving)
        self.s2_floor = 0.0
        self.get_logger().error(f'[rule] s2_trim failed: {e!r}', throttle_duration_sec=2.0)
    if self.lock_vfloor > 0 and abs(raw_steer) >= self.lock_cmd and float(action[1]) > 0.0 and not fb_now \
       and lost_for <= 0.0 and not teleop_active:                                                        # (12/15) full-lock floor
      hh = getattr(self, 'h2h', None)
      h2h_busy = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      if not h2h_busy and float(action[1]) < self.lock_vfloor:
        action[1] = self.lock_vfloor
        self.lock_hits += 1
    if self.push['dv'] > 0 and not fb_now and lost_for <= 0.0 and not teleop_active and self.odom_speed is not None \
       and self.carpv is not None and self.carpv.hint is not None:                                          # (12/16) throttle floor
      hh = getattr(self, 'h2h', None)
      h2h_busy = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      vo = float(self.car_to_policy_speed(self.odom_speed))
      if not h2h_busy and float(action[1]) >= vo - self.push['eps'] and abs(raw_steer) <= self.push['steer']:
        tp = self.carpv.tp
        env = self.push_env.get(id(tp))
        if env is None:                    # per course: min over the window ahead of sqrt((scale v_j)^2 + 2 a d_j), precomputed
          w = max(int(round(self.push['win_m'] / tp.ds)), 1)
          vv = np.asarray(tp.v, float) * self.push['scale']
          d = np.arange(w) * tp.ds
          idx = (np.arange(tp.n)[:, None] + np.arange(w)[None, :]) % tp.n
          env = np.sqrt(vv[idx] ** 2 + 2.0 * self.push['abrake'] * d[None, :]).min(1)
          self.push_env[id(tp)] = env
        s_now = (int(self.carpv.hint) % len(env)) * tp.ds
        in_sec = not self.push_sectors or any(a_ <= s_now <= b_ for a_, b_ in self.push_sectors)
        tgt = min(vo + self.push['dv'], float(env[int(self.carpv.hint) % len(env)])) if in_sec else -1.0
        if cap > 0:
          tgt = min(tgt, cap)
        if float(action[1]) < tgt:
          action[1] = tgt
          self.push_hits += 1
    if self.sec_floor and not fb_now and lost_for <= 0.0 and not teleop_active and self.carpv is not None \
       and self.carpv.hint is not None:                                                              # (12/16) section speed floor
      hh = getattr(self, 'h2h', None)
      h2h_busy = hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT'))
      if not h2h_busy:
        tp = self.carpv.tp
        env = self.sec_env.get(id(tp))
        if env is None:
          w = max(int(round(float(self.get_parameter('section_win_m').value) / tp.ds)), 1)
          vv = np.asarray(tp.v, float)
          d = np.arange(w) * tp.ds
          idx = (np.arange(tp.n)[:, None] + np.arange(w)[None, :]) % tp.n
          env = np.sqrt(vv[idx] ** 2 + 2.0 * float(self.get_parameter('section_abrake').value) * d[None, :]).min(1)
          self.sec_env[id(tp)] = env
        hi_ = int(self.carpv.hint) % len(env)
        s_now = hi_ * tp.ds
        fl = max([sc * float(env[hi_]) for a_, b_, sc in self.sec_floor if a_ <= s_now <= b_] or [0.0])
        if cap > 0:
          fl = min(fl, cap)
        if float(action[1]) < fl:
          action[1] = fl
          self.sec_hits += 1
    if self.vf is not None:
      try:                                # (12/17 P40 run 60) apex floor + gentle rise (after the floors, before the slew)
        self.apexShape(action, fb_now, teleop_active, lost_for, now_t, dt, cap)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[rule] apex floor failed: {e!r}', throttle_duration_sec=2.0)
    lh_on = bool(str(self.get_parameter('lost_hold_win').value or '').strip())
    if lh_on:
      try:                                # (12/17 P41) no rise while the preview is invalid / old in the windows (before the slew)
        self.lostHold(action, preview, lost_for, teleop_active, time.monotonic())
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[rule] lost hold failed: {e!r}', throttle_duration_sec=2.0)
    action[1], self.prev_speed_rate = apply_speed_jerk(action[1], self.prev_speed_cmd, self.prev_speed_rate,
                                                       self.slew_cfg, self.speed_jerk, dt)
    if getattr(self, 'slip', None) is not None:
      try:                                # (12/17 Codex r195 3) after the jerk limit, before the trailing ceiling / H2H arbitration
        self.slipStep(action, preview, fb_now, teleop_active, lost_for, dt)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.slip_row = None
        self.slip.cancel('error')
        self.get_logger().error(f'[slip] shaping failed: {e!r}', throttle_duration_sec=2.0)
    if _SDBG:
      self.sdbg = ([] if 'floors' == 'in' else getattr(self, 'sdbg', [])) + [('floors', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    tc_ = getattr(self, 'tc_vc', None)
    if tc_ is not None:                   # (12/16 r153) no floor / push above the ceiling; a guard-limited brake ramp is left alone
      action[1] = min(float(action[1]), max(tc_, v_guard))
    scm = float(self.get_parameter('start_clear_m').value or 0.0)
    if scm > 0 and self.odom_speed is not None and float(self.odom_speed) < 0.3:
      # (not gated on teleop_active: the node's commands reach the car as soon as the keyboard lets go, while teleop_active stays
      # True for TELEOP_HOLD -- the first closed-loop version skipped exactly that window and crept into the car ahead)
      # (12/16 race situations) STANDSTILL FORWARD-CLEARANCE GATE (raw LiDAR, no tracking needed): standing with something within
      # start_clear_m in the +-start_clear_deg cone ahead -> do not start. Behind a stopped car (0.8-2.0 m centre gap) the car crept
      # 0.1-0.3 m into it before the tracker confirmed the obstacle (3/8 rear-ends in the closed loop)
      try:
        cdeg = np.radians(float(self.get_parameter('start_clear_deg').value))
        blocked, obj_b = False, False
        det_ = getattr(self.h2h, 'last_det', None) if self.h2h is not None else None
        lvp = getattr(self, 'last_valid_pose', None)
        mmin = float(self.get_parameter('start_clear_match').value or 0.0)
        if self.h2h is not None and mmin > 0:
          # (12/16 race situations) the gate trusts "not a mapped wall" only with a pose that explains the scan: after a relocation
          # with the heading turned >= 30 deg the stale pose made every wall an obstacle -> the car stood for start_clear_max (4 of 8)
          ok_m = False
          if lvp is not None:
            r_a = np.asarray(scan_msg.ranges, float)[::8]
            a_a = scan_msg.angle_min + np.arange(len(scan_msg.ranges))[::8] * scan_msg.angle_increment
            u_ = np.isfinite(r_a) & (r_a > 0.3) & (r_a < 8.0) & (np.abs(a_a) > np.radians(25.0))   # not the cone a car ahead covers
            lxw_ = float(self.get_parameter('laser_x').value)
            qx = lvp[0] + lxw_ * np.cos(lvp[2]) + r_a[u_] * np.cos(lvp[2] + a_a[u_])
            qy = lvp[1] + lxw_ * np.sin(lvp[2]) + r_a[u_] * np.sin(lvp[2] + a_a[u_])
            ok_m = bool(u_.sum() >= 20 and np.mean(np.abs(self.h2h.cmap.signed(qx, qy)[0]) < 0.15) >= mmin)
          if not ok_m:
            lvp, det_ = None, None                    # pose not trusted: only a near raw return dead ahead holds the car
            rr_ = np.asarray(scan_msg.ranges, float)
            aa_ = scan_msg.angle_min + np.arange(len(rr_)) * scan_msg.angle_increment
            blocked = bool(np.sum((np.abs(aa_) <= np.radians(10.0)) & np.isfinite(rr_) & (rr_ > 0.05) & (rr_ < 0.45)) >= 5)
        if self.h2h is not None and lvp is not None:
          # raw returns in the cone closer than scm that are NOT on a mapped wall (EDT > 0.15 m at the hit point): an object
          # (a stopped car) -- no clustering / tracking delay (the tracker needs ~0.2 s; the car crept into it before that)
          rr_ = np.asarray(scan_msg.ranges, float)
          aa_ = scan_msg.angle_min + np.arange(len(rr_)) * scan_msg.angle_increment
          ok_ = (np.abs(aa_) <= cdeg) & np.isfinite(rr_) & (rr_ > 0.05) & (rr_ < scm)
          if ok_.any():
            lxw = float(self.get_parameter('laser_x').value)
            bx, by, byaw = lvp
            lx2, ly2 = bx + lxw * np.cos(byaw), by + lxw * np.sin(byaw)
            if bool(self.get_parameter('start_clear_align').value):
              try:                                    # (12/17 r191 #1) align this scan onto the map walls first
                ca_ = self.h2h.det.cfg
                ma_ = np.isfinite(rr_) & (rr_ > 0.1) & (rr_ < float(ca_.get('align_r', 8.0)))
                ia_ = np.flatnonzero(ma_)[::4]
                Ta_, aok_ = self.h2h.det._align(rr_[ia_] * np.cos(aa_[ia_]), rr_[ia_] * np.sin(aa_[ia_]), lx2, ly2, byaw)
                if aok_:
                  lx2, ly2, byaw = lx2 + float(Ta_[0]), ly2 + float(Ta_[1]), byaw + float(Ta_[2])
                  self.start_align_n = getattr(self, 'start_align_n', 0) + 1
              except Exception as e:                # noqa: BLE001
                self.get_logger().error(f'[speed] start gate alignment failed: {e!r}', throttle_duration_sec=5.0)
            px_ = lx2 + rr_[ok_] * np.cos(byaw + aa_[ok_])
            py_ = ly2 + rr_[ok_] * np.sin(byaw + aa_[ok_])
            d_w = self.h2h.cmap.dist(px_, py_)
            if int(np.sum(d_w > 0.15)) >= 3:
              blocked = True
            if int(np.sum(d_w > float(self.get_parameter('start_clear_obj_d').value))) >= 3:
              obj_b = True
        sda_ = float(self.get_parameter('start_clear_det_age').value or 0.0)
        if det_ is not None and sda_ > 0:            # (12/17 r191 #1) a stale detection does not hold the start
          try:
            st_s = scan_msg.header.stamp
            t_sc = float(st_s) if isinstance(st_s, (int, float)) else st_s.sec + 1e-9 * st_s.nanosec
            if abs(t_sc - float(det_.get('stamp', t_sc))) > sda_:
              det_ = None
          except Exception:                          # noqa: BLE001
            pass
        if det_ is not None and len(det_.get('obs', [])):
          # H2H detections (map walls already rejected): an obstacle within scm in the cone ahead of the laser
          lx_, ly_, lyaw_ = det_['laser']
          for o in np.asarray(det_['obs'], float):
            brg = float(np.arctan2(np.sin(np.arctan2(o[1] - ly_, o[0] - lx_) - lyaw_), np.cos(np.arctan2(o[1] - ly_, o[0] - lx_) - lyaw_)))
            if float(np.hypot(o[0] - lx_, o[1] - ly_)) < scm and abs(brg) <= cdeg:
              blocked, obj_b = True, True
        elif self.h2h is None:                        # no H2H: raw returns in the cone (walls count too)
          rr_ = np.asarray(scan_msg.ranges, float)
          aa_ = scan_msg.angle_min + np.arange(len(rr_)) * scan_msg.angle_increment
          ok_ = (np.abs(aa_) <= cdeg) & np.isfinite(rr_) & (rr_ > 0.05)
          blocked = bool(ok_.any() and float(np.min(rr_[ok_])) < scm)
        if blocked or float(self.get_parameter('start_clear_go').value or 0.0) > 0:
          if time.monotonic() - getattr(self, 'fs_go_t', -1e9) < 0.3:      # (12/17 h2h_quick_go) the object ahead is measured driving away
            blocked, obj_b, self.start_last_block, self.start_block_first = False, False, -1e9, None
            self.fs_gate_n = getattr(self, 'fs_gate_n', 0) + 1
        now_g = time.monotonic()
        scr_ = float(self.get_parameter('start_clear_reset').value or 0.0)
        if scr_ > 0 and (teleop_active or (not blocked and now_g - getattr(self, 'start_last_block', -1e9) >= scr_)):
          self.start_block_first, self.start_block_obj = None, False      # (12/17 r191 #1) a new block episode
        if obj_b:
          self.start_block_obj = True                 # sticky until the car moves: this block is an object, not a moved wall
        om_ = float(self.get_parameter('start_clear_obj_max').value or 0.0)
        if getattr(self, 'race', None) is not None:      # (12/16 20:45, P27) race: an object holds the start at most this long
          rom_ = float(self.get_parameter('race_start_obj_max').value or 0.0)
          om_ = min(om_, rom_) if (om_ > 0 and rom_ > 0) else (rom_ or om_)
        lim_ = float(self.get_parameter('start_clear_max').value)
        if getattr(self, 'start_block_obj', False):
          lim_ = max(lim_, om_) if om_ > 0 else float('inf')
        lcm_ = float(self.get_parameter('race_launch_clear_max').value or 0.0)
        sg_ = getattr(self, 'sg', None)
        if lcm_ > 0 and getattr(self, 'race', None) is not None and sg_ and sg_.get('launch'):
          lim_ = min(lim_, lcm_)                      # (12/17 P47) the `r` launch: at most race_launch_clear_max s
        if not blocked:
          self.start_block_t0 = None
        elif getattr(self, 'start_block_t0', None) is None:
          self.start_block_t0 = now_g
        go_ = float(self.get_parameter('start_clear_go').value or 0.0)
        if blocked:
          self.start_last_block = now_g
          if getattr(self, 'start_block_first', None) is None:
            self.start_block_first = now_g
        if not blocked and go_ > 0 and now_g - getattr(self, 'start_last_block', -1e9) < go_ \
           and now_g - (getattr(self, 'start_block_first', None) or now_g) < lim_:
          action[1] = 0.0                              # (12/16) cleared only just now: wait start_clear_go
          self.start_hold_hits = getattr(self, 'start_hold_hits', 0) + 1
          self.zero_why.append('start gate (cleared just now)')
        elif blocked and now_g - min(self.start_block_t0, getattr(self, 'start_block_first', None) or self.start_block_t0) < lim_:
          # (12/16 20:45, P27) the limit counts from the FIRST block of this standstill: a flickering block (one clear scan reset
          # start_block_t0) held the car without end
          # (bounded: a moved wall board > 0.15 m off the map must not keep the car standing forever; the H2H cap still
          # holds the car behind a confirmed car after this)
          action[1] = 0.0
          self.start_hold_hits = getattr(self, 'start_hold_hits', 0) + 1
          self.zero_why.append(f"start gate ({'object' if getattr(self, 'start_block_obj', False) else 'not a mapped wall'} "
                               f"within {scm:.1f} m ahead, {now_g - (getattr(self, 'start_block_first', None) or now_g):.1f} of {lim_:.0f} s)")
        elif blocked and not getattr(self, 'start_block_warned', False):
          self.start_block_warned = True
          self.get_logger().warning(f'[speed] start gate blocked > {lim_:.0f} s: released '
                                    f'({"object" if getattr(self, "start_block_obj", False) else "near a mapped wall"})')
        self.start_err_t0 = None                      # (12/17) the check worked
      except Exception as e:      # noqa: BLE001
        # (12/17 Codex r191 5 / r194 6.3) fail closed: no launch on a failed check (was: the positive command went out). The start
        # needs fresh clearance evidence from THIS scan: the gate's own pose-free fallback (raw returns dead ahead, +-10 deg,
        # closer than 0.45 m, >= 5 beams = a body against the bumper) -- clear -> go, blocked or failing too -> hold (no time-out)
        self.start_err_t0 = getattr(self, 'start_err_t0', None) or time.monotonic()
        self.start_err_n = getattr(self, 'start_err_n', 0) + 1
        try:
          rr_f = np.asarray(scan_msg.ranges, float)
          aa_f = scan_msg.angle_min + np.arange(len(rr_f)) * scan_msg.angle_increment
          near_f = int(np.sum((np.abs(aa_f) <= np.radians(10.0)) & np.isfinite(rr_f) & (rr_f > 0.05) & (rr_f < 0.45)))
          if len(rr_f) < 1080 or near_f >= 5:
            action[1] = 0.0
            self.zero_why.append(f'start gate check failed, fallback: {near_f} returns < 0.45 m ahead')
        except Exception as e2:   # noqa: BLE001
          action[1] = 0.0
          self.zero_why.append('start gate check and fallback failed')
          self.get_logger().error(f'[speed] start clearance fallback failed: {e2!r}', throttle_duration_sec=2.0)
        self.get_logger().error(f'[speed] start clearance check failed ({time.monotonic() - self.start_err_t0:.1f} s, n '
                                f'{self.start_err_n}): {e!r} -> raw-scan fallback', throttle_duration_sec=2.0)
    elif scm > 0:
      self.start_block_t0, self.start_block_warned = None, False      # moving: the next standstill block starts a new timer
      self.start_block_first, self.start_block_obj = None, False
    if self.launch is not None:           # (12/16 r186 C2) launch traction test: a ceiling only (after the start gate, before the kick)
      try:
        self.launchCeiling(action, teleop_active, now_t)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.launch['state'] = 'done'
        self.get_logger().error(f'[rule] launch_test failed: {e!r}', throttle_duration_sec=2.0)
    if _SDBG:
      self.sdbg = ([] if 'tc_start' == 'in' else getattr(self, 'sdbg', [])) + [('tc_start', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    vc_ = getattr(self, 'h2h_vc', None)
    if vc_ is not None and float(action[1]) > vc_ + 1e-3:
      # (12/16, r131 P0) the slew could hold the command above the H2H cap (a cap of 0 after 1 m/s gave 0.775, then the kick 2 m/s)
      # (12/16 17:55, P19 / Codex r171: car 1718 fault 4 after a 2.34 -> 1.36 m/s cap step within 50 ms, this line undid the guards)
      # with h2h_keep_guard the cap is enforced down to the guards' ramp only: a cap > 0 keeps the slew_low / brake onset value
      # (v_guard); a STOP (cap 0, those guards are off for it) falls at h2h_stop_decel while the wheels turn above h2h_ramp_above.
      # Below that (or without keep_guard) the cap is a step as before.
      # (12/16 18:30) never above the wheel speed + 0.3 m/s: cutting a command that is still above the wheel speed asks the VESC
      # for no braking, and the ramp must not keep accelerating the car toward the obstacle (closed loop: the start kick 2.3 m/s
      # at 1.5 m/s wheel speed kept pushing 0.25 s after a STOP -> touched a stopped car at 0.25 m/s)
      # (19:10, r174 E1) the same h2h_stop_decel ramp for a cap > 0 (a 6 -> 1.2 m/s cap was a step) and for the policy's own
      # braking under a cap (the slewed 9 m/s^2 fall is kept, not cut to the cap at once); see also h2hRamp
      fl_ = vc_
      if bool(self.get_parameter('h2h_keep_guard').value) and self.prev_speed_cmd is not None and self.odom_speed is not None:
        vw_ = float(self.car_to_policy_speed(self.odom_speed)) + 0.3
        g_ = v_guard if vc_ > 0.0 else -np.inf
        if vw_ - 0.3 > float(self.get_parameter('h2h_ramp_above').value) and not (vc_ > 0.0 and self.h2hFast()):
          g_ = max(g_, float(self.prev_speed_cmd) - self.h2hDecel() * dt)     # (urgent cap > 0: the step as before r174 E1)
        elif vc_ <= 0.0 and bool(self.get_parameter('h2h_stop_gentle').value) and self.slew_low_down > 0 and not self.h2hFast():
          # (12/16 20:20, car 1940 fault #1) a STOP below h2h_ramp_above falls at slew_low_down (3 m/s^2, the VESC guard) like every
          # other low-speed brake: it was a step (cmd 1.64 -> 0.20 m/s in 0.2 s at 1.5 m/s -> VESC fault 4). Only urgency level 2
          # (contact otherwise, the obstacle straight ahead: h2hUrgency) keeps the step.
          g_ = max(g_, float(self.prev_speed_cmd) - self.slew_low_down * dt)
          self.h2h_stop_gentle_n = getattr(self, 'h2h_stop_gentle_n', 0) + 1
        if np.isfinite(g_):
          fl_ = max(vc_, min(g_, float(action[1]), vw_))
          self.h2h_stop_ramps = getattr(self, 'h2h_stop_ramps', 0) + int(vc_ <= 0.0 and fl_ > vc_ + 1e-3)
      action[1] = min(float(action[1]), fl_)
      self.h2h_bind_mono = time.monotonic()   # (12/17 P44 h2h_cap_ramp) the cap cut the command this scan
    if self.on_cfg:
      try:
        self.h2hOnset(action, vc_, teleop_active, time.monotonic())
      except Exception as e:              # noqa: BLE001 (the cut stays as it is)
        self.get_logger().error(f'[h2h] onset failed: {e!r}', throttle_duration_sec=2.0)
    if self.gg_mode > 0 and self.odom_speed is not None:
      try:                                # (12/17 Codex r190 B6) grip guard: a ceiling after every other stage, before the slew memory
        self.gripGuard(action, scan_msg, now_t, teleop_active, fb_now)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.gg_row = None
        self.get_logger().error(f'[grip] guard failed: {e!r}', throttle_duration_sec=2.0)
    if _SDBG:
      self.sdbg = ([] if 'h2hvc_grip' == 'in' else getattr(self, 'sdbg', [])) + [('h2hvc_grip', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    self.prev_speed_cmd, self.prev_cmd_time = float(action[1]), now_t
    if lh_on:
      self.lostHoldPost(float(action[1]), time.monotonic())   # (12/17 P41 lost hold) settled reference / running minimum
    # starting from rest: the VESC can't start the motor with a small command (same as utils/env.py)
    pre_kick = float(action[1])
    action[1] = apply_start_kick(action[1], self.odom_speed, self.kick_cfg)
    if vc_ is not None and float(action[1]) > pre_kick + 1e-3 and float(action[1]) > vc_ + 1e-3:
      # (12/16, r139) only the KICK past the cap is suppressed (standstill), with a tolerance: the float32 command rounding above the
      # float64 cap used to command 0 while MOVING (29 of 45 abrupt stops in run 0134 -> VESC fault 4)
      self.kick_scan_msg = scan_msg       # (12/17 v17b) for the timeout kick's corridor test (h2h_kick_clear)
      if not self.h2hFollowKick(vc_) and not getattr(self, 'sp_on', False):   # (v18 static pass: the start kick is allowed)
        action[1] = 0.0 if (self.kick_cfg and vc_ < self.kick_cfg['speed']) else vc_
    if getattr(self, 'race_inhibit_now', False) and float(action[1]) > 0.0:
      action[1] = 0.0                     # (12/17 r191 #2) standing + localization lost: no slew floor / kick start
      self.race_inhibit_n = getattr(self, 'race_inhibit_n', 0) + 1
    if getattr(self, 'race', None) is not None and (float(self.get_parameter('race_start_gate').value or 0.0) > 0
                                                    or float(self.get_parameter('race_start_gate_restart').value or 0.0) > 0):
      try:                                # (12/17 P41) start gate hysteresis: last speed stage (after the kick), keyboard hold included
        self.startGate(action, preview, lost_for, teleop_active, time.monotonic())
      except Exception as e:              # noqa: BLE001
        self.get_logger().error(f'[race] start gate failed: {e!r}', throttle_duration_sec=2.0)

    try:                                  # (12/16 20:45, P27) a standing car commanded 0 while the policy wants to go: say why
      hl_ = float(self.get_parameter('hold_log_s').value or 0.0)
      now_h = time.monotonic()
      if (hl_ > 0 and not teleop_active and float(action[1]) <= 0.01 and getattr(self, 'zero_pol_v', 0.0) > 0.5
              and abs(float(self.odom_speed or 0.0)) < 0.3):
        self.zero_t0 = getattr(self, 'zero_t0', None) or now_h
        if now_h - getattr(self, 'zero_log_t', 0.0) >= hl_ and now_h - self.zero_t0 >= hl_:
          self.zero_log_t = now_h
          hh_ = getattr(self, 'h2h', None)
          why_ = list(getattr(self, 'zero_why', []))
          if vc_ is not None and vc_ <= 0.3:
            why_.append(f"h2h cap {vc_:.2f} (stopped {int(bool(getattr(self, 'h2h_stopped', False)))}, mode "
                        f"{(getattr(hh_, 'res', None) or {}).get('mode', '-')})")
          self.get_logger().warn(f"[hold] command 0 for {now_h - self.zero_t0:.1f} s while the policy asks "
                                 f"{self.zero_pol_v:.1f}: {'; '.join(why_) or 'no named stage (slew / guard / H2H inside the policy step)'}"
                                 f" | loc lost {lost_for:.1f} s, fb {int(bool(fb_now))}, standstill hold "
                                 f"{int(getattr(self, 'sh', None) is not None)}")
      else:
        self.zero_t0 = None
    except Exception as e:                # noqa: BLE001
      self.get_logger().error(f'[hold] log failed: {e!r}', throttle_duration_sec=10.0)
    if float(self.get_parameter('race_wall_clear').value or 0.0) > 0:
      try:                                # (12/17 v17b) wall guard: the last speed / steering stage (start kick included)
        self.raceWallGuard(action, scan_msg, now_t, teleop_active)
      except Exception as e:              # noqa: BLE001 (never stop driving)
        self.get_logger().error(f'[wall] guard failed: {e!r}', throttle_duration_sec=2.0)
    if bool(self.get_parameter('stand_steer_hold').value) and not teleop_active and self.odom_speed is not None:
      if float(action[1]) <= 0.01 and abs(float(self.odom_speed)) < 0.1:
        # (12/16 P20) no steering swings while held at 0 m/s; (r174 A4) straight, not the last moving steer (a rearstart held
        # 0.457 rad from the last swerve -> the restart would launch sideways); the policy steers again with the first command
        action[0] = 0.0
    if _SDBG:
      self.sdbg = ([] if 'kick_gate' == 'in' else getattr(self, 'sdbg', [])) + [('kick_gate', float(action[1]))]   # (P49 debug, env AGENT_STAGE_DBG)
    self.cb_sec = 'publish'
    # publish drive (low-speed mode: the car gets the stretched speed, the history keeps the policy's)
    msg = AckermannDriveStamped()
    msg.header.stamp = scan_msg.header.stamp
    msg.drive.steering_angle = float(action[0])
    msg.drive.speed = float(self.policy_to_car_speed(action[1]))
    self.ctl_node_v = float(msg.drive.speed)
    self.drive_pub.publish(msg)
    if getattr(self, 'race', None) is not None:
      self.race.last_cmd, self.race.last_steer = float(msg.drive.speed), float(msg.drive.steering_angle)
    if self.ptk is not None:
      g_ = self.prim.cmd_gain[0] if steer_unmapped > 0 else self.prim.cmd_gain[1]
      self.ptk_sent = (0.0, 0.0) if teleop_active else (steer_unmapped / side_gain / (self.prim.args.max_steer * g_), float(action[1]))
      self.ptk_seq += 1
      if self.ptk_on and not teleop_active and bool(self.get_parameter('passage_track_holdover').value):
        try:
          su, sv_ = self.ptk.ahead(self.ptk_sent[0], self.ptk_sent[1], self.ptk_lim)
          if self.h2h is not None and self.h2h.active and self.h2h.v_cap is not None:
            sv_ = min(sv_, float(action[1]))               # trailing: never above the capped command
          self.ptk_next = (self.ptk_seq, su, min(sv_, cap) if cap > 0 else sv_, time.monotonic())
          if self.ptk_auto:
            if self.ptk_thread is None:
              self.ptk_ev = threading.Event()
              self.ptk_thread = threading.Thread(target=self.ptkHoldWorker, daemon=True)
              self.ptk_thread.start()
            self.ptk_ev.set()
        except Exception as e:                           # noqa: BLE001
          self.get_logger().error(f'[passage] hold-over failed: {e!r}', throttle_duration_sec=2.0)
      self.ptk.push(*self.ptk_sent)

    if bool(self.get_parameter('rma_hold_freeze').value) and not fb_now and hasattr(pol.actor, 'undo_last'):
      # (12/16 B1) a HELD step leaves the RMA history as it was (see rma_hold_freeze); the observation's own command history below
      # keeps the true commands
      v_pol = float(unnormalize_speed(hold_v0, pol.args.min_speed, pol.args.max_speed))
      if cap > 0:
        v_pol = min(v_pol, cap)
      R_h = getattr(self, 'race', None)
      ext_cut = getattr(self, 'h2h_vc', None) is not None or getattr(self, 'tc_vc', None) is not None \
        or bool(getattr(self, 'zero_why', None)) \
        or (R_h is not None and R_h.get('rs_odom') is not None and float(self.get_parameter('race_restart_cap').value or 0.0) > 0)
      # (H2H cap / STOP / trailing ceiling, a zeroing stage (lost stop, start gate, race lost), the race gentle-restart cap)
      held = (ext_cut and float(action[1]) < v_pol - float(self.get_parameter('rma_hold_dv').value)) \
        or getattr(self, 'start_hold_hits', 0) > hold_gate0 or self.hold_pp_w > 0.5
      if held:
        pol.actor.undo_last()
        self.rma_hold_n = getattr(self, 'rma_hold_n', 0) + 1

    if self.hp is not None:               # (12/17 r187 2.3 / 2.4) hairpin rule: transmitted speed -> RMA history + per-step log
      self.hpAfter(action, pol, fb_now, teleop_active, float(msg.drive.speed))
    if self.gg_mode >= 2:                 # (12/17 grip guard) transmitted speed -> RMA history on a guard step
      self.ggHist(pol, fb_now, teleop_active, float(msg.drive.speed))
    if getattr(self, 'slip_row', None) is not None:   # (12/17 r195 3) the same on a shaped step (mode 2)
      self.slipHist(pol, fb_now, teleop_active, float(msg.drive.speed))
    # remember what was actually sent (after the steering clip and speed cap), normalized like the policy output
    if teleop_active:
      return                    # not executed: the history stays empty until the keyboard lets go
    s2h_ = (self.s2_now and bool(self.get_parameter('s2_trim_hist').value)) or self.acap_now
    if (s2h_ or self.lead_now) and not fb_now and hasattr(pol.actor, 'override_last') \
       and getattr(pol.actor, 'prev_hist', None) is not None:     # (not after a held step's undo_last)
      try:                      # (12/16 r186 A5, r187 4.2) the RMA history gets the speed / steering actually sent on a rule step
        a_h = pol.actor.hist[0, -1, pol.actor.obs_dim:].cpu().numpy().copy()
        if s2h_:
          a_h[1] = float(normalize_speed(float(action[1]), pol.args.min_speed, pol.args.max_speed))
        if self.lead_now and self.lead_steer is not None:
          a_h[0] = float(self.lead_steer)
        pol.actor.override_last(a_h)
      except Exception as e:    # noqa: BLE001
        self.get_logger().error(f'[rule] s2_trim history failed: {e!r}', throttle_duration_sec=5.0)
    if getattr(self, 'hsc_on', False) and not fb_now:
      self.hscHist(pol, steer_unmapped, side_gain, float(action[1]), float(msg.drive.steering_angle), float(msg.drive.speed))
    self.pushHistories(steer_unmapped / side_gain, action[1])

  # ------------------------------------------------------------------ (12/16) race mode (see the race_* parameters)
  @staticmethod
  def _kv(txt):
    out = {}
    for kv in str(txt or '').split(','):
      if '=' in kv:
        k, v = kv.split('=', 1)
        out[k.strip()] = float(v)
    return out

  def initRace(self, course):
    from utils.relocalize import GlobalSearch, Relocator
    from utils.race_mode import StuckDetector
    t0 = time.monotonic()
    loc = self.carpv.loc
    if not hasattr(loc, '_expected'):
      raise RuntimeError('race_mode needs loc_method pf (the global search uses its range table)')
    ov = self._kv(self.get_parameter('race_reloc').value)
    md = str(self.get_parameter('race_map_dir').value or '')
    if md and os.path.isdir(md):
      from utils.localizer_pf import ParticleLocalizer
      loc = ParticleLocalizer(md, laser_x=float(self.get_parameter('laser_x').value))
      self.get_logger().warn(f'[race] global search on its own map {md} ({len(loc.pts)} wall cells, same frame as map_dir)')
    elif md:
      self.get_logger().error(f'[race] race_map_dir {md} not found: the global search uses map_dir')
    gs = GlobalSearch(loc, np.load(course)['centerline'], **ov)
    hl_ = str(self.get_parameter('race_head_line').value or '')
    if hl_ == 'race':
      gs.set_head_line(np.load(course)['raceline'])
      self.get_logger().warn('[race] the search after a crash measures headings against the RACE LINE (race_head_line)')
    elif hl_:
      self.get_logger().error(f"[race] race_head_line '{hl_}' unknown ('' or 'race'): centerline used")
    self.race = EasyDict(state='drive', armed=False, det=StuckDetector(**self._kv(self.get_parameter('race_stuck').value)),
                         rel=Relocator(gs, **ov), lock=threading.Lock(), thread=None, accepted=None, why='', t0=0.0,
                         carried=False, crash_scan=None, retries=0, n_hold=0, n_restart=0, t_restart=-1e9, last_cmd=0.0,
                         last_steer=0.0, out=0.0, last_t=None, searches=0, log_t=0.0)
    self.get_logger().warn(f'[race] RACE MODE: stuck / lost while standing -> hold, global relocalization, restart by itself '
                           f'({len(gs.grid)} search poses, {time.monotonic() - t0:.1f} s)')
    self.race.grid = self.raceGridInit()

  def raceGridInit(self):
    '''(12/17) grid prior state (see race_grid); None = off'''
    txt = str(self.get_parameter('race_grid').value or '').strip()
    if not txt:
      return None
    import copy
    from utils.relocalize import Relocator
    R = self.race
    gs = copy.copy(R.rel.gs)              # shares the search grid / map; own ICP effort (race_grid_gs)
    gs.c = dict(gs.c, **self._kv(self.get_parameter('race_grid_gs').value))
    if gs.head is not None:
      gs.set_head_line(None)              # the start search keeps the centerline headings (race_head_line: after a crash only)
    spots, auto = [], False
    for it in txt.split(';'):
      if it.strip().lower() == 'auto':
        auto = True
        continue
      s_, d_ = (float(q) for q in it.split(','))
      i = int(np.searchsorted(gs.cl_s, s_ % gs.cl_L, side='right') - 1) % len(gs.cl)
      h = float(gs.cl_h[i])
      spots.append((float(gs.cl[i, 0] - d_ * np.sin(h)), float(gs.cl[i, 1] + d_ * np.cos(h)), s_))
    ov = dict(R.rel.c)
    # (12/17 08:03 run 76 bug) NO weak tier for the grid prior: race_reloc's pt_weak_s (restart: take the best crash-place pose
    # without the lead test) took the HALF-LAP start spot (share 0.90, lead ~0: the two start corridors look alike) while the car
    # stood at our start (start search 97 %). Only race_grid_reloc may switch it on again
    ov['pt_weak_s'] = 0.0
    ov.update(self._kv(self.get_parameter('race_grid_reloc').value))
    ov['every'] = float(self.get_parameter('race_grid_every').value)
    rel = Relocator(gs, **ov)
    rel.grid = [q[:2] for q in spots]
    rel.reset(anchors=[np.asarray(q[:2]) for q in spots] or [np.zeros(2)])
    self.get_logger().warn('[race] GRID PRIOR until the first drive: start spots ' + (', '.join(f's {q[2]:.1f} (x {q[0]:.2f} y {q[1]:.2f})' for q in spots) or '-')
                           + (' + auto (where the car stands localized)' if auto else '')
                           + f', radius {ov["pt_r"]:.1f}-{ov["pt_rmax"]:.1f} m, heading +-{np.degrees(ov["pt_head"]):.0f}-{np.degrees(ov["pt_head_max"]):.0f} deg CCW')
    return EasyDict(rel=rel, spots=spots, thread=None, acc=None, acc_t=None, carried=False, launched=False, n_acc=0, lock=threading.Lock(),
                    auto=auto, dyn=None, fb_since=None)

  def raceGridStep(self, scan_msg, teleop_active, now, ranges, v):
    '''(12/17) grid prior, every scan until the car first drove itself (see race_grid)'''
    G = self.race.get('grid')
    if G is None or G.launched:
      return
    if not teleop_active and abs(v) >= 1.0:
      G.launched = True
      self.get_logger().info('[race] grid prior off: the car drives')
      return
    angles = scan_msg.angle_min + np.arange(len(ranges)) * scan_msg.angle_increment
    with G.lock:
      was = G.rel.still_since
      st = G.rel.still(now, ranges, v, angles)
      if was is not None and G.rel.still_since is None and abs(v) < 0.3:
        G.carried = True                  # the scan changed with the wheels still: lifted / carried
        G.acc = None
    # (12/17 P44) 'lost' only by the result age (CPU stall) while the PF itself holds a good match and the car stands with the scan
    # unchanged (relocator still()) is not lost: 0534 re-ran the grid passes + reset the PF 5 times while standing at s 0.0
    ld_ = getattr(self, 'loc_diag', None)
    pf_good = bool(ld_ is not None and int(ld_[1]) == 1 and float(ld_[4]) >= float(self.loc_still_expl if hasattr(self, 'loc_still_expl') else 0.75)
                   and float(ld_[0]) <= 1.0 and G.rel.still_since is not None and not G.carried)
    lost_ = self.lost_since is not None and not pf_good
    need = (not self.carpv.started) or lost_ or G.carried
    lvp = getattr(self, 'last_valid_pose', None)
    # (12/17 08:03 run 76 bug: the user's click AND the 97 % start search were 'superseded -> discarded' by the grid prior's
    # pose at the other start spot) (1) a CLICK (loc_gui /initialpose) wins: while its search near the click runs / retries
    # the grid prior neither applies a pose nor searches
    if getattr(self, 'click_pending', None) is not None:
      G.acc = None
      if not G.get('click_log'):
        G.click_log = True
        self.get_logger().info('[race] grid prior paused: searching near the clicked pose (the click wins)')
      return
    G.click_log = False
    fx_ = getattr(self, 'loc_fix', None)
    # (3) 'auto' learns a start spot only from a CONFIRMED pose (a click, the course-wide start search, or a grid pose with
    #   share >= race_grid_auto_share) the car has stood at for >= 1 s since that fix (not moved: within 0.3 m of it)
    fx_ok = (fx_ is not None and lvp is not None and G.rel.still_since is not None
             and (fx_['src'] in ('click', 'start') or fx_['share'] >= float(self.get_parameter('race_grid_auto_share').value))
             and now - max(fx_['t'], G.rel.still_since) >= 1.0
             and float(np.hypot(fx_['pose'][0] - lvp[0], fx_['pose'][1] - lvp[1])) < 0.3)
    # (2) a grid pose found while the course-wide start search ran is compared with that search's result: the grid pose
    #   replaces it only with a share >= race_grid_share_margin higher (else kept out); a pose that agrees just confirms
    if not need and G.acc is not None and fx_ is not None and fx_['src'] in ('click', 'start') and fx_['t'] >= (G.acc_t or 0.0) - 10.0:
      pose_, sh_ = G.acc, float(G.get('acc_share') or 0.0)
      G.acc = None
      if lvp is not None and (float(np.hypot(lvp[0] - pose_[0], lvp[1] - pose_[1])) >= 0.3 or
                              abs(float(np.arctan2(np.sin(lvp[2] - pose_[2]), np.cos(lvp[2] - pose_[2])))) >= 0.2):
        if sh_ >= fx_['share'] + float(self.get_parameter('race_grid_share_margin').value):
          need, G.force = True, (pose_, sh_)
        else:
          self.get_logger().warn(f"[race] grid prior: its pose x {pose_[0]:.2f} y {pose_[1]:.2f} (s {G.rel.gs.course_s(pose_):.1f}, share "
                                 f"{sh_:.2f}) disagrees with the {fx_['src']} pose (share {fx_['share']:.2f}) -> kept the {fx_['src']} pose")
    if not need and G.auto and st >= 1.0 and lvp is not None and fx_ok and \
       (G.dyn is None or float(np.hypot(G.dyn[0] - lvp[0], G.dyn[1] - lvp[1])) > 0.2):
      G.dyn = (float(lvp[0]), float(lvp[1]))            # 'auto': where the car stands localized is a start spot
      with G.lock:
        G.rel.grid = [q[:2] for q in G.spots] + [G.dyn]
        G.rel.anchors = [np.asarray(q, float) for q in G.rel.grid]
      self.get_logger().info(f'[race] grid prior: start spot (auto) x {G.dyn[0]:.2f} y {G.dyn[1]:.2f} (s {G.rel.gs.course_s(lvp):.1f})')
    if not need or st <= 0.0:
      return
    fb_ = float(self.get_parameter('race_grid_fallback').value or 0.0)
    if fb_ > 0 and st >= fb_ and G.acc is None and G.fb_since != G.rel.still_since and (lost_ or not self.carpv.started):
      G.fb_since = G.rel.still_since      # at most once per standing period, never while the PF holds a good pose (lost_)
      if self.carpv.started:              # (not started: the course-wide start search runs already, trackPreview)
        th_ = getattr(self, 'start_thread', None)
        if th_ is None or not th_.is_alive():
          self.start_gen = getattr(self, 'start_gen', 0) + 1
          self.carpv.started = False
          self.start_try = -1e9
        self.get_logger().warn(f'[race] grid prior: no start spot fits after {st:.1f} s standing with the pose lost -> course-wide '
                               'start search (counter-clockwise candidates first)')
      else:
        self.get_logger().info(f'[race] grid prior: no start spot confirmed after {st:.1f} s standing; the course-wide start search '
                               '(node start) runs in parallel, the first result wins')
    if not G.rel.grid:
      return                              # 'auto' only and no spot yet: the course-wide start search alone
    if G.get('force') is not None:        # (2) a grid pose with a clearly higher share than the start search's
      G.acc, G.acc_t, G.acc_share = G.force[0], now, G.force[1]
      G.force = None
    if G.acc is not None and G.rel.still_since is not None and G.acc_t >= G.rel.still_since:
      th_ = getattr(self, 'start_thread', None)
      if th_ is not None and th_.is_alive():
        return                            # (2) a course-wide start search runs: its result first (compared above when it is in)
      pose = G.acc
      G.acc = None
      lvp = getattr(self, 'last_valid_pose', None)
      if self.carpv.started and not lost_ and lvp is not None and \
         float(np.hypot(lvp[0] - pose[0], lvp[1] - pose[1])) < 0.3 and abs(float(np.arctan2(np.sin(lvp[2] - pose[2]), np.cos(lvp[2] - pose[2])))) < 0.2:
        G.carried = False
        self.get_logger().info(f'[race] grid prior: the PF pose is confirmed (x {pose[0]:.2f} y {pose[1]:.2f})')
        return
      self.start_gen = getattr(self, 'start_gen', 0) + 1     # a course-wide start search still running is discarded
      with self.loc_lock:
        loc = self.carpv.loc
        loc.reset(np.asarray(pose, float), self.odom_pose)
        for k_, v_ in (('ms_hist', []), ('ms_path', 0.0), ('ms_bad', 0), ('ms_n', 0), ('rec', None), ('track', [])):
          if hasattr(loc, k_):
            setattr(loc, k_, v_)
        loc.valid = True
        self.carpv.hyps = None
        note = self.carpv.orient(self.carpv.ref_pose(pose))
        self.carpv.started, self.carpv.was_valid = True, True
        with self.loc_cv:
          self.loc_job, self.loc_result = None, None
          self.sh, self.sh_last = None, None
      self.resetHistories()
      self.lost_since, self.pose_hint = None, None
      self.last_valid_pose = (float(pose[0]), float(pose[1]), float(pose[2]))
      G.carried = False
      G.n_acc += 1
      lv = G.rel.last or {}
      b = lv.get('best') or {}
      self.loc_fix = dict(t=now, src='grid', share=float(b.get('share', 0.0) or 0.0), pose=tuple(float(q) for q in pose))
      self.get_logger().warn(f"[race] GRID: pose x {pose[0]:.2f} y {pose[1]:.2f} yaw {np.degrees(pose[2]):.0f} deg "
                             f"(s {G.rel.gs.course_s(pose):.1f}), share {b.get('share', float('nan')):.2f}, {lv.get('tier', '-')} tier, "
                             f"{G.rel.n_search} searches, standing {st:.1f} s" + (f'; {note}' if note else ''))
      return
    with G.lock:
      due = G.rel.due(now) and (G.thread is None or not G.thread.is_alive())
    if due:
      G.thread = threading.Thread(target=self.raceGridSearch, args=(ranges.copy(), angles, now), daemon=True)
      G.thread.start()

  def raceGridSearch(self, ranges, angles, t_scan):
    G = self.race.grid
    try:
      t0 = time.monotonic()
      with G.lock:
        win = G.rel.next_window()
      op = G.rel.open_share(ranges)
      hyps = G.rel.gs.search(ranges, angles, window=win, stop=lambda: G.launched) if op >= G.rel.c['open_min'] else []
      with G.lock:
        pose = G.rel.add(time.monotonic(), hyps, t_scan, open_share=op, local=win is not None, ms=1e3 * (time.monotonic() - t0))
        if pose is not None and G.rel.still_since is not None and t_scan >= G.rel.still_since:
          G.acc, G.acc_t = np.asarray(pose, float), t_scan
          G.acc_share = float(((G.rel.last or {}).get('best') or {}).get('share', 0.0) or 0.0)
    except Exception as e:                # noqa: BLE001 (never kill the node from this thread)
      self.get_logger().error(f'[race] grid search failed: {e!r}', throttle_duration_sec=2.0)

  def raceStep(self, scan_msg, teleop_active):
    '''race mode, every scan before the policy: True = holding (a zero command was published; skip the policy)'''
    R = self.race
    now = time.monotonic()
    ranges = np.asarray(scan_msg.ranges, np.float64)
    v = float(self.odom_speed or 0.0)
    if R.get('grid') is not None and not R.grid.launched and R.state == 'drive':
      try:
        self.raceGridStep(scan_msg, teleop_active, now, ranges, v)
      except Exception as e:              # noqa: BLE001
        self.get_logger().error(f'[race] grid prior failed: {e!r}', throttle_duration_sec=2.0)
    if R.state == 'drive':
      if self.carpv.started:
        R.armed = True                # the first start pose was found (by the normal start search)
      if teleop_active or not R.armed:
        R.det.reset()
        return False
      near_, front_ = False, None
      nr_ = float(R.det.c.get('near_r', 0.0))   # (12/17 P48, car 0853 false 'frozen' holds while trailing) race_stuck near_r: see race_mode
      if float(R.det.c.get('push_gap', 0.0)) > 0 or nr_ > 0:
        a_ = float(scan_msg.angle_min) + float(scan_msg.angle_increment) * np.arange(len(ranges))
        own_ = (a_ >= np.radians(-132.0)) & (a_ <= np.radians(-48.0))
        fm_ = (np.abs(a_) <= np.radians(100.0)) & ~own_ & (ranges > 0.05)
        if float(R.det.c.get('push_gap', 0.0)) > 0:
          near_ = bool(np.any(fm_ & (ranges < float(self.get_parameter('race_push_r').value))))
        if nr_ > 0:
          rf_ = ranges[fm_ & np.isfinite(ranges)]
          front_ = float(rf_.min()) if rf_.size else 99.0     # the nearest return in the front +-100 deg (outside the own car)
      why = R.det.update(now, ranges, v, R.last_cmd, near_, front_)
      if why is not None and why.startswith('pushing'):
        self.race_push_n = getattr(self, 'race_push_n', 0) + 1
      if why is None and R.get('lr') is not None:
        why = self.raceLastResortCheck(ranges, scan_msg, now)
      if why is None and R.get('rejected') and R.n_restart and now - R.t_restart > 20.0:
        R.rejected = []               # drove 20 s since the restart: earlier rejected places count again
        with R.lock:
          R.rel.rejected = []
      if self.lost_since is None and self.carpv.started:
        R.dsv, R.dsv_t = 0.0, now     # metres driven since the last valid pose (the prior radius grows by it)
      else:
        R.dsv = R.get('dsv', 0.0) + abs(v) * min(max(now - (R.get('dsv_t') or now), 0.0), 0.1)
        R.dsv_t = now
      lh = float(self.get_parameter('race_lost_hold').value or 0.0)
      if why is None and lh > 0:
        lost = self.lost_since is not None or not self.carpv.started
        if lost and abs(v) < 0.3:
          R.lost_t0 = R.get('lost_t0') or now
          if now - R.lost_t0 > lh:
            why = f'localization lost while standing ({lh:.1f} s)'
        else:
          R.lost_t0 = None
      if why is None:
        if R.retries and now - R.t_restart > 10.0:
          R.retries = 0               # drove 10 s after an in-place restart: the next crash may retry again
        return False
      R.state, R.why, R.t0, R.carried, R.crash_scan, R.accepted, R.lost_t0 = 'hold', why, now, False, ranges.copy(), None, None
      R.acc_log = None                  # (12/17 edge-case audit) the first accepted pose of this hold is logged at once
      R.n_hold += 1
      R.push_wait_log = False
      # (12/16 17:35, P19: the 1714 HOLD cut 3 -> 0 m/s at once -> VESC fault 4) the ramp starts at the command, cut only down to
      # the highest wheel speed of the last 0.4 s + 0.5 m/s (the VESC is never asked to brake at the switch; stuck at a wall:
      # ~1.5 m/s, not the 4 m/s the policy asked for -> less pushing), then falls at race_hold_decel (2 m/s^2)
      wheel = max([max(v, 0.0)] + [x for _, x in R.det.vs])
      R.out, R.last_t = min(float(R.last_cmd), wheel + 0.5), now
      lvp = getattr(self, 'last_valid_pose', None)
      anchors = self.raceAnchors(lvp)
      if R.get('lr') is not None:         # (21:20) a crash / stuck during a last-resort start: that place was wrong too
        lr_ = R.lr
        R.rejected = list(R.get('rejected') or []) + [lr_['pose']]
        with R.lock:
          R.rel.rejected = list(R.rejected)
        R.lr_abort, R.lr = (lr_['prior'], lr_['anchors'], lr_['extra']), None
        self.get_logger().warn('[race] hold during a LAST-RESORT start: that place is excluded')
      if R.get('lr_abort') is not None:   # (21:20) the last-resort pose was wrong: the crash place of the hold before stays
        lvp, anchors, R.dsv = R.lr_abort[0], R.lr_abort[1], R.lr_abort[2]
        R.lr_abort = None
      with R.lock:
        R.rel.reset(prior=lvp, prior_extra=R.get('dsv', 0.0), anchors=anchors)   # marshals put the car back near the crash
        R.rel.carried = False             # (12/17) the weak prior start only after the car was carried
      R.anchors = anchors
      self.get_logger().warn(f'[race] HOLD {R.n_hold}: {why} -> speed 0, searching the pose while the car stands; crash place '
                             + (' / '.join(f'({q[0]:.2f}, {q[1]:.2f})' for q in anchors) or '-')
                             + f' (window {-R.rel.c["crash_back"]:.1f} .. +{R.rel.c["crash_fwd"] + R.rel.crash_extra:.1f} m of race-line progress)')
    # ---- HOLD: speed ramped to 0 (race_hold_decel, see above), steering 0, published every scan (the watchdog stays armed)
    dt = min(max(now - (R.last_t or now), 0.0), 0.1)
    R.last_t = now
    R.out = max(0.0, R.out - float(self.get_parameter('race_hold_decel').value) * dt)
    msg = AckermannDriveStamped()
    msg.header.stamp = scan_msg.header.stamp
    msg.drive.speed, msg.drive.steering_angle = float(R.out), 0.0
    self.drive_pub.publish(msg)
    R.last_cmd = float(R.out)
    self.resetHistories()
    from utils.race_mode import scan_moved
    if not R.carried and scan_moved(R.crash_scan, ranges) > 0.5:
      R.carried = True
      with R.lock:                    # a pose accepted before the car was moved belongs to the old place
        R.rel.reset(prior=R.rel.prior, prior_extra=R.rel.prior_rad - R.rel.c['prior_r'], anchors=R.get('anchors'))
        R.rel.carried = True
        R.accepted = None
      self.get_logger().warn('[race] the car was moved (scan changed): waiting until it stands')
    angles = scan_msg.angle_min + np.arange(len(ranges)) * scan_msg.angle_increment
    with R.lock:
      standing = R.rel.still(now, ranges, v, angles)
      if standing <= 0.0:
        R.accepted = None
      due = R.rel.due(now) and (R.thread is None or not R.thread.is_alive())
    if due:
      R.thread = threading.Thread(target=self.raceSearch, args=(ranges.copy(), angles, now), daemon=True)
      R.thread.start()
    bw_ = getattr(R.rel, 'backwards', None)
    if bw_ is not None and now - R.get('bw_log_t', -1e9) > 3.0 and R.rel.still_since is not None and bw_[0] >= R.rel.still_since:
      R.bw_log_t = now                    # (12/17) the reversed window pass fits: the car stands backwards (never accepted)
      try:
        off_ = abs(np.degrees(float(R.rel.gs.course_error(bw_[1])[1])))
      except Exception:                   # noqa: BLE001 (log only)
        off_ = float('nan')
      self.get_logger().warn(f'[race] put down backwards (heading off by {off_:.0f} deg): turn the car to the race direction '
                             f'(fits at x {bw_[1][0]:.2f} y {bw_[1][1]:.2f} heading {np.degrees(bw_[1][2]):.0f} deg)')
    if now - R.log_t > 1.0:
      R.log_t = now
      lv = R.rel.last or {}
      ms = ' / '.join(f'{k[0].upper()} {v:.0f}' for k, v in sorted(R.rel.ms.items()))
      self.get_logger().info(f"[race] holding {now - R.t0:.1f} s, standing {standing:.1f} s, moved {int(R.carried)}, "
                             f"searches {R.rel.n_search} ({ms or '-'} ms), last {lv.get('kind', '-')}: {lv.get('why', '-')}; "
                             f"crash tier: {getattr(R.rel, 'crash_last', None) or '-'}")
    acc = R.accepted
    if acc is not None and (R.rel.still_since is None or R.get('acc_t', now) < R.rel.still_since):
      # (12/16 22:00) the accepted pose belongs to this standing (Relocator.still: carried = motion > 6 cm / 2.5 deg by
      # scan-to-scan ICP; people, hands or a nudge around the standing car do not drop it)
      R.accepted = acc = None         # the scene changed since the accepted scan: search again
      R.acc_log = None
      self.get_logger().info('[race] accepted pose dropped: the car moved since that scan (searching again)')
    if acc is not None and R.get('acc_log') is not acc and (R.get('acc_log') is None or now - R.get('acc_log_t', -1e9) >= 5.0):
      # (12/17 edge-case audit, car 0720 HOLD 2: 11 s nose-in at a wall, 'prior ok' in the 1-s lines but no restart -- the prior tier
      # needs pt_n passes IN A ROW and the passes in between failed 'lead 0.01-0.05') a line per accepted pose (<= 1 per 5 s): when / why
      R.acc_log, R.acc_log_t = acc, now
      lv_ = R.rel.last or {}
      ip_ = not R.carried and (R.why.startswith('wheels') or R.why.startswith('driving') or R.why.startswith('pushing'))
      rr_ = int(self.get_parameter('race_retries').value)
      if teleop_active:
        eta_ = 'held by the keyboard'
      elif ip_ and R.retries >= rr_:
        eta_ = f'no in-place retry left ({R.retries}/{rr_} used, < 10 s since the last one): restarts only after the car is moved'
      elif ip_:
        eta_ = (f"in-place restart in {max(0.0, float(self.get_parameter('race_retry_s').value) - (now - R.t0)):.1f} s"
                + (' (front blocked: waits for a clear corridor)' if R.why.startswith('pushing') else ''))
      else:
        eta_ = f"restart in {max(0.0, float(self.get_parameter('race_min_hold').value) - (now - R.t0)):.1f} s"
      self.get_logger().warn(f"[race] pose accepted after {now - R.t0:.1f} s holding ({lv_.get('tier', '-')} tier: {lv_.get('why', '-')}): "
                             f"x {acc[0]:.2f} y {acc[1]:.2f} yaw {np.degrees(acc[2]):.0f} deg, standing {standing:.1f} s, "
                             f"moved {int(R.carried)} -> {eta_}")
    if acc is None or teleop_active or now - R.t0 < float(self.get_parameter('race_min_hold').value):
      return True
    # (12/17 Codex r194 6.4) 'pushing a wall' (race_stuck push_gap) is a stuck reason like 'wheels' / 'driving': in-place retry delay
    #   and count apply; and the car pushed a WALL: in place it restarts only once the corridor ahead is clear (raceFrontClear)
    in_place = not R.carried and (R.why.startswith('wheels') or R.why.startswith('driving') or R.why.startswith('pushing'))
    if in_place:
      rcs_ = float(self.get_parameter('race_retry_clear_s').value or 0.0)
      early_ = rcs_ > 0 and now - R.t0 >= rcs_ and R.why.startswith('driving') and self.raceFrontClear(ranges, scan_msg)
      if (now - R.t0 < float(self.get_parameter('race_retry_s').value) and not early_) \
         or R.retries >= int(self.get_parameter('race_retries').value):
        return True
      if R.why.startswith('pushing') and not self.raceFrontClear(ranges, scan_msg):
        if not R.get('push_wait_log'):
          R.push_wait_log = True
          self.get_logger().warn('[race] pushed a wall and not moved: no in-place retry while the corridor ahead is blocked')
        return True
      R.retries += 1
    self.raceRestart(acc, scan_msg, now)
    return True

  def raceAnchors(self, lvp):
    '''(12/16 21:00) crash-place anchors for the crash tier: the last valid pose; when the last pose that agreed with the wheel
    odometry for 0.5 s (dead-reckoned to the last valid pose's odometry) is > 1 m from it (the pose stepped before the loss,
    2002 t 124), that one too'''
    if lvp is None:
      return []
    out = [np.asarray(lvp, float)[:2]]
    try:
      lg, lvo = getattr(self, 'last_good', None), getattr(self, 'last_valid_odom', None)
      if lg is not None and lvo is not None:
        dr = np.asarray(self.carpv.propagate(lg[0], lg[1], lvo), float)
        if float(np.hypot(dr[0] - out[0][0], dr[1] - out[0][1])) > 1.0:
          out.append(dr[:2])
    except Exception as e:                # noqa: BLE001
      self.get_logger().error(f'[race] crash-place anchor: {e!r}', throttle_duration_sec=2.0)
    return out

  def rwgArm(self, why):
    W = self.__dict__.setdefault('rwg', dict(armed=False, drove=False, st0=None))
    if why == 'restart':
      W['free_m'], W['free_t'] = 0.0, None   # (P50b) a crash hold: no 'H2H stop' window until the car has driven freely again (rwgSoft)
    if float(self.get_parameter('race_wall_clear').value or 0.0) <= 0:
      return
    W.update(armed=True, why=why, p0=None, ok_n=0, warned=False, c_ref=None, blk0=None, esc_warned=False, soft=False, sw_n=0)

  def rwgSoft(self, W, now_t):
    '''(12/17 P50, race_wall_h2h) this standstill = a normal H2H stop: the H2H cap / STOP held the car when it came to rest, and it is
    localized, on the race line and aligned with it'''
    cfg_ = str(self.get_parameter('race_wall_h2h').value or '')
    W['ed'], W['ep'] = float('nan'), float('nan')
    if float(W.get('free_m', 1e9)) < 5.0:   # (P50b) a crash hold / automatic restart, and not 5 m driven at >= 2 m/s since: the old guard
      return False
    if not cfg_ or W.get('h2h_t') is None or W.get('st0') is None or not -1.0 <= W['h2h_t'] - W['st0']:
      return False
    lvp = getattr(self, 'last_valid_pose', None) if getattr(self.carpv.loc, 'valid', False) else None
    if lvp is None or self.carpv.hint is None:
      return False
    dm_, pm_ = (float(q) for q in cfg_.split(','))
    tp_ = self.carpv.tp
    i_ = int(self.carpv.hint) % int(tp_.n)
    h_ = float(tp_.heading[i_])
    dx_, dy_ = float(lvp[0]) - float(tp_.xy[i_][0]), float(lvp[1]) - float(tp_.xy[i_][1])
    ed_ = -np.sin(h_) * dx_ + np.cos(h_) * dy_
    ep_ = (float(lvp[2]) - h_ + np.pi) % (2 * np.pi) - np.pi
    W['ed'], W['ep'] = float(ed_), float(ep_)
    return bool(abs(ed_) < dm_ and abs(ep_) < pm_)

  def raceWallGuard(self, action, scan_msg, now_t, teleop_active):
    '''(12/17 v17b, Codex r194 6.5) see race_wall_clear; action = (steering [rad], speed [policy units]) about to be published'''
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    W = self.__dict__.setdefault('rwg', dict(armed=False, drove=False, st0=None))
    wheel = abs(float(self.odom_speed or 0.0))
    if teleop_active or self.odom_speed is None:
      W['st0'] = None
      return
    hc_ = getattr(self, 'h2h_vc', None)
    if getattr(self, 'h2h_stopped', False) or (hc_ is not None and float(hc_) <= 1.0):
      W['h2h_t'] = now_t                             # (P50) the H2H holds / stops the car now
    if wheel < 0.3:
      W['st0'] = W['st0'] if W.get('st0') is not None else now_t
      if W['drove'] and not W['armed'] and now_t - W['st0'] >= float(P('race_wall_stand')):
        self.rwgArm('standstill')
        if self.rwgSoft(W, now_t):
          W['soft'], W['why'] = True, 'H2H stop'
          self.race_wall_soft_n = getattr(self, 'race_wall_soft_n', 0) + 1
        elif str(P('race_wall_h2h') or ''):
          self.get_logger().info(f"[wall] guard window (standstill) starts, not an H2H stop on the line: H2H {now_t - W['h2h_t'] if W.get('h2h_t') else -1.0:.1f} s "
                                 f"ago, {W.get('ed', float('nan')):+.2f} m / {W.get('ep', float('nan')):+.2f} rad from the line")
    else:
      W['st0'] = None
    if wheel >= 1.0:
      W['drove'] = True
    if W.get('free_m') is not None and W['free_m'] < 5.0:
      if wheel >= 2.0 and not W['armed']:
        W['free_m'] += wheel * min(max(now_t - (W.get('free_t') or now_t), 0.0), 0.1)
      W['free_t'] = now_t
    if not W['armed']:
      return
    lvp = getattr(self, 'last_valid_pose', None) if getattr(self.carpv.loc, 'valid', False) else None
    if W.get('p0') is None and lvp is not None:
      W['p0'] = lvp
    xr, xf, hw = (float(q) for q in str(P('race_wall_body')).split(','))
    xa, wb, look = float(P('race_wall_axle')), float(P('race_wall_wb')), float(P('race_wall_look'))
    r = np.asarray(scan_msg.ranges, float)[::2]
    a = (scan_msg.angle_min + np.arange(len(scan_msg.ranges)) * scan_msg.angle_increment)[::2]
    q = np.isfinite(r) & (r > 0.05) & (r < look + 1.0)
    px = float(P('laser_x')) + r[q] * np.cos(a[q])
    py = r[q] * np.sin(a[q])
    inside = (px > xr) & (px < xf) & (np.abs(py) < hw)
    px, py = px[~inside], py[~inside]

    def clear_at(bx, by, th):                     # body at base (bx, by), heading th -> clearance to the points
      c_, s_ = np.cos(th), np.sin(th)
      dx, dy = px - bx, py - by
      lx, ly = c_ * dx + s_ * dy, -s_ * dx + c_ * dy
      ex = np.maximum(np.maximum(xr - lx, lx - xf), 0.0)
      ey = np.maximum(np.abs(ly) - hw, 0.0)
      return float(np.min(np.hypot(ex, ey))) if len(lx) else np.inf

    def sweep(delta):
      k = np.tan(delta) / wb
      cl = np.inf
      for sk in np.arange(0.1, look + 1e-6, 0.1):
        if abs(k) < 1e-6:
          ax_, ay_, th = xa + sk, 0.0, 0.0
        else:
          th = k * sk
          ax_, ay_ = xa + np.sin(th) / k, (1.0 - np.cos(th)) / k
        bx, by = ax_ - xa * np.cos(th), ay_ - xa * np.sin(th)
        cl = min(cl, clear_at(bx, by, th))
      return cl
    c0 = clear_at(0.0, 0.0, 0.0)
    wc = float(P('race_wall_clear'))
    # reference = the clearance when the window was armed, raised as the car gets away (no creeping 1 cm per scan toward the wall);
    # already closer than that (slip / model error): at least not closer than now
    W['c_ref'] = c0 if W.get('c_ref') is None else max(float(W['c_ref']), c0)
    thr = min(wc, float(W['c_ref']) - 0.01)
    if c0 < thr:
      thr = c0 - 0.005
    d0 = float(action[0])
    near = c0 < float(P('race_wall_near'))
    changed, blocked = False, False
    if not (near and float(action[1]) > 0.0):
      W['blk0'] = None
    if near and float(action[1]) > 0.0:
      if sweep(d0) < thr:
        ms_ = float(self.args.max_steer)
        cands = sorted(np.linspace(-ms_, ms_, 13), key=lambda d: abs(d - d0))
        sw_ = {d: sweep(d) for d in cands}
        ok_ = [d for d in cands if sw_[d] >= thr]
        if ok_:
          action[0] = float(ok_[0])
          changed = True
          W['blk0'] = None
        else:
          W['blk0'] = now_t if W.get('blk0') is None else W['blk0']
          bt_ = float(P('race_wall_block_t'))
          if bt_ > 0.0 and now_t - float(W['blk0']) >= bt_:
            action[0] = float(max(cands, key=lambda d: sw_[d]))     # the least bad arc, slowly (below)
            changed = True
            self.race_wall_esc_n = getattr(self, 'race_wall_esc_n', 0) + 1
            if not W.get('esc_warned'):
              W['esc_warned'] = True
              self.get_logger().warn(f'[wall] guard blocked {now_t - float(W["blk0"]):.1f} s: taking the widest arc '
                                     f'{float(action[0]):+.2f} rad (clearance {sw_[action[0]]:.2f} m) at <= {float(P("race_wall_v")):.1f} m/s')
          else:
            blocked = True
      else:
        W['blk0'] = None
    if blocked:
      action[1] = 0.0
      self.race_wall_hold_n = getattr(self, 'race_wall_hold_n', 0) + 1
    elif (near and not W.get('soft')) or changed:
      vmax = float(self.car_to_policy_speed(float(P('race_wall_v'))))
      if wheel < 0.3 and self.kick_cfg:
        vmax = max(vmax, float(self.kick_cfg['speed']))
      action[1] = min(float(action[1]), vmax)
    if changed or blocked:
      self.race_wall_n = getattr(self, 'race_wall_n', 0) + 1
      if not W.get('warned'):
        W['warned'] = True
        self.get_logger().warn(f"[wall] guard ({W.get('why')}): body {c0:.2f} m from a return, steering {d0:+.2f} -> "
                               + ('BLOCKED: speed 0' if blocked else f"{float(action[0]):+.2f} rad, <= {float(P('race_wall_v')):.1f} m/s"))
    if W.get('soft'):                                # (P50) rolling with the commanded arc clear: the window is over
      W['sw_n'] = W.get('sw_n', 0) + 1 if (wheel >= 0.8 and float(action[1]) > 0.0 and not changed and not blocked) else 0
      if W['sw_n'] >= 3:
        W['armed'] = False
        self.get_logger().info(f"[wall] guard window (H2H stop) ends: rolling {wheel:.1f} m/s, the arc is clear (body {c0:.2f} m from a "
                               f"return, {W.get('ed', 0.0):+.2f} m / {W.get('ep', 0.0):+.2f} rad from the line at the stop)")
        return
    W['ok_n'] = W.get('ok_n', 0) + 1 if not near else 0
    moved = (float(np.hypot(lvp[0] - W['p0'][0], lvp[1] - W['p0'][1])) if (lvp is not None and W.get('p0') is not None) else 0.0)
    if moved >= float(P('race_wall_m')) and W['ok_n'] >= 5:
      W['armed'] = False
      if W.get('free_m') is not None:
        W['free_m'] = 5.0                    # (r208 no. 5) the crash guard ended clear of the wall: the next H2H stop is a normal one again
      self.get_logger().info(f"[wall] guard window ({W.get('why')}) ends after {moved:.1f} m")

  def raceFrontClear(self, ranges, scan_msg, length=None, half=None):
    '''(12/17 Codex r194 6.5) the car's swept corridor straight ahead is free of returns: no beam ends inside the box
    x in (front bumper, front bumper + race_wall_front], |y| <= half body width + race_wall_side (laser frame; the laser sits
    laser_x ahead of the base; body 0.36 m ahead / 0.15 m to the side of the base)'''
    try:
      L_ = float(self.get_parameter('race_wall_front').value) if length is None else float(length)
      h_ = 0.15 + float(self.get_parameter('race_wall_side').value) if half is None else float(half)
      r = np.asarray(ranges, float)
      a = scan_msg.angle_min + np.arange(len(r)) * scan_msg.angle_increment
      x0 = 0.36 - float(self.get_parameter('laser_x').value)
      ok = np.isfinite(r) & (r > 0.05)
      x, y = r * np.cos(a), r * np.sin(a)
      return not bool((ok & (x > x0 - 0.02) & (x < x0 + L_) & (np.abs(y) <= h_)).any())
    except Exception:                     # noqa: BLE001
      return False

  def raceSearchNice(self):
    '''(12/16 23:20) the hold ended (restart / click) while a global search still runs: it stops at its next check (one coarse
    chunk or one ICP seed, stop() = not in the hold), and until then it runs at nice 10 so it cannot take CPU from the control loop of
    the moving car. During the hold itself it keeps the normal priority (nice 10 made a window pass as slow as a full one on the car)'''
    th_ = getattr(self.race, 'thread', None)
    if th_ is not None and th_.is_alive() and getattr(th_, 'native_id', None):
      try:
        os.setpriority(os.PRIO_PROCESS, th_.native_id, 10)
      except Exception:                   # noqa: BLE001
        pass

  def raceSearch(self, ranges, angles, t_scan):
    '''background: one global search; an accepted pose is stored for raceStep'''
    try:
      t0 = time.monotonic()
      # (12/16 22:00) no lower priority any more: during the HOLD this search is the only real work (the control loop only
      # publishes 0; the PF and the H2H detection are idle), and stop() frees the CPU at the restart. nice 10 made a window pass
      # take as long as a full one on the car (2130: L 708 / G 724 ms; PC 45 / 98 ms)
      with self.race.lock:
        win = self.race.rel.next_window()   # (12/16 21:00) crash tier: window and full passes alternate (relocalize.Relocator)
      op = self.race.rel.open_share(ranges)
      R_ = self.race
      hyps = R_.rel.gs.search(ranges, angles, window=win, stop=lambda: R_.state != 'hold') \
          if op >= R_.rel.c['open_min'] else []
      slow = float(os.environ.get('RACE_SEARCH_SLOW', '1') or 1)   # sim only: emulate a slower CPU (Jetson)
      if slow > 1:
        time.sleep((slow - 1) * (time.monotonic() - t0))
      with self.race.lock:
        pose = self.race.rel.add(time.monotonic(), hyps, t_scan, open_share=op, local=win is not None,
                                 ms=1e3 * (time.monotonic() - t0))
        if pose is not None and self.race.rel.still_since is not None and t_scan >= self.race.rel.still_since:
          self.race.accepted, self.race.acc_scan, self.race.acc_t = np.asarray(pose, float), ranges, t_scan
    except Exception as e:                # noqa: BLE001 (never kill the node from this thread)
      self.get_logger().error(f'[race] search failed: {e!r}', throttle_duration_sec=2.0)

  def raceRestart(self, pose, scan_msg, now):
    '''accepted pose: the localization restarts there; everything that carries history is reset'''
    R = self.race
    b = (R.rel.last or {}).get('best') or {}
    self.start_gen = getattr(self, 'start_gen', 0) + 1     # (r174 D5) a start search still running is discarded
    with self.loc_lock:
      loc = self.carpv.loc
      loc.reset(np.asarray(pose, float), self.odom_pose)
      for k_, v_ in (('ms_hist', []), ('ms_path', 0.0), ('ms_bad', 0), ('ms_n', 0), ('rec', None), ('track', [])):
        if hasattr(loc, k_):
          setattr(loc, k_, v_)
      loc.valid = True
      self.carpv.hyps = None
      note = self.carpv.orient(self.carpv.ref_pose(pose))
      self.carpv.started, self.carpv.was_valid = True, True
      with self.loc_cv:
        self.loc_job, self.loc_result = None, None
        self.sh, self.sh_last = None, None      # (P20) a held pose from before the restart must not override it
    self.resetHistories()
    self.lost_since, self.pose_hint = None, None
    self.last_valid_pose = (float(pose[0]), float(pose[1]), float(pose[2]))
    self.reloc_k, self.reloc_active = 0, False
    self.prev_speed_cmd, self.prev_cmd_time, self.prev_speed_rate = None, None, 0.0
    self.braking, self.brake_since = False, -1e9
    self.start_block_t0, self.start_block_warned, self.start_block_first, self.start_last_block = None, False, None, -1e9
    self.rs_dist, self.tc_latch, self.pps_latch = 0.0, False, False
    self.h2h_stopped, self.h2h_go_since, self.h2h_stop_lost_t0 = False, None, None
    self.h2h_vc_prev, self.h2h_vc, self.tc_vc, self.h2h_mode_prev = None, None, None, None
    self.h2h_pose, self.pc_pose, self.enc_t = None, None, -1e9
    if self.h2h is not None:
      st_ = scan_msg.header.stamp
      self.h2h.reset()
      self.h2h.last_det, self.h2h.det_used = None, None
      self.h2h.det_floor = float(st_) if isinstance(st_, (int, float)) else st_.sec + 1e-9 * st_.nanosec
    if self.ptk is not None and hasattr(self.ptk, 'reset'):
      self.ptk.reset()
    R.det.reset()
    R.state, R.accepted, R.t_restart = 'drive', None, now
    self.raceSearchNice()
    R.rs_odom = None if self.odom_pose is None else tuple(self.odom_pose)   # (12/16 20:45) gentle restart (race_restart_cap)
    self.rr_dist = 0.0                    # (12/17 P54) race_restart_pp
    self.rwgArm('restart')                # (12/17 v17b) wall guard after an automatic restart (race_wall_clear)
    self.sgArm('restart')                 # (12/17 P41) start gate hysteresis (race_start_gate)
    gg_ = getattr(self, 'gg', None)
    if gg_ is not None and gg_.get('drove'):  # (12/17 grip guard H) an automatic restart after driving (not the `r` launch)
      gg_['h_arm'], gg_['h_t0'], gg_['sw'], gg_['h_why'], gg_['h_launch'] = True, None, deque(), 'race restart', False
    R.lost_slow_v0 = None
    R.lr = None
    R.rs_clear_warned = False
    tier_ = (R.rel.last or {}).get('tier')
    if tier_ in ('last resort', 'prior weak'):
      R.lr = dict(pose=tuple(float(q) for q in pose), odom=None if self.odom_pose is None else tuple(self.odom_pose), bad_t=None,
                  prior=None if R.rel.prior is None else tuple(R.rel.prior), anchors=list(R.get('anchors') or []),
                  extra=R.rel.prior_rad - R.rel.c['prior_r'], weak=tier_ == 'prior weak')
    if tier_ == 'prior weak':
      wc_ = float(self.get_parameter('race_weak_cap').value or 0.0) or float(self.get_parameter('race_lr_cap').value)
      self.get_logger().warn(f"[race] WEAK PRIOR start after {now - R.t0:.1f} s: best crash-place pose x {pose[0]:.2f} y {pose[1]:.2f} "
                             f"yaw {np.degrees(pose[2]):.0f} deg, share {b.get('share', float('nan')):.2f}; at most {wc_:.1f} m/s, "
                             f"the PF corrects it on the move, aborted if the scan stops fitting")
    elif tier_ == 'last resort':
      self.get_logger().warn(f"[race] LAST-RESORT start after {now - R.t0:.1f} s (no pose accepted in "
                             f"{now - (R.rel.still_since or now):.0f} s standing): best place x {pose[0]:.2f} y {pose[1]:.2f} "
                             f"yaw {np.degrees(pose[2]):.0f} deg, share {b.get('share', float('nan')):.2f}, {(R.rel.last or {}).get('why')}"
                             f"; at most {float(self.get_parameter('race_lr_cap').value):.1f} m/s, aborted if the scan stops fitting")
    R.n_restart += 1
    self.get_logger().warn(f"[race] RESTART {R.n_restart} after {now - R.t0:.1f} s ({R.why}; moved {int(R.carried)}): pose x {pose[0]:.2f} "
                           f"y {pose[1]:.2f} yaw {np.degrees(pose[2]):.0f} deg, share {b.get('share', float('nan')):.2f}, "
                           f"lead {b.get('lead', float('nan')):.2f}, {R.rel.n_search} searches, "
                           f"{(R.rel.last or {}).get('tier', '-')} tier ({(R.rel.last or {}).get('why', '-')}), "
                           f"standing {now - (R.rel.still_since or now):.1f} s"
                           + (f'; {note}' if note else ''))

  def raceLastResortCheck(self, ranges, scan_msg, now):
    '''(12/16 21:20) after a LAST-RESORT start: None = keep driving, else the hold reason (the place is rejected)'''
    R = self.race
    lr = R.lr
    # path length (wheel odometry), not the straight distance: in the loop a wrong start circled 9 m within 4 m of the start
    lr['path'] = lr.get('path', 0.0) + abs(float(self.odom_speed or 0.0)) * min(max(now - lr.get('t_chk', now), 0.0), 0.1)
    lr['t_chk'] = now
    moved = lr['path']
    if moved > float(self.get_parameter('race_lr_check').value):
      R.lr = None
      self.get_logger().warn(f'[race] last-resort pose kept: the scan fitted for {moved:.1f} m')
      return None
    bad = None
    if self.lost_since is not None:
      bad = 'the localization was lost'
    else:
      p_ = getattr(self, 'last_valid_pose', None)
      angles = scan_msg.angle_min + np.arange(len(ranges)) * scan_msg.angle_increment
      th = None if p_ is None else self.throughShare(ranges, angles, p_)
      if th is not None and th > float(self.get_parameter('race_lr_through').value):
        lr['bad_t'] = lr.get('bad_t') or now
        if now - lr['bad_t'] >= float(self.get_parameter('race_lr_t').value):
          bad = f'{th * 100:.0f} % of the beams through the map walls'
      else:
        lr['bad_t'] = None
    if bad is None:
      return None
    R.rejected = list(R.get('rejected') or []) + [lr['pose']]
    with R.lock:
      R.rel.rejected = list(R.rejected)
    R.lr_abort = (lr['prior'], lr['anchors'], lr['extra'])
    R.lr = None
    self.get_logger().warn(f'[race] LAST-RESORT start ABORTED after {moved:.1f} m: {bad} -> stop, hold, search again '
                           f'(that place excluded)')
    return f'last-resort pose wrong ({bad})'

  # ------------------------------------------------------------------ (12/16 22:50, Codex r186) optional single-section rules
  # ------------------------------------------------------------------ (12/17) hairpin + S controller (hsc_* parameters)
  def hscParse(self, course):
    '''hsc_* parameters -> controller state (raises on a malformed table: the node must not start with a broken controller)'''
    rows = [r for r in str(self.get_parameter('hsc_tab').value or '').split(';') if r.strip()]
    T = np.array([[float(q) for q in r.split(',')] for r in rows], float)
    if T.ndim != 2 or T.shape[1] != 7 or len(T) < 4 or np.any(np.diff(T[:, 0]) <= 0):
      raise RuntimeError('hsc_tab must be "s,d,v,u,vb,r,e;..." (7 fields) with >= 4 rows and increasing s')
    q = lambda k: [float(x) for x in str(self.get_parameter(k).value).replace(':', ',').split(',')]
    w0, w1 = q('hsc_win')
    bi, bo = q('hsc_blend')
    ke, kp, T_, kd, fbmax = q('hsc_gains')
    ab_e, ab_h = q('hsc_abort')
    en_e, en_h = q('hsc_entry')
    from utils.h2h.detect import CourseMap, Detector
    det = self.pc_det if self.pc_det is not None else Detector(CourseMap(course), float(self.get_parameter('laser_x').value),
                                                               {'align_iters': 4})
    sp = q('hsc_slow')
    H = dict(tab=T, win=(w0, w1), bi=bi, bo=bo, ke=ke, kp=kp, T=T_, kd=kd, fbmax=fbmax, ab_e=ab_e, ab_h=ab_h, en_e=en_e, en_h=en_h,
             det=det, align=bool(self.get_parameter('hsc_align').value), line=None, pose=None, t=-1e9, stamp=None, r=0.0, corr=None,
             aligned=False, fresh=False, clr=(np.inf, np.inf), latch=None, pas=None, passes=0, eng_passes=0, engaged=0, bad=0, step=0,
             s_prev=None, slow=(int(sp[0]), sp[1]))
    self.get_logger().warn(f'[hsc] HAIRPIN + S CONTROLLER s {w0:.1f}-{w1:.1f} ({len(T)} table rows s {T[0, 0]:.1f}-{T[-1, 0]:.1f}, speed x '
                           f'{float(self.get_parameter("hsc_vscale").value):.2f}, first {H["slow"][0]} passes x {H["slow"][1]:.2f}, '
                           f'gains e {ke} psi {kp} T {T_} r {kd} max {fbmax}, align {H["align"]})')
    return H

  def hscLine(self):
    '''course race line on a 2 cm grid around the window (position, smoothed tangent heading) for the continuous station'''
    H, tp = self.hsc, self.carpv.tp
    T = H['tab']
    ds = 0.02
    sg = np.arange(min(T[0, 0], H['win'][0]) - 1.5, max(T[-1, 0], H['win'][1]) + 1.5 + 1e-9, ds)
    xy = np.asarray(tp.xy, float)
    n, L = int(tp.n), float(tp.L)
    f = (sg % L) / float(tp.ds)
    i0 = np.floor(f).astype(int) % n
    a = (f - np.floor(f))[:, None]
    P = xy[i0] * (1.0 - a) + xy[(i0 + 1) % n] * a
    h = np.unwrap(np.arctan2(np.gradient(P[:, 1]), np.gradient(P[:, 0])))
    m = max(int(round(0.1 / ds)), 1)                     # the l1207 polyline's corners (0.1 m spacing) smoothed out
    h = np.convolve(np.pad(h, m, mode='edge'), np.ones(2 * m + 1) / (2 * m + 1), 'valid')
    H['line'] = dict(s=sg, xy=P, h=h, ds=ds)

  def hscProject(self, x, y, s_guess):
    '''continuous station on the course line near s_guess -> (s, lateral offset + left, tangent heading)'''
    ln = self.hsc['line']
    P, h, ds = ln['xy'], ln['h'], ln['ds']
    j0 = int(round((s_guess - ln['s'][0]) / ds))
    jj = np.clip(j0 + np.arange(-60, 61), 0, len(P) - 1)
    j = int(jj[np.argmin((P[jj, 0] - x) ** 2 + (P[jj, 1] - y) ** 2)])
    c, s_ = np.cos(h[j]), np.sin(h[j])
    along = c * (x - P[j, 0]) + s_ * (y - P[j, 1])
    lat = -s_ * (x - P[j, 0]) + c * (y - P[j, 1])
    return float(ln['s'][j] + along), float(lat), float(h[j] + along * (h[min(j + 1, len(h) - 1)] - h[max(j - 1, 0)]) / (2 * ds))

  def hscPose(self, ranges, angles, pose, valid, stamp):
    '''(localization step) scan-to-map aligned pose + measured yaw rate + body clearance (LiDAR and map) near the window'''
    H = self.hsc
    if not valid or pose is None or self.carpv.hint is None:
      H['pose'] = None
      return
    tp = self.carpv.tp
    s_h = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
    w0, w1 = H['win']
    if not (w0 - 1.5 <= s_h <= w1 + 0.5):
      H['pose'], H['corr'] = None, None
      return
    px, py, yw = (float(q) for q in pose[:3])
    det = H['det']
    r_ = np.asarray(ranges, float)
    a_r = np.asarray(angles, float)
    n_ = min(len(r_), len(a_r))
    r_, a_r = r_[:n_], a_r[:n_]
    t_now = time.monotonic()
    ok, fresh = not H['align'], not H['align']
    if H['align']:
      okr = np.isfinite(r_) & (r_ > 0.05) & (r_ < 6.0)
      xs, ys = (r_ * np.cos(a_r))[okr][::2], (r_ * np.sin(a_r))[okr][::2]
      lx, ly = px + det.laser_x * np.cos(yw), py + det.laser_x * np.sin(yw)
      T_, okA = det._align(xs, ys, lx, ly, yw)
      if okA:
        H['corr'] = (np.asarray(T_, float), t_now)
        ok = fresh = True
      elif H['corr'] is not None and t_now - H['corr'][1] <= float(self.get_parameter('hsc_align_hold').value):
        T_ = H['corr'][0]                                # a rejected alignment: the last correction, briefly
        ok = True
        H['held'] = H.get('held', 0) + 1
      if ok:
        yw = yw + float(T_[2])
        lx, ly = lx + float(T_[0]), ly + float(T_[1])
        px, py = lx - det.laser_x * np.cos(yw), ly - det.laser_x * np.sin(yw)
    if ok and H['pose'] is not None and 0.0 < t_now - H['t'] < 0.2:
      r_new = ((yw - H['pose'][2] + np.pi) % (2 * np.pi) - np.pi) / (t_now - H['t'])
      H['r'] = 0.5 * H['r'] + 0.5 * r_new
    elif ok:
      H['r'] = 0.0
    # body clearance (footprint 0.60 x 0.30 m, -0.35 .. +0.25 m from base_link): LiDAR returns (own box / self returns excluded) and
    # the map walls at the aligned pose
    lxb = float(det.laser_x)
    okc = np.isfinite(r_) & (r_ > 0.05) & (r_ < 1.5) & ~((a_r > np.radians(-135)) & (a_r < np.radians(-45)) & (r_ < 0.35))
    u_ = lxb + r_[okc] * np.cos(a_r[okc]) + 0.05
    v_ = r_[okc] * np.sin(a_r[okc])
    dl = np.hypot(np.maximum(np.abs(u_) - 0.30, 0.0), np.maximum(np.abs(v_) - 0.15, 0.0))
    dl = dl[dl > 0.005]
    cl_l = float(dl.min()) if len(dl) else np.inf
    H['pose'] = (px, py, yw) if ok else None
    H['t'], H['stamp'], H['aligned'], H['fresh'] = t_now, stamp, ok, fresh
    H['clr'] = (cl_l, self.hscMapClr(px, py, yw) if ok else np.nan)

  def hscMapClr(self, x, y, yw):
    '''footprint (0.60 x 0.30 m, -0.35 .. +0.25 m from base_link) to the course map walls [m] (EDT, 5 cm cells)'''
    bu = np.r_[np.linspace(-0.35, 0.25, 7), np.linspace(-0.35, 0.25, 7), -0.35, -0.35, 0.25, 0.25]
    bv = np.r_[np.full(7, 0.15), np.full(7, -0.15), 0.05, -0.05, 0.05, -0.05]
    c, s_ = np.cos(yw), np.sin(yw)
    return float(np.min(self.hsc['det'].cmap.dist(x + c * bu - s_ * bv, y + s_ * bu + c * bv)))

  def locFresh(self, preview, lost_for, age_lim):
    '''(12/17 P41) (fresh, why): this tick's preview is valid (published as 'map', not 'map_lost') and its PF result is not older
    than age_lim [s] (0 = the validity gate's loc_max_age only)'''
    if self.carpv is None or not self.carpv.started:
      return False, 'not localized'
    if preview is None or lost_for > 0.0 or self.lost_since is not None:
      return False, 'pose lost'
    ld_ = getattr(self, 'loc_diag', None)
    if age_lim > 0 and getattr(self, 'loc_async', False) and ld_ is not None and float(ld_[0]) > age_lim and \
       not (len(ld_) > 5 and ld_[5] == 'age_still' and self.sgStill()):
      return False, f'pose {float(ld_[0]) * 1e3:.0f} ms old'
    return True, ''

  def sgStill(self):
    '''(12/17 P44) race_start_gate_still (False when not declared)'''
    try:
      return bool(self.get_parameter('race_start_gate_still').value)
    except Exception:                    # noqa: BLE001
      return False

  def sgNew(self):
    return dict(armed=True, why='launch', h0=None, t_last=None, tripped=False, hold_t0=None, n=0, bad='', holds=[])

  def sgArm(self, why):
    '''(12/17 P41) a new start (race RESTART): the gate watches the pose again until the car drives'''
    G = self.__dict__.setdefault('sg', self.sgNew())
    G.update(armed=True, why=why, h0=None, t_last=None, tripped=False, hold_t0=None, n=0, launch=(why == 'launch'))

  def startGate(self, action, preview, lost_for, teleop_active, now_m):
    '''(12/17 P41, Codex r196) see race_start_gate. action = (steering, speed [policy units]) about to be published'''
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    G = self.__dict__.setdefault('sg', self.sgNew())
    if teleop_active and not (G['armed'] and G['why'] == 'launch'):
      G.update(armed=True, why='launch', tripped=False, hold_t0=None, n=0)   # the keyboard holds the car: the next start is an `r`
    need = float(P('race_start_gate') if G['why'] == 'launch' else P('race_start_gate_restart') or 0.0)
    ok_, why_ = self.locFresh(preview, lost_for, float(P('race_start_gate_age') or 0.0))
    if G['t_last'] is not None and now_m - G['t_last'] > 0.3:
      G['h0'] = None                      # no tick for > 0.3 s (stall / no preview): the valid run starts again (does not close the gate)
    G['t_last'] = now_m
    G['h0'] = (G['h0'] if G['h0'] is not None else now_m) if ok_ else None
    if ok_:
      G['ok_last'] = now_m                # (P47) the last tick with a valid, fresh pose
    if teleop_active:
      G['launch'] = True                  # (P47) an `r` launch is coming: race_launch_clear_max applies until the car drives
    elif abs(float(self.odom_speed or 0.0)) >= 0.5:
      G['launch'] = False
    if not ok_:
      G['bad'] = why_
    if not G['armed']:
      return
    if abs(float(self.odom_speed or 0.0)) >= 0.5 and not teleop_active:
      G.update(armed=False, tripped=False, hold_t0=None)             # the car drives: this start is done
      return
    if need <= 0.0:                       # a restart without its own hold: no blind command above the restart cap
      rc_ = float(P('race_restart_cap') or 0.0)
      if not ok_ and rc_ > 0 and not teleop_active and float(action[1]) > float(self.car_to_policy_speed(rc_)):
        action[1] = float(self.car_to_policy_speed(rc_))
        G['n'] += 1
      return
    if not ok_:
      G['tripped'] = True                 # one invalid / old pose closes the gate
    if G['tripped'] and G['h0'] is not None and now_m - G['h0'] >= need:
      G['tripped'] = False
      if G['hold_t0'] is not None:
        G['holds'].append((G['why'], now_m - G['hold_t0']))
        self.get_logger().warn(f"[race] start gate open after {now_m - G['hold_t0']:.1f} s held ({G['why']}): pose valid "
                               f"{need:.1f} s in a row ({G['n']} commands zeroed)")
        G['hold_t0'] = None
    if not G['tripped']:
      return
    if teleop_active:                     # the keyboard has the car (the mux ignores this node): no hold timer, but a 0 command,
      action[1] = 0.0                     # so the first command after the mux handover is 0 (0358: 7.18 m/s with the pose lost)
      return
    if G['hold_t0'] is None:
      G['hold_t0'], G['n'] = now_m, 0
      self.get_logger().warn(f"[race] start gate ({G['why']}): {G['bad']} -> no start until the pose is valid {need:.1f} s in a row")
    rec_ = float(P('race_start_gate_recent') or 0.0)
    if rec_ > 0 and G['why'] == 'launch' and abs(float(self.odom_speed or 0.0)) < 0.3 and G.get('ok_last') is not None \
       and now_m - float(G['ok_last']) <= rec_ and now_m - G['hold_t0'] >= float(P('race_start_gate_recent_max') or 0.0):
      # (12/17 P47) the pose was valid < race_start_gate_recent s ago and the car stands where it was: start now
      G['holds'].append((G['why'] + ' (recent pose)', now_m - G['hold_t0']))
      self.get_logger().warn(f"[race] start gate released after {now_m - G['hold_t0']:.1f} s held ({G['why']}): the pose was valid "
                             f"{now_m - float(G['ok_last']):.1f} s ago and the car stands ({G['bad']}; race_start_gate_recent)")
      G.update(armed=False, tripped=False, hold_t0=None)
      return
    if now_m - G['hold_t0'] > float(P('race_start_gate_max') or 0.0) > 0:
      G['holds'].append((G['why'] + ' (max)', now_m - G['hold_t0']))
      self.get_logger().error(f"[race] start gate released after {now_m - G['hold_t0']:.1f} s held: the pose is still not stable "
                              f"({G['bad']})")
      G.update(armed=False, tripped=False, hold_t0=None)
      return
    if float(action[1]) > 0.0:
      action[1] = 0.0
      G['n'] += 1
    self.zero_why.append(f"start gate ({G['bad']}; held {now_m - G['hold_t0']:.1f} s)")

  def lostHold(self, action, preview, lost_for, teleop_active, now_m):
    '''(12/17 P41) see lost_hold_win: inside the windows, while the preview is not settled (valid and not older than lost_hold_age for
    lost_hold_t s in a row) the command may not rise: ceiling = the last settled command, then the lowest command sent since'''
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    key_ = str(P('lost_hold_win') or '')
    if getattr(self, 'lh_key', None) != key_:
      self.lh_key, self.lh_n, self.lh_max, self.lh_h0, self.lh_ceil, self.lh_ref, self.lh_ref_t = key_, 0, 0.0, None, None, None, -1e9
      self.lh_w = [tuple(float(q) for q in w_.split(':')[:2]) for w_ in key_.split(',') if w_.strip()]
    ok_, why_ = self.locFresh(preview, lost_for, float(P('lost_hold_age') or 0.0))
    if not ok_:
      try:                                # (12/17 P45) stale-but-good PF result: not a loss for the hold (lost_hold_stale)
        st_ = float(P('lost_hold_stale') or 0.0)
        ld_ = getattr(self, 'loc_diag', None)
        if st_ > 0 and ld_ is not None and len(ld_) > 5 and ld_[5] in ('age', 'age_still') and int(ld_[1]) == 1 \
           and float(ld_[0]) <= st_ and float(ld_[4]) >= float(P('lost_hold_expl')):
          ok_ = True
      except Exception:                   # noqa: BLE001 (parameter not declared: old behaviour)
        pass
    if ok_:
      self.lh_h0 = self.lh_h0 if self.lh_h0 is not None else now_m
    else:
      self.lh_h0, self.lh_why = None, why_
    settled = ok_ and now_m - self.lh_h0 >= float(P('lost_hold_t') or 0.0)
    self.lh_fresh, self.lh_act = settled and not teleop_active, False
    if settled or teleop_active or self.lh_ref is None or now_m - self.lh_ref_t > 2.0 or self.carpv is None or self.carpv.hint is None:
      self.lh_ceil = None
      return
    s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
    if not any(a_ <= s_c <= b_ for a_, b_ in self.lh_w):
      self.lh_ceil = None
      return
    self.lh_act = True
    if self.lh_ceil is None:
      self.lh_ceil = self.lh_ref
    if float(action[1]) > self.lh_ceil + 1e-3:
      self.lh_n += 1
      self.lh_max = max(self.lh_max, float(action[1]) - self.lh_ceil)
      self.get_logger().info(f'[rule] lost hold: {getattr(self, "lh_why", "") or "not settled"} at s {s_c:.1f}: speed '
                             f'{float(action[1]):.2f} -> {self.lh_ceil:.2f} m/s (n {self.lh_n}, max -{self.lh_max:.2f})',
                             throttle_duration_sec=0.5)
      action[1] = self.lh_ceil

  def lostHoldPost(self, final, now_m):
    '''(12/17 P41) after the last speed stage (before the kick): the settled reference / the running minimum while holding'''
    if getattr(self, 'lh_fresh', False):
      self.lh_ref, self.lh_ref_t, self.lh_ceil = float(final), now_m, None
    elif getattr(self, 'lh_act', False) and self.lh_ceil is not None:
      self.lh_ceil = min(self.lh_ceil, float(final))

  def apexBlock(self, fb_now, teleop_active, lost_for, now_t):
    '''(12/17 P40) why the apex floor / rise must not act now ('' = clear): plain solo racing only'''
    if fb_now or teleop_active or lost_for > 0.0 or self.carpv is None or self.carpv.hint is None or self.odom_speed is None:
      return 'lost / fallback / teleop'
    hh = getattr(self, 'h2h', None)
    if hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT', 'STOP')):
      return 'h2h'
    if getattr(self, 'h2h_vc', None) is not None or getattr(self, 'tc_vc', None) is not None \
       or time.monotonic() - getattr(self, 'h2h_tc_seen_t', -1e9) < 1.0:
      return 'h2h recent'
    R_ = getattr(self, 'race', None)
    if R_ is not None and (R_.state != 'drive' or R_.get('rs_odom') is not None or R_.get('lr') is not None):
      return 'race hold / restart'
    if getattr(self, 'reloc_active', False) or getattr(self, 'zero_why', None) or getattr(self, 'start_block_t0', None) is not None:
      return 'relocation / start gate / stop'
    gg_ = getattr(self, 'gg', None)
    if gg_ is not None and (gg_.get('h_arm') or gg_.get('h_launch') or gg_.get('h_t0') is not None):
      return 'grip restart window'
    if now_t - self.vf['st_t'] < float(self.get_parameter('section_vf_stand').value):
      return 'standstill window'
    if abs(float(self.odom_speed)) < float(self.get_parameter('section_vf_wheel').value):
      return 'slow'
    if not self.abOn():
      return 'A/B arm A'
    return ''

  def apexShape(self, action, fb_now, teleop_active, lost_for, now_t, dt, cap):
    '''(12/17 P40, run 60) hairpin apex: command >= section_vfloor v, then the sent command rises <= section_rise a (both in race-line
    windows, car units); a summary line per pass: [rule] apex floor: raised N cmds, max +X'''
    V = self.vf
    if self.odom_speed is not None and abs(float(self.odom_speed)) < 0.3:
      V['st_t'] = now_t
    s_c = None
    if self.carpv is not None and self.carpv.hint is not None:
      s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
    inw = s_c is not None and any(a_ <= s_c <= b_ for a_, b_, _ in V['fl'] + V['ri'])
    if not inw:
      if V['inw'] and (V['n'] or V['rn'] or V['blocked']):
        V['laps'] += 1
        self.get_logger().info(f"[rule] apex floor: raised {V['n']} cmds, max +{V['mx']:.2f} m/s; rise limited {V['rn']} cmds, max "
                               f"-{V['rmx']:.2f} m/s, acted at s {V['sa']:.2f}..{V['sb']:.2f} (pass {V['laps']}"
                               f"{', blocked ' + str(V['blocked']) + ' (' + V['why'] + ')' if V['blocked'] else ''})")
      V.update(n=0, mx=0.0, rn=0, rmx=0.0, blocked=0, why='', sa=float('nan'), sb=float('nan'))
      V['inw'] = False
      return
    V['inw'] = True
    why = self.apexBlock(fb_now, teleop_active, lost_for, now_t)
    if why:
      V['blocked'] += 1
      V['why'] = why
      return
    u0 = float(self.policy_to_car_speed(float(action[1])))
    fl = max([v_ for a_, b_, v_ in V['fl'] if a_ <= s_c <= b_] or [0.0])
    if cap > 0:
      fl = min(fl, float(self.policy_to_car_speed(cap)))
    u = u0
    if fl > u:
      u = fl
      V['n'] += 1
      V['mx'] = max(V['mx'], fl - u0)
    ri = [r_ for a_, b_, r_ in V['ri'] if a_ <= s_c <= b_]
    if ri and self.prev_speed_cmd is not None:
      lim = float(self.policy_to_car_speed(float(self.prev_speed_cmd))) + min(ri) * dt
      if u > lim:
        V['rn'] += 1
        V['rmx'] = max(V['rmx'], u - lim)
        u = max(lim, min(u, fl) if fl > 0 else lim)  # the floor may still hold the command up (never below it)
    if u != u0:
      action[1] = float(self.car_to_policy_speed(u))
      V['sa'] = s_c if V.get('sa') != V.get('sa') or V.get('sa') is None else V['sa']
      V['sb'] = s_c

  def hscBlock(self, fb_now, teleop_active, lost_for):
    '''why the controller must not drive now ('' = clear)'''
    if fb_now or teleop_active or lost_for > 0.0:
      return 'lost / fallback / teleop'
    hh = getattr(self, 'h2h', None)
    if hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT')):
      return 'h2h'
    if getattr(self, 'h2h_vc', None) is not None or getattr(self, 'tc_vc', None) is not None \
       or time.monotonic() - getattr(self, 'h2h_tc_seen_t', -1e9) < 1.0:
      return 'h2h recent'
    R_ = getattr(self, 'race', None)
    if R_ is not None and (R_.state != 'drive' or R_.get('rs_odom') is not None or R_.get('lr') is not None):
      return 'race hold / restart'
    if getattr(self, 'reloc_active', False) or getattr(self, 'zero_why', None) or getattr(self, 'start_block_t0', None) is not None:
      return 'relocation / start gate / stop'
    if float(getattr(self, 'rs_dist', 1e9)) < float(self.get_parameter('restart_pp_dist').value) \
       and float(self.get_parameter('restart_pp_below').value or 0.0) > 0:
      return 'restart steering'
    if self.hold_pp_w > 0.0 or getattr(self, 'ptk_on', False):
      return 'tracker'
    if float(self.odom_speed) < float(self.get_parameter('hsc_vmin').value):
      return 'slow'
    if time.monotonic() - self.hsc.get('t_stand', -1e9) < float(self.get_parameter('hsc_stand').value):
      return 'standing lap'
    if not self.abOn():
      return f'A/B arm {getattr(self, "ab_arm", "-")} (base = 675)'
    return ''

  def hscStep(self, action, pol, cap, fb_now, teleop_active, lost_for, stamp):
    '''(12/17) hairpin + S controller: True = it drives this step (action changed in place, normalized like the policy's).
    Feedback law of Codex r188 s4.3: deviations actual - reference (offset d, body heading relative to the l1207 tangent e, yaw rate
    r), predicted over T with the reference's own yaw rate excluded; FF steering / speed command looked up v x hsc_phase ahead.'''
    H = self.hsc
    if self.carpv is None or self.carpv.hint is None or self.odom_speed is None:
      return False
    if float(self.odom_speed) < 0.3:
      H['t_stand'] = time.monotonic()                    # standing (start / restart): the next pass stays with the policy (hsc_stand)
    tp = self.carpv.tp
    s_h = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
    w0, w1 = H['win']
    if not (w0 - 0.3 <= s_h <= w1 + 0.3):
      if H['pas'] is not None:
        self.hscPassEnd()
      H['latch'], H['s_prev'] = None, None
      return False
    if H['line'] is None:
      self.hscLine()
    v = float(self.odom_speed)
    age = 0.0
    if not isinstance(stamp, (int, float)) or stamp > 1e9:          # the car: scan age on the node clock
      try:
        age = self.get_clock().now().nanoseconds * 1e-9 - float(stamp)
        age = age if -0.02 <= age <= 1.0 else 0.0
      except Exception:                                  # noqa: BLE001
        age = 0.0
    st_ = None
    if H['pose'] is not None and time.monotonic() - H['t'] < 0.2:
      x, y, yw = H['pose']
      r = float(np.clip(H['r'], -7.0 / max(v, 0.5), 7.0 / max(v, 0.5)))
      ta = max(age, 0.0)                                 # propagate to the command time (observation age)
      if ta > 0:
        x, y, yw = x + v * np.cos(yw) * ta, y + v * np.sin(yw) * ta, yw + r * ta
      xr, yr = x - 0.04 * np.cos(yw), y - 0.04 * np.sin(yw)        # table reference point (Codex r188: base_link - 0.04 m)
      s_c, d_c, h_c = self.hscProject(xr, yr, H['s_prev'] if H['s_prev'] is not None else s_h)
      H['s_prev'] = s_c
      st_ = (x, y, yw, r, s_c, d_c, h_c)
    s_now = st_[4] if st_ is not None else s_h
    if not (w0 <= s_now <= w1):
      if H['pas'] is not None and s_now > w1:
        self.hscPassEnd()
      return False
    if H['pas'] is None:
      H['pas'] = dict(t0=stamp, s0=s_now, rows=[], eng=0, why='', t48=None, t169=None)
      H['passes'] += 1
    P = H['pas']
    if P['t48'] is None and s_now >= 4.8:
      P['t48'] = stamp
    if P['t169'] is None and s_now >= 16.9:
      P['t169'] = stamp
    if H['latch']:
      return False
    why = self.hscBlock(fb_now, teleop_active, lost_for)
    if not why:
      if st_ is None:
        why = 'no pose'
      elif not H['aligned']:
        why = 'no scan alignment'
      else:
        H['bad'] = H['bad'] + 1 if age > float(self.get_parameter('hsc_age').value) else 0
        if H['bad'] >= 2:
          why = f'stale scan ({age * 1e3:.0f} ms)'
    T = H['tab']
    if not why:
      x, y, yw, r, s_c, d_c, h_c = st_
      ref = [float(np.interp(s_c, T[:, 0], T[:, k])) for k in range(7)]
      ed = d_c - ref[1]
      eh = float((yw - h_c - ref[6] + np.pi) % (2 * np.pi) - np.pi)
      er = r - ref[5]
      if P['eng'] == 0:
        if abs(ed) > H['en_e'] or abs(eh) > H['en_h']:
          why = f'entry off the reference (ed {ed:+.2f} m, eh {np.degrees(eh):+.0f} deg)'
      elif abs(ed) > H['ab_e'] or abs(eh) > H['ab_h']:
        why = f'off the reference (ed {ed:+.2f} m, eh {np.degrees(eh):+.0f} deg)'
    if why:
      if P['eng'] == 0 and s_now <= w0 + H['bi'] + 0.3:
        P['why'] = why                                  # not engaged yet: may still engage inside the entry blend
        return False
      H['latch'] = why
      if P['eng'] > 0:
        self.get_logger().warn(f'[hsc] policy drives from s {s_now:.2f}: {why}')
      return False
    # ---- steering: FF (looked up v x phase ahead) + reference-relative predicted feedback, bounded
    s_cmd = s_c + v * float(self.get_parameter('hsc_phase').value)
    u_ff = float(np.interp(s_cmd, T[:, 0], T[:, 3]))
    Tp = H['T']
    ed_p = ed + v * Tp * (eh + 0.5 * Tp * er)
    eh_p = eh + Tp * er
    corr = -np.arctan(H['ke'] * ed_p / (max(v, 1.0) + 0.5)) - H['kp'] * eh_p - H['kd'] * er
    corr = float(np.clip(corr, -H['fbmax'], H['fbmax']))
    u = float(np.clip(u_ff + corr, -0.499, 0.499))
    # ---- speed: direct command table (+ bounded tracking correction); no positive correction when outward / near a wall / held pose
    if P['eng'] == 0:
      P['slow'] = H['eng_passes'] < H['slow'][0]         # commissioning: the first engaged passes slower
    vs = float(self.get_parameter('hsc_vscale').value) * (H['slow'][1] if P['slow'] else 1.0)
    v_ff = float(np.interp(s_cmd, T[:, 0], T[:, 2])) * vs
    turn = float(np.clip(ref[5] / 1.5, -1.0, 1.0))
    dv = float(self.get_parameter('hsc_kv').value) * (ref[4] * vs - v) + turn * (2.0 * eh + 0.5 * ed + 0.2 * er)
    dvl = [float(q) for q in str(self.get_parameter('hsc_dv').value).split(',')]
    dv = float(np.clip(dv, dvl[0], dvl[1]))
    out = -ed * float(np.sign(turn)) if abs(turn) > 0.3 else 0.0                 # outward of the turn [m]
    xq, yq, yq_ = x + v * np.cos(yw) * 0.25, y + v * np.sin(yw) * 0.25, yw + r * 0.25
    cl_p = self.hscMapClr(0.5 * (x + xq), 0.5 * (y + yq), yw + r * 0.125)
    cl_p = min(cl_p, self.hscMapClr(xq, yq, yq_))
    if out > float(self.get_parameter('hsc_ey_out').value) or cl_p < 0.15 or not H['fresh']:
      dv = min(dv, 0.0)
    v_t = v_ff + dv
    eo = float(self.get_parameter('hsc_ey_out').value)
    if out > eo:                                         # outside of the turn: never above the wheels, slower the further out
      v_t = min(v_t, max(v - float(self.get_parameter('hsc_ey_k').value) * (out - eo), min(v_ff, 1.2)))
    if cap > 0:
      v_t = min(v_t, cap)
    v_t = max(v_t, 0.0)
    # ---- normalized like the policy's action; blends with the policy at the window ends
    g = pol.cmd_gain[0] if u > 0 else pol.cmd_gain[1]
    sg = self.gain_left if u > 0 else self.gain_right
    a0 = float(np.clip(u / (pol.args.max_steer * g * sg), -1.0, 1.0))
    a1 = float(normalize_speed(float(self.car_to_policy_speed(v_t)), pol.args.min_speed, pol.args.max_speed))
    w = 1.0
    if H['bi'] > 0:
      w = min(w, (s_now - w0) / H['bi'])
    if H['bo'] > 0:
      w = min(w, (w1 - s_now) / H['bo'])
    w = float(np.clip(w, 0.0, 1.0))
    a_new = (w * a0 + (1.0 - w) * float(action[0]), w * a1 + (1.0 - w) * float(action[1]))
    try:
      self.hscRecord(P, s_now, ed, eh, r, er, u_ff, u, corr, v_t, dv, v, w, cl_p, x, y, yw, vs)
    except Exception as e:                               # noqa: BLE001 (bookkeeping only)
      self.get_logger().error(f'[hsc] record failed: {e!r}', throttle_duration_sec=5.0)
    action[0], action[1] = a_new
    return True

  def hscRecord(self, P, s_now, ed, eh, r, er, u_ff, u, corr, v_t, dv, v, w, cl_p, x, y, yw, vs):
    '''pass row + per-step log line of a controller step'''
    H = self.hsc
    if P['eng'] == 0:
      H['eng_passes'] += 1
      self.get_logger().warn(f'[hsc] controller drives from s {s_now:.2f} (pass {H["passes"]}, speed x {vs:.2f})')
    P['eng'] += 1
    H['engaged'] += 1
    H['step'] += 1
    cl_l, cl_m = H['clr']
    P['rows'].append([s_now, ed, eh, r, u_ff, u, v_t, v, w, cl_l, cl_m, np.nan, np.nan, cl_p, er, corr, dv])
    nl = int(self.get_parameter('hsc_log').value or 0)
    if nl > 0 and H['step'] % nl == 0:
      self.get_logger().info(f'[hsc] s {s_now:.2f} ed {ed:+.3f} eh {np.degrees(eh):+.1f} r {r:+.2f} er {er:+.2f} ff {u_ff:+.3f} c {corr:+.3f} '
                             f'v {v_t:.2f} dv {dv:+.2f} vw {v:.2f} w {w:.2f} clr {cl_l:.3f} {cl_m:.3f} {cl_p:.3f} al {int(H["fresh"])} '
                             f'x {x:.3f} y {y:.3f} yaw {yw:.3f}')

  def hscHist(self, pol, steer_unmapped, side_gain, v_pol, pub_steer, pub_speed):
    '''(12/17) controller step: the RMA history gets the TRANSMITTED action (after every guard), the pass record the published one'''
    P = self.hsc.get('pas')
    if P is not None and P['rows']:
      P['rows'][-1][11:13] = [pub_steer, pub_speed]
    if bool(self.get_parameter('hsc_hist').value) and hasattr(pol.actor, 'override_last') \
       and getattr(pol.actor, 'prev_hist', None) is not None:
      try:
        g = pol.cmd_gain[0] if steer_unmapped > 0 else pol.cmd_gain[1]
        pol.actor.override_last(np.clip(np.array([steer_unmapped / side_gain / (pol.args.max_steer * g),
                                                  normalize_speed(v_pol, pol.args.min_speed, pol.args.max_speed)], np.float32), -1.0, 1.0))
      except Exception as e:      # noqa: BLE001
        self.get_logger().error(f'[hsc] history failed: {e!r}', throttle_duration_sec=5.0)

  def hscPassEnd(self):
    '''one summary line per pass through the window: zone time s 4.8-16.9, engagement, errors, clearance, reversal stations'''
    H = self.hsc
    P, H['pas'] = H['pas'], None
    Z = np.array(P['rows'], float) if P['rows'] else np.zeros((0, 17))
    zt = (P['t169'] - P['t48']) if (P['t48'] is not None and P['t169'] is not None) else np.nan
    msg = f'[hsc] pass {H["passes"]}: s4.8-16.9 {zt:.3f} s, controller {P["eng"]} steps'
    if len(Z):
      s_, pu = Z[:, 0], Z[:, 11]

      def cross(a_, b_, sgn):
        m = (s_ >= a_) & (s_ <= b_) & np.isfinite(pu) & (sgn * pu > 0)
        return float(s_[m][0]) if m.any() else np.nan
      m_ = (s_ > 9.3) & (Z[:, 3] < 0)
      yz = float(s_[m_][0]) if m_.any() else np.nan
      r104 = float(np.interp(10.4, s_, Z[:, 3])) if s_[0] < 10.4 < s_[-1] else np.nan
      msg += (f' (s {s_[0]:.2f}-{s_[-1]:.2f}{", slow" if P.get("slow") else ""}), ed {Z[:, 1].min():+.3f}..{Z[:, 1].max():+.3f} m, |eh| max '
              f'{np.degrees(np.abs(Z[:, 2]).max()):.0f} deg, clearance lidar {np.min(Z[:, 9]):.3f} m at s {s_[np.argmin(Z[:, 9])]:.2f} / '
              f'map {np.nanmin(Z[:, 10]):.3f} m at s {s_[np.nanargmin(Z[:, 10])]:.2f}, steering reversals s {cross(8.8, 10.8, -1):.2f} / '
              f'{cross(11.6, 13.4, 1):.2f}, right yaw from s {yz:.2f}, yaw rate at s 10.4 {r104:+.2f}, min speed cmd {np.nanmin(Z[:, 12]):.2f}')
    if P['why'] or H['latch']:
      msg += f' | handed back / not engaged: {H["latch"] or P["why"]}'
    self.get_logger().warn(msg)
    H['last_pass'] = dict(zone=zt, eng=P['eng'], rows=Z, why=H['latch'] or P['why'])

  def abUpdate(self, lost_for):
    """(12/17 r187 6.2) in-run A/B: count crossings of the course s ab_gate (valid pose, forward); segment k uses ab_pattern[k]"""
    if self.carpv is None or self.carpv.hint is None or lost_for > 0.0:
      return
    tp = self.carpv.tp
    s_c = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
    g_ = float(self.get_parameter('ab_gate').value)
    ps_ = self.ab_prev_s
    self.ab_prev_s = s_c
    pat = str(self.get_parameter('ab_pattern').value or '')
    if ps_ is not None and ps_ < g_ <= s_c and s_c - ps_ < 8.0:     # (a short localization gap at the gate still counts)
      self.ab_seg += 1
      arm = pat[self.ab_seg] if self.ab_seg < len(pat) else 'A'
      self.get_logger().warn(f'[ab] gate s {g_:.1f} crossed: segment {self.ab_seg} -> arm {arm} '
                             f"({'rule ON' if arm == 'B' else 'base'}); last segment: lead {self.steer_lead_hits} steps / "
                             f'{self.steer_lead_n} passes max +{self.lead_max:.3f} rad, s2 {self.s2_trim_hits} steps / {self.s2_trim_n} passes, '
                             f'loop {self.loop_trim_hits} steps')
      self.ab_arm = arm
    elif self.ab_seg == 0:
      self.ab_arm = pat[0] if pat else '-'

  def abOn(self):
    """(12/17 r187 6.2) True when this config's rule may act now: no A/B pattern, or the current segment is arm B"""
    if not str(self.get_parameter('ab_pattern').value or ''):
      return True
    return self.ab_arm == 'B'

  def steerLead(self, action, preview, fb_now, teleop_active, lost_for, scan_msg, pol):
    """(12/17 r187 4.2) S1 -> S2 steering lead on action[0] (normalized policy steering, before the transform):
    d = d0 + w(s) min(steer_lead_max, steer_lead x max(0, (d0 - d0(t - 70 ms)) / 0.07)), clipped to +-0.499 rad"""
    ms_ = float(pol.args.max_steer)
    st_ = scan_msg.header.stamp
    t_ = float(st_) if isinstance(st_, (int, float)) else st_.sec + 1e-9 * st_.nanosec
    d0 = float(np.clip(action[0], -1.0, 1.0)) * ms_          # the policy's own angle [rad] (unmodified history below)
    H_ = self.lead_hist
    if H_ and t_ < H_[-1][0]:
      H_.clear()
    old = [d for (tq, d) in H_ if t_ - 0.20 <= tq <= t_ - 0.070]
    H_.append((t_, d0))
    if not old:
      return
    rate = max(0.0, (d0 - old[-1]) / 0.070)
    clear, blk = self.ruleClear(preview, fb_now, teleop_active, lost_for)
    if not clear or self.carpv is None or self.carpv.hint is None:
      return
    tp = self.carpv.tp
    s_c = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
    wp = [float(q) for q in str(self.get_parameter('steer_lead_win').value).split(':')]
    w = float(np.interp(s_c, wp, [0.0, 1.0, 1.0, 0.0], left=0.0, right=0.0))
    if w <= 0.0 or rate <= 0.0:
      if self.lead_on:
        self.get_logger().info(f'[rule] steer_lead pass {self.steer_lead_n}: {self.steer_lead_hits} steps so far, max +{self.lead_max:.3f} rad')
      self.lead_on = False
      return
    v0_, v1_ = (float(q) for q in str(self.get_parameter('steer_lead_v').value).split(':'))
    vo = float(self.odom_speed)
    if not (abs(float(preview[0])) <= float(self.get_parameter('steer_lead_ey').value) and v0_ <= vo <= v1_
            and float(np.degrees(float(preview[1]))) <= float(self.get_parameter('steer_lead_epsi').value) and self.abOn()):
      return
    cl_ = float(self.get_parameter('steer_lead_clear').value)
    if cl_ > 0:                                    # left side of the body (+0.4 m ahead): nearest LiDAR return
      r_ = np.asarray(scan_msg.ranges, float)
      a_ = scan_msg.angle_min + np.arange(len(r_)) * scan_msg.angle_increment
      ok_ = np.isfinite(r_) & (r_ > 0.05) & (a_ > 0.0)
      px, py = r_[ok_] * np.cos(a_[ok_]), r_[ok_] * np.sin(a_[ok_])
      m_ = (px > -0.44) & (px < 0.56)
      if m_.any() and float(py[m_].min()) - 0.15 < cl_:
        return
    lim = 0.499
    d = float(np.clip(d0 + w * min(float(self.get_parameter('steer_lead_max').value), float(self.get_parameter('steer_lead').value) * rate),
                      -lim, lim))
    if d > d0 + 1e-5:
      action[0] = d / ms_
      self.lead_now, self.lead_steer = True, float(action[0])
      self.steer_lead_hits += 1
      self.lead_max = max(self.lead_max, d - d0)
      if not self.lead_on:
        self.steer_lead_n += 1
      self.lead_on = True

  def steerAdd(self, action, preview, fb_now, teleop_active, lost_for, scan_msg, pol):
    '''(12/17 r202 sec. 2) see steer_add: action[0] (normalized) + w(s) x rad, clipped to +-0.499 rad'''
    if self.carpv is None or self.carpv.hint is None:
      return
    s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
    add, lim_ = 0.0, None
    for q in self.sadd:                             # (the first window the car is in)
      add = q[0] * float(np.interp(s_c, q[1:5], [0.0, 1.0, 1.0, 0.0], left=0.0, right=0.0))
      if add != 0.0:
        lim_ = q[5:] or None
        break
    if add == 0.0:
      if self.sadd_in:
        self.get_logger().info(f'[rule] steer_add: {self.sadd_hits} of {self.sadd_w} window steps so far, blocked by {self.sadd_blk}')
      self.sadd_in = False
      return
    self.sadd_in = True
    self.sadd_w += 1
    clear, blk = self.ruleClear(preview, fb_now, teleop_active, lost_for)
    if not clear:
      blk = blk or ['unsafe']
    else:
      P = lambda k: self.get_parameter(k).value
      if lim_:
        ey_, ep_, v0_, v1_, cl_ = lim_
      else:
        ey_, ep_, cl_ = float(P('steer_lead_ey')), float(P('steer_lead_epsi')), float(P('steer_lead_clear'))
        v0_, v1_ = (float(q) for q in str(P('steer_lead_v')).split(':'))
      if abs(float(preview[0])) > ey_: blk.append('ey')
      if float(np.degrees(float(preview[1]))) > ep_: blk.append('epsi')
      if not v0_ <= float(self.odom_speed) <= v1_: blk.append('v')
      if not self.abOn(): blk.append('ab')
      if cl_ > 0:                                  # left side of the body (+0.4 m ahead), as steerLead
        r_ = np.asarray(scan_msg.ranges, float)
        a_ = scan_msg.angle_min + np.arange(len(r_)) * scan_msg.angle_increment
        ok_ = np.isfinite(r_) & (r_ > 0.05) & (a_ > 0.0)
        px, py = r_[ok_] * np.cos(a_[ok_]), r_[ok_] * np.sin(a_[ok_])
        m_ = (px > -0.44) & (px < 0.56)
        if m_.any() and float(py[m_].min()) - 0.15 < cl_: blk.append('clear')
    for k_ in blk:
      self.sadd_blk[k_] = self.sadd_blk.get(k_, 0) + 1
    if blk:
      return
    ms_ = float(pol.args.max_steer)
    d0 = float(np.clip(action[0], -1.0, 1.0)) * ms_
    d = float(np.clip(d0 + add, min(d0, -0.499), max(d0, 0.499)))
    action[0] = d / ms_
    self.lead_now, self.lead_steer = True, float(action[0])      # the sent command -> the model history
    self.sadd_hits += 1

  def approachCap(self, action, preview, fb_now, teleop_active, lost_for):
    '''(12/17) see approach_cap: action[1] = min(action[1], cap(s))'''
    if self.carpv is None or self.carpv.hint is None:
      return
    s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
    v_c = min([q[2] for q in self.acap if q[0] <= s_c <= q[1]], default=None)
    P_ = self.acap_p
    if v_c is None:
      if P_ is not None:
        ab_ = f"segment {getattr(self, 'ab_seg', 0)} arm {self.ab_arm}" if self.get_parameter('ab_pattern').value else 'no A/B'
        self.get_logger().warn(f"[acap] {'ON' if P_['on'] else 'off'} ({ab_}): {P_['hits']} of {P_['n']} steps capped, wheels {P_['v0']:.2f} -> "
                               f"{float(self.odom_speed or 0.0):.2f} m/s at s {s_c:.1f}, blocked by {P_['blk']}")
      self.acap_p = None
      return
    if P_ is None:
      P_ = self.acap_p = dict(n=0, hits=0, on=self.abOn(), v0=float(self.odom_speed or 0.0), blk={})
    P_['n'] += 1
    clear, blk = self.ruleClear(preview, fb_now, teleop_active, lost_for)
    if not clear:
      for k_ in (blk or ['unsafe']):
        P_['blk'][k_] = P_['blk'].get(k_, 0) + 1
      return
    if not self.abOn():
      return
    u = float(self.car_to_policy_speed(v_c))
    if float(action[1]) > u:
      action[1] = u
      self.acap_now = True
      P_['hits'] += 1

  def ruleClear(self, preview, fb_now, teleop_active, lost_for):
    '''(12/16 r186) the solo-clear test of the single-section rules: (clear, reasons) -- nothing else intervenes (H2H cap / trail /
    recent trail, trackers, restart, race hold / restart, start / stop stages), pose valid, not lost / fallback / teleop'''
    blk = []
    hh = getattr(self, 'h2h', None)
    R_ = getattr(self, 'race', None)
    clear = not fb_now and not teleop_active and lost_for <= 0.0 and self.carpv is not None and self.carpv.hint is not None \
        and preview is not None and float(preview[-1]) > 0.5 and self.odom_speed is not None
    if clear and hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT')):
      clear = False; blk.append('h2h')
    if clear and (getattr(self, 'h2h_vc', None) is not None or getattr(self, 'tc_vc', None) is not None
                  or time.monotonic() - getattr(self, 'h2h_tc_seen_t', -1e9) < 1.0):
      clear = False; blk.append('h2h recent')
    if clear and (self.hold_pp_w > 0.0 or getattr(self, 'ptk_on', False) or getattr(self, 'pc_steer_on', False)
                  or getattr(self, 'hsc_on', False)):          # (12/17) the hairpin + S controller drives
      clear = False; blk.append('tracker')
    if clear and float(getattr(self, 'rs_dist', 1e9)) < float(self.get_parameter('restart_pp_dist').value) \
       and float(self.get_parameter('restart_pp_below').value or 0.0) > 0:
      clear = False; blk.append('restart')
    if clear and R_ is not None and (R_.state != 'drive' or R_.get('rs_odom') is not None or R_.get('lr') is not None):
      clear = False; blk.append('race restart')
    if clear and (getattr(self, 'zero_why', None) or getattr(self, 'start_block_t0', None) is not None):
      clear = False; blk.append('start/stop')
    return clear, blk

  def s2Trim(self, action, preview, fb_now, teleop_active, lost_for, now_t, dt, stamp):
    '''s2_trim (A5): action[1] = the guarded command u0 -> max(u0, floor), floor = u0 + min(dv, max(0, target - u0)) while
    eligible, then falling at s2_trim_taper; never more than dv above u0. Ineligible because something else intervenes
    (H2H / trailing / restart / lost / fallback / teleop) -> the floor is dropped at once (that stage shapes the command).'''
    u0 = float(action[1])
    clear, blk = self.ruleClear(preview, fb_now, teleop_active, lost_for)
    el = False
    if clear:
      tp = self.carpv.tp
      s_c = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
      a_, b_ = (float(q) for q in str(self.get_parameter('s2_trim_win').value).split(':'))
      v0_, v1_ = (float(q) for q in str(self.get_parameter('s2_trim_v').value).split(':'))
      age_lim = float(self.get_parameter('s2_trim_age').value)
      dt_raw = (now_t - self.prev_cmd_time) if self.prev_cmd_time is not None else 1e9
      age = 0.0
      vo = float(self.odom_speed)
      lt_ = str(self.get_parameter('s2_trim_latch').value or '')
      if lt_:                                           # (r187 C) heading latch once per pass at latch_s
        ls_ = float(self.get_parameter('s2_trim_latch_s').value)
        if s_c < ls_ - 1.0 or s_c > b_ + 1.0:
          self.s2_latch = None
        elif self.s2_latch is None and ls_ <= s_c <= ls_ + 0.4:
          lo_, hi_ = (float(q) for q in lt_.split(':'))
          e_d = float(np.degrees(float(preview[1])))
          self.s2_latch = bool(lo_ <= e_d <= hi_)
          self.get_logger().info(f'[rule] s2_trim latch at s {s_c:.2f}: heading error {e_d:+.1f} deg -> '
                                 f"{'ON' if self.s2_latch else 'off'} (window {lo_:+.0f}..{hi_:+.0f}), A/B arm {self.ab_arm}")
      if a_ <= s_c <= b_:
        if not isinstance(stamp, (int, float)):         # the car: scan age on the node clock (the sim / replay stamps are floats)
          try:
            age = self.get_clock().now().nanoseconds * 1e-9 - now_t
            if not -0.02 <= age <= 1.0:                 # clocks not comparable: no age test (counted)
              self.s2_block['age clock'] = self.s2_block.get('age clock', 0) + 1
              age = 0.0
          except Exception:                             # noqa: BLE001
            age = 0.0
        for k_, ok_ in (('ey', abs(float(preview[0])) <= float(self.get_parameter('s2_trim_ey').value)),
                        ('epsi', abs(float(preview[1])) <= np.radians(float(self.get_parameter('s2_trim_epsi').value))),
                        ('steer', float(action[0]) > float(self.get_parameter('s2_trim_steer').value)),
                        ('v', v0_ <= vo <= v1_), ('age', age <= age_lim), ('dt', dt_raw <= age_lim),
                        ('latch', not lt_ or self.s2_latch is True), ('ab', self.abOn())):
          if not ok_:
            blk.append(k_)
        el = not blk
    elif blk:
      pass
    else:
      blk.append('unsafe')
    if el:
      dv_ = float(self.get_parameter('s2_trim_dv').value)
      tgt_ = float(self.get_parameter('s2_trim_target').value)
      ft_ = str(self.get_parameter('s2_trim_floor').value or '')
      if ft_:                                           # (r187 C) rising floor table along s
        q_ = np.array([[float(v_) for v_ in p_.split(':')] for p_ in ft_.split(',') if p_.strip()])
        tgt_ = float(np.interp(s_c, q_[:, 0], q_[:, 1]))
      self.s2_floor = u0 + min(dv_, max(0.0, tgt_ - u0))
    elif clear:
      self.s2_floor = max(0.0, self.s2_floor - float(self.get_parameter('s2_trim_taper').value) * dt)
    else:
      self.s2_floor = 0.0
    if blk and self.carpv is not None and self.carpv.hint is not None:
      s_b = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
      a_, b_ = (float(q) for q in str(self.get_parameter('s2_trim_win').value).split(':'))
      if a_ <= s_b <= b_:                               # why not eligible inside the window (lap summary)
        for k_ in blk:
          self.s2_block[k_] = self.s2_block.get(k_, 0) + 1
    u = min(max(u0, self.s2_floor), u0 + float(self.get_parameter('s2_trim_dv').value))
    if u > u0 + 1e-4:
      action[1] = u
      self.s2_now = True
      self.s2_trim_hits += 1
      self.s2_trim_dv_max = max(self.s2_trim_dv_max, u - u0)
      if not self.s2_on:
        self.s2_trim_n += 1
    elif self.s2_on and not self.s2_now:
      self.get_logger().info(f'[rule] s2_trim pass {self.s2_trim_n}: {self.s2_trim_hits} steps so far, max +{self.s2_trim_dv_max:.2f} m/s; '
                             f'not eligible in the window: {self.s2_block}')
    self.s2_on = self.s2_now

  def launchCeiling(self, action, teleop_active, now_t):
    '''launch_test (C2): the first launch of this node only. (12/17, Codex r189 4) armed by the keyboard release: while the keyboard
    holds the car at a standstill (|v| < 0.3) the launch is ready; from the handover (the mux release ack with fast_release, else the
    last /teleop + the mux timeout 0.2 s -- NOT the node's own 0.25 s teleop window: the car had already set off by then and the rule
    never ran on the car, runs 34 / 41) the first positive command starts the ceiling, only at a standstill with a valid pose (after
    the start gate). Ceiling: command <= launch_hold_v for launch_hold_t, then +launch_ramp (or the slip ceiling); done when the
    policy is below it or after 3 s. Cancelled for good: a race-mode hold / restart, moving at the release, a lost pose, or a
    completed launch. Never held by the keyboard (simulator) = the first positive command at a standstill starts it, as before.'''
    L_ = self.launch
    if L_['state'] == 'done':
      return
    R_ = getattr(self, 'race', None)
    if R_ is not None and (R_.n_hold or R_.n_restart):
      self.launchDone('race hold / restart')
      return
    v = float(self.odom_speed or 0.0)
    ho_ = self.handoverAt()
    if ho_ is not None and not self.releaseAcked():
      ho_ -= 0.03                 # mux timeout path: this node may see the last /teleop a little later than the mux
    if ho_ is not None and time.monotonic() < ho_:
      # the keyboard has the car (its commands win in the mux): ready while it stands, cancelled when it is driven / pushed
      if L_['state'] == 'hold' and abs(v) >= 0.3:
        self.launchDone(f'keyboard took the car back during the launch at {v:.2f} m/s')
        return
      if L_['state'] != 'armed' or L_.get('why') != 'held':
        L_.update(state='armed' if abs(v) < 0.3 else 'wait', t0=None, why='held')
        L_.pop('c_prev', None); L_.pop('t_last', None)
      elif abs(v) >= 0.3:
        L_['state'] = 'wait'
      return
    if L_['state'] == 'wait' and L_.get('why') == 'held':
      self.launchDone(f'released while moving ({v:.2f} m/s)')       # not a standing start
      return
    if L_['state'] in ('wait', 'armed'):
      if float(action[1]) <= 0.0 or abs(v) >= 0.3:
        if v >= 0.5:
          self.launchDone(f'moving ({v:.2f} m/s) without a launch from standstill')   # not the race start
        return
      lost_ = getattr(self, 'lost_since', None) is not None or self.carpv is None or not bool(getattr(self.carpv, 'started', True))
      if lost_:
        self.launchDone('no valid pose at the first command')
        return
      ri_ = getattr(self, 'rel_info', None)
      L_['state'], L_['t0'] = 'hold', now_t
      self.launch_hits = 0          # (a launch started before a keyboard hold and re-armed by it counts from the new start)
      L_['rel'] = None if ri_ is None or ho_ is None else round((time.monotonic() - ri_['t']) * 1e3)
      self.get_logger().warn('[rule] launch_test: first launch, ceiling '
                             f"{float(self.get_parameter('launch_hold_v').value):.1f} m/s for "
                             f"{float(self.get_parameter('launch_hold_t').value):.2f} s, then +"
                             f"{float(self.get_parameter('launch_ramp').value):.0f} m/s^2 "
                             f"({'mode ' + str(self.get_parameter('launch_mode').value)}, wheel margin "
                             f"{float(self.get_parameter('launch_wheel_margin').value):.2f}; "
                             f"{'+%d ms after the keyboard release' % L_['rel'] if L_['rel'] is not None else 'no keyboard release seen'})")
    if float(action[1]) <= 0.0 and abs(v) < 0.3:
      L_['state'], L_['t0'] = 'armed', None             # held again before moving (start gate): the timer starts over
      L_.pop('c_prev', None); L_.pop('t_last', None)
      return
    te = now_t - L_['t0']
    ht_ = float(self.get_parameter('launch_hold_t').value)
    if str(self.get_parameter('launch_mode').value) == 'slip':
      # (r187 7.3 launch B) slip-margin ceiling [car m/s], rate-limited +6 / -2 m/s^2; after launch_hold_t: +launch_ramp to the policy
      dtl = min(max(now_t - L_.get('t_last', now_t), 0.0), 0.1)
      L_['t_last'] = now_t
      cp_ = L_.get('c_prev')
      if te <= ht_:
        raw_ = max(float(self.get_parameter('launch_hold_v').value) - 2.0 * max(te - 0.10, 0.0),
                   float(self.get_parameter('launch_body_acc').value) * max(te - 0.12, 0.0) + float(self.get_parameter('launch_margin').value),
                   v + float(self.get_parameter('launch_wheel_margin').value))
        cc_ = raw_ if cp_ is None else float(np.clip(raw_, cp_ - 2.0 * dtl, cp_ + 6.0 * dtl))
      else:
        cc_ = (cp_ if cp_ is not None else v) + float(self.get_parameter('launch_ramp').value) * dtl
      L_['c_prev'] = cc_
      if L_.get('log_n', 0) < 40 and (int(round(te * 40)) % 4 == 0):
        L_['log_n'] = L_.get('log_n', 0) + 1
        self.get_logger().info(f'[rule] launch slip t {te:.2f} ceiling {cc_:.2f} wheels {v:.2f} policy {float(self.policy_to_car_speed(action[1])):.2f}')
      c_ = float(self.car_to_policy_speed(cc_))
      done_ = (te > ht_ and float(action[1]) <= c_) or te > 3.0
    else:
      c_ = float(self.get_parameter('launch_hold_v').value) + float(self.get_parameter('launch_ramp').value) * max(0.0, te - ht_)
      c_ = float(self.car_to_policy_speed(c_))
      done_ = float(action[1]) <= c_ or te > 3.0
    if done_:
      self.get_logger().info(f'[rule] launch_test released after {te:.2f} s ({self.launch_hits} steps capped, wheels {v:.2f} m/s; '
                             f'speed_slew_up keeps ramping the command from here)')
      self.launchDone(f'completed after {te:.2f} s')
      return
    if float(action[1]) > c_:
      action[1] = c_
      self.launch_hits += 1

  def launchDone(self, why):
    '''(12/17) launch_test over for good: one [launch] line (state, capped steps, release / handover timing)'''
    L_ = self.launch
    prev_ = L_['state']
    L_['state'] = 'done'
    ri_ = getattr(self, 'rel_info', None)
    rel_ = '-' if ri_ is None else (f"release '{ri_['seq']}', mux ack " + (f"+{(ri_['ack'] - ri_['t']) * 1e3:.0f} ms" if ri_['ack'] is not None else 'none')
                                   + (f", first command +{(ri_['first_cmd'] - ri_['t']) * 1e3:.0f} ms" if ri_['first_cmd'] is not None else ''))
    self.get_logger().warn(f'[launch] launch_test done ({why}): was {prev_}, {self.launch_hits} steps capped; {rel_}')

  def resetHistories(self):
    self.history.reset()
    if hasattr(getattr(self, 'actor', None), 'reset'):
      self.actor.reset()      # RMA: a new run starts with an empty history, like an episode in train_rma_gpu.py
    if getattr(self, 'fb', None) is not None:
      self.fb.history.reset()

  def pushHistories(self, angle_cmd, speed):
    '''the command actually sent (steering before the per-side gain), normalized for each model as its own output:
    the model that is not driving then starts from the true recent commands when it takes over'''
    for pol in ([self.prim, self.fb] if getattr(self, 'fb', None) is not None else [self.prim]):
      g = pol.cmd_gain[0] if angle_cmd > 0 else pol.cmd_gain[1]
      pol.history.push([angle_cmd / (pol.args.max_steer * g),
                        normalize_speed(speed, pol.args.min_speed, pol.args.max_speed)])

  # ------------------------------------------------------------------ (12/17 00:30, Codex r187 2.3 / 2.4) hairpin speed rules H / V
  @staticmethod
  def _hpTab(txt):
    q = np.array([[float(v) for v in p.split(':')] for p in str(txt).split(',') if p.strip()], float)
    return q[np.argsort(q[:, 0])]

  def hpInit(self):
    '''parse the hp_* parameters once; self.hp = None when both rules are off'''
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    on_h, on_v, on_z = bool(P('hp_h')), bool(P('hp_v')), float(P('hp_z') or 0.0) > 0.0
    self.hp, self.hp_now, self.hp_row, self.hp_hits, self.hp_n = None, False, None, 0, 0
    if not (on_h or on_v or on_z):
      return
    if int(on_h) + int(on_v) + int(on_z) > 1:
      self.get_logger().error('[rule] more than one of hp_h / hp_v / hp_z on: only one acts (Z, then V, then H)')
    H = dict(mode='Z' if on_z else ('V' if on_v else 'H'), d=0.0, t=None, eyh=deque(maxlen=12), on=False, n=0, steps=0, dmin=0.0,
             dmax=0.0, blk={}, bins={}, ab_seg=0, ab_prev=None, ab_arm='-', f=None, log=str(P('hp_log') or '').strip(), why='')
    if on_z:
      z_ = np.load(str(P('course')))
      xy_ = np.asarray(z_['raceline'], float)
      d_ = np.hypot(*np.diff(np.vstack([xy_, xy_[:1]]), axis=0).T)
      tab = np.stack([np.concatenate([[0.0], np.cumsum(d_)[:-1]]), float(P('hp_z')) * np.asarray(z_['raceline_v'], float)], 1)
      H.update(tab=tab, blend=[float(q) for q in str(P('hp_z_win')).split(':')], f_z=float(P('hp_z')))
      H['win'] = (H['blend'][0], H['blend'][3])
      sec_ = [np.radians(float(q)) for q in str(P('hp_z_sector')).split(':')]
      H['sec'] = (min(sec_), max(sec_))
    elif on_v:
      tab = self._hpTab(P('hp_v_table'))
      k = int(np.argmin(tab[:, 1]))
      rel = float(P('hp_v_release'))
      lo_, hi_ = (tab[k - 1, 0] if k > 0 else -1e9), (tab[k + 1, 0] if k + 1 < len(tab) else 1e9)
      if not lo_ + 0.02 <= rel <= hi_ - 0.02:
        self.get_logger().error(f'[rule] hp_v_release {rel:.2f} outside ({lo_:.2f}, {hi_:.2f}): clipped')
        rel = float(np.clip(rel, lo_ + 0.02, hi_ - 0.02))
      tab[k, 0] = rel                              # the minimum (release) moves, the other points stay
      H.update(tab=tab, rel=rel, blend=[float(q) for q in str(P('hp_v_blend')).split(':')])
      H['win'] = (H['blend'][0], H['blend'][3])
    else:
      tab = self._hpTab(P('hp_h_table'))
      H.update(tab=tab, vref=self._hpTab(P('hp_h_vref')), win=(float(tab[0, 0]), float(tab[-1, 0])))
    self.hp = H
    tab_ = H['tab'][(H['tab'][:, 0] >= H['win'][0]) & (H['tab'][:, 0] <= H['win'][1])][::(10 if H['mode'] == 'Z' else 1)]
    self.get_logger().warn(f"[rule] hairpin {H['mode']} ON (r187 test rule): s {H['win'][0]:.2f}-{H['win'][1]:.2f}, "
                           + ('floor ' if H['mode'] == 'Z' else 'table ')
                           + ' '.join(f'{a:.2f}:{b:+.2f}' if H['mode'] == 'H' else f'{a:.2f}:{b:.2f}' for a, b in tab_)
                           + (f", A/B '{P('ab_pattern')}' gate s {float(P('ab_gate')):.1f}" if P('ab_pattern') else ', no A/B'))

  def hpAbOn(self, lost_for):
    '''in-run A/B arm (ab_pattern): the pace rules' abUpdate / abOn when present (shared state), else the same semantics here:
    segment k = between the k-th and k+1-th forward crossing of ab_gate (valid pose), arm = pattern[k] ('A' after it); B = on'''
    if callable(getattr(self, 'abOn', None)) and callable(getattr(self, 'abUpdate', None)):
      return bool(self.abOn())
    pat = str(self.get_parameter('ab_pattern').value or '')
    if not pat:
      return True
    H = self.hp
    if self.carpv is not None and self.carpv.hint is not None and lost_for <= 0.0:
      s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
      g_ = float(self.get_parameter('ab_gate').value)
      ps_, H['ab_prev'] = H['ab_prev'], s_c
      if ps_ is not None and ps_ < g_ <= s_c and s_c - ps_ < 2.0:
        H['ab_seg'] += 1
        H['ab_arm'] = pat[H['ab_seg']] if H['ab_seg'] < len(pat) else 'A'
        self.get_logger().warn(f"[ab] gate s {g_:.1f} crossed: segment {H['ab_seg']} -> arm {H['ab_arm']} "
                               f"({'rule ON' if H['ab_arm'] == 'B' else 'base'}); hairpin {H['mode']} so far {self.hp_hits} steps / "
                               f'{self.hp_n} passes')
      elif H['ab_seg'] == 0:
        H['ab_arm'] = pat[0]
    return H['ab_arm'] == 'B'

  def hpClear(self, preview, fb_now, teleop_active, lost_for):
    '''solo-clear (as s2_trim): (clear, reasons) -- nothing else intervenes (H2H cap / trail / recent trail, trackers, restart,
    race hold / restart, start / stop stages), pose valid, not lost / fallback / teleop'''
    blk = []
    hh = getattr(self, 'h2h', None)
    R_ = getattr(self, 'race', None)
    clear = not fb_now and not teleop_active and lost_for <= 0.0 and self.carpv is not None and self.carpv.hint is not None \
        and preview is not None and float(preview[-1]) > 0.5 and self.odom_speed is not None
    if not clear:
      blk.append('unsafe')
    if clear and hh is not None and hh.active and (hh.v_cap is not None or (hh.res or {}).get('mode') in ('TRAIL', 'OT')):
      clear = False; blk.append('h2h')
    if clear and (getattr(self, 'h2h_vc', None) is not None or getattr(self, 'tc_vc', None) is not None
                  or time.monotonic() - getattr(self, 'h2h_tc_seen_t', -1e9) < 1.0):
      clear = False; blk.append('h2h recent')
    if clear and (self.hold_pp_w > 0.0 or getattr(self, 'ptk_on', False) or getattr(self, 'pc_steer_on', False)
                  or getattr(self, 'hsc_on', False)):          # (12/17) the hairpin + S controller drives
      clear = False; blk.append('tracker')
    if clear and float(getattr(self, 'rs_dist', 1e9)) < float(self.get_parameter('restart_pp_dist').value) \
       and float(self.get_parameter('restart_pp_below').value or 0.0) > 0:
      clear = False; blk.append('restart')
    if clear and R_ is not None and (R_.state != 'drive' or R_.get('rs_odom') is not None or R_.get('lr') is not None):
      clear = False; blk.append('race restart')
    if clear and (getattr(self, 'zero_why', None) or getattr(self, 'start_block_t0', None) is not None):
      clear = False; blk.append('start/stop')
    return clear, blk

  def hpRule(self, action, preview, fb_now, teleop_active, lost_for, scan_msg, raw_steer, pol):
    '''(12/17 r187) action[1] (policy speed, after the unnormalization, before H2H / guards): H u_pol + du(s), V the bounded blend
    toward the command table. d = the applied change; a closing gate fades d at hp_taper, an intervention drops it at once.'''
    H = self.hp
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    st_ = scan_msg.header.stamp
    now_t = float(st_) if isinstance(st_, (int, float)) else st_.sec + 1e-9 * st_.nanosec
    dtc = min(max(now_t - H['t'], 0.0), 0.1) if H['t'] is not None else 0.025
    H['t'] = now_t
    u_pol = float(action[1])
    ab_on = self.hpAbOn(lost_for)
    clear, blk = self.hpClear(preview, fb_now, teleop_active, lost_for)
    if not ab_on:
      clear = False; blk.append('ab A')
    s_c = None
    if self.carpv is not None and self.carpv.hint is not None and lost_for <= 0.0:
      s_c = (int(self.carpv.hint) % int(self.carpv.tp.n)) * float(self.carpv.tp.ds)
    ey = float(preview[0]) if preview is not None else 0.0
    ep = float(preview[1]) if preview is not None else 0.0
    vo = float(self.odom_speed or 0.0)
    if clear:
      H['eyh'].append((now_t, ey))
    else:
      H['eyh'].clear()
    a0_, a1_ = H['win']
    in_win = clear and s_c is not None and a0_ <= s_c <= a1_
    if not (s_c is not None and a0_ - 0.3 <= s_c <= a1_ + 0.3) and abs(H['d']) < 1e-6:
      if H['on']:                                  # pass over: one summary line
        H['on'] = False
        self.get_logger().info(f"[rule] hairpin {H['mode']} pass (arm {'B' if ab_on else 'A'}): {H['steps']} steps changed, "
                               f"{H['dmin']:+.2f}..{H['dmax']:+.2f} m/s, per 1 m of s {dict(sorted(H['bins'].items()))}; "
                               f"gate closed / released (steps): {H['blk']}")
        H['steps'], H['dmin'], H['dmax'], H['blk'], H['bins'] = 0, 0.0, 0.0, {}, {}
      return
    H['on'] = True
    # freshness (raise) and outward drift
    age = 0.0
    if not isinstance(st_, (int, float)):          # the car: scan age on the node clock (sim / replay stamps are floats)
      try:
        age = self.get_clock().now().nanoseconds * 1e-9 - now_t
        if not -0.02 <= age <= 1.0:
          age = 0.0
      except Exception:                            # noqa: BLE001
        age = 0.0
    dt_raw = (now_t - self.prev_cmd_time) if self.prev_cmd_time is not None else 1e9
    fresh = age <= float(P('hp_age')) and dt_raw <= float(P('hp_age'))
    old = [(t_, e_) for (t_, e_) in H['eyh'] if now_t - 0.15 <= t_ <= now_t - 0.08]     # e_y ~0.1 s ago
    ey_rate = (ey - old[-1][1]) / max(now_t - old[-1][0], 0.05) if old else 0.0
    outward = ey_rate < -float(P('hp_out_rate'))  # left hairpin: outward = right = e_y falling
    why = [] if clear else list(blk)
    d_t = None                                     # eligible target change (None: fade)
    if in_win:
      if H['mode'] == 'H':
        tab = H['tab']
        du = float(np.interp(s_c, tab[:, 0], tab[:, 1]))
        v0_, v1_ = (float(q) for q in str(P('hp_h_v')).split(':'))
        vref = float(np.interp(s_c, H['vref'][:, 0], H['vref'][:, 1]))
        for k_, ok_ in (('steer', float(raw_steer) * float(pol.args.max_steer) > float(P('hp_h_steer'))), ('v', v0_ <= vo <= v1_),
                        ('ey', abs(ey) <= float(P('hp_h_ey'))), ('epsi', abs(ep) <= np.radians(float(P('hp_h_epsi')))),
                        ('stale', fresh), ('fast', vo <= vref + float(P('hp_h_vfast'))), ('outward', not outward)):
          if not ok_:
            why.append(k_)
        if not why:
          d_t = max(du, 0.0)
      elif H['mode'] == 'Z':
        b_ = H['blend']
        w = float(np.interp(s_c, b_, [0.0, 1.0, 1.0, 0.0]))
        u_fl = float(self.car_to_policy_speed(float(np.interp(s_c, H['tab'][:, 0], H['tab'][:, 1], period=float(self.carpv.tp.L)))))
        tp_ = self.carpv.tp
        k_a = float(np.mean(np.asarray(tp_.k)[(int(self.carpv.hint) + np.arange(6)) % int(tp_.n)]))   # line curvature 0.5 m ahead
        out_ = -ey if k_a > 0.15 else (ey if k_a < -0.15 else abs(ey))                              # + = outside of the turn
        r_ = np.asarray(scan_msg.ranges, float)
        a_ = scan_msg.angle_min + np.arange(len(r_)) * scan_msg.angle_increment
        m_ = np.isfinite(r_) & (r_ > 0.05) & (np.abs(a_) >= H['sec'][0]) & (np.abs(a_) <= H['sec'][1])
        wall_ = float(r_[m_].min()) if m_.any() else 1e9
        for k_, ok_ in (('outside', out_ < float(P('hp_z_out'))), ('epsi', abs(ep) <= np.radians(float(P('hp_z_epsi')))),
                        ('wall', wall_ >= float(P('hp_z_wall'))), ('stale', fresh), ('v', vo >= 0.5)):
          if not ok_:
            why.append(k_)
        if bool(P('hp_z_veto')):                   # (12/17 Codex r190 E1) strong steering / little body room on the INSIDE
          if abs(float(action[0])) >= float(P('hp_z_vsteer')):
            why.append('steer')
          side_ = 1 if k_a > 0.15 else (-1 if k_a < -0.15 else 0)                                  # inside of the turn (0: both)
          gin_ = self.fpGap(r_, a_, side_)
          if gin_ <= float(P('hp_z_vgap')):
            why.append('inside')
        d_t = w * min(float(P('hp_z_dmax')), max(0.0, u_fl - u_pol)) if not why else 0.0   # released: back to the policy at once
      else:
        b_ = H['blend']
        w = float(np.interp(s_c, b_, [0.0, 1.0, 1.0, 0.0]))
        u_tab = float(self.car_to_policy_speed(float(np.interp(s_c, H['tab'][:, 0], H['tab'][:, 1]))))
        dm_ = float(P('hp_v_dmax'))
        dv = w * float(np.clip(u_tab - u_pol, -dm_, dm_))
        if s_c > H['rel'] and bool(P('hp_v_exit_raise')):
          dv = max(dv, 0.0)
        for k_, ok_ in (('ey', abs(ey) <= float(P('hp_v_ey'))), ('epsi', abs(ep) <= np.radians(float(P('hp_v_epsi')))),
                        ('v', vo >= 0.5)):
          if not ok_:
            why.append(k_)
        if dv > 0.0 and not why:
          for k_, ok_ in (('stale', fresh), ('outward', not outward), ('ey raise', abs(ey) <= float(P('hp_h_ey')))):   # as H
            if not ok_:
              why.append(k_)
        if not why:
          d_t = dv
    if d_t is not None:
      d = d_t
    elif clear:                                    # gate closed by the rule's own conditions: fade (no step)
      tp_ = float(P('hp_taper')) * dtc
      d = float(np.clip(0.0, H['d'] - tp_, H['d'] + tp_))
    else:                                          # something else intervenes / lost: that stage shapes the command
      d = 0.0
    if s_c is not None and a0_ <= s_c <= a1_:
      for k_ in why:
        H['blk'][k_] = H['blk'].get(k_, 0) + 1
    H['d'] = d
    u = max(u_pol + d, 0.0) if u_pol > 0.0 else u_pol
    if abs(u - u_pol) > 1e-4:
      action[1] = u
      self.hp_now = True
      self.hp_hits += 1
      if H['steps'] == 0:
        H['n'] += 1
        self.hp_n += 1
      H['steps'] += 1
      H['dmin'], H['dmax'] = min(H['dmin'], u - u_pol), max(H['dmax'], u - u_pol)
      if s_c is not None:
        H['bins'][int(s_c)] = H['bins'].get(int(s_c), 0) + 1
    H['why'] = '|'.join(why)
    if s_c is not None and a0_ - 0.5 <= s_c <= a1_ + 0.8:
      self.hp_row = (now_t, int(getattr(self, 'ab_seg', H['ab_seg'])), 'B' if ab_on else 'A', H['mode'] if self.hp_now else '-', s_c,
                     ey, float(np.degrees(ep)), vo, float(raw_steer) * float(pol.args.max_steer), float(self.policy_to_car_speed(u_pol)),
                     float(self.policy_to_car_speed(float(action[1]))), d, ey_rate, H['why'] or ('' if clear else '|'.join(blk)))

  def hpAfter(self, action, pol, fb_now, teleop_active, v_sent):
    '''after the publish: the RMA history gets the transmitted speed on a rule step (not after a held step's undo_last: rma_hold_freeze),
    and the per-step CSV row (policy / candidate / final speed, rule id) is written'''
    try:
      if self.hp_now and not fb_now and not teleop_active and bool(self.get_parameter('hp_hist').value) \
         and hasattr(pol.actor, 'override_last') and getattr(pol.actor, 'prev_hist', None) is not None:
        a_h = pol.actor.hist[0, -1, pol.actor.obs_dim:].cpu().numpy().copy()
        a_h[1] = float(normalize_speed(float(self.car_to_policy_speed(v_sent)), pol.args.min_speed, pol.args.max_speed))   # as sent
        pol.actor.override_last(a_h)                 # (after the VESC brake shaper, which shapes the message in place)
    except Exception as e:                         # noqa: BLE001
      self.get_logger().error(f'[rule] hairpin history failed: {e!r}', throttle_duration_sec=5.0)
    H, row = self.hp, self.hp_row
    if row is None or H['log'].lower() == 'none':
      return
    try:
      if H['f'] is None:
        path = H['log'] or os.path.join('logs', time.strftime('h2h_hp_%m%d_%H%M%S.csv'))
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        new_ = not os.path.exists(path)
        H['f'] = open(path, 'a', buffering=1)
        if new_:
          H['f'].write('t,ab_seg,arm,rule,s,ey,epsi_deg,v_odom,steer_pol,u_pol,u_cand,u_final,d,ey_rate,why\n')
        self.get_logger().info(f'[rule] hairpin {H["mode"]} log {path}')
      fmt = [f'{x:.4f}' if isinstance(x, float) else str(x) for x in row]
      H['f'].write(','.join(fmt[:11] + [f'{v_sent:.4f}'] + fmt[11:]) + '\n')
    except Exception as e:                         # noqa: BLE001
      H['log'] = 'none'
      self.get_logger().error(f'[rule] hairpin log failed: {e!r} (log off)')

  # ------------------------------------------------------------------ (12/17 Codex r190 B6) grip guard + readiness line
  def ggInit(self):
    '''grip_guard / ready_* parameters -> self.gg (state); self.gg_mode 0 = off'''
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    self.gg_mode = int(P('grip_guard') or 0)
    xb_, xf_, hw_ = (float(q) for q in str(P('grip_fp')).split(':'))
    self.gg = dict(sw=deque(), r_t=-1e9, h_arm=False, h_t0=None, drove=False, n_cut=0, n_shadow=0, ep=None,
                   fp=(xb_, xf_, hw_), lx=float(P('grip_laser_x')), kth=int(P('grip_kth')),
                   rr=(float(P('grip_rmin')), float(P('grip_rmax'))))
    self.gg_row, self.gg_vals, self.loc_diag = None, (None, None, None), None
    self.rdy = dict(t0=None, cmd=0, gap=0, inval=0, pf0=0, ok=0, done=False, said=False)
    self.pf_res_n = 0
    if self.gg_mode > 0:
      self.get_logger().warn(f"[grip] grip guard {'SHADOW (log only)' if self.gg_mode == 1 else 'ON'}: R right exit steer <= "
                             f"{float(P('grip_r_steer')):.2f}, u >= {float(P('grip_r_u')):.2f}, wheel {P('grip_r_wheel')}, right gap <= "
                             f"{float(P('grip_r_gap')):.2f} -> {float(P('grip_r_ceil')):.2f}; L -> {float(P('grip_l_ceil')):.2f}; H restart "
                             f"{float(P('grip_h_t')):.1f} s (also after any standstill: {bool(P('grip_h_any'))}, wheels >= "
                             f"{float(P('grip_h_wheel')):.1f}) -> {float(P('grip_h_ceil')):.2f}; T 2 invalid -> {float(P('grip_t_ceil')):.2f} m/s "
                             f"(never below wheel + max({float(P('grip_allow_min')):.2f}, {float(P('grip_allow_k')):.1f} x odom age)); "
                             f"rules on: {str(P('grip_rules') or '-').upper()}; standing PF age exception {float(P('loc_still_m')):.2f} m")

  def fpGap(self, ranges, angles, side):
    '''k-th smallest distance [m] of the scan points on one side (-1 right, +1 left, 0 both) to the nominal body rectangle (grip_fp)'''
    G = self.gg
    xb_, xf_, hw_ = G['fp']
    r_ = np.asarray(ranges, float)
    a_ = np.asarray(angles, float)
    n_ = min(len(r_), len(a_))
    r_, a_ = r_[:n_], a_[:n_]
    x_ = G['lx'] + r_ * np.cos(a_)
    y_ = r_ * np.sin(a_)
    m_ = np.isfinite(r_) & (r_ > G['rr'][0]) & (r_ < G['rr'][1])
    if side < 0:
      m_ &= y_ < 0.0
    elif side > 0:
      m_ &= y_ > 0.0
    k_ = max(int(G['kth']), 1)
    if int(m_.sum()) < k_:
      return float('inf')
    xs, ys = x_[m_], y_[m_]
    g_ = np.hypot(np.maximum(np.maximum(xb_ - xs, xs - xf_), 0.0), np.maximum(np.abs(ys) - hw_, 0.0))
    return float(np.partition(g_, k_ - 1)[k_ - 1])

  def gripGuard(self, action, scan_msg, now_t, teleop_active, fb_now):
    '''(12/17 Codex r190 B6) the speed ceiling on action[1] (policy units; the ceiling and the wheels in car m/s), after every other
    speed stage (a minimum: lower commands, H2H braking / STOP, holds keep priority) and before prev_speed_cmd (the upward slew runs
    from the guarded command when the ceiling releases) and the VESC shaper (final layer). Mode 1: computed and logged only.'''
    G = self.gg
    P = lambda k: self.get_parameter(k).value      # noqa: E731
    steer = float(action[0])                       # the steering about to be published [rad]
    u = float(self.policy_to_car_speed(float(action[1])))
    wheel = abs(float(self.odom_speed or 0.0))
    odom_age = (time.monotonic() - self.odom_time) if self.odom_time is not None else float('inf')
    stv_ = float(P('grip_h_stand_v'))
    if wheel < stv_:                               # (12/17 P39) any standstill after the car has driven arms H (not the grid start)
      if G.get('st0') is None:
        G['st0'] = now_t
      elif G['drove'] and bool(P('grip_h_any')) and not G['h_arm'] and now_t - G['st0'] >= float(P('grip_h_stand')):
        G['h_arm'], G['h_t0'], G['h_launch'], G['h_why'] = True, None, False, f"standstill {float(P('grip_h_stand')):.1f} s"
    else:
      G['st0'] = None
    if teleop_active:
      G['sw'].clear()
      self.gg_row = None
      return
    if wheel >= 1.0:
      G['drove'] = True
    if G['h_arm'] and u > 0.05:
      if not G.get('h_launch'):                    # (12/17 Codex r194 6.9) H acts from the FIRST positive command after the standstill
        G['h_launch'] = True                       # (launch phase: the wheels still stand; the 2 s are not counted yet)
      if wheel >= stv_:                            # the car moves again after a restart / standstill: the 2 s H window starts
        G['h_arm'], G['h_launch'], G['h_t0'] = False, False, now_t   # (a VESC fault-4 cut stands ~3 s with a positive command)
        self.get_logger().warn(f"[grip] restart window H starts ({float(P('grip_h_t')):.1f} s, after {G.get('h_why', 'a restart')})")
    win_ = max(float(P('grip_l_win')), float(P('grip_h_win')))
    sw = G['sw']
    sw.append((now_t, steer))
    while sw and now_t - sw[0][0] > win_ + 1e-6:
      sw.popleft()
    l_min = min([s_ for t_, s_ in sw if now_t - t_ <= float(P('grip_l_win')) + 1e-6] or [steer])
    h_max = max([abs(s_) for t_, s_ in sw if now_t - t_ <= float(P('grip_h_win')) + 1e-6] or [abs(steer)])
    gap = float('nan')
    rw0, rw1 = (float(q) for q in str(P('grip_r_wheel')).split(':'))
    if steer <= float(P('grip_r_steer')) and u >= float(P('grip_r_u')) and rw0 <= wheel <= rw1:
      r_ = np.asarray(scan_msg.ranges, float)
      gap = self.fpGap(r_, scan_msg.angle_min + np.arange(len(r_)) * scan_msg.angle_increment, -1)
      if gap <= float(P('grip_r_gap')):
        G['r_t'] = now_t
    ceil, why = float('inf'), []
    on_ = str(P('grip_rules') or '').upper()       # which of R / L / H / T may set the ceiling
    if 'R' in on_ and now_t - G['r_t'] <= float(P('grip_r_hold')) + 1e-6 and steer <= float(P('grip_r_keep')):
      ceil = min(ceil, float(P('grip_r_ceil'))); why.append('R')
    if 'L' in on_ and steer >= float(P('grip_l_steer')) and wheel >= float(P('grip_l_wheel')) and l_min <= float(P('grip_l_prev')):
      ceil = min(ceil, float(P('grip_l_ceil'))); why.append('L')
    if G['h_t0'] is not None and now_t - G['h_t0'] >= float(P('grip_h_t')):
      G['h_t0'] = None
    if (G['h_t0'] is not None or G.get('h_launch')) and 'H' in on_ and wheel >= float(P('grip_h_wheel')) \
       and h_max >= float(P('grip_h_steer')):
      ceil = min(ceil, float(P('grip_h_ceil'))); why.append('H')
    tw0, tw1 = (float(q) for q in str(P('grip_t_wheel')).split(':'))
    v_ = self.gg_vals
    if 'T' in on_ and v_[2] is not None and abs(v_[2] - now_t) < 1e-4 and v_[0] is False and v_[1] is False and tw0 <= wheel <= tw1:
      ceil = min(ceil, float(P('grip_t_ceil'))); why.append('T')
    lim, cut = float('nan'), 0.0
    if why and odom_age <= float(P('grip_odom_max')):
      lim = max(ceil, wheel + max(float(P('grip_allow_min')), float(P('grip_allow_k')) * odom_age))
      cut = max(u - lim, 0.0)
    out = u
    if cut > 1e-4:
      if self.gg_mode >= 2:
        action[1] = min(float(action[1]), float(self.car_to_policy_speed(lim)))
        out = lim
        G['n_cut'] += 1
      else:
        G['n_shadow'] += 1
      ep = G['ep']
      if ep is None or now_t - ep['t1'] > 0.5:
        ep = G['ep'] = dict(t0=now_t, t1=now_t, n=0, cmax=0.0, why=set())
      ep['t1'], ep['n'], ep['cmax'] = now_t, ep['n'] + 1, max(ep['cmax'], cut)
      ep['why'].update(why)
      self.get_logger().warn(f"[grip] {'CUT' if self.gg_mode >= 2 else 'shadow'} {'+'.join(why)}: u {u:.2f} -> {lim:.2f} m/s (cut "
                             f"{cut:.2f}) at wheel {wheel:.2f}, steer {steer:+.3f}, right gap "
                             f"{'-' if gap != gap else f'{gap:.3f}'}, odom {odom_age * 1e3:.0f} ms; episode step {ep['n']} "
                             f"(max cut {ep['cmax']:.2f}), total {G['n_cut'] if self.gg_mode >= 2 else G['n_shadow']}")
    self.gg_row = (now_t, u, ceil, lim, out, '+'.join(why), gap, cut)

  def slipInit(self):
    '''slip_shape / slip_shape_win -> self.slip (utils/slip_shape.SlipShaper) or None (off)'''
    self.slip_mode = int(self.get_parameter('slip_shape').value or 0)
    self.slip, self.slip_row = None, None
    if self.slip_mode <= 0:
      return
    from utils.slip_shape import SlipShaper
    self.slip = SlipShaper.from_params(self.get_parameter('slip_shape_win').value)
    self.get_logger().warn(f"[slip] WHEEL-SPIKE THROTTLE SHAPING (12/17 Codex r195): {'ON' if self.slip_mode >= 2 else 'SHADOW (log only)'}, "
                           f"trigger s {self.slip.win[0]:.2f}-{self.slip.win[1]:.2f}, end s {self.slip.end_s:.2f} / "
                           f"{self.slip.dur:.2f} s, spike >= {self.slip.jump:.2f} m/s at {self.slip.w_lo:.1f}-{self.slip.w_hi:.1f} m/s, "
                           f"rise 2 -> 6 m/s^2 from the last sent command, floor wheel + {self.slip.floor_dv:.2f}")

  def slipStep(self, action, preview, fb_now, teleop_active, lost_for, dt):
    '''(12/17 Codex r195 3) action[1] (policy units) -> min(action[1], the shaped speed) on a triggered pass (mode 2); mode 1 logs'''
    S = self.slip
    clear, blk = self.ruleClear(preview, fb_now, teleop_active, lost_for)
    if self.carpv is None or self.carpv.hint is None or self.odom_speed is None:
      if S.ep is not None:
        S.cancel('no pose')
        self.get_logger().warn('[slip] episode cancelled: no pose')
      return
    tp = self.carpv.tp
    s_c = (int(self.carpv.hint) % int(tp.n)) * float(tp.ds)
    u = float(self.policy_to_car_speed(float(action[1])))
    n0, ep0 = S.n_trig, S.ep
    now = time.monotonic()
    out, row = S.step(now, s_c, u, abs(float(self.odom_speed)), getattr(self, 'vs_sent', None), dt, clear,
                      chain=self.slip_mode < 2)
    if ep0 is not None and S.ep is None and S.last is not None:
      L_ = S.last
      self.get_logger().warn(f"[slip] episode end ({L_.get('end', '?')}{': ' + '+'.join(blk) if blk else ''}): {L_['n']} steps, "
                             f"max cut {L_['cut_max']:.2f} m/s")
    if S.n_trig > n0:
      E = S.ep
      self.get_logger().warn(f"[slip] TRIGGER {S.n_trig} at s {s_c:.2f}: wheel {E['pre_w']:.2f} -> +{E['jump']:.2f} m/s "
                             f"{E['spike_age'] * 1e3:.0f} ms ago, last sent {E['prev0']:.2f}, steer +0.43 {(now - S.steer_t) * 1e3:.0f} ms "
                             f"ago ({'ON' if self.slip_mode >= 2 else 'shadow'})")
    self.slip_trig_n = S.n_trig
    if row is None:
      return
    if row['out'] < u - 1e-3:
      self.slip_cut_n = getattr(self, 'slip_cut_n', 0) + 1
      if self.slip_mode >= 2:
        action[1] = min(float(action[1]), float(self.car_to_policy_speed(row['out'])))
        self.slip_row = row
      self.get_logger().warn(f"[slip] {'SHAPE' if self.slip_mode >= 2 else 'WOULD shape'} +{row['age'] * 1e3:.0f} ms s {s_c:.2f}: "
                             f"u {u:.2f} -> {row['out']:.2f} m/s (cut {u - row['out']:.2f}, rate {row['rate']:.1f}), wheel {row['wheel']:.2f}")

  def slipHist(self, pol, fb_now, teleop_active, v_sent):
    '''after the publish: on a shaped step (mode 2) the RMA history gets the speed actually sent (as ggHist)'''
    if self.slip_mode < 2 or fb_now or teleop_active:
      return
    try:
      if hasattr(pol.actor, 'override_last') and getattr(pol.actor, 'prev_hist', None) is not None:
        a_h = pol.actor.hist[0, -1, pol.actor.obs_dim:].cpu().numpy().copy()
        a_h[1] = float(normalize_speed(float(self.car_to_policy_speed(v_sent)), pol.args.min_speed, pol.args.max_speed))
        pol.actor.override_last(a_h)
    except Exception as e:                         # noqa: BLE001
      self.get_logger().error(f'[slip] history failed: {e!r}', throttle_duration_sec=5.0)

  def ggHist(self, pol, fb_now, teleop_active, v_sent):
    '''after the publish: on a guard step (mode 2) the RMA history gets the speed actually sent (as hpAfter)'''
    row = self.gg_row
    if self.gg_mode < 2 or row is None or row[7] <= 1e-4 or fb_now or teleop_active:
      return
    try:
      if hasattr(pol.actor, 'override_last') and getattr(pol.actor, 'prev_hist', None) is not None:
        a_h = pol.actor.hist[0, -1, pol.actor.obs_dim:].cpu().numpy().copy()
        a_h[1] = float(normalize_speed(float(self.car_to_policy_speed(v_sent)), pol.args.min_speed, pol.args.max_speed))
        pol.actor.override_last(a_h)
    except Exception as e:                         # noqa: BLE001
      self.get_logger().error(f'[grip] history failed: {e!r}', throttle_duration_sec=5.0)

  def loadMain(self, save_dir):
    '''the main model: obs scale, RMA policy (TorchScript), one warm call; self.model_res = None or the exception. (12/17 ready)
    runs in a thread from node start (model_early): on the car the load took ~14 s AFTER the 5.8 s map / PF / race init'''
    try:
      t0_ = time.perf_counter()
      self.obs_rms = RunningMeanStd('agent_obs', self.obs_dim)
      self.obs_rms.load(save_dir, required=True)
      rma_ckpt = self.get_parameter('rma_ckpt').value
      tn_ = int(self.get_parameter('torch_threads').value or 0)
      if tn_ > 0:                         # (12/17 Codex r190 C) start-up CPU shortage: fewer torch intra-op threads (0 = unchanged)
        torch.set_num_threads(tn_)
      if rma_ckpt:
        self.actor = RmaPolicy(os.path.join(sim_path, rma_ckpt), self.obs_dim, self.device,
                               jit=bool(self.get_parameter('policy_jit').value), fuse=bool(self.get_parameter('policy_fuse').value))
      else:
        self.actor = torch.load(f'{save_dir}/actor.pt').to(self.device)
      # one forward pass now: the first real call took 1.8-3.1 s on the car (11/24 logs) while ~10 scans queued up
      t1_ = time.perf_counter()
      with torch.no_grad():
        self.actor(torch.zeros(self.obs_dim, dtype=torch.float32, device=self.device))
      if hasattr(self.actor, 'reset'):
        self.actor.reset()
      t2_ = time.perf_counter()
      if rma_ckpt:
        self.get_logger().info(f'[model] RMA {rma_ckpt}: history {self.actor.H} steps, z {self.actor.z_dim}; {self.actor.jit_note}; '
                               f'torch threads {torch.get_num_threads()}; load {t2_ - t0_:.1f} s = {self.actor.phase_note}, '
                               f'warm call {t2_ - t1_:.2f} s')
      self.get_logger().info('[model] agent load success')
      self.model_res = None
    except Exception as e:                # noqa: BLE001 (re-raised in __init__)
      self.model_res = e

  def topStart(self):
    '''(12/17 05:15) diag_top: a background thread samples /proc every 5 s -> self.top_txt = the diag_top busiest processes of the
    whole car ('name pid CPU %'). The start-up window 10-24 s after the first command is a whole-car CPU shortage (this process
    falls to ~53 % CPU while the load rises): this names the process that takes it'''
    if getattr(self, 'top_thread', None) is not None:
      return
    n_top, tck = int(self.get_parameter('diag_top').value), float(os.sysconf('SC_CLK_TCK'))

    def name_(pid):
      try:
        with open(f'/proc/{pid}/cmdline', 'rb') as f_:
          a_ = [q.decode(errors='ignore') for q in f_.read().split(b'\0') if q]
        if not a_:
          return '?'
        b_ = os.path.basename(a_[0])
        if b_.startswith('python') or b_ in ('ros2', 'bash', 'sh') and len(a_) > 1:
          rest_ = [q for q in a_[1:] if not q.startswith('-')]
          return (b_ + ' ' + ' '.join(os.path.basename(q) for q in rest_[:2]))[:48]
        return b_[:32]
      except Exception:                    # noqa: BLE001
        return '?'

    def loop():
      prev, t_prev = {}, time.monotonic()
      while True:
        try:
          cur = {}
          for pid in os.listdir('/proc'):
            if pid.isdigit():
              try:
                with open(f'/proc/{pid}/stat') as f_:
                  q_ = f_.read().rsplit(')', 1)[1].split()
                cur[pid] = int(q_[11]) + int(q_[12])          # utime + stime [ticks]
              except Exception:            # noqa: BLE001
                pass
          now_ = time.monotonic()
          dt_ = max(now_ - t_prev, 1e-3)
          use = sorted(((cur[p_] - prev[p_]) / tck / dt_ * 100, p_) for p_ in cur if p_ in prev)[::-1][:n_top]
          if prev:
            self.top_txt = ', '.join(f'{name_(p_)} {p_} {u_:.0f} %' for u_, p_ in use if u_ >= 1.0)
          prev, t_prev = cur, now_
        except Exception as e:             # noqa: BLE001
          self.top_txt = f'failed {e!r}'
        time.sleep(5.0)

    self.top_thread = threading.Thread(target=loop, daemon=True, name='diag_top')
    self.top_thread.start()

  def readyTick(self, pdt_):
    '''(12/17 Codex r190 C) per /drive message while the keyboard holds the car before the first release: one '[ready]' line per
    second (PF results / s, /drive / s, invalid previews, /drive gaps > ready_gap) and 'OK to release' after ready_n good seconds'''
    R = self.rdy
    if R['done'] or int(self.get_parameter('ready_n').value or 0) <= 0:
      return
    if R.get('t_first') is None:
      R['t_first'] = time.monotonic()              # the first /drive: the start-up disturbance comes 10-24 s after it
    if self.teleop_time is None:
      return                                       # never held by the keyboard yet
    if not self.teleopActive():
      R['done'] = True
      self.get_logger().warn(f"[ready] released ({'after ' + str(R['ok']) + ' good s in a row' if R['ok'] else 'NOT ready: 0 good s in a row'})")
      self.preflightEnd()
      return
    now = time.monotonic()
    if R['t0'] is None:
      R.update(t0=now, cmd=0, gap=0, inval=0, pf0=self.pf_res_n)
      return
    R['cmd'] += 1
    if pdt_ == pdt_ and pdt_ > float(self.get_parameter('ready_gap').value):
      R['gap'] += 1
    dt_ = now - R['t0']
    if dt_ < 1.0:
      return
    pf_hz, cmd_hz = (self.pf_res_n - R['pf0']) / dt_, R['cmd'] / dt_
    started = self.carpv is not None and bool(getattr(self.carpv, 'started', False))
    rpf_, rcmd_ = float(self.get_parameter('ready_pf').value), float(self.get_parameter('ready_cmd').value)
    rgaps_ = int(self.get_parameter('ready_gaps').value or 0)
    why_ = []                                      # (12/17 05:15) every reason of a NOT OK second, in words
    if not started:
      why_.append('no pose yet')
    if pf_hz < rpf_:
      why_.append(f'PF {pf_hz:.1f} Hz < {rpf_:.0f}')
    if cmd_hz < rcmd_:
      why_.append(f'cmd {cmd_hz:.1f} Hz < {rcmd_:.0f}')
    if R['inval'] > 0:
      why_.append(f"{R['inval']} invalid poses")
    if R['gap'] > rgaps_:
      why_.append(f"{R['gap']} gaps > {float(self.get_parameter('ready_gap').value) * 1e3:.0f} ms")
    good = not why_
    R['ok'] = R['ok'] + 1 if good else 0
    need = int(self.get_parameter('ready_n').value)
    since_ = now - R['t_first']
    young = since_ < float(self.get_parameter('ready_min_s').value)
    if young:
      R['ok'] = min(R['ok'], need - 1)            # never 'OK' inside the start-up window (2344 / 2347 were fast at +3..13 s, slow after)
      why_.append(f"start-up window: wait until {float(self.get_parameter('ready_min_s').value):.0f} s after the first command")
    ok_now = R['ok'] >= need
    self.get_logger().info(f"[ready] {'OK' if ok_now else 'NOT OK'}: PF {pf_hz:.1f} Hz, cmd {cmd_hz:.1f} Hz, invalid {R['inval']}, "
                           f"gaps {R['gap']} ({min(R['ok'], need)}/{need} good s, {since_:.0f} s since the first command)"
                           + ('' if ok_now or not why_ else ' <- ' + '; '.join(why_)))
    if R['ok'] >= need and not R['said']:
      R['said'] = True
      self.get_logger().warn(f'[ready] OK to release ({need} s in a row: PF >= {float(self.get_parameter("ready_pf").value):.0f} Hz, '
                             f'cmd >= {float(self.get_parameter("ready_cmd").value):.0f} Hz, 0 invalid, 0 gaps)')
    elif R['ok'] == 0 and R['said']:
      R['said'] = False
      self.get_logger().warn('[ready] NOT ready any more (timing / localization disturbed): wait')
    R.update(t0=now, cmd=0, gap=0, inval=0, pf0=self.pf_res_n)
    self.preflightTick(now)

  def preflightInit(self):
    '''(12/17 edge-case audit) battery reading for the preflight lines: raw /sensors/core messages (decoded only for the line)'''
    self.pfl = dict(t=None, bat=None, sub=None, typ=None, n=0)
    if float(self.get_parameter('preflight_s').value or 0.0) <= 0 or float(self.get_parameter('preflight_bat_min').value or 0.0) <= 0:
      return
    try:
      from vesc_msgs.msg import VescStateStamped
      self.pfl['typ'] = VescStateStamped
      self.pfl['sub'] = self.create_subscription(VescStateStamped, '/sensors/core',
                                                 lambda m: self.pfl.__setitem__('bat', (m, time.monotonic())), 1, raw=True)
    except Exception as e:                # noqa: BLE001 (log only: no battery line)
      self.get_logger().warn(f'[preflight] no battery reading: {e!r}')

  def preflightEnd(self):
    '''the first release: the battery subscription goes (no callbacks while driving)'''
    P_ = getattr(self, 'pfl', None)
    if P_ is not None and P_.get('sub') is not None:
      try:
        self.destroy_subscription(P_['sub'])
      except Exception:                   # noqa: BLE001
        pass
      P_['sub'] = None

  def preflightTick(self, now):
    '''(12/17 edge-case audit) while held before the first release, every preflight_s: battery volts + foreign publishers'''
    P_ = getattr(self, 'pfl', None)
    ps_ = float(self.get_parameter('preflight_s').value or 0.0)
    if P_ is None or ps_ <= 0 or (P_['t'] is not None and now - P_['t'] < ps_):
      return
    P_['t'] = now
    P_['n'] += 1
    try:
      bmin_ = float(self.get_parameter('preflight_bat_min').value or 0.0)
      if bmin_ > 0 and P_.get('typ') is not None:
        b_ = P_.get('bat')
        if b_ is None:
          self.get_logger().warn('[preflight] battery: no /sensors/core message yet (VESC driver up?)')
        else:
          from rclpy.serialization import deserialize_message
          v_ = float(deserialize_message(b_[0], P_['typ']).state.voltage_input)
          if v_ < bmin_:
            self.get_logger().error(f'[preflight] BATTERY LOW {v_:.1f} V < {bmin_:.1f} V: change the pack before the race '
                                    f'(12/17 runs started at 15.9-16.6 V; lower = less punch out of the hairpins)')
          elif P_['n'] == 1 or P_['n'] % 4 == 0:
            self.get_logger().info(f'[preflight] battery {v_:.1f} V (>= {bmin_:.1f} V)')
      exp_ = (('/scan', 1), ('/drive', 1), ('/teleop', 1), ('/odom', 1), ('/ackermann_cmd', 1), ('/key_vel', 1), ('/initialpose', 1))
      bad_ = []
      for t_, n_ in (exp_ if callable(getattr(self, 'count_publishers', None)) else ()):   # (PC replay stand-ins: no graph)
        c_ = int(self.count_publishers(t_))
        if c_ > n_:
          bad_.append(f'{t_} {c_} (ours {n_})')
      if bad_:
        self.get_logger().error('[preflight] FOREIGN PUBLISHERS on our topics: ' + ', '.join(bad_)
                                + ' -> another car / laptop on this Wi-Fi with ROS_DOMAIN_ID '
                                + str(os.environ.get('ROS_DOMAIN_ID', '0')) + ' (or a 2nd keyboard / a leftover process): '
                                'tell the lab before r (/key_vel 2 = a second key_teleop, e.g. drive_session.sh --teleop)')
      elif P_['n'] == 1:
        self.get_logger().info('[preflight] topics: no foreign publishers (one each on /scan /drive /teleop /odom /ackermann_cmd)')
    except Exception as e:                # noqa: BLE001 (log only)
      self.get_logger().warn(f'[preflight] check failed: {e!r}', throttle_duration_sec=10.0)

  def policy_to_car_speed(self, v):
    '''policy [min_speed, cap] -> car [speed_min, cap], linear; identity when the remap is off'''
    if self.remap is None:
      return v
    lo, cap, vmin = self.remap
    return vmin + (v - lo) * (cap - vmin) / (cap - lo)

  def car_to_policy_speed(self, s):
    '''
      /odom speed -> the speed the policy believes it is driving. Inverse of policy_to_car_speed above
      speed_min; below it (starting from rest) 0..speed_min maps to 0..min_speed so the reading stays
      continuous and 0 stays 0.
    '''
    if self.remap is None:
      return s
    lo, cap, vmin = self.remap
    if s < vmin:
      return max(s, 0.0) * lo / vmin
    return lo + (s - vmin) * (cap - lo) / (cap - vmin)

  def onInitialPose(self, m):
    '''a pose given by hand (map frame): forget the current pose and search the start again around it'''
    q = m.pose.pose.orientation
    self.pose_hint = (float(m.pose.pose.position.x), float(m.pose.pose.position.y), float(2 * np.arctan2(q.z, q.w)))
    self.click_pending = self.pose_hint     # (12/17 grid fix) the grid prior stays out until the search near this click succeeds
    self.pose_hint_odom = self.odom_pose    # the car keeps moving after the click: the hint follows odom (hintNow)
    self.start_gen = getattr(self, 'start_gen', 0) + 1     # (12/16 r174 D5) a search still running from before is discarded
    self.carpv.started = False
    self.start_try = -1e9
    R = getattr(self, 'race', None)
    if R is not None and R.state == 'hold':  # (12/16 race mode) a hand-given pose ends the hold: the normal start (s / click / r)
      R.state, R.armed, R.accepted = 'drive', False, None
      self.raceSearchNice()
      R.det.reset()
      self.get_logger().warn('[race] hold ended by a hand-given pose (loc_gui): normal start')
    self.get_logger().info(f'[preview] initial pose from {m.header.frame_id or "?"}: x {self.pose_hint[0]:.2f} '
                           f'y {self.pose_hint[1]:.2f} yaw {np.degrees(self.pose_hint[2]):.0f} deg -> searching near it')

  def zoneCap(self):
    '''straight / curve speed cap from the race line ahead of the last valid pose (see the zone_* parameters)'''
    cc = float(self.get_parameter('zone_cap_curve').value)
    if cc <= 0 or self.carpv is None or not self.carpv.started or self.carpv.hint is None:
      return
    tp = self.carpv.tp
    if getattr(self, 'zone_tp', None) is not tp:            # curvature of this course's race line (once per direction)
      xy = np.asarray(tp.xy, float)
      d1 = np.roll(xy, -1, 0) - xy
      h = np.arctan2(d1[:, 1], d1[:, 0])
      ds = np.maximum(np.hypot(d1[:, 0], d1[:, 1]), 1e-3)
      dh = np.roll(h, -1) - h
      k = np.abs(np.arctan2(np.sin(dh), np.cos(dh))) / ds          # closed loop: wrap-safe heading change per meter
      self.zone_k = np.convolve(np.r_[k[-2:], k, k[:2]], np.ones(5) / 5, mode='valid')     # smooth over ~5 points
      self.zone_tp, self.zone_ds = tp, float(np.median(ds))
    cs = float(self.get_parameter('zone_cap_straight').value) or 8.0
    v = max(self.odom_speed or 0.0, 0.0)
    look = max(v * v - cc * cc, 0.0) / (2 * float(self.get_parameter('zone_brake').value)) + float(self.get_parameter('zone_margin').value)
    n = max(int(look / self.zone_ds), 1)
    i = int(self.carpv.hint)
    ahead = self.zone_k[(i + np.arange(n)) % len(self.zone_k)]
    cap = cc if ahead.max() > float(self.get_parameter('zone_curv').value) else cs
    if cap != self.speed_limit:
      self.speed_limit = cap
      self.get_logger().info(f"[zone] {'CURVE' if cap == cc else 'straight'} cap {cap:.1f} m/s (looking {look:.1f} m ahead)",
                             throttle_duration_sec=0.0)

  def hintNow(self):
    '''the clicked pose moved by the odom motion since the click (12/02: at 4 m/s the car is 2 m away 0.5 s later, outside
    the +-1 m search around the click, and a failed search kept retrying around the old spot)'''
    h, o0, o1 = self.pose_hint, getattr(self, 'pose_hint_odom', None), self.odom_pose
    if h is None or o0 is None or o1 is None:
      return h
    c0, s0 = np.cos(o0[2]), np.sin(o0[2])
    dx, dy = o1[0] - o0[0], o1[1] - o0[1]
    fx, fy = c0 * dx + s0 * dy, -s0 * dx + c0 * dy            # motion in the car frame at the click
    ch, sh = np.cos(h[2]), np.sin(h[2])
    dyaw = float(np.arctan2(np.sin(o1[2] - o0[2]), np.cos(o1[2] - o0[2])))
    return (h[0] + ch * fx - sh * fy, h[1] + sh * fx + ch * fy, float(np.arctan2(np.sin(h[2] + dyaw), np.cos(h[2] + dyaw))))

  def startSearch(self, ranges, angles, odom, hint, click=None, gen=None):
    '''background start search (see trackPreview); sets carpv.started when the pose is found'''
    t0 = time.monotonic()
    try:
      with self.loc_lock:
        if gen is not None and gen != getattr(self, 'start_gen', 0):
          return                    # (r174 D5) superseded before it began (a race restart got the lock first): nothing touched
        if self.carpv.hyps and hint is None:
          ok, msg = self.carpv.track_hyps(ranges, angles, odom)      # ambiguous start: follow the candidates (cheap)
        else:
          ok, msg = self.carpv.start(ranges, angles, odom, hint=hint)
        if gen is not None and gen != getattr(self, 'start_gen', 0):
          # (12/16 r174 D5) a click / relocation came in while this search ran: its result is not used (the course-wide
          # search from the first scan won against the click in the sim and started 2-17 m off -> wall / rear-end)
          self.carpv.started = False
          ok, msg = False, f'localization: start search superseded by a newer pose hint -> discarded ({msg})'
        if ok:
          with self.loc_cv:
            self.loc_job, self.loc_result = None, None              # no pose from before this start
            self.sh, self.sh_last = None, None
    except Exception as e:                # noqa: BLE001 (never kill the node from this thread)
      ok, msg = False, f'localization: start search failed: {e!r}'
    dt = time.monotonic() - t0
    self.start_try = time.monotonic()
    self.start_wait = 0.0 if self.carpv.hyps else max(0.5, 2.0 * dt)
    if msg is not None:
      self.start_note = (bool(ok), hint is not None, str(msg))     # (12/17 P49) for the operator line (startNote)
    if msg is None:
      return
    if hint is not None and click is not None and self.pose_hint is click:
      self.pose_hint = None if ok else self.pose_hint
      if ok:
        msg += ' (near the given pose)'
    if ok:
      # (12/17 grid fix) where the pose came from (the grid prior compares its own pose with it; 'auto' learns only from such fixes)
      user_ = click is not None and getattr(self, 'click_pending', None) is click
      try:
        p_ = tuple(float(q) for q in self.carpv.loc.pose)
      except Exception:                   # noqa: BLE001
        p_ = None
      if p_ is not None:
        self.loc_fix = dict(t=time.monotonic(), src='click' if user_ else 'start',
                            share=float(getattr(self.carpv, 'start_share', 0.0) or 0.0), pose=p_)
      if user_:
        self.click_pending = None
      G_ = getattr(self, 'race', None) and self.race.get('grid')
      if G_ is not None:
        G_.carried = False                # a fresh pose: the carry that made the grid prior search is over
    # one call site per severity: rclpy (Foxy) raises if the same line logs at another severity (11/25 review)
    if ok:
      self.get_logger().info(f'[preview] {msg} ({dt:.2f} s, in the background)')
      if not (getattr(self, 'rdy', None) or {}).get('done', True):    # (12/17 P49) before the first release only
        q_ = self.carpv.loc.pose
        self.get_logger().warn('[ready] POSE FOUND ' + ('from your click' if hint is not None else 'AUTOMATICALLY')
                               + f': x {q_[0]:.2f} y {q_[1]:.2f} heading {np.degrees(q_[2]):.0f} deg'
                               + ('' if hint is not None else ' -> check it in loc_gui; wrong = click the right place (the click wins)'))
    else:
      self.get_logger().error(f'[preview] {msg} ({dt:.2f} s, in the background)', throttle_duration_sec=2.0)

  def startNote(self):
    '''(12/17 P49) without a pose there is no /drive, so no [ready] line: tell the operator every 3 s whether a click is needed'''
    if (getattr(self, 'rdy', None) or {}).get('done', True):
      return
    n_ = getattr(self, 'start_note', None)
    if getattr(self, 'click_pending', None) is not None:
      t_ = 'searching near your click'
    elif n_ is None:
      t_ = 'searching the start pose (first search, a few s): no click needed yet'
    elif 'ambiguous' in n_[2]:
      t_ = 'CLICK NEEDED: several places on the course look like this one -> click where the car stands in loc_gui'
    else:
      t_ = 'CLICK NEEDED: the search found no reliable pose -> click where the car stands in loc_gui'
    self.get_logger().warn(f'[ready] NOT OK: no pose yet. {t_}', throttle_duration_sec=3.0)

  def trackPreview(self, scan_msg):
    '''localization + preview features (utils/localizer.CarPreview); None until the start pose is found'''
    if self.odom_pose is None:
      self.get_logger().warn('[preview] no odom pose yet', throttle_duration_sec=1.0)
      return None
    ranges = np.asarray(scan_msg.ranges, np.float64)
    angles = scan_msg.angle_min + np.arange(len(ranges)) * scan_msg.angle_increment
    if not self.carpv.started:
      self.startNote()
      # the start search runs in a background thread (12/02: on Qualify1202 one search took 2.4 s on the Jetson and
      # blocked this node: clicks and /odom were not handled, the car could not even start). Meanwhile the LiDAR-only
      # fallback drives (scanCallback); a click (/initialpose) is used by the next search, which starts at once.
      th = getattr(self, 'start_thread', None)
      if th is not None and th.is_alive():
        return None
      if self.pose_hint is None and time.monotonic() - self.start_try < getattr(self, 'start_wait', 0.5):
        return None
      click = self.pose_hint
      hint = self.hintNow()
      args = (ranges.copy(), angles.copy(), tuple(self.odom_pose), hint, click, getattr(self, 'start_gen', 0))
      self.start_thread = threading.Thread(target=self.startSearch, args=args, daemon=True)
      self.start_thread.start()
      return None
    t0 = time.monotonic()
    self.zoneCap()
    cap = self.speed_limit if self.speed_limit > 0 else None
    st_ = scan_msg.header.stamp
    stamp = float(st_) if isinstance(st_, (int, float)) else st_.sec + 1e-9 * st_.nanosec
    if getattr(self, 'loc_async', False):
      res = self.locAsync(ranges, angles, stamp)
      if res is None:
        return None                  # first pose after a start not computed yet (one scan)
      pose, valid, info, dt = res
      feat, pose, valid, info = self.carpv.features_from_pose(pose, valid, info, cap)
    else:
      with self.loc_lock:
        feat, pose, valid, info = self.carpv.features(ranges, angles, self.odom_pose, cap, stamp=stamp)
      dt = time.monotonic() - t0
    if info.get('switched'):
      self.get_logger().warn(f"[preview] {info['switched']}")
    if pose is not None:
      m = PoseStamped()
      m.header.stamp = scan_msg.header.stamp
      m.header.frame_id = 'map' if valid else 'map_lost'
      m.pose.position.x, m.pose.position.y = float(pose[0]), float(pose[1])
      m.pose.position.z = float(info.get('res', 0.0)) if np.isfinite(info.get('res', np.inf)) else -1.0   # ICP residual [m]
      m.pose.orientation.z, m.pose.orientation.w = float(np.sin(pose[2] / 2)), float(np.cos(pose[2] / 2))
      self.loc_pub.publish(m)
    # (12/16 19:10, r174 D4) diagnostic: a valid pose that moved > 0.3 m more than the wheel odometry since the last valid one
    # (the 0.5-1 m one-scan steps in today's logs are expected to go with odom queue 1; this line says if they did not)
    jp_ = getattr(self, 'jump_prev', None)
    if valid and pose is not None and self.odom_pose is not None:
      if jp_ is not None and time.monotonic() - jp_[2] < 0.2:
        pr_ = self.carpv.propagate(jp_[0], jp_[1], self.odom_pose)
        e_ = float(np.hypot(pose[0] - pr_[0], pose[1] - pr_[1]))
        if e_ > 0.3:
          self.jump_n = getattr(self, 'jump_n', 0) + 1
          self.get_logger().warn(f'[loc] pose step {e_:.2f} m against the wheel odometry ({self.jump_n} so far)',
                                 throttle_duration_sec=1.0)
      self.jump_prev = (np.array(pose, float), tuple(self.odom_pose), time.monotonic())
    if valid and getattr(self, 'ramp', None) is not None and self.ramp.get('laps', 0) > 0 and self.carpv.hint is not None:
      # lap counter: the race-line index wraps from the last fifth to the first fifth while localized
      n, i = len(self.carpv.tp.xy), int(self.carpv.hint)
      if self.lap_last_i is not None and self.lap_last_i > 0.8 * n and i < 0.2 * n:
        self.lap_count += 1
        self.get_logger().warn(f'[lap] lap {self.lap_count} done')
      self.lap_last_i = i
    if valid:
      self.lost_since = None
    elif self.lost_since is None:
      self.lost_since = time.monotonic()
    self.gg_vals = (getattr(self, 'gg_vals', (None, None, None))[1], bool(valid), stamp)   # (12/17 grip guard T: this + previous preview)
    if not valid and getattr(self, 'rdy', None) is not None:
      self.rdy['inval'] += 1                          # (12/17 [ready] line)
    if not valid:
      if getattr(self, 'fb', None) is not None:
        msg = f': LiDAR-only fallback after {self.lost_switch:.1f} s, searching the pose'
      elif self.lost_stop > 0:
        msg = f': stopping after {self.lost_stop:.1f} s'
      else:
        msg = ': driving on LiDAR only (preview valid = 0)'
      self.get_logger().warn('[preview] localization lost' + msg, throttle_duration_sec=1.0)
    if time.monotonic() - self.loc_last_report > 5.0:
      now_r = time.monotonic(); dt_r = now_r - self.loc_last_report
      self.loc_last_report = now_r
      self.get_logger().info(f'[preview] valid {self.carpv.n_valid / max(self.carpv.n, 1) * 100:.1f}% of {self.carpv.n} scans, '
                             f'e_y {feat[0]:+.2f} m, step {dt * 1e3:.1f} ms')
      try:                                   # (12/16 GPT r145) localization throughput + rejection diagnostics every 5 s
        lc = getattr(self.carpv, 'loc', None); st_ = dict(getattr(lc, 'stats', {}) or {}); pf_ = dict(getattr(lc, 'pf_stats', {}) or {})
        prev = getattr(self, 'diag_prev', None) or {}
        d_ = {k: st_.get(k, 0) - prev.get(k, 0) for k in ('steps', 'accepted', 'recovered')}
        gr = pf_.get('gate_reject', 0) - prev.get('gate_reject', 0)
        ms_ = pf_.get('ms') or []
        dn = getattr(self.h2h, 'n_detect', None) if self.h2h is not None else None
        sysd_ = ''
        try:                                 # (12/17 Codex r190 C) who takes the CPU in the start-up window: this process's CPU share,
          import resource                    # load, involuntary context switches, free memory (memory pressure / kswapd)
          ru_, pt_ = resource.getrusage(resource.RUSAGE_SELF), time.process_time()
          sp_ = getattr(self, 'sys_prev', None)
          if sp_ is not None:
            mem_ = ''
            with open('/proc/meminfo') as f_m:
              for ln_ in f_m:
                if ln_.startswith('MemAvailable'):
                  mem_ = f', mem free {int(ln_.split()[1]) / 1048576:.2f} GB'
                  break
            sysd_ = (f' | process CPU {(pt_ - sp_[0]) / max(dt_r, 1e-3) * 100:.0f} %, load {os.getloadavg()[0]:.1f}, '
                     f'invol. switches {ru_.ru_nivcsw - sp_[1]}{mem_}')
            if int(self.get_parameter('diag_top').value or 0) > 0:
              self.topStart()
              sysd_ += f" | top {getattr(self, 'top_txt', '') or '-'}"   # (12/17 05:15) who else takes the CPU (whole car)
          self.sys_prev = (pt_, ru_.ru_nivcsw)
        except Exception:                    # noqa: BLE001
          pass
        self.get_logger().info(f"[diag] PF {d_['steps'] / max(dt_r, 1e-3):.1f} steps/s, accepted {d_['accepted']}, gate rejects {gr}, "
                               f"recovered {d_['recovered']}, PF ms p95 {np.percentile(ms_[-200:], 95) if len(ms_) else float('nan'):.1f}, "
                               f"det {getattr(self, 'det_n', 0) - getattr(self, 'det_n_prev', 0)} in {dt_r:.1f} s" + sysd_)
        self.diag_prev = dict(st_, gate_reject=pf_.get('gate_reject', 0)); self.det_n_prev = getattr(self, 'det_n', 0)
      except Exception as e:                 # noqa: BLE001
        self.get_logger().error(f'[diag] failed: {e!r}', throttle_duration_sec=10.0)
    if valid and pose is not None:
      self.pp_pose = self.carpv.ref_pose(pose)           # (12/16) restart steering without H2H
      self.last_valid_pose = (float(pose[0]), float(pose[1]), float(pose[2]))   # (12/16) relocate search
      self.reloc_k, self.reloc_active = 0, False
      if self.odom_pose is not None:                     # (12/16 21:00) race crash-place anchors (raceAnchors)
        try:
          od_, now_g = tuple(self.odom_pose), time.monotonic()
          gp_ = getattr(self, 'good_prev', None)
          if gp_ is None or now_g - gp_[2] > 0.2:
            self.good_t0 = now_g
          else:
            pr_g = self.carpv.propagate(gp_[0], gp_[1], od_)
            if float(np.hypot(pose[0] - pr_g[0], pose[1] - pr_g[1])) > 0.3:
              self.good_t0 = now_g                       # a pose step against the wheel odometry: the streak starts again
          self.good_prev = (np.array(pose, float), od_, now_g)
          self.last_valid_odom = od_
          if now_g - getattr(self, 'good_t0', now_g) >= 0.5:
            self.last_good = (np.array(pose, float), od_)
        except Exception:                                # noqa: BLE001
          pass
    if self.ptk is not None:
      self.ptk_pose = tuple(float(v) for v in getattr(self, 'ptk_ref', self.carpv.ref_pose)(pose)) if (valid and pose is not None) else None
      self.ptk_scan = (ranges, angles)
    if getattr(self, 'pc_win', None) and valid and pose is not None and self.carpv.hint is not None:
      try:                                               # (12/16) passage controller pose
        s_now = int(self.carpv.hint) * self.carpv.tp.ds
        pre_ = float(self.get_parameter('passage_pre').value) + 1.0
        if any(a_ - pre_ <= s_now <= b_ for a_, b_, _ in self.pc_win):
          px_, py_, yw_ = (float(v) for v in pose[:3])
          self.pc_dbg = dict(raw=(px_, py_, yw_), okA=0.0, engaged=getattr(self, 'pc_dbg', {}).get('engaged', 0))
          if self.pc_det is not None:
            r_ = np.asarray(ranges, float); a_r = np.asarray(angles, float); n_ = min(len(r_), len(a_r))
            r_, a_r = r_[:n_], a_r[:n_]
            ok_ = np.isfinite(r_) & (r_ > 0.05) & (r_ < 6.0)
            xs, ys = (r_ * np.cos(a_r))[ok_][::2], (r_ * np.sin(a_r))[ok_][::2]
            lx_, ly_ = px_ + self.pc_det.laser_x * np.cos(yw_), py_ + self.pc_det.laser_x * np.sin(yw_)
            T_, okA = self.pc_det._align(xs, ys, lx_, ly_, yw_)
            self.pc_dbg['okA'] = float(okA)
            if okA:
              yw_ = yw_ + float(T_[2])
              lx_, ly_ = lx_ + float(T_[0]), ly_ + float(T_[1])
              px_, py_ = lx_ - self.pc_det.laser_x * np.cos(yw_), ly_ - self.pc_det.laser_x * np.sin(yw_)
              self.pc_align_ok += 1
          t_now_ = time.monotonic()
          if self.pc_pose is not None and 0.0 < t_now_ - self.pc_t < 0.2:      # yaw rate from successive aligned poses (EMA)
            r_new = ((yw_ - self.pc_pose[2] + np.pi) % (2 * np.pi) - np.pi) / (t_now_ - self.pc_t)
            self.pc_r = 0.5 * getattr(self, 'pc_r', 0.0) + 0.5 * r_new
          else:
            self.pc_r = 0.0
          # (12/16 GPT r149 P0) remember whether THIS pose is scan-aligned (with passage_align on, a rejected alignment -> slow fallback)
          self.pc_aligned = (self.pc_det is None) or bool(locals().get('okA', False))
          self.pc_pose, self.pc_t = (px_, py_, yw_), t_now_
      except Exception as e:                             # noqa: BLE001
        self.get_logger().error(f'[passage] pose failed: {e!r}', throttle_duration_sec=2.0)
    if getattr(self, 'hsc', None) is not None:
      try:                                               # (12/17) hairpin + S controller pose (scan-to-map aligned)
        self.hscPose(ranges, angles, pose, valid, stamp)
      except Exception as e:                             # noqa: BLE001
        self.hsc['pose'] = None
        self.get_logger().error(f'[hsc] pose failed: {e!r}', throttle_duration_sec=2.0)
    if self.h2h is not None:
      if not getattr(self, 'loc_async', False) and valid and pose is not None:
        self.h2hDetect(ranges, angles, pose, stamp)     # sync: this scan with its own pose
      self.mask_pose = (np.array(pose[:3], float) if pose is not None else None, bool(valid), time.monotonic())   # (P46 h2h_mask_side)
      self.cb_sec = 'h2h step'
      feat = self.h2hStep(feat, pose, valid, info, stamp)
    return feat

  def ptkHoldover(self, seq):
    '''(12/16) the scan after command `seq` did not come through: send the command the tracker predicted for it (once)'''
    nx = self.ptk_next
    if nx is None or nx[0] != seq or self.ptk_seq != seq or self.ptk_held is not None        or self.teleopActive():
      return None
    _, su, sv_, _ = nx
    msg = AckermannDriveStamped()
    g_ = self.prim.cmd_gain[0] if su > 0 else self.prim.cmd_gain[1]
    sg_ = self.gain_left if su > 0 else self.gain_right
    msg.drive.steering_angle = float(np.clip(su * self.prim.args.max_steer * g_ * sg_, self.steer_min, self.steer_max))
    msg.drive.speed = float(self.policy_to_car_speed(sv_))
    self.ptk_held = (su, sv_)
    self.ptk_hold_n += 1
    self.drive_pub.publish(msg)
    return msg

  def ptkHoldWorker(self):
    while True:
      self.ptk_ev.wait()
      self.ptk_ev.clear()
      nx = self.ptk_next
      if nx is None:
        continue
      time.sleep(max(nx[3] + 0.033 - time.monotonic(), 0.0))     # the next command is due after 25 ms
      try:
        self.ptkHoldover(nx[0])
      except Exception as e:                             # noqa: BLE001 (never kill the node)
        self.get_logger().error(f'[passage] hold-over failed: {e!r}', throttle_duration_sec=2.0)

  def ptkStep(self, stamp, action, pol, cap, fb_now, teleop_active):
    '''(12/16) passage tracker: observer on every scan; inside its window it replaces the policy's action (True = it drives)'''
    k = self.ptk
    n = 1 if self.ptk_t is None else int(round((stamp - self.ptk_t) / 0.025))
    self.ptk_t = stamp
    if n > 20 or n < 0:                                  # a gap (node paused): start again
      k.clear()
    for _ in range(min(max(n - 1, 0), 4) if 0 <= n <= 20 else 0):     # lost scans: the model runs on with the command sent then
      k.update(None, float(self.odom_speed or 0.0))
      if self.ptk_held is not None:
        self.ptk_sent = self.ptk_held                    # (hold-over command)
      k.push(self.ptk_sent[0], self.ptk_sent[1])
    self.ptk_held, self.ptk_next = None, None
    v_ = float(self.car_to_policy_speed(self.odom_speed or 0.0))
    if k.sl is not None and self.ptk_scan is not None:
      k.update_scan(self.ptk_scan[0], self.ptk_scan[1], self.ptk_pose, v_)
    else:
      k.update(self.ptk_pose, v_)
    hh = getattr(self, 'h2h', None)
    ot_ = hh is not None and hh.active and ((hh.res or {}).get('mode') == 'OT' or (hh.res or {}).get('path') is not None)
    if fb_now or teleop_active or ot_ or not k.inside():
      self.ptkPassLog(stamp)
      sl_ = [float(q) for q in str(self.get_parameter('passage_track_slow').value or '').split(':') if q]
      if len(sl_) == 3 and not teleop_active and self.carpv is not None and self.carpv.hint is not None          and sl_[0] <= int(self.carpv.hint) * self.carpv.tp.ds <= sl_[1]:
        action[1] = min(float(action[1]), normalize_speed(sl_[2], pol.args.min_speed, pol.args.max_speed))
      return False
    up = float(self.slew_cfg[0]) if self.slew_cfg else 6.0
    dn = float(self.slew_cfg[1]) if self.slew_cfg else 9.0
    lo, lv = (self.slew_low_down if self.slew_low_down > 0 else dn), self.slew_low_v
    self.ptk_lim = lambda vp, v_, x3: min(max(v_, vp - (lo if x3 < lv else dn) * 0.025), vp + up * 0.025)
    st, v = k.command(self.ptk_lim)
    action[0] = st
    action[1] = normalize_speed(min(v, cap) if cap > 0 else v, pol.args.min_speed, pol.args.max_speed)
    self.ptk_hits += 1
    q = self.ptk_pass                                    # one log line per pass (car test: the offset decides about the next speed step)
    if q is None:
      q = self.ptk_pass = dict(n=0, t0=stamp, d=0.0, s=0.0, up=k.n_up, al=k.n_al, hold=self.ptk_hold_n, vmin=9.0, frac=1.0)
    q['n'] += 1
    if 28.0 <= k.s_now <= 35.0:
      q['vmin'], q['frac'] = min(q['vmin'], float(self.odom_speed or 0.0)), min(q['frac'], float(k.frac))
      if k.d_now > q['d']:
        q['d'], q['s'] = float(k.d_now), float(k.s_now)
    return True

  def ptkPassLog(self, stamp):
    '''(12/16) the car left the tracker's window: report the pass'''
    q, k = self.ptk_pass, self.ptk
    self.ptk_pass = None
    if q is None or q['n'] < 20:
      return
    self.ptk_passes += 1
    self.get_logger().info(f"[passage] pass {self.ptk_passes}: {stamp - q['t0']:.2f} s, largest offset in the passage {q['d'] * 100:.1f} cm at s {q['s']:.1f}, "
                           f"lowest speed {q['vmin']:.2f} m/s, scans aligned {k.n_al - q['al']}/{k.n_up - q['up']} (worst share of beams {q['frac']:.2f}), "
                           f"steering delay {k.dhat * 25:.0f} ms, speed scale {k.q:.3f}, hold-over commands {self.ptk_hold_n - q['hold']}")

  def locAsync(self, ranges, angles, stamp):
    '''
      loc_async: hand this scan to the localization thread (it takes the newest scan whenever it is free) and use
      its newest pose, moved on by the wheel odometry from that scan to this one -> (pose, valid, info, step time)
    '''
    rc_ = ranges.copy()
    with self.loc_cv:
      self.loc_job = (rc_, angles, tuple(self.odom_pose), stamp)
      self.loc_cv.notify()
      res = self.loc_result
    if self.loc_still_m > 0:             # (12/17 P39 / Codex r194 6.9) recent scans for the standing exception's scan check
      ls_ = self.loc_scans
      ls_.append((stamp, rc_))
      while ls_ and stamp - ls_[0][0] > self.loc_still_age + 0.2:
        ls_.popleft()
    if self.loc_thread is None or not self.loc_thread.is_alive():
      self.loc_thread = threading.Thread(target=self.locWorker, daemon=True)
      self.loc_thread.start()
    if res is None:
      return None
    pose, valid, info, odom_then, stamp_then, step_dt = res
    info = dict(info)
    age = stamp - stamp_then
    info['age'] = age
    age_ok = age <= self.loc_max_age
    still_ok = False
    if not age_ok and valid and pose is not None:
      # (12/17 P39, 1217_0135 lap 1 +1.4 s) the age gate bounds the odometry drift over the age; a car that has not moved since that
      # scan has none: an accepted PF pose up to loc_still_age old counts as fresh while the odometry moved <= loc_still_m and
      # <= 3 deg since (the start-up CPU shortage made 300-380 ms results 'lost while standing' -> the race start was held)
      # (Codex r194 6.9) a marshal can carry the car with the wheels still: the scan must not have changed since that PF scan
      # (scan_moved <= loc_still_scan, the relocalizer's standing level) and the PF match must be good (explained >= loc_still_expl)
      try:
        sm_ = self.loc_still_m
        if sm_ > 0 and odom_then is not None and self.odom_pose is not None and age <= self.loc_still_age:
          o0_, o1_ = odom_then, self.odom_pose
          dyw_ = abs((float(o1_[2]) - float(o0_[2]) + np.pi) % (2 * np.pi) - np.pi)
          if float(np.hypot(float(o1_[0]) - float(o0_[0]), float(o1_[1]) - float(o0_[1]))) <= sm_ and dyw_ <= np.radians(3.0):
            ref_ = None
            for ts_, rs_ in self.loc_scans:
              if abs(ts_ - stamp_then) < 0.005:
                ref_ = rs_
                break
            ex_ = float(info.get('explained', float('nan')))
            mv_ = scan_moved(ref_, ranges) if ref_ is not None and len(ref_) == len(ranges) else 1.0
            self.loc_still_last = (mv_, ex_)
            if mv_ <= self.loc_still_scan and ex_ >= self.loc_still_expl:
              still_ok = True
              self.loc_still_n = getattr(self, 'loc_still_n', 0) + 1
      except Exception:                  # noqa: BLE001
        still_ok = False
    try:                                 # (12/17 Codex r190 C5) per-scan PF diagnostics for the ctl log: why a preview is invalid
      why_ = ''
      if pose is None:
        why_ = 'nopose'
      elif not valid:
        why_ = ('gate' if 'gate_reject' in info else 'refind' if 'rejected_refind' in info else 'ms_lost' if info.get('ms_lost')
                else 'confirm' if info.get('confirming') else 'pf')
      elif not age_ok:
        why_ = 'age_still' if still_ok else 'age'   # age_still: accepted (the car has not moved since that scan)
      self.loc_diag = (age, int(bool(valid)), float(info.get('pf_sxy', float('nan'))), float(info.get('pf_syaw', float('nan'))),
                       float(info.get('explained', float('nan'))), why_, stamp)
    except Exception:                    # noqa: BLE001
      self.loc_diag = None
    if pose is None:
      return None, False, info, step_dt
    pose = self.carpv.propagate(pose, odom_then, self.odom_pose)
    return pose, bool(valid) and (age_ok or still_ok), info, step_dt

  def locWorker(self):
    '''localization thread: newest scan only (older waiting scans are dropped), one step at a time'''
    while True:                          # daemon thread: ends with the node
      with self.loc_cv:
        while self.loc_job is None:
          self.loc_cv.wait(0.5)
        ranges, angles, odom, stamp = self.loc_job
        self.loc_job = None
      t0 = time.monotonic()
      try:
        with self.loc_lock:              # stored under the lock: a start search in between clears it, never a stale one
          if not self.carpv.started:
            continue
          held = self.standHold(ranges, angles, odom)
          if held is not None:
            pose, valid, info = held
          else:
            pose, valid, info = self.carpv.loc_step(ranges, angles, odom, stamp)
            if os.environ.get('REPLAY_PF_MS'):       # (tools/agent_replay.py only) the car's slower PF step (Jetson ~60-100 ms)
              time.sleep(float(os.environ['REPLAY_PF_MS']) * 1e-3)
            st0_, now_l = getattr(self, 'sh_still0', None), time.monotonic()
            res_l = float(info.get('res', np.nan)) if isinstance(info, dict) else np.nan
            good_l = bool(valid) and pose is not None and np.isfinite(res_l) and 0.0 <= res_l < 0.03
            self.sh_vs0 = (getattr(self, 'sh_vs0', None) or now_l) if good_l else None   # start of the good-match streak
            if good_l and now_l - self.sh_vs0 >= 0.5 and (abs(float(self.odom_speed or 0.0)) >= 0.05 or st0_ is None
                                                          or now_l - st0_ < 0.3):
              self.sh_last = (np.array(pose, float), tuple(odom), now_l)   # (P20) only a pose after 0.5 s of good matches
          with self.loc_cv:
            self.loc_result = (None if pose is None else np.array(pose, float), valid, info, odom, stamp,
                               time.monotonic() - t0)
            self.loc_res_t, self.loc_res_ms = time.monotonic(), (time.monotonic() - t0) * 1e3   # (ctl log)
            self.pf_res_n = getattr(self, 'pf_res_n', 0) + 1                                  # (12/17 [ready] PF rate)
      except Exception as e:             # noqa: BLE001 (never kill the node from this thread)
        self.get_logger().error(f'[preview] localization step failed: {e!r}', throttle_duration_sec=2.0)
        # (12/17 Codex r191 5) no result at all yet (after a start / race restart cleared it): publish the failure as an INVALID
        # pose, so the node runs its lost-localization handling (lost cap, race HOLD / relocalization) instead of waiting for a
        # first result that never comes (no /drive at all -> the watchdog held the car for good). An older result simply ages
        # out (loc_max_age) as before.
        self.loc_fail_n = getattr(self, 'loc_fail_n', 0) + 1
        try:
          with self.loc_cv:
            if self.loc_result is None:
              self.loc_result = (None, False, {'error': repr(e)}, odom, stamp, time.monotonic() - t0)
        except Exception:                # noqa: BLE001
          pass
        continue
      if self.h2h is not None and float(self.get_parameter('h2h_dr_lost').value or 0.0) > 0.0:
        try:
          if valid and pose is not None:
            self.h2h_dr = (np.array(pose, float), tuple(odom), time.monotonic())
          elif getattr(self, 'h2h_dr', None) is not None and odom is not None \
               and time.monotonic() - self.h2h_dr[2] < float(self.get_parameter('h2h_dr_lost').value):
            pose = self.carpv.propagate(self.h2h_dr[0], self.h2h_dr[1], odom)   # dead-reckoned (H2H only)
            valid = True
            self.h2h_dr_det_n = getattr(self, 'h2h_dr_det_n', 0) + 1
        except Exception as e:           # noqa: BLE001
          self.get_logger().error(f'[h2h] dead reckoning failed: {e!r}', throttle_duration_sec=2.0)
      if self.h2h is not None and valid and pose is not None:
        if bool(self.get_parameter('h2h_detect_thread').value):
          self.h2hDetectSubmit(ranges, angles, pose, stamp)   # (12/16) own thread, latest scan only, rate-limited: the PF loop is not held
        else:
          self.h2hDetect(ranges, angles, pose, stamp)     # (12/10) the scan with its own pose, outside the loc lock

  def standHold(self, ranges, angles, odom):
    '''(12/16 P20) loc thread, under loc_lock: -> (held pose, True, info) while the car stands, else None (the PF steps)'''
    hmax = float(self.get_parameter('stand_hold_max').value or 0.0)
    if hmax <= 0:
      return None
    now = time.monotonic()
    v = abs(float(self.odom_speed or 0.0))
    if v < 0.05:
      self.sh_still0 = getattr(self, 'sh_still0', None) or now
    else:
      self.sh_still0 = None
    S = getattr(self, 'sh', None)
    if S is not None:
      dxy = float(np.hypot(odom[0] - S['odom'][0], odom[1] - S['odom'][1]))
      dth = abs(float(np.arctan2(np.sin(odom[2] - S['odom'][2]), np.cos(odom[2] - S['odom'][2]))))
      why, bad = None, False
      if v >= 0.05 or dxy > 0.05 or dth > np.radians(3.0):
        why = 'the wheels moved'
      elif now - S['t0'] > hmax:
        why = f'{hmax:.0f} s limit'
      else:
        th = self.throughShare(ranges, angles, S['pose'])
        if th is not None and th > S['th0'] + float(self.get_parameter('stand_hold_through').value):
          S['bad'] = S['bad'] or now
          if now - S['bad'] > 0.5:
            why, bad = f'{th * 100:.0f} % of the beams through the map walls (lifted / carried?)', True
        else:
          S['bad'] = None
      if why is None:
        return S['pose'].copy(), True, {'frozen': True, 'res': float('nan')}
      self.sh = None
      pose = np.asarray(self.carpv.propagate(S['pose'], S['odom'], odom), float)
      loc = self.carpv.loc
      loc.reset(pose, tuple(odom))
      for k_, v_ in (('ms_hist', []), ('ms_path', 0.0), ('ms_bad', 0), ('ms_n', 0), ('rec', None), ('track', [])):
        if hasattr(loc, k_):
          setattr(loc, k_, v_)
      loc.valid = not bad
      if bad:                             # (12/16 21:00, P26) really lost: the PF must re-find and confirm the pose (it was valid
        for k_, v_ in (('lost', True), ('confirm', 0), ('rec', None)):    # again at its next step: 2002 t 230 drove on a wrong pose)
          if hasattr(loc, k_):
            setattr(loc, k_, v_)
        if hasattr(loc, 'bad') and hasattr(loc, 'cfg'):
          loc.bad = int(loc.cfg.get('hold', 3))
      self.sh_last = None if bad else (pose, tuple(odom), now)
      self.get_logger().warn(f'[loc] standstill hold released after {now - S["t0"]:.1f} s: {why}'
                             + (' -> pose invalid' if bad else ' -> PF restarts at the held pose'))
      return None
    last = getattr(self, 'sh_last', None)
    if self.sh_still0 is not None and now - self.sh_still0 > 0.3 and last is not None and now - last[2] < 3.0:
      pose = np.asarray(self.carpv.propagate(last[0], last[1], odom), float)
      th0 = self.throughShare(ranges, angles, pose)       # the map may differ here already (old map at s 42: 0.2)
      if th0 is not None and th0 > 0.3:
        self.sh_last = None                                 # the scan does not fit this pose: no hold (PF / race mode decide)
        return None
      self.sh = dict(pose=pose, odom=tuple(odom), t0=now, bad=None, th0=0.0 if th0 is None else th0)
      self.get_logger().info(f'[loc] standstill hold: pose {pose[0]:.2f} {pose[1]:.2f} {np.degrees(pose[2]):.0f} deg kept while the car stands')
      return pose.copy(), True, {'frozen': True, 'res': float('nan')}
    return None

  def maskSide(self, raw_scan, scan_msg):
    '''(12/17 P46, h2h_mask_side) -> the policy's copy of the scan with the beams on a masked car replaced by the map's expected range
    (see the parameter). Uses the planner's last object list (planner.obs_last) predicted to this scan and this scan's pose'''
    h = self.h2h
    mp = getattr(self, 'mask_pose', None)
    src = getattr(h, 'obs_last', None) if h is not None else None
    loc = getattr(getattr(self, 'carpv', None), 'loc', None)
    if mp is None or mp[0] is None or not mp[1] or time.monotonic() - mp[2] > 0.2 or src is None or loc is None \
       or not hasattr(loc, '_expected'):
      return raw_scan
    t_o, obs, s_e, d_e, lf = src
    dt = float(self.scan_now_t) - float(t_o)
    if not -0.05 < dt < 0.3:
      return raw_scan
    v = float(self.odom_speed or 0.0)
    pose = mp[0]
    lxw = float(self.get_parameter('laser_x').value)
    lx, ly = pose[0] + lxw * np.cos(pose[2]), pose[1] + lxw * np.sin(pose[2])
    n = len(raw_scan)
    ang = float(scan_msg.angle_min) + np.arange(n) * float(scan_msg.angle_increment)
    out = None
    mt_ = float(getattr(self, 'mask_trail', 0.0) or 0.0)
    bind_ = mt_ > 0 and h.active and ((h.res or {}).get('mode') == 'TRAIL' or h.v_cap is not None or getattr(self, 'h2h_stopped', False))
    for o in obs:
      g = float(o['gap']) + (float(o['vs']) - v) * dt
      dd = abs(float(o['d']) - float(d_e))
      trail_m_ = bind_ and 0.0 < g <= mt_ and v * v / 6.0 + 0.3 < g     # (P48 h2h_mask_trail) the cap stops us before it
      if not trail_m_:
        if not self.mask_side_on or not o.get('dyn') or o.get('kind') == 'static':
          continue
        if not (-2.0 <= g <= 0.5 or (0.5 < g <= 6.0 and dd > 0.6)):
          continue                       # a car ahead in our corridor stays (H2H handles it)
      x, y = lf.xy_at(float(o['s']) + float(o['vs']) * dt, float(o['d']))
      x, y = float(x), float(y)
      D = float(np.hypot(x - lx, y - ly))
      if D < 0.15 or D > 8.0:
        continue
      sz = max(float(o.get('size', 0.5) or 0.5), 0.5)
      b = (np.arctan2(y - ly, x - lx) - pose[2] + np.pi) % (2 * np.pi) - np.pi
      half = np.arctan2(0.5 * sz + 0.15, D)
      w = np.abs((ang - b + np.pi) % (2 * np.pi) - np.pi) <= half
      r = raw_scan if out is None else out
      w &= np.isfinite(r) & (np.abs(r - D) <= 0.5 * sz + 0.35)
      if not w.any():
        continue
      idx = np.nonzero(w)[0]
      e, ok = loc._expected(np.asarray(pose, float)[None], ang[idx])
      if not ok[0]:
        continue
      exp = e[0].astype(float) * float(loc.gres)
      rep = exp > r[idx] + 0.15                 # only returns IN FRONT of the map (the car), never a wall
      if not rep.any():
        continue
      if out is None:
        out = np.array(raw_scan, float, copy=True)
      out[idx[rep]] = exp[rep]
      self.mask_beams = getattr(self, 'mask_beams', 0) + int(rep.sum())
    if out is not None:
      self.mask_n = getattr(self, 'mask_n', 0) + 1
      return out
    return raw_scan

  def objectBeams(self, angles, pose, margin=0.25):
    '''(12/16 21:00, P26 / problem 4) beams (bool per angle) pointing at an object the H2H stack sees (tracks within 3 m and the
    last detection's obstacles), from the laser at pose: +- atan(half size + margin / distance)'''
    a = np.asarray(angles, float)
    out = np.zeros(len(a), bool)
    h = getattr(self, 'h2h', None)
    if h is None:
      return out
    lxw = float(self.get_parameter('laser_x').value)
    lx, ly = pose[0] + lxw * np.cos(pose[2]), pose[1] + lxw * np.sin(pose[2])
    pts = []
    try:
      lf = getattr(h, 'lf', None)
      if lf is not None:
        for tr in list(h.trk.tracks):
          x_, y_ = lf.xy_at(float(tr.x[0]), float(tr.x[2]))
          pts.append((float(x_), float(y_), max(float(getattr(tr, 'size', 0.4) or 0.4), 0.3)))
      det_ = getattr(h, 'last_det', None)
      for o in (np.asarray(det_.get('obs', []), float) if det_ is not None else []):
        pts.append((float(o[0]), float(o[1]), 0.4))
    except Exception:                      # noqa: BLE001
      pass
    for x_, y_, sz in pts:
      dd = float(np.hypot(x_ - lx, y_ - ly))
      if dd > 3.0:
        continue
      brg = np.arctan2(y_ - ly, x_ - lx) - pose[2]
      half = np.arctan2(0.5 * sz + margin, max(dd, 0.05))
      out |= np.abs(np.arctan2(np.sin(a - brg), np.cos(a - brg))) < half
    return out

  def throughShare(self, ranges, angles, pose):
    '''share of the beams (every 8th, 0.2-9 m) longer than the map allows at pose + 0.35 m; None with < 30 beams.
    (12/16 21:00) beams toward a tracked / detected object (objectBeams) do not count'''
    try:
      L = self.carpv.loc
      r, a = np.asarray(ranges, float)[::8], np.asarray(angles, float)[::8]
      q = np.isfinite(r) & (r > 0.2) & (r < 9.0) & ~self.objectBeams(a, pose)
      if q.sum() < 30:
        return None
      e, ok = L._expected(np.asarray(pose, float)[None], a[q])
      if not ok[0]:
        return 1.0
      return float((r[q] > e[0] * L.gres + 0.35).mean())
    except Exception:                    # noqa: BLE001 (a localizer without a range table: no carried check)
      return None

  # ------------------------------------------------------------------ (12/10) head-to-head (docs/H2H_CAR_1210.md)
  def initH2H(self, course):
    '''h2h_mode shadow / active: utils/h2h.H2H on the course map (EDT) and the preview's race line'''
    from utils.h2h import H2H, load_cfg
    mode = str(self.get_parameter('h2h_mode').value).strip().lower()
    log = str(self.get_parameter('h2h_log').value).strip()
    if log.lower() == 'none':
      log = None
    elif not log:
      log = os.path.join('logs', time.strftime('h2h_%m%d_%H%M%S.csv'))
    t0 = time.monotonic()
    self.h2h = H2H(course, mode=mode, cfg=load_cfg(self.get_parameter('h2h_cfg').value or None),
                   laser_x=float(self.get_parameter('laser_x').value), log_path=log, to_policy=self.car_to_policy_speed)
    sp_ = str(self.get_parameter('h2h_static_pass').value or '').strip()
    if sp_:
      self.h2h.sm.cfg['static_pass'] = [float(q) for q in sp_.split(',')][:3]
      self.get_logger().warn(f'[h2h] static pass ON {self.h2h.sm.cfg["static_pass"]}: behind a stopped object the policy may drive past it slowly')
    import atexit
    atexit.register(self.h2h.close)
    self.h2h_mk, self.h2h_mk_n = None, 0
    try:                                  # RViz markers (not in tools/agent_replay.py's stand-ins: then none)
      from visualization_msgs.msg import Marker, MarkerArray
      from geometry_msgs.msg import Point
      self.h2h_mk = (self.create_publisher(MarkerArray, 'h2h_markers', 10), Marker, MarkerArray, Point)
    except ImportError:
      pass
    what = ('computed and logged only, the policy input and speed are unchanged' if mode == 'shadow' else
            'ACTIVE: the preview follows the evasion path and the trailing cap clamps the speed')
    self.get_logger().warn(f'[h2h] {mode}: {what}; log {log or "off"} ({time.monotonic() - t0:.2f} s)')

  def h2hDetectSubmit(self, ranges, angles, pose, stamp):
    '''(12/16) hand the newest scan to the detection thread (older pending scans are dropped)'''
    self.det_job = (ranges, angles, pose, stamp)
    if getattr(self, 'det_thread', None) is None:
      self.det_ev = threading.Event()
      self.det_thread = threading.Thread(target=self.h2hDetectWorker, daemon=True)
      self.det_thread.start()
    self.det_ev.set()

  def h2hDetectWorker(self):
    hz = float(self.get_parameter('h2h_detect_hz').value or 0.0)
    min_dt = 1.0 / hz if hz > 0 else 0.0
    last = 0.0
    while True:
      self.det_ev.wait()
      self.det_ev.clear()
      dt = time.monotonic() - last
      if dt < min_dt:
        time.sleep(min_dt - dt)                 # (12/16 GPT r149) sleep FIRST, then take the newest scan (not a stale one)
      job, self.det_job = self.det_job, None
      if job is None:
        continue
      last = time.monotonic()
      self.h2hDetect(*job)

  def h2hDetect(self, ranges, angles, pose, stamp):
    try:
      self.det_n = getattr(self, 'det_n', 0) + 1
      self.h2h.detect(ranges, angles, pose, stamp)
    except Exception as e:               # noqa: BLE001 (never kill the localization thread / the node)
      self.get_logger().error(f'[h2h] detection failed: {e!r}', throttle_duration_sec=2.0)

  def h2hStep(self, feat, pose, valid, info, stamp):
    '''tracking + Spliner + state machine on this step's preview -> the features the policy gets (shadow: unchanged)'''
    h = self.h2h
    try:
      if info.get('switched'):
        h.reset()                         # the course direction flipped: the tracks' s belong to the other line
      if valid and pose is not None and self.carpv.hint is not None:
        pose_r_ = self.carpv.ref_pose(pose)              # (12/16) for the TRAIL steering override
        t_r_ = time.monotonic()
        if getattr(self, 'h2h_pose', None) is not None and 0.0 < t_r_ - getattr(self, 'h2h_pose_t', 0.0) < 0.2:
          # (12/16, as the passage controller) measured yaw rate (EMA) for the delay compensation (kinematic tan(delta) oscillated)
          r_n = ((pose_r_[2] - self.h2h_pose[2] + np.pi) % (2 * np.pi) - np.pi) / (t_r_ - self.h2h_pose_t)
          self.h2h_r = 0.5 * getattr(self, 'h2h_r', 0.0) + 0.5 * r_n
        else:
          self.h2h_r = 0.0
        self.h2h_pose, self.h2h_pose_t = pose_r_, t_r_
        out = h.step(feat, self.carpv.tp, self.carpv.hint, self.h2h_pose,
                     float(self.odom_speed or 0.0), stamp)
        if self.h2h_mk is not None:
          self.h2h_mk_n += 1
          if self.h2h_mk_n % 4 == 0:
            self.h2hMarkers()
        return out
      self.h2h_dr_on = False
      dr_ = float(self.get_parameter('h2h_dr_lost').value or 0.0)
      if dr_ > 0 and getattr(self, 'h2h_dr', None) is not None and self.odom_pose is not None and self.carpv is not None \
         and self.carpv.hint is not None and time.monotonic() - self.h2h_dr[2] < dr_ and not info.get('switched'):
        # (v18a) lost < h2h_dr_lost s: tracking + cap on the dead-reckoned pose; the policy keeps its own (fallback) features
        pd_ = self.carpv.propagate(self.h2h_dr[0], self.h2h_dr[1], self.odom_pose)
        pr_ = self.carpv.ref_pose(pd_)
        hi_ = self.carpv.tp.project(pr_[0], pr_[1], self.carpv.hint)
        h.step(feat, self.carpv.tp, hi_, pr_, float(self.odom_speed or 0.0), stamp)
        self.h2h_dr_on = True
        self.h2h_dr_step_n = getattr(self, 'h2h_dr_step_n', 0) + 1
        return feat
      return h.lost(stamp, feat)
    except Exception as e:               # noqa: BLE001 (h2h must never stop the car's driving)
      h.v_cap, h.row = None, None
      self.h2h_step_fail_t = time.monotonic()      # (12/17 r191 sec. 5) h2h_lost_hold keeps the last cap as a ceiling
      self.get_logger().error(f'[h2h] step failed: {e!r}', throttle_duration_sec=2.0)
      return feat

  def encounterActive(self):
    '''(12/12) the encounter controller drives: h2h active and TRAIL / OT now or within h2h_hold s'''
    h = self.h2h
    if h is None or not h.active or h.res is None:
      return False
    now = time.monotonic()
    if h.res.get('mode') in ('TRAIL', 'OT'):
      self.enc_t = now
      return True
    return now - self.enc_t < self.enc_hold

  def trailCeiling(self, fb_now, preview):
    '''(12/16 r153) latched curvature ceiling [policy speed] in the trailing windows, or None (see h2h_trail_curv_alat)'''
    alat = float(self.get_parameter('h2h_trail_curv_alat').value or 0.0)
    h = self.h2h
    if alat <= 0 or h is None or not h.active or self.carpv is None:
      return None
    now_ = time.monotonic()
    if fb_now or preview is None or not preview[-1] > 0.5 or self.carpv.hint is None:
      # localization gap: the last ceiling holds for 0.5 s, then the latch is dropped (the position on the line is unknown)
      if getattr(self, 'tc_latch', False) and now_ - self.tc_t < 0.5:
        return self.tc_last
      self.tc_latch = False
      return None
    tp = self.carpv.tp
    i, ds = int(self.carpv.hint) % int(tp.n), float(tp.ds)
    win = [tuple(float(q) for q in w.split(':')) for w in str(self.get_parameter('h2h_trail_curv_sec').value).split(',') if ':' in w]
    now_in = next((w for w in win if w[0] <= i * ds <= w[1]), None)
    if now_in is None:
      self.tc_latch = False
      return None
    if (h.res or {}).get('mode') == 'TRAIL':
      if not getattr(self, 'tc_latch', False) or now_ - getattr(self, 'tc_trail_t', -1e9) > 0.3:
        self.tc_ep_t0 = now_                 # (P46 h2h_blip_release) start of this TRAIL episode
      self.tc_latch = True
      self.tc_trail_t = now_
    if h.v_cap is not None and getattr(self, 'tc_latch', False):
      self.tc_cap_t = now_                   # the cap episode keeps the latch's episode alive (no blip release while capped)
    if getattr(self, 'tc_latch', False) and (now_ - getattr(self, 'away_ok_t', -1e9) < 0.1 or self.blipRelease(getattr(self, 'tc_ep_t0', None),
                                                             max(getattr(self, 'tc_trail_t', -1e9), getattr(self, 'tc_cap_t', -1e9)), now_)):
      self.tc_latch = False                  # (P46) a ghost blip: released without the hand-back gate, ramp from the last output
      self.blip_rel_n = getattr(self, 'blip_rel_n', 0) + 1
      self.hbRampStart(now_, blip=True)
      return None
    rel_ = float(self.get_parameter('h2h_trail_curv_release').value or 0.0)
    if rel_ > 0 and getattr(self, 'tc_latch', False) and h.v_cap is None and now_ - getattr(self, 'tc_trail_t', now_) > rel_ \
       and getattr(self, 'hb_ok', True):           # (12/17 h2h_handback) not while the car is still off the line / misaligned
      # (12/16 20:30, car 1940 P25c) the latch held the ceiling (alat 4.2) for the rest of the window after the leader was gone: the
      # loop at 3.3 m/s instead of the policy's 4-5 m/s in GB, then the loop-exit wall. Released after rel_ s without TRAIL and cap
      self.tc_latch = False
      self.tc_release_n = getattr(self, 'tc_release_n', 0) + 1
      if bool(self.get_parameter('h2h_handback_fix').value):
        self.hbRampStart(now_)               # (12/17 v17b) the curvature ceiling's release is ramped too
    if not getattr(self, 'tc_latch', False):
      return None
    j = np.arange(int(round(5.0 / ds)) + 1)
    k = np.abs(np.asarray(tp.k, float)[(i + j) % int(tp.n)])
    v = float(np.sqrt(np.min(alat / np.maximum(k, 0.01) + 2.0 * float(self.get_parameter('h2h_trail_curv_abrake').value) * j * ds)))
    vp = float(self.car_to_policy_speed(v))
    if self.kick_cfg and (self.odom_speed or 0.0) < self.kick_cfg['below']:
      vp = max(vp, float(self.kick_cfg['speed']))    # the motor must be able to start in the hairpin (the RSS cap / STOP still win)
    self.tc_last, self.tc_t = vp, now_
    self.tc_steps = getattr(self, 'tc_steps', 0) + 1
    return vp

  def h2hClamp(self, action, fb_now, preview):
    '''active: speed command <= the trailing cap (car m/s -> policy speed); every scan: one log row'''
    self.tc_vc = None
    h_ = self.h2h
    if h_ is not None and h_.active and bool(self.get_parameter('h2h_reset_hist_exit').value):
      # (the tracker keeps steering in its window after TRAIL: the policy's own driving starts when that latch is released)
      md_ = 'TRAIL' if getattr(self, 'pps_latch', False) else (h_.res or {}).get('mode')
      if getattr(self, 'h2h_mode_prev', None) == 'TRAIL' and md_ != 'TRAIL':
        # (12/16 race situations) the policy history recorded while trailing (slow, Stanley steering) is off-distribution: after
        # TRAIL the policy crashed on resuming (S exit at 4.1 m/s); restart it as from a standing start (grid starts 20/20 clean)
        self.resetHistories()
        self.h2h_hist_resets = getattr(self, 'h2h_hist_resets', 0) + 1
      self.h2h_mode_prev = md_
    h = self.h2h
    before, applied = float(action[1]), False
    self.h2h_vc = None                   # (12/16, r131 P0) the cap is enforced again after the slew and the start kick
    try:
      self.h2h_urgent = self.h2hUrgency() if (h.active and h.v_cap is not None and not fb_now) else 0
    except Exception as e:               # noqa: BLE001
      self.h2h_urgent = 0
      self.get_logger().error(f'[h2h] urgency check failed: {e!r}', throttle_duration_sec=2.0)
    self.h2h_urgent_t = time.monotonic()   # (12/17 r191 #5) the VESC shaper uses the level only while fresh
    if self.h2h_urgent:
      self.h2h_urgent_n = getattr(self, 'h2h_urgent_n', [0, 0, 0])
      self.h2h_urgent_n[self.h2h_urgent] += 1
    fall = float(self.get_parameter('h2h_cap_fall').value or 0.0)
    dr_cap_ = bool(getattr(self, 'h2h_dr_on', False)) and h.active and h.v_cap is not None     # (v18a) cap on the dead-reckoned pose
    if h.active and h.v_cap is not None and ((not fb_now and preview is not None and preview[-1] > 0.5) or dr_cap_):
      vc = float(self.car_to_policy_speed(h.v_cap))
      now_ = time.monotonic()
      prev = getattr(self, 'h2h_vc_prev', None)
      dtc = min(max(now_ - getattr(self, 'h2h_vc_t', now_), 0.0), 0.1)
      self.h2h_vc_t = now_
      if fall > 0 and prev is not None and vc >= 1.0:
        vc = max(vc, prev - fall * dtc)           # (12/16 r139) cap fall limit with the elapsed time (no limit below 1 m/s: emergency)
      # (12/16 r139) stop/go hysteresis: a cap below h2h_stop_below means STOP (0); restart only after the cap stayed >= h2h_go_above
      # for h2h_go_time s (the cap toggled 0 <-> 1.8-2.0 m/s every 0.1 s in run 0134 -> VESC faults)
      sb, ga, gt = (float(self.get_parameter(k).value or 0.0) for k in ('h2h_stop_below', 'h2h_go_above', 'h2h_go_time'))
      mh_ = float(self.get_parameter('h2h_move_hold').value or 0.0)
      if getattr(h, 'follow_on', False):
        self.h2h_follow_t = now_
      try:
        cg_ = float(((h.res or {}).get('cap_by') or {}).get('gap', 9.0))
      except Exception:                  # noqa: BLE001
        cg_ = 9.0
      mv_hold_ = (mh_ > 0 and int(getattr(self, 'h2h_urgent', 0) or 0) < 2      # (12/17 r208 2) never slows the fall of the cap in an emergency stop
                  and not getattr(h, 'follow_on', False) and now_ - getattr(self, 'h2h_follow_t', -1e9) < mh_
                  and prev is not None and cg_ >= float(self.get_parameter('h2h_move_hard_gap').value) and vc < float(prev)
                  and (h.res or {}).get('cap_by') is not None and (h.res or {})['cap_by'].get('kind') != 'static'
                  and float((h.res or {})['cap_by'].get('vs', 0.0)) > 0.5)        # the target still measured moving (not a lead braking to a stop)
      if mv_hold_:
        vc = max(vc, float(prev) - float(self.get_parameter('h2h_move_decel').value) * dtc)
        self.h2h_stopped, self.h2h_go_since = vc <= 0.0, None
        self.h2h_move_hold_n = getattr(self, 'h2h_move_hold_n', 0) + 1
      elif getattr(h, 'follow_on', False):
        # (12/16 20:20, car 1940 P25) the follow law (sm.follow_k) holds a moving leader's speed at a steady gap: no stop latch
        # (stop_below 1.0 / go_above 2.0 made 4 full stops in 20 s behind a 0.8 m/s box); 0 only when the law says 0
        self.h2h_stopped, self.h2h_go_since = vc <= 0.0, None
        self.h2h_follow_n = getattr(self, 'h2h_follow_n', 0) + 1
      elif sb > 0:
        if vc < sb:
          self.h2h_stopped, self.h2h_go_since = True, None
        elif getattr(self, 'h2h_stopped', False):
          if vc >= ga:
            self.h2h_go_since = getattr(self, 'h2h_go_since', None) or now_
            if now_ - self.h2h_go_since >= gt:
              self.h2h_stopped = False
          else:
            self.h2h_go_since = None
      self.sp_on = False
      spo_ = getattr(h, 'sp', None)
      if spo_ is not None and spo_.get('ok') and str(self.get_parameter('h2h_static_pass').value or '').strip():
        wall_ok_ = True
        try:                             # the car body >= 0.10 m from the walls (course map, half width 0.15)
          pr_w = getattr(self, 'h2h_pose', None)          # (ref pose of the last H2H step)
          if pr_w is not None:
            wall_ok_ = float(h.cmap.dist(float(pr_w[0]), float(pr_w[1]))) - 0.15 >= 0.10
        except Exception:                # noqa: BLE001
          wall_ok_ = True
        if wall_ok_:
          vc = max(vc, float(spo_['v']))
          self.h2h_stopped, self.h2h_go_since = False, None
          self.sp_on = True
          self.sp_n = getattr(self, 'sp_n', 0) + 1
          if not getattr(self, 'sp_warned', False):
            self.sp_warned = True
            self.get_logger().warn(f"[h2h] static pass: object {spo_['gap']:.1f} m ahead stood {spo_['age']:.1f} s, free side "
                                   f"{'left' if spo_['side'] > 0 else 'right'} {spo_['width']:.2f} m -> policy drives past at <= {spo_['v']:.1f} m/s")
        else:
          self.sp_abort_n = getattr(self, 'sp_abort_n', 0) + 1
      else:
        self.sp_warned = False
      if sb > 0 and not self.sp_on:
        self.h2hMidHold(vc, sb, now_)
      if not self.sp_on and (self.get_parameter('h2h_follow_smooth').value or self.get_parameter('h2h_quick_go').value):
        try:
          fs_ = self.followSmooth(float(h.v_cap), now_)
        except Exception as e:           # noqa: BLE001 (the planner cap stays)
          fs_, self.fs = None, None
          self.get_logger().error(f'[h2h] follow smoothing failed: {e!r}', throttle_duration_sec=2.0)
        if fs_ is not None:
          vc = float(self.car_to_policy_speed(fs_)) if fs_ > 0.0 else 0.0
          self.h2h_stopped, self.h2h_go_since = vc <= 0.0, None
      if getattr(self, 'h2h_stopped', False):
        self.h2hStopLog(now_)
        vc = 0.0
      self.h2h_vc_prev = float(vc)
      self.h2h_vc = float(vc)
      self.h2h_vc_last, self.h2h_vc_last_t = float(vc), now_    # (12/17) for h2h_lost_hold
      self.h2h_nocap_t0 = None
      try:
        self.h2h_last_gap = float(((h.res or {}).get('cap_by') or {}).get('gap', 9.0))
      except Exception:                  # noqa: BLE001
        self.h2h_last_gap = 9.0
      if action[1] > vc:
        action[1] = self.h2hRamp(float(action[1]), vc)
        applied = True
        # a capped crawl from standstill would be raised to the start-kick speed (toward the obstacle): hold instead
        if self.kick_cfg and vc < self.kick_cfg['speed'] and (self.odom_speed or 0.0) < self.kick_cfg['below'] \
           and not self.h2hFollowKick(vc) and not getattr(self, 'sp_on', False):
          action[1] = 0.0
    else:
      lh_ = float(self.get_parameter('h2h_lost_hold').value or 0.0)
      lost_now_ = fb_now or preview is None or preview[-1] <= 0.5 or time.monotonic() - getattr(self, 'h2h_step_fail_t', -1e9) < 0.3
      if lh_ > 0 and h.active and lost_now_ and getattr(self, 'h2h_vc_last', None) is not None \
         and time.monotonic() - getattr(self, 'h2h_vc_last_t', -1e9) < lh_ and float(action[1]) > self.h2h_vc_last:
        # (12/17 r191 #2) pose lost for a moment: the last cap stays a ceiling (no blind acceleration toward the leader)
        action[1] = self.h2hRamp(float(action[1]), float(self.h2h_vc_last))
        applied = True
        self.h2h_lost_hold_n = getattr(self, 'h2h_lost_hold_n', 0) + 1
      # no cap now: the next cap starts from the current command (no limit from a stale value)
      self.h2h_vc_prev = float(action[1])
      # (12/16 GPT r149 P0) a latched STOP holds while the cap is missing (detection gap / invalid scan): release only after a
      # continuous h2h_go_time of clear, valid scans (the latch used to drop and the command jumped 0 -> 2 -> 0 m/s)
      sb_, gt_ = float(self.get_parameter('h2h_stop_below').value or 0.0), float(self.get_parameter('h2h_go_time').value or 0.0)
      if sb_ > 0 and getattr(self, 'h2h_stopped', False) and h.active and getattr(self, 'h2h_last_gap', 9.0) < 0.3 \
         and (self.odom_speed or 0.0) > 0.3:
        self.h2h_stopped, self.h2h_go_since = False, None     # (12/16 20:20, car 1940 fault #1) we drove past it: nothing to wait for
        self.h2h_pass_release_n = getattr(self, 'h2h_pass_release_n', 0) + 1
      now_nc = time.monotonic()
      if getattr(self, 'h2h_stopped', False):
        # (12/16 20:45, P27: every hold ends by itself) no cap at all for h2h_stop_nocap_max s = nothing ahead sets a limit: the latch
        # is released whatever the localization / fallback / mode state (it waited for 'not fb_now, preview valid, mode GB')
        nm_ = float(self.get_parameter('h2h_stop_nocap_max').value or 0.0)
        self.h2h_nocap_t0 = getattr(self, 'h2h_nocap_t0', None) or now_nc
        if nm_ > 0 and now_nc - self.h2h_nocap_t0 > nm_:
          self.h2h_stopped, self.h2h_go_since, self.h2h_nocap_t0 = False, None, None
          self.get_logger().warning(f'[h2h] STOP released: no H2H cap for {nm_:.1f} s (fallback {bool(fb_now)}, preview valid '
                                    f'{preview is not None and preview[-1] > 0.5}, mode {(h.res or {}).get("mode")}, '
                                    f'{len(h.trk.tracks)} tracks)')
      else:
        self.h2h_nocap_t0 = None
      if sb_ > 0 and getattr(self, 'h2h_stopped', False) and h.active:
        now_ = time.monotonic()
        clear_ = (not fb_now) and preview is not None and preview[-1] > 0.5 and h.res is not None and h.res.get('mode') == 'GB'
        if clear_:
          self.h2h_go_since = getattr(self, 'h2h_go_since', None) or now_
          if now_ - self.h2h_go_since >= gt_:
            self.h2h_stopped = False
        else:
          self.h2h_go_since = None
        # (12/16 race situations) the localization itself is lost: no valid scan can ever release the STOP -> the car stood for the
        # rest of the race (2 of 30 closed-loop runs). Release after h2h_stop_lost_max s; the start gate still checks the raw LiDAR
        smax_ = float(self.get_parameter('h2h_stop_lost_max').value or 0.0)
        if preview is not None and preview[-1] > 0.5:
          self.h2h_stop_lost_t0 = None
        elif smax_ > 0:
          self.h2h_stop_lost_t0 = getattr(self, 'h2h_stop_lost_t0', None) or now_
          if now_ - self.h2h_stop_lost_t0 > smax_ and getattr(self, 'h2h_stopped', False):
            self.h2h_stopped, self.h2h_stop_lost_t0 = False, None
            self.get_logger().warning(f'[h2h] STOP released: localization lost for {smax_} s')
        if getattr(self, 'h2h_stopped', False):
          self.h2h_vc = 0.0
          if float(action[1]) > 0.0:
            action[1] = 0.0
            applied = True
    try:
      self.tc_vc = self.trailCeiling(fb_now, preview)
    except Exception as e:               # noqa: BLE001
      self.get_logger().error(f'[h2h] curvature ceiling failed: {e!r}', throttle_duration_sec=2.0)
    if self.tc_vc is not None and float(action[1]) > self.tc_vc:
      action[1] = self.h2hRamp(float(action[1]), self.tc_vc)   # a minimum with the RSS cap; the VESC guards below shape it too
      applied = True
    rp_ = float(self.get_parameter('h2h_handback_ramp').value or 0.0)
    if rp_ > 0 and getattr(self, 'hb_ramp', None) is not None:
      el_ = time.monotonic() - self.hb_ramp[0]
      dur_ = self.hb_ramp[2] if len(self.hb_ramp) > 2 and self.hb_ramp[2] is not None else None
      if el_ > (1.5 if dur_ is None else dur_):
        self.hb_ramp = None
      else:                                  # (12/17) after the hand-back: the speed rises at most rp_ m/s^2 for 1.5 s
        rt_ = rp_
        if dur_ is not None:                 # (P46 blip) to the policy within dur_ s (>= rp_ m/s^2)
          rt_ = max(rp_, (float(self.policy_to_car_speed(float(action[1]))) - max(self.hb_ramp[1], 1.0)) / max(dur_, 0.05))
        ce_ = float(self.car_to_policy_speed(max(self.hb_ramp[1], 1.0) + rt_ * el_))
        if float(action[1]) > ce_:
          action[1] = ce_
          applied = True
          self.hb_ramp_hits = getattr(self, 'hb_ramp_hits', 0) + 1
    self.h2h_out_last = (time.monotonic(), float(action[1]))     # (P46) the last H2H output [policy units]
    self.on_want = float(before)             # (h2h_onset_soft) what the car wanted before the H2H cut
    h.write_log(before, float(action[1]), applied)

  def followSmooth(self, raw, now_):
    '''(12/17 r83) h2h_follow_smooth / h2h_quick_go: the node-level cap [car m/s] for a MOVING target, or None (static / unknown target:
    planner cap + STOP latch unchanged). raw = the planner's cap'''
    from collections import deque as dq_
    h = self.h2h
    sm_ = str(self.get_parameter('h2h_follow_smooth').value or '').strip()
    qg_ = str(self.get_parameter('h2h_quick_go').value or '').strip()
    p_ = [float(q) for q in (sm_ or '0.5,3.0,3.0,0.8,0.3').split(',')]
    tau, aup, adn, gs, vm_ = p_[:5]
    bp_ = len(p_) > 5 and p_[5] > 0      # (12/17 b88, hardbrake contacts) 6th value 1: a falling limit passes at once when the stop needs it
    o = (h.res or {}).get('cap_by')
    vw = float(self.odom_speed or 0.0)
    S = getattr(self, 'fs', None)
    if o is None:
      self.fs = None
      return None
    gap, kind, vk = float(o['gap']), o.get('kind'), float(o.get('vs', 0.0))
    if S is None or now_ - S['t'] > 0.5 or abs(gap - S['gap']) > 0.8:
      S = self.fs = dict(t=now_, gap=gap, vs=0.0, out=S['out'] if S is not None and now_ - S['t'] <= 0.5 else None, hist=dq_(), mv0=None)
    dt = min(max(now_ - S['t'], 0.0), 0.1)
    S['t'], S['gap'] = now_, gap
    # the target's speed: KF and the gap slope (follow law) must agree (the lower one); a static / new label does not end it at once:
    # the last measured speed decays like a braking car (4 m/s^2)
    vm = min(vk, float(h.f_vs)) if getattr(h, 'follow_on', False) and getattr(h, 'f_vs', None) is not None else vk
    if o.get('ghost') or kind != 'dynamic':
      vm = 0.0
    S['vs'] = vm if vm > vm_ else max(S['vs'] - (8.0 if bp_ else 4.0) * dt, max(vm, 0.0))
    vs = S['vs']
    urg = int(getattr(self, 'h2h_urgent', 0) or 0)
    room = gap - gs + min(vs, 3.0) ** 2 / (12.0 if bp_ else 8.0)
    vph = 3.0 * (np.sqrt(0.16 + 0.6667 * room) - 0.4) if room > 0 else 0.0       # v 0.4 s + v^2 / 6 = room (stop at gs behind its stop)
    S['hist'].append((now_, gap))
    while S['hist'] and now_ - S['hist'][0][0] > 1.0:
      S['hist'].popleft()
    moving = vs > vm_ and gap >= gs and urg < 2
    if vw < 0.3 and not (S['out'] is not None and moving):     # standing: planner cap + latch, unless the target is measured driving away
      if not qg_:
        S['out'] = None
        return None
      q_v, q_r, q_t, q_g = (float(q) for q in qg_.split(','))
      S['mv0'] = (S['mv0'] if S['mv0'] is not None else now_) if vm > q_v else None
      ok_ = S['mv0'] is not None and now_ - S['mv0'] >= q_t and gap - min(g for _, g in S['hist']) >= q_r \
          and gap >= max(q_g, 1.02 - min(vs, 2.0) ** 2 / 8.0) and urg < 2      # the kick (~1.0 m/s) still stops behind its stop
      if not ok_:
        S['out'] = None
        return None
      if now_ - getattr(self, 'fs_go_t', -1e9) > 1.0:
        self.fs_go_n = getattr(self, 'fs_go_n', 0) + 1
        self.get_logger().warn(f'[h2h] quick go: the target drives away (gap {gap:.2f} m, vs {vs:.2f} m/s, moving {now_ - S["mv0"]:.2f} s, '
                               f'planner cap {raw:.2f})')
      self.fs_go_t = now_
      S['out'] = max(min(vs, vph, 1.0), 0.5)         # then up at a_up with the target (the start kick turns the wheels)
      return S['out']
    S['mv0'] = None
    if vw < 0.3 and moving and qg_:
      self.fs_go_t = now_                # still standing after the go (kick, start gate): the target keeps driving away
    if not (sm_ or (qg_ and now_ - getattr(self, 'fs_go_t', -1e9) < 0.5)) or urg >= 2 or (not moving and vs <= 0.0):
      S['out'] = None
      return None
    prev = S['out']
    if bp_ and raw < vw and (not moving or vph < vw) and (prev is None or raw <= prev):      # gap / closing speed ask for braking: planner cap as it is
      S['out'] = float(raw) if vw >= 0.3 else None      # (the way up again is smoothed from here)
      return None
    out = max(raw, min(max(vs + 0.5 * (gap - 1.5), 0.0), vs + 0.5, vph)) if moving else raw
    if prev is not None:
      if out > prev:
        far_ = raw > vs + 1.0 and raw > prev + 1.0      # the planner sees free room (the lead left): no low-pass
        if far_:
          out = min(out, prev + 8.0 * dt)
        elif out - prev > 0.1:
          out = prev + min((out - prev) * min(dt / max(tau, 1e-3), 1.0), aup * dt)
        else:
          out = prev
      elif moving:                       # down: low-pass / a_dn while the physical stop behind the target fits (vph), else at once
        lp_ = prev - min((prev - out) * min(dt / max(tau, 1e-3), 1.0), adn * dt) if prev - out > 0.1 else prev
        out = max(out, min(lp_, vph, max(vw + 0.5, raw)))
      else:
        out = max(out, min(prev - adn * dt, vph))
    if not moving and out <= 0.0:
      S['out'] = None
      return None
    S['out'] = float(out)
    self.fs_n = getattr(self, 'fs_n', 0) + 1
    return S['out']

  def leadAway(self):
    '''(12/17, sim dyn 71 run 0: 3 wall contacts at s 17) h2h_away_keep 'dv,gap': True = the line steering may not START: the policy is
    steering (or did until 0.4 s ago) and rolling, and the H2H target is >= gap m ahead and >= dv m/s faster than we are. (A car 5.9 m ahead at 4.7 m/s while we
    crept through the S at 1.9 m/s took the steering from the policy (full left) to the line tracker (half left) for 2 s -> wide)'''
    s_ = str(self.get_parameter('h2h_away_keep').value or '').strip()
    o = (self.h2h.res or {}).get('cap_by') if s_ and self.h2h is not None else None
    now_ = time.monotonic()
    gap, vs, vw = (np.nan if q is None else float(q) for q in ((o or {}).get('gap'), (o or {}).get('vs'), self.odom_speed))
    hist = getattr(self, 'away_gaps', None) or []           # (time, gap) of the last scans with a target
    hist = [q for q in hist if now_ - q[0] < 0.2][-2:] + ([(now_, gap)] if np.isfinite(gap) else [])
    self.away_gaps = hist
    if not o or not np.isfinite(gap + vs + vw) or getattr(self, 'h2h_stopped', False):
      return False                           # (r209 3) unknown speed or gap: not away
    dv_, gm_ = (float(q) for q in s_.split(','))
    if not (vw > 0.8 and o.get('kind') in ('dynamic', 'new') and gap >= gm_ and vs - vw >= dv_):
      return False
    if max(int(getattr(self, 'h2h_urgent', 0) or 0), int(self.h2hUrgency())) >= 2:      # the last scan's level and this scan's
      return False
    if getattr(self, 'pps_latch', False):
      # taken over on the first scans, before the target's speed was known: given back once per TRAIL episode (r209 1: no flapping),
      # only <= 0.4 s after the take-over and when the measured gap opened over the last 2 scans (r209 2)
      ep_ = getattr(self, 'pps_ep_t0', None)
      if now_ - getattr(self, 'pps_latch_t', -1e9) > 0.4 or (ep_ is not None and getattr(self, 'away_back_ep', None) == ep_) \
         or len(hist) < 3 or not hist[-1][1] > hist[0][1]:
        return False
      self.pps_latch, self.away_back_ep = False, ep_
    self.away_keep_n = getattr(self, 'away_keep_n', 0) + 1
    self.get_logger().info(f"[h2h] the target drives away (gap {gap:.1f} m, {vs:.1f} against {vw:.1f} m/s): the policy keeps the steering",
                           throttle_duration_sec=2.0)
    return True

  def awayRelease(self, now_, pose, lost_for):
    '''(12/17 r83) h2h_away_release: True = the leader is gone and the car is close enough to the line for the policy'''
    s_ = str(self.get_parameter('h2h_away_release').value or '').strip()
    h = self.h2h
    if not s_ or h is None or pose is None or lost_for > 0.0 or self.carpv is None or self.carpv.hint is None:
      return False
    dist, op_, quiet, dm_, pm_ = (float(q) for q in s_.split(','))
    if h.v_cap is not None or (h.res or {}).get('mode') == 'TRAIL' or getattr(self, 'h2h_stopped', False) \
       or now_ - getattr(self, 'pps_trail_t', now_) < quiet:
      return False
    ol_ = getattr(h, 'obs_last', None)
    vw = float(self.odom_speed or 0.0)
    if ol_ is None or any(0.0 < float(o.get('gap', 99.0)) <= dist and float(o.get('vs', 0.0)) - vw <= op_ for o in ol_[1]):
      return False
    tp = self.carpv.tp
    i = int(self.carpv.hint) % int(tp.n)
    hh = float(tp.heading[i])
    dx, dy = float(pose[0]) - float(tp.xy[i][0]), float(pose[1]) - float(tp.xy[i][1])
    ep = (float(pose[2]) - hh + np.pi) % (2 * np.pi) - np.pi
    return abs(-np.sin(hh) * dx + np.cos(hh) * dy) < dm_ and abs(ep) < pm_

  def hbRampStart(self, now_t, blip=False):
    '''(12/17) the hand-back ramp (h2h_handback_ramp) starts from the wheel speed now; (P46) h2h_handback_from_out: from max(wheel,
    the last H2H output); blip (h2h_blip_release): back to the policy within its dur s'''
    if float(self.get_parameter('h2h_handback_ramp').value or 0.0) > 0 and self.odom_speed is not None:
      v0_ = float(self.odom_speed)
      lo_ = getattr(self, 'h2h_out_last', None)
      if (blip or bool(self.get_parameter('h2h_handback_from_out').value)) and lo_ is not None and time.monotonic() - lo_[0] < 0.3:
        v0_ = max(v0_, float(self.policy_to_car_speed(lo_[1])))
      dur_ = None
      if blip:
        try:
          dur_ = float(str(self.get_parameter('h2h_blip_release').value).split(',')[2])
        except Exception:                  # noqa: BLE001
          dur_ = 0.5
      self.hb_ramp = (time.monotonic(), v0_, dur_)

  def blipRelease(self, t0, t_last, now_):
    '''(12/17 P46, h2h_blip_release 'trail_max,quiet,dur') True: the latch came from a TRAIL / cap episode <= trail_max s long and there
    has been no target (no cap, no TRAIL, no counted object 0-8 m ahead) for quiet s'''
    bs_ = str(self.get_parameter('h2h_blip_release').value or '')
    h = self.h2h
    if not bs_ or t0 is None or t_last is None or h is None:
      return False
    try:
      tmax_, quiet_ = (float(q) for q in bs_.split(',')[:2])
    except Exception:                      # noqa: BLE001
      return False
    if t_last - t0 > tmax_ or now_ - t_last < quiet_:
      return False
    if h.v_cap is not None or (h.res or {}).get('mode') == 'TRAIL':
      return False
    try:                                   # no object the planner counts (after sm.cap_confirm / ghost_zone) 0-8 m ahead
      ol_ = getattr(h, 'obs_last', None)
      if ol_ is None or any(0.0 < float(o.get('gap', 99.0)) <= 8.0 for o in ol_[1]):
        return False
    except Exception:                      # noqa: BLE001
      return False
    return True

  def h2hOnset(self, action, vc, teleop_active, now_):
    '''(12/17, car 1045 t 339.9) h2h_onset_soft 'drop,n': a NEW H2H limit while the motor still pushes (last command above the wheel
    speed) was a step 4.87 -> 3.69 m/s at 4.5 m/s in one cycle -> VESC fault 4. The first n cycles go no lower than wheel - drop, then
    as before. Not at urgency >= the third value (2), never above the last command, never when another stage (below the H2H limit) set the command'''
    if vc is None or teleop_active or self.odom_speed is None or self.prev_speed_cmd is None:
      return
    prev = float(self.prev_speed_cmd)
    if float(vc) >= prev - 1e-3:
      return                                # the limit does not cut anything
    if now_ - getattr(self, 'on_bind', -1e9) > 0.2:
      self.on_left = self.on_cfg[1] if prev > float(self.car_to_policy_speed(self.odom_speed)) else 0      # a new limit, motor pushing
    self.on_bind = now_
    if getattr(self, 'on_left', 0) <= 0:
      return
    self.on_left -= 1
    if getattr(self, 'h2h_urgent', 0) >= self.on_cfg[2] or float(action[1]) < float(vc) - 1e-3:
      return
    gap = ((getattr(self.h2h, 'res', None) or {}).get('cap_by') or {}).get('gap')
    v_ = float(self.odom_speed)
    if gap is None or float(gap) < max(self.on_cfg[3], 0.7 + 0.1 * v_ + v_ * v_ / 9.0):
      return                                # no room to spare: full braking at once (sim: seen at 2.6 m at 4.5 m/s)
    fl = min(float(self.car_to_policy_speed(max(float(self.odom_speed) - self.on_cfg[0], 0.0))), prev, float(getattr(self, 'on_want', prev)))
    if float(self.odom_speed) > 1.0 and fl > float(action[1]):
      self.on_n = getattr(self, 'on_n', 0) + 1
      if self.on_left == self.on_cfg[1] - 1:
        self.get_logger().info(f'[h2h] soft onset: wheel {float(self.odom_speed):.2f}, command {prev:.2f} -> {fl:.2f} (limit {float(vc):.2f})')
      action[1] = fl

  def h2hRamp(self, cmd, cut):
    '''(12/16 r174 E1) an H2H cut (cap > 0 or the trailing ceiling) to `cut`: with h2h_keep_guard and the wheels above
    h2h_ramp_above the command falls at most h2h_stop_decel from the last command (a cap 6 -> 1.2 m/s was a step while a STOP
    ramped), never above the wheel speed + 0.3 m/s (that part asks the VESC for no braking) nor above the policy command'''
    if not bool(self.get_parameter('h2h_keep_guard').value) or self.prev_speed_cmd is None or self.odom_speed is None \
       or getattr(self, 'scan_now_t', None) is None or self.prev_cmd_time is None:
      return cut
    vw_ = float(self.car_to_policy_speed(self.odom_speed))
    if vw_ <= float(self.get_parameter('h2h_ramp_above').value) or self.h2hFast():
      return cut                  # (12/16 19:30) urgent: the cut at once (before r174 E1 a cap > 0 was a step: 0.21-0.28 m left at 7.3-7.6 m/s)
    dt_ = min(max(self.scan_now_t - self.prev_cmd_time, 0.005), 0.1)
    out = max(cut, min(float(self.prev_speed_cmd) - self.h2hDecel() * dt_, cmd, vw_ + 0.3))
    self.h2h_cut_ramps = getattr(self, 'h2h_cut_ramps', 0) + int(out > cut + 1e-3)
    return out

  def vescInit(self):
    '''(12/16 23:00, P32) the VESC brake shaper on every /drive message: wraps drive_pub.publish (outermost)'''
    self.vs_log, self.vs_log_n, self.vs_clk, self.vs_pub_m = None, 0, None, None
    self.vs_err_n = 0
    try:
      inner_ = self.drive_pub.publish

      def pub_vs(m, _p=inner_):
        req_ = None
        try:
          req_ = float(m.drive.speed)
          if not np.isfinite(req_):      # (12/17 r191 5) never a NaN speed to the VESC
            self.get_logger().error('[speed] non-finite /drive speed -> 0', throttle_duration_sec=2.0)
            req_ = 0.0
            m.drive.speed = 0.0
          if not np.isfinite(float(m.drive.steering_angle)):
            m.drive.steering_angle = 0.0
          t_ = self.vescClock()
          m.drive.speed = float(self.vescShape(req_, t_))
          self.vescFeedback(req_, float(m.drive.speed))
          self.vescLog(t_, req_, float(m.drive.speed))
        except Exception as e:            # noqa: BLE001 (never block a command)
          # (12/17 r191 5) a shaper failure: no rise above the last sent speed (no surprise acceleration), state reset
          self.vs_err_n += 1
          try:
            prev_ = getattr(self, 'vs_sent', None)
            if req_ is not None and prev_ is not None and np.isfinite(prev_):
              m.drive.speed = float(max(0.0, min(req_, prev_)))
            self.vescReset('error')
          except Exception:               # noqa: BLE001
            pass
          self.get_logger().error(f'[speed] VESC brake shaper: {e!r} (n {self.vs_err_n})', throttle_duration_sec=2.0)
        self.vs_sent = float(m.drive.speed)
        self.vs_last_steer = float(m.drive.steering_angle)
        if getattr(self, 'slip', None) is not None:
          try:
            self.slip.steer(time.monotonic(), self.vs_last_steer)
          except Exception:               # noqa: BLE001
            pass
        return _p(m)
      self.drive_pub.publish = pub_vs
    except Exception as e:                # noqa: BLE001
      self.get_logger().error(f'[speed] VESC brake shaper NOT installed: {e!r}')

  def vescFeedback(self, req_, out_):
    '''(12/17 r191 #5) when the shaper sent LESS than asked (crawl hold, debounce, error fallback), prev_speed_cmd = what was sent
    (policy units), so the next rise is slew-limited from the real command. When it sent MORE (brake floors) prev_speed_cmd keeps the
    request: the guards then do not compound with the shaper (the validated braking). The RMA history keeps the policy's command
    (as in every validated sim / car run).'''
    if not bool(self.get_parameter('vesc_shape_v2').value):
      return                                # v1 (the car build): no feedback
    if out_ < req_ - 1e-3 and getattr(self, 'prev_speed_cmd', None) is not None:
      self.prev_speed_cmd = min(float(self.prev_speed_cmd), float(self.car_to_policy_speed(out_)))

  def vescClock(self):
    '''time of this /drive message [s]: the scan stamp; a message sent without a new scan (tracker holdover, timer) adds the
    monotonic time since the last one'''
    st_, mo_ = getattr(self, 'scan_now_t', None), time.monotonic()
    c_ = self.vs_clk
    if st_ is not None and (c_ is None or st_ > c_[0] + 1e-4):
      self.vs_clk = (float(st_), mo_, float(st_))
      return float(st_)
    if c_ is None:
      return mo_
    t_ = c_[2] + max(mo_ - c_[1], 0.0)
    self.vs_clk = (c_[0], mo_, t_)
    return t_

  def vescReset(self, why):
    '''(12/17 r191 #5) forget the brake state (another source had the car: teleop / watchdog, or a shaper error)'''
    self.vs_prev, self.vs_braking, self.vs_on_t, self.vs_coast_t0 = None, False, -1e9, None
    self.vs_drive_t, self.vs_brk_t = -1e9, -1e9
    self.vs_resets = getattr(self, 'vs_resets', 0) + 1
    self.vs_reset_why = why

  def vescWheel(self, mo_):
    '''(12/17 r191 #5) (wheel speed, fresh, highest reading of the last 0.1 s): fresh = received within vesc_shape_stale_t
    (monotonic) and its value changed within vesc_shape_stale_t (a repeated / frozen reading is stale too)'''
    vw = abs(float(self.odom_speed))
    st_ = float(self.get_parameter('vesc_shape_stale_t').value)
    if vw != getattr(self, 'vs_vw_last', None):
      self.vs_vw_last, self.vs_vw_chg = vw, mo_
    ot_ = getattr(self, 'odom_time', None)
    fresh = (ot_ is not None and mo_ - ot_ <= st_ and mo_ - getattr(self, 'vs_vw_chg', mo_) <= st_)
    hist = [h for h in getattr(self, 'vs_vw_hist', []) if mo_ - h[0] <= 0.1] + [(mo_, vw)]
    self.vs_vw_hist = hist
    # coast lead: while the wheels speed up the reading lags the motor (0024 t118.4: odom 0.72-0.95, VESC 1.06-1.08 m/s)
    slope = (hist[-1][1] - hist[0][1]) / (hist[-1][0] - hist[0][0]) if hist[-1][0] - hist[0][0] > 0.03 else 0.0
    return vw, fresh, max(h[1] for h in hist), min(max(slope * 0.05, 0.0), 0.2)

  def vescShape(self, cmd, now_t):
    '''(12/17 05:30) vesc_shape_v2 true -> vescShapeV2; false (default) -> vescShapeV1 (the 12/17 00:00 car build, unchanged)'''
    if bool(self.get_parameter('vesc_shape_v2').value):
      return self.vescShapeV2(cmd, now_t)
    return self.vescShapeV1(cmd, now_t)

  def vescShapeV1(self, cmd, now_t):
    '''(12/16 23:00, P32) VESC brake shaper on the published speed [car m/s] (see vesc_shape): returns the shaped command.
    (12/17 05:30) The v1 shaper of the 12/17 00:00 car build, VERBATIM (vesc_shape_v2 false, the default): run 53 and every config
    without the key behave exactly as on the car.'''
    gp_ = lambda k: self.get_parameter(k).value
    self.vs_stage = ''
    if not bool(gp_('vesc_shape')) or self.odom_speed is None or self.teleopActive():
      self.vs_prev, self.vs_t, self.vs_braking = cmd, now_t, False
      return cmd
    vw = abs(float(self.odom_speed))
    prev = getattr(self, 'vs_prev', None)
    prev = cmd if prev is None else float(prev)
    dt = min(max(now_t - (getattr(self, 'vs_t', None) or now_t), 0.005), float(gp_('vesc_shape_dt_max')))
    self.vs_t = now_t
    out = cmd
    crawl_v = float(gp_('vesc_shape_crawl_v'))
    if vw >= 0.15 and vw < float(gp_('vesc_shape_vmax')):
      base = min(prev, vw + 0.1)                   # the drive part above the wheel speed asks no braking current: cut at once
      if cmd < base - 1e-3:
        if not getattr(self, 'vs_braking', False):
          self.vs_on_t = now_t                     # a brake starts now (the previous output was not below the wheels)
        on_ = now_t - getattr(self, 'vs_on_t', -1e9) < float(gp_('vesc_shape_on_t'))
        if on_:
          r, self.vs_stage = float(gp_('vesc_shape_on_rate')), 'on'
        elif vw >= float(gp_('vesc_shape_low_v')):
          r, self.vs_stage = float(gp_('vesc_shape_rate_mid')), 'mid'
        else:
          r, self.vs_stage = float(gp_('vesc_shape_rate_low')), 'low'
        if vw < crawl_v:
          cr_ = float(gp_('vesc_shape_crawl_rate'))
          r, self.vs_stage = (min(r, cr_) if r > 0 else cr_), self.vs_stage + '+crawl'
        lim = base - r * dt if r > 0 else -1e9
        if on_:                                    # brake start: at most on_err below the wheels, at most `step` per message
          lim = max(lim, min(base, vw - float(gp_('vesc_shape_on_err'))), base - float(gp_('vesc_shape_step')))
        if int(getattr(self, 'h2h_urgent', 0) or 0) >= 2:
          # contact otherwise (H2H urgent level 2): no rate limit, only <= urg_err below the wheels and `step` per message
          # (the hardbrake sim: a leader stopping dead 3-4 m ahead -> contact 8 of 8 with the 3 m/s^2 low-speed rate)
          lim = max(min(base, vw - float(gp_('vesc_shape_urg_err'))), base - float(gp_('vesc_shape_step')))
          self.vs_stage = 'urgent'
        if cmd < lim:
          out = lim
          self.vs_hits = getattr(self, 'vs_hits', 0) + 1
          if lim - cmd > 0.5:
            self.vs_big = getattr(self, 'vs_big', 0) + 1
            self.get_logger().info(f'[speed] VESC shaper: cmd {cmd:.2f} -> {lim:.2f} m/s at wheel {vw:.2f} '
                                   f'({self.vs_stage}, n {self.vs_big})', throttle_duration_sec=1.0)
        else:
          self.vs_stage = ''
      hold_ = float(gp_('vesc_shape_crawl_hold'))
      if hold_ > 0 and vw < crawl_v and out > max(prev, vw + 0.2) and now_t - getattr(self, 'vs_brk_t', -1e9) < hold_:
        out, self.vs_stage = max(prev, vw + 0.2), 'hold'       # no drive -> brake dither in a crawl (2204 t 142.8)
        self.vs_hold_n = getattr(self, 'vs_hold_n', 0) + 1
    out = max(float(out), 0.0)
    br_ = out < vw - 0.05                          # below the wheels = braking current (the onset timer runs from the first such message)
    if br_ and getattr(self, 'vs_braking', False):
      lo_ = min(getattr(self, 'vs_lo', out), out)
      if out > lo_ + 0.15:                         # the command rose during the brake (short drive pulse): the next fall is a new onset
        br_, lo_ = False, out
      self.vs_lo = lo_
    else:
      self.vs_lo = out
    self.vs_braking = br_
    if br_:
      self.vs_brk_t = now_t
    self.vs_prev = out
    return out

  def vescShapeV2(self, cmd, now_t):
    '''(12/16 23:00, P32; v2 12/17 01:20) VESC brake shaper on the published speed [car m/s] (see vesc_shape): returns the shaped
    command'''
    gp_ = lambda k: self.get_parameter(k).value
    self.vs_stage = ''
    mo_ = time.monotonic()
    if not bool(gp_('vesc_shape')) or self.odom_speed is None or self.teleopActive():
      if self.odom_speed is not None and self.teleopActive() and getattr(self, 'vs_prev', None) is not None:
        self.vescReset('teleop')            # the keyboard has the car: our commands never reach it
      self.vs_t, self.vs_pub_mono = now_t, mo_
      self.vs_prev = None if self.teleopActive() else cmd
      return cmd
    if mo_ - (getattr(self, 'vs_pub_mono', None) or mo_) > float(gp_('vesc_shape_gap')) and getattr(self, 'vs_prev', None) is not None:
      self.vescReset('gap')                 # no /drive for a while: the watchdog ramped the car (its own handover follows)
    self.vs_pub_mono = mo_
    vw, fresh, vw_hi, lead_ = self.vescWheel(mo_)
    prev = getattr(self, 'vs_prev', None)
    prev = (vw + 0.1) if prev is None else float(prev)   # after a reset: as if the last command held the wheel speed
    dt = min(max(now_t - (getattr(self, 'vs_t', None) or now_t), 0.005), float(gp_('vesc_shape_v2_dt_max')))
    self.vs_t = now_t
    urg_ = int(getattr(self, 'h2h_urgent', 0) or 0) if mo_ - (getattr(self, 'h2h_urgent_t', None) or -1e9) < 0.15 else 0
    if getattr(self, 'h2h_vc', None) is not None and mo_ - (getattr(self, 'h2h_urgent_t', None) or -1e9) < 0.15:
      self.vs_cap_mono = mo_                       # an H2H cap / STOP is active this scan (coast source 'h2h')
    out = cmd
    crawl_v = float(gp_('vesc_shape_crawl_v'))
    vmax_, taper_ = float(gp_('vesc_shape_vmax')), max(float(gp_('vesc_shape_taper')), 1e-3)
    w_ = min(max((vmax_ - vw) / taper_, 0.0), 1.0)      # 1 = full shaping, 0 = none (continuous, no cliff)
    step_ = float(gp_('vesc_shape_step'))
    if vw >= 0.15 and w_ > 0.0:
      base = min(prev, vw + 0.1)                   # the drive part above the wheel speed asks no braking current: cut at once
      if cmd < base - 1e-3:
        if not fresh:
          # stale / repeated wheel reading: no wheel-based floor, only `step` per message from the last output
          lim = base - step_
          self.vs_stage = 'stale'
        else:
          ct_ = float(gp_('vesc_shape_coast_t'))
          c0_ = getattr(self, 'vs_coast_t0', None)
          if not getattr(self, 'vs_braking', False):
            # the output is not below the wheels yet: the brake (re)starts now. One coast per brake request (vs_coast_t0 is
            # cleared when the request ends), only right after driving
            src_ok = (str(gp_('vesc_shape_coast_src')) == 'all' or cmd <= 0.05
                      or mo_ - (getattr(self, 'vs_cap_mono', None) or -1e9) < 0.5)
            if (c0_ is None and ct_ > 0 and urg_ < 2 and src_ok and vw < float(gp_('vesc_shape_coast_v'))
                    and now_t - getattr(self, 'vs_drive_t', -1e9) < float(gp_('vesc_shape_coast_win'))):
              c0_ = self.vs_coast_t0 = now_t       # P38: coast first (~0 A), the onset clock starts after it
              self.vs_coast_v0 = vw + lead_        # the motor speed now (the reading lags while the wheels speed up)
            coasting_ = c0_ is not None and now_t - c0_ < ct_
            self.vs_on_t = (c0_ + ct_) if coasting_ else now_t
          coast_ = c0_ is not None and now_t - c0_ < ct_ and urg_ < 2
          on_ = (not coast_) and now_t - getattr(self, 'vs_on_t', -1e9) < float(gp_('vesc_shape_on_t'))
          if coast_:
            r, self.vs_stage = 0.0, 'coast'
          elif on_:
            r, self.vs_stage = float(gp_('vesc_shape_on_rate')), 'on'
          elif vw >= float(gp_('vesc_shape_low_v')):
            r, self.vs_stage = float(gp_('vesc_shape_rate_mid')), 'mid'
          else:
            r, self.vs_stage = float(gp_('vesc_shape_rate_low')), 'low'
          if vw < crawl_v and not coast_:
            cr_ = float(gp_('vesc_shape_crawl_rate'))
            r, self.vs_stage = (min(r, cr_) if r > 0 else cr_), self.vs_stage + '+crawl'
          lim = base - r * dt if r > 0 else -1e9
          if coast_:
            # coast (~0 A): the command follows a gentle coast-down (rate_low) from the motor speed at the coast start, never
            # below the wheel reading - coast_err, never above the last output
            ref_ = max(vw, float(getattr(self, 'vs_coast_v0', vw)) - float(gp_('vesc_shape_rate_low')) * (now_t - c0_))
            lim = min(prev, ref_ - float(gp_('vesc_shape_coast_err')))
          elif on_:                                # brake start: at most on_err below the wheels, at most `step` per message
            lim = max(lim, min(base, vw - float(gp_('vesc_shape_on_err'))), base - step_)
          elif bool(gp_('vesc_shape_step_keep')) and base - step_ > lim:   # (Codex r192 C4) mid / low braking: the step
            lim = base - step_                                               # bound stays after the onset
            self.vs_stage += '+keep'
            self.vs_keep_n = getattr(self, 'vs_keep_n', 0) + 1
          if urg_ >= 2:
            # contact otherwise (H2H urgent level 2): no rate limit, only <= urg_err below the wheels and `step` per message
            # (the hardbrake sim: a leader stopping dead 3-4 m ahead -> contact 8 of 8 with the 3 m/s^2 low-speed rate)
            lim = max(min(base, vw - float(gp_('vesc_shape_urg_err'))), base - step_)
            self.vs_stage = 'urgent'
        lim = cmd + w_ * (lim - cmd)               # taper toward vmax (lim > cmd here when it binds)
        rmax_ = float(gp_('vesc_shape_raise_max'))
        if rmax_ >= 0.0 and lim > cmd + rmax_:
          lim = cmd + rmax_                        # (option) never more than raise_max above the request
        if cmd < lim:
          out = lim
          self.vs_hits = getattr(self, 'vs_hits', 0) + 1
          if lim - cmd > 0.5:
            self.vs_big = getattr(self, 'vs_big', 0) + 1
            self.get_logger().info(f'[speed] VESC shaper: cmd {cmd:.2f} -> {lim:.2f} m/s at wheel {vw:.2f} '
                                   f'({self.vs_stage}, n {self.vs_big})', throttle_duration_sec=1.0)
        else:
          self.vs_stage = ''
      else:
        self.vs_coast_t0 = None                    # no brake request: the next one may coast again
      dd_ = float(gp_('vesc_shape_drive_drop'))
      if dd_ > 0 and urg_ < 2 and prev > vw + 0.3 and out < prev - dd_:
        # (12/17 P43) driving (last output > wheels + 0.3 = high motor current): the set point falls <= drive_drop per message. A
        # one-message drop >= 0.8 m/s while at +30 A reverses the VESC speed PID's current at once (derivative kick) even when the
        # new set point is still above the wheels: 4 fault-4 cuts in 40 such drops >= 0.9 in the car logs (0024 / 0458 launch-kick end
        # 2.0 -> 0.9, 0458 H2H cap 4.13 -> 3.07, 0139), 0 in 38 drops of 0.3-0.9. H2H urgency 2 (contact otherwise) is exempt
        out, self.vs_stage = prev - dd_, 'drop'
        self.vs_drop_n = getattr(self, 'vs_drop_n', 0) + 1
      hold_ = float(gp_('vesc_shape_crawl_hold'))
      if hold_ > 0 and vw < crawl_v and out > max(prev, vw + 0.2) and now_t - getattr(self, 'vs_brk_t', -1e9) < hold_:
        out, self.vs_stage = max(prev, vw + 0.2), 'hold'       # no drive -> brake dither in a crawl (2204 t 142.8)
        self.vs_hold_n = getattr(self, 'vs_hold_n', 0) + 1
    if bool(gp_('h2h_cap_ramp')):
      if getattr(self, 'h2h_vc', None) is not None and mo_ - (getattr(self, 'h2h_urgent_t', None) or -1e9) < 0.15:
        self.cr_cap_mono, self.cr_vc = mo_, float(self.h2h_vc)
      if mo_ - (getattr(self, 'cr_cap_mono', None) or -1e9) < 0.15:     # (a one-scan cap gap does not end the ramp: 0537 t 218.81)
        out = self.capRamp(cmd, out, prev, vw, dt, mo_)
    lg_ = str(gp_('vesc_shape_low_gap') or '').strip()
    if lg_ and fresh:
      lgv_, lgg_ = (float(q) for q in lg_.split(',')[:2])
      rc_ = getattr(self, 'race', None)
      node_ = ((rc_ is not None and getattr(rc_, 'state', '') == 'hold')                  # race HOLD (stuck / crash / lost)
               or mo_ - (getattr(self, 'h2h_bind_mono', None) or -1e9) < 0.15            # the H2H cap / stop cut the command
               or bool(getattr(self, 'zero_why', None)))                                  # a node stage zeroed it (start gate, ...)
      if node_ and 0.3 < vw < lgv_ and urg_ < 2 and self.vs_stage != 'cap_emerg' and out < vw - lgg_:
        out = vw - lgg_                            # (12/17 P48) brake with at most lgg_ below the wheels at low speed
        self.vs_stage = (self.vs_stage + '+' if self.vs_stage else '') + 'lowgap'
        self.vs_lowgap_n = getattr(self, 'vs_lowgap_n', 0) + 1
    # debounce (any wheel speed below deb_v, also standing): stop / start / stop within deb_t -> the next start waits
    deb_t = float(gp_('vesc_shape_deb_t'))
    if deb_t > 0:
      if cmd <= 0.05:
        if now_t - getattr(self, 'vs_start_t', -1e9) < deb_t:
          self.vs_deb = True                       # this stop came right after a start
        self.vs_stop_req_t = now_t
      if (getattr(self, 'vs_deb', False) and out > max(prev, 0.05) and vw < float(gp_('vesc_shape_deb_v'))):
        if now_t - getattr(self, 'vs_stop_req_t', -1e9) < deb_t:
          out, self.vs_stage = max(min(out, max(prev, vw + 0.2 if vw >= 0.15 else 0.0)), 0.0), 'debounce'
          self.vs_deb_n = getattr(self, 'vs_deb_n', 0) + 1
        else:
          self.vs_deb = False
      if prev <= 0.05 < out:
        self.vs_start_t = now_t                    # a start (from a stop command)
    out = max(float(out), 0.0)
    if out > vw + 0.1 and getattr(self, 'vs_coast_t0', None) is None:
      self.vs_drive_t = now_t                      # driving: the next brake onset coasts first
    br_ = out < vw - 0.05                          # below the wheels = braking current (the onset timer runs from the first such message)
    if br_ and getattr(self, 'vs_braking', False):
      lo_ = min(getattr(self, 'vs_lo', out), out)
      if out > lo_ + 0.15 and out >= vw - float(gp_('vesc_shape_reon_gap')):
        br_, lo_ = False, out                      # the command rose to the wheels during the brake (drive pulse): the next fall is a new onset
      self.vs_lo = lo_
    else:
      self.vs_lo = out
    self.vs_braking = br_
    if br_:
      self.vs_brk_t = now_t
    self.vs_prev = out
    return out

  def capRamp(self, cmd, out, prev, vw, dt, mo_):
    '''(12/17 P44, h2h_cap_ramp) the H2H cap ramp on the shaper output [car m/s] (see h2h_cap_ramp): only raises `out`, never
    above the last output (fall) / only lowers it after a cap STOP (release)'''
    gp_ = lambda k: self.get_parameter(k).value
    vc_ = float(self.cr_vc)
    if vc_ <= 0.05:
      self.cr_stop_mono = mo_
    bind_ = mo_ - (getattr(self, 'h2h_bind_mono', None) or -1e9) < 0.15
    rel_ = mo_ - (getattr(self, 'cr_stop_mono', None) or -1e9) < float(gp_('h2h_cap_ramp_rel_t'))
    hi_ = vw >= float(gp_('h2h_cap_ramp_v'))
    a_ = float(gp_('h2h_cap_ramp_a'))
    if out < prev - 1e-3 and (bind_ or rel_):
      emerg_ = False
      dd_ = float(gp_('vesc_shape_drive_drop'))
      if hi_:
        # >= _v: below the wheels <= step_hi per message (P19: big brake steps at >= 3-5 m/s almost never faulted); the drive part
        # and the crossing of the wheel speed (last output > wheels - 0.2: the current is still positive, a bigger step reverses it
        # at once, P43 / 0537 5.9 -> 2.7 and 8.0 -> 4.2 at +30 A) <= drive_drop per message
        fall_, cross_ = float(gp_('h2h_cap_ramp_step_hi')), dd_
      else:
        a_need = 0.0
        try:                             # the stop must fit: cap obstacle gap - contact margin (+ its own stop) - the reaction lag
          o_ = (self.h2h.res or {}).get('cap_by') or {}
          if o_ and vw > 0.3:
            vo_ = max(float(o_.get('vs', 0.0)), 0.0)
            room_ = (float(o_['gap']) - float(gp_('h2h_urgent_contact')) + vo_ * vo_ / (2.0 * float(self.h2h.sm.cfg['safe_a_opp']))
                     - vw * float(gp_('h2h_cap_ramp_lag')))
            a_need = vw * vw / (2.0 * room_) if room_ > 0.05 else 1e3
        except Exception:                # noqa: BLE001
          a_need = 0.0
        if a_need > a_:
          a_, emerg_ = max(a_, min(a_need, float(gp_('h2h_cap_ramp_amax')))), True
        # < _v: the low-speed rule (P19: fault 4 = abrupt braking at low speed): every fall, also the drive part / the kick end
        # (0537 kick 2.0 -> 1.3 at 0.9 m/s), at a_ per time; an emergency at most 0.3 m/s per message
        fall_ = min(a_ * dt, 0.3) if emerg_ else a_ * dt
        cross_ = fall_
      lim_ = min(prev, vw + 0.1) - fall_
      if prev > vw - 0.2:
        lim_ = max(lim_, prev - cross_)
      if vw > float(gp_('h2h_cap_ramp_stop_v')):
        lim_ = max(lim_, float(gp_('h2h_cap_ramp_floor')))     # 0 coasts: brake with a positive set point
      if lim_ > out + 1e-4:
        out = lim_
        self.vs_stage = 'cap_emerg' if emerg_ else 'cap_ramp'
        self.cr_n = getattr(self, 'cr_n', 0) + 1
        self.cr_emerg_n = getattr(self, 'cr_emerg_n', 0) + int(emerg_)
    elif (bind_ or rel_) and vw > float(gp_('h2h_cap_ramp_stop_v')) and out < float(gp_('h2h_cap_ramp_floor')) - 1e-4 \
         and not out > prev + 1e-3:
      out = min(float(gp_('h2h_cap_ramp_floor')), vw - 0.3)       # back to the floor: 0 coasts (still below the wheels)
      self.vs_stage = 'cap_floor'
      self.cr_n = getattr(self, 'cr_n', 0) + 1
    elif rel_ and vc_ > 0.05 and out > prev + 1e-3:
      fl_ = max(prev, vw + 0.3)
      kc_ = getattr(self, 'kick_cfg', None)
      if kc_ and vw < float(kc_['below']):
        fl_ = max(fl_, min(float(kc_['speed']), out))   # the motor start (kick) stays
      lim_ = fl_ + float(gp_('h2h_cap_ramp_up')) * dt
      if out > lim_ + 1e-4:
        out = lim_
        self.vs_stage = 'cap_rel'
        self.cr_rel_n = getattr(self, 'cr_rel_n', 0) + 1
    return out

  def vescLog(self, t_, req_, out_):
    '''(12/16 23:00, Codex r186 E6) one row per /drive message: logs/vesc_*.csv'''
    if self.vs_log is None:
      p_ = str(self.get_parameter('vesc_shape_log').value).strip()
      try:
        h_ = str(self.get_parameter('h2h_log').value).strip().lower()
      except Exception:                   # noqa: BLE001
        h_ = ''
      if p_.lower() == 'none' or (not p_ and h_ == 'none'):
        self.vs_log = False
        return
      p_ = p_ or os.path.join('logs', time.strftime('vesc_%m%d_%H%M%S.csv'))
      try:
        self.vs_log = AsyncLog(p_)          # (12/17 ready) the disk write is off the callback
        self.vs_log.write('t,mono,pub_dt,scan_age,odom_age,wheel,req,sent,stage,braking,on_age,h2h_cap,urgent,h2h_reason,stop\n')
        import atexit
        atexit.register(self.vs_log.close)
        self.get_logger().warn(f'[speed] VESC shaper log -> {p_}')
      except Exception as e:              # noqa: BLE001
        self.vs_log = False
        self.get_logger().error(f'[speed] VESC shaper log off: {e!r}')
        return
    if not self.vs_log:
      return
    mo_ = time.monotonic()
    pdt_ = mo_ - self.vs_pub_m if self.vs_pub_m is not None else float('nan')
    self.vs_pub_m = mo_
    cb_ = getattr(self, 'cb_last', None)
    ot_ = getattr(self, 'odom_time', None)
    res_ = (getattr(self.h2h, 'res', None) or {}) if getattr(self, 'h2h', None) is not None else {}
    vc_ = getattr(self, 'h2h_vc', None)
    oa_ = min(t_ - getattr(self, 'vs_on_t', -1e9), 99.0)
    self.vs_log.write(f"{t_:.4f},{mo_:.4f},{pdt_:.4f},{(mo_ - cb_) if cb_ else float('nan'):.4f},"
                      f"{(mo_ - ot_) if ot_ else float('nan'):.4f},{abs(float(self.odom_speed or 0.0)):.3f},{req_:.3f},{out_:.3f},"
                      f"{self.vs_stage},{int(bool(getattr(self, 'vs_braking', False)))},{oa_:.3f},"
                      f"{'' if vc_ is None else f'{float(vc_):.3f}'},{int(getattr(self, 'h2h_urgent', 0) or 0)},"
                      f"{res_.get('reason', '') or ''},{int(bool(getattr(self, 'h2h_stopped', False)))}\n")

  def h2hGapStr(self):
    o = ((self.h2h.res or {}).get('cap_by') or {}) if self.h2h is not None else {}
    return f"{float(o['gap']):.2f} m, {o.get('kind')}, vs {float(o['vs']):.2f} m/s" if o else 'no obstacle'

  def h2hStopLog(self, now_):
    '''(12/16 20:45, P27) a latched H2H STOP that holds the car: one warning after 3 s and every 5 s after that (no silent hold)'''
    if (self.odom_speed or 0.0) > 0.1:
      self.h2h_stoplog_t0 = None
      return
    if now_ - getattr(self, 'h2h_stoplog_call', -1e9) > 1.0:
      self.h2h_stoplog_t0 = None         # (12/17) another STOP than the last one: it kept the old start time ('held 22 s' after 0.3 s, car 1045)
    self.h2h_stoplog_call = now_
    if getattr(self, 'h2h_stoplog_t0', None) is None:
      self.h2h_stoplog_t0, self.h2h_stoplog_last = now_, now_ - 2.0
    if now_ - self.h2h_stoplog_t0 >= 3.0 and now_ - self.h2h_stoplog_last >= 5.0:
      self.h2h_stoplog_last = now_
      self.get_logger().warning(f'[h2h] STOP held {now_ - self.h2h_stoplog_t0:.0f} s: obstacle {self.h2hGapStr()} '
                                f'(restart when its cap >= h2h_go_above for h2h_go_time, or it leaves)')

  def h2hMidHold(self, vc, sb, now_):
    '''(12/16 20:45, car 2018 P27 "every hold ends by itself") standing while the H2H cap allows motion (>= h2h_stop_below) but the
    STOP latch (waits for h2h_go_above 2.0) or the crawl hold (a cap below the start-kick speed 2.0 holds 0 at standstill) keeps the
    command at 0: an object 1.5-2.4 m ahead that stays (a person standing / walking slowly) held the car until it was 2.4 m away.
    After h2h_stop_mid_max s the latch is released and the start kick past the cap is allowed for 1.5 s (logged)'''
    mm_ = float(self.get_parameter('h2h_stop_mid_max').value or 0.0)
    kb_ = float(self.kick_cfg['speed']) if self.kick_cfg else 0.0
    ga_ = max(float(self.get_parameter('h2h_go_above').value or 0.0), kb_)
    standing = abs(float(self.odom_speed or 0.0)) < 0.1
    if mm_ <= 0 or not standing or vc >= ga_:
      self.h2h_mid_t0, self.h2h_low_t0 = None, None
      if not standing:
        self.h2h_stand_gap0 = None
      return
    try:
      gap_ = float(((self.h2h.res or {}).get('cap_by') or {}).get('gap', np.nan))
    except Exception:                    # noqa: BLE001
      gap_ = float('nan')
    if bool(self.get_parameter('h2h_leave_reset').value):
      # (12/17 v17b, Codex r194 6.7) the 'moves away' evidence belongs to ONE target: a new target id, no target (gap unknown), a
      # reclassification (kind) or a STOP re-entry restart the closest-gap reference and the departure timer
      try:
        cb_r = (self.h2h.res or {}).get('cap_by') or {}
        key_ = (cb_r.get('id'), cb_r.get('kind'), bool(getattr(self, 'h2h_stopped', False)))
      except Exception:                  # noqa: BLE001
        key_ = None
      if key_ != getattr(self, 'h2h_leave_key', None) or not np.isfinite(gap_):
        self.h2h_stand_gap0, self.h2h_leave_t0 = None, None
        self.h2h_leave_key = key_
    if np.isfinite(gap_):                # the closest gap since we stand (the object leaving = this gap grows)
      g0_ = getattr(self, 'h2h_stand_gap0', None)
      self.h2h_stand_gap0 = gap_ if g0_ is None else min(g0_, gap_)
    if vc < sb:                          # really close (the RSS cap is below the STOP level): a real stop, the timer pauses
      self.h2h_low_t0 = getattr(self, 'h2h_low_t0', None) or now_
      if now_ - self.h2h_low_t0 > 0.5:
        self.h2h_mid_t0 = None
      return
    self.h2h_low_t0 = None
    self.h2h_mid_t0 = getattr(self, 'h2h_mid_t0', None) or now_
    # (a person walking away slower than the follow law's follow_vmin: the gap grew h2h_stop_leave_d m since we stopped -> go now)
    lv_ = float(self.get_parameter('h2h_stop_leave_d').value or 0.0)
    leaving = lv_ > 0 and np.isfinite(gap_) and getattr(self, 'h2h_stand_gap0', None) is not None \
      and gap_ >= self.h2h_stand_gap0 + lv_
    lvs_ = float(self.get_parameter('h2h_stop_leave_vs').value or 0.0)
    lvt_ = float(self.get_parameter('h2h_stop_leave_t').value or 0.0)
    try:
      cb_ = (self.h2h.res or {}).get('cap_by') or {}
      vs_ = float(cb_.get('vs', 0.0))
      stopped_tgt = cb_.get('kind') == 'static' or (lvs_ > 0 and abs(vs_) < lvs_)
    except Exception:                    # noqa: BLE001
      vs_, stopped_tgt = 0.0, False
    if leaving and lvs_ > 0 and vs_ < lvs_:
      leaving = False                    # (12/17) a box-fit jump of a stopped target is not 'moving away'
    if lvt_ > 0:
      if leaving:
        self.h2h_leave_t0 = getattr(self, 'h2h_leave_t0', None) or now_
        leaving = now_ - self.h2h_leave_t0 >= lvt_
      else:
        self.h2h_leave_t0 = None
    smx_ = float(self.get_parameter('h2h_stop_static_max').value or 0.0)
    if smx_ > 0 and stopped_tgt:
      mm_ = max(mm_, smx_)               # (12/17) a stopped target: hold, no creeping with start kicks
      self.h2h_static_hold_n = getattr(self, 'h2h_static_hold_n', 0) + 1
    if leaving or now_ - self.h2h_mid_t0 > mm_:
      self.h2h_leave_t0 = None
      held_ = now_ - self.h2h_mid_t0
      self.h2h_stopped, self.h2h_go_since, self.h2h_mid_t0 = False, None, None
      self.h2h_kick_ok_t = now_
      self.h2h_mid_release_n = getattr(self, 'h2h_mid_release_n', 0) + 1
      self.h2h_stand_gap0 = None
      self.get_logger().warning(f'[h2h] standing hold released after {held_:.1f} s'
                                f'{" (it moves away)" if leaving else ""}: the cap {float(self.policy_to_car_speed(vc)):.2f} m/s '
                                f'allows motion but stayed below the restart level {float(self.policy_to_car_speed(ga_)):.1f} m/s '
                                f'(obstacle {self.h2hGapStr()}) -> start kick allowed')

  def h2hFollowKick(self, vc):
    '''(12/16 20:20) the start kick past an H2H cap is allowed while the follow law tracks a MOVING leader, the cap is >= sm.follow_kick_min
    and the gap >= sm.follow_kick_gap (else a crawl cap from standstill holds 0 until the cap reaches the kick speed 2.0 m/s =
    the old restart at a 2.4 m gap); (20:45, P27) also for 1.5 s after a standing hold timed out (h2hMidHold) while the cap >= the STOP level'''
    h = self.h2h
    if vc is not None and float(vc) > 0.0 and time.monotonic() - getattr(self, 'fs_go_t', -1e9) < 0.3:
      return True                        # (12/17 h2h_quick_go) the target is measured driving away
    if vc is not None and time.monotonic() - getattr(self, 'h2h_kick_ok_t', -1e9) < 1.5 \
       and float(vc) >= float(self.get_parameter('h2h_stop_below').value or 0.0):
      kc_ = float(self.get_parameter('h2h_kick_clear').value or 0.0)
      if kc_ > 0 and getattr(self, 'kick_scan_msg', None) is not None:
        # (12/17 v17b, Codex r194 6.7) a TIMEOUT kick (standing hold released by time) only into a free corridor: no return in the
        # body-wide box kc_ m ahead of the bumper (a real object stays; a tracker ghost the scan does not show lets us go)
        if not self.raceFrontClear(self.kick_scan_msg.ranges, self.kick_scan_msg, length=kc_):
          self.h2h_kick_block_n = getattr(self, 'h2h_kick_block_n', 0) + 1
          return False
      return True
    if h is None or not getattr(h, 'follow_on', False) or vc is None:
      return False
    if float(self.get_parameter('h2h_stop_static_max').value or 0.0) > 0:     # (12/17) never a follow kick toward a stopped target
      cb_ = (h.res or {}).get('cap_by') or {}
      if cb_.get('kind') == 'static' or abs(float(cb_.get('vs', 9.0))) < float(self.get_parameter('h2h_stop_leave_vs').value or 0.0):
        return False
    c = h.sm.cfg
    return float(vc) >= float(c.get('follow_kick_min', 0.3)) and float(getattr(h, 'f_gap', 0.0)) >= float(c.get('follow_kick_gap', 1.3))

  def h2hFast(self):
    '''(12/16 19:30) urgent braking without the h2h_stop_decel ramp: level 2 (contact otherwise), or level 1 with the wheels at or
    above slew_low_v (below it the gentle braking stays unless contact is certain: VESC fault 4 came at 2-3.4 m/s)'''
    lv = getattr(self, 'h2h_urgent', 0)
    if lv >= 2:
      return True
    return lv >= 1 and self.odom_speed is not None and float(self.car_to_policy_speed(self.odom_speed)) >= float(self.slew_low_v)

  def h2hDecel(self):
    '''(12/16 19:30) fall rate of an H2H STOP [m/s^2] in the final cap enforcement: h2h_stop_decel, the speed slew (speed_slew_down,
    as before r174 E1) while urgent (h2hFast)'''
    if self.h2hFast():
      sd_ = float(self.slew_cfg[1]) if self.slew_cfg is not None and float(self.slew_cfg[1]) > 0 else 0.0
      return max(sd_, float(self.get_parameter('h2h_stop_decel').value)) if sd_ > 0 else 1e3
    return float(self.get_parameter('h2h_stop_decel').value)

  def h2hUrgency(self):
    '''(12/16 19:30) 0 / 1 / 2 (see h2h_urgent): from the obstacle that sets the cap (gap, speed) and the wheel speed'''
    h = self.h2h
    if not bool(self.get_parameter('h2h_urgent').value) or h is None or h.res is None or self.odom_speed is None:
      return 0
    o = h.res.get('cap_by')
    vw = float(self.odom_speed)
    if o is None or vw < 0.3:
      return 0
    from utils.h2h.state_machine import trailing_speed, ego_stop_dist
    c = h.sm.cfg
    a_r = float(self.get_parameter('h2h_stop_decel').value)
    cu = getattr(self, 'h2h_urg_cfg', None)
    if cu is None or cu[0] is not c:
      cr = dict(c, safe_a_ego=a_r, safe_a_low=None, stop_below=0.0, v_blind=0.0)
      cg = dict(c, safe_a_ego=a_r, safe_a_low=float(self.slew_low_down) if self.slew_low_down > 0 else None,
                safe_v_low=float(self.slew_low_v))
      cu = self.h2h_urg_cfg = (c, cr, cg)
    _, cr, cg = cu
    gap, vo = float(o['gap']), max(float(o['vs']), 0.0)
    if vw <= trailing_speed(gap, vo, True, cr) + 0.05:
      return 0
    try:                                 # (12/16 20:20) level 2 only for an obstacle straight ahead (lateral overlap with the car)
      ed_ = float((h.row or {}).get('ego_d', 0.0) or 0.0)
      ahead_ = abs(float(o['d']) - ed_) < 0.5 * float(o.get('size', 0.3)) + float(self.get_parameter('h2h_urgent_lat').value)
    except Exception:                    # noqa: BLE001
      ahead_ = True
    # level 2: stopping with the guards' braking (slew_low_down below slew_low_v, h2h_stop_decel above) after the reaction time ends
    # closer than h2h_urgent_contact (the opponent's own stop counted as in the RSS law)
    room = gap - float(self.get_parameter('h2h_urgent_contact').value) + vo * vo / (2.0 * float(c['safe_a_opp']))
    if vw * float(c['safe_t_react']) + ego_stop_dist(vw, cg) > room and ahead_:
      return 2
    return 1

  def h2hMarkers(self):
    '''RViz (topic h2h_markers, frame map): confirmed tracks (orange spheres) and the path driven now (green line)'''
    pub, Marker, MarkerArray, Point = self.h2h_mk
    h = self.h2h
    lf, res = h.lf, h.res
    if lf is None or res is None:
      return
    arr = MarkerArray()
    m = Marker()
    m.header.frame_id, m.ns, m.id, m.type, m.action = 'map', 'h2h_tracks', 0, Marker.SPHERE_LIST, Marker.ADD
    m.scale.x = m.scale.y = m.scale.z = 0.25
    m.color.a, m.color.r, m.color.g = 1.0, 1.0, 0.4
    for tr in h.trk.tracks:
      if tr.confirmed:
        x, y = lf.xy_at(tr.x[0], tr.x[2])
        m.points.append(Point(x=float(x), y=float(y), z=0.1))
    arr.markers.append(m)
    p = Marker()
    p.header.frame_id, p.ns, p.id, p.type, p.action = 'map', 'h2h_path', 0, Marker.LINE_STRIP, Marker.ADD
    p.scale.x = 0.05
    p.color.a, p.color.g = 1.0, 1.0
    s_e = h.row.get('ego_s', 0.0) if h.row else 0.0
    if res['path'] is not None:
      ss = s_e + np.arange(-1.0, 10.0, 0.25)
      xs, ys = lf.xy_at(ss, h.spl.offset(lf, res['path'], ss))
      p.points = [Point(x=float(a), y=float(b), z=0.05) for a, b in zip(xs, ys)]
    else:
      p.action = Marker.DELETE
    arr.markers.append(p)
    pub.publish(arr)

  def getObs(self, raw_scan: np.ndarray, speed=None, preview=None):
    '''
      Same processing as getObs in src/f1tenth/utils/env.py (without sim noise).
      speed: /odom linear.x [m/s], used only if the model has a speed input.
    '''
    # models trained with a speed-limit input are told the cap (agent.yaml speed_limit; <= 0 = none)
    speed = self.car_to_policy_speed(speed) if speed is not None else 0.0
    observation = make_observation(raw_scan, speed, self.obs_cfg, self.history,
                                   self.speed_limit if self.speed_limit > 0 else None, preview)
    return observation

def main(args=None):
    rclpy.init(args=args)
    p = AgentNode()
    rclpy.spin(p)

if __name__ == '__main__':
    main()
