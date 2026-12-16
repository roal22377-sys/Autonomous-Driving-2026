#!/usr/bin/env python3
'''(12/17 P41) unit test of agent_node.startGate / sgArm / lostHold / lostHoldPost (AST-extracted, no ROS):
start gate hysteresis (race_start_gate) and the lost hold (lost_hold_win). python3 tools/test_start_gate.py -> ALL OK'''
import ast, os, sys, types
import numpy as np

NODE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')
WANT = {'locFresh', 'sgStill', 'sgNew', 'sgArm', 'startGate', 'lostHold', 'lostHoldPost'}
FNS = {}
for n in ast.walk(ast.parse(open(NODE).read())):
    if isinstance(n, ast.FunctionDef) and n.name in WANT:
        ns = {'np': np}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[n], type_ignores=[])), NODE, 'exec'), ns)
        FNS[n.name] = ns[n.name]
assert set(FNS) == WANT, sorted(FNS)


class Par:
    def __init__(self, v): self.value = v


class Log:
    def __init__(self): self.lines = []
    def warn(self, m, **k): self.lines.append(m)
    info = error = warning = warn


class Node:
    def __init__(self, **kw):
        self.params = dict(race_start_gate=1.0, race_start_gate_restart=0.0, race_restart_cap=2.5, race_start_gate_age=0.2,
                           race_start_gate_max=10.0, race_start_gate_recent=0.0, race_start_gate_recent_max=1.0, lost_hold_win='4.5:8.0',
                           lost_hold_age=0.25, lost_hold_t=0.3)
        self.params.update(kw)
        self.log = Log()
        for k in WANT:
            setattr(self, k, types.MethodType(FNS[k], self))
        self.carpv = types.SimpleNamespace(started=True, hint=0, tp=types.SimpleNamespace(n=10 ** 7, ds=0.01))
        self.loc_async, self.loc_diag, self.lost_since, self.odom_speed, self.zero_why = True, (0.1,), None, 0.0, []

    def get_parameter(self, k): return Par(self.params[k])
    def car_to_policy_speed(self, v): return v
    def get_logger(self): return self.log

    def gate(self, t, valid=True, age=0.1, teleop=False, wheel=0.0, cmd=5.0):
        self.lost_since = None if valid else (self.lost_since or t)
        self.loc_diag, self.odom_speed, self.zero_why = (age,), wheel, []
        a = [0.0, cmd]
        self.startGate(a, 1 if self.carpv.started else None, 0.0 if valid else 0.05, teleop, t)
        return a[1]

    def hold(self, t, s, cmd, valid=True, age=0.1):
        self.lost_since = None if valid else (self.lost_since or t)
        self.loc_diag, self.carpv.hint = (age,), int(round(s / 0.01))
        a = [0.0, cmd]
        self.lostHold(a, 1, 0.0 if valid else 0.05, False, t)
        self.lostHoldPost(a[1], t)
        return a[1]


def check(c, msg):
    if not c:
        print('FAIL', msg)
        sys.exit(1)
    print('ok  ', msg)


dt = 0.025
# 1) healthy standing under the keyboard, then the handover: the first command goes out unchanged (0130 / 0236 case)
n = Node()
for k in range(200):
    n.gate(k * dt, teleop=True)
check(n.gate(5.0) == 5.0, 'healthy start: first command after the handover unchanged')
check(n.gate(5.025, wheel=0.6) == 5.0 and not n.sg['armed'], 'the car drives: gate disarmed')
check(n.gate(5.05, valid=False, wheel=2.0) == 5.0, 'disarmed: a lost pose while driving is not this gate')

# 2) 0358: lost 0.3 s before the handover -> commands 0 (keyboard ticks too) until valid 1.0 s in a row, then released
n = Node()
for k in range(200):
    n.gate(k * dt, teleop=True)
check(n.gate(4.70, valid=False, teleop=True) == 0.0, 'lost under the keyboard: 0 already (first command after the handover = 0)')
for t in np.arange(4.725, 4.99, dt):
    n.gate(t, teleop=True)
out = [(t, n.gate(t)) for t in np.arange(5.0, 7.0, dt)]
first = next(t for t, v in out if v > 0)
check(abs(first - 5.725) < 0.03, f'released 1.0 s after the last invalid tick (first non-zero at {first:.3f} s, expected ~5.725)')
check(any('start gate open after' in m for m in n.log.lines), 'hold duration logged')

# 3) flicker (every other tick invalid) keeps it closed; age > race_start_gate_age counts as not valid
n = Node()
n.gate(0.0, valid=False)
vals = [n.gate(0.025 + k * dt, valid=(k % 2 == 0)) for k in range(80)]
check(max(vals) == 0.0, 'PF flicker: gate stays closed')
vals = [n.gate(3.0 + k * dt, age=0.21) for k in range(80)]
check(max(vals) == 0.0, 'pose 210 ms old (race_start_gate_age 0.2): not valid')
vals = [n.gate(5.0 + k * dt, age=0.15) for k in range(60)]
check(vals[0] == 0.0 and vals[-1] == 5.0, 'fresh poses for 1 s: open')

