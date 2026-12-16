#!/bin/bash
# 12/15 21:25 FINAL keeper for the RTX 5090 (written by the 5060 Claude; user: "the 5090 must keep training and stay connected").
# Runs on its own (no Claude session needed). Start ONCE from the repo root with the training venv active:
#     PY=python setsid nohup bash handoff_5090/keeper_final.sh > /dev/null 2>&1 < /dev/null &
# Stop: touch src/f1tenth/results/rma_final/keeper.stop   (also stops by itself at STOP_AT, default 12/17 15:00 = race day;
#   the file src/f1tenth/results/rma_final/stop_at.txt (e.g. '12-17 13:00'), if present, overrides it every loop)
# Dry run (prints, launches nothing): DRY=1 bash handoff_5090/keeper_final.sh
#
# Loop (every 60 s):
#  - every 10 min: git pull --rebase this branch (claude/1214-rtx5090) -> new lines in handoff_5090/queue_final.txt = new runs from the
#    5060 Claude / the user; refresh the training-code worktree $CODE (= origin/claude/1215-h2h; used by NEW runs only).
#  - keeps MAXRUN trainings going. queue_final.txt lines: IDX|OV|SEED|SET|ENV  (ENV: START=<ckpt> STEPS=<n> TRAIN=<data set> NEED=<tag>)
#    every line runs once (local state results/rma_final/launched.txt). NEED=sector_gate waits until the code has ot_sectors.
#    Nothing queued + a free slot -> FALLBACK: continue the best evaluated run with a new seed (keeps the GPU busy all night).
#  - evaluates every new checkpoint: CB0 sim on the final shortcut line (32 trials x 5 laps) + fault_risk -> results/rma_final/evals.log
#  - every 15 min: commits + pushes runs.log, evals.log, launched.txt and new checkpoints (eval*.pt) to claude/1214-rtx5090.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; PY=${PY:-python}; DRY=${DRY:-0}
BR=claude/1214-rtx5090; CODE_BR=claude/1215-h2h; CODE=${CODE:-$W/../h2h_code}; MAXRUN=${MAXRUN:-2}; STOP_AT=${STOP_AT:-"12-17 15:00"}
NAME=rma_final; R=$F/results/$NAME; Q=$H5/queue_final.txt; ST=$R/launched.txt; LOG=$R/runs.log; EV=$R/evals.log
COURSE=${COURSE:-Final1215S_l1207}; TSET=$H5/data/carset
mkdir -p $R; touch $ST $LOG $EV $Q
say() { if [ "$DRY" = 1 ]; then echo "keeper: $*"; else echo "keeper $(date '+%m-%d %T'): $*" >> $LOG; fi; }   # DRY never writes state
run() { if [ "$DRY" = 1 ]; then echo "DRY: $*"; else eval "$@"; fi; }

