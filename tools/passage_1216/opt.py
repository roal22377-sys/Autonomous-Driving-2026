'''passage trajectory optimization (multiple shooting, exact CB1 dynamics smoothed at a = 0). Adapted from GPT r155's prototype.
python opt.py OUT key=val ...'''
import sys, glob, numpy as np, casadi as ca
import geom as G, stsim as S
from scipy.interpolate import interp1d
OUT = sys.argv[1]
C = dict(dmax=.42, csf=.75, bmax=.13, svmax=2.4, mg=.125, abrk=5.0, aacc=4.6, mu=.75, it=6, limit=150, vmax=7.9, soft_b=3e-4, N=190, alow=3.0, sref='now_191_24M', j0=800, j1=1008, vexit=0, wdw=.001, wda=1e-5, wc=0., mgp=0., mgt=.20, vcap=9., wT=1., dmx=.46, wcx=1., bmx=.2, xhi=34.6, vx=9., tref=1., mg2=0., wc2=.15, gx=0., esh=0., mg3=0., mg4=0., alat=9., alx=9.)
for q in sys.argv[2:]:
    k, v = q.split('='); C[k] = type(C[k])(v)
print(C)
W = np.load(glob.glob(G.SP+'/h2hsim/'+C['sref']+'/*solo.npz')[0])['run0']
lf, lr, h, m, I = S.LF, S.LR, S.H, S.M, S.I
X = ca.SX.sym('x', 7); a = ca.SX.sym('a'); w = ca.SX.sym('w'); dt = ca.SX.sym('dt')


def mk(mu, csf, smooth):
    cf, cr = S.MODEL['csf']*csf/.75, S.MODEL['csr']; mu = S.MODEL['mu']*mu/.75; I = S.MODEL['I']
    x, y, d, v, p, r, b = ca.vertsplit(X)
    ab = ca.sqrt(a*a+1e-5)
    if smooth:
        ah = h*(.6*a+.4*ab); fx = .45*a+.05*ab      # .2 a | a ; .4 a | .5 a
    else:
        ah = h*ca.if_else(a < 0, .2*a, a); fx = ca.if_else(a < 0, .4*a, .5*a)
    fz = mu*(9.81*lr-ah)/.34; rz = mu*(9.81*lf+ah)/.34
    fm = ca.sqrt(ca.fmax((1.15*rz)**2-fx**2, 0)+(.115*rz)**2)
    ff = fz*ca.tanh(cf*(d-b-lf*r/v)); fr = fm*ca.tanh(cr*rz*(-b+lr*r/v)/fm)
    f = ca.Function('f', [X, a, w], [ca.vertcat(v*ca.cos(p+b), v*ca.sin(p+b), w, a-ff*ca.sin(d-b)+fr*ca.sin(b), r, m*(lf*ff-lr*fr)/I, (ff+fr)/v-r)])
    k1 = f(X, a, w); k2 = f(X+dt*k1/2, a, w); k3 = f(X+dt*k2/2, a, w); k4 = f(X+dt*k3, a, w)
    return ca.Function('step', [X, a, w, dt], [X+dt*(k1+2*k2+2*k3+k4)/6])


step = mk(C['mu'], C['csf'], True)


def replay(T):
    '''states of a recorded run (position / speed measured, the rest from the model)'''
    n = len(T); R = np.zeros((n, 7)); p = S.nominal(1)
    j = np.where(T[:, 3] > 1.1)[0][0]+1
    R[j, :2] = T[j, 1:3]; R[j, 3] = T[j, 3]
    R[j, 4] = np.arctan2(*(T[j+1, 1:3]-T[j-1, 1:3])[::-1])
    for i in range(j+1, n):
        tar = S.link(np.array([T[i-6, 10]/.5]), p)
        R[i] = S.integrate(R[i-1:i], tar, np.array([T[i-1, 9]]), p)[0]
        R[i, :2] = T[i, 1:3]; R[i, 3] = T[i, 3]
        if i < n-1:
            R[i, 4] = np.arctan2(*(T[i+1, 1:3]-T[i-1, 1:3])[::-1])-R[i, 6]
    return R


R = replay(W)
i0, i1 = C['j0'], C['j1']
q0, q1 = R[i0].copy(), R[i1].copy()
N = C['N']
q1[:2] += C['esh']*np.array([-np.sin(q1[4]), np.cos(q1[4])])
s0, s1 = G.proj(np.array([q0[:2], q1[:2]]))[0]; s1 += G.L*(s1 < s0)
print('boundary s', s0, s1, 'q0', np.round(q0, 3), 'q1', np.round(q1, 3), 'ref time', (i1-i0)*.025)


