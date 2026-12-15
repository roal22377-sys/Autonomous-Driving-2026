'''batched passage tracker (numpy): observer -> delay prediction -> progress-indexed LQR (tables.py). All wheel angles in rad (nominal linkage).'''
import os
import numpy as np
import stsim as S
wrap = lambda a: (a+np.pi) % (2*np.pi)-np.pi


class Tables:
    def __init__(s, fn):
        z = np.load(fn)
        for k in ('path', 'chi', 'ref', 'K', 'Lg', 'lspr', 'cf', 'vref'): setattr(s, k, z[k])
        s.ds, s.vlow, s.n = float(z['ds']), float(z['vlow']), len(s.path)

    def index(s, x, y, hint=None, w=30):
        '''continuous grid index of the projection onto the path (hint: search +- w points)'''
        N = len(x)
        if hint is None:
            d = (s.path[None, :, 0]-x[:, None])**2+(s.path[None, :, 1]-y[:, None])**2
            i = d.argmin(1)
        else:
            o = np.arange(-w, w+1); c = np.clip(np.round(hint).astype(int)[:, None]+o, 0, s.n-1)
            d = (s.path[c, 0]-x[:, None])**2+(s.path[c, 1]-y[:, None])**2
            i = c[np.arange(N), d.argmin(1)]
        i = np.clip(i, 1, s.n-2)
        t = s.path[i+1]-s.path[i-1]
        fr = ((x-s.path[i, 0])*t[:, 0]+(y-s.path[i, 1])*t[:, 1])/(t**2).sum(1)*2
        return np.clip(i+np.clip(fr, -1, 1), 0, s.n-1.001)

    def at(s, i):
        '''path point, course angle at the index'''
        j = i.astype(int); f = (i-j)[:, None]
        p = s.path[j]*(1-f)+s.path[j+1]*f
        return p, s.chi[j]*(1-f[:, 0])+s.chi[j+1]*f[:, 0]

    def fam(s, tab, i, v):
        '''table [nc, ng, ...] at index i and speed v (linear in both)'''
        j = i.astype(int); f = i-j
        vr = s.vref[j]*(1-f)+s.vref[j+1]*f
        c = np.clip((v-s.vlow)/np.maximum(vr-s.vlow, .15), 0., 1.)*(len(s.cf)-1)
        a = np.minimum(c.astype(int), len(s.cf)-2); g = c-a
        sh = (-1,)+(1,)*(tab.ndim-2)
        f, g = f.reshape(sh), g.reshape(sh)
        lo = tab[a, j]*(1-f)+tab[a, j+1]*f
        hi = tab[a+1, j]*(1-f)+tab[a+1, j+1]*f
        return lo*(1-g)+hi*g


