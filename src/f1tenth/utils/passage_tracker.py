'''
(12/16) SHORTCUT PASSAGE TRACKER, car side (plain Python / numpy, one car). docs/SHORTCUT_TRACKER_1216.md.

An optimized car-feasible trajectory through the shortcut (approach braking -> passage -> exit -> start straight) and a delay-aware tracker
that needs only what the car has: the localized pose, the wheel speed and its own command history.
  observer    single-track model (CB1 calibration) + fixed-gain correction from pose and wheel speed; estimates yaw rate, sideslip, wheel angle
  delay       one observer per candidate steering delay (4.5 .. 8 steps of 25 ms); the smallest decayed innovation cost gives the delay
  prediction  the state when a command sent now starts to act (the commands under way are known)
  steering    LQR around the trajectory, indexed by PROGRESS (not time) and scheduled over speed (standing starts inside the sector)
  speed       the trajectory's speed command; slower while off the trajectory
The same algorithm runs batched in the GPU simulator (ad_h2h15 utils/passage_tracker.py); tables = the same npz.
Angles in rad at the wheel (the model's linkage), commands in the policy's normalized steering [-1, 1].
'''
import json
import math

import numpy as np

LF, LR, HC, M_, G_ = .19, .15, .074, 3.74, 9.81
LWB = LF + LR
A_ACC, A_BRK, GAIN, FCB, FCD, LXB = 5.1, 5.3, 3.9, .4, .5, .2
DT = .025
PI2 = 2 * math.pi
# single-track model parameters (tables npz key 'model'): the simulator's CB1 calibration is the default
CB1 = dict(mu=.75, csf=4.718 * .75, csr=5.4562, I=.04712, rl=2.65, lock_l=.46, lock_r=.46, k_l=1.05, k_r=.90, delay=6.0, off=0.0, kb0=.195)


def wrap(a):
    return (a + math.pi) % PI2 - math.pi


class Model:
    def __init__(self, m=None):
        self.m = dict(CB1, **(m or {}))
        self.mu, self.csf, self.csr, self.I, self.rl, self.off, self.kb0 = (self.m[k] for k in ('mu', 'csf', 'csr', 'I', 'rl', 'off', 'kb0'))

    def link(self, x):
        '''normalized steering command -> wheel angle (calibrated linkage, trim offset)'''
        x = x + self.off
        left = x > 0
        a, k, lock = min(abs(x), 1.0), self.m['k_l' if left else 'k_r'], self.m['lock_l' if left else 'lock_r']
        return math.copysign(lock * a * (k + (1 - k) * a * a), x) if x else 0.0

    def unlink(self, d):
        '''wheel angle -> normalized steering command'''
        left = d > 0
        k, lock = self.m['k_l' if left else 'k_r'], self.m['lock_l' if left else 'lock_r']
        r = min(abs(d) / lock, 1.0)
        x = r
        for _ in range(6):
            x = min(max(x - (x * (k + (1 - k) * x * x) - r) / max(k + 3 * (1 - k) * x * x, 1e-3), 0.0), 1.0)
        return min(max((math.copysign(x, d) if d else 0.0) - self.off, -1.0), 1.0)

    def _dyn(self, d, V, psi, r, b, sv, a, cb=math.cos, sn=math.sin):
        mu = self.mu
        al = A_BRK if a < 0 else A_ACC
        uac = al * 7.319 / V if V > 7.319 else al
        a = 0.0 if (V >= 8 and a >= 0) else min(max(a, -al), uac)
        Vs = max(V, .5)
        ah = a * HC * (LXB if a < 0 else 1.0)
        ffm, Fzr = mu * M_ * (G_ * LR - ah) / LWB, M_ * (G_ * LF + ah) / LWB
        Fyf = ffm * math.tanh(self.csf * (d - b - LF * r / Vs))
        frm = 1.15 * mu * Fzr
        Fxr = M_ * a * (FCB if a < 0 else FCD)
        frm = math.sqrt(max(frm * frm - Fxr * Fxr, 0.0) + (.1 * frm) ** 2)
        Fyr = frm * math.tanh(mu * self.csr * Fzr * (-b + LR * r / Vs) / frm)
        return (V * cb(psi + b), V * sn(psi + b), sv, a - (Fyf * sn(d - b) - Fyr * sn(b)) / M_, r, (LF * Fyf - LR * Fyr) / self.I, (Fyf + Fyr) / (M_ * Vs) - r)

    def step(self, X, steer, speed, vk=1.0):
        '''one 25 ms step of the state (x, y, wheel, v, yaw, yaw rate, sideslip): wheel target and speed target after their delays'''
        x, y, d, v, p, r, b = X
        sv = min(max(40 * (steer - d), -self.rl), self.rl)
        if v >= vk:
            _dyn = self._dyn
            a = GAIN * (speed - v)
            h = DT / 2
            k1 = _dyn(d, v, p, r, b, sv, a)
            k2 = _dyn(d + h * k1[2], v + h * k1[3], p + h * k1[4], r + h * k1[5], b + h * k1[6], sv, a)
            k3 = _dyn(d + h * k2[2], v + h * k2[3], p + h * k2[4], r + h * k2[5], b + h * k2[6], sv, a)
            k4 = _dyn(d + DT * k3[2], v + DT * k3[3], p + DT * k3[4], r + DT * k3[5], b + DT * k3[6], sv, a)
            return tuple(q + DT / 6 * (e1 + 2 * e2 + 2 * e3 + e4) for q, e1, e2, e3, e4 in zip(X, k1, k2, k3, k4))
        vv = max(v, 0.0)                                  # quasi-steady bicycle at low speed
        al = A_BRK if speed < vv - 1e-3 else A_ACC
        v1 = max(vv + min(max(GAIN * (speed - vv), -al), al) * DT, 0.0)
        vm = .5 * (vv + v1)
        d1 = d + DT * sv
        dm = .5 * (d + d1)

        def rf(w, q):
            return w * math.tan(q) / (LWB * (1 + (.040 + .27 * q * q) * w * w))

        def bf(w, q):
            return math.tan(q) * LR / LWB * (1 - (self.kb0 + .17 * q * q) * w * w)
        r = rf(vm, dm)
        c = p + .5 * r * DT + bf(vm, dm)
        return (x + vm * math.cos(c) * DT, y + vm * math.sin(c) * DT, d1, v1, p + r * DT, rf(v1, d1), bf(v1, d1))


