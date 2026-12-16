'''(12/17 01:20, lab 5060) the car node's VESC brake shaper (agent_node vescShape, car-next 439dd3cc / P32) for a batched torch sim.
Same rule as the node (outermost stage on every /drive message), state per env. Lab copy in use: ad_h2h15 b10ed70a utils/gpu_sim.py
GpuF1Env._vesc_shape (--set vesc_shape=1 vesc_shape_hist=1 vesc_shape_cost=0.2 rev_cost=1.0), runs 244+ on the 5060.

Rule (only while the WHEEL speed vw - odometry incl. braking slip - is in [0.15, 4.5)):
  base = min(previous SENT command, vw + 0.1)               (the drive part above the wheels is cut at once)
  a brake starts when cmd < base - 1e-3 and the previous sent command was not braking (sent < vw - 0.05; re-armed when the sent
  command rose 0.15 above its lowest value during the brake)
  for 0.3 s after the start:  sent >= max(min(base, vw - 0.7), base - 0.3)        (<= 0.7 below the wheels, <= 0.3 per message)
  afterwards:                 sent >= base - r dt, r = 9 (vw >= 3) / 3 (vw < 3) / 2 (vw < 1) m/s^2, dt = message gap clamped [5, 50] ms
  crawl hold: vw < 1 and within 0.4 s after braking the command may rise at most to max(previous sent, vw + 0.2)
Held steps (no message) keep the last sent command and do not touch the state.

Use (one instance per env batch, after your slew / brake-onset / kick stages, before the delay queue):
    shp = VescShaper(N, device)
    sent = shp(cmd_speed, wheel_speed, now, hold)        # all [N] tensors (now = episode clock [s], hold = bool)
    shp.reset(idx)                                        # on episode reset; shp.start_moving(idx, v0) for moving starts
    lift = shp.dv                                         # [N] sent - requested (>= 0) for a cost / the lift share
Car facts (NEWS 01:25 / 01:35): the shaper changes 7-15 % of 675's zone commands on the car (mostly s11-12.5, s14-15.5, mean +0.12-0.25,
max +0.5-0.9 m/s). Lab sim, 675@50M, REAL_p50: 7.0 % of zone steps lifted, mean +0.36 m/s, ~1 policy drive->brake reversal (< 4 m/s,
request > 0.7 below the wheels within 0.3 s of a drive command) per lap.
'''
import torch


class VescShaper:
    def __init__(self, n, device, vmax=4.5, on_err=0.7, step=0.3, on_t=0.3, rate_mid=9.0, low_v=3.0, rate_low=3.0, crawl_v=1.0,
                 crawl_rate=2.0, crawl_hold=0.4, dtype=torch.float64):
        self.p = dict(vmax=vmax, on_err=on_err, step=step, on_t=on_t, rate_mid=rate_mid, low_v=low_v, rate_low=rate_low, crawl_v=crawl_v,
                      crawl_rate=crawl_rate, crawl_hold=crawl_hold)
        z = lambda: torch.zeros(n, dtype=dtype, device=device)          # noqa: E731
        b = lambda: torch.zeros(n, dtype=torch.bool, device=device)     # noqa: E731
        self.has, self.prev, self.braking, self.lo = b(), z(), b(), z()
        self.on_t, self.brk_t, self.t = z() - 1e3, z() - 1e3, z() - 1e3
        self.dv = z()

    def reset(self, idx):
        self.has[idx], self.braking[idx] = False, False
        self.prev[idx], self.lo[idx], self.dv[idx] = 0.0, 0.0, 0.0
        self.on_t[idx], self.brk_t[idx], self.t[idx] = -1e3, -1e3, -1e3

    def start_moving(self, idx, v0):
        self.prev[idx], self.lo[idx], self.has[idx] = v0, v0, True

    def __call__(self, cmd, vw, now, hold):
        P = self.p
        act = ~hold
        has = self.has
        prev = torch.where(has, self.prev, cmd)
        dt = torch.clamp(now - self.t, 0.005, 0.05)
        band = has & (vw >= 0.15) & (vw < P['vmax'])
        base = torch.minimum(prev, vw + 0.1)
        req = band & (cmd < base - 1e-3)
        on_t = torch.where(req & ~self.braking, now, self.on_t)
        on_ = (now - on_t) < P['on_t']
        crawl = vw < P['crawl_v']
        r = torch.where(vw >= P['low_v'], torch.full_like(vw, P['rate_mid']), torch.full_like(vw, P['rate_low']))
        r = torch.where(on_, torch.zeros_like(r), r)
        r = torch.where(crawl, torch.where(r > 0, torch.clamp(r, max=P['crawl_rate']), torch.full_like(r, P['crawl_rate'])), r)
        lim = torch.where(r > 0, base - r * dt, torch.full_like(base, -1e9))
        lim = torch.where(on_, torch.maximum(lim, torch.maximum(torch.minimum(base, vw - P['on_err']), base - P['step'])), lim)
        out = torch.where(req & (cmd < lim), lim, cmd)
        ch = band & crawl & (out > torch.maximum(prev, vw + 0.2)) & ((now - self.brk_t) < P['crawl_hold'])
        out = torch.clamp(torch.where(ch, torch.maximum(prev, vw + 0.2), out), min=0.0)
        br = out < vw - 0.05
        cont = br & self.braking
        lo = torch.minimum(self.lo, out)
        rose = cont & (out > lo + 0.15)
        br = br & ~rose
        new_lo = torch.where(cont & ~rose, lo, out)
        self.on_t = torch.where(act, on_t, self.on_t)
        self.braking = torch.where(act, br, self.braking)
        self.brk_t = torch.where(act & br, now, self.brk_t)
        self.lo = torch.where(act, new_lo, self.lo)
        self.t = torch.where(act, now, self.t)
        out = torch.where(act, out, torch.where(has, self.prev, cmd))
        self.prev = torch.where(act, out, self.prev)
        self.has = self.has | act
        self.dv = torch.where(act, torch.clamp(out - cmd, min=0.0), torch.zeros_like(out))
        return out