class Tracker:
    def __init__(s, tab, n, **o):
        s.T, s.n = tab, n
        s.o = dict(delay=6, kv=0.5, ky=1.0, vs=1.0, alat=0., dly_f=0., emax=.35, obs=1.0, umax=.46, slow_ey=0., bank=0, tid=8., jp=.02, dbias=0., kq=.02, th=.30, thv=.60, gov=1., gv0=.08, gv1=.30, gvm=.35, vrec=1.6)
        if S.MODEL is not S.CB1: s.o['delay'] = S.MODEL['delay']
        s.o.update(o)
        s.p = S.nominal(n)
        s.D = int(s.o['delay']); s.umax = min(s.o['umax'], S.MODEL['lock_l'], S.MODEL['lock_r'])
        s.uq = np.zeros((n, 16)); s.vq = np.zeros((n, 3)); s.x = None; s.hint = None
        s.on = np.zeros(n, bool)
        q = np.load(s.o.get('gain', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'obs_gain.npz'))); s.LV, s.Lv0, s.Ldv = q['L'], q['v'][0], q['v'][1]-q['v'][0]
        s.ic = np.array([.5, .4, .35, 1.])
        s.DB = np.arange(4.5, 8.01, .5)-(0. if S.MODEL is S.CB1 else 1.75); s.Jp = s.o['jp']*(s.DB-s.o['delay'])**2
        s.dhat = np.full(n, float(s.o['delay'])); s.q = np.ones(n)

    def push(s, u, v):
        '''command really sent this step (also the policy's, outside the window): wheel target [rad], speed command'''
        s.uq = np.c_[u, s.uq[:, :-1]]; s.vq = np.c_[v, s.vq[:, :-1]]

    def reset(s, m, z):
        '''(re)start the observers of the rows m at the measurement z (standing / new episode)'''
        s.uq[m] = 0.; s.vq[m] = 0.
        s.x[m] = np.c_[z[m, 0], z[m, 1], np.zeros(m.sum()), np.maximum(z[m, 3], 0), z[m, 2], np.zeros((m.sum(), 2))]
        s.xb[:, m] = s.x[None, m]; s.J[m] = s.Jp; s.dhat[m] = float(s.o['delay']); s.q[m] = 1.

    def ref(s, x):
        i = s.T.index(x[:, 0], x[:, 1], s.hint)
        return i, s.T.at(i)

    def vcmd(s, i, r, x):
        '''speed command: the PLAN profile at the state x (never a slower family: that would be self-sustaining)'''
        j = i.astype(int); f = i-j; q = s.T.ref[-1]
        vr = (q[j, 4]*(1-f)+q[j+1, 4]*f)*s.o['vs']; vc = (q[j, 6]*(1-f)+q[j+1, 6]*f)*s.o['vs']
        v = vc+s.o['kv']*(vr-x[:, 3])
        if s.o['gov']:
            pt, chi = s.T.at(i); ey = -np.sin(chi)*(x[:, 0]-pt[:, 0])+np.cos(chi)*(x[:, 1]-pt[:, 1])
            eh = wrap(x[:, 4]-r[:, 0])
            g = np.clip((np.maximum(abs(ey), .4*abs(eh))-s.o['gv0'])/(s.o['gv1']-s.o['gv0']), 0, 1)
            v = np.minimum(v, np.maximum(vr*(1-g*(1-s.o['gvm'])), np.minimum(s.o['vrec'], vr)))*(g > 0)+v*(g <= 0)
        return v

    def obs_step(s, x, z, u, v, ok=None):
        '''observer step: model with the applied wheel target u and speed command v, then the body-frame correction'''
        x = S.model(x, u, v, s.p)
        c, sn = np.cos(x[:, 4]), np.sin(x[:, 4])
        dx, dy = z[:, 0]-x[:, 0], z[:, 1]-x[:, 1]
        inn = np.stack([c*dx+sn*dy, -sn*dx+c*dy, wrap(z[:, 2]-x[:, 4]), z[:, 3]-x[:, 3]], 1)
        inn = np.clip(inn, -s.ic, s.ic)
        if ok is not None: inn = inn*ok[:, None]
        q = np.clip((x[:, 3]-s.Lv0)/s.Ldv, 0, len(s.LV)-1.001); j = q.astype(int); f = (q-j)[:, None, None]
        k = np.einsum('nij,nj->ni', s.LV[j]*(1-f)+s.LV[j+1]*f, inn)
        return x+np.stack([c*k[:, 0]-sn*k[:, 1], sn*k[:, 0]+c*k[:, 1], k[:, 2], k[:, 3], k[:, 4], k[:, 5], k[:, 6]], 1), inn

    def uat(s, d):
        '''wheel target sent d steps ago (fractional: linear)'''
        j = np.floor(d).astype(int); f = d-j; a = np.arange(s.n)
        return s.uq[a, j]*(1-f)+s.uq[a, j+1]*f

    def update(s, z, ok=None):
        '''z [n, 4] measured x, y, yaw, speed; uses uq / vq BEFORE this step's push'''
        z = z.copy(); z[:, 3] = z[:, 3]*s.q                       # wheel speed -> true speed (scale from the pose)
        if s.x is None:
            s.x = np.c_[z[:, 0], z[:, 1], s.uq[:, s.D], z[:, 3], z[:, 2], np.zeros(s.n), np.zeros(s.n)]
            s.xb = np.repeat(s.x[None], len(s.DB), 0); s.J = np.zeros((s.n, len(s.DB)))+s.Jp; s.inn = np.zeros((s.n, 4))
            return s.x
        if s.o['bank']:                          # delay identification: one observer per candidate delay, decayed innovation cost
            lam = np.exp(-S.DT/s.o['tid'])
            for m, dm in enumerate(s.DB):
                s.xb[m], inn = s.obs_step(s.xb[m], z, s.uat(np.full(s.n, dm)), s.vq[:, 1], ok)
                w = np.clip((z[:, 3]-1.)/1., 0, 1)
                s.J[:, m] = lam*s.J[:, m]+(1-lam)*s.Jp[m]+w*((inn[:, 2]/.03)**2+(inn[:, 1]/.04)**2)*S.DT
            j = np.clip(s.J.argmin(1), 1, len(s.DB)-2); a = np.arange(s.n)
            y0, y1, y2 = s.J[a, j-1], s.J[a, j], s.J[a, j+1]
            den = np.maximum(y0-2*y1+y2, 1e-6)
            s.dhat = np.clip(s.DB[j]+(s.DB[1]-s.DB[0])*np.clip(.5*(y0-y2)/den, -1, 1), s.DB[0], s.DB[-1])
        s.x, s.inn = s.obs_step(s.x, z, s.uat(s.dhat), s.vq[:, 1], ok)
        s.q = np.clip(s.q+s.o['kq']*np.clip(s.inn[:, 0], -.1, .1)*(z[:, 3] > 1.5), .9, 1.1)
        return s.x

    def ahead(s, u, v, lim):
        '''the command for the NEXT scan if that scan gets lost: one model step, then the same law (state restored)'''
        keep = (s.x, s.uq, s.vq, s.hint)
        s.push(u, v); s.x = S.model(s.x, s.uat(np.maximum(s.dhat, 0)), s.vq[:, 1], s.p); r = s.command(lim)
        s.x, s.uq, s.vq, s.hint = keep
        return r

    def command(s, lim=None):
        '''(wheel target [rad], speed command) to send now; lim(vprev, v, x) applies the speed-command filters of the car'''
        x = s.x; T = s.T; d = s.dhat+s.o['dbias']
        v_out = None; vprev = s.vq[:, 0]; K_ = int(np.ceil(d.max()-1e-9))
        u_hold = s.uq[:, 0]
        for k in range(K_):
            # wheel target that acts k steps from now: sent d - k steps ago (fractional); u of this step (not known yet) = the last one
            q = np.maximum(d-1-k, 0.); on = (d-k) > 1e-9                                # uq[0] was sent 1 step ago
            j = np.floor(q).astype(int); f = np.clip(q-j, 0, 1); a = np.arange(s.n)
            uk = s.uq[a, j]*(1-f)+s.uq[a, j+1]*f
            xn = S.model(x, uk, vprev, s.p)
            x = np.where((d-k >= 1-1e-9)[:, None], xn, x+(xn-x)*np.clip(d-k, 0, 1)[:, None])
            i, (pt, chi) = s.ref(x)
            r = T.fam(T.ref, i, x[:, 3])
            v = np.clip(s.vcmd(i, r, x), 0., 8.)
            if lim is not None: v = lim(vprev, v, x[:, 3])
            if k == 0: v_out = v
            vprev = v
        s.xp = x
        c, sn = np.cos(chi), np.sin(chi)
        dx, dy = x[:, 0]-pt[:, 0], x[:, 1]-pt[:, 1]
        K = T.fam(T.K, i, x[:, 3])[:, :5]
        ey = -sn*dx+c*dy                                          # large offsets: at most a bounded approach angle (th, thv / speed)
        lim_ = np.minimum(s.o['th'], s.o['thv']/np.maximum(x[:, 3], .5))*K[:, 1]/np.maximum(K[:, 0], .2)
        e = np.stack([np.clip(ey, -lim_, lim_), wrap(x[:, 4]-r[:, 0]), x[:, 5]-r[:, 1], x[:, 6]-r[:, 2], x[:, 2]-r[:, 3]], 1)
        u = r[:, 5]-(K*e).sum(1)
        s.ey = ey
        s.hint = i; s.e = e; s.i = i
        return np.clip(u, -s.umax, s.umax), v_out