# 4) every hold ends by itself (race_start_gate_max)
n = Node(race_start_gate_max=2.0)
vals = [n.gate(k * dt, valid=False) for k in range(120)]
check(vals[0] == 0.0 and vals[-1] == 5.0 and any('released after' in m for m in n.log.lines), 'race_start_gate_max releases the hold')

# 5) race RESTART: race_start_gate_restart 0 (default) -> no hold, but no blind command above race_restart_cap; > 0 -> the hysteresis
n = Node()
n.gate(0.0, wheel=3.0)
check(not n.sg['armed'], 'driving: disarmed')
n.sgArm('restart')
check(n.gate(10.0) == 5.0, 'restart with a valid pose: no delay')
n.sgArm('restart')
vals = [n.gate(20.0 + k * dt, valid=(k > 0)) for k in range(5)]
check(vals == [2.5, 5.0, 5.0, 5.0, 5.0], f'restart (key 0): lost tick capped at race_restart_cap, no hold {vals}')
n = Node(race_start_gate_restart=1.0)
n.gate(0.0, wheel=3.0)
n.sgArm('restart')
n.gate(20.0, valid=False)
vals = [n.gate(20.025 + k * dt) for k in range(60)]
check(vals[0] == 0.0 and vals[-1] == 5.0, 'restart (race_start_gate_restart 1.0): held until valid 1.0 s')
# a keyboard hold after a restart arms the `r` launch gate again
n = Node()
n.gate(0.0, wheel=3.0)
n.sgArm('restart')
n.gate(1.0, teleop=True)
check(n.sg['why'] == 'launch', 'keyboard hold: the next start is an r launch')
n.gate(1.025, valid=False, teleop=True)
check(n.gate(1.05) == 0.0, 'r launch after a keyboard hold: 1.0 s hysteresis')

# 6) a stall (no tick > 0.3 s) breaks the valid run but does not close an open gate
n = Node()
n.gate(0.0)
check(n.gate(2.0) == 5.0, 'a 2 s stall alone does not close the gate (1217_0130 had a 2.6 s stall before the r)')

# 7) lost hold: settled reference, then never rising inside the window; outside the window / settled again: free
n = Node()
for k in range(40):
    n.hold(k * dt, 4.0 + k * 0.01, 5.0 - k * 0.02)                # settled, braking 5.0 -> 4.22
ref = n.lh_ref
seq = [(1.0, 5.0, 3.8, False), (1.025, 5.1, 3.4, True), (1.05, 5.2, 4.2, False), (1.075, 5.3, 4.0, True), (1.10, 5.4, 3.0, False),
       (1.125, 5.5, 3.6, True)]
got = [n.hold(t, s, c, valid=v) for t, s, c, v in seq]
check(got == [3.8, 3.4, 3.4, 3.4, 3.0, 3.0], f'flicker inside the window: never rising {got} (ref {ref:.2f})')
got = [n.hold(1.15 + k * dt, 5.6 + k * 0.01, 3.5) for k in range(16)]
check(got[0] == 3.0 and got[-1] == 3.5, 'settled again for lost_hold_t: the hold ends')
n.hold(2.0, 9.0, 4.0)
check(n.hold(2.025, 9.1, 6.0, valid=False) == 6.0, 'outside the window: no hold')
# (12/17 P45) lost hold, stale-but-good: one PF result 0.25 s old (explained 0.95) inside the window must not cut the exit acceleration
# with lost_hold_stale 0.3; a weak stale match (explained 0.77, 0358 lap 1) still holds; lost_hold_stale 0 = the old behaviour
def lh_case(stale, expl):
    n = Node(lost_hold_stale=stale, lost_hold_expl=0.85)
    t = 0.0
    for k in range(40):                  # settled at 2.0 m/s in the window
        t = k * dt
        n.hold(t, 6.0, 2.0)
    n.lost_since = None
    a_ = [0.0, 2.9]
    n.loc_diag = (0.25, 1, 0.03, 0.01, expl, 'age', 0.0)
    n.lost_since = t                     # this tick: preview invalid by age
    n.lostHold(a_, 1, 0.025, False, t + dt)
    n.lostHoldPost(a_[1], t + dt)
    n.lost_since = None
    b_ = [0.0, 3.2]
    n.loc_diag = (0.1, 1, 0.03, 0.01, 0.95, '', 0.0)
    n.lostHold(b_, 1, 0.0, False, t + 2 * dt)
    return a_[1], b_[1]
