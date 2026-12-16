#!/bin/bash
# The 5060's reference evaluation, path-free. Usage: CODE=<claude/1215-h2h worktree> PY=python bash careval.sh CKPT [N=64] [CFG=CAR_p50]
#   CFG: CAR_p50 | CAR_weakbrake (a_brake -15 %, use DRAG=0.3) | CAR_grip_minus10 | CAR_grip_plus10. GAP=1 also prints wall distances per section.
TRK=${TRK:-Final1215L_l1207}; H=$(cd "$(dirname "$0")" && pwd); CODE=${CODE:?set CODE to the claude/1215-h2h worktree}; PY=${PY:-python}; ck=$(readlink -f "$1"); n=${2:-64}; cfg=${3:-CAR_p50}; t=$(mktemp -d)
cd $CODE/src/f1tenth && TRAJ_DUMP=$t/tr PROC_NOISE=0.05,0.01,0.03,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=${DRAG:-1.0} CUDA_VISIBLE_DEVICES=${GPU:-} OMP_NUM_THREADS=3 \
  $PY ../../handoff_5090/tools/lap5_traj_lock.py $H/tset $H/$cfg.yaml $ck --tracks ${TRK:-Final1215L_l1207} --n $n --seed 41 2>&1 | grep -E "forward|Error"
[ "${GAP:-0}" = 1 ] && $PY $H/cargap.py $t/tr_0.npz $H/tset/maps_real/$TRK.npz; rm -rf $t
