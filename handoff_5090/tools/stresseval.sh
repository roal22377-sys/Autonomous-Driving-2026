#!/bin/bash
# (5090 12/17 04:58, NEWS 04:28 / 04:30 acceptance) realeval 64 (REAL_p50, seed 41) STRESSED (h2h_scen pfz stale-preview bursts on) + lost-run positions +
# body clearance (min / p1 / p10 / median, cm) in the P41 sectors s 5-8 / 8.6-13 / 33-41.   PFZ=0 -> unstressed.   bash stresseval.sh RUN_evalXM [...]
W=$(cd "$(dirname "$0")/../.." && pwd); E=$W/handoff_5090/eval_1216; R=$W/src/f1tenth/results/rma_final; PY=/home/kh/venv/f1-5090/bin/python
D=${OUTD:-/tmp/stresseval_$$}; mkdir -p $D; CRS=$E/tset16/maps_real/Final1215L_l1207.npz; P=${PFZ:-0.01}
for tag in "$@"; do
  run=${tag%%_*}; ck=$R/$run/adapt/${tag#*_}.pt
  out=$(cd $W/../h2h_code/src/f1tenth && H2H_SCEN=pfz=$P TRAJ_DUMP=$D/${tag}_p$P PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 \
    LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 CUDA_VISIBLE_DEVICES=${DEV:+0} OMP_NUM_THREADS=6 PYTHONDONTWRITEBYTECODE=1 timeout 2400 nice -n 15 $PY -c "
import os, sys, runpy
sys.path.insert(0, os.getcwd())
sys.argv = ['scen'] + sys.argv[1:]
runpy.run_path('$W/handoff_5090/tools/h2h_scen.py', run_name='__main__')
" $W/handoff_5090/tools/lap5_traj_lock.py $E/tset16 $E/REAL_p50.yaml $ck --tracks Final1215L_l1207 --n 64 --seed 41 ${DEV:+--device $DEV} 2>&1)
  f=$(echo "$out" | grep -m1 forward | sed -E 's/^ +//; s/forward: finished ([0-9]+\/[0-9]+)[^|]*\| 5-lap total ([0-9.]+) s.*/\1 \2 s/'); dmp=$(ls $D/${tag}_p${P}_*.npz 2>/dev/null | head -1)
  lost=$($PY - $dmp $CRS <<'PYE'
import sys, numpy as np
D=np.load(sys.argv[1]); rl=np.load(sys.argv[2],allow_pickle=True)['raceline'].astype(float)
srl=np.r_[0,np.cumsum(np.linalg.norm(np.diff(np.r_[rl,rl[:1]],axis=0),axis=1))][:-1]
tr=D['tr']; ok=D['ok'].astype(bool); o=[]
for e in np.nonzero(~ok)[0]:
    q=tr[:,e]; k=np.nonzero(q[:,4]>.5)[0]; q=q[:k[0] if len(k) else len(q)]
    i=np.argmin((q[-2,0]-rl[:,0])**2+(q[-2,1]-rl[:,1])**2); o.append(f's {srl[i]:.1f} @{q[-1,3]:.0f}s')
print(', '.join(o) if o else 'none')
PYE
)
  cl=""; for w in 5,8 8.6,13 33,41; do cl="$cl | s $w body $($PY $W/handoff_5090/tools/hairpin_gap.py $CRS $dmp --win $w 2>/dev/null | grep -oE 'min/p1/p10/med [0-9. /]+cm' | sed 's/min\/p1\/p10\/med //')"; done
  echo "$tag pfz $P | $f | lost: $lost$cl"
done
