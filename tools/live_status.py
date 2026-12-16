#!/usr/bin/env python3
'''
Live driving status on the car, one line every 0.25 s (instead of the raw 40 Hz topic echo):

  time  MODE    cmd_v  odom_v  steer  | front  left  right | agent_hz
  MODE: MANUAL (keyboard /teleop is driving, it has priority in the mux), AUTO (agent /drive),
        IDLE (nothing within the mux timeout)
  front / left / right: closest lidar return within +-30 deg / 30-100 deg left / right [m]
  a '!' after front marks < 0.5 m

usage (on the car, ROS env sourced):  python3 tools/live_status.py [--config AGENT_YAML] [--target S]

(12/17 placement helper) with --config (the agent yaml; its `course` npz holds the race line) and /loc_pose, while the car
stands (|odom v| < 0.1) one more line says how to put the car on the race line:
  PLACE  s 0.62  line: move LEFT 0.31 m  heading: turn RIGHT 4 deg  [OK when |d|<0.05 and |dyaw|<3]
  s = progress along the race line [m] (counter-clockwise race direction), d = offset from the line (+ = left of the driving
  direction), heading error against the line tangent. --target S: also the distance along the line to the start point S.
  'pose: LOST / searching' while the localization has no valid pose (/loc_pose frame 'map_lost' or older than 1 s).
  --target_d / --target_yaw: the wanted offset instead of the line itself (12/17 logs: the fastest standing starts stood 0.29-0.37 m
  right of the line, 7-11 deg right of it: --target_d -0.33 --target_yaw -8); OK = within 0.05 m / 3 deg of that.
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


def place_text(line, pose, target=None, td=0.0, tyaw=0.0):
    '''one PLACE line: where the pose (x, y, yaw) is against the race line (closed loop, CCW order); td [m] / tyaw [deg]: the
    wanted offset from the line (e.g. -0.33 / -8 = the 12/17 good standing starts: 0.33 m right of the line, 8 deg right)'''
    seg = np.roll(line, -1, 0) - line
    L2 = np.maximum((seg ** 2).sum(1), 1e-12)
    w = np.clip(((pose[0] - line[:, 0]) * seg[:, 0] + (pose[1] - line[:, 1]) * seg[:, 1]) / L2, 0.0, 1.0)
    q = line + w[:, None] * seg
    i = int(np.argmin((q[:, 0] - pose[0]) ** 2 + (q[:, 1] - pose[1]) ** 2))
    sl = np.concatenate([[0.0], np.cumsum(np.sqrt(L2))])
    s_ = float(sl[i] + w[i] * np.sqrt(L2[i]))
    h = float(np.arctan2(seg[i, 1], seg[i, 0]))
    d = float(-np.sin(h) * (pose[0] - q[i, 0]) + np.cos(h) * (pose[1] - q[i, 1]))     # + = left of the line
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
    def __init__(self, line=None, target=None, td=0.0, tyaw=0.0):
        super().__init__('live_status')
        self.line, self.target, self.pose, self.pose_t, self.pose_ok = line, target, None, None, False
        self.td, self.tyaw = td, tyaw
        if line is not None:
            self.create_subscription(PoseStamped, 'loc_pose', self.on_pose, 10)
        self.t0 = time.monotonic()
        self.last = {'drive': None, 'teleop': None}
        self.cmd = None                  # last /ackermann_cmd (what the VESC gets)
        self.odom_v = None
        self.dist = (np.nan, np.nan, np.nan)
        self.n_drive = 0
        self.create_subscription(AckermannDriveStamped, 'drive', lambda m: self.on_src('drive'), 10)
        self.create_subscription(AckermannDriveStamped, 'teleop', lambda m: self.on_src('teleop'), 10)
        self.create_subscription(AckermannDriveStamped, 'ackermann_cmd', self.on_cmd, 10)
        self.create_subscription(Odometry, 'odom', self.on_odom, 10)
        self.create_subscription(LaserScan, 'scan', self.on_scan, 10)
        self.create_timer(0.25, self.show)
        self.last_show = time.monotonic()
        print('  time  MODE    cmd_v  odom_v  steer  | front  left  right | agent_hz', flush=True)

    def on_src(self, name):
        self.last[name] = time.monotonic()
        if name == 'drive':
            self.n_drive += 1

    def on_pose(self, m):
        q = m.pose.orientation
        self.pose = (m.pose.position.x, m.pose.position.y, 2.0 * np.arctan2(q.z, q.w))
        self.pose_t, self.pose_ok = time.monotonic(), m.header.frame_id == 'map'

    def on_cmd(self, m):
        self.cmd = (m.drive.speed, m.drive.steering_angle)

    def on_odom(self, m):
        self.odom_v = m.twist.twist.linear.x

    def on_scan(self, m):
        r = np.asarray(m.ranges, dtype=np.float32)
        a = m.angle_min + np.arange(len(r)) * m.angle_increment
        r = np.where(np.isfinite(r) & (r > 0.05), r, np.inf)
        deg = np.degrees(a)

        def mn(mask):
            v = r[mask]
            return float(v.min()) if v.size and np.isfinite(v.min()) else np.nan
        self.dist = (mn(np.abs(deg) < 30), mn((deg >= 30) & (deg <= 100)), mn((deg <= -30) & (deg >= -100)))

    def show(self):
        now = time.monotonic()
        fresh = {k: v is not None and now - v < MUX_TIMEOUT for k, v in self.last.items()}
        mode = 'MANUAL' if fresh['teleop'] else 'AUTO' if fresh['drive'] else 'IDLE'
        hz = self.n_drive / max(now - self.last_show, 1e-3)
        self.n_drive, self.last_show = 0, now
        v, s = self.cmd if self.cmd else (np.nan, np.nan)
        ov = self.odom_v if self.odom_v is not None else np.nan
        f, l, r = self.dist
        warn = '!' if f < 0.5 else ' '
        print(f'{now - self.t0:6.1f}  {mode:6s}  {v:5.2f}  {ov:5.2f}  {s:+.3f} | {f:5.2f}{warn}{l:5.2f} {r:5.2f} | {hz:4.0f}',
              flush=True)
        if self.line is not None and (self.odom_v is None or abs(self.odom_v) < 0.1):
            if self.pose is None or not self.pose_ok or now - (self.pose_t or -1e9) > 1.0:
                print('        PLACE    pose: LOST / searching', flush=True)
            else:
                try:
                    print('        ' + place_text(self.line, self.pose, self.target, self.td, self.tyaw), flush=True)
                except Exception as e:    # noqa: BLE001
                    print(f'        PLACE    error {e!r}', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default=os.environ.get('AGENT_YAML', ''), help='agent yaml (its course npz has the race line)')
    ap.add_argument('--target', type=float, default=None, help='start point s along the race line [m]')
    ap.add_argument('--target_d', type=float, default=0.0, help='wanted offset from the race line [m], + = left (e.g. -0.33)')
    ap.add_argument('--target_yaw', type=float, default=0.0, help='wanted heading against the line tangent [deg], + = left (e.g. -8)')
    a, _ = ap.parse_known_args()
    rclpy.init()
    n = LiveStatus(load_line(a.config), a.target, a.target_d, a.target_yaw)
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
