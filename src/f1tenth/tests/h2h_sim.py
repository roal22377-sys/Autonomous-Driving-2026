'''
Test helpers for utils/h2h (no ROS): a LiDAR ray caster on the course map with box obstacles (UST-10LX layout:
1081 beams from -135 deg in 0.25 deg steps) and a kinematic closed loop in which the ego follows the H2H path.
'''
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # src/f1tenth
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from utils.preview import TrackPreview, DEFAULT as PV_DEFAULT  # noqa: E402

COURSE = os.path.join(ROOT, 'installation/maps_real/Qualify1202_l1207.npz')
ANGLE_MIN, INC, NB = -0.75 * np.pi, np.radians(0.25), 1081
LASER_X = 0.13
SHIFT = 0.13 - 0.17           # base_link -> preview reference (CarPreview.shift = laser_x - lidar_pos_offset)
EGO_RECT = (-0.25, 0.30, 0.15)  # ego footprint around the reference point: u in [-0.25, 0.30], |v| <= 0.15


def angles():
    return ANGLE_MIN + np.arange(NB) * INC


def make_tp(course=COURSE):
    z = np.load(course)
    return TrackPreview(np.asarray(z['raceline'], float), dict(PV_DEFAULT, enabled=True))


def cast(cmap, lx, ly, yaw, boxes=(), noise=0.0, rng=None, r_max=10.0):
    '''ranges of the 1081 beams from the laser pose; boxes: (cx, cy, yaw, length, width)'''
    a = yaw + angles()
    ca, sa = np.cos(a), np.sin(a)
    t = np.zeros(NB)
    alive = np.ones(NB, bool)
    for _ in range(1500):
        k = np.flatnonzero(alive)
        if not len(k):
            break
        e = cmap.dist(lx + t[k] * ca[k], ly + t[k] * sa[k])
        hit = e <= 0.0
        t[k] = np.where(hit, t[k], t[k] + np.maximum(e - 0.036, 0.015))
        alive[k] = ~hit & (t[k] < r_max)
    r = np.where(t < r_max, t, np.inf)
    for cx, cy, by, bl, bw in boxes:
        cb, sb = np.cos(by), np.sin(by)
        ox, oy = lx - cx, ly - cy
        px, py = cb * ox + sb * oy, -sb * ox + cb * oy            # ray origin in the box frame
        dx, dy = cb * ca + sb * sa, -sb * ca + cb * sa
        with np.errstate(divide='ignore', invalid='ignore'):
            t1x, t2x = (-bl / 2 - px) / dx, (bl / 2 - px) / dx
            t1y, t2y = (-bw / 2 - py) / dy, (bw / 2 - py) / dy
        tin = np.maximum(np.minimum(t1x, t2x), np.minimum(t1y, t2y))
        tout = np.minimum(np.maximum(t1x, t2x), np.maximum(t1y, t2y))
        hit = (tin <= tout) & (tin > 0)
        r = np.where(hit & (tin < r), tin, r)
    if noise > 0:
        rng = rng or np.random.default_rng(0)
        r = r + rng.normal(0, noise, NB)
    return r