class ScanLoc:
    '''scan-to-map pose refinement with the tracker's own prediction as the prior (the particle-filter pose of the car jitters by 7-8 deg in yaw
    and 5 cm, 12/15-16 logs; aligned scans + model: 0.8 deg, 1.7 cm per step, 100 % of 400 s of driving)'''
    def __init__(self, course_npz, laser=0.17, stride=3, rmax=8.0, dmax=.25, huber=.04, it=5):
        from scipy import ndimage
        z = np.load(course_npz)
        free = np.asarray(z['occupancy']) > 128
        self.res = r = float(z['resolution'])
        self.org = np.asarray(z['origin'], float)[:2]
        d = np.where(free, ndimage.distance_transform_edt(free) - .5, -(ndimage.distance_transform_edt(~free) - .5)) * r    # + free, - wall, 0 = wall face
        self.sd = ndimage.gaussian_filter(d, .6)
        self.gy, self.gx = np.gradient(self.sd, r)
        self.H, self.W = d.shape
        self.laser, self.stride, self.rmax, self.dmax, self.huber, self.it = laser, stride, rmax, dmax, huber, it

    def lookup(self, x, y):
        u = np.clip((x - self.org[0]) / self.res - .5, 0, self.W - 1.001)
        v = np.clip((y - self.org[1]) / self.res - .5, 0, self.H - 1.001)
        i, j = v.astype(int), u.astype(int)
        a, b = v - i, u - j
        w00, w01, w10, w11 = (1 - a) * (1 - b), (1 - a) * b, a * (1 - b), a * b
        return tuple(t[i, j] * w00 + t[i, j + 1] * w01 + t[i + 1, j] * w10 + t[i + 1, j + 1] * w11 for t in (self.sd, self.gx, self.gy))

    def align(self, ranges, angles, pose, sig=(.05, .05, .05), sr=.03):
        '''pose (x, y, yaw) of the CG predicted for this scan -> (refined pose, share of the beams on mapped walls)'''
        q = np.asarray(ranges, float)[::self.stride]
        a = np.asarray(angles, float)[::self.stride]
        ok = np.isfinite(q) & (q > .12) & (q < self.rmax)
        q, a = q[ok], a[ok]
        n = len(q)
        if n < 40:
            return pose, 0.0
        x, y = q * np.cos(a), q * np.sin(a)
        yaw = pose[2]
        lx, ly = pose[0] + self.laser * math.cos(yaw), pose[1] + self.laser * math.sin(yaw)
        T, P0 = np.zeros(3), np.diag(1 / np.asarray(sig, float) ** 2)
        s2 = sr * sr * max(n / 60., 1.)                                  # map errors are correlated: at most ~60 independent beams
        for k in range(self.it):
            th = yaw + T[2]
            c, s = math.cos(th), math.sin(th)
            rx, ry = c * x - s * y, s * x + c * y
            e, gx, gy = self.lookup(lx + T[0] + rx, ly + T[1] + ry)
            J = np.column_stack([gx, gy, gy * rx - gx * ry])
            ar = np.abs(e)
            w = np.where(ar < self.huber, 1., self.huber / np.maximum(ar, 1e-9)) * (ar < (self.dmax if k else 2 * self.dmax))
            Jw = J * w[:, None]
            dT = np.linalg.solve(Jw.T @ J / s2 + P0, Jw.T @ e / s2 + P0 @ T)
            T = T - dT
            if np.abs(dT).max() < 2e-4:
                break
        yw = yaw + T[2]
        return (lx + T[0] - self.laser * math.cos(yw), ly + T[1] - self.laser * math.sin(yw), yw), float((ar < self.dmax).mean())


