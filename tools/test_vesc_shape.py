#!/usr/bin/env python3
'''(12/17 Codex r191 #5 + car P38) open-loop replay / unit test of the REAL agent_node VESC brake shaper (vescShape, vescWheel,
vescReset taken from agent_node.py by AST, parameters = the node's declared defaults; no ROS / torch needed).
   ~/venv/f1tenth/bin/python tools/test_vesc_shape.py [--node path/to/agent_node.py] [--quiet]
A. Codex r191 fixed-wheel cases (zero requests every 25 ms, urgency 2): the output must reach 0 (no sustained propulsion)
B. continuity across the old 4.5 m/s cliff: first shaped output for a zero request at wheel 3.9 ... 5.1
C. stale wheel (odom stops / repeats): zero requests reach 0 within stale_t + a few messages
D. stale urgency during race HOLD: level 2 set 1 s ago counts as 0
E. ownership: teleop resets the brake state
F. P38 car cuts (logs/run_1217_0024/0027/0031 vesc_*.csv): requests as logged -> old sent (logged) vs new sent
G. pre-shaper fault sequences 2204 (5 cuts) / 2347: car command (drive.csv) vs new shaper: depth below the wheel in the first 0.2 s
H. debounce: stop / start / stop within 0.5 s at standstill -> the second start waits'''
import argparse
import ast
import glob
import os
import re
import sys
import types

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')
METHODS = ('vescShape', 'vescWheel', 'vescReset', 'vescFeedback')
fails = []


def check(name, cond, info=''):
  print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
  if not cond:
    fails.append(name)


class Clock:
  def __init__(self):
    self.t = 0.0

  def monotonic(self):
    return self.t


def load(path):
  src = open(path).read()
  tree = ast.parse(src)
  cls = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and any(
      isinstance(f, ast.FunctionDef) and f.name == 'vescShape' for f in n.body))
  clock = Clock()
  ns = {'time': clock, 'np': np}
  body = ''
  for f in cls.body:
    if isinstance(f, ast.FunctionDef) and f.name in METHODS:
      seg = ast.get_source_segment(src, f)
      body += '\n'.join(ln[2:] if ln.startswith('  ') else ln for ln in seg.splitlines()) + '\n\n'
  exec(compile(body, path, 'exec'), ns)
  defaults = {}
  for m in re.finditer(r"declare_parameter\('(vesc_shape[a-z_]*)',\s*([^)#]+)\)", src):
    defaults[m.group(1)] = ast.literal_eval(m.group(2).strip())
  return ns, clock, defaults


class Log:
  def __getattr__(self, k):
    return lambda *a, **kw: None


def make(ns, clock, defaults, **over):
  P = dict(defaults, **over)

  class Node:
    pass
  for k in METHODS:
    if k in ns:
      setattr(Node, k, ns[k])
  n = Node()
  n.get_parameter = lambda k: types.SimpleNamespace(value=P[k])
  n.get_logger = lambda: Log()
  n.teleop = False
  n.teleopActive = lambda: n.teleop
  n.odom_speed, n.odom_time = None, None
  n.h2h_urgent, n.h2h_urgent_t = 0, None
  n.prev_speed_cmd = None
  n.car_to_policy_speed = lambda v: v
  n.clock = clock
  return n


def step(n, t, req, wheel, odom_age=0.0, urg=0, urg_fresh=True, cap=None):
  n.clock.t = t
  n.odom_speed = wheel
  n.odom_time = t - odom_age
  n.h2h_urgent = urg
  n.h2h_vc = cap
  n.h2h_urgent_t = t if urg_fresh else t - 1.0
  return n.vescShape(req, t)


def fixed_wheel(ns, clock, D, vw, urg, n_msg=40, stale_odom=False):
  n = make(ns, clock, D)
  outs = []
  t = 0.0
  for k in range(8):                       # settle: driving at the wheel speed
    t += 0.025
    step(n, t, vw, vw + (0.001 * k), urg=0)
  t0 = t
  for k in range(n_msg):
    t += 0.025
    outs.append(step(n, t, 0.0, vw, odom_age=(t - t0) if stale_odom else 0.0, urg=urg))
  t_zero = next((0.025 * (i + 1) for i, o in enumerate(outs) if o <= 1e-6), None)
  return outs, t_zero


