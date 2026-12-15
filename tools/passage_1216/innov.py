'''innovation replay: the observer's real one-step innovations on the car logs drive the closed loop of the tracker (innovations form: no noise
model assumed). innov.py TRAJ [opts]: T_<traj>.npz with the observer gains of T_<traj>_g.npz (the SAME filter produced the innovations)'''
import sys, json, pickle, math
sys.path.insert(0, 'car')
import stsim as S
from ens import *
DAT = pickle.load(open('car/aligned.pkl', 'rb')); CB = S.CB1


def innovations(gfn, d=None):
    '''run the batched observer (all logs at once is not needed: one by one) -> list of (inn [n, 4], v, ok, jump)'''
    q = np.load(gfn); LV, v0, dv = q['L'], q['v'][0], q['v'][1]-q['v'][0]; d = S.MODEL['delay'] if d is None else d; out = []
    for rn, (Z, X, UQ, T, V, DH, IN) in DAT.items():
        n = len(T); U = S.link(S.unlink(UQ[:, 0], CB), S.nominal(n)); p = S.nominal(1); x = None; E = np.zeros((n, 4)); ok = np.zeros(n, bool); br = np.zeros(n, bool); age = 0; scale = 1.
        for i in range(n):
            gap = i > 0 and T[i]-T[i-1] > .3
            if x is None or gap or i < 18:
                if np.isfinite(Z[i, 0]): x = np.array([[Z[i, 0], Z[i, 1], U[max(i-5, 0)], V[i], Z[i, 2], 0., 0.]])
                br[i] = True; age = 0; continue
            j = int(d); f = d-j; u = U[i-1-j]*(1-f)+U[i-2-j]*f
            x = S.model(x, np.array([u]), np.array([UQ[i-2, 1]]), p); age += 1
            if np.isfinite(Z[i, 0]):
                c, s = math.cos(x[0, 4]), math.sin(x[0, 4]); dx, dy = Z[i, 0]-x[0, 0], Z[i, 1]-x[0, 1]
                e = np.clip([c*dx+s*dy, -s*dx+c*dy, wrap(Z[i, 2]-x[0, 4]), V[i]-x[0, 3]], [-.5, -.4, -.35, -1.], [.5, .4, .35, 1.])
                k = corr(LV, v0, dv, x[:, 3], e[None])[0]; x = x+world(x, k[None]); E[i] = e; ok[i] = age > 20
        out.append((E, V.copy(), ok, br))
    return out, (LV, v0, dv)


def corr(LV, v0, dv, v, e):
    q = np.clip((v-v0)/dv, 0, len(LV)-1.001); j = q.astype(int); f = (q-j)[:, None, None]
    return np.einsum('nij,nj->ni', LV[j]*(1-f)+LV[j+1]*f, e)


def world(x, k):
    c, s = np.cos(x[:, 4]), np.sin(x[:, 4])
    return np.stack([c*k[:, 0]-s*k[:, 1], s*k[:, 0]+c*k[:, 1], k[:, 2], k[:, 3], k[:, 4], k[:, 5], k[:, 6]], 1)


BINS = (2.3, 3.3, 5.0)


