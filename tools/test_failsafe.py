#!/usr/bin/env python3
'''(12/17 Codex r191 section 5) exception paths of the REAL agent_node code (methods taken from agent_node.py by AST; no ROS):
each one must fail safe (speed 0, no crash, no blind driving) and recover on the next good input.
   ~/venv/f1tenth/bin/python tools/test_failsafe.py
1. scanCallback: a scan with < 1080 beams -> speed 0 published, the policy (scanCallbackImpl) is not called
2. scanCallback: scanCallbackImpl raises (e.g. the TorchScript 'RMA action not finite' ValueError) -> speed 0, no exception;
   3 failures in a row reset the policy histories; the next good scan drives again
3. race_mode.scan_moved: 1081 vs 1080 beams -> a number (was a broadcast ValueError in race HOLD)
4. locWorker: the PF step raises with no result yet -> an INVALID result is stored (the node runs its lost handling)
   instead of None forever; with an older result present it is left to age out
5. start gate: a failing clearance check needs fresh raw-scan clearance (the gate's pose-free fallback) before propulsion
6. odomCallback: a NaN speed is dropped (odom_speed keeps the last finite value)
7. VESC shaper wrapper: vescShape raising -> the command is min(request, last sent), never raised'''
import ast
import os
import sys
import threading
import time
import types

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')
sys.path.insert(0, os.path.join(REPO, 'src/f1tenth'))
fails = []


def check(name, cond, info=''):
  print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
  if not cond:
    fails.append(name)


SRC = open(NODE).read()
TREE = ast.parse(SRC)
CLS = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == 'AgentNode')


def methods(*names, extra_ns=None):
  ns = {'np': np, 'time': time, 'threading': threading}
  ns.update(extra_ns or {})
  body = ''
  for f in CLS.body:
    if isinstance(f, ast.FunctionDef) and f.name in names:
      seg = ast.get_source_segment(SRC, f)
      body += '\n'.join(ln[2:] if ln.startswith('  ') else ln for ln in seg.splitlines()) + '\n\n'
  exec(compile(body, NODE, 'exec'), ns)
  missing = [k for k in names if k not in ns]
  assert not missing, missing
  return ns


class Log:
  def __init__(self):
    self.lines = []

  def _add(self, *a, **kw):
    self.lines.append(' '.join(str(x) for x in a))
  error = warning = warn = info = _add


class Msg:
  def __init__(self, **kw):
    self.__dict__.update(kw)


class Drive:
  def __init__(self):
    self.drive = Msg(speed=None, steering_angle=None)
    self.header = Msg(stamp=None)


class Pub:
  def __init__(self):
    self.msgs = []

  def publish(self, m):
    self.msgs.append((float(m.drive.speed), float(m.drive.steering_angle)))


class Clock:
  def now(self):
    return Msg(to_msg=lambda: 0)


def scan(n, ok=True):
  return Msg(ranges=[2.0] * n, angle_min=-2.35 if ok else float('nan'), angle_increment=0.00436,
             header=Msg(stamp=Msg(sec=0, nanosec=0)))


# ---------------------------------------------------------------------------------------------------------------- 1 / 2
print('1/2. scan callback fail-safe')
ns = methods('scanCallback', 'scanFailSafe', extra_ns={'AckermannDriveStamped': Drive, 'LaserScan': object})


class N:
  scanCallback = ns['scanCallback']
  scanFailSafe = ns['scanFailSafe']


n = N()
n.log = Log()
n.get_logger = lambda: n.log
n.get_clock = lambda: Clock()
n.drive_pub = Pub()
n.odom_speed, n.vs_last_steer = 3.0, 0.2
n.impl_calls, n.resets, n.raise_next, n.drive_pub_t = 0, 0, 0, None


def impl(msg):
  n.impl_calls += 1
  if n.raise_next > 0:
    n.raise_next -= 1
    raise ValueError('RMA action not finite: tensor([[nan, nan]])')
  n.drive_pub.publish(Msg(drive=Msg(speed=4.0, steering_angle=0.1)))


n.scanCallbackImpl = impl
n.resetHistories = lambda: setattr(n, 'resets', n.resets + 1)
n.scanCallback(scan(540))
check('short scan (540 beams): speed 0, steering kept while moving, policy not called',
      n.drive_pub.msgs[-1] == (0.0, 0.2) and n.impl_calls == 0, f'sent {n.drive_pub.msgs[-1]}')
n.scanCallback(scan(1081, ok=False))
check('non-finite scan layout: speed 0, policy not called', n.drive_pub.msgs[-1][0] == 0.0 and n.impl_calls == 0)
n.odom_speed = 0.3
n.scanCallback(scan(1081))
check('good scan after it: the policy drives again', n.drive_pub.msgs[-1] == (4.0, 0.1) and n.scan_fail_n == 0)
n.raise_next = 3
for _ in range(3):
  n.scanCallback(scan(1081))           # must not raise
