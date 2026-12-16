'''(12/14, debate_1214 r05-r09, agreed with GPT-6.2-astra) stale-command watchdog on the car.

Problem (runs 1522 / 1703): when the agent stops publishing /drive (PC shutdown killed it; localization re-search returned
without publishing for 1.1-1.3 s) the mux stops forwarding but the VESC keeps executing the LAST command until its own
timeout (~1 s) -> the car drove into the wall at 4.6 m/s straight / 2.4 m/s at full lock.

This node publishes on `watchdog` (mux priority 50: above navigation 10, below teleop 100) ONLY when tripped:
- armed: a fresh /drive arrived and teleop is not active.
- trip: armed and no /drive for TRIP_S (0.15 s). Output: the last mux-applied speed ramped toward 0 at DEC (4 m/s^2,
  DEC_LOW 3 below V_LOW 2.5 m/s), steering held at the last applied value; unwound to 0 once stopped.
- first trip, automatic resume only when ALL hold continuously for RESUME_S (0.3 s): fresh /drive (gaps < 0.1 s), localization
  valid (loc_pose frame 'map') and facing forward along the race line (|heading error| < 60 deg), |odom speed| < 1.0 m/s,
  teleop not active. Handover is rate-limited from the watchdog's own output at SLEW_UP (6 m/s^2) until it reaches the agent
  command, then the watchdog goes silent (the mux returns to navigation).
- a second trip within LATCH_S (10 s) of a resume -> latched at 0 until a teleop command is seen (press s, then r).
  (12/16) NOT in race mode (agent yaml race_mode: true): after the start nobody may press a key, so a second trip is handled
  like the first (ramp to 0, automatic resume only under ALL the resume conditions above). Every other condition is unchanged.
- (12/16 21:00, run 2002 P26) QUICK RESUME: when the agent's /drive comes back after a SHORT silence (<= QUICK_MAX_S since
  its last message before the trip) and QUICK_N messages in a row arrive with gaps < FRESH_GAP_S, the handover starts at once:
  steering from the agent (already from its first message back), speed from the watchdog's own ramped value up at SLEW_UP. No localization / odom-speed condition
  (the agent handles a lost pose itself: lost cap, race-mode hold). Run 2002 t 124: one 0.217 s /drive gap (CPU) tripped
  the watchdog, the agent was back at once, but the old rule waited for |v| < 1.0 m/s -> the stale steering +0.38 was held
  0.8 s more in the left loop -> inside wall. A quick resume does not count toward the latch. Long stalls: unchanged.
Teleop (s) always overrides (priority 100). The pure logic (WatchdogLogic) has no ROS dependency (offline replay tests).
(12/17 Codex r191 #3) RACE CONFIG: tools/drive_session.sh starts bringup with use_agent:=false and the agent separately; bringup
gave the watchdog its DEFAULT agent_config (config/agent.yaml: no race_mode, no course) -> race = False, latch = True, no heading
check: a double trip latched the car at 0 for the rest of the race (nobody may press a key). drive_session.sh now passes the
selected agent yaml (agent_config:=...); read_agent_cfg() below is the one place that reads it (unit test tools/test_watchdog_race.py).
(12/17 Codex r191 #3) HANDOVER RELEASE: the mux keeps the watchdog input (priority 50) for its 0.2 s timeout after the last
watchdog message, so the agent's /drive (a new H2H STOP, a steering correction) stayed masked 0.2 s after every handover. When
the watchdog goes silent (handover done, or teleop took the car) it now publishes a std_msgs/Header (frame_id 'watchdog') on
`release_topic` (default watchdog_release); the rebuilt ackermann_mux (handoff_release_topic) then treats the watchdog input as
expired at once. Any later watchdog message takes the car again immediately. Old mux binary: the message is ignored (= old 0.2 s).'''
import math

