#!/usr/bin/env python3
'''
Live driving status on the car, one line every 0.25 s (instead of the raw 40 Hz topic echo):

  time  MODE    cmd_v  odom_v  steer  | front  left  right | agent_hz
  MODE: MANUAL (keyboard /teleop is driving, it has priority in the mux), AUTO (agent /drive),
        IDLE (nothing within the mux timeout)
  front / left / right: closest lidar return within +-30 deg / 30-100 deg left / right [m]
  a '!' after front marks < 0.5 m

usage (on the car, ROS env sourced):  python3 tools/live_status.py [--scan] [--config AGENT_YAML [--place_only] [--target S]]

(12/17 P44: the old version took 29-42 % of a car core during the start: per-message numpy on every /scan, 5 Python callbacks at
40-50 Hz) LIGHT: every subscription is raw (serialized bytes, nothing decoded per message; QoS depth 1) and only the newest message
of each topic is decoded in the 4 Hz timer. /scan (front / left / right) only with --scan (else '-'). No PLACE without --config.

(12/17 placement helper, OPT-IN, off by default) with --config (the agent yaml; its `course` npz holds the race line) and /loc_pose,
while the car stands (|odom v| < 0.1) one more line says how to put the car on the race line (windowed nearest-point search):
  PLACE  s 0.62  line: move LEFT 0.31 m  heading: turn RIGHT 4 deg  [OK when |d|<0.05 and |dyaw|<3]
  s = progress along the race line [m] (counter-clockwise race direction), d = offset from the line (+ = left of the driving
  direction), heading error against the line tangent. --target S: also the distance along the line to the start point S.
  'pose: LOST / searching' while the localization has no valid pose (/loc_pose frame 'map_lost' or older than 1 s).
  --target_d / --target_yaw: the wanted offset instead of the line itself (12/17 logs: the fastest standing starts stood 0.29-0.37 m
  right of the line, 7-11 deg right of it: --target_d -0.33 --target_yaw -8); OK = within 0.05 m / 3 deg of that.
  --place_only: only the PLACE line (no status line), and the tool exits once the car first drives (|odom v| > 0.5 m/s).
'''
import argparse
import os
import re
import time

import numpy as np
import rclpy
from rclpy.node import Node
from ackermann_msgs.msg import AckermannDriveStamped
from nav_msgs.msg import Odometry
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import LaserScan
from rclpy.serialization import deserialize_message

MUX_TIMEOUT = 0.2   # src/f1tenth_ros/f1tenth_stack/config/mux.yaml


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_line(config):
    '''race line (N, 2) of the agent yaml's course npz, or None'''
    if not config:
        return None
    p = config if os.path.isfile(config) else os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config', config)
    try:
        m = re.search(r'^\s*course:\s*([^\s#]+)', open(p).read(), re.M)
        c = m.group(1).strip('\'"')
        z = np.load(c if os.path.isabs(c) else os.path.join(REPO, c))
        return np.asarray(z['raceline'], float)[:, :2]
    except Exception as e:                # noqa: BLE001 (status tool: never die)
        print(f'[live_status] no race line from {config}: {e!r}', flush=True)
        return None


class Line:
    '''race line (closed loop) with its segments precomputed once'''
    def __init__(self, line):
        self.p = np.asarray(line, float)
        self.seg = np.roll(self.p, -1, 0) - self.p
        self.L2 = np.maximum((self.seg ** 2).sum(1), 1e-12)
        self.sl = np.concatenate([[0.0], np.cumsum(np.sqrt(self.L2))])
        self.last = None                 # index of the last nearest segment (windowed search from there)

    def nearest(self, x, y, win=40):
        n = len(self.p)
        idx = np.arange(n) if self.last is None else (self.last + np.arange(-win, win + 1)) % n
        P, S, L2 = self.p[idx], self.seg[idx], self.L2[idx]
        w = np.clip(((x - P[:, 0]) * S[:, 0] + (y - P[:, 1]) * S[:, 1]) / L2, 0.0, 1.0)
        dd = (P[:, 0] + w * S[:, 0] - x) ** 2 + (P[:, 1] + w * S[:, 1] - y) ** 2
        k = int(np.argmin(dd))
        if self.last is not None and dd[k] > 0.25 and win < n:      # far from the window (carried / re-placed): full search once
            self.last = None
            return self.nearest(x, y, win)
        self.last = int(idx[k])
        return self.last, float(w[k])


