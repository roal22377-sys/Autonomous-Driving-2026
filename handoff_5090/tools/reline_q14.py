"""12/15 11:55 (5060): build data/qspec14L from data/qspec14s: the 67 Q14F copies + 40 Q14O wall-shift variants get the 0.30 m
car-matched MLTS line data/lines_1215/maps_real/Qualify1214_l30s.npz (Q14V keep their own lines). Hard-link copy, re-lined files
are rewritten (unlinked first), qspec14s itself is untouched.  usage: python handoff_5090/tools/reline_q14.py"""
import glob, os, subprocess
import numpy as np
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
src, dst = f'{H}/data/qspec14s', f'{H}/data/qspec14L'
if not os.path.exists(dst):
    subprocess.check_call(['cp', '-al', src, dst])
line = dict(np.load(f'{H}/data/lines_1215/maps_real/Qualify1214_l30s.npz', allow_pickle=True))
n = 0
for f in sorted(glob.glob(f'{dst}/train_root/maps_real/Q14F*.npz') + glob.glob(f'{dst}/train_root/maps_real/Q14O*.npz')):
    d = dict(np.load(f, allow_pickle=True))
    if str(d.get('raceline_source', '')) == 'l1215_l30s':
        continue
    d['raceline'], d['raceline_v'], d['raceline_source'] = line['raceline'], line['raceline_v'], np.array('l1215_l30s')
    os.remove(f)
    np.savez(f, **d)
    n += 1
print('re-lined', n, 'files in', dst)
