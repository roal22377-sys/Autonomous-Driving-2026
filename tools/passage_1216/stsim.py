'''batched numpy copy of the CB1 single-track physics (gpu_sim._dyn / integrate / step command path), CB1_p50 nominal + options of the short_now evaluation
state: x y delta v psi r beta'''
import numpy as np
LF, LR, H, M, I = .19, .15, .074, 3.74, .04712
MU0, CSF0, CSR0 = .75, 4.718, 5.4562
G = 9.81
DT = .025


# the car as identified from 5 car logs on the final map (car/sysid3.py, mu fixed at 1.05): 3.9x the sim's yaw inertia, 4.3 steps pure delay
CARFIT = dict(mu=1.05, csf=3.314, csr=6.333, I=.04712*3.904, rl=3.618, lock_l=.440, lock_r=.447, k_l=1.089, k_r=.992, delay=4.277, off=-.023, kb0=.135)
CB1 = dict(mu=MU0, csf=CSF0*.75, csr=CSR0, I=I, rl=2.65, lock_l=.46, lock_r=.46, k_l=1.05, k_r=.90, delay=6., off=0., kb0=.195)
import os
MODEL = {'car': CARFIT, 'car0': dict(CARFIT, off=0.)}.get(os.environ.get('MDL', ''), CB1)          # car0: the simulator has no steering trim


def nominal(n, m=None):
    m = MODEL if m is None else m; o = np.ones(n); p = nominal0(n)
    for k in ('mu', 'csf', 'csr', 'I', 'rl', 'lock_l', 'lock_r', 'k_l', 'k_r', 'off', 'kb0'): p[k] = o*m[k]
    return p


def nominal0(n):
    o = np.ones(n)
    return dict(mu=o*MU0, csf=o*CSF0*.75, a_acc=o*5.1, a_brk=o*5.3, lock_l=o*.46, lock_r=o*.46, k_l=o*1.05, k_r=o*.90,
                gain=o*3.9, fc_b=o*.4, fc_d=o*.5, loadx_b=o*.2, sdelay=np.full(n, 6), vdelay=np.full(n, 1), vscale=o*1.0, drag=1.0, odom=o*1.0)


def dyn(X, sv, a, p, alim):
    d, V, psi, r, b = X[:, 2], X[:, 3], X[:, 4], X[:, 5], X[:, 6]
    uac = np.where(V > 7.319, alim*7.319/np.maximum(V, 1e-9), alim)
    a = np.where(((V <= -8) & (a <= 0)) | ((V >= 8) & (a >= 0)), 0., np.where(a <= -alim, -alim, np.where(a >= uac, uac, a)))
    L = LF+LR
    sv = np.clip(sv, -p['rl'], p['rl'])
    td = np.tan(d)
    bh = np.arctan(td*LR/L)
    bdk = (1/(1+(td*LR/L)**2))*(LR/(L*np.cos(d)**2))*sv
    fk = np.stack([V*np.cos(psi+bh), V*np.sin(psi+bh), sv, a, V*np.cos(bh)*td/L,
                   (1/L)*(a*np.cos(b)*td-V*np.sin(b)*td*bdk+(V*np.cos(b)*sv)/np.cos(d)**2), bdk], 1)
    Vs = np.where(V < .5, 1., V)
    ah = a*H*np.where(a < 0, p['loadx_b'], 1.0)
    Fzf = M*(G*LR-ah)/L
    Fzr = M*(G*LF+ah)/L
    af = d-b-LF*r/Vs
    ar = -b+LR*r/Vs
    mu = p['mu']
    ffm = mu*Fzf
    Fyf = ffm*np.tanh(mu*p['csf']*Fzf*af/ffm)
    frm = 1.15*mu*Fzr
    Fxr = M*a*np.where(a < 0, p['fc_b'], p['fc_d'])
    frm = np.sqrt(np.maximum(frm**2-Fxr**2, 0)+(.1*frm)**2)
    Fyr = frm*np.tanh(mu*p['csr']*Fzr*ar/frm)
    av = a-p['drag']*(Fyf*np.sin(d-b)-Fyr*np.sin(b))/M
    fd = np.stack([V*np.cos(psi+b), V*np.sin(psi+b), sv, av, r, (LF*Fyf-LR*Fyr)/p['I'], (Fyf+Fyr)/(M*Vs)-r], 1)
    return np.where((V < .5)[:, None], fk, fd)


