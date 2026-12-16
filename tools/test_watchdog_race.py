#!/usr/bin/env python3
'''(12/17 Codex r191 #3) offline test of the stale-command watchdog with the REAL WatchdogLogic + the yaml the car passes.
   python3 tools/test_watchdog_race.py            (no ROS needed; run from anywhere)
1. read_agent_cfg() on the race configs -> race_mode True + race line found; on the bringup default agent.yaml -> False
2. tools/drive_session.sh passes the selected agent yaml to bringup (agent_config:=...), so the watchdog reads (1), not agent.yaml
3. the double-trip sequence (750 ms /drive gap, normal resume, a 2nd gap within 10 s): default config LATCHES (the old car
   behaviour = permanent stop after the start), race config trips again and resumes by itself
4. a quick resume after a short gap hands over and goes silent (release point) within a few ticks'''
import math
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack'))
import drive_watchdog as W            # noqa: E402

CFG = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config')
fails = []


def check(name, cond, info=''):
  print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
  if not cond:
    fails.append(name)


def run_double_trip(latch, line, pose):
  '''40 Hz /drive at 0.5 m/s, a 0.75 s gap (normal resume: loc valid + forward, |v| < 1), then a 0.3 s gap 3 s later'''
  L = W.WatchdogLogic(line, latch=latch)
  dt, t = 0.025, 0.0
  states = []

  def step(drive_on, n):
    nonlocal t
    for _ in range(n):
      t += dt
      if drive_on:
        L.on_drive(t, 0.5, 0.05)
      L.on_applied(t, *(L.out if L.state in ('tripped', 'latched', 'handover') else L.drive_cmd))
      L.on_odom(t, 0.3)
      L.on_loc(t, pose[0], pose[1], pose[2], True)
      L.tick(t, dt)
      states.append(L.state)
  step(True, 80)                      # 2 s driving
  step(False, 30)                     # 0.75 s silence -> trip (not quick: > QUICK_MAX_S)
  step(True, 80)                      # back: normal resume after RESUME_S
  first_resume = 'handover' in states[110:] and L.state == 'armed'
  step(True, 120)                     # 3 s driving (inside LATCH_S of the resume)
  step(False, 12)                     # 0.3 s silence -> second trip
  step(True, 200)                     # back for 5 s
  return L, first_resume, states


def main():
  os.chdir(os.path.expanduser('~'))   # the car runs from ~/ros2_ws: resolve the course via the yaml's parents, not the cwd
  race_yamls = sorted(f for f in os.listdir(CFG) if re.match(r'agent_preview_race675g_finL_vgm_h2h.*\.yaml$', f))
  print('1. read_agent_cfg')
  for f in race_yamls:
    race, path, notes = W.read_agent_cfg(os.path.join(CFG, f))
    check(f'{f}: race_mode true, race line found', race and path is not None, path or notes)
  race, path, notes = W.read_agent_cfg(os.path.join(CFG, 'agent.yaml'))
  check('agent.yaml (bringup default): race_mode false (why the old launch latched)', not race, notes)

  print('2. drive_session.sh passes the selected yaml to bringup')
  ds = open(os.path.join(REPO, 'tools/drive_session.sh')).read()
  line_ = next((ln for ln in ds.splitlines() if ln.startswith('mktab bringup')), '')
  check('bringup tab: agent_config:=.../config/$AGENT_YAML', re.search(r'agent_config:=\S*config/["\']*\$AGENT_YAML', line_) is not None,
        line_.strip()[:160])

  print('3. double trip (750 ms gap + normal resume, then a 300 ms gap within 10 s)')
  import numpy as np
  race, path, _ = W.read_agent_cfg(os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h.yaml'))
  rl = np.load(path)['raceline']
  line = rl[:, :2].astype(float).tolist()
  i = 40
  pose = (rl[i, 0], rl[i, 1], math.atan2(rl[i + 1, 1] - rl[i - 1, 1], rl[i + 1, 0] - rl[i - 1, 0]))
  Ld, r1d, _ = run_double_trip(True, line, pose)
  check('default (latch=True): first resume ok', r1d)
  check('default (latch=True): second trip LATCHES (old car launch = DNF)', Ld.state == 'latched', f'state {Ld.state}, trips {Ld.trips}')
  Lr, r1r, st = run_double_trip(not race, line, pose)
  check('race config: first resume ok', r1r)
  check('race config: second trip does NOT latch, resumes by itself', Lr.state == 'armed' and Lr.trips == 2 and 'latched' not in st,
        f'state {Lr.state}, trips {Lr.trips}')

  print('4. quick resume -> silent (release point) within a few ticks')
  L = W.WatchdogLogic(line, latch=False)
  t, dt, silent_at, trip_at = 0.0, 0.025, None, None
  for k in range(200):
    t += dt
    if not (80 <= k < 88):            # 0.2 s gap
      L.on_drive(t, 2.0, 0.0)
    L.on_applied(t, 2.0, 0.0)
    out = L.tick(t, dt)
    if out is not None and trip_at is None:
      trip_at = t
    if trip_at is not None and silent_at is None and L.state == 'armed':
      silent_at = t
  check('quick resume: tripped, handed over, silent again', trip_at is not None and silent_at is not None,
        f'trip {trip_at:.3f} s, silent {silent_at:.3f} s' if silent_at else '')
  print('FAIL: ' + ', '.join(fails) if fails else 'ALL PASS')
  return 1 if fails else 0


if __name__ == '__main__':
  sys.exit(main())
