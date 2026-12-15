'''(5090) 5-lap totals from lap5_traj_lock TRAJ_DUMP npz files (when the text output is lost): per env, elapsed at the first
done step (finished envs only = 'ok'). usage: python npz_total.py dump_0.npz [...]'''
import sys, numpy as np
for f in sys.argv[1:]:
    D = np.load(f); tr, ok = D['tr'], D['ok'].astype(bool)
    tot = []
    for e in np.flatnonzero(ok):
        el, dn = tr[:, e, 3], tr[:, e, 4]
        tot.append(el[dn < 0.5].max())
    print(f'{f.split("/")[-1]}: finished {ok.sum()}/{len(ok)} 5-lap total {np.mean(tot):.2f}')
