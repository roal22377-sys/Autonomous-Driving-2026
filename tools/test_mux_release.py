#!/usr/bin/env python3
'''(12/17) ROS 2 test of the ackermann_mux explicit release (fast_release, Codex r189 4) with the real mux binary and mux.yaml.
   source /opt/ros/foxy/setup.bash; source <ws with the rebuilt ackermann_mux>/install/setup.bash
   ROS_DOMAIN_ID=87 python3 tools/test_mux_release.py
Fake keyboard (/teleop 60 Hz, speed 0 = s held) and fake agent (/drive 40 Hz, speed 3.0) into the mux; output = /ackermann_drive_out.
Cases: hold with a 120 ms teleop gap (no /drive may pass), release -> /drive passes within ~30 ms + ack, the old timeout path
(~0.2 s) for comparison, `s` after the release takes the car back at once, a straggler /teleop 10 ms after the release does not.'''
import os
import subprocess
import sys
import time

import rclpy
from ackermann_msgs.msg import AckermannDriveStamped
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from std_msgs.msg import Header

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUX_YAML = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config/mux.yaml')
TELE_MARK, DRIVE_MARK = 0.123, -0.2


def main():
    mux = subprocess.Popen(['ros2', 'run', 'ackermann_mux', 'ackermann_mux', '--ros-args', '--params-file', MUX_YAML],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    rclpy.init()
    n = rclpy.create_node('mux_release_test')
    out, acks = [], []
    n.create_subscription(AckermannDriveStamped, 'ackermann_drive_out',
                          lambda m: out.append((time.monotonic(), 'T' if abs(m.drive.steering_angle - TELE_MARK) < 1e-3 else
                                                'D' if abs(m.drive.steering_angle - DRIVE_MARK) < 1e-3 else '?')), 10)
    q = QoSProfile(depth=1, history=HistoryPolicy.KEEP_LAST, reliability=ReliabilityPolicy.RELIABLE)
    n.create_subscription(Header, 'teleop_release_ack', lambda m: acks.append((time.monotonic(), m.frame_id)), q)
    p_tel = n.create_publisher(AckermannDriveStamped, 'teleop', 1)
    p_drv = n.create_publisher(AckermannDriveStamped, 'drive', 1)
    p_rel = n.create_publisher(Header, 'teleop_release_mux', q)

    def msg(speed, mark):
        m = AckermannDriveStamped()
        m.drive.speed, m.drive.steering_angle = speed, mark
        return m

    sched = dict(tel=True, tel_next=0.0, drv_next=0.0, gap=None)

    def run(secs, events=()):
        '''publish teleop (if on, outside the gap) at 60 Hz and drive at 40 Hz for secs; events: [(t_rel, fn)]'''
        t0 = time.monotonic()
        ev = sorted(events, key=lambda e: e[0])
        while time.monotonic() - t0 < secs:
            now = time.monotonic()
            while ev and now - t0 >= ev[0][0]:
                ev.pop(0)[1]()
            if sched['tel'] and now >= sched['tel_next']:
                g = sched['gap']
                if g is None or not (g[0] <= now < g[1]):
                    p_tel.publish(msg(0.0, TELE_MARK))
                sched['tel_next'] = now + 1 / 60.0
            if now >= sched['drv_next']:
                p_drv.publish(msg(3.0, DRIVE_MARK))
                sched['drv_next'] = now + 1 / 40.0
            rclpy.spin_once(n, timeout_sec=0.0005)
        return t0

    fails = []

    def check(name, cond, info=''):
        print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
        if not cond:
            fails.append(name)

    seq = [0]

    def release():
        seq[0] += 1
        h = Header()
        h.stamp = n.get_clock().now().to_msg()
        h.frame_id = f'release {seq[0]}'
        p_rel.publish(h)
        return time.monotonic()

    time.sleep(2.0)                   # discovery
    run(1.0)
    print('A. keyboard holds (teleop 60 Hz, a 120 ms gap at 0.5 s), agent publishes 40 Hz')
    out.clear()
    t0 = time.monotonic()
    sched['gap'] = (t0 + 0.5, t0 + 0.62)
    run(1.2)
    sched['gap'] = None
    check('no /drive passed while held (incl. the 120 ms gap)', sum(s == 'D' for _, s in out) == 0,
          f"{sum(s == 'T' for _, s in out)} teleop, {sum(s == 'D' for _, s in out)} drive")

    def release_case(label, explicit):
        out.clear()
        acks.clear()
        st = {}

        def let_go():
            sched['tel'] = False
            st['t'] = time.monotonic()
            if explicit:
                release()
        run(0.6, events=[(0.0, let_go)])
        d = [t for t, s in out if s == 'D' and t >= st['t']]
        dt = (d[0] - st['t']) if d else float('nan')
        print(f'  {label}: first /drive {dt * 1e3:.0f} ms after letting go; ack {[(round((a - st["t"]) * 1e3), f) for a, f in acks]}')
        return dt

    print('B. release paths (each 5 x: hold 0.5 s, let go)')
    fast, slow = [], []
    for i in range(5):
        sched['tel'] = True
        run(0.5)
        fast.append(release_case(f'explicit release #{i + 1}', True))
        sched['tel'] = True
        run(0.5)
        slow.append(release_case(f'timeout only   #{i + 1}', False))
    import statistics as S
    check('explicit release: median first /drive <= 0.04 s', S.median(fast) <= 0.04, f'median {S.median(fast) * 1e3:.0f} ms, {[round(x * 1e3) for x in fast]}')
    check('timeout path still ~0.2 s', 0.17 <= S.median(slow) <= 0.26, f'median {S.median(slow) * 1e3:.0f} ms')

    print('C. `s` again after the release: the keyboard takes the car back at once')
    out.clear()
    t_s = {}

    def press_s():
        sched['tel'] = True
        sched['tel_next'] = 0.0
        t_s['t'] = time.monotonic()
    run(0.6, events=[(0.3, press_s)])
    after = [(t, s) for t, s in out if t >= t_s['t']]
    first_t = next((t for t, s in after if s == 'T'), None)
    late_d = [t for t, s in after if s == 'D' and first_t is not None and t > first_t]
    check('teleop in the output right after s', first_t is not None and first_t - t_s['t'] < 0.02,
          f'{(first_t - t_s["t"]) * 1e3:.1f} ms' if first_t else 'none')
    check('no /drive after the first teleop message', len(late_d) == 0, f'{len(late_d)} drive msgs')

    print('D. straggler /teleop 10 ms after the release does not take the car back; a key press 100 ms later does')
    out.clear()
    st = {}

    def let_go():
        sched['tel'] = False
        st['t'] = release()

    def straggler():
        p_tel.publish(msg(0.0, TELE_MARK))

    def key():
        sched['tel'] = True
        sched['tel_next'] = 0.0
        st['k'] = time.monotonic()
    run(0.4, events=[(0.0, let_go), (0.01, straggler), (0.25, key)])
    d_between = [t for t, s in out if s == 'D' and st['t'] + 0.03 < t < st['k']]
    d_after = [t for t, s in out if s == 'D' and t > st['k'] + 0.01]
    check('/drive passes after the straggler', len(d_between) >= 5, f'{len(d_between)} drive msgs')
    check('the key press takes the car back', len(d_after) == 0, f'{len(d_after)} drive msgs after it')

    n.destroy_node()
    rclpy.shutdown()
    mux.terminate()
    try:
        log = mux.communicate(timeout=5)[0]
    except Exception:      # noqa: BLE001
        mux.kill()
        log = ''
    print('mux log:', ' | '.join(l.strip() for l in log.splitlines() if 'release' in l.lower())[:600])
    print('\nALL PASS' if not fails else f'\nFAILED: {fails}')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
