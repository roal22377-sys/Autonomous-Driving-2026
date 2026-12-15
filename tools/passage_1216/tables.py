'''progress-indexed tracking tables from an optimized passage trajectory: reference families over speed (c = 0 slow .. 1 plan speed), LQR steering
gains and fixed-gain observer gains on a uniform arc-length grid. python tables.py traj.npz OUT key=val ...'''
import sys, numpy as np, casadi as ca
import stsim as S, geom as G
TRJ, OUT = sys.argv[1], sys.argv[2]
C = dict(vlow=1.4, ds=.05, qy=400., qpsi=20., qr=.2, qb=2., qd=1., qdd=0., R=40., sxy=.03, syaw=.02, sv=.05, wpos=.004, wpsi=.004, wv=.06, wr=.25, wb=.01, wd=.015, csf=.75, scale=1.0, refs='', Rp=2.0, qyp=0.)
for q in sys.argv[3:]:
    k, v = q.split('='); C[k] = type(C[k])(v)
z = np.load(TRJ); Q, A, B, d_ = z['Q'], z['A'], z['B'], float(z['dt'])
lf, lr, h, m, I = S.LF, S.LR, S.H, S.M, S.I
DT = .025
CF = np.array([0., .25, .5, .75, 1.])


def mkstep():
    X = ca.SX.sym('x', 7); a = ca.SX.sym('a'); w = ca.SX.sym('w'); dt = ca.SX.sym('dt')
    cf, cr, mu = S.MODEL['csf']*C['csf']/.75, S.MODEL['csr'], S.MODEL['mu']; I = S.MODEL['I']
    x, y, d, v, p, r, b = ca.vertsplit(X); ab = ca.sqrt(a*a+1e-5)
    ah = h*(.6*a+.4*ab); fx = .45*a+.05*ab
    fz = mu*(9.81*lr-ah)/.34; rz = mu*(9.81*lf+ah)/.34
    fm = ca.sqrt(ca.fmax((1.15*rz)**2-fx**2, 0)+(.115*rz)**2)
    ff = fz*ca.tanh(cf*(d-b-lf*r/v)); fr = fm*ca.tanh(cr*rz*(-b+lr*r/v)/fm)
    f = ca.Function('f', [X, a, w], [ca.vertcat(v*ca.cos(p+b), v*ca.sin(p+b), w, a-ff*ca.sin(d-b)+fr*ca.sin(b), r, m*(lf*ff-lr*fr)/I, (ff+fr)/v-r)])
    k1 = f(X, a, w); k2 = f(X+dt*k1/2, a, w); k3 = f(X+dt*k2/2, a, w); k4 = f(X+dt*k3, a, w)
    return ca.Function('step', [X, a, w, dt], [X+dt*(k1+2*k2+2*k3+k4)/6])


step = mkstep()
from scipy.interpolate import CubicSpline
sig = np.r_[0, np.cumsum(np.hypot(*np.diff(Q[:, :2], axis=0).T))]
PS = CubicSpline(sig, Q[:, :2]); VS = CubicSpline(sig, Q[:, 3]); PSI = CubicSpline(sig, Q[:, 4])
grid = np.arange(0, sig[-1], C['ds']); ng = len(grid)


