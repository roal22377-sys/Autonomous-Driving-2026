'''evalw.py weights.json traj [traj..]: build tables with the weights, run nom / rand / corner n=192 (new seeds). Keeps T_<traj>.npz / _g.npz'''
import sys, json, runpy, os
from ens import *
W = json.load(open(sys.argv[1])); trjs = sys.argv[2:]
TAB = ('R', 'Rp', 'qpsi', 'qr', 'qb', 'qd', 'qyp'); OBS = ('wr', 'wb', 'wpos', 'wpsi', 'sxy', 'syaw', 'wv'); TRK = ('kv', 'jp', 'dbias', 'kq')
for t in trjs:
    so = sys.stdout; sys.stdout = open(os.devnull, 'w')
    sys.argv = ['t', t+'.npz', 'T_'+t+'.npz', 'refs=t_'+t+'.npz']+[f'{k}={W[k]}' for k in TAB]; runpy.run_path('tables.py')
    sys.argv = ['o', 'T_'+t+'_g.npz']+[f'{k}={W[k]}' for k in OBS]; runpy.run_path('obsgain.py'); sys.stdout = so
    o = {k: W[k] for k in TRK}; o.update(bank=1, gain='T_'+t+'_g.npz'); json.dump({k: v for k, v in o.items() if k != 'gain'}, open('T_'+t+'.json', 'w'))
    tab = Tables('T_'+t+'.npz'); n = 192
    for mode, sd in (('nom', 11), ('rand', 12), ('corner', 13)):
        x, u, v = handoff(n, sd); sc = scen(n, sd, mode); X, U, E, tr = run(tab, sc, x, u, v, opts=o, T=5.3); mn, tt, arg, *_ = evalrun(X); summary(f'{t} {mode}', mn, tt, arg)
