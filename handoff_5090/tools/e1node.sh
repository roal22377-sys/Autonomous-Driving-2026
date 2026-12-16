#!/bin/bash
# (5090 12/17 01:15, NEWS 01:55) E1 trailing probe (autoh2h T: one opponent 0.6-0.9 x plan 3-10 m ahead, planner + hard cap, REAL_p50) with the car
# node's TRAIL steering mirrored (h2h_code utils/gpu_h2h.py trail_expert_sec*): race-line Stanley (2.0 / 0.8 / 0.10 s) below 2.5 m/s while trailing
# and, latched after TRAIL, below 6 m/s in s 0-19 / 24-48 (released 1 s after TRAIL / the cap ended), with the curvature ceiling (4.2 / 3.5).
#   bash e1node.sh RUN_evalXM [...]     -> one line per checkpoint (MODE=old: the old expert, below 2 m/s only)
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; CODE=$W/../h2h_code/src/f1tenth; PY=/home/kh/venv/f1-5090/bin/python
SAFE="safe_gap=1.8,safe_a_ego=2.5,safe_a_opp=5.4,safe_t_react=0.4,free_margin=0.15,ot_width=0.68"
NODE="trail_expert_below=2.5,trail_expert_sec=0:19:24:48,trail_expert_sec_v=6.0,trail_expert_release=1.0,trail_expert_gains=2.0:0.8:0.10,trail_curv_alat=4.2,trail_curv_abrake=3.5"
[ "$MODE" = old ] && NODE="trail_expert_below=2.0"
for tag in "$@"; do
  run=${tag%%_*}; ck=$R/$run/adapt/${tag#*_}.pt; trk=$W/handoff_5090/eval_1216/tset16/maps_real/Final1215L_l1207.npz
  tsx=$(awk -v r=$run '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null); [ -n "$tsx" ] && [ -f $tsx/maps_real/Final1215L_l1207.npz ] && trk=$tsx/maps_real/Final1215L_l1207.npz
  out=$( (cd $CODE && env PROC_NOISE=0.025,0.005,0.015,0.1,0.2 CORNER_DRAG=0.5 PYTHONDONTWRITEBYTECODE=1 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 \
      CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 timeout 1200 $PY $W/handoff_5090/tools/h2h_probe_final.py $ck --track $trk --override $W/handoff_5090/eval_1216/REAL_p50.yaml \
      --n 32 --planner 1 --hard_cap 1 --extra "ot_sectors=0.354:0.545,static_prob=0.0,respawn=false,$SAFE,$NODE" ${TRACE:+--trace $TRACE/${tag}_${MODE:-node}.npz} 2>&1 < /dev/null) )
  l=$(echo "$out" | grep -m1 "contact with the opponent" | sed -E 's/contact with the opponent/contact/; s/ \(runs with[^)]*\)//; s/closest free distance median/closest/; s/planner 1: //; s/^ +//')
  echo "$tag ${MODE:-node} | T: $l | $(echo "$out" | grep -m1 '\[node trail\]')"
done