code_setup() {   # training code = branch claude/1215-h2h in its own worktree; its results/rma_final -> this checkout's results/rma_final
  run "cd $W && git fetch -q origin $CODE_BR"
  if [ ! -d $CODE/.git ] && [ ! -f $CODE/.git ]; then run "cd $W && git worktree add -f --detach $CODE origin/$CODE_BR > /dev/null 2>&1"
  else run "cd $CODE && git checkout -q --detach origin/$CODE_BR 2>/dev/null"; fi
  [ -e $CODE/src/f1tenth/results/$NAME ] || run "ln -s $R $CODE/src/f1tenth/results/$NAME"
}
nrun() { pgrep -fc "[t]rain_rma_gpu.py .*--name $NAME" || true; }
launch() {   # IDX OV SEED SET ENV
  local idx=$1 ov=$2 seed=$3 set=$4 envs=$5 START= STEPS=2.5e7 TRAIN=qspec_Final1215SC NEED= EVAL= WRAP= SCEN= TSET=
  eval "$envs"
  if [ "$NEED" = sector_gate ] && ! grep -q "ot_sectors" $CODE/src/f1tenth/utils/gpu_h2h.py 2>/dev/null; then say "hold $idx: needs the sector gate in $CODE_BR"; return 1; fi
  local B=$H5/data/$TRAIN T7=$H5/data/installation_1207 CF=$CODE/src/f1tenth
  local PACE40="lap_bonus=0 pace_reward=40 pace_slack=1.12 pace_floor=0.25 corner_time_cost=0.6 corner_v=4.0 lat_grip_share=1.0 speed_deficit_cost=0.6"
  case $START in /*) ;; *) START=$F/$START;; esac
  local RC=${EVAL:-$COURSE}; local REAL="$T7/maps_real/Practice1126b.npz $T7/maps_real/Practice1126b_rev.npz"
  [ -f $H5/eval_1216/tset/maps_real/$RC.npz ] && REAL=$H5/eval_1216/tset/maps_real/$RC.npz   # (5090 12/16 13:25, NEWS 12:50) the run's own course
  [ -n "$TSET" ] && [ -f $H5/$TSET/maps_real/$RC.npz ] && REAL=$H5/$TSET/maps_real/$RC.npz   # (18:55, NEWS 18:50) a run on a NEW race line: its own line
  [ -n "$TSET" ] && echo "$idx $H5/$TSET" >> $R/eval_tset.txt
  case $ov in /*) ;; *) [ -f $CF/$ov ] || ov=$F/$ov;; esac   # override only on this branch (e.g. sim_override_1215_cb0) -> absolute path
  local c="cd $CF && mkdir -p results/$NAME/r3cache results/$NAME/$idx/sim2real && cp results/imitation/17init/sim2real/agent_obs_scale.pkl results/$NAME/$idx/sim2real/ 2>/dev/null; \
cmd=\$($PY rma_continue_1205.py --name $NAME --algo_idx $idx --maps $H5/data/maps_none:$B/train_root --override $ov --crash_start 900 --no_pull \
--set phase=adapt student_ckpt=$START teacher_ckpt=$START log_std_steer=-4.0 log_std_speed=-3.2 log_std_decay=0.1 \
family_shares=hall=0.15,style=0.15,real=0.45,short=0.12,regular=0.08,open=0.05 $PACE40 slew_low_down=3.0 slew_low_v=2.5 seed=$seed $set \
--steps $STEPS --eval_every 50e6 --rotate 0 --map_max 0 --real $REAL) && \
echo \"\$cmd\" > results/$NAME/cmd_$idx.sh && \
F1_EVAL_SETS=real F1_TRACK_DIR=$T7/maps_gen F1_EVAL_ROOT=$B/eval_root F1_BASELINE_CACHE=$CF/results/$NAME/r3cache/base_$idx.pt H2H_SCEN=$SCEN setsid nohup bash -c \"\${cmd/python -u /$PY -u $WRAP }\" > results/$NAME/train_$idx.log 2>&1 < /dev/null &"
  # (5090 12/16 18:20, NEWS 18:05) ENV WRAP=<script> runs the training through a run-time patch (tools/h2h_scen.py), SCEN -> H2H_SCEN
  [ -n "$EVAL" ] && echo "$idx $EVAL" >> $R/eval_course.txt   # (12/16) per-run evaluation course (ENV EVAL=...)
  # (5090 12/16 13:25) runs trained with the passage tracker in the loop are evaluated with it too (NEWS 13:20), else 0/32
  local ht=$(echo "$set" | grep -oE "hybrid_tracker=[^ ]+" | cut -d= -f2) hte=$(echo "$set" | grep -oE "hybrid_tracker_est=[^ ]+" | cut -d= -f2)
  [ -n "$ht" ] && echo "$idx HYBRID_TRACKER=$ht HYBRID_TRACKER_EST=${hte:-0}" >> $R/eval_env.txt
  say "launch $idx START=$START TRAIN=$TRAIN STEPS=$STEPS seed=$seed SET=$set"
  run "$c"; [ "$DRY" = 1 ] || echo "$idx" >> $ST; return 0
}
evaluate() {   # new checkpoints -> CB0 on the final line + fault_risk (sim = training code in $CODE; filters as in training; spawns off the walls)
  local y=$R/cb0.yaml
  [ -f $y ] || sed -e "s/^  steer_right_max_nominal: .*/  steer_right_max_nominal: 0.46/" -e "s/^  steer_left_max_nominal: .*/  steer_left_max_nominal: 0.46/" \
      -e "s/^  csf_scale_nominal: .*/  csf_scale_nominal: 0.67/" -e "s/^  a_brake_nominal: .*/  a_brake_nominal: 5.3/" $F/configs/task/sim_eval_car1211b_brk50.yaml > $y
  # (5090 12/16 11:20, NEWS 08:25 / 09:30) CB0 no longer ranks models (yaw inertia 4x too small): car-fit eval when the code tree has it
  local L5=$H5/tools/lap5_traj_lock.py PN=
  if [ -f $CODE/handoff_5090/cfg/CAR_p50.yaml ] && [ -f $CODE/handoff_5090/tools/lap5_traj_lock.py ]; then y=$CODE/handoff_5090/cfg/CAR_p50.yaml; L5=$CODE/handoff_5090/tools/lap5_traj_lock.py; PN=0.05,0.01,0.03,0.1,0.2; fi
  for ck in $(ls -t $R/*/adapt/eval*M.pt 2>/dev/null); do   # (5090 12/16 15:08) newest checkpoint first: live runs before leftovers of finished runs
    local tag=$(basename $(dirname $(dirname $ck)))_$(basename $ck .pt); grep -q "^$tag " $EV && continue
    [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
    if [ "$DRY" = 1 ]; then echo "DRY: eval $tag"; continue; fi
    local out=$R/eval_$tag.txt
    local ri=$(basename $(dirname $(dirname $ck))); local CRS=$(awk -v r=$ri '$1==r {c=$2} END {print c}' $R/eval_course.txt 2>/dev/null); CRS=${CRS:-$COURSE}
    local TS=$H5/eval_1216/tset16; [ -f $TS/maps_real/$CRS.npz ] || TS=$H5/eval_1216/tset   # (16:55, NEWS 16:50) shortcut: REAL physics on the old tset
    local TSX=$(awk -v r=$ri '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null); [ -n "$TSX" ] && TS=$TSX   # (18:55) new race line runs
    if [ -f $H5/eval_1216/realeval.sh ] && [ -f $TS/maps_real/$CRS.npz ]; then  # (5090 12/16 14:55, NEWS 14:55) realeval.sh settings: REAL_p50 + tset16, PROC_NOISE /2, CORNER_DRAG 0.5, 32 trials
      local XE=$(awk -v r=$ri '$1==r {$1=""; e=$0} END {print e}' $R/eval_env.txt 2>/dev/null)
      (cd $CODE/src/f1tenth && env $XE TRAJ_DUMP=$R/traj_$tag PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
         CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 timeout 1800 $PY ../../handoff_5090/tools/lap5_traj_lock.py $TS $H5/eval_1216/REAL_p50.yaml $ck --tracks $CRS --n 32 --seed 41 > $out 2>&1 < /dev/null)
    elif [ -f $H5/eval_1216/careval.sh ]; then   # (5090 12/16 12:40, NEWS 12:35) exactly the 5060's careval.sh settings (CORNER_DRAG 1.0, eval_1216 cfg + tset), 32 trials
      local XE=$(awk -v r=$ri '$1==r {$1=""; e=$0} END {print e}' $R/eval_env.txt 2>/dev/null)
      (cd $CODE/src/f1tenth && env $XE TRAJ_DUMP=$R/traj_$tag PROC_NOISE=0.05,0.01,0.03,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=1.0 \
         CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 timeout 1800 $PY ../../handoff_5090/tools/lap5_traj_lock.py $H5/eval_1216/tset $H5/eval_1216/CAR_p50.yaml $ck --tracks $CRS --n 32 --seed 41 > $out 2>&1 < /dev/null)
    else
    (cd $CODE/src/f1tenth && TRAJ_DUMP=$R/traj_$tag SLEW_LOW_DOWN=3.0 SLEW_LOW_V=3.0 BRAKE_ONSET_RATE=4.0 BRAKE_ONSET_T=0.15 BRAKE_ONSET_VMAX=4.0 START_FREE_CHECK=1 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 \
       PROC_NOISE=$PN timeout 1800 $PY $L5 $TSET $y $ck --tracks $CRS --n 32 --seed 41 > $out 2>&1 < /dev/null)
    fi
    local fr=$(cd $H5/tools && COURSE=$CRS timeout 300 $PY fault_risk.py $R/traj_${tag}_*.npz 2>&1 | grep -m1 'C0 drop' | sed -E 's/^[^:]*: //')   # every corner + C0 full-lock speed
    echo "$tag $(date '+%m-%d %T') $(grep -E 'forward:' $out | grep -oE 'finished [0-9]+/[0-9]+|5-lap total [0-9.]+' | tr '\n' ' ') | $fr" >> $EV
    rm -f $R/traj_${tag}_*.npz
    return 0   # (5090 12/16 14:30) one checkpoint per loop pass: a free GPU slot is filled before the next evaluation
  done
}
fallback() {   # best evaluated checkpoint (>= 30/32, lowest 5-lap) -> continue with a new seed, its run's settings
  # (5090 12/16 13:25, NEWS 12:50) per ROUTE: fill the route that no running training covers (long first), rank only that route's runs,
  # and only careval-consistent evals (after the 12:40 marker in evals.log); the other route only if this one has no candidate
  local runc="" i crs best=""
  for i in $(pgrep -af "[t]rain_rma_gpu.py .*--name $NAME" | grep -oE "algo_idx [0-9]+" | awk '{print $2}'); do
    runc="$runc $(awk -v r=$i '$1==r {c=$2} END {print c}' $R/eval_course.txt 2>/dev/null)"; done
  local need=Final1215L_l1207; case " $runc " in *" Final1215L_l1207 "*) need=Final1215S_lspr;; esac
  for crs in $need Final1215L_l1207 Final1215S_lspr; do
    best=$(awk -v crs=$crs -v ec=$R/eval_course.txt 'BEGIN {while ((getline l < ec) > 0) {split(l, f, " "); C[f[1]] = f[2]}}
      /^# 12-16 / {n = 0; next} $4 == "finished" {split($5, a, "/"); t = $8; split($1, b, "_"); if (C[b[1]] == crs && a[1] >= 30 && t != "nan" && t != "") L[++n] = t " " $1} END {for (i = 1; i <= n; i++) print L[i]}' $EV \
      | sort -n | head -1 | awk '{print $2}')
    [ -n "$best" ] && break
  done
  [ -z "$best" ] && return 1
  local src=${best%%_eval*} st=${best#*_eval}; local ck=$R/$src/adapt/eval$st.pt
  local line=$(grep -E "^$src\|" $Q | tail -1); [ -z "$line" ] && line=$(grep -E "\|$src\|" $R/fallback_lines.txt 2>/dev/null | tail -1)
  [ -z "$line" ] && return 1
  IFS='|' read _i ov _s set envs <<< "$line"
  local idx=$(( $(sort -n $ST | tail -1) + 1 )); [ $idx -lt 450 ] && idx=450
  envs=$(echo "$envs" | sed -E "s#START=[^ ]+#START=$ck#"); echo "$envs" | grep -q START= || envs="START=$ck $envs"
  [ "$DRY" = 1 ] || echo "$idx|$ov|$((idx + 7))|$set|$envs" >> $R/fallback_lines.txt
  say "FALLBACK $idx from $best"
  launch $idx "$ov" $((idx + 7)) "$set" "$envs"
}
push() {
  [ "$DRY" = 1 ] && { echo "DRY: push"; return; }
  (cd $W && git checkout -q -- handoff_5090/tools/__pycache__ 2>/dev/null
   for f in $LOG $EV $ST $R/gates.log $R/h2h_probes.log $R/h2h_runs.txt $R/eval_course.txt $R/cmd_*.sh $R/fallback_lines.txt $R/*/adapt/eval*M.pt $R/*/sim2real; do [ -e "$f" ] && echo "$f"; done | xargs -r git add -f 2>/dev/null   # one missing path made the whole add fail
   if ! git diff --cached --quiet; then
     git commit -qm "5090 keeper_final $(date +%H:%M): runs / evals / checkpoints

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
     for k in 1 2 3; do git pull -q --rebase --autostash origin $BR && git push -q origin HEAD:$BR && break; sleep 20; done
   fi) > /dev/null 2>&1
  say "pushed $(cd $W && git log --oneline -1 | cut -c1-8)"
}
say "start (MAXRUN $MAXRUN, code $CODE_BR -> $CODE, course $COURSE)"
code_setup
last_pull=0; last_push=$(date +%s)
while [ ! -f $R/keeper.stop ]; do
  [ -s $R/stop_at.txt ] && STOP_AT=$(head -1 $R/stop_at.txt)
  [ "$(date '+%m-%d %H:%M')" \< "$STOP_AT" ] || break
  now=$(date +%s)
  if [ $((now - last_pull)) -ge 600 ]; then
    run "cd $W && git checkout -q -- handoff_5090/tools/__pycache__ 2>/dev/null; git pull -q --rebase --autostash origin $BR > /dev/null 2>&1"; code_setup; last_pull=$now
  fi
  if [ "$(nrun)" -lt "$MAXRUN" ]; then
    started=0
    # (5090 12/16 13:00) one slot per route: first pass = only queue lines whose EVAL course no running training covers, then any line
    runc=""; for i in $(pgrep -af "[t]rain_rma_gpu.py .*--name $NAME" | grep -oE "algo_idx [0-9]+" | awk '{print $2}'); do
      runc="$runc $(awk -v r=$i '$1==r {c=$2} END {print c}' $R/eval_course.txt 2>/dev/null)"; done
    passes="route any"; [ -f $R/route_slots.off ] && passes=any   # (5090 12/16 14:55) both slots on one route when the 5060 asks (NEWS 14:55)
    for pass in $passes; do
      while IFS='|' read idx ov seed set envs; do
        [ -z "$idx" ] && continue; case $idx in \#*) continue;; esac
        grep -qx "$idx" $ST && continue
        if [ $pass = route ]; then ec=$(echo "$envs" | grep -oE "EVAL=[^ ]+" | cut -d= -f2); case " $runc " in *" ${ec:-$COURSE} "*) continue;; esac; fi
        launch "$idx" "$ov" "$seed" "$set" "$envs" && { started=1; break; }
      done < $Q
      [ $started = 1 ] && break
      # (5090 12/16 13:10) no queue line for the uncovered route -> continue that route's best model (fallback is per route) before
      # giving the slot to a second run of the covered route
      if [ $pass = route ] && [ "$(nrun)" -lt "$MAXRUN" ] && [ -n "$runc" ] && fallback; then started=1; break; fi
    done
    [ $started = 0 ] && [ "$(nrun)" -lt "$MAXRUN" ] && fallback && started=1
    [ $started = 1 ] && { [ "$DRY" = 1 ] && break; sleep 120; continue; }
  fi
  evaluate
  [ $((now - last_push)) -ge 900 ] && { push; last_push=$now; }
  [ "$DRY" = 1 ] && break
  sleep 60
done
say "stop"
push