def simulate(tab, o, inn, gains, n=192, seed=0, hold=False, start=None, T=5.6, scale=1.0, bias=.0, par=True, along=False, pos=1., yawc=1.):
    g = np.random.default_rng(seed); LV, v0, dv = gains
    E = np.concatenate([q[0] for q in inn]); V = np.concatenate([q[1] for q in inn]); ok = np.concatenate([q[2] for q in inn]); br = np.concatenate([q[3] for q in inn])
    cls = np.digitize(V, BINS); N = len(V); pool = [np.nonzero(ok & (cls == c) & (V > 1.5))[0] for c in range(4)]; miss = ~ok
    x, u, v = handoff(n, seed+1) if start is None else start
    tr = Tracker(tab, n, **dict(o, bank=0)); tr.uq[:] = u; tr.vq[:] = v[:, None]; tr.x = x.copy(); tr.dhat[:] = S.MODEL['delay']
    p = S.nominal(n)
    if par:                         # what one filter cannot see as innovations over 1 s: a slightly different car than the fit (grip, delay within the spread of the logs)
        p['csf'] = p['csf']*g.uniform(.95, 1.05, n)
    uq = tr.uq.copy(); vq = tr.vq.copy(); ptr = np.zeros(n, int)-1; b = g.normal(size=(n, 2))*bias; X = [x.copy()]; EY = []
    nu = nv = None; d = S.MODEL['delay']; j = int(d); f = d-j
    for k in range(int(T/S.DT)):
        tr.x = x
        miss_ = np.zeros(n, bool) if k == 0 else (ptr >= 0) & (np.abs(E[np.clip(ptr, 0, N-1)]).sum(1) == 0)           # the node lost this scan in the log
        uu, vv = tr.command(lim_car)
        if k > 0 and hold: uu = np.where(miss_, nu, uu); vv = np.where(miss_, nv, vv)
        elif k > 0: uu = np.where(miss_, tr.uq[:, 0], uu); vv = np.where(miss_, tr.vq[:, 0], vv)
        vv = np.where((x[:, 3] < .3) & (vv > 0) & (vv < 2.), 2., vv)
        if hold: nu, nv = tr.ahead(uu, vv, lim_car)
        tr.push(uu, vv); uq = np.c_[uu, uq[:, :-1]]; vq = np.c_[vv, vq[:, :-1]]
        wt = uq[:, j]*(1-f)+uq[:, j+1]*f
        x = S.integrate(x, wt, vq[:, 1], p)
        c = np.digitize(x[:, 3], BINS); nx = ptr+1; bad = (ptr < 0) | (nx >= N); nx = np.where(bad, 0, nx); bad |= br[nx] | (cls[nx] != c)
        for q in range(4):
            m = bad & (c == q)
            if m.any(): nx[m] = g.choice(pool[q], m.sum())
        ptr = nx; e = E[ptr]*scale; e = e.copy()
        if not along: e[:, 0] = 0.; e[:, 3] = 0.
        kk = corr(LV, v0, dv, x[:, 3], e); kk[:, :2] *= pos; kk[:, 4:] *= yawc
        x = x+world(x, kk)*(x[:, 3:4] > 1.); X.append(x.copy()); EY.append(tr.ey.copy())
    X = np.array(X); Xb = X.copy(); Xb[:, :, :2] += b                              # map error: the walls are elsewhere
    return Xb, np.array(EY)


if __name__ == '__main__':
    for t in sys.argv[1].split(','):
        o = json.load(open('T_'+t+'.json')); g = 'T_'+t+'_g.npz'; o['gain'] = g; tab = Tables('T_'+t+'.npz')
        for q in sys.argv[2:]: k, v = q.split('='); o[k] = float(v)
        I, G_ = innovations(g); e = np.concatenate([q[0][q[2]] for q in I]); e = e[np.abs(e).sum(1) > 0]; v = np.concatenate([q[1][q[2]] for q in I])
        print(t, 'innovations: lat sd %.1f cm p95 %.1f, yaw sd %.2f p95 %.2f deg'%(e[:, 1].std()*100, np.percentile(abs(e[:, 1]), 95)*100, np.degrees(e[:, 2].std()), np.degrees(np.percentile(abs(e[:, 2]), 95))))
        for tag, kw, oo in (('no innovations', dict(hold=True, scale=0.), {}), ('position only', dict(hold=True, yawc=0.), {}), ('yaw r beta only', dict(hold=True, pos=0.), {}), ('yaw r beta only, hold last', dict(hold=False, pos=0.), {}), ('yaw r beta, vs .9', dict(hold=True, pos=0.), dict(vs=.9)), ('yaw r beta, vs .8', dict(hold=True, pos=0.), dict(vs=.8)), ('yaw r beta .7', dict(hold=True, pos=0., yawc=.7), {})):
            X, ey = simulate(tab, dict(o, **oo), I, G_, seed=1, T=5.6/oo.get('vs', 1.), **kw); mn, tt, arg = evalrun(X)[:3]; summary('   '+tag, mn, tt, arg)