def place_text(line, pose, target=None, td=0.0, tyaw=0.0):
    '''one PLACE line: where the pose (x, y, yaw) is against the race line (closed loop, CCW order; an (N, 2) array or a Line);
    td [m] / tyaw [deg]: the wanted offset from the line (e.g. -0.33 / -8 = the 12/17 good standing starts: 0.33 m right of the
    line, 8 deg right)'''
    ln = line if isinstance(line, Line) else Line(line)
    i, wi = ln.nearest(pose[0], pose[1])
    seg, L2, sl = ln.seg, ln.L2, ln.sl
    q_i = ln.p[i] + wi * seg[i]
    s_ = float(sl[i] + wi * np.sqrt(L2[i]))
    h = float(np.arctan2(seg[i, 1], seg[i, 0]))
    d = float(-np.sin(h) * (pose[0] - q_i[0]) + np.cos(h) * (pose[1] - q_i[1]))       # + = left of the line
    dy = float(np.degrees(np.arctan2(np.sin(pose[2] - h), np.cos(pose[2] - h))))     # + = points left of the line
    ed, ey = d - float(td), dy - float(tyaw)
    side = f"move {'RIGHT' if ed > 0 else 'LEFT'} {abs(ed):.2f} m"
    turn = f"turn {'RIGHT' if ey > 0 else 'LEFT'} {abs(ey):.0f} deg"
    ok = 'OK' if abs(ed) < 0.05 and abs(ey) < 3.0 else '  '
    txt = f'PLACE {ok} s {s_:5.2f} d {d:+.2f} yaw {dy:+.0f}  ' + (f'(want d {td:+.2f} yaw {tyaw:+.0f})  ' if (td or tyaw) else '') \
        + f'line: {side:16s} heading: {turn:16s}'
    if target is not None:
        Lt = float(sl[-1])
        ds = (float(target) - s_ + 0.5 * Lt) % Lt - 0.5 * Lt
        txt += f"  target s {float(target):.2f}: move {'FORWARD' if ds > 0 else 'BACK'} {abs(ds):.2f} m"
    return txt + '  [OK when |d|<0.05 and |dyaw|<3]'


