'''
(12/17 Codex r195 section 3) wheel-spike throttle shaping at the hairpin exit (rear wheel slip before the S1 wall approach).

The rear wheels spin up 360-410 ms before the grip guard's R rule fires on the bad passes (0240 L6/L7/L9/L11; L8 fault 4): a raw
/odom wheel jump >= 0.20 m/s between consecutive messages (header dt 0.013-0.030 s) at 1.0-2.7 m/s. Trigger once per pass in the
station window right after full left lock, while the last transmitted command is >= 0.5 m/s above the pre-spike wheel; then the
speed command rises at most `rate` (2 m/s^2 for 0.08 s, up to 6 m/s^2 at 0.24 s) from the last transmitted command, never below
wheel + 0.10. Ends after 0.24 s or at the window end. Car-speed units throughout. Used by agent_node.py (param slip_shape) and the
log replay tools/test_slip_shape.py (same code).
'''
import numpy as np


class SlipShaper:
  def __init__(self, win=(8.8, 9.8), end_s=10.6, steer_th=0.43, steer_win=0.35, age_max=0.06, margin=0.50, dur=0.24,
               dt_lo=0.013, dt_hi=0.030, jump=0.20, w_lo=1.0, w_hi=2.7, floor_dv=0.10, rate_t=(0.0, 0.08, 0.24),
               rate_v=(2.0, 2.0, 6.0)):
    self.win, self.end_s, self.steer_th, self.steer_win = (float(win[0]), float(win[1])), float(end_s), steer_th, steer_win
    self.age_max, self.margin, self.dur = age_max, margin, dur
    self.dt_lo, self.dt_hi, self.jump, self.w_lo, self.w_hi = dt_lo, dt_hi, jump, w_lo, w_hi
    self.floor_dv, self.rate_t, self.rate_v = floor_dv, rate_t, rate_v
    self.prev_odom = None          # (header stamp, wheel) of the last raw /odom message
    self.spike = None              # (monotonic time, pre-spike wheel, jump)
    self.steer_t = None            # monotonic time the steering was last >= steer_th
    self.ep = None                 # active episode: dict(t0, s0, spike_age, pre_w, n, cut_max)
    self.fired = False             # this pass already triggered
    self.n_trig, self.n_steps, self.last = 0, 0, None

  @staticmethod
  def from_params(win_txt, **kw):
    q = [float(x) for x in str(win_txt).split(':')]
    return SlipShaper(win=(q[0], q[1]), end_s=q[2] if len(q) > 2 else q[1] + 0.8, **kw)

  def odom(self, stamp, wheel, mono):
    '''every raw /odom message: header stamp [s], wheel speed [m/s], receive time (monotonic)'''
    wheel = float(wheel)
    p = self.prev_odom
    if p is not None:
      dt = float(stamp) - p[0]
      if self.dt_lo <= dt <= self.dt_hi and wheel - p[1] >= self.jump and self.w_lo <= p[1] <= self.w_hi:
        self.spike = (float(mono), p[1], wheel - p[1])
    self.prev_odom = (float(stamp), wheel)

  def steer(self, mono, steer):
    '''every transmitted command: steering [rad] (+ = left)'''
    if float(steer) >= self.steer_th:
      self.steer_t = float(mono)

  def step(self, mono, s, u, wheel, prev_sent, dt, clear, chain=False):
    '''one speed command [car m/s] at station s -> (limited command, row or None). clear = solo / GB (agent_node ruleClear).
    prev_sent = the last transmitted speed; chain = True (shadow mode / open-loop replay): after the first step the rise runs
    from this shaper's own last output (what would have been sent), not from the unshaped transmitted command'''
    mono, s, u, wheel = float(mono), float(s), float(u), abs(float(wheel))
    if s < self.win[0] - 1.0 or s > self.end_s + 1.0:
      self.fired = False                            # a new pass
    if self.ep is not None:
      age = mono - self.ep['t0']
      if not clear or age > self.dur or s > self.end_s or s < self.win[0] - 0.5 or prev_sent is None:
        self.last, self.ep = dict(self.ep, end=('not clear' if not clear else 'time' if age > self.dur else 'station'),
                                  age=age), None
        return u, None
      rate = float(np.interp(age, self.rate_t, self.rate_v))
      p_ = self.ep['prev_out'] if chain and self.ep.get('prev_out') is not None else float(prev_sent)
      lim = max(wheel + self.floor_dv, p_ + rate * max(float(dt), 0.0))
      out = min(u, lim)
      self.ep['prev_out'] = out
      self.ep['n'] += 1
      self.ep['cut_max'] = max(self.ep['cut_max'], u - out)
      self.n_steps += 1
      return out, dict(age=age, rate=rate, lim=lim, u=u, out=out, wheel=wheel, s=s)
    sp = self.spike
    if (clear and not self.fired and sp is not None and self.win[0] <= s <= self.win[1] and mono - sp[0] <= self.age_max
            and prev_sent is not None and float(prev_sent) >= sp[1] + self.margin
            and self.steer_t is not None and mono - self.steer_t <= self.steer_win):
      self.fired = True
      self.n_trig += 1
      self.ep = dict(t0=mono, s0=s, spike_age=mono - sp[0], pre_w=sp[1], jump=sp[2], prev0=float(prev_sent), n=0, cut_max=0.0,
                     prev_out=None)
      return self.step(mono, s, u, wheel, prev_sent, dt, clear, chain)
    return u, None

  def cancel(self, why):
    if self.ep is not None:
      self.last, self.ep = dict(self.ep, end=why), None
