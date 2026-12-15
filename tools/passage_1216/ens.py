'''scenario ensemble for the tracker on the CB1 physics (no LiDAR): randomized car / noise / handoff, exact footprint clearance.'''
import sys, time, numpy as np
import stsim as S, geom as G
from tracker import Tables, Tracker, wrap


def scen(n, seed=0, mode='rand', starts=None):
    g = np.random.default_rng(seed); p = S.nominal(n); m = S.MODEL; dn = m['delay']; dn = 6. if m is S.CB1 else dn
    sc = dict(p=p, dly=np.full(n, dn), nxy=.02, nyaw=np.radians(1.), bias=.0, odom=np.ones(n), seed=seed)
    def put(f):
        sc['dly'] = dn+f(-1., 1.); lk = f(.45, .47)/.46
        p['lock_l'][:] = m['lock_l']*lk; p['lock_r'][:] = m['lock_r']*lk
        p['csf'][:] = m['csf']*f(.71, .80)/.75; p['mu'][:] = m['mu']*f(1., 1.08); p['gain'][:] = f(3.6, 4.2); sc['odom'] = f(.96, 1.04); sc['bias'] = .02
        p['a_brk'][:] = f(4.2, 5.6); p['a_acc'][:] = f(4.2, 5.1)
        if m is not S.CB1: p['I'][:] = m['I']*f(.8, 1.2)
    if mode == 'rand': put(lambda a, b: g.uniform(a, b, n)); p['fc_b'][:] = g.uniform(.3, .5, n); p['fc_d'][:] = g.uniform(.4, .6, n)
    if mode == 'corner': put(lambda a, b: np.where(g.random(n) < .5, a, b))
    if m is not S.CB1 and mode != 'nom': sc.update(pr=(.05, .01), wd=(.03, .1), nxy=.014, nyaw=np.radians(.1), byaw=.3, dknow=.3, drop=.17)
    return sc


def lim_car(vp, v, x3, st=None):
    '''car speed-command filters: slew +6 / -9, -3 below 3 m/s (stricter of car / sim), start kick'''
    dn = np.where(x3 < 3.0, 3., 9.)
    return np.clip(v, vp-dn*S.DT, vp+6.*S.DT)


def run(tab, sc, x0, u0, v0, T=5.5, send=None, opts=None, kick=True, log=False):
    n = len(x0); g = np.random.default_rng(sc['seed']+99); p = sc['p']
    tr = Tracker(tab, n, **(opts or {}))
    # warm start: the command history before the window (u0 [n, 16] newest first, v0 [n])
    tr.uq[:] = u0; tr.vq[:] = v0[:, None]
    uq = tr.uq.copy(); vq = tr.vq.copy()
    x = x0.copy(); sd = np.array([sc['bias'], sc['bias'], np.radians(sc.get('byaw', 1.))*min(sc['bias']/.02, 1)]); b = g.normal(size=(n, 3))*sd; ab = np.exp(-S.DT/.5)
    X = [x.copy()]; U = []; E = []; alive = np.ones(n, bool)
    sub = []; wd = np.zeros(n); sw_, tw_ = sc.get('wd', (0., .3)); cg = np.ones(n); sg_, tg_ = sc.get('grip', (0., .5)); PRD = []
    if 'dknow' in sc:                      # delay already identified over the previous laps (error sd dknow steps)
        dk = np.clip(sc['dly']+g.normal(size=n)*sc['dknow'], 4.6, 7.9)
    for k in range(int(T/S.DT)):
        b = ab*b+np.sqrt(1-ab**2)*g.normal(size=(n, 3))*sd
        hv = 1+2.*(g.random(n) < sc.get('tail', 0.)); z = np.c_[x[:, :2]+b[:, :2]+g.normal(size=(n, 2))*sc['nxy']*hv[:, None], x[:, 4]+b[:, 2]+g.normal(size=n)*sc['nyaw']*hv, x[:, 3]/sc['odom']+g.normal(size=n)*.06]
        rx = g.random(n) >= sc.get('drop', 0.) if k > 0 else np.ones(n, bool)                 # scans the node really processes
        tr.update(z, rx if 'drop' in sc else None)
        if k == 0 and 'dknow' in sc: tr.J = .5*(tr.DB[None, :]-dk[:, None])**2; tr.dhat = dk.copy()
        u, v = tr.command(lim_car)
        if kick: v = np.where((z[:, 3] < .3) & (v > 0) & (v < 2.), 2., v)
        if 'drop' in sc:
            if sc.get('hold') and k > 0: u = np.where(rx, u, nu); v = np.where(rx, v, nv)         # the command predicted one scan ago for this scan
            else: u = np.where(rx, u, tr.uq[:, 0]); v = np.where(rx, v, tr.vq[:, 0])
            if sc.get('hold'): nu, nv = tr.ahead(u, v, lim_car)
        tr.push(u, v)
        # the car: normalized command -> its own linkage
        xc = S.unlink(u); w = S.link(xc, p)
        uq = np.c_[w, uq[:, :-1]]; vq = np.c_[v, vq[:, :-1]]
        dl = sc['dly']; j = dl.astype(int); f = dl-j; a = np.arange(n)
        wt = uq[a, j]*(1-f)+uq[a, np.minimum(j+1, 15)]*f
        if sw_ > 0: a_ = np.exp(-S.DT/tw_); wd = a_*wd+np.sqrt(1-a_*a_)*g.normal(size=n)*sw_; wt = wt+wd*np.clip(x[:, 3]/2., 0, 1)       # disturbance at the wheel (road, servo, bumps)
        pp = p
        if sg_ > 0: a_ = np.exp(-S.DT/tg_); cg = 1+a_*(cg-1)+np.sqrt(1-a_*a_)*g.normal(size=n)*sg_; pp = dict(p, csf=p['csf']*np.clip(cg, .5, 1.5))
        x = S.integrate(x, wt, vq[:, 1], pp)
        if 'pr' in sc: x[:, 5:7] += g.normal(size=(n, 2))*np.array(sc['pr'])*(x[:, 3:4] > 1.)       # unexplained yaw-rate / sideslip changes of the car
        PRD.append(np.c_[tr.inn, tr.xp, z]); X.append(x.copy()); U.append(np.c_[u, v]); E.append(np.c_[tr.e, tr.i, tr.x-X[-2]])
    tr.PRD = np.array(PRD)
    return np.array(X), np.array(U), np.array(E), tr


