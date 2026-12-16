'''(12/16) SHORTCUT PASSAGE TRACKER for the GPU simulator (batched torch): an optimized car-feasible trajectory + delay-aware tracking.
Same algorithm as the car's passage_tracker.py (numpy, ad_carnext) and the design tools (docs/SHORTCUT_TRACKER_1216.md in ad_carnext):
  observer (car only: localized pose, wheel speed, own commands; one observer per candidate steering delay -> delay identification)
  -> prediction over the steering delay with the single-track model -> progress-indexed LQR around the trajectory.
Tables npz: path, chi, ds, cf, ref [nc, ng, 8] (psi r beta delta v next-wheel speed-command accel), K [nc, ng, 7], lspr, vlow, Lg_v, Lg_L, opts.
All wheel angles in rad (nominal linkage 0.46 / k 1.05 / 0.90).'''
import json
import math

import numpy as np
import torch

F = torch.float64
LF, LR, HC, M_, I_ = .19, .15, .074, 3.74, .04712
LWB = LF + LR
MU, CSF, CSR, A_ACC, A_BRK, GAIN, FCB, FCD, LXB, G_ = .75, 4.718 * .75, 5.4562, 5.1, 5.3, 3.9, .4, .5, .2, 9.81
LOCK, KL, KR = .46, 1.05, .90
RATE, KB0 = 2.65, .195
DT = .025


def set_model(m):
    '''dynamics of the tables' model (keys of tools/passage_1216/stsim.py in ad_carnext); one model per process'''
    global MU, CSF, CSR, I_, RATE, KL, KR, LOCK, KB0
    MU, CSF, CSR, I_, RATE, KL, KR, KB0 = (float(m[k]) for k in ('mu', 'csf', 'csr', 'I', 'rl', 'k_l', 'k_r', 'kb0'))
    LOCK = .5 * (float(m['lock_l']) + float(m['lock_r']))


def wrap(a):
    return torch.remainder(a + math.pi, 2 * math.pi) - math.pi


def link(x):
    a = x.abs().clamp(max=1.0)
    k = torch.where(x > 0, torch.full_like(x, KL), torch.full_like(x, KR))
    return torch.sign(x) * LOCK * a * (k + (1 - k) * a * a)


def unlink(d):
    k = torch.where(d > 0, torch.full_like(d, KL), torch.full_like(d, KR))
    r = (d.abs() / LOCK).clamp(max=1.0)
    x = r.clone()
    for _ in range(6):
        f = x * (k + (1 - k) * x * x) - r
        x = (x - f / (k + 3 * (1 - k) * x * x).clamp(min=1e-3)).clamp(0.0, 1.0)
    return torch.sign(d) * x


def _dyn(X, sv, a):
    '''CB1 single-track model (gpu_sim._dyn at v >= 0.5: rear friction circle, braking load 0.2, cornering drag 1)'''
    d, V, psi, r, b = X[:, 2], X[:, 3], X[:, 4], X[:, 5], X[:, 6]
    al = torch.where(a < 0, torch.full_like(a, A_BRK), torch.full_like(a, A_ACC))
    uac = torch.where(V > 7.319, al * 7.319 / V.clamp(min=1e-9), al)
    a = torch.where((V >= 8) & (a >= 0), torch.zeros_like(a), torch.minimum(torch.maximum(a, -al), uac))
    Vs = V.clamp(min=.5)
    ah = a * HC * torch.where(a < 0, torch.full_like(a, LXB), torch.ones_like(a))
    Fzf, Fzr = M_ * (G_ * LR - ah) / LWB, M_ * (G_ * LF + ah) / LWB
    af, ar = d - b - LF * r / Vs, -b + LR * r / Vs
    ffm = MU * Fzf
    Fyf = ffm * torch.tanh(CSF * af)
    frm = 1.15 * MU * Fzr
    Fxr = M_ * a * torch.where(a < 0, torch.full_like(a, FCB), torch.full_like(a, FCD))
    frm = torch.sqrt((frm * frm - Fxr * Fxr).clamp(min=0) + (.1 * frm) ** 2)
    Fyr = frm * torch.tanh(MU * CSR * Fzr * ar / frm)
    av = a - (Fyf * torch.sin(d - b) - Fyr * torch.sin(b)) / M_
    return torch.stack([V * torch.cos(psi + b), V * torch.sin(psi + b), sv, av, r, (LF * Fyf - LR * Fyr) / I_, (Fyf + Fyr) / (M_ * Vs) - r], 1)


