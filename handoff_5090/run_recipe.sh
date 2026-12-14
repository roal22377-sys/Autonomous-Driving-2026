#!/bin/bash
# One qualifier training run (RMA adapt phase, continued from a checkpoint), same recipe family as runs 132 / 133 on the
# 5060 Ti PC. Everything is relative to this checkout. Several runs may share the RTX 5090 (each 16384 envs, ~6-8 GB).
#
# usage (from the repo root):
#   IDX=201 OV=configs/task/sim_override_1214_brake.yaml TRAIN=qspec13b SEED=1 \
#   SET="loadx_brake=0.8 loadx_brake_min=0.4 loadx_acc=1.0 loadx_left_only=1" bash handoff_5090/run_recipe.sh
# variables: IDX (run number, use 200+ on the 5090), OV (sim override yaml, relative to src/f1tenth), TRAIN (qspec13b = current
#   line l1207 x40, qspec13k = wide line k100 x40), SEED, STEPS (default 1.5e8), START (checkpoint, default 91@250M),
#   SET (extra k=v overrides), PY (python), RUN_NAME (results/<RUN_NAME>/<IDX>, default rma_main1205).
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; PY=${PY:-python}
T7=$H5/data/installation_1207; B=$H5/data/${TRAIN:-qspec14b}; NAME=${RUN_NAME:-rma_main1205}   # RUN_NAME (not NAME: shells often define NAME)
START=${START:-results/rma_main1205/91/adapt/eval250M.pt}; STEPS=${STEPS:-1.5e8}; SET=${SET:-}
PACE40="lap_bonus=0 pace_reward=40 pace_slack=1.12 pace_floor=0.25 corner_time_cost=0.6 corner_v=4.0 lat_grip_share=1.0 speed_deficit_cost=0.6"
export F1_EVAL_RACE_CAPS=1 F1_EVAL_SETS=eval,worst,short,qualify,style,race,race_worst F1_EVAL_MERGE=1
export F1_EVAL_RACE_NAMES=Qualify1202v00.npz,Qualify1202v03.npz,Qualify1202v06_rev.npz,Qualify1202v10.npz,Qualify1202v13.npz,Qualify1202v16.npz,Qualify1202v19.npz,Qualify1202v22_rev.npz,Qualify1202v25_rev.npz,Qualify1202v29_rev.npz,Qualify1202v32_rev.npz,Qualify1202v35_rev.npz,Qualify1202v38_rev.npz
cd $F
mkdir -p results/$NAME/r3cache
cmd=$($PY rma_continue_1205.py --name $NAME --algo_idx $IDX --maps $H5/data/maps_none:$B/train_root --override $OV \
      --crash_start 900 --no_pull --set phase=adapt student_ckpt=$START teacher_ckpt=$START log_std_steer=-4.0 log_std_speed=-3.2 log_std_decay=0.1 \
      family_shares=hall=0.15,style=0.15,real=0.45,short=0.12,regular=0.08,open=0.05 $PACE40 slew_low_down=3.0 slew_low_v=2.5 $SET \
      ${SEED:+--seed $SEED} --steps $STEPS --eval_every 50e6 --rotate 0 --map_max 0 --real $T7/maps_real/Practice1126b.npz $T7/maps_real/Practice1126b_rev.npz)
echo "$cmd" > results/$NAME/cmd_$IDX.sh
echo "# outer env: F1_TRACK_DIR=$T7/maps_gen F1_EVAL_ROOT=$B/eval_root F1_BASELINE_CACHE=$F/results/$NAME/r3cache/base_$IDX.pt $(env | grep -E '^F1_EVAL' | tr '\n' ' ')" >> results/$NAME/cmd_$IDX.sh
mkdir -p results/$NAME/$IDX/sim2real; cp results/imitation/17init/sim2real/agent_obs_scale.pkl results/$NAME/$IDX/sim2real/ 2>/dev/null || cp results/rma_main1205/91/sim2real/agent_obs_scale.pkl results/$NAME/$IDX/sim2real/
echo "run $IDX start $(date '+%m-%d %T') OV=$OV TRAIN=${TRAIN:-qspec14b} SEED=${SEED:-1} START=$START SET=$SET" >> results/$NAME/runs_5090.log
F1_TRACK_DIR=$T7/maps_gen F1_EVAL_ROOT=$B/eval_root F1_BASELINE_CACHE=$F/results/$NAME/r3cache/base_$IDX.pt bash -c "${cmd/python /$PY }" > results/$NAME/train_$IDX.log 2>&1 < /dev/null
echo "run $IDX end $(date '+%m-%d %T') exit $? | $(sed 's/\x1b\[[0-9;]*m//g' results/$NAME/train_$IDX.log | grep -E 'baseline|eval @' | cut -c1-260 | sed -E 's/ top [0-9.]+m\/s//g' | tr '\n' ' ')" >> results/$NAME/runs_5090.log