class PassageTracker:
    DB = np.arange(4.5, 8.01, .5)              # candidate delays at a nominal delay of 6 steps (shifted with the model's delay)
    OPT = dict(delay=6.0, kv=0.1, ky=1.0, vs=1.0, umax=.46, bank=1, tid=8.0, jp=.02, dbias=0.0, kq=.02, th=.30, thv=.60, gv0=.08, gv1=.30,
               gvm=.35, vrec=1.6, gap_max=0.5)

    def __init__(self, fn, win=(21.0, 43.0), **o):
        z = np.load(fn)
        self.M = Model(json.loads(str(z['model'])) if 'model' in z.files else None)
        self.path, self.chi, self.refT, self.KT, self.lspr = (np.asarray(z[k], float) for k in ('path', 'chi', 'ref', 'K', 'lspr'))
        self.LV, self.Lv0, self.Ldv = np.asarray(z['Lg_L'], float), float(z['Lg_v'][0]), float(z['Lg_v'][1] - z['Lg_v'][0])
        self.vlow, self.ng, self.nc, self.L = float(z['vlow']), len(z['path']), len(z['cf']), float(z['L'])
        self.o = dict(self.OPT)
        self.o.update(json.loads(str(z['opts'])))
        self.o.update(o)
        self.ilo, self.ihi = int(np.searchsorted(self.lspr, win[0])), int(np.searchsorted(self.lspr, win[1]))
        # plain lists: the per-scan work is scalar Python (about 1 ms on the PC)
        self.LVl, self.KTl, self.refl = self.LV.reshape(len(self.LV), -1).tolist(), self.KT[:, :, :5].tolist(), self.refT.tolist()
        self.px, self.py, self.chl = self.path[:, 0].copy(), self.path[:, 1].copy(), self.chi.tolist()
        if self.M.m['delay'] != 6.0:
            self.DB = self.DB - 1.75
        self.DBl = self.DB.tolist()
        self.Jp = self.o['jp'] * (self.DB - self.o['delay']) ** 2
        self.sl, self.frac, self.n_al, self.n_up, self.far = None, 0.0, 0, 0, 0
        self.x = None
        self.clear()

    def clear(self):
        self.uq, self.vq = [0.0] * 16, [0.0] * 3
        self.x, self.lost = None, 0.0
        self.J = self.Jp.copy()
        self.dhat, self.q = float(self.o['delay']), 1.0

    # ---- tables
    def index(self, x, y):
        d = (self.px - x) ** 2 + (self.py - y) ** 2
        i = min(max(int(d.argmin()), 1), self.ng - 2)
        x0, y0 = float(self.px[i]), float(self.py[i])
        tx, ty = float(self.px[i + 1] - self.px[i - 1]), float(self.py[i + 1] - self.py[i - 1])
        fr = ((x - x0) * tx + (y - y0) * ty) / (tx * tx + ty * ty) * 2
        return min(max(i + min(max(fr, -1.0), 1.0), 0.0), self.ng - 1.001), math.hypot(x - x0, y - y0)

    def at(self, i):
        j = int(i)
        f = i - j
        return (float(self.px[j]) * (1 - f) + float(self.px[j + 1]) * f, float(self.py[j]) * (1 - f) + float(self.py[j + 1]) * f,
                self.chl[j] * (1 - f) + self.chl[j + 1] * f)

    def fam(self, tab, i, v):
        j = int(i)
        f = i - j
        top = self.refl[-1]
        vr = top[j][4] * (1 - f) + top[j + 1][4] * f
        c = min(max((v - self.vlow) / max(vr - self.vlow, .15), 0.0), 1.0) * (self.nc - 1)
        a = min(int(c), self.nc - 2)
        g = c - a
        w0, w1, w2, w3 = (1 - f) * (1 - g), f * (1 - g), (1 - f) * g, f * g
        return [w0 * p + w1 * q + w2 * r + w3 * s for p, q, r, s in zip(tab[a][j], tab[a][j + 1], tab[a + 1][j], tab[a + 1][j + 1])]

    # ---- observer
    def push(self, u_cmd, v_cmd):
        '''the command really sent with the last scan (whoever computed it): normalized steering, speed [m/s]'''
        self.uq = [self.M.link(u_cmd)] + self.uq[:-1]
        self.vq = [float(v_cmd)] + self.vq[:-1]

    def _uat(self, d):
        j = int(d)
        f = d - j
        return self.uq[j] * (1 - f) + self.uq[j + 1] * f

    def _obs(self, x, z, u, v):
        x = self.M.step(x, u, v)
        if z is None:
            return x, (0.0, 0.0, 0.0, 0.0)
        c, s = math.cos(x[4]), math.sin(x[4])
        dx, dy = z[0] - x[0], z[1] - x[1]
        inn = (min(max(c * dx + s * dy, -.5), .5), min(max(-s * dx + c * dy, -.4), .4), min(max(wrap(z[2] - x[4]), -.35), .35), min(max(z[3] - x[3], -1.0), 1.0))
        q = min(max((x[3] - self.Lv0) / self.Ldv, 0.0), len(self.LV) - 1.001)
        j = int(q)
        f, A, B = q - j, self.LVl[j], self.LVl[j + 1]
        i0, i1, i2, i3 = inn
        k = [(A[m] * (1 - f) + B[m] * f) * i0 + (A[m + 1] * (1 - f) + B[m + 1] * f) * i1 + (A[m + 2] * (1 - f) + B[m + 2] * f) * i2
             + (A[m + 3] * (1 - f) + B[m + 3] * f) * i3 for m in range(0, 28, 4)]
        return (x[0] + c * k[0] - s * k[1], x[1] + s * k[0] + c * k[1], x[2] + k[2], x[3] + k[3], x[4] + k[4], x[5] + k[5], x[6] + k[6]), inn

    def update(self, pose, speed):
        '''one scan: pose (x, y, yaw) of the CG or None (localization lost), wheel speed. Call push() of the previous command first.'''
        if self.x is None:
            if pose is None:
                return
            self.x = (pose[0], pose[1], self.uq[int(self.dhat)], max(speed, 0.0), pose[2], 0.0, 0.0)
            self.xb = [self.x] * len(self.DB)
            return
        self.lost = 0.0 if pose is not None else self.lost + DT
        if pose is not None and math.hypot(pose[0] - self.x[0], pose[1] - self.x[1]) > 0.6:      # relocated / localization jumped
            dm = self.dhat
            self.x = (pose[0], pose[1], self.x[2], max(speed, 0.0), pose[2], 0.0, 0.0)
            self.xb = [self.x] * len(self.DB)
            self.dhat = dm
            return
        z = None if pose is None else (pose[0], pose[1], pose[2], speed * self.q)
        if self.o['bank']:
            lam = math.exp(-DT / self.o['tid'])
            w = min(max(speed * self.q - 1.0, 0.0), 1.0)
            for m, d in enumerate(self.DBl):
                self.xb[m], inn = self._obs(self.xb[m], z, self._uat(d), self.vq[1])
                if z is not None:
                    self.J[m] = lam * self.J[m] + (1 - lam) * self.Jp[m] + w * ((inn[2] / .03) ** 2 + (inn[1] / .04) ** 2) * DT
            j = min(max(int(self.J.argmin()), 1), len(self.DB) - 2)
            y0, y1, y2 = self.J[j - 1:j + 2]
            self.dhat = float(min(max(self.DB[j] + .5 * min(max(.5 * (y0 - y2) / max(y0 - 2 * y1 + y2, 1e-6), -1.0), 1.0), self.DB[0]), self.DB[-1]))
        self.x, inn = self._obs(self.x, z, self._uat(self.dhat), self.vq[1])
        if z is not None and z[3] > 1.5:
            self.q = min(max(self.q + self.o['kq'] * min(max(inn[0], -.1), .1), .9), 1.1)

    def use_map(self, course_npz):
        self.sl = ScanLoc(course_npz)

    def update_scan(self, ranges, angles, pf, speed, fmin=.5):
        '''one scan with scan-to-map alignment: pf = the particle filter's pose of the CG or None (only used to start and to notice a relocation)'''
        if self.x is None:
            if pf is None:
                return
            p, self.frac = self.sl.align(ranges, angles, pf, (.15, .15, .15))
            self.update(p if self.frac > .6 else pf, speed)
            return
        xp = self.M.step(self.x, self._uat(self.dhat), self.vq[1])
        p, self.frac = self.sl.align(ranges, angles, (xp[0], xp[1], xp[4]))
        ok = self.frac > fmin and math.hypot(p[0] - xp[0], p[1] - xp[1]) < .4
        self.n_up += 1
        self.n_al += int(ok)
        # the particle filter far away for 0.5 s (carried / relocated / this estimate lost): start again from it
        self.far = self.far + 1 if pf is not None and (math.hypot(pf[0] - xp[0], pf[1] - xp[1]) > .6 or (not ok and math.hypot(pf[0] - xp[0], pf[1] - xp[1]) > .3)) else 0
        if self.far >= 20:
            self.x, self.far = None, 0
            self.update_scan(ranges, angles, pf, speed, fmin)
            return
        self.update(p if ok else None, speed)

    def inside(self):
        '''the car is in the controller window, on the trajectory's side and direction, with a usable state'''
        if self.x is None or self.lost > self.o['gap_max']:
            return False
        i, d = self.index(self.x[0], self.x[1])
        self.d_now, self.s_now = d, float(self.lspr[int(i)])            # distance to the trajectory [m], progress [m]
        return self.ilo <= i <= self.ihi and d < 1.0 and math.cos(self.x[4] - self.at(i)[2]) > 0.0

    # ---- controller
    def ahead(self, u_cmd, v_cmd, lim):
        '''the command for the NEXT scan, in case the node loses that scan (hold-over): one model step with the command just sent, same law'''
        keep = (self.x, self.uq, self.vq, getattr(self, 'ey', 0.0), getattr(self, 'eh', 0.0), getattr(self, 'i', 0))
        self.push(u_cmd, v_cmd)
        self.x = self.M.step(self.x, self._uat(self.dhat), self.vq[1])
        try:
            return self.command(lim)
        finally:
            self.x, self.uq, self.vq, self.ey, self.eh, self.i = keep

    def command(self, lim):
        '''(normalized steering, speed command [m/s]) to send now; lim(v_prev, v, speed) = the node's speed-command filters'''
        o, x, d = self.o, self.x, self.dhat + self.o['dbias']
        vprev, v_out = self.vq[0], None
        for k in range(int(math.ceil(d - 1e-9))):
            q = max(d - 1 - k, 0.0)
            j = int(q)
            f = q - j
            xn = self.M.step(x, self.uq[j] * (1 - f) + self.uq[j + 1] * f, vprev)
            h = min(max(d - k, 0.0), 1.0)
            x = xn if h >= 1.0 else tuple(a + (b - a) * h for a, b in zip(x, xn))
            i, _ = self.index(x[0], x[1])
            px, py, chi = self.at(i)
            r = self.fam(self.refl, i, x[3])
            jj = int(i)
            ff = i - jj
            p0, p1 = self.refl[-1][jj], self.refl[-1][jj + 1]
            vr = (p0[4] * (1 - ff) + p1[4] * ff) * o['vs']
            v = (p0[6] * (1 - ff) + p1[6] * ff) * o['vs'] + o['kv'] * (vr - x[3])
            ey = -math.sin(chi) * (x[0] - px) + math.cos(chi) * (x[1] - py)
            eh = wrap(x[4] - r[0])
            g = min(max((max(abs(ey), .4 * abs(eh)) - o['gv0']) / (o['gv1'] - o['gv0']), 0.0), 1.0)          # slower when off the trajectory
            if g > 0:
                v = min(v, max(vr * (1 - g * (1 - o['gvm'])), min(vr, o['vrec'])))
            v = lim(vprev, min(max(v, 0.0), 8.0), x[3])
            if k == 0:
                v_out = v
            vprev = v
        K = self.fam(self.KTl, i, x[3])
        lm = min(o['th'], o['thv'] / max(x[3], .5)) * K[1] / max(K[0], .2)
        u = r[5] - (K[0] * min(max(ey, -lm), lm) + K[1] * eh + K[2] * (x[5] - r[1]) + K[3] * (x[6] - r[2]) + K[4] * (x[2] - r[3]))
        self.ey, self.eh, self.i = ey, eh, i
        return self.M.unlink(min(max(u, -o['umax']), o['umax'])), float(v_out)