check(lh_case(0.3, 0.95) == (2.9, 3.2), f'lost_hold_stale 0.3: one 0.25 s old good PF result -> no cut {lh_case(0.3, 0.95)}')
check(lh_case(0.3, 0.77)[0] == 2.0, f'lost_hold_stale 0.3: a weak stale match (explained 0.77) still holds {lh_case(0.3, 0.77)}')
check(lh_case(0.0, 0.95)[0] == 2.0, f'lost_hold_stale 0 (default): old behaviour, held {lh_case(0.0, 0.95)}')

# (12/17 P44) standing exception: PF results 0.25-0.38 s old while the car stands (loc_diag why 'age_still', valid kept by
# loc_still_m) -> with race_start_gate_still the gate does not hold; without it (default) the old behaviour (held)
for still, want in ((True, 5.0), (False, 0.0)):
    n = Node(race_start_gate_age=0.35, race_start_gate_still=still)
    for k in range(200):
        n.lost_since, n.loc_diag = None, (0.38 if k % 3 == 0 else 0.12, 1, 0.0, 0.0, 0.98, 'age_still' if k % 3 == 0 else '', 0.0)
        n.startGate([0.0, 5.0], 1, 0.0, True, k * dt)
    n.lost_since, n.loc_diag = None, (0.38, 1, 0.0, 0.0, 0.98, 'age_still', 0.0)
    a_ = [0.0, 5.0]
    n.startGate(a_, 1, 0.0, False, 5.0)
    check(a_[1] == want, f"race_start_gate_still {still}: 0.38 s old standing-exception poses -> first command {a_[1]} (want {want})")
n = Node(race_start_gate_age=0.35, race_start_gate_still=True)
for k in range(200):
    n.lost_since, n.loc_diag = None, (0.38 if k % 3 == 0 else 0.12, 1, 0.0, 0.0, 0.98, 'age' if k % 3 == 0 else '', 0.0)
    n.startGate([0.0, 5.0], 1, 0.0, True, k * dt)
a_ = [0.0, 5.0]
n.loc_diag = (0.38, 1, 0.0, 0.0, 0.98, 'age', 0.0)
n.startGate(a_, 1, 0.0, False, 5.0)
check(a_[1] == 0.0, 'race_start_gate_still True but plain old poses (no standing exception, e.g. carried): still held')

# (12/17 P47, car 0811) race_start_gate_recent 2.0 / _max 1.0: at the `r` launch, standing, a pose that was valid < 2 s ago holds 1.0 s
# at most; a pose lost for longer keeps the full hold (race_start_gate_max); 0 = the old behaviour
def p47(recent, lost_before):
    n = Node(race_start_gate_recent=recent, race_start_gate_recent_max=1.0)
    for k in range(200):
        n.gate(k * dt, teleop=True, valid=(k * dt < 5.0 - lost_before))
    out = [(t, n.gate(t, valid=False)) for t in np.arange(5.0, 9.0, dt)]
    return next((t for t, v in out if v > 0), None), n
f_, n_ = p47(2.0, 0.3)
check(f_ is not None and abs(f_ - 6.0) < 0.06, f'P47: pose lost 0.3 s before r, still lost -> released after 1.0 s (first command at {f_})')
check(any('race_start_gate_recent' in m for m in n_.log.lines), 'P47: recent-pose release logged')
f_, n_ = p47(2.0, 3.0)
check(f_ is None, 'P47: pose lost 3 s before r (older than race_start_gate_recent): full hold (> 4 s)')
f_, n_ = p47(0.0, 0.3)
check(f_ is None, 'P47: race_start_gate_recent 0 (default): the old hold')
n = Node(race_start_gate_recent=2.0, race_start_gate_recent_max=1.0, race_start_gate_restart=1.0)
n.sgArm('restart')
vals = [n.gate(k * dt, valid=(k < 4)) for k in range(100)]
check(max(vals[4:]) == 0.0, f'P47: a race RESTART (race_start_gate_restart) keeps its full hold ({len(vals) - 4} ticks = 2.4 s at 0)')
# (12/17 P47) the launch flag for race_launch_clear_max (the forward-clearance hold of the `r` launch): set under the keyboard,
# kept through the handover while standing, cleared when the car drives and by a race RESTART (restarts keep their own limits)
n = Node()
for k in range(40):
    n.gate(k * dt, teleop=True)
check(n.sg.get('launch') is True, 'P47: keyboard hold -> launch flag')
n.gate(1.0)
check(n.sg.get('launch') is True, 'P47: after the handover, standing: still the launch')
n.gate(1.025, wheel=0.6)
check(n.sg.get('launch') is False, 'P47: the car drives: launch over')
n.sgArm('restart')
check(n.sg.get('launch') is False, 'P47: a race restart is not a launch')
print('ALL OK')
