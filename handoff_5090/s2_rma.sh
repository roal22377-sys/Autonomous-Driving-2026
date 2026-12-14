#!/bin/bash
# (5090) S2 = a full RMA round in the CURRENT physics (team NEWS 12/15 02:20): teacher (privileged z) -> student (phi, history 240)
# -> adapt (pi on z_hat), one GPU slot, hard stop at STOP_AT (default 08:30) whatever stage it reached.
# Physics / data: sim_override_1214_brake_sym_p50 (plan 5.0) + loadx U[0.0, 0.4] symmetric (12/15 02:50 agreement), qspec14s, E4.
# (240 = the first attempt on U[0.4, 1.0], stopped at teacher 601M when the over-rotation was found.)
# Teacher warm start: 91@250M (its base_module + the frozen teacher encoder it carries from the 89 lineage; 89@300M is not on
# this PC). Results: results/rma_main1205/<IDX>/{teacher,student,adapt}/eval*.pt, logs train_<IDX>_<phase>.log.
# start (venv active): IDX=240 PY=python setsid nohup bash handoff_5090/s2_rma.sh > /dev/null 2>&1 < /dev/null &
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; R=$F/results/rma_main1205; PY=${PY:-python}; IDX=${IDX:-240}
STOP_AT=${STOP_AT:-14:00}; TB=${TB:-1.3e9}; SB=${SB:-3e8}; AB=${AB:-4e8}
CS=$W/handoff_5090/data/carstarts_q14_2103.npz
PHYS="loadx_brake=${LXMAX:-0.4} loadx_brake_min=${LXMIN:-0.0} loadx_acc=1.0 loadx_left_only=0 car_starts=$CS car_start_p=0.05 car_start_tag=Q14F"   # (02:30) corrected range U[0.0, 0.4]
left() { echo $(( $(date -d "$(date +%F) $STOP_AT" +%s) + ( $(date +%H) > 12 ? 86400 : 0 ) - $(date +%s) )); }
phase() {  # name steps extra-SET
  local s=$(left); [ $s -le 120 ] && { echo "s2 $IDX $1 skipped (stop time) $(date '+%m-%d %T')" >> $R/runs_5090.log; return 1; }
  echo "s2 $IDX $1 start $(date '+%m-%d %T') steps $2 time left ${s}s" >> $R/runs_5090.log
  (cd $W && IDX=$IDX TRAIN=qspec14s OV=configs/task/sim_override_1214_brake_sym_p50.yaml SEED=21 STEPS=$2 START=results/rma_main1205/91/adapt/eval250M.pt \
     SET="$PHYS $3" PY=$PY bash handoff_5090/run_recipe.sh) &
  local pid=$!
  while kill -0 $pid 2>/dev/null; do     # hard stop: interrupt the trainer itself (its last eval checkpoint stays)
    if [ $(left) -le 0 ]; then pkill -INT -f "[a]lgo_idx $IDX "; sleep 30; pkill -f "[a]lgo_idx $IDX "; fi
    sleep 30
  done
  cp $R/train_$IDX.log $R/train_${IDX}_$1.log 2>/dev/null
  echo "s2 $IDX $1 end $(date '+%m-%d %T') | $(ls $R/$IDX/$1/ 2>/dev/null | tr '\n' ' ')" >> $R/runs_5090.log
}
phase teacher $TB "phase=teacher teacher_init=results/rma_main1205/91/adapt/eval250M.pt eval_every_steps=1e8" || exit 0
phase student $SB "phase=student teacher_ckpt=best student_keep=0.0625 hist=240 eval_every_steps=1e8" || exit 0
phase adapt $AB "phase=adapt teacher_ckpt=best student_ckpt=results/rma_main1205/$IDX/student/last.pt eval_every_steps=2.5e7" || exit 0
