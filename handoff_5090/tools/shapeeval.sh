#!/bin/bash
# (5090 12/17 01:20, NEWS 01:35) 5-lap REAL_p50 eval (32 runs, seed 41) WITH the car node's VESC shaper in the sim (tools/h2h_scen.py shape=1, env
# brake-onset limit off, shaped command into the RMA history) + zone time s 4.8-16.9 + shaper-changed share of zone steps.  SHAPE=0: without the shaper.
#   bash shapeeval.sh RUN_evalXM [...]
W=$(cd "$(dirname "$0")/../.." && pwd); E=$W/handoff_5090/eval_1216; R=$W/src/f1tenth/results/rma_final; PY=/home/kh/venv/f1-5090/bin/python
D=${OUTD:-/tmp/shapeeval_$$}; mkdir -p $D; CRS=$E/tset16/maps_real/Final1215L_l1207.npz
for tag in "$@"; do
  run=${tag%%_*}; ck=$R/$run/adapt/${tag#*_}.pt; [ -f "$ck" ] || ck=$R/${run}/adapt/${tag#*_}.pt
  sc="shape=${SHAPE:-1}"
  out=$(cd $W/../h2h_code/src/f1tenth && H2H_SCEN=$sc TRAJ_DUMP=$D/$tag PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 \
    CORNER_DRAG=0.5 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=6 PYTHONDONTWRITEBYTECODE=1 timeout 1200 $PY -c "
import os, sys, runpy
sys.path.insert(0, os.getcwd())
from utils import gpu_sim
if '$sc' == 'shape=1':
    gpu_sim.GpuF1Env.BRAKE_ONSET_VMAX = 0.0
else:     # (01:45, NEWS 01:35) car config: brake onset 4.0 m/s^2 / 0.3 s / below 4.0 m/s, slew_low 3 / 3 (shape=2 = the node shaper after them)
    for k_, v_ in (('BRAKE_ONSET_RATE', 4.0), ('BRAKE_ONSET_T', 0.3), ('BRAKE_ONSET_VMAX', 4.0), ('SLEW_LOW_DOWN', 3.0), ('SLEW_LOW_V', 3.0)):
        setattr(gpu_sim.GpuF1Env, k_, v_)
sys.argv = ['scen'] + sys.argv[1:]
runpy.run_path('$W/handoff_5090/tools/h2h_scen.py', run_name='__main__')
" $W/handoff_5090/tools/lap5_traj_lock.py $E/tset16 $E/REAL_p50.yaml $ck --tracks Final1215L_l1207 --n 32 --seed 41 2>&1)
  f=$(echo "$out" | grep -m1 -E "forward" | sed -E 's/^ +//' | cut -c1-120); dmp=$(ls $D/${tag}_*.npz 2>/dev/null | head -1)
  zt=$([ -n "$dmp" ] && $PY $W/handoff_5090/tools/sector_times.py $CRS $dmp 2>/dev/null | grep -oE "s 4.8-16.9[^|]*" | head -1)
  sz=$([ -n "$dmp" ] && [ "${SHAPE:-1}" != 0 ] && $PY $W/handoff_5090/tools/shaper_zone.py $CRS $dmp 2>/dev/null)
  echo "$tag ${sc} | $f | zone $zt | $sz | $(echo "$out" | grep -m1 -oE 'shaper changed [^|]*')$(echo "$out" | grep -m1 -E 'Traceback|Error' | cut -c1-120)"
done
