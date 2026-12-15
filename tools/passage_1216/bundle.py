'''bundle.py TRJ OUT : T_<trj>.npz + gains + options + the raw trajectory -> one file for the simulator / the car'''
import sys, json, numpy as np
t, out = sys.argv[1], sys.argv[2]
a = np.load(f'T_{t}.npz'); g = np.load(f'T_{t}_g.npz'); o = json.load(open(f'T_{t}.json')); z = np.load(f'{t}.npz')
import geom as G, stsim as S
if S.MODEL is not S.CB1: o['delay'] = S.MODEL['delay']
Q = z['Q']; A = z['A']; B = z['B']; s = np.unwrap(G.proj(Q[:, :2])[0]*2*np.pi/G.L)*G.L/2/np.pi
for q in sys.argv[3:]:
    k, v = q.split('='); o[k] = float(v)
np.savez_compressed(out, path=a['path'], chi=a['chi'], ds=a['ds'], cf=a['cf'], ref=a['ref'], K=a['K'], lspr=a['lspr'], vlow=a['vlow'], Lg_v=g['v'], Lg_L=g['L'], opts=json.dumps(o),
    traj=np.c_[np.arange(len(Q))*float(z['dt']), s, Q, np.r_[Q[:-1, 3]+A/3.9, Q[-1, 3]], np.r_[Q[:-1, 2]+B/40, Q[-1, 2]]],
    traj_cols='t lspr_s x y wheel speed yaw yaw_rate sideslip speed_cmd wheel_cmd', cfg=str(z['cfg'])+' | '+str(a['cfg'])+' | '+str(g['cfg']), L=G.L, model=json.dumps(S.MODEL), course='Final1215S_lspr')
print(out, o, 'lspr', a['lspr'][0], a['lspr'][-1])