def family(c):
    '''path at the speed vlow + c (v - vlow): states along a 25 ms time grid'''
    fine = np.linspace(0, sig[-1], 4000)
    vf = np.minimum(C['vlow']+c*(VS(fine)-C['vlow']), VS(fine))
    vf = np.maximum(vf, 1.1)
    t = np.r_[0, np.cumsum(np.diff(fine)/(.5*(vf[1:]+vf[:-1])))]
    n = int(t[-1]/DT); tk = np.arange(n+1)*DT
    sk = np.interp(tk, t, fine); P = PS(sk); vk = np.interp(sk, fine, vf)
    o = ca.Opti(); x = o.variable(7, n+1); a = o.variable(1, n); w = o.variable(1, n)
    o.subject_to(x[:, 1:] == step(x[:, :-1], a, w, DT))
    o.subject_to(o.bounded(-min(S.MODEL['lock_l'], S.MODEL['lock_r']), x[2, :], min(S.MODEL['lock_l'], S.MODEL['lock_r']))); o.subject_to(o.bounded(-S.MODEL['rl'], w, S.MODEL['rl'])); o.subject_to(o.bounded(-.35, x[6, :], .35)); o.subject_to(o.bounded(.9, x[3, :], 8.2))
    o.subject_to(o.bounded(-5.3, a, 5.1))
    o.minimize(1e3*ca.sumsqr(x[:2, :]-P.T)+ca.sumsqr(x[3, :]-vk[None, :])+1e-3*ca.sumsqr(w)+2e-3*ca.sumsqr(w[1:]-w[:-1])+1e-4*ca.sumsqr(a[1:]-a[:-1]))
    dP = PS(sk, 1); chi = np.unwrap(np.arctan2(dP[:, 1], dP[:, 0])); kap = np.gradient(chi, sk)
    chi += np.round((Q[0, 4]-chi[0])/2/np.pi)*2*np.pi
    b0 = np.clip(kap*lr-.02*vk**2*kap, -.2, .2)
    o.set_initial(x, np.vstack((P.T, np.clip(.36*kap, -.45, .45), vk, chi-b0, kap*vk, b0))); o.set_initial(a, np.clip(np.gradient(vk, DT)[:-1], -5, 5)[None]); o.set_initial(w, 0)
    o.solver('ipopt', {'print_time': False}, {'print_level': 0, 'sb': 'yes', 'max_iter': 300, 'tol': 1e-6})
    try: r = o.solve()
    except RuntimeError: r = o.debug
    X = r.value(x).T; a = r.value(a); w = r.value(w)
    print('family c %.2f n %d %s path err max %.3f mean %.4f, wheel max %.3f beta max %.3f v %.2f..%.2f' % (c, n, o.stats()['return_status'], np.hypot(*(X[:, :2]-P).T).max(), np.hypot(*(X[:, :2]-P).T).mean(), abs(X[:, 2]).max(), abs(X[:, 6]).max(), X[:, 3].min(), X[:, 3].max()), flush=True)
    return X, a, w


def lin(X, a, w, p):
    '''discrete linearization of one 25 ms step w.r.t. state and the wheel target (through the servo), speed command held by the loop'''
    n = len(a); cmd = X[:-1, 3]+a/3.9; u = X[:-1, 2]+w/40.
    e = np.r_[1e-4, 1e-4, 1e-4, 1e-3, 1e-4, 1e-3, 1e-4]
    AA = np.zeros((n, 7, 7)); BB = np.zeros((n, 7))
    kv = C.get('kv', 0.)
    for i in range(7):
        E = np.zeros(7); E[i] = e[i]
        AA[:, :, i] = (S.integrate(X[:-1]+E, u, cmd, p)-S.integrate(X[:-1]-E, u, cmd, p))/(2*e[i])
    # without the servo rate clip: perturb around targets reachable in the step
    BB[:] = (S.integrate(X[:-1], u+1e-4, cmd, p)-S.integrate(X[:-1], u-1e-4, cmd, p))/2e-4
    sat = np.abs(w) > S.MODEL['rl']-.05
    if sat.any():                  # at the rate limit the clip hides du: use the unsaturated sensitivity (d delta' = du)
        lu = X[:-1, 2]
        Bu = (S.integrate(X[:-1], lu+1e-4, cmd, p)-S.integrate(X[:-1], lu-1e-4, cmd, p))/2e-4
        BB[sat] = Bu[sat]
    return AA, BB


def rot(chi):
    '''world -> path frame: [lat, psi, r, beta, delta, v, lon] from [x y delta v psi r beta]'''
    n = len(chi); T = np.zeros((n, 7, 7)); c, s = np.cos(chi), np.sin(chi)
    T[:, 0, 0], T[:, 0, 1] = -s, c; T[:, 6, 0], T[:, 6, 1] = c, s
    T[:, 1, 4] = 1; T[:, 2, 5] = 1; T[:, 3, 6] = 1; T[:, 4, 2] = 1; T[:, 5, 3] = 1
    return T