class LiveStatus(Node):
    def __init__(self, line=None, target=None, td=0.0, tyaw=0.0, scan=False, place_only=False):
        super().__init__('live_status')
        self.line = Line(line) if line is not None else None
        self.target, self.td, self.tyaw, self.place_only = target, td, tyaw, place_only
        self.t0 = time.monotonic()
        self.last = {'drive': None, 'teleop': None}
        self.raw = {}                    # newest serialized message per topic (decoded at 4 Hz in show)
        self.raw_t = {}
        self.n_drive = 0
        subs = [('drive', AckermannDriveStamped), ('teleop', AckermannDriveStamped), ('ackermann_cmd', AckermannDriveStamped),
                ('odom', Odometry)]
        if scan:
            subs.append(('scan', LaserScan))
        if self.line is not None:
            subs.append(('loc_pose', PoseStamped))
        self.types = dict(subs)
        # POLL mode: the subscriptions live on a second node that is never spun (no executor wake-up per message, ~200 msg/s on the
        # car); the 4 Hz timer takes what is queued (depth 1, /drive and /teleop 50 to count them). Falls back to raw callbacks.
        self.rx, self.subs = None, {}
        try:
            from rclpy.impl.implementation_singleton import rclpy_implementation as _rclpy
            self._take = lambda sub: self._take_with(_rclpy, sub)
            self.rx = rclpy.create_node('live_status_rx')
            for name, typ in subs:
                self.subs[name] = self.rx.create_subscription(typ, name, lambda m: None, 50 if name in ('drive', 'teleop') else 1,
                                                              raw=True)
            self.poll()
        except Exception as e:           # noqa: BLE001
            print(f'[live_status] poll mode off ({e!r}): raw callbacks', flush=True)
            if self.rx is not None:
                self.rx.destroy_node()
            self.rx, self.subs = None, {}
            for name, typ in subs:
                self.create_subscription(typ, name, (lambda m, k=name: self.on_raw(k, m)), 1, raw=True)
        self.create_timer(0.25, self.show)
        self.last_show = time.monotonic()
        if not place_only:
            print('  time  MODE    cmd_v  odom_v  steer  | front  left  right | agent_hz', flush=True)

    @staticmethod
    def _take_with(_rclpy, sub):
        with sub.handle as capsule:
            r = _rclpy.rclpy_take(capsule, sub.msg_type, True)
        return None if r is None else (r[0] if isinstance(r, tuple) else r)

    def poll(self):
        for k, sub in self.subs.items():
            for _ in range(200):
                m = self._take(sub)
                if m is None:
                    break
                self.on_raw(k, m)

    def on_raw(self, k, m):
        now = time.monotonic()
        self.raw[k], self.raw_t[k] = m, now
        if k == 'drive' or k == 'teleop':
            self.last[k] = now
            if k == 'drive':
                self.n_drive += 1

    def msg(self, k):
        m = self.raw.get(k)
        if m is None:
            return None
        try:
            return deserialize_message(m, self.types[k])
        except Exception:                # noqa: BLE001 (status tool: never die)
            return None

    def dists(self):
        m = self.msg('scan')
        if m is None:
            return (np.nan, np.nan, np.nan)
        r = np.asarray(m.ranges, dtype=np.float32)
        deg = np.degrees(m.angle_min + np.arange(len(r)) * m.angle_increment)
        r = np.where(np.isfinite(r) & (r > 0.05), r, np.inf)

        def mn(mask):
            v = r[mask]
            return float(v.min()) if v.size and np.isfinite(v.min()) else np.nan
        return (mn(np.abs(deg) < 30), mn((deg >= 30) & (deg <= 100)), mn((deg <= -30) & (deg >= -100)))

    def show(self):
        if self.rx is not None:
            self.poll()
        now = time.monotonic()
        o = self.msg('odom')
        ov = o.twist.twist.linear.x if o is not None else np.nan
        if self.place_only and np.isfinite(ov) and abs(ov) > 0.5:
            print('        PLACE    the car drives -> live_status --place_only ends', flush=True)
            raise SystemExit(0)
        if not self.place_only:
            tmo = 0.3 if self.rx is not None else MUX_TIMEOUT    # poll mode: taken within this 0.25 s tick
            fresh = {k: v is not None and now - v < tmo for k, v in self.last.items()}
            mode = 'MANUAL' if fresh['teleop'] else 'AUTO' if fresh['drive'] else 'IDLE'
            hz = self.n_drive / max(now - self.last_show, 1e-3)
            self.n_drive, self.last_show = 0, now
            c = self.msg('ackermann_cmd')
            v, s = (c.drive.speed, c.drive.steering_angle) if c is not None else (np.nan, np.nan)
            f, l, r = self.dists()
            warn = '!' if f < 0.5 else ' '
            print(f'{now - self.t0:6.1f}  {mode:6s}  {v:5.2f}  {ov:5.2f}  {s:+.3f} | {f:5.2f}{warn}{l:5.2f} {r:5.2f} | {hz:4.0f}',
                  flush=True)
        if self.line is not None and (not np.isfinite(ov) or abs(ov) < 0.1):
            pm = self.msg('loc_pose')
            if pm is None or pm.header.frame_id != 'map' or now - self.raw_t.get('loc_pose', -1e9) > 1.0:
                print('        PLACE    pose: LOST / searching', flush=True)
            else:
                try:
                    q = pm.pose.orientation
                    pose = (pm.pose.position.x, pm.pose.position.y, 2.0 * np.arctan2(q.z, q.w))
                    print('        ' + place_text(self.line, pose, self.target, self.td, self.tyaw), flush=True)
                except Exception as e:    # noqa: BLE001
                    print(f'        PLACE    error {e!r}', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='', help='agent yaml (its course npz has the race line): turns the PLACE line on (off by default)')
    ap.add_argument('--scan', action='store_true', help='also decode /scan (front / left / right distances, at 4 Hz)')
    ap.add_argument('--place_only', action='store_true', help='PLACE line only; exit once the car drives (|odom v| > 0.5 m/s)')
    ap.add_argument('--target', type=float, default=None, help='start point s along the race line [m]')
    ap.add_argument('--target_d', type=float, default=0.0, help='wanted offset from the race line [m], + = left (e.g. -0.33)')
    ap.add_argument('--target_yaw', type=float, default=0.0, help='wanted heading against the line tangent [deg], + = left (e.g. -8)')
    a, _ = ap.parse_known_args()
    rclpy.init()
    n = LiveStatus(load_line(a.config), a.target, a.target_d, a.target_yaw, scan=a.scan, place_only=a.place_only)
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == '__main__':
    main()
