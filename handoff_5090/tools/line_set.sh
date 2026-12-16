#!/bin/bash
# (5090 12/16 18:55, NEWS 18:50 P24 lever 2) training + evaluation sets for a NEW RACE LINE on Final1215L (= Final1216L):  line_set.sh <line.npz> <TAG>
#   data/qspec_L<TAG>/train_root/maps_real: the 160 FL80F copies of the course with the new line (FL80O / FL80V wall variants left out: they carry the old line)
#   data/qspec_L<TAG>/eval_root -> qspec_Final1216L80/eval_root;  eval_1216/tset_<TAG>/maps_real/Final1215L_l1207.npz = the new line (same file name)
# queue: TRAIN=qspec_L<TAG> TSET=eval_1216/tset_<TAG> (keeper / autogate / autop24 / newbest evaluate such a run on its own line)
set -e
H5=$(cd "$(dirname "$0")/.." && pwd); L=$(readlink -f "$1"); T=$2
src=$H5/data/qspec_Final1216L80; dst=$H5/data/qspec_L$T
mkdir -p $dst/train_root/maps_real $H5/eval_1216/tset_$T/maps_real
[ -e $dst/eval_root ] || ln -s $src/eval_root $dst/eval_root
for d in $(ls $src/train_root | grep -v maps_real); do [ -e $dst/train_root/$d ] || ln -s $src/train_root/$d $dst/train_root/$d; done
/home/kh/venv/f1-5090/bin/python - "$L" $src/train_root/maps_real $dst/train_root/maps_real $H5/eval_1216/tset_$T/maps_real/Final1215L_l1207.npz <<'PY'
import sys, glob, os, numpy as np
line, srcd, dstd, ev = sys.argv[1:5]
z = np.load(line, allow_pickle=True)
for f in sorted(glob.glob(os.path.join(srcd, 'FL80F*.npz'))):
    d = dict(np.load(f, allow_pickle=True))
    assert d['occupancy'].shape == z['occupancy'].shape and (d['occupancy'] == z['occupancy']).mean() > 0.999, f
    d['raceline'], d['raceline_v'], d['raceline_source'] = z['raceline'], z['raceline_v'], z['raceline_source']
    np.savez(os.path.join(dstd, os.path.basename(f)), **d)
d = dict(np.load(line, allow_pickle=True)); np.savez(ev, **d)
print(f'{len(glob.glob(os.path.join(dstd, "*.npz")))} training tracks + eval {ev} with line {z["raceline_source"]}')
PY