def init():
    ss = np.linspace(s0, s1, 2000)
    vv = np.interp(ss % G.L, G.D[:-1], G.Z['raceline_v'])
    tt = np.cumsum((ss[1]-ss[0])/vv); tt -= tt[0]
    t = np.linspace(0, tt[-1], N+1); s = np.interp(t, tt, ss)
    v = np.interp(s, ss, vv); v += np.maximum(1-t/.7, 0)*(q0[3]-v[0])+np.maximum(1-(t[-1]-t)/.8, 0)*(q1[3]-v[-1])
    p = np.unwrap(G.yawl(s)); k = G.curv(s); r = k*v; d = np.clip(.4*k, -C['dmax'], C['dmax'])
    xy = G.F(s)+(q0[:2]-G.F(s0))*np.maximum(1-t[:, None]/.6, 0)+(q1[:2]-G.F(s1))*np.maximum(1-(t[-1]-t[:, None])/.7, 0)
    q0[4] = p[0]+G.wrap(q0[4]-p[0]); q1[4] = p[-1]+G.wrap(q1[4]-p[-1])
    Q = np.c_[xy, d, v, p, r, -.04*r]
    return Q, np.clip(np.diff(v)*N/tt[-1]+.15*r[:-1]**2, -C['abrk']+.1, C['aacc']-.1), np.clip(np.diff(d)*N/tt[-1], -C['svmax'], C['svmax']), tt[-1]/N


def wallset(Q, dist):
    J = G.tree.query(Q[:, :2], 65)[1]
    dx, dy = np.moveaxis(G.obs[J]-Q[:, None, :2], -1, 0)
    c = np.cos(Q[:, 4:5]); sn = np.sin(Q[:, 4:5])
    dd = np.hypot(np.maximum(abs(dx*c+dy*sn+.01)-.3, 0), np.maximum(abs(dy*c-dx*sn)-.15, 0))
    return set((i, J[i, j]) for i, j in zip(*np.where(dd < dist)))


def solve(gg, wl, mg, polish=False):
    Q, A, B, dt0 = gg
    o = ca.Opti()
    x = o.variable(7, N+1); a_ = o.variable(1, N); w_ = o.variable(1, N); T = o.variable(); d_ = T/N
    o.subject_to(o.bounded(.019, d_, .036))
    o.subject_to(x[:, 0] == q0)
    o.subject_to(x[:2, -1] == q1[:2]); o.subject_to(x[4, -1] == q1[4]); o.subject_to(x[5, -1] == q1[5]); o.subject_to(x[6, -1] == q1[6]); o.subject_to(x[2, -1] == q1[2])
    o.subject_to(x[3, -1] == q1[3])
    o.subject_to(x[2, 1:7] == R[i0+1:i0+7, 2].reshape(1, -1))
    o.subject_to(o.bounded(-C['dmax'], x[2, :], C['dmax'])); o.subject_to(o.bounded(-C['svmax'], w_, C['svmax']))
    o.subject_to(o.bounded(-C['abrk'], a_, C['aacc'])); o.subject_to(o.bounded(1.1, x[3, :], C['vmax']))
    o.subject_to(o.bounded(-C['bmax'], x[6, :], C['bmax']))
    o.subject_to(x[:, 1:] == step(x[:, :-1], a_, w_, d_))
    cmd = x[3, :-1]+a_/3.9
    o.subject_to(o.bounded(.5, cmd, 8.0))
    o.subject_to(cmd[0] == min(W[i0, 9], 7.95))
    dc = cmd[1:]-cmd[:-1]
    s = np.unwrap(G.proj(Q[:, :2])[0]*2*np.pi/G.L)*G.L/2/np.pi
    dv = np.where((Q[:-2, 3] < 4.0) & (s[:-2] > 28.5) & (s[:-2] < 35.), C['alow'], 8.5)
    o.subject_to(dc <= 5.8*d_); o.subject_to(dc >= -ca.DM(dv[None, :])*d_)
    o.subject_to(o.bounded(-.25, ca.vec(x[:2, :]-Q[:, :2].T), .25)); o.subject_to(o.bounded(-.4, x[4, :]-Q[:, 4].reshape(1, -1), .4))
    if C['alat'] < 9: ia = [int(q) for q in np.nonzero((s > 28.) & (s < 34.8))[0]]; o.subject_to(o.bounded(-C['alat'], x[3, ia]*x[5, ia], C['alat']))
    zx = [int(q) for q in np.nonzero((s > 31.6) & (s < C['xhi']))[0]]
    if C['vx'] < 9: o.subject_to(x[3, [int(q) for q in np.nonzero((s > 32.4) & (s < 33.5))[0]]] <= C['vx'])
    o.subject_to(o.bounded(-C['dmx'], x[2, zx], C['dmx'])); o.subject_to(o.bounded(-C['bmx'], x[6, zx], C['bmx']))
    jj, oo = np.array(sorted(wl)).T
    xx = x[:, jj.tolist()]; xx0 = ca.DM(G.obs[oo].T)-xx[:2, :]
    c = ca.cos(xx[4, :]); sn = ca.sin(xx[4, :])
    u = xx0[0, :]*c+xx0[1, :]*sn+.01; vv = xx0[1, :]*c-xx0[0, :]*sn
    d2 = ca.fmax(ca.fabs(u)-.3, 0)**2+ca.fmax(ca.fabs(vv)-.15, 0)**2
    mgv = np.where((s[jj] > 26.6) & (s[jj] < 34.8), mg+C['mgp'], mg)
    if C['wc'] > 0:
        tg = C['mgt']+np.where((s > 34.9) | (s < 27.8), C['mg2'], 0.)               # more room where the track is wide (exit kerb, start straight)
        sl = o.variable(1, N+1); o.subject_to(sl >= 0); o.set_initial(sl, .04)
        o.subject_to(d2 >= (ca.fmax(ca.DM(tg[jj][None, :])-sl[0, jj.tolist()], 0))**2); o.subject_to(sl <= ca.DM((tg-mg-C['mg3']*(s > 39.5)-C['mg4']*((s > 34.9) & (s < 37.)))[None, :]))
        wz = np.where((s > 31.6) & (s < C['xhi']), C['wcx'], 1.)*np.where((s > 34.9) | (s < 27.8), C['wc2'], 1.); pen = C['wc']*ca.sum2(ca.DM(wz[None, :])*sl**2)*d_
    else:
        pen = 0; o.subject_to(d2 >= ca.DM(mgv[None, :])**2)
    if C['vcap'] < 9:
        ip = [int(q) for q in np.nonzero((s > 30.2) & (s < 33.0))[0]]; o.subject_to(x[3, ip] <= C['vcap'])
    val = T+pen+.0003*ca.sumsqr(w_)+C['wdw']*ca.sumsqr(w_[1:]-w_[:-1])+C['wda']*ca.sumsqr(a_[1:]-a_[:-1])+C['soft_b']*ca.sumsqr(x[6, :])
    if polish:
        val = ca.sumsqr(x-Q.T)+.05*ca.sumsqr(w_-B[None, :])+.05*ca.sumsqr(a_-A[None, :])
    o.minimize(val)
    o.set_initial(x, Q.T); o.set_initial(a_, A[None, :]); o.set_initial(w_, B[None, :]); o.set_initial(T, dt0*N)
    o.solver('ipopt', {'print_time': False}, {'print_level': 0, 'sb': 'yes', 'max_iter': C['limit'], 'tol': 1e-6, 'acceptable_tol': 1e-4, 'mu_strategy': 'adaptive', 'bound_relax_factor': 1e-9})
    try:
        res = o.solve()
    except RuntimeError:
        res = o.debug
    st = o.stats()
    print('status', st['return_status'], st['iter_count'], len(wl), 'infeas', st['iterations']['inf_pr'][-1], flush=True)
    return res.value(x).T, res.value(a_), res.value(w_), res.value(d_)


