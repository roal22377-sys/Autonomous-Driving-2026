'''speed-scheduled steady-state observer gains (straight driving, body frame) -> obs_gain.npz'''
import sys, numpy as np, stsim as S
C = dict(sxy=.03, syaw=.025, sv=.06, wpos=.004, wpsi=.004, wv=.06, wr=.25, wb=.01, wd=.0)
for q in sys.argv[2:]:
    k, v = q.split('='); C[k] = float(v)
VG = np.arange(.5, 8.26, .25); LV = []
for v in VG:
    X0 = np.array([[0, 0, 0, max(v, .55), 0, 0, 0.]]); p = S.nominal(1)
    A = np.zeros((7, 7))
    for i in range(7):
        e = np.zeros(7); e[i] = 1e-4
        A[:, i] = (S.integrate(X0+e, X0[:, 2], X0[:, 3], p)-S.integrate(X0-e, X0[:, 2], X0[:, 3], p))[0]/2e-4
    A[:, 2] = 0.; 
    for i in (2,):                                   # wheel angle: follows its own command model
        e = np.zeros(7); e[2] = 1e-4
        A[:, 2] = (S.integrate(X0+e, np.zeros(1), X0[:, 3], p)-S.integrate(X0-e, np.zeros(1), X0[:, 3], p))[0]/2e-4
    H = np.zeros((4, 7)); H[0, 0] = H[1, 1] = H[2, 4] = H[3, 3] = 1             # x lon, y lat, psi, v
    Vn = np.diag([C['sxy'], C['sxy'], C['syaw'], C['sv']])**2
    W = np.diag([C['wpos'], C['wpos'], C['wd'], C['wv'], C['wpsi'], C['wr'], C['wb']])**2
    P = np.diag([.05]*7)**2
    for _ in range(4000):
        L = P@H.T@np.linalg.inv(H@P@H.T+Vn); P = (np.eye(7)-L@H)@P; P = A@P@A.T+W; P = (P+P.T)/2
    LV.append(L)
np.savez(sys.argv[1], v=VG, L=np.array(LV), cfg=str(C))
np.set_printoptions(precision=3, suppress=True)
print('v 2.5', LV[8]); print('v 6', LV[22])