def model(X, steer, speed, vk=1.0):
    '''one 25 ms step: wheel target, speed target (after the delays); quasi-steady bicycle below vk'''
    v = X[:, 3]
    acc = GAIN * (speed - v)
    sv = (40 * (steer - X[:, 2])).clamp(-RATE, RATE)
    Xs = X.clone()
    Xs[:, 3] = v.clamp(min=vk)                       # lanes below vk are replaced at the end (keep the RK4 finite there)
    k1 = _dyn(Xs, sv, acc)
    k2 = _dyn(Xs + DT * k1 / 2, sv, acc)
    k3 = _dyn(Xs + DT * k2 / 2, sv, acc)
    k4 = _dyn(Xs + DT * k3, sv, acc)
    Y = Xs + DT / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    vv = v.clamp(min=0)
    al = torch.where(speed < vv - 1e-3, torch.full_like(v, A_BRK), torch.full_like(v, A_ACC))
    a = torch.maximum(torch.minimum(GAIN * (speed - vv), al), -al)
    v1 = (vv + a * DT).clamp(min=0)
    vm = .5 * (vv + v1)
    d1 = X[:, 2] + DT * sv
    dm = .5 * (X[:, 2] + d1)

    def rf(w, d):
        return w * torch.tan(d) / (LWB * (1 + (.040 + .27 * d * d) * w * w))

    def bf(w, d):
        return torch.tan(d) * LR / LWB * (1 - (KB0 + .17 * d * d) * w * w)
    r, b = rf(vm, dm), bf(vm, dm)
    c = X[:, 4] + .5 * r * DT + b
    Z = torch.stack([X[:, 0] + vm * torch.cos(c) * DT, X[:, 1] + vm * torch.sin(c) * DT, d1, v1, X[:, 4] + r * DT, rf(v1, d1), bf(v1, d1)], 1)
    return torch.where((v < vk)[:, None], Z, Y)