def report(gg, tag=''):
    Q, A, B, d_ = gg
    p, e = G.proj(Q[:, :2]); p = np.unwrap(p*2*np.pi/G.L)*G.L/2/np.pi
    t = np.arange(len(Q))*d_
    g = G.gap(Q[:, :2], Q[:, 4], True); l = (p > 26.59) & (p < 34.77)
    pp = np.interp([26.59, 34.77], p, t)
    print(tag, 'time %.3f (ref route %.2f -> lap %.2f) pass %.3f' % (t[-1], (i1-i0)*.025, 10.95+t[-1]-.025*(i1-i0), pp[1]-pp[0]), 'gap all', np.round(g.min(0), 3), np.round(p[g.argmin(0)], 1), 'pass gap', np.round(g[l].min(0), 3),
          'max beta %.3f wheel %.3f vmin %.2f' % (abs(Q[:, 6]).max(), abs(Q[:, 2]).max(), Q[:, 3].min()), flush=True)


gg = init(); report(gg, 'init')
wl = wallset(gg[0], .37+C['mg2'])
for i in range(C['it']):
    gg = solve(gg, wl, C['mg']+.02); report(gg, f'it{i}')
    new = wallset(gg[0], C['mg']+.021)-wl
    if not new and i >= 2: break
    wl = wallset(gg[0], .34+C['mg2'])
gg = solve(gg, wallset(gg[0], C['mg']+.05+C['mg2']), C['mg']+.0199, polish=True); report(gg, 'final')
Q, A, B, d_ = gg
# verify with the exact numpy physics
p = S.nominal(1); p['mu'][:] = S.MODEL['mu']*C['mu']/.75; p['csf'][:] = S.MODEL['csf']*C['csf']/.75
cmd = Q[:-1, 3]+A/3.9
x = Q[:1].copy(); xs = [x[0]]
for i in range(N):
    x = S.integrate(x, np.array([Q[i, 2]+B[i]/40]), cmd[i:i+1], p, dt=d_); xs.append(x[0])
print('open-loop replay error', np.round(abs(np.array(xs)-Q).max(0), 4))
np.savez(OUT, Q=Q, A=A, B=B, dt=d_, cfg=str(C))
pr, e = G.proj(Q[:, :2]); g = G.gap(Q[:, :2], Q[:, 4], True)
np.set_printoptions(precision=3, suppress=True, linewidth=170)
print(np.c_[pr, np.arange(N+1)*d_, e, Q[:, 3], Q[:, 2], Q[:, 6], g, np.r_[A, 0], np.r_[B, 0], np.r_[cmd, 0]][::5])