def main():
  ap = argparse.ArgumentParser()
  ap.add_argument('--node', default=NODE)
  ap.add_argument('--quiet', action='store_true')
  a = ap.parse_args()
  ns, clock, D = load(a.node)
  print(f'shaper parameters ({os.path.relpath(a.node, REPO)}): ' + ', '.join(f'{k[11:]}={v}' for k, v in D.items() if k != 'vesc_shape_log'))

  print('A. fixed wheel (Codex r191), zero requests at 25 ms, urgency 2, wheel value constant (repeated reading)')
  for vw in (3.0, 4.49, 4.51):
    outs, tz = fixed_wheel(ns, clock, D, vw, 2)
    print(f'    wheel {vw:.2f}: first 8 {np.round(outs[:8], 2).tolist()}  -> 0 after {tz} s')
    check(f'wheel {vw}: reaches 0 within 0.6 s (no sustained propulsion)', tz is not None and tz <= 0.6, f'{tz}')

  print('B. continuity across the old 4.5 cliff: first output for a zero request (no urgency) vs wheel')
  firsts = []
  for vw in np.arange(3.9, 5.11, 0.05):
    n = make(ns, clock, D)
    t = 0.0
    for k in range(8):
      t += 0.025
      step(n, t, vw, vw + 0.001 * k)
    t += 0.025
    firsts.append((round(float(vw), 2), round(float(step(n, t, 0.0, vw)), 3)))
  print('    ' + '  '.join(f'{v:.2f}:{o:.2f}' for v, o in firsts))
  jumps = [abs(firsts[i + 1][1] - firsts[i][1]) for i in range(len(firsts) - 1)]
  check('no jump > 0.4 m/s between wheel speeds 0.05 apart', max(jumps) <= 0.4, f'max jump {max(jumps):.2f}')
  o449 = dict(firsts).get(4.5) or 0
  check('4.45 vs 4.55: continuous', abs(dict(firsts)[4.45] - dict(firsts)[4.55]) <= 0.4, f'{dict(firsts)[4.45]} vs {dict(firsts)[4.55]}')

  print('C. stale odom (no new message after the zero request starts), wheel 3.0 / 4.0')
  for vw in (3.0, 4.0):
    outs, tz = fixed_wheel(ns, clock, D, vw, 0, n_msg=60, stale_odom=True)
    print(f'    wheel {vw:.1f}: first 10 {np.round(outs[:10], 2).tolist()} -> 0 after {tz} s')
    check(f'stale wheel {vw}: reaches 0 within 0.6 s', tz is not None and tz <= 0.6, f'{tz}')

  print('D. race HOLD with a stale urgency level 2 (set 1 s ago): normal limits, not the urgent ones')
  n = make(ns, clock, D)
  t = 0.0
  for k in range(8):
    t += 0.025
    step(n, t, 2.5, 2.5 + 0.001 * k)
  t += 0.025
  o_stale = step(n, t, 0.0, 2.5, urg=2, urg_fresh=False)
  n2 = make(ns, clock, D)
  t = 0.0
  for k in range(8):
    t += 0.025
    step(n2, t, 2.5, 2.5 + 0.001 * k)
  t += 0.025
  o_fresh = step(n2, t, 0.0, 2.5, urg=2, urg_fresh=True)
  print(f'    first output: stale urgency {o_stale:.2f} ({n.vs_stage}), fresh urgency {o_fresh:.2f} ({n2.vs_stage})')
  check('stale urgency not used', n.vs_stage != 'urgent' and n2.vs_stage == 'urgent')

  print('E. ownership: teleop -> brake state reset; first agent message after the hold')
  n = make(ns, clock, D)
  t = 0.0
  for k in range(8):
    t += 0.025
    step(n, t, 2.0, 2.0 + 0.001 * k)
  for k in range(4):
    t += 0.025
    step(n, t, 0.0, 2.0 - 0.1 * k)        # braking
  n.teleop = True
  for k in range(20):
    t += 0.025
    step(n, t, 1.5, 1.5)                  # agent commands while the keyboard holds the car
  check('teleop: state reset', getattr(n, 'vs_prev', 1) is None and getattr(n, 'vs_reset_why', '') == 'teleop',
        f"why {getattr(n, 'vs_reset_why', None)}")
  n.teleop = False
  t += 0.025
  o = step(n, t, 0.0, 1.5)
  print(f'    first message after the keyboard: request 0 at wheel 1.5 -> {o:.2f} ({n.vs_stage})')
  check('after teleop: onset limits apply from the wheel speed (not from the agent\'s unsent command)', 0.0 < o <= 1.6)

  print('F. P38 car cuts: requests as logged (open loop) -> old sent vs NEW sent')
  cases = [('0024', 118.38), ('0024', 123.09), ('0027', 109.86), ('0031', 121.28)]
  import pandas as pd
  for run, tf in cases:
    d = os.path.join(REPO, f'logs/run_1217_{run}_extracted')
    vf = glob.glob(os.path.join(d, 'vesc_*.csv'))
    if not vf:
      print(f'    {run}: no vesc log')
      continue
    V = pd.read_csv(vf[0])
    S = pd.read_csv(os.path.join(d, 'sensors_core.csv'), usecols=['t', 'header.stamp', 'state.current_motor', 'state.speed'])
    off = S['header.stamp'].iloc[0] - S['t'].iloc[0]
    T0 = tf + off
    W = V[(V.t > T0 - 3.0) & (V.t < T0 + 0.3)]
    n = make(ns, clock, D)
    print(f'    -- {run} fault at bag t {tf:.2f}:  dt | wheel(odom) act(VESC) | I_motor | urg | req -> old sent / NEW (stage)')
    for _, r in W.iterrows():
      oa = float(r.odom_age) if np.isfinite(r.odom_age) else 0.0
      cap_ = float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None
      new = step(n, float(r.mono), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_)
      k = S['header.stamp'] <= r.t
      act = S['state.speed'][k].iloc[-1] / 2975.0 if k.any() else np.nan
      cur = S['state.current_motor'][k].iloc[-1] if k.any() else np.nan
      if r.t > T0 - 0.45 and not a.quiet:
        print(f'       {r.t - T0:+.3f} | {r.wheel:4.2f} {act:4.2f} | {cur:+5.1f} | {int(r.urgent)} | {r.req:4.2f} -> {r.sent:4.2f} / {new:4.2f} {n.vs_stage}')

  print('G. pre-shaper fault sequences (2204 x5, 2347): car command vs NEW shaper, deepest below the wheel in 0.2 s after onset')
  for run, faults in (('1216_2204', (56.07, 105.62, 119.26, 124.13, 142.81)), ('1216_2347', None)):
    d = os.path.join(REPO, f'logs/run_{run}_extracted')
    try:
      C = pd.read_csv(os.path.join(d, 'drive.csv'))
      O = pd.read_csv(os.path.join(d, 'odom.csv'))
      S = pd.read_csv(os.path.join(d, 'sensors_core.csv'), usecols=['t', 'state.fault_code'])
    except Exception as e:                # noqa: BLE001
      print(f'    {run}: {e!r}')
      continue
    vcol = next(c for c in O.columns if c.endswith('twist.twist.linear.x'))
    fc = S['state.fault_code'].values
    ft = S.t.values[(fc == 4) & np.r_[True, fc[:-1] != 4]]
    if faults is None:
      faults = tuple(np.round(ft, 2))
    to, vo = O.t.values, np.abs(O[vcol].values)
    n = make(ns, clock, D)
    new = []
    for t, c in zip(C.t.values, C['drive.speed'].values):
      i = np.searchsorted(to, t) - 1
      if i < 0:
        new.append(c)
        continue
      new.append(step(n, float(t), float(c), float(vo[i]), odom_age=float(t - to[i])))
    new = np.array(new)
    for tf in faults:
      w = (C.t.values > tf - 0.35) & (C.t.values < tf + 0.05)
      if not w.any():
        continue
      vw_ = np.interp(C.t.values[w], to, vo)
      old_d = float(np.max(vw_ - C['drive.speed'].values[w]))
      new_d = float(np.max(vw_ - new[w]))
      print(f'    {run} fault {tf:7.2f}: wheel {vw_.min():.2f}-{vw_.max():.2f}, deepest below the wheel: car {old_d:+.2f} -> new {new_d:+.2f}')

  print('H. debounce: standstill, stop / start (kick 2.0) / stop within 0.3 s, then a start request again')
  n = make(ns, clock, D)
  t, seq = 0.0, []
  for k in range(10):
    t += 0.025
    seq.append(('stop', step(n, t, 0.0, 0.0)))
  for k in range(4):
    t += 0.025
    seq.append(('start', step(n, t, 2.0, 0.0)))
  for k in range(4):
    t += 0.025
    seq.append(('stop', step(n, t, 0.0, 0.0)))
  t_stop = t
  first_go = None
  for k in range(40):
    t += 0.025
    o = step(n, t, 2.0, 0.0)
    if o > 0.05 and first_go is None:
      first_go = t - t_stop
  print(f'    second start released {first_go} s after the last stop request')
  check('second start waits ~0.5 s after the stop', first_go is not None and 0.45 <= first_go <= 0.6, f'{first_go}')
  n = make(ns, clock, D)
  t = 0.0
  for k in range(30):
    t += 0.025
    step(n, t, 0.0, 0.0)
  t += 0.025
  check('a normal start (stop held long) is not delayed', step(n, t, 2.0, 0.0) == 2.0)
  print('FAIL: ' + ', '.join(fails) if fails else 'ALL PASS')
  return 1 if fails else 0


if __name__ == '__main__':
  sys.exit(main())
