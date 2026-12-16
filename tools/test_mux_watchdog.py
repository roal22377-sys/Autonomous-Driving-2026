#!/usr/bin/env python3
'''(12/17 Codex r191 #3) ROS 2 test: the REAL ackermann_mux (mux.yaml) + the REAL drive_watchdog node, fake agent / odom / pose.
   source /opt/ros/foxy/setup.bash; source <ws with the rebuilt ackermann_mux>/install/setup.bash
   ROS_DOMAIN_ID=87 python3 tools/test_mux_watchdog.py
A. handover tail: /drive 40 Hz, a 0.25 s gap -> watchdog trips, quick resume, hands back. Measured on the mux output: time from
   the watchdog's last message to the agent's first message passing again. With the handoff release (mux.yaml
   handoff_release_topic) ~ one /drive period; without it (old mux / release off) ~ the 0.2 s mux timeout.
B. double trip with the agent yaml the car passes: 0.75 s gap (normal resume: valid forward pose, |v| < 1), 3 s driving, 0.3 s gap.
   Race config -> no 'latched' state, the agent drives again; the bringup default agent.yaml -> latched (old behaviour).'''
import math
import os
import subprocess
import sys
import time

import numpy as np
import rclpy
from ackermann_msgs.msg import AckermannDriveStamped
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Odometry

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config')
MUX_YAML = os.path.join(CFG, 'mux.yaml')
WD = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/drive_watchdog.py')
RACE = os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h.yaml')
fails = []


def check(name, cond, info=''):
  print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
  if not cond:
    fails.append(name)


def start(mux_release=True, agent_cfg=RACE):
  pre = subprocess.run(['ros2', 'pkg', 'prefix', 'ackermann_mux'], capture_output=True, text=True).stdout.strip()
  margs = [os.path.join(pre, 'lib/ackermann_mux/ackermann_mux'), '--ros-args', '--params-file', MUX_YAML,
           '-r', 'ackermann_drive_out:=ackermann_cmd']
  logs = [open(f'/tmp/mux_wd_test_{os.getpid()}_{k}.log', 'w+') for k in ('mux', 'wd')]
  mux = subprocess.Popen(margs, stdout=logs[0], stderr=subprocess.STDOUT, text=True, start_new_session=True)
  # release off = an old mux binary: the watchdog's release goes to a topic nobody listens to
  wd = subprocess.Popen([sys.executable, WD, '--ros-args', '-p', f'agent_config:={agent_cfg}']
                        + ([] if mux_release else ['-p', 'release_topic:=watchdog_release_unheard']),
                        stdout=logs[1], stderr=subprocess.STDOUT, text=True, cwd=os.path.expanduser('~'), start_new_session=True)
  mux.log_, wd.log_ = logs
  time.sleep(2.0)
  return mux, wd


def stop(*ps):
  out = []
  for p in ps:
    try:
      os.killpg(p.pid, 2)
    except ProcessLookupError:
      pass
  for p in ps:
    try:
      p.wait(timeout=5)
    except subprocess.TimeoutExpired:
      os.killpg(p.pid, 9)
      p.wait()
    p.log_.seek(0)
    out.append(p.log_.read())
    p.log_.close()
    os.remove(p.log_.name)
  return out


def scenario(n, plan, pose, speed=2.0):
  '''plan: list of (seconds, drive_on); returns the mux output [(t, src, speed)]'''
  out = []
  n_sub = n.create_subscription(AckermannDriveStamped, 'ackermann_cmd',
                                lambda m: out.append((time.monotonic(), m.header.frame_id or 'W', m.drive.speed)), 10)
  p_drv = n.create_publisher(AckermannDriveStamped, 'drive', 1)
  p_odom = n.create_publisher(Odometry, 'odom', 1)
  p_loc = n.create_publisher(PoseStamped, 'loc_pose', 1)
  t_next = 0.0
  marks = []
  for secs, on in plan:
    t0 = time.monotonic()
    marks.append((t0, on))
    while time.monotonic() - t0 < secs:
      now = time.monotonic()
      if now >= t_next:
        if on:
          m = AckermannDriveStamped()
          m.header.frame_id = 'agent'
          m.drive.speed, m.drive.steering_angle = speed, 0.0
          p_drv.publish(m)
        o = Odometry()
        o.twist.twist.linear.x = 0.3
        p_odom.publish(o)
        q = PoseStamped()
        q.header.frame_id = 'map'
        q.pose.position.x, q.pose.position.y = pose[0], pose[1]
        q.pose.orientation.z, q.pose.orientation.w = math.sin(pose[2] / 2), math.cos(pose[2] / 2)
        p_loc.publish(q)
        t_next = now + 0.025
      rclpy.spin_once(n, timeout_sec=0.0005)
  n.destroy_subscription(n_sub)
  return out, marks


