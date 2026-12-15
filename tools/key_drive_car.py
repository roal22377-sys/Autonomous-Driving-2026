#!/usr/bin/env python3
"""Car side of the keyboard mapping drive (tools/map_keys.py runs on the PC and feeds this over ssh stdin).

Reads lines "SPEED STEER" (m/s, steering command as /teleop uses it: +0.6 = full left, -0.6 = full right)
and publishes ackermann_msgs/AckermannDriveStamped on /teleop at 50 Hz. /teleop has the top mux priority (100),
so while this runs it overrides the agent and the watchdog.

Safety, all on the car so a dead PC or Wi-Fi cannot leave the car driving:
- speed clamped to [-REV_MAX, --max] (default 1.5 m/s forward, 0.8 m/s reverse), steering to +-0.6
- deadman: no valid line for 0.3 s -> speed 0 (steering held), message on stderr
- stdin closed (window closed, ssh dropped) -> speed 0 for 1 s, then exit

    python3 tools/key_drive_car.py [--max 1.5] [--topic teleop] [--test]
--test: no ROS, prints what would be published (offline check).
"""
import argparse, select, sys, time

REV_MAX = 0.8
STEER_MAX = 0.6
DEADMAN_S = 0.3
RATE_HZ = 50.0


def parse(line, vmax):
    p = line.split()
    if len(p) < 2:
        return None
    try:
        v, s = float(p[0]), float(p[1])
    except ValueError:
        return None
    if v != v or s != s:            # NaN
        return None
    return max(-REV_MAX, min(vmax, v)), max(-STEER_MAX, min(STEER_MAX, s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max', type=float, default=1.5, help='forward speed cap [m/s], at most 2.0')
    ap.add_argument('--topic', default='teleop')
    ap.add_argument('--test', action='store_true')
    a = ap.parse_args()
    vmax = min(max(a.max, 0.0), 2.0)

    pub = node = None
    if not a.test:
        import rclpy
        from ackermann_msgs.msg import AckermannDriveStamped
        rclpy.init()
        node = rclpy.create_node('key_drive_car')
        pub = node.create_publisher(AckermannDriveStamped, a.topic, 1)

    def publish(v, s):
        if a.test:
            print(f'PUB {v:.3f} {s:.3f}', flush=True)
            return
        m = AckermannDriveStamped()
        m.header.stamp = node.get_clock().now().to_msg()
        m.drive.speed = float(v)
        m.drive.steering_angle = float(s)
        pub.publish(m)

    cmd_v, cmd_s = 0.0, 0.0
    last_ok = time.monotonic()
    eof_t = None
    buf = ''
    dead = False
    period = 1.0 / RATE_HZ
    next_t = time.monotonic()
    last_log = 0.0
    sys.stderr.write(f'[key_drive_car] ready: cap {vmax:.2f} m/s, reverse {REV_MAX} m/s, deadman {DEADMAN_S} s\n')
    sys.stderr.flush()
    while True:
        now = time.monotonic()
        if eof_t is None:
            r, _, _ = select.select([sys.stdin], [], [], max(0.0, next_t - now))
            if r:
                chunk = sys.stdin.readline()
                if chunk == '':
                    eof_t = time.monotonic()
                    sys.stderr.write('[key_drive_car] input closed -> stop\n')
                else:
                    buf = chunk
                    got = parse(buf, vmax)
                    if got is not None:
                        cmd_v, cmd_s = got
                        last_ok = time.monotonic()
                        if dead:
                            sys.stderr.write('[key_drive_car] input back\n')
                            dead = False
        else:
            time.sleep(max(0.0, next_t - now))
        now = time.monotonic()
        if now < next_t:
            continue
        next_t += period
        if next_t < now:
            next_t = now + period
        if eof_t is not None:
            publish(0.0, cmd_s)
            if now - eof_t > 1.0:
                break
            continue
        if now - last_ok > DEADMAN_S:
            if not dead:
                sys.stderr.write('[key_drive_car] DEADMAN: no input for 0.3 s -> speed 0\n')
                dead = True
            publish(0.0, cmd_s)
        else:
            publish(cmd_v, cmd_s)
        if now - last_log > 0.5:
            last_log = now
            sys.stderr.write(f'STAT {0.0 if dead else cmd_v:.2f} {cmd_s:.2f} {"DEAD" if dead else "OK"}\n')
            sys.stderr.flush()
    if node is not None:
        node.destroy_node()
        import rclpy
        rclpy.shutdown()


if __name__ == '__main__':
    main()
