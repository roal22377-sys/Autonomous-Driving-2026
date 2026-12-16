#!/usr/bin/env python3
'''(12/17) ROS-free test of agent_node's keyboard release / teleop state / launch arming (fast_release, Codex r189 4).
   python3 tools/test_fast_release.py          (no ROS, no model: the AgentNode methods on a bare object, a fake clock)
Cases: normal release (fast + mux ack), `s` again during the launch, a 120 ms teleop gap before `r` (no release), race hold
after a crash, start gate blocked, a straggler /teleop after the release, fast_release off, old mux binary (no ack).
The mux side (ackermann_mux release / ack / grace / stop priority) is tested with ROS 2 in tools/test_mux_release.py.'''
import os
import sys
import types

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
import agent_replay as AR      # noqa: E402

AR.install_ros_stubs()
import importlib.util          # noqa: E402
spec = importlib.util.spec_from_file_location('agent_node', AR.NODE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class Clock:
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def __getattr__(self, k):
        import time
        return getattr(time, k)


CLK = Clock()
mod.time = CLK
mod.TELEOP_HOLD = 0.25
Hd = AR._msg(stamp=0.0, frame_id='')
DEFAULTS = dict(fast_release=True, teleop_release_topic='teleop_release', mux_release_topic='teleop_release_mux',
                mux_release_ack_topic='teleop_release_ack', release_grace=0.05, launch_test=True, launch_hold_v=2.0,
                launch_hold_t=0.45, launch_ramp=6.0, launch_mode='slip', launch_body_acc=3.0, launch_margin=0.45,
                launch_wheel_margin=0.42)


def make(**over):
    n = mod.AgentNode.__new__(mod.AgentNode)
    AR._Node.__init__(n, 'agent_node')
    for k, v in {**DEFAULTS, **over}.items():
        n._params[k] = v
    n.teleop_time, n.odom_speed, n.race, n.lost_since, n.remap = None, 0.0, None, None, None
    n.carpv = types.SimpleNamespace(started=True)
    n.launch = dict(state='wait', t0=None) if n._params['launch_test'] else None
    n.launch_hits = 0
    n.releaseInit()
    return n


def step(n, policy_v, gate_block=False):
    '''one scan: teleop state, start gate (zeroes the command), launch ceiling; returns the command sent [m/s]'''
    ta = n.teleopActive()
    a = [0.0, 0.0 if gate_block else float(policy_v)]
    if n.launch is not None:
        n.launchCeiling(a, ta, CLK.now)
    if n.rel_info is not None:
        ho = n.handoverAt()
        if ho is not None and CLK.now >= ho - 1e-9:
            n.releasePubHook(a[1], CLK.now)
    return ta, a[1]


def hold(n, secs, hz=60.0, gap=None):
    '''the keyboard holds the car: /teleop at hz for secs (gap=(t_from, dur): no messages then); scans at 40 Hz'''
    t_end = CLK.now + secs
    next_tel, next_scan = CLK.now, CLK.now
    t0 = CLK.now
    states = []
    while CLK.now < t_end:
        if CLK.now >= next_tel - 1e-9:
            in_gap = gap is not None and gap[0] <= CLK.now - t0 < gap[0] + gap[1]
            if not in_gap:
                n.teleopCallback(None)
            next_tel += 1.0 / hz
        if CLK.now >= next_scan - 1e-9:
            states.append(step(n, 7.9))
            next_scan += 0.025
        CLK.now += 0.001
    return states


def release(n, ack_ms=2.0):
    n.teleopReleaseCallback(Hd(frame_id='release 1'))
    if ack_ms is not None and n.rel_mux_pub is not None and n.rel_mux_pub.msgs:
        CLK.now += ack_ms / 1e3
        n.muxAckCallback(Hd(frame_id=n.rel_mux_pub.msgs[-1].frame_id))


def drive(n, secs, accel=3.0, policy_v=7.9, gate_block_until=None):
    '''after the release: scans at 40 Hz, the car accelerates at accel while the command is positive and the handover is past'''
    out, t_end = [], CLK.now + secs
    while CLK.now < t_end:
        gb = gate_block_until is not None and CLK.now < gate_block_until
        ta, cmd = step(n, policy_v, gate_block=gb)
        ho = n.handoverAt()
        executed = (ho is None or CLK.now >= ho) and not ta
        out.append((round(CLK.now, 3), ta, round(cmd, 2), round(n.odom_speed, 2), n.launch['state'] if n.launch else '-', executed))
        if executed and cmd > 0.0:
            n.odom_speed = min(cmd, n.odom_speed + accel * 0.025)
        CLK.now += 0.025
    return out


FAILS = []


def check(name, cond, info=''):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''))
    if not cond:
        FAILS.append(name)


