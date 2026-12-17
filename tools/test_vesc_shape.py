#!/usr/bin/env python3
'''(12/17 Codex r191 #5 + car P38) open-loop replay / unit test of the REAL agent_node VESC brake shaper (vescShape, vescWheel,
vescReset taken from agent_node.py by AST, parameters = the node's declared defaults; no ROS / torch needed).
   ~/venv/f1tenth/bin/python tools/test_vesc_shape.py [--node path/to/agent_node.py] [--quiet]
A. Codex r191 fixed-wheel cases (zero requests every 25 ms, urgency 2): the output must reach 0 (no sustained propulsion)
B. continuity across the old 4.5 m/s cliff: first shaped output for a zero request at wheel 3.9 ... 5.1
C. stale wheel (odom stops / repeats): zero requests reach 0 within stale_t + a few messages
D. stale urgency during race HOLD: level 2 set 1 s ago counts as 0
E. ownership: teleop resets the brake state
F. P38 / P39 car cuts (logs/run_1217_0024/0027/0031/0139 vesc_*.csv): requests as logged -> old sent (logged) vs new sent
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
METHODS = ('vescShape', 'vescShapeV1', 'vescShapeV2', 'vescWheel', 'vescReset', 'vescFeedback', 'capRamp')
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
  for m in re.finditer(r"declare_parameter\('(vesc_shape[a-z0-9_]*|h2h_cap_ramp[a-z0-9_]*|h2h_urgent_contact)',\s*([^)#]+)\)", src):
    defaults[m.group(1)] = ast.literal_eval(m.group(2).strip())
  return ns, clock, defaults


class Log:
  def __getattr__(self, k):
    return lambda *a, **kw: None


def load_old():
  '''the v1 shaper (12/17 00:00 car build, commit baf0d4b7) for comparison; None if git is not available'''
  import subprocess
  try:
    src = subprocess.run(['git', '-C', REPO, 'show', 'baf0d4b7:src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py'],
                         capture_output=True, text=True, check=True).stdout
  except Exception:                         # noqa: BLE001
    return None
  import tempfile
  f = tempfile.NamedTemporaryFile('w', suffix='.py', delete=False)
  f.write(src)
  f.close()
  return load(f.name)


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
  D0 = dict(D)                              # the node defaults (vesc_shape_v2 false = v1)
  D['vesc_shape_v2'] = True                 # sections A-J test v2 (opt-in, run 62 / 65)
  print(f'shaper parameters ({os.path.relpath(a.node, REPO)}): ' + ', '.join(f'{k[11:]}={v}' for k, v in D.items() if k != 'vesc_shape_log'))

  print('A. fixed wheel (Codex r191), zero requests at 25 ms, urgency 2, wheel value constant (repeated reading)')
  for vw in (3.0, 4.49, 4.51):
    outs, tz = fixed_wheel(ns, clock, D, vw, 2)
    print(f'    wheel {vw:.2f}: first 8 {np.round(outs[:8], 2).tolist()}  -> 0 after {tz} s')
    check(f'wheel {vw}: reaches 0 within 0.6 s (no sustained propulsion)', tz is not None and tz <= 0.6, f'{tz}')

  print('B. taper OPTION (vesc_shape_vmax 5.0, vesc_shape_taper 0.5; default = the 4.5 cliff): first output for a zero request vs wheel')
  Dt = dict(D, vesc_shape_vmax=5.0, vesc_shape_taper=0.5)
  firsts = []
  for vw in np.arange(3.9, 5.11, 0.05):
    n = make(ns, clock, Dt)
    t = 0.0
    for k in range(8):
      t += 0.025
      step(n, t, vw, vw + 0.001 * k)
    t += 0.025
    firsts.append((round(float(vw), 2), round(float(step(n, t, 0.0, vw)), 3)))
  print('    ' + '  '.join(f'{v:.2f}:{o:.2f}' for v, o in firsts))
  jumps = [abs(firsts[i + 1][1] - firsts[i][1]) for i in range(len(firsts) - 1)]
  check('no jump > 0.5 m/s between wheel speeds 0.05 apart (was 3.5 at the 4.5 cliff)', max(jumps) <= 0.5, f'max jump {max(jumps):.2f}')
  check('4.45 vs 4.55: continuous', abs(dict(firsts)[4.45] - dict(firsts)[4.55]) <= 0.5, f'{dict(firsts)[4.45]} vs {dict(firsts)[4.55]}')
  nb = make(ns, clock, D)                  # shaping below 4.5 unchanged against the v1 shaper (only adds shaping 4.5-5.0)
  old_ns = load_old()
  if old_ns is not None:
    worse = []
    for vw, o in firsts:
      if vw < 4.5:
        n1 = make(old_ns[0], old_ns[1], old_ns[2])
        t = 0.0
        for k in range(8):
          t += 0.025
          step(n1, t, vw, vw + 0.001 * k)
        t += 0.025
        o1 = step(n1, t, 0.0, vw)
        if o < o1 - 1e-6:
          worse.append((vw, o, o1))
    check('below 4.5: first output never deeper than the v1 shaper (HEAD~ of 12/17 00:00)', not worse, f'{worse[:3]}')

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

  print('F. P38 car cuts: requests as logged (open loop) -> logged sent (v1 shaper) / v2 default / v2 + step_keep (Codex r192 C4)')
  # P38 (4 cuts) + P39 0139 (703): t46.83 = H2H STOP 'bounds' (urgency 2) at the hairpin exit in a solo run (urgent path, not
  # the shaper's ordinary limits); t67.89 = pushing the S1 wall at +30 A (drive command 4.9 at wheel 1.15: no brake request)
  cases = [('0024', 118.38), ('0024', 123.09), ('0027', 109.86), ('0031', 121.28), ('0139', 46.83), ('0139', 67.89)]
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
    nk = make(ns, clock, D, vesc_shape_step_keep=True)
    print(f'    -- {run} fault at bag t {tf:.2f}:  dt | wheel(odom) act(VESC) | I_motor | urg | req -> logged / v2 / v2+keep (stage)')
    for _, r in W.iterrows():
      oa = float(r.odom_age) if np.isfinite(r.odom_age) else 0.0
      cap_ = float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None
      new = step(n, float(r.mono), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_)
      kp = step(nk, float(r.mono), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_)
      k = S['header.stamp'] <= r.t
      act = S['state.speed'][k].iloc[-1] / 2975.0 if k.any() else np.nan
      cur = S['state.current_motor'][k].iloc[-1] if k.any() else np.nan
      if r.t > T0 - 0.45 and not a.quiet:
        print(f'       {r.t - T0:+.3f} | {r.wheel:4.2f} {act:4.2f} | {cur:+5.1f} | {int(r.urgent)} | {r.req:4.2f} -> {r.sent:4.2f} / {new:4.2f} / {kp:4.2f} {nk.vs_stage}')

  # 0024 t123.09: the vesc log ends 0.24 s before the cut; the last 0.25 s from /drive (sent = an upper bound of the request,
  # as Codex r192 C4 reconstructed it) with the shaper state carried from the log replay above
  print('F2. 0024 t123.09 last 0.25 s from drive.csv (sent used as the request): logged / v2 / v2+keep')
  d = os.path.join(REPO, 'logs/run_1217_0024_extracted')
  try:
    C = pd.read_csv(os.path.join(d, 'drive.csv'))
    O = pd.read_csv(os.path.join(d, 'odom.csv'))
    vcol = next(c for c in O.columns if c.endswith('twist.twist.linear.x'))
    to, vo = O.t.values, np.abs(O[vcol].values)
    n, nk = make(ns, clock, D), make(ns, clock, D, vesc_shape_step_keep=True)
    w = (C.t.values > 123.093 - 1.0) & (C.t.values < 123.093 + 0.03)
    keep_ = []
    for t, c in zip(C.t.values[w], C['drive.speed'].values[w]):
      i = np.searchsorted(to, t) - 1
      o1 = step(n, float(t), float(c), float(vo[i]), odom_age=float(t - to[i]))
      o2 = step(nk, float(t), float(c), float(vo[i]), odom_age=float(t - to[i]))
      if t > 123.093 - 0.1:
        keep_.append((t, c, o1, o2))
        print(f'       t {t:.3f} | wheel {vo[i]:.2f} | logged {c:.3f} / v2 {o1:.3f} / v2+keep {o2:.3f} ({nk.vs_stage})')
    check('0024 t123.09: step_keep keeps every fall <= 0.30 per message', all(
        keep_[j][3] >= keep_[j - 1][3] - 0.30 - 1e-6 for j in range(1, len(keep_))))
    # the car's shaper clock is the scan stamp: the logged 2.225 -> 1.775 fall (0.45 = rate_mid 9 x dt_max 0.05) means the
    # stamps were >= 50 ms apart there; same replay with the clock stepping 50 ms per message in the last 0.1 s
    n, nk = make(ns, clock, D), make(ns, clock, D, vesc_shape_step_keep=True)
    tc, last_t = None, None
    for t, c in zip(C.t.values[w], C['drive.speed'].values[w]):
      i = np.searchsorted(to, t) - 1
      tc = float(t) if (tc is None or t <= 123.093 - 0.1) else tc + 0.05
      o1 = step(n, tc, float(c), float(vo[i]), odom_age=0.0)
      o2 = step(nk, tc, float(c), float(vo[i]), odom_age=0.0)
      if t > 123.093 - 0.1:
        print(f'       (50 ms stamps) t {t:.3f} | logged {c:.3f} / v2 {o1:.3f} / v2+keep {o2:.3f} ({nk.vs_stage})')
  except Exception as e:                  # noqa: BLE001
    print(f'    F2 skipped: {e!r}')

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

  print('H. debounce (DEFAULT OFF; tested with vesc_shape_deb_t 0.5): stop / start (kick 2.0) / stop within 0.3 s, start again')
  check('debounce off by default', float(D['vesc_shape_deb_t']) == 0.0 and float(D['vesc_shape_coast_t']) == 0.0
        and not D['vesc_shape_step_keep'], 'deb_t / coast_t 0, step_keep False')
  Dd = dict(D, vesc_shape_deb_t=0.5)
  n = make(ns, clock, Dd)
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
  n = make(ns, clock, Dd)
  t = 0.0
  for k in range(30):
    t += 0.025
    step(n, t, 0.0, 0.0)
  t += 0.025
  check('a normal start (stop held long) is not delayed', step(n, t, 2.0, 0.0) == 2.0)

  print('I. all 12/17 car vesc logs (requests as logged, open loop): v2 default vs v2 + step_keep vs logged (v1)')
  tot = dict(n=0, ch_def=0, ch_keep=0, on_log=0, on_def=0, on_keep=0, low_n=0, ch_keep_low=0)
  for vf in sorted(glob.glob(os.path.join(REPO, 'logs/run_1217_*_extracted/vesc_*.csv'))):
    V = pd.read_csv(vf)
    n, nk = make(ns, clock, D), make(ns, clock, D, vesc_shape_step_keep=True)
    od, ok_, lg = [], [], []
    for _, r in V.iterrows():
      oa = float(r.odom_age) if np.isfinite(r.odom_age) else 0.0
      cap_ = float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None
      od.append(step(n, float(r.mono), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_))
      ok_.append(step(nk, float(r.mono), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_))
    od, ok_, w_ = np.array(od), np.array(ok_), V.wheel.values
    lg = V.sent.values

    def onsets(o):                           # low-speed brake onsets: the output goes below the wheels - 0.05 (from not below)
      b = (o < w_ - 0.05) & (w_ >= 0.15) & (w_ < 4.0)
      return int(np.sum(b[1:] & ~b[:-1]))
    low = (w_ >= 0.15) & (w_ < 4.0)
    tot['n'] += len(V)
    tot['low_n'] += int(low.sum())
    tot['ch_def'] += int(np.sum(np.abs(od - lg) > 1e-3))
    tot['ch_keep'] += int(np.sum(np.abs(ok_ - od) > 1e-3))
    tot['ch_keep_low'] += int(np.sum((np.abs(ok_ - od) > 1e-3) & low))
    tot['on_log'] += onsets(lg)
    tot['on_def'] += onsets(od)
    tot['on_keep'] += onsets(ok_)
    print(f'    {os.path.relpath(vf, REPO)}: {len(V)} msgs, step_keep changes {int(np.sum(np.abs(ok_ - od) > 1e-3))}, '
          f'low-speed brake onsets logged {onsets(lg)} / v2 {onsets(od)} / v2+keep {onsets(ok_)}')
  print(f"    total {tot['n']} msgs ({tot['low_n']} at wheel 0.15-4): v2 default differs from logged in {tot['ch_def']}; "
        f"step_keep changes {tot['ch_keep']} ({tot['ch_keep_low']} low-speed); brake onsets < 4 m/s: logged {tot['on_log']}, "
        f"v2 {tot['on_def']}, v2+keep {tot['on_keep']}")
  check('step_keep: no extra low-speed brake onsets (re-brakes) in the car logs', tot['on_keep'] <= tot['on_def'],
        f"{tot['on_keep']} vs {tot['on_def']}")

  print('J. 0358 lap 1 (t +6.2 s): a request rise 3.30 -> 3.59 while 0.96 m/s below the wheels is NOT a new onset (vesc_shape_reon_gap)')
  fj = os.path.join(REPO, 'logs/run_1217_0358_extracted')
  gj = sorted(glob.glob(fj + '/vesc_*.csv')) if os.path.isdir(fj) else []
  if not gj:
    print('    (log not here: skipped)')
  else:
    import pandas as pd
    V = pd.read_csv(gj[0]).iloc[:140].reset_index(drop=True)
    n = make(ns, clock, D)
    o = [step(n, float(r.t), float(r.req), float(r.wheel), odom_age=float(r.odom_age) if np.isfinite(r.odom_age) else 0.0,
              urg=int(r.urgent)) for r in V.itertuples()]
    hold = max(o[i] - float(V.req.values[i]) for i in range(123, 127))
    check('0358 lap 1: no hold above the request after the first onset window (rows 123-126)', hold <= 0.05, f'max {hold:+.2f} m/s, was +1.27')
    n = make(ns, clock, D)
    t0 = 0.0
    for k in range(16):                           # a brake (wheel readings change: fresh), past its onset window
      step(n, t0 + 0.025 * k, 2.0, 3.0 - 0.002 * k)
    step(n, t0 + 0.40, 2.95, 2.968)               # back up to the wheels: drive pulse
    out = step(n, t0 + 0.425, 1.0, 2.966)
    check('a real drive pulse (output back within 0.3 of the wheels) still re-arms the onset', out >= 2.966 - 0.7 - 1e-6 and n.vs_stage == 'on',
          f'{out:.2f} ({n.vs_stage})')

  print('K. OPT-IN: the node default (vesc_shape_v2 false, run 53) = the v1 shaper of the car build (baf0d4b7), message by message')
  old_ns = load_old()
  logs_k = sorted(glob.glob(os.path.join(REPO, 'logs/run_121[67]_*_extracted/vesc_*.csv')))
  if old_ns is None or not logs_k:
    print('    (git or car logs not here: skipped)')
  else:
    import pandas as pd
    n_tot, n_diff = 0, 0
    for f in logs_k:
      V = pd.read_csv(f)
      a_ = make(ns, clock, D0)
      b_ = make(old_ns[0], old_ns[1], old_ns[2])
      for r in V.itertuples():
        oa = float(r.odom_age) if np.isfinite(r.odom_age) else 0.0
        cap_ = float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None
        o_a = step(a_, float(r.t), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_)
        o_b = step(b_, float(r.t), float(r.req), float(r.wheel), odom_age=oa, urg=int(r.urgent), cap=cap_)
        n_tot += 1
        n_diff += int(o_a != o_b)
    print(f'    {len(logs_k)} car logs, {n_tot} messages: {n_diff} differ')
    check('default (v2 off) = the car-build v1 shaper on every message', n_diff == 0, f'{n_diff} of {n_tot}')
    a_ = make(ns, clock, D0)
    a_.prev_speed_cmd = 2.0
    a_.car_to_policy_speed = lambda v: v
    a_.vescFeedback(2.0, 0.5)
    check('default (v2 off): vescFeedback changes nothing', a_.prev_speed_cmd == 2.0, f'{a_.prev_speed_cmd}')

  print('L. P43 (0458): drive-drop limit (v2, vesc_shape_drive_drop) at the two fault-4 cuts; 0454 / 0130 / 0236 unchanged')
  fl = os.path.join(REPO, 'logs/run_1217_0458_extracted')
  gl = sorted(glob.glob(fl + '/vesc_*.csv')) if os.path.isdir(fl) else []
  if not gl:
    print('    (log not here: skipped)')
  else:
    import pandas as pd
    V = pd.read_csv(gl[0]).reset_index(drop=True)
    n = make(ns, clock, D)
    o = np.array([step(n, float(r.t), float(r.req), float(r.wheel), odom_age=float(r.odom_age) if np.isfinite(r.odom_age) else 0.0,
                       urg=int(r.urgent), cap=float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None) for r in V.itertuples()])
    t0 = float(V.t.values[0])
    for tf in (119.85, 167.57):                       # fault-4 times (vesc log time from its first row)
      m = (V.t.values - t0 > tf - 0.5) & (V.t.values - t0 < tf + 0.02)
      i_ = np.where(m)[0]
      dr = max(o[i - 1] - o[i] for i in i_ if o[i - 1] > float(V.wheel.values[i]) + 0.3) if len(i_) else 0.0
      lg = max(float(V.sent.values[i - 1] - V.sent.values[i]) for i in i_)
      print(f'    fault t {tf}: largest one-message drop while driving: car {lg:.2f} -> v2 {dr:.2f} m/s')
      check(f'0458 t {tf}: no drop > 0.7 m/s per message while driving', dr <= 0.7 + 1e-6, f'{dr:.2f}')
    for run_ in ('0454', '0130', '0236'):
      gg = sorted(glob.glob(os.path.join(REPO, f'logs/run_1217_{run_}_extracted/vesc_*.csv')))
      if not gg:
        continue
      V = pd.read_csv(gg[0])
      n0, n1 = make(ns, clock, D, vesc_shape_drive_drop=0.0), make(ns, clock, D)
      ch = 0
      for r in V.itertuples():
        kw = dict(odom_age=float(r.odom_age) if np.isfinite(r.odom_age) else 0.0, urg=int(r.urgent),
                  cap=float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None)
        ch += int(abs(step(n0, float(r.t), float(r.req), float(r.wheel), **kw) - step(n1, float(r.t), float(r.req), float(r.wheel), **kw)) > 1e-3)
      check(f'{run_}: drive-drop limit changes no command', ch == 0, f'{ch} of {len(V)}')
  print('M. P44 (0537): H2H cap ramp (h2h_cap_ramp, v2): no cap step, no 0 above 1.5 m/s, kick end ramped; off = unchanged')
  import types as ty_

  def mk_cr(on):
    n_ = make(ns, clock, D, h2h_cap_ramp=on)
    n_.h2h = ty_.SimpleNamespace(res={}, sm=ty_.SimpleNamespace(cfg={'safe_a_opp': 4.5}))
    n_.kick_cfg = {'speed': 2.0, 'below': 0.5}
    return n_

  def run_cr(n_, seq):
    o_ = []
    for (t_, req_, w_, cap_, gap_) in seq:
      n_.h2h.res = {'cap_by': {'gap': gap_, 'vs': 0.0}} if cap_ is not None else {}
      if cap_ is not None and req_ <= cap_ + 1e-6:
        n_.h2h_bind_mono = t_
      o_.append(step(n_, t_, req_, w_, urg=2 if cap_ is not None else 0, cap=cap_))
    return np.array(o_)
  # (a) 0537 t 93.36: driving 7.96 at 5.2 m/s, the box seen 5 m ahead -> cap 4.15
  seq = [(0.025 * k, 7.96, 5.2, None, None) for k in range(10)] + [(0.25 + 0.025 * k, 4.15, 5.2, 4.15, 5.0 - 0.13 * k) for k in range(12)]
  o1, o0 = run_cr(mk_cr(True), seq), run_cr(mk_cr(False), seq)
  dr1 = float(np.max(o1[:-1] - o1[1:]))
  check('cap step 7.96 -> 4.15 at 5.2 m/s: off = one-message step (as the car build)', float(np.max(o0[:-1] - o0[1:])) > 3.0, f'{np.max(o0[:-1] - o0[1:]):.2f}')
  check('cap ramp: no one-message fall > 1.0 m/s, <= 0.7 while not below the wheels - 0.2', dr1 <= 1.0 + 1e-6
        and all(o1[i] - o1[i + 1] <= 0.7 + 1e-6 for i in range(len(o1) - 1) if o1[i] > 5.2 - 0.2), f'max {dr1:.2f}')
  check('cap ramp: reaches the cap within 0.25 s', bool(np.any(o1[10:] <= 4.15 + 1e-6)) and int(np.argmax(o1[10:] <= 4.15 + 1e-6)) <= 10, f'{o1[10:].round(2)}')
  # (b) STOP (cap 0) at 4 m/s, the wheels slowing at 3 m/s^2: never < 1.0 while the wheels turn above 1.5, then to 0 without a step
  seq = [(0.025 * k, 4.0, 4.0, None, None) for k in range(8)] + [(0.2 + 0.025 * k, 0.0, max(4.0 - 3.0 * 0.025 * k, 0.0), 0.0, 3.0) for k in range(70)]
  o1 = run_cr(mk_cr(True), seq)
  w_ = np.array([q[2] for q in seq])
  check('cap STOP at 4 m/s: no set point < 1.0 m/s while the wheels > 1.5 m/s', bool(np.all(o1[w_ > 1.5] >= 1.0 - 1e-6)), f'{o1[w_ > 1.5].min():.2f}')
  check('cap STOP: ends at 0', o1[-1] <= 1e-6, f'{o1[-1]:.2f}')
  check('cap STOP: below 3 m/s no fall > 0.3 m/s per message', all(o1[i] - o1[i + 1] <= 0.3 + 1e-6 for i in range(len(o1) - 1) if w_[i + 1] < 3.0),
        f'{max(o1[i] - o1[i + 1] for i in range(len(o1) - 1) if w_[i + 1] < 3.0):.2f}')
  # (c) the kick end after a cap STOP (0537 t 52.4): kick 2.0, the command falls to 1.2 at 0.9 m/s
  seq = ([(0.025 * k, 0.0, 0.0, 0.0, 2.8) for k in range(8)] + [(0.2 + 0.025 * k, 2.0, 0.0, 2.4, 2.8) for k in range(6)]
         + [(0.35 + 0.025 * k, 1.2, 0.9, 2.2, 2.8) for k in range(8)])
  o1, o0 = run_cr(mk_cr(True), seq), run_cr(mk_cr(False), seq)
  check('kick end after a cap STOP: off = 0.7 drop (drive_drop)', float(np.max(o0[:-1] - o0[1:])) >= 0.69, f'{np.max(o0[:-1] - o0[1:]):.2f}')
  check('kick end after a cap STOP: on <= 3 m/s^2 (<= 0.1 per message)', float(np.max(o1[:-1] - o1[1:])) <= 0.1, f'{np.max(o1[:-1] - o1[1:]):.2f}')
  check('the kick itself stays (2.0 from standstill)', float(np.max(o1[8:14])) >= 2.0 - 1e-6, f'{o1[8:14].round(2)}')
  # (d) solo logs: policy commands unchanged (no cap) with the ramp on
  for run_ in ('0130', '0454', '0352'):
    gg = sorted(glob.glob(os.path.join(REPO, f'logs/run_1217_{run_}_extracted/vesc_*.csv')))
    if not gg:
      continue
    import pandas as pd
    V = pd.read_csv(gg[0])
    n0, n1 = mk_cr(False), mk_cr(True)
    ch = 0
    for r in V.itertuples():
      kw = dict(odom_age=float(r.odom_age) if np.isfinite(r.odom_age) else 0.0, urg=int(r.urgent),
                cap=float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None)
      ch += int(abs(step(n0, float(r.t), float(r.req), float(r.wheel), **kw) - step(n1, float(r.t), float(r.req), float(r.wheel), **kw)) > 1e-3)
    check(f'{run_} (solo): cap ramp changes no command', ch == 0, f'{ch} of {len(V)}')
  print('M. (12/17 P48) low-speed brake gap (vesc_shape_low_gap 2.0,0.5): node stops only, urgent 2 exempt, policy braking untouched')
  import types as ty2_
  def mk_lg(on, **kw):
    n_ = make(ns, clock, dict(D, vesc_shape=True, h2h_cap_ramp=True), vesc_shape_low_gap='2.0,0.5' if on else '', **kw)
    n_.h2h = ty2_.SimpleNamespace(res={}, sm=ty2_.SimpleNamespace(cfg={'safe_a_opp': 4.5}))
    n_.kick_cfg = {'speed': 2.0, 'below': 0.5}
    n_.race = ty2_.SimpleNamespace(state='drive')
    n_.zero_why = []
    return n_
  def ramp(n_, hold, urg=0, t0=0.0):
    # 0853 HOLD 2: the command ramps 2.0 -> 0 at 2 m/s^2 while the wheel falls 1.9 -> 0.9 (logged pattern, open loop)
    o_, gap_ = [], []
    for k in range(30):
      t_ = t0 + 0.03 * k
      w_ = 1.9 - 1.0 * k / 29
      n_.race.state = 'hold' if hold else 'drive'
      o_.append(step(n_, t_, max(2.0 - 2.0 * 0.03 * k - 0.8, 0.0), w_, urg=urg))
      gap_.append(w_ - o_[-1])
    return np.array(o_), np.array(gap_)
  o_off, g_off = ramp(mk_lg(False), True)
  o_on, g_on = ramp(mk_lg(True), True)
  check('race HOLD below 2 m/s: gap <= 0.5 with the guard', float(g_on.max()) <= 0.5 + 1e-6, f'max gap {g_on.max():.2f} (off {g_off.max():.2f})')
  check('race HOLD: still a brake (set point below the wheels)', float(g_on.min()) > 0.0, f'min gap {g_on.min():.2f}')
  o_pol, g_pol = ramp(mk_lg(True), False)
  o_pol0, _ = ramp(mk_lg(False), False)
  check("the policy's own braking (no node stop): unchanged", float(np.max(np.abs(o_pol - o_pol0))) < 1e-6, f'{np.max(np.abs(o_pol - o_pol0)):.3f}')
  o_u, g_u = ramp(mk_lg(True), True, urg=2)
  o_u0, _ = ramp(mk_lg(False), True, urg=2)
  check('urgent 2: unchanged (instant)', float(np.max(np.abs(o_u - o_u0))) < 1e-6, f'{np.max(np.abs(o_u - o_u0)):.3f}')
  nz = mk_lg(True)
  nz.zero_why = ['start gate']
  o_z, g_z = ramp(nz, False)
  check('a zeroing stage (zero_why): guarded', float(g_z.max()) <= 0.5 + 1e-6, f'max gap {g_z.max():.2f}')
  # logs: the solo runs unchanged with the guard on (no node stop); 0853 replay with its HOLD windows and H2H binds
  import pandas as pd, re as re2_
  for run_ in ('0454', '0610', '0716', '0853'):
    gg = sorted(glob.glob(os.path.join(REPO, f'logs/run_1217_{run_}_extracted/vesc_*.csv')))
    lg_ = os.path.join(REPO, f'logs/run_1217_{run_}_extracted/agent_node.log')
    if not gg or not os.path.exists(lg_):
      continue
    holds, h0 = [], None
    for ln in open(lg_):
      m_ = re2_.match(r'\[\w+\] \[(\d+\.\d+)\].*\[race\] (HOLD|RESTART) ', ln)
      if m_:
        if m_.group(2) == 'HOLD':
          h0 = float(m_.group(1))
        elif h0 is not None:
          holds.append((h0, float(m_.group(1))))
          h0 = None
    V = pd.read_csv(gg[0])
    n0, n1 = mk_lg(False), mk_lg(True)
    ch, big0, big1, nb = 0, 0, 0, 0
    for r in V.itertuples():
      t_ = float(r.t)
      cap_ = float(r.h2h_cap) if np.isfinite(r.h2h_cap) else None
      for n_ in (n0, n1):
        n_.race.state = 'hold' if any(a_ <= t_ <= b_ for a_, b_ in holds) else 'drive'
        n_.h2h.res = {}
        if cap_ is not None and float(r.req) <= cap_ + 1e-3:
          n_.h2h_bind_mono = t_
      kw = dict(odom_age=float(r.odom_age) if np.isfinite(r.odom_age) else 0.0, urg=int(r.urgent), cap=cap_)
      a0, a1 = step(n0, t_, float(r.req), float(r.wheel), **kw), step(n1, t_, float(r.req), float(r.wheel), **kw)
      ch += int(abs(a0 - a1) > 1e-3)
      w_ = float(r.wheel)
      if 0.3 < w_ < 2.0 and int(r.urgent) < 2 and n1.vs_stage.find('cap_emerg') < 0 and (n1.race.state == 'hold' or (cap_ is not None and float(r.req) <= cap_ + 1e-3)):
        nb += 1
        big0 += int(w_ - a0 > 0.5 + 1e-3)
        big1 += int(w_ - a1 > 0.5 + 1e-3)
        if w_ - a1 > 0.5 + 1e-3 and os.environ.get('LG_DEBUG'):
          print(f'    {t_:.3f} wheel {w_:.2f} req {float(r.req):.2f} out {a1:.2f} stage {n1.vs_stage} odom_age {r.odom_age} cap {cap_}')
    if run_ == '0853':
      check('0853 replay: node-stop rows below 2 m/s with gap > 0.5: guard on 0', big1 == 0, f'{big1} (off {big0}) of {nb} node-stop rows; {ch} commands changed')
    else:
      check(f'{run_} (solo): guard changes no command', ch == 0, f'{ch} of {len(V)}')
  print('FAIL: ' + ', '.join(fails) if fails else 'ALL PASS')
  return 1 if fails else 0


if __name__ == '__main__':
  sys.exit(main())