TRIP_S, RESUME_S, FRESH_GAP_S, LATCH_S = 0.15, 0.30, 0.10, 10.0
DEC, DEC_LOW, V_LOW, SLEW_UP = 4.0, 3.0, 2.5, 6.0
V_RESUME, HEAD_MAX_DEG, TELEOP_S = 1.0, 60.0, 0.25
QUICK_MAX_S, QUICK_N = 0.6, 2       # (12/16 21:00) quick resume after a short /drive silence (see above)


class WatchdogLogic:
  def __init__(self, line_xy=None, latch=True):
    self.line = line_xy                  # race line (N, 2) for the forward check, None = skip the heading test
    self.latch = bool(latch)             # (12/16) False in race mode: no latch after a second trip
    self.last_drive_t = None             # last /drive (agent) message time
    self.drive_cmd = (0.0, 0.0)          # last agent command (speed, steer)
    self.applied = (0.0, 0.0)            # last mux output (what the VESC got)
    self.last_teleop_t = None
    self.loc_ok_since = None             # start of the current valid + forward localization stretch
    self.fresh_since = None              # start of the current stretch of fresh /drive (gaps < FRESH_GAP_S)
    self.odom_v = 0.0
    self.state = 'idle'                  # idle | armed | tripped | handover | latched
    self.out = (0.0, 0.0)                # watchdog output while active
    self.resumed_t = None
    self.trips = 0
    self.trip_last_drive = None          # last /drive time before the current trip
    self.back_n, self.back_t0 = 0, None  # /drive messages in a row since the trip (gaps < FRESH_GAP_S), first one's time
    self.quick = False                   # the current handover is a quick resume
    self.n_quick = 0
    self.last_quick = None               # (silence [s], time) of the last quick resume (for the log)

  # ---------------------------------------------------------------- inputs
  def on_drive(self, t, speed, steer):
    if self.last_drive_t is None or t - self.last_drive_t > FRESH_GAP_S:
      self.fresh_since = t
    if self.state == 'tripped':          # the agent talks again: count the messages in a row
      if self.back_n == 0 or t - self.last_drive_t > FRESH_GAP_S:
        self.back_n, self.back_t0 = 1, t
      else:
        self.back_n += 1
    self.last_drive_t, self.drive_cmd = t, (float(speed), float(steer))

  def on_applied(self, t, speed, steer):
    self.applied = (float(speed), float(steer))

  def on_teleop(self, t):
    self.last_teleop_t = t

  def on_odom(self, t, v):
    self.odom_v = float(v)

  def on_loc(self, t, x, y, yaw, valid):
    ok = bool(valid) and all(map(math.isfinite, (x, y, yaw))) and self._forward(x, y, yaw)
    if not ok:
      self.loc_ok_since = None
    elif self.loc_ok_since is None:
      self.loc_ok_since = t

  def _forward(self, x, y, yaw):
    if self.line is None:
      return True
    best, bi = None, 0
    n = len(self.line)
    for i in range(n):                   # small line (~600 points): plain loop, called at the scan rate
      dx, dy = self.line[i][0] - x, self.line[i][1] - y
      d = dx * dx + dy * dy
      if best is None or d < best:
        best, bi = d, i
    a, b = self.line[(bi - 1) % n], self.line[(bi + 1) % n]
    tang = math.atan2(b[1] - a[1], b[0] - a[0])
    err = math.degrees(abs(math.atan2(math.sin(yaw - tang), math.cos(yaw - tang))))
    return err < HEAD_MAX_DEG

  # ---------------------------------------------------------------- tick (40 Hz)
  def tick(self, t, dt):
    '''returns (speed, steer) to publish on `watchdog`, or None = stay silent'''
    teleop = self.last_teleop_t is not None and t - self.last_teleop_t < TELEOP_S
    fresh = self.last_drive_t is not None and t - self.last_drive_t < TRIP_S
    if teleop:                                   # the operator has the car: reset (also clears a latch)
      self.state, self.resumed_t = 'idle', None
      return None
    if self.state == 'idle':
      if fresh:
        self.state = 'armed'
      return None
    if self.state == 'armed':
      if fresh:
        return None
      self.trips += 1
      latch = self.latch and self.resumed_t is not None and t - self.resumed_t < LATCH_S     # second trip soon after a resume
      self.state = 'latched' if latch else 'tripped'
      self.out = self.applied
      self.trip_last_drive, self.back_n, self.back_t0, self.quick = self.last_drive_t, 0, None, False
    if self.state == 'latched':
      self.out = (self._ramp(self.out[0], dt), self.out[1] if self.out[0] > 0.05 else 0.0)
      return self.out
    if self.state == 'tripped':
      self.out = (self._ramp(self.out[0], dt), self.out[1] if self.out[0] > 0.05 else 0.0)
      back = (fresh and self.back_n >= 1 and self.back_t0 is not None and self.trip_last_drive is not None
              and self.back_t0 - self.trip_last_drive <= QUICK_MAX_S)
      if back:                                   # the agent is back after a short silence: its steering at once (speed: below)
        self.out = (self.out[0], self.drive_cmd[1])
      ok = (fresh and self.fresh_since is not None and t - self.fresh_since >= RESUME_S
            and self.loc_ok_since is not None and t - self.loc_ok_since >= RESUME_S
            and abs(self.odom_v) < V_RESUME)
      quick = back and self.back_n >= QUICK_N
      if quick and not ok:
        self.quick, self.n_quick = True, self.n_quick + 1
        self.last_quick = (self.back_t0 - self.trip_last_drive, t)
      if ok or quick:
        self.state = 'handover'
      else:
        return self.out
    if self.state == 'handover':
      if not fresh:                              # lost again during the handover: trip (latch rule applies)
        self.state = 'armed'
        return self.tick(t, dt)
      target, steer = self.drive_cmd
      sp = min(target, self.out[0] + SLEW_UP * dt) if target > self.out[0] else target
      self.out = (sp, steer)
      if sp >= target - 1e-6:
        self.state = 'armed'
        if not self.quick:                       # a quick resume (short silence) does not arm the latch
          self.resumed_t = t
        self.quick = False
      return self.out
    return None

  @staticmethod
  def _ramp(v, dt):
    if v <= 0.0:
      return 0.0
    return max(0.0, v - (DEC_LOW if v < V_LOW else DEC) * dt)