def tail(out):
  '''(time from the last watchdog message to the next agent message on the mux output, n watchdog messages)'''
  iw = [i for i, o in enumerate(out) if o[1] == 'W']
  if not iw:
    return None, 0
  tw = out[iw[-1]][0]
  nxt = next((o[0] for o in out[iw[-1] + 1:] if o[1] == 'agent'), None)
  return (None if nxt is None else nxt - tw), len(iw)


def main():
  rl = np.load(os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz'))['raceline']
  i = 40
  pose = (float(rl[i, 0]), float(rl[i, 1]), float(math.atan2(rl[i + 1, 1] - rl[i - 1, 1], rl[i + 1, 0] - rl[i - 1, 0])))
  rclpy.init()
  n = rclpy.create_node('mux_watchdog_test')
  print('A. handover tail (0.25 s /drive gap, quick resume)')
  res = {}
  for rel in (True, False):
    mux, wd = start(mux_release=rel)
    out, _ = scenario(n, [(1.5, True), (0.25, False), (1.5, True)], pose)
    mo, wo = stop(mux, wd)
    dt_, nw = tail(out)
    res[rel] = dt_
    print(f"    release {'ON ' if rel else 'OFF'}: {nw} watchdog msgs on the mux output, agent back after "
          f"{'-' if dt_ is None else f'{dt_ * 1000:.0f} ms'}; watchdog log: "
          f"{[ln.split('] ', 2)[-1] for ln in wo.splitlines() if '->' in ln or 'released' in ln][:6]}")
    check(f"release {'on' if rel else 'off'}: watchdog tripped", nw > 0)
  check('handoff release: agent passes <= 60 ms after the watchdog goes silent', res[True] is not None and res[True] <= 0.06,
        f'{res[True]}')
  check('without it (old mux): the ~0.2 s tail', res[False] is not None and res[False] >= 0.15, f'{res[False]}')

  print('B. double trip (0.75 s gap + normal resume, 3 s, 0.3 s gap) with the yaml the car passes')
  for cfg, want_latch in ((RACE, False), (os.path.join(CFG, 'agent.yaml'), True)):
    mux, wd = start(mux_release=True, agent_cfg=cfg)
    out, marks = scenario(n, [(1.5, True), (0.75, False), (3.0, True), (0.3, False), (2.0, True)], pose, speed=0.5)
    mo, wo = stop(mux, wd)
    latched = '-> latched' in wo
    t_end = marks[-1][0]
    agent_end = sum(1 for o in out if o[0] > t_end + 1.0 and o[1] == 'agent')
    mode = [ln.split('] ', 2)[-1] for ln in wo.splitlines() if 'race mode' in ln.lower()]
    print(f'    {os.path.basename(cfg)}: {mode[:1]}, latched {latched}, agent msgs passing in the last 1 s: {agent_end}')
    if want_latch:
      check('agent.yaml (old launch): latched after the second trip', latched)
    else:
      check('race yaml: no latch, the agent drives again after the second trip', not latched and agent_end > 20)
  n.destroy_node()
  rclpy.shutdown()
  print('FAIL: ' + ', '.join(fails) if fails else 'ALL PASS')
  return 1 if fails else 0


if __name__ == '__main__':
  sys.exit(main())