def case_normal():
    print('1. normal release (fast_release, mux ack 2 ms)')
    n = make()
    hold(n, 1.0)
    check('held: teleop active, launch armed', n.teleopActive() and n.launch['state'] == 'armed', n.launch['state'])
    t_r = CLK.now
    release(n)
    check('forwarded to the mux', len(n.rel_mux_pub.msgs) == 1)
    check('teleop inactive right after the ack', not n.teleopActive())
    check('handover = ack (+2 ms)', abs(n.handoverAt() - (t_r + 0.002)) < 1e-6)
    out = drive(n, 3.2)
    first = next(r for r in out if r[2] > 0)
    check('first positive command <= 2.0 m/s (ceiling active)', first[2] <= 2.0 + 1e-6, f'{first}')
    check('first command within 30 ms of the release', first[0] - t_r <= 0.030 + 1e-6, f'{(first[0] - t_r) * 1e3:.0f} ms')
    check('steps capped > 10', n.launch_hits > 10, f'{n.launch_hits}')
    check('launch completes (done) within 3.2 s', n.launch['state'] == 'done', n.launch['state'])
    return n


def case_s_again():
    print('2. `s` pressed again during the launch (car moving)')
    n = make()
    hold(n, 1.0)
    release(n)
    drive(n, 0.3)
    v_before = n.odom_speed
    n.teleopCallback(None)        # the keyboard's s: /teleop again (> grace after the release)
    check('teleop active at once', n.teleopActive())
    ta, cmd = step(n, 7.9)
    check('launch cancelled (keyboard took the car back while moving)', n.launch['state'] == 'done', f'v {v_before:.2f}')
    check('handover moves to teleop + mux timeout (car held)', n.handoverAt() > CLK.now)


def case_gap():
    print('3. a 120 ms /teleop gap while holding, no r: must NOT release')
    n = make()
    st = hold(n, 1.0, gap=(0.4, 0.12))
    check('teleop active through the gap (every scan)', all(s[0] for s in st), f'{sum(not s[0] for s in st)} scans inactive')
    check('nothing sent as executed during the hold (handover never reached)', n.handoverAt() > CLK.now)
    check('launch still armed', n.launch['state'] == 'armed', n.launch['state'])
    check('no release forwarded', len(n.rel_mux_pub.msgs) == 0)


def case_race_hold():
    print('4. race-mode hold / restart after a crash: launch cancelled for good')
    n = make()
    hold(n, 1.0)
    release(n)
    drive(n, 0.2)
    n.race = types.SimpleNamespace(n_hold=1, n_restart=0)
    step(n, 7.9)
    check('launch done after the race hold', n.launch['state'] == 'done')
    n.race = types.SimpleNamespace(n_hold=1, n_restart=1)
    n.odom_speed = 0.0
    hits = n.launch_hits
    out = drive(n, 0.5)
    check('no ceiling on the race restart', n.launch_hits == hits and all(r[2] > 2.0 for r in out if r[2] > 0), f'{out[0]}')