class PassageTracker:
    DB = np.arange(4.5, 8.01, .5)
    OPT = dict(delay=6.0, kv=0.1, ky=1.0, vs=1.0, umax=.46, bank=1, tid=8.0, jp=.02, dbias=0.0, kq=.02, th=.30, thv=.60, gv0=.08, gv1=.30,
               gvm=.35, vrec=1.6)

    def __init__(self, fn, n, device, **o):
        z = np.load(fn)
        if 'model' in z.files:                       # (12/16 GPT r163) predict with the physics the tables were made for (CB1 or the car fit)
            set_model(json.loads(str(z['model'])))
        t = lambda k: torch.as_tensor(np.asarray(z[k]), dtype=F, device=device)
        self.path, self.chi, self.refT, self.KT, self.lspr = t('path'), t('chi'), t('ref'), t('K'), t('lspr')
        self.LV = t('Lg_L')
        self.Lv0, self.Ldv = float(z['Lg_v'][0]), float(z['Lg_v'][1] - z['Lg_v'][0])
        self.vlow, self.ng, self.nc = float(z['vlow']), len(z['path']), len(z['cf'])
        self.o = dict(self.OPT)
        self.o.update(json.loads(str(z['opts'])))
        self.o.update(o)
        self.n, self.dev = n, device
        self.db = torch.as_tensor(self.DB, dtype=F, device=device)
        self.Jp = self.o['jp'] * (self.db - self.o['delay']) ** 2
        self.ic = torch.as_tensor([.5, .4, .35, 1.], dtype=F, device=device)
        self.uq = torch.zeros(n, 16, dtype=F, device=device)          # wheel targets sent, newest first
        self.vq = torch.zeros(n, 3, dtype=F, device=device)           # speed commands sent
        self.x = torch.zeros(n, 7, dtype=F, device=device)
        self.xb = torch.zeros(len(self.DB), n, 7, dtype=F, device=device)
        self.J = self.Jp.expand(n, -1).clone()
        self.dhat = torch.full((n,), float(self.o['delay']), dtype=F, device=device)
        self.q = torch.ones(n, dtype=F, device=device)

    # ---- tables
    def index(self, x, y):
        d = (self.path[None, :, 0] - x[:, None]) ** 2 + (self.path[None, :, 1] - y[:, None]) ** 2
        i = d.argmin(1).clamp(1, self.ng - 2)
        t = self.path[i + 1] - self.path[i - 1]
        fr = ((x - self.path[i, 0]) * t[:, 0] + (y - self.path[i, 1]) * t[:, 1]) / (t * t).sum(1) * 2
        return (i + fr.clamp(-1, 1)).clamp(0, self.ng - 1.001)

    def at(self, i):
        j = i.long()
        f = i - j
        return self.path[j] * (1 - f)[:, None] + self.path[j + 1] * f[:, None], self.chi[j] * (1 - f) + self.chi[j + 1] * f

    def fam(self, tab, i, v):
        j = i.long()
        f = i - j
        vr = self.refT[-1, j, 4] * (1 - f) + self.refT[-1, j + 1, 4] * f
        c = ((v - self.vlow) / (vr - self.vlow).clamp(min=.15)).clamp(0, 1) * (self.nc - 1)
        a = c.long().clamp(max=self.nc - 2)
        g = (c - a)[:, None]
        f = f[:, None]
        return (tab[a, j] * (1 - f) + tab[a, j + 1] * f) * (1 - g) + (tab[a + 1, j] * (1 - f) + tab[a + 1, j + 1] * f) * g

    # ---- bookkeeping
    def push(self, u, v):
        self.uq = torch.cat([u[:, None], self.uq[:, :-1]], 1)
        self.vq = torch.cat([v[:, None], self.vq[:, :-1]], 1)

    def reset(self, m, z):
        '''(re)start the rows m (bool) at the measurement z (x, y, yaw, speed)'''
        if not bool(m.any()):
            return
        o = torch.zeros_like(z[:, 0])
        x0 = torch.stack([z[:, 0], z[:, 1], o, z[:, 3].clamp(min=0), z[:, 2], o, o], 1)
        self.uq[m], self.vq[m], self.x[m] = 0.0, 0.0, x0[m]
        self.xb[:, m] = x0[m][None]
        self.J[m] = self.Jp
        self.dhat[m] = float(self.o['delay'])
        self.q[m] = 1.0

    # ---- observer
    def _obs(self, x, z, u, v):
        x = model(x, u, v)
        c, s = torch.cos(x[:, 4]), torch.sin(x[:, 4])
        dx, dy = z[:, 0] - x[:, 0], z[:, 1] - x[:, 1]
        inn = torch.stack([c * dx + s * dy, -s * dx + c * dy, wrap(z[:, 2] - x[:, 4]), z[:, 3] - x[:, 3]], 1)
        inn = torch.maximum(torch.minimum(inn, self.ic), -self.ic)
        q = ((x[:, 3] - self.Lv0) / self.Ldv).clamp(0, len(self.LV) - 1.001)
        j = q.long()
        f = (q - j)[:, None, None]
        k = torch.einsum('nij,nj->ni', self.LV[j] * (1 - f) + self.LV[j + 1] * f, inn)
        return x + torch.stack([c * k[:, 0] - s * k[:, 1], s * k[:, 0] + c * k[:, 1], k[:, 2], k[:, 3], k[:, 4], k[:, 5], k[:, 6]], 1), inn

    def _uat(self, d):
        j = d.long()
        f = d - j
        return self.uq.gather(1, j[:, None])[:, 0] * (1 - f) + self.uq.gather(1, j[:, None] + 1)[:, 0] * f

    def update(self, z):
        '''z [n, 4] measured x, y, yaw, speed (after push() of the previous command)'''
        z = z.clone()
        z[:, 3] = z[:, 3] * self.q
        B, n = len(self.DB), self.n
        if self.o['bank']:
            lam = math.exp(-DT / self.o['tid'])
            uj = torch.stack([self._uat(torch.full_like(self.q, d)) for d in self.DB], 0).reshape(-1)
            xb, inn = self._obs(self.xb.reshape(B * n, 7), z.repeat(B, 1), uj, self.vq[:, 1].repeat(B))
            self.xb = xb.reshape(B, n, 7)
            inn = inn.reshape(B, n, 4)
            w = (z[:, 3] - 1.).clamp(0, 1)
            e = ((inn[:, :, 2] / .03) ** 2 + (inn[:, :, 1] / .04) ** 2).T
            self.J = lam * self.J + (1 - lam) * self.Jp + w[:, None] * e * DT
            j = self.J.argmin(1).clamp(1, B - 2)
            y0, y1, y2 = (self.J.gather(1, (j + s)[:, None])[:, 0] for s in (-1, 0, 1))
            den = (y0 - 2 * y1 + y2).clamp(min=1e-6)
            self.dhat = (self.db[j] + .5 * (.5 * (y0 - y2) / den).clamp(-1, 1)).clamp(float(self.DB[0]), float(self.DB[-1]))
        self.x, inn = self._obs(self.x, z, self._uat(self.dhat), self.vq[:, 1])
        self.q = (self.q + self.o['kq'] * inn[:, 0].clamp(-.1, .1) * (z[:, 3] > 1.5)).clamp(.9, 1.1)

    # ---- controller
    def command(self, lim, idx=None, x=None, dhat=None):
        '''(wheel target [rad], speed command) to send now for the rows idx; lim(v_prev, v, speed) = the car's speed-command filters;
        x / dhat: state and steering delay [steps] (default: the observer's)'''
        idx = torch.arange(self.n, device=self.dev) if idx is None else idx
        x = (self.x if x is None else x)[idx]
        d = (self.dhat if dhat is None else dhat)[idx] + self.o['dbias']
        uq, vprev, o = self.uq[idx], self.vq[idx, 0], self.o
        v_out = None
        for k in range(int(math.ceil(float(d.max()) - 1e-9))):
            q = (d - 1 - k).clamp(min=0)
            j = q.long()
            f = (q - j).clamp(0, 1)
            uk = uq.gather(1, j[:, None])[:, 0] * (1 - f) + uq.gather(1, j[:, None] + 1)[:, 0] * f
            xn = model(x, uk, vprev)
            x = x + (xn - x) * (d - k).clamp(0, 1)[:, None]
            i = self.index(x[:, 0], x[:, 1])
            pt, chi = self.at(i)
            r = self.fam(self.refT, i, x[:, 3])
            jj = i.long()
            ff = i - jj
            vr = (self.refT[-1, jj, 4] * (1 - ff) + self.refT[-1, jj + 1, 4] * ff) * o['vs']
            v = (self.refT[-1, jj, 6] * (1 - ff) + self.refT[-1, jj + 1, 6] * ff) * o['vs'] + o['kv'] * (vr - x[:, 3])
            ey = -torch.sin(chi) * (x[:, 0] - pt[:, 0]) + torch.cos(chi) * (x[:, 1] - pt[:, 1])
            eh = wrap(x[:, 4] - r[:, 0])
            g = ((torch.maximum(ey.abs(), .4 * eh.abs()) - o['gv0']) / (o['gv1'] - o['gv0'])).clamp(0, 1)      # slower when off the trajectory
            vg = torch.minimum(v, torch.maximum(vr * (1 - g * (1 - o['gvm'])), vr.clamp(max=o['vrec'])))
            v = torch.where(g > 0, vg, v).clamp(0., 8.)
            v = lim(vprev, v, x[:, 3])
            if k == 0:
                v_out = v
            vprev = v
        K = self.fam(self.KT, i, x[:, 3])[:, :5]
        lm = torch.minimum(torch.full_like(ey, o['th']), o['thv'] / x[:, 3].clamp(min=.5)) * K[:, 1] / K[:, 0].clamp(min=.2)
        e = torch.stack([torch.maximum(torch.minimum(ey, lm), -lm), eh, x[:, 5] - r[:, 1], x[:, 6] - r[:, 2], x[:, 2] - r[:, 3]], 1)
        u = r[:, 5] - (K * e).sum(1)
        self.ey = ey
        return u.clamp(-o['umax'], o['umax']), v_out
