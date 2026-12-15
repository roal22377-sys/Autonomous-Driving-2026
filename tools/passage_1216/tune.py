'''random local search of table weights / tracker options on the corner + rand ensembles. tune.py TRAJ REFS OUT minutes seed'''
import sys, time, subprocess, os, json, numpy as np
trj, refs, out, mins, seed = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5])
import runpy
from ens import *
import tracker
g = np.random.default_rng(seed); n = 96
P0 = dict(R=300., Rp=2., qpsi=20., qr=.2, qb=2., qd=1., qyp=.5, wr=.25, wb=.01, wpos=.004, wpsi=.004, sxy=.03, syaw=.025, wv=.06, kv=.5, jp=.02, dbias=.1, kq=.03)
TAB = ('R', 'Rp', 'qpsi', 'qr', 'qb', 'qd', 'qyp'); OBS = ('wr', 'wb', 'wpos', 'wpsi', 'sxy', 'syaw', 'wv'); TRK = ('kv', 'jp', 'dbias', 'kq')
if len(sys.argv) > 6: P0.update(json.load(open(sys.argv[6])))
tag = f'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/tmp_{os.getpid()}'
hand = [handoff(n, 1), handoff(n, 2)]
scs = [scen(n, 3, 'corner'), scen(n, 4, 'rand')]
scs[0]['bias'] = .02; scs[0]['dknow'] = .25
scs.append(scen(n, 5, 'rand')); hand.append(None)
def ev(P, full=False, keep=None):
    t = keep or tag
    sys.argv = ['tables.py', trj, t+'.npz', 'refs='+refs]+[f'{k}={P[k]}' for k in TAB]
    so = sys.stdout; sys.stdout = open(os.devnull, 'w')
    try:
        runpy.run_path('tables.py'); sys.argv = ['obsgain.py', t+'_g.npz']+[f'{k}={P[k]}' for k in OBS]; runpy.run_path('obsgain.py')
    finally: sys.stdout = so
    tab = Tables(t+'.npz'); J = 0; o = {k: P[k] for k in TRK}; o.update(bank=1, gain=t+'_g.npz'); info = []
    for h_, sc in zip(hand, scs):
        x, u, v = standing(tab, n, 6) if h_ is None else h_
        import copy
        X, U, E, tr = run(tab, copy.deepcopy(sc), x, u, v, opts=o, T=5.2 if h_ is not None else 7.)
        mn, tt, arg, *_ = evalrun(X, slo=21.2 if h_ is not None else 20.); m = mn.min(1)
        J += np.mean(np.clip(.10-m, 0, None)**2)*1e4+.02*np.mean(m <= 0)*1e2; info.append((int((m <= 0).sum()), int((m < .05).sum()), round(float(np.percentile(m, 5)), 3), round(float(np.median(m)), 3), round(float(np.nanmean(tt)), 3)))
    return J, info
best, inf = ev(P0); P = dict(P0); print('start', round(best, 3), inf, flush=True); t0 = time.time(); sg = .5; k = 0
while time.time()-t0 < mins*60:
    Q = dict(P); ks = g.choice(list(P0), g.integers(1, 5), replace=False)
    for q in ks:
        if q in ('dbias',): Q[q] = P[q]+g.normal()*.2*sg*2
        elif q in ('Rp', 'qyp'): Q[q] = max(P[q]+g.normal()*sg, 0.)
        else: Q[q] = P[q]*np.exp(g.normal()*sg*1.2)
    try: J, inf = ev(Q)
    except Exception as ex: continue
    k += 1
    if J < best:
        best, P = J, Q; print(k, round(best, 3), inf, {q: round(P[q], 4) for q in ks}, flush=True); json.dump(P, open(out+'.json', 'w'))
    sg = max(.15, sg*.995)
ev(P, keep=out); print('final', k, best, P)