def integrate(X, steer, speed, p, dt=DT, sub=None):
    '''one control step; steer = wheel target, speed = speed target after the delays'''
    v = X[:, 3]
    diff = speed-v
    alim = np.where(speed < v-1e-3, p['a_brk'], p['a_acc'])
    acc = np.where(v >= 0, p['gain']*diff, 2*alim/8.*diff)
    sv = np.clip(40*(steer-X[:, 2]), -p['rl'], p['rl'])
    k1 = dyn(X, sv, acc, p, alim)
    k2 = dyn(X+dt*k1/2, sv, acc, p, alim)
    k3 = dyn(X+dt*k2/2, sv, acc, p, alim)
    k4 = dyn(X+dt*k3, sv, acc, p, alim)
    return X+dt/6*(k1+2*k2+2*k3+k4)


def link(x, p):
    '''normalized steering command -> wheel angle target'''
    x = x+p.get('off', 0.); a = np.clip(np.abs(x), 0, 1)
    lock = np.where(x > 0, p['lock_l'], p['lock_r'])
    k = np.where(x > 0, p['k_l'], p['k_r'])
    return np.sign(x)*lock*a*(k+(1-k)*a*a)


def unlink(d, m=None):
    '''wheel angle -> normalized command (the model's linkage)'''
    m = MODEL if m is None else m; lock_l, lock_r, k_l, k_r = (m[k] for k in ('lock_l', 'lock_r', 'k_l', 'k_r'))
    lock = np.where(d > 0, lock_l, lock_r)
    k = np.where(d > 0, k_l, k_r)
    r = np.clip(np.abs(d)/lock, 0, 1)
    x = r.copy()
    for _ in range(6):
        f = x*(k+(1-k)*x*x)-r
        x = np.clip(x-f/np.maximum(k+3*(1-k)*x*x, 1e-3), 0, 1)
    return np.clip(np.sign(d)*x-m['off'], -1., 1.)


def model(X, steer, speed, p, dt=DT, vk=1.0):
    '''the tracker's own model: integrate() above vk; below it a quasi-steady bicycle (the single-track tires are stiff at low speed: RK4 at
    25 ms is unstable below ~0.65 m/s)'''
    Y = integrate(X, steer, speed, p, dt)
    lo = X[:, 3] < vk
    if lo.any():
        q = X[lo]; v = np.maximum(q[:, 3], 0.); L = LF+LR
        al = np.where(speed[lo] < v-1e-3, p['a_brk'][lo], p['a_acc'][lo])
        a = np.clip(p['gain'][lo]*(speed[lo]-v), -al, al); v1 = np.maximum(v+a*dt, 0.); vm = .5*(v+v1)
        d1 = q[:, 2]+dt*np.clip(40*(steer[lo]-q[:, 2]), -p['rl'][lo], p['rl'][lo]); dm = .5*(q[:, 2]+d1)
        rf = lambda w, d: w*np.tan(d)/(L*(1+(.040+.27*d*d)*w*w))            # understeer factor of the CB1 tires at small slip
        kb = p['kb0'][lo]; bf = lambda w, d: np.tan(d)*LR/L*(1-(kb+.17*d*d)*w*w)              # quasi-steady sideslip
        r = rf(vm, dm); b = bf(vm, dm); ps = q[:, 4]+r*dt; c = q[:, 4]+.5*r*dt+b
        Y[lo] = np.c_[q[:, 0]+vm*np.cos(c)*dt, q[:, 1]+vm*np.sin(c)*dt, d1, v1, ps, rf(v1, d1), bf(v1, d1)]
    return Y