def rect_pts(cx, cy, yaw, u0, u1, hw, n=8):
    '''points on a rectangle's outline (u along yaw from u0 to u1, half width hw)'''
    u = np.linspace(u0, u1, n)
    v = np.linspace(-hw, hw, max(n // 2, 3))
    U = np.r_[u, u, np.full_like(v, u0), np.full_like(v, u1)]
    V = np.r_[np.full_like(u, -hw), np.full_like(u, hw), v, v]
    c, s = np.cos(yaw), np.sin(yaw)
    return cx + c * U - s * V, cy + s * U + c * V


def rect_dist(px, py, cx, cy, yaw, bl, bw):
    '''distance of points to a rectangle (0 inside)'''
    c, s = np.cos(yaw), np.sin(yaw)
    u, v = c * (px - cx) + s * (py - cy), -s * (px - cx) + c * (py - cy)
    du, dv = np.maximum(np.abs(u) - bl / 2, 0), np.maximum(np.abs(v) - bw / 2, 0)
    return np.hypot(du, dv)


class ClosedLoop:
    '''ego on the race line frame (s, d, v) that follows the H2H path (lateral first-order lag tau) at the
    preview's speed (modified features) and, if active, the hard cap; boxes move along the line (s, d, v, size).'''

    def __init__(self, h2h, tp, lf, s0, v0, d0=0.0, tau=0.25, a_acc=3.0, a_brake=4.0, cap=8.0, noise=0.01, seed=0,
                 yaw_jitter=0.0, xy_jitter=0.0):
        self.h, self.tp, self.lf = h2h, tp, lf
        self.s, self.d, self.v = float(s0), float(d0), float(v0)
        self.tau, self.a_acc, self.a_brake, self.cap = tau, a_acc, a_brake, cap
        self.noise, self.rng = noise, np.random.default_rng(seed)
        self.yaw_jitter, self.xy_jitter = yaw_jitter, xy_jitter
        self.t = 0.0
        self.dd = 0.0                    # d(d)/ds of the ego's lateral motion (heading relative to the line)
        self.hint = int(lf.index(self.s))
        self.log = []

    def pose(self):
        lf = self.lf
        x, y = lf.xy_at(self.s, self.d)
        x2, y2 = lf.xy_at(self.s + 0.1, self.d + self.dd * 0.1)
        yaw = float(np.arctan2(y2 - y, x2 - x))
        return float(x), float(y), yaw

    def step(self, boxes, dt=0.025):
        '''boxes: list of dicts s, d, v, size (moved here). -> log row'''
        lf, h = self.lf, self.h
        for b in boxes:
            b['s'] = (b['s'] + b['v'] * dt) % lf.L
        rx, ry, yaw = self.pose()                       # reference point (CG) pose
        bx, by = rx - SHIFT * np.cos(yaw), ry - SHIFT * np.sin(yaw)
        lx, ly = bx + LASER_X * np.cos(yaw), by + LASER_X * np.sin(yaw)
        bxs = []
        for b in boxes:
            cx, cy = lf.xy_at(b['s'], b['d'])
            cx2, cy2 = lf.xy_at(b['s'] + 0.1, b['d'])
            bxs.append((float(cx), float(cy), float(np.arctan2(cy2 - cy, cx2 - cx)), b['size'], b['size']))
        r = cast(h.cmap, lx, ly, yaw, bxs, self.noise, self.rng)
        jy = self.rng.normal(0, self.yaw_jitter) if self.yaw_jitter else 0.0
        jx = self.rng.normal(0, self.xy_jitter, 2) if self.xy_jitter else np.zeros(2)
        h.detect(r, angles(), (bx + jx[0], by + jx[1], yaw + jy), self.t)
        ref = (rx, ry, yaw)
        feat = self.tp.features(rx, ry, yaw, self.cap, True, hint=self.hint)
        self.hint = self.tp.last_i
        f2 = h.step(feat, self.tp, self.hint, ref, self.v, self.t)
        res = h.res
        # lateral: toward the path offset a little ahead (the policy follows the modified preview)
        path = res['path'] if h.active else None
        d_tgt = float(h.spl.offset(lf, path, self.s + 0.3)) if path is not None else 0.0
        d_new = self.d + (d_tgt - self.d) * min(dt / self.tau, 1.0)
        self.dd = (d_new - self.d) / max(self.v * dt, 1e-3)
        self.d = d_new
        v_tgt = min(float(f2[10]), self.cap)
        if h.active and h.v_cap is not None:
            v_tgt = min(v_tgt, h.v_cap)
        dv = np.clip(v_tgt - self.v, -self.a_brake * dt, self.a_acc * dt)
        self.v = max(self.v + dv, 0.0)
        self.s = (self.s + self.v * dt) % lf.L
        self.t += dt
        # clearances (ego footprint at the new pose)
        rx, ry, yaw = self.pose()
        px, py = rect_pts(rx, ry, yaw, EGO_RECT[0], EGO_RECT[1], EGO_RECT[2])
        wall = float(h.cmap.dist(px, py).min())
        bmin = min([float(rect_dist(px, py, *bb).min()) for bb in bxs] or [np.inf])
        row = dict(t=self.t, s=self.s, d=self.d, v=self.v, mode=res['mode'], v_cap=h.v_cap, wall=wall, box=bmin,
                   gaps=[float(lf.gap(b['s'], self.s)) for b in boxes], ntr=len(h.trk.tracks),
                   valid=None if res['plan'] is None else res['plan']['valid'], reason=res['reason'],
                   kind=(h.row or {}).get('opp_kind'), opp_vs=(h.row or {}).get('opp_vs'))
        self.log.append(row)
        return row