def case_gate():
    print('5. H2H start-clear gate blocked at the release: ceiling starts with the first positive command after it clears')
    n = make()
    hold(n, 1.0)
    t_r = CLK.now
    release(n)
    out = drive(n, 1.0, gate_block_until=t_r + 0.5)
    blocked = [r for r in out if r[0] < t_r + 0.5]
    check('no motion while the gate blocks', all(r[2] == 0.0 and r[3] == 0.0 for r in blocked))
    check('launch armed while blocked', all(r[4] == 'armed' for r in blocked), str({r[4] for r in blocked}))
    first = next(r for r in out if r[2] > 0)
    check('first command after the gate is capped (<= 2.0)', first[0] >= t_r + 0.5 - 1e-6 and first[2] <= 2.0 + 1e-6, str(first))


def case_straggler():
    print('6. a /teleop sent before r arriving 10 ms after the release: ignored')
    n = make()
    hold(n, 1.0)
    release(n)
    CLK.now += 0.008
    n.teleopCallback(None)
    check('still released (straggler ignored)', not n.teleopActive() and n.rel_stragglers == 1)
    CLK.now += 0.08
    n.teleopCallback(None)
    check('a /teleop 90 ms after the release (a key press) takes the car back', n.teleopActive())


def case_off():
    print('7. fast_release off: release only logged; old timing; launch arms at the mux timeout (not the 0.25 s window)')
    n = make(fast_release=False)
    hold(n, 1.0)
    t_last = n.teleop_time
    release(n)
    check('not forwarded', n.rel_mux_pub is None)
    check('teleop still active (old 0.25 s window)', n.teleopActive())
    out = drive(n, 1.0)
    ex = [r for r in out if r[5] and r[2] > 0]
    first_cap = next(r for r in out if r[4] == 'hold')
    check('ceiling starts before the mux passes the first command', first_cap[0] <= ex[0][0] + 1e-6 and ex[0][2] <= 2.0 + 1e-6,
          f'hold at +{(first_cap[0] - t_last) * 1e3:.0f} ms, first executed {ex[0]}')
    check('handover = last teleop + 0.2 s', abs(n.handoverAt() - (t_last + 0.2)) < 1e-6)
    check('steps capped > 10', n.launch_hits > 10, f'{n.launch_hits}')


def case_old_mux():
    print('8. fast_release on, old mux binary (no ack): old timing, nothing breaks')
    n = make()
    hold(n, 1.0)
    t_last = n.teleop_time
    release(n, ack_ms=None)
    check('forwarded, no ack', len(n.rel_mux_pub.msgs) == 1 and n.rel_ack_t is None)
    check('teleop active (old window)', n.teleopActive())
    check('handover = last teleop + 0.2 s', abs(n.handoverAt() - (t_last + 0.2)) < 1e-6)
    drive(n, 1.0)
    check('launch still capped', n.launch_hits > 10, f'{n.launch_hits}')


def case_default_race():
    print('9. race default (launch_test off): no ceiling, full policy speed from the handover')
    n = make(launch_test=False)
    hold(n, 1.0)
    t_r = CLK.now
    release(n)
    out = drive(n, 0.3)
    first = next(r for r in out if r[2] > 0)
    check('first command = policy (7.9) within 30 ms', first[2] == 7.9 and first[0] - t_r <= 0.030 + 1e-6, str(first))


def case_hold_again_standing():
    print('10. `s` again before the car moved (still standing), then r: re-armed, ceiling on the new release')
    n = make()
    hold(n, 1.0)
    release(n, ack_ms=None)       # (old mux: the car does not move in the 0.2 s window here)
    CLK.now += 0.06
    hold(n, 0.5)
    check('armed again', n.launch['state'] == 'armed', n.launch['state'])
    release(n)
    out = drive(n, 0.6)
    first = next(r for r in out if r[2] > 0)
    check('capped first command after the second release', first[2] <= 2.0 + 1e-6, str(first))


for c in (case_normal, case_s_again, case_gap, case_race_hold, case_gate, case_straggler, case_off, case_old_mux,
          case_default_race, case_hold_again_standing):
    c()
print('\nALL PASS' if not FAILS else f'\nFAILED: {FAILS}')
sys.exit(1 if FAILS else 0)