check('policy raising (non-finite action) x3: no exception, speed 0, straight when slow',
      n.drive_pub.msgs[-1] == (0.0, 0.0), f'sent {n.drive_pub.msgs[-1]}')
check('3 failures in a row: policy histories reset once', n.resets == 1, f'resets {n.resets}')
check('the error is logged with its traceback', any('RMA action not finite' in s and 'Traceback' in s for s in n.log.lines))
n.scanCallback(scan(1081))
check('next good scan: drives, failure count cleared', n.drive_pub.msgs[-1] == (4.0, 0.1) and n.scan_fail_n == 0)
k0 = len(n.drive_pub.msgs)


def impl_late(msg):
  n.drive_pub.publish(Msg(drive=Msg(speed=4.0, steering_angle=0.1)))
  n.drive_pub_t = time.monotonic() + 1.0
  raise KeyError('a log column')


n.scanCallbackImpl = impl_late
n.scanCallback(scan(1081))
check('failure AFTER the /drive of this scan went out: no extra zero (no stop pulse)', len(n.drive_pub.msgs) == k0 + 1
      and n.drive_pub.msgs[-1] == (4.0, 0.1))
n.scanCallbackImpl = impl

# ---------------------------------------------------------------------------------------------------------------- 3
print('3. race HOLD scan comparison with different beam counts')
from utils.race_mode import scan_moved      # noqa: E402
try:
  v = scan_moved(np.full(1081, 2.0), np.full(1080, 2.0))
  check('scan_moved(1081, 1080): no exception, unchanged scan = 0 moved', v == 0.0, f'{v}')
except Exception as e:                   # noqa: BLE001
  check('scan_moved(1081, 1080): no exception', False, repr(e))
from utils.lidar import process_scan       # noqa: E402
try:
  process_scan(np.full(540, 2.0), 108, 10.0, 0.05, 'min')
  check('process_scan(540 beams) raises (caught by the scan callback above)', False)
except ValueError:
  check('process_scan(540 beams) raises (caught by the scan callback above)', True)

# ---------------------------------------------------------------------------------------------------------------- 4
print('4. localization worker exception')
ns4 = methods('locWorker')


class L:
  locWorker = ns4['locWorker']


def run_worker(initial):
  w = L()
  w.log = Log()
  w.get_logger = lambda: w.log
  w.loc_cv, w.loc_lock = threading.Condition(), threading.Lock()
  w.loc_result = initial
  w.carpv = types.SimpleNamespace(started=True, loc_step=lambda *a, **k: (_ for _ in ()).throw(RuntimeError('PF boom')))
  w.standHold = lambda *a: None
  w.h2h = None
  w.loc_job = (np.zeros(1081), np.zeros(1081), (0.0, 0.0, 0.0), 1.0)
  th = threading.Thread(target=w.locWorker, daemon=True)
  th.start()
  t0 = time.time()
  while time.time() - t0 < 2.0 and getattr(w, 'loc_fail_n', 0) < 1:
    time.sleep(0.01)
  time.sleep(0.05)
  return w


w = run_worker(None)
r = w.loc_result
check('PF step raises, no result yet: an INVALID result is stored (lost handling runs)',
      r is not None and r[0] is None and r[1] is False and w.loc_fail_n >= 1, f'{r!r}'[:80])
old = (np.array([1.0, 2.0, 0.0]), True, {}, (0, 0, 0), 0.5, 0.01)
w2 = run_worker(old)
check('PF step raises with an older result: the older result stays (ages out by loc_max_age)', w2.loc_result is old)

# ---------------------------------------------------------------------------------------------------------------- 5
print('5. start gate check failure (source)')
i0 = SRC.find("# (12/17 Codex r191 5 / r194 6.3) fail closed")
blk = SRC[i0:SRC.find("-> raw-scan fallback", i0)]
check('start gate except: no time-out; fresh raw-scan clearance (fallback) before propulsion, hold if that fails too',
      "action[1] = 0.0" in blk and '< 3.0' not in blk and 'rr_f < 0.45' in blk and 'fallback failed' in blk)

# ---------------------------------------------------------------------------------------------------------------- 6
print('6. odometry NaN')
f6 = next(f for f in CLS.body if isinstance(f, ast.FunctionDef) and f.name == 'odomCallback')
seg = ast.get_source_segment(SRC, f6).splitlines()
check('odomCallback drops a non-finite speed before storing it',
      any('isfinite(odom_msg.twist.twist.linear.x)' in s for s in seg[:4]))

# ---------------------------------------------------------------------------------------------------------------- 7
print('7. shaper failure')
f7 = next(f for f in CLS.body if isinstance(f, ast.FunctionDef) and f.name == 'vescInit')
seg = ast.get_source_segment(SRC, f7)
check('vescInit wrapper: on an exception the command is min(request, last sent) and the shaper state is reset',
      'max(0.0, min(req_, float(getattr(self, \'vs_sent\'' in seg.replace('"', "'") or ('min(req_' in seg and "vescReset('error')" in seg))

print('ALL PASS' if not fails else f'FAILED: {fails}')
sys.exit(1 if fails else 0)
