'''speed-scheduled observer gains with a wheel-offset disturbance state (8 states) -> dict(v, L [nv, 8, 4], decay)'''
import numpy as np, stsim as S
VG = np.arange(.5, 8.26, .25)
def design(m=None, sxy=.015, syaw=.010, sv=.06, wpos=.004, wpsi=.003, wv=.06, wr=.30, wb=.01, wdb=.010, tdb=.5):
    LV = []; dec = np.exp(-S.DT/tdb)
    for v in VG:
        X0 = np.array([[0, 0, 0, max(v, 1.0), 0, 0, 0.]]); p = S.nominal(1, m); A = np.zeros((8, 8))
        for i in range(7):
            e = np.zeros(7); e[i] = 1e-4; u = np.zeros(1) if i == 2 else X0[:, 2]
            A[:7, i] = (S.integrate(X0+e, u, X0[:, 3], p)-S.integrate(X0-e, u, X0[:, 3], p))[0]/2e-4
        A[:7, 7] = (S.integrate(X0, np.full(1, 1e-4), X0[:, 3], p)-S.integrate(X0, np.full(1, -1e-4), X0[:, 3], p))[0]/2e-4
        A[7, 7] = dec
        H = np.zeros((4, 8)); H[0, 0] = H[1, 1] = H[2, 4] = H[3, 3] = 1
        Vn = np.diag([sxy, sxy, syaw, sv])**2; W = np.diag([wpos, wpos, 1e-6, wv, wpsi, wr, wb, wdb])**2; P = np.diag([.05]*8)**2
        for _ in range(1500):
            L = P@H.T@np.linalg.inv(H@P@H.T+Vn); P = (np.eye(8)-L@H)@P; P = A@P@A.T+W; P = (P+P.T)/2
        L[2] = 0.; LV.append(L)
    return VG, np.array(LV), dec