def read_agent_cfg(cfg, course=''):
  '''(12/17 r191 #3) (race_mode, course path or None, notes) from an agent yaml (agent_node.ros__parameters). The course is
  resolved like the agent (relative to the working directory), else relative to any parent of the yaml that holds the path.
  No ROS dependency (tools/test_watchdog_race.py).'''
  import os
  import yaml
  notes = []
  race, prm = False, {}
  if cfg:
    try:
      prm = (yaml.safe_load(open(cfg)) or {}).get('agent_node', {}).get('ros__parameters', {}) or {}
      race = bool(prm.get('race_mode', False))
    except Exception as e:               # noqa: BLE001
      notes.append(f'race_mode not read from {cfg!r}: {e!r}')
  else:
    notes.append('no agent_config given')
  course = course or prm.get('course', '') or ''
  path = None
  if course:
    cands = [course] if os.path.isabs(course) else [os.path.join(os.getcwd(), course)]
    d = os.path.dirname(os.path.abspath(cfg)) if cfg else ''
    while d and d != os.path.dirname(d):
      cands.append(os.path.join(d, course)); d = os.path.dirname(d)
    path = next((c for c in cands if os.path.isfile(c)), None)
    if path is None:
      notes.append(f'course {course!r} not found')
  return race, path, notes