REF = np.zeros((len(CF), ng, 8)); KK = np.zeros((len(CF), ng, 7)); LL = np.zeros((len(CF), ng, 7, 4))
rf = np.load(C['refs']) if C['refs'] else None
saveX = {}
for ic, c in enumerate(CF):
    if rf is not None:
        X, a, w = rf[f'X{ic}'], rf[f'a{ic}'], rf[f'w{ic}']
    else:
        X, a, w = family(c)
    saveX[f'X{ic}'], saveX[f'a{ic}'], saveX[f'w{ic}'] = X, a, w
    n = len(a); p = S.nominal(n)
    AA, BB = lin(X, a, w, p)
    chi = X[:, 4]+X[:, 6]; T = rot(chi)
    Ab = np.einsum('kij,kjl,kml->kim', T[1:], AA, T[:-1]); Bb = np.einsum('kij,kj->ki', T[1:], BB)
    Ab[:, :, 6] = 0.; Ab[:, 6, :] = 0.; Bb[:, 6] = 0.             # along-track error removed by the projection onto the path
    Wc = np.diag([C['qy'], C['qpsi'], C['qr'], C['qb'], C['qd'], 0., 0.])
    P = Wc*8; K = np.zeros((n+1, 7))
    for k in reversed(range(n)):
        b = Bb[k]; A_ = Ab[k]; Rk = C['R']*(max(X[k, 3], 1.5)/2.)**C['Rp']; Wc[0, 0] = C['qy']*(max(X[k, 3], 1.5)/2.)**C['qyp']
        # cost on the wheel movement (u - delta): R (u - delta)^2 -> cross term
        S_ = np.zeros(7); S_[4] = -Rk
        den = Rk+b@P@b
        K[k] = (b@P@A_+S_)/den
        Pn = Wc.copy(); Pn[4, 4] += Rk
        P = Pn+A_.T@P@A_-np.outer(K[k], K[k])*den; P = (P+P.T)/2
    K[n] = K[n-1]
    # observer: Kalman filter covariance along the family, measurements [lat, lon, psi, v]
    H = np.zeros((4, 7)); H[0, 0] = H[1, 6] = H[2, 1] = H[3, 5] = 1
    Aw = np.einsum('kij,kjl,kml->kim', T[1:], AA, T[:-1])
    Vn = np.diag([C['sxy'], C['sxy'], C['syaw'], C['sv']])**2; Wn = np.diag([C['wpos'], C['wpsi'], C['wr'], C['wb'], C['wd'], C['wv'], C['wpos']])**2
    Pk = np.diag([.03, .03, .3, .03, .03, .1, .03])**2; Lg = np.zeros((n+1, 7, 4))
    for k in range(n+1):
        Lg[k] = Pk@H.T@np.linalg.inv(H@Pk@H.T+Vn); Pk = (np.eye(7)-Lg[k]@H)@Pk
        if k < n: Pk = Aw[k]@Pk@Aw[k].T+Wn; Pk = (Pk+Pk.T)/2
    sg = np.r_[0, np.cumsum(np.hypot(*np.diff(X[:, :2], axis=0).T))]; sg = sg+0.              # (arc length of the family's own states: same path from its start)
    f = lambda y: np.stack([np.interp(grid, sg, y[:, i]) for i in range(y.shape[1])], 1)
    u = np.r_[X[:-1, 2]+w/40., X[-1, 2]]; acmd = np.r_[X[:-1, 3]+a/3.9, X[-1, 3]]
    REF[ic] = f(np.c_[X[:, 4], X[:, 5], X[:, 6], X[:, 2], X[:, 3], u, acmd, np.r_[a, a[-1]]])
    KK[ic] = f(K); LL[ic] = f(Lg.reshape(n+1, 28)).reshape(ng, 7, 4)
path = PS(grid); dp = PS(grid, 1); chi = np.unwrap(np.arctan2(dp[:, 1], dp[:, 0]))
chi += np.round((REF[-1, 0, 0]-chi[0])/2/np.pi)*2*np.pi
ls = np.unwrap(G.proj(path)[0]*2*np.pi/G.L)*G.L/2/np.pi
np.savez(OUT, path=path, chi=chi, ds=C['ds'], cf=CF, ref=REF, K=KK, Lg=LL, lspr=ls, vlow=C['vlow'], cfg=str(C), vref=REF[-1, :, 4], **saveX)
np.set_printoptions(precision=3, suppress=True, linewidth=170)
print('K (plan speed) lat psi r beta delta v'); print(np.c_[ls, REF[-1, :, 4], KK[-1]][::30]); print('slow'); print(KK[0][::60])
print('Lg plan', LL[-1][200])
