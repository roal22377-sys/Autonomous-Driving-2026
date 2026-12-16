#!/bin/bash
# (5090 12/17 02:10) keeper-identical realeval (REAL_p50, tset16, 32 x 5 laps, seed 41) with a trajectory dump + loop_table.py. EXTRA env: e.g. SIM_* overrides
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; E=$W/handoff_5090/eval_1216; PY=/home/kh/venv/f1-5090/bin/python
D=${OUTD:-/tmp/loopeval_$$}; mkdir -p $D; YAML=${YAML:-$E/REAL_p50.yaml}
for tag in "$@"; do
  run=${tag%%_*}; ck=$R/$run/adapt/${tag#*_}.pt
  out=$(cd $W/../h2h_code/src/f1tenth && env $EXTRA TRAJ_DUMP=$D/$tag PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
     CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=6 timeout 1800 $PY ../../handoff_5090/tools/lap5_traj_lock.py $E/tset16 $YAML $ck --tracks Final1215L_l1207 --n 32 --seed 41 2>&1)
  f=$(echo "$out" | grep -m1 forward | sed -E 's/^ +//; s/forward: finished ([0-9]+\/[0-9]+)[^|]*\| 5-lap total ([0-9.]+) s.*/\1 \2 s/')
  dmp=$(ls $D/${tag}_*.npz 2>/dev/null | head -1)
  echo "$f | $([ -n "$dmp" ] && $PY $W/handoff_5090/tools/loop_table.py $E/tset16/maps_real/Final1215L_l1207.npz $dmp $tag)$(echo "$out" | grep -m1 -E 'Traceback|Error' | cut -c1-100)"
done