def main(args=None):
  import numpy as np
  import rclpy
  from rclpy.node import Node
  from ackermann_msgs.msg import AckermannDriveStamped
  from geometry_msgs.msg import PoseStamped
  from nav_msgs.msg import Odometry

  class DriveWatchdog(Node):
    def __init__(self):
      super().__init__('drive_watchdog')
      # the race line of the agent's course (forward check): agent_config yaml -> agent_node.ros__parameters.course, resolved
      # like the agent (relative to the working directory), else relative to any parent of the yaml that holds the path
      cfg = self.declare_parameter('agent_config', '').value
      course = self.declare_parameter('course', '').value
      rel_topic = self.declare_parameter('release_topic', 'watchdog_release').value   # (12/17) '' = off
      race, path, notes = read_agent_cfg(cfg, course)
      for n_ in notes:
        self.get_logger().warn(f'[watchdog] {n_}')
      line = None
      if path is not None:
        try:
          line = np.load(path, allow_pickle=True)['raceline'][:, :2].astype(float).tolist()
          self.get_logger().info(f'[watchdog] race line {path} ({len(line)} points)')
        except Exception as e:           # no line: heading test off (resume still needs a valid localization)
          self.get_logger().warn(f'[watchdog] no race line for the heading check ({path!r}: {e})')
      else:
        self.get_logger().warn('[watchdog] no race line: heading check OFF')
      self.L = WatchdogLogic(line, latch=not race)
      self.get_logger().warn(f'[watchdog] agent_config {cfg!r}: ' + (
          'RACE MODE: no latch after a second trip (all resume conditions unchanged)' if race else
          'NOT race mode: a second trip within 10 s of a resume LATCHES at 0 until a teleop key'))
      from std_msgs.msg import Header
      self.rel_pub = self.create_publisher(Header, rel_topic, 10) if rel_topic else None
      self.rel_n, self.was_out = 0, False
      self.pub = self.create_publisher(AckermannDriveStamped, 'watchdog', 10)
      now = lambda: self.get_clock().now().nanoseconds * 1e-9
      self.now = now
      self.create_subscription(AckermannDriveStamped, 'drive', lambda m: self.L.on_drive(now(), m.drive.speed, m.drive.steering_angle), 10)
      self.create_subscription(AckermannDriveStamped, 'ackermann_cmd', lambda m: self.L.on_applied(now(), m.drive.speed, m.drive.steering_angle), 10)
      self.create_subscription(AckermannDriveStamped, 'teleop', lambda m: self.L.on_teleop(now()), 10)
      self.create_subscription(Odometry, 'odom', lambda m: self.L.on_odom(now(), m.twist.twist.linear.x), 10)

      def loc(m):
        q = m.pose.orientation
        self.L.on_loc(now(), m.pose.position.x, m.pose.position.y, 2 * math.atan2(q.z, q.w), m.header.frame_id == 'map')
      self.create_subscription(PoseStamped, 'loc_pose', loc, 10)
      self.prev_state = None
      self.dt = 0.025
      self.create_timer(self.dt, self.tick)

    def tick(self):
      out = self.L.tick(self.now(), self.dt)
      if self.L.state != self.prev_state:
        q_ = self.L.last_quick
        extra = (f'; QUICK resume: /drive back after {q_[0]:.2f} s ({self.L.n_quick} so far)'
                 if self.L.state == 'handover' and self.L.quick and q_ is not None else '')
        self.get_logger().warn(f'[watchdog] {self.prev_state} -> {self.L.state} (trips {self.L.trips}){extra}')
        self.prev_state = self.L.state
      if out is not None:
        m = AckermannDriveStamped()
        m.header.stamp = self.get_clock().now().to_msg()
        m.drive.speed, m.drive.steering_angle = float(out[0]), float(out[1])
        self.pub.publish(m)
      # (12/17 r191 #3) silent from now on (handover finished this tick, or teleop / idle): release the mux input at once
      # instead of masking the agent for the mux timeout (0.2 s)
      silent_now = out is None or self.L.state in ('armed', 'idle')
      if silent_now and (self.was_out or out is not None) and self.rel_pub is not None:
        from std_msgs.msg import Header
        h = Header()
        h.stamp = self.get_clock().now().to_msg()
        h.frame_id = 'watchdog'
        self.rel_pub.publish(h)
        self.rel_n += 1
        self.get_logger().info(f'[watchdog] released the mux input ({self.rel_n})')
      self.was_out = out is not None and not silent_now

  rclpy.init(args=args)
  n = DriveWatchdog()
  try:
    rclpy.spin(n)
  finally:
    n.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
  main()