def evalrun(X, slo=21.2, shi=39.0):
    '''per scenario: min footprint gap inside [slo, shi], time from 21.2 to 39.0 (nan = not reached), argmin s'''
    Tn, n = X.shape[:2]
    s, e = G.proj(X[:, :, :2].reshape(-1, 2)); s = s.reshape(Tn, n); e = e.reshape(Tn, n)
    gp = G.gap(X[:, :, :2].reshape(-1, 2), X[:, :, 4].reshape(-1), True, k=40).reshape(Tn, n, 2)
    gp = np.where(np.isfinite(gp), gp, 1.)
    in_ = (s > slo) & (s < shi)
    # stop at the first contact or when leaving the sector
    dead = np.cumsum((gp.min(2) <= 0.) & in_, 0) > 1
    past = np.cumsum((s > shi) & (s < shi+3), 0) > 0
    m = in_ & ~past
    g2 = np.where(m[:, :, None], gp, 9.)
    mn = g2.min(0); arg = np.take_along_axis(s, g2.min(2).argmin(0)[None], 0)[0]
    cross = lambda q: np.array([np.interp(q, s[:, i], np.arange(Tn)*S.DT) if (s[:, i].max() > q) and mn[i].min() > 0 else np.nan for i in range(n)])
    t = []
    for i in range(n):
        j = np.nonzero(past[:, i])[0]; k0 = np.nonzero(s[:, i] > slo)[0]
        t.append((j[0]-k0[0])*S.DT if len(j) and mn[i].min() > 0 else np.nan)
    return mn, np.array(t), arg, s, e, gp, m


def handoff(n, seed=0, files=('rec416.npz', 'rec191.npz'), s0=21.0):
    '''recorded policy states (GPU sim, 25 ms) at the crossing of lspr s0 with their command history'''
    H = []
    for f in files:
        R = np.load(f)['R'].astype(float)
        for e in range(R.shape[1]):
            q = R[:, e]; s = G.proj(q[:, :2])[0]
            for j in np.nonzero((s[1:] >= s0) & (s[:-1] < s0) & (np.diff(s) < 1))[0]:
                if j > 20 and q[j, 3] > 2.: H.append((q[j+1, :7], S.link(q[j+1:j-15:-1, 7], S.nominal(16)), q[j+1, 9]))
    g = np.random.default_rng(seed); k = g.integers(0, len(H), n)
    x = np.array([H[i][0] for i in k]); u = np.array([H[i][1] for i in k]); v = np.array([H[i][2] for i in k])
    return x, u, v


def standing(tab, n, seed, lo=21., hi=34.7):
    '''standing starts on the trajectory with offsets that fit the corridor'''
    g = np.random.default_rng(seed); s0 = g.uniform(lo, hi, n); dy = np.where(s0 < 28.5, .20, .045)*np.where(s0 < 28.5, 1, 1.); d = g.uniform(-1, 1, n)*dy
    i = np.clip(np.interp(s0, tab.lspr, np.arange(tab.n)), 0, tab.n-1.001); pt, chi = tab.at(i)
    x = np.zeros((n, 7)); x[:, 0] = pt[:, 0]-d*np.sin(chi); x[:, 1] = pt[:, 1]+d*np.cos(chi); x[:, 4] = chi+np.radians(g.uniform(-4, 4, n))
    return x, np.zeros((n, 16)), np.zeros(n)


def summary(tag, mn, t, arg):
    g = mn.min(1)
    print(f'{tag}: n {len(g)} crash {int((g <= 0).sum())} <5cm {int((g < .05).sum())} <8cm {int((g < .08).sum())} | gap min {g.min():.3f} p5 {np.percentile(g, 5):.3f} p50 {np.median(g):.3f} | t {np.nanmean(t):.3f} (max {np.nanmax(t) if np.isfinite(t).any() else np.nan:.2f}) | worst s {np.round(arg[np.argsort(g)[:5]], 1)}', flush=True)


if __name__ == '__main__':
    tab = Tables(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    o = {}
    for q in sys.argv[3:]:
        k, v = q.split('='); o[k] = float(v)
    for mode in ('nom', 'rand', 'corner'):
        t0 = time.time()
        x, u, v = handoff(n, 1)
        sc = scen(n, 3, mode)
        X, U, E, tr = run(tab, sc, x, u, v, opts=o)
        mn, t, arg, s, e, gp, m = evalrun(X)
        summary(mode, mn, t, arg)
        tr_e = E[:, :, 0]; print('   est err std (x y delta v psi r beta)', np.round(E[40:120, :, 6:].std((0, 1)), 3), 'bias r', np.round(E[40:120, :, 11].mean(), 3), '%.1f s' % (time.time()-t0))
