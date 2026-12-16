#!/bin/bash
# (5090 12/16 13:35, NEWS 13:30 / 13:45) car-candidate GATES with the 5060's careval.sh (64 trials) on the best new checkpoints, automatically.
#   long route:  CAR_p50 64/64 -> CAR_weakbrake (DRAG 0.3) >= 63/64 -> CAR_grip_minus10 >= 61/64 (+ CAR_grip_plus10 for information)
#   shortcut:    the same with TRK=Final1215S_lspr and HYBRID_TRACKER from results/rma_final/eval_env.txt (tracker runs only)
# Candidates: checkpoints whose keeper eval (evals.log, careval settings, after the 12:40 marker) is 32/32, best 5-lap first, at most one per run
# per pass, each tagged once. A gate stops at the first failure (saves CPU). Output: results/rma_final/gates.log (pushed by the keeper).
# start: setsid nohup bash handoff_5090/tools/autogate.sh > /dev/null 2>&1 < /dev/null &      stop: touch results/rma_final/gate.stop
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; E=$W/handoff_5090/eval_1216; CODE=$W/../h2h_code
PY=/home/kh/venv/f1-5090/bin/python; OUT=$R/gates.log; touch $OUT
stop_at() { [ -s $R/stop_at.txt ] && head -1 $R/stop_at.txt || echo "12-17 15:00"; }
ce() {   # CKPT CFG DRAG TRK XENV -> "finished a/b 5-lap t"   (REAL_p50 -> realeval.sh, else careval.sh)
  local sc=$E/careval.sh; [ "$2" = REAL_p50 ] && sc=$E/realeval.sh
  (cd $W && env $5 DRAG=$3 TRK=$4 CODE=$CODE PY=$PY PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=8 timeout 1800 bash $sc $1 64 $2 2>&1 < /dev/null) \
    | grep -m1 forward | grep -oE "finished [0-9]+/[0-9]+|5-lap total [0-9.na]+" | sed 's/5-lap total //' | tr '\n' ' '
}
while [ ! -f $R/gate.stop ] && [ "$(date '+%m-%d %H:%M')" \< "$(stop_at)" ]; do
  cand=$(awk -v ec=$R/eval_course.txt 'BEGIN {while ((getline l < ec) > 0) {split(l, f, " "); C[f[1]] = f[2]}}
    /^# 12-16 / {n = 0; next} $4 == "finished" && $5 == "32/32" {split($1, b, "_"); L[++n] = $8 " " $1 " " C[b[1]]} END {for (i = 1; i <= n; i++) print L[i]}' $R/evals.log | sort -n)
  REAL=0; grep -q "^# 12-16 14:55" $R/evals.log && REAL=1   # (5090 12/16 14:55, NEWS 14:55) new base physics: one gate = realeval REAL_p50 (64)
  did=0
  while read t tag crs; do
    [ -z "$tag" ] && continue; grep -q "^$tag " $OUT && continue
    run=${tag%%_eval*}; ck=$R/$run/adapt/${tag#*_}.pt; [ -f $ck ] || continue
    XE=$(awk -v r=$run '$1==r {$1=""; e=$0} END {print e}' $R/eval_env.txt 2>/dev/null)
    trk=${crs:-Final1215L_l1207}
    line="$tag $(date '+%m-%d %T') $trk |"
    TSX=$(awk -v r=$run '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null)
    if [ $REAL = 1 ] && [ -n "$TSX" ]; then   # (18:55, NEWS 18:50) a run on a NEW race line: REAL_p50 64 on its own line (realeval settings)
      p=$(cd $CODE/src/f1tenth && env $XE PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
          CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=8 PYTHONDONTWRITEBYTECODE=1 timeout 1800 $PY ../../handoff_5090/tools/lap5_traj_lock.py $TSX $E/REAL_p50.yaml $ck --tracks $trk --n 64 --seed 41 2>&1 < /dev/null \
          | grep -m1 forward | grep -oE "finished [0-9]+/[0-9]+|5-lap total [0-9.na]+" | sed 's/5-lap total //' | tr '\n' ' ')
      f=$(echo "$p" | grep -oE 'finished [0-9]+' | grep -oE '[0-9]+'); echo "$line REAL_p50 $p| $([ "${f:-0}" -ge 62 ] && echo 'PASS (>= 62/64, NEWS 15:25)' || echo 'FAIL (< 62/64)') [line $(basename $TSX)]" >> $OUT; did=1; break
    fi
    if [ $REAL = 1 ] && [ ! -f $E/tset16/maps_real/$trk.npz ]; then   # (16:55, NEWS 16:50) shortcut on the REAL physics: REAL_p50 + old tset + tracker env
      p=$(cd $CODE/src/f1tenth && env $XE PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
          CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=8 PYTHONDONTWRITEBYTECODE=1 timeout 1800 $PY ../../handoff_5090/tools/lap5_traj_lock.py $E/tset $E/REAL_p50.yaml $ck --tracks $trk --n 64 --seed 41 2>&1 < /dev/null \
          | grep -m1 forward | grep -oE "finished [0-9]+/[0-9]+|5-lap total [0-9.na]+|laps 2-5 mean [0-9.na]+" | sed 's/5-lap total //' | tr '\n' ' ')
      f=$(echo "$p" | grep -oE 'finished [0-9]+' | grep -oE '[0-9]+'); echo "$line REAL_p50(shortcut, tracker) $p| $([ "${f:-0}" -ge 62 ] && echo 'PASS (>= 62/64)' || echo 'FAIL (< 62/64)')" >> $OUT; did=1; break
    fi
    if [ $REAL = 1 ]; then
      p=$(ce $ck REAL_p50 0.5 $trk "$XE"); f=$(echo "$p" | grep -oE 'finished [0-9]+' | grep -oE '[0-9]+')
      echo "$line REAL_p50 $p| $([ "${f:-0}" -ge 62 ] && echo 'PASS (>= 62/64, NEWS 15:25)' || echo 'FAIL (< 62/64)')" >> $OUT; did=1; break
    fi
    p=$(ce $ck CAR_p50 1.0 $trk "$XE"); line="$line p50 $p|"
    if echo "$p" | grep -q "finished 64/64"; then
      w=$(ce $ck CAR_weakbrake 0.3 $trk "$XE"); line="$line weak $w|"
      if [ "$(echo "$w" | grep -oE 'finished [0-9]+' | grep -oE '[0-9]+')" -ge 63 ] 2>/dev/null; then
        g=$(ce $ck CAR_grip_minus10 1.0 $trk "$XE"); line="$line grip-10 $g|"
        gp=$(ce $ck CAR_grip_plus10 1.0 $trk "$XE"); line="$line grip+10 $gp|"
        [ "$(echo "$g" | grep -oE 'finished [0-9]+' | grep -oE '[0-9]+')" -ge 61 ] 2>/dev/null && line="$line PASS ALL 3" || line="$line pass p50+weak, FAIL grip-10"
      else line="$line FAIL weak"; fi
    else line="$line FAIL p50"; fi
    echo "$line" >> $OUT; did=1; break      # one checkpoint per pass, then re-rank (new checkpoints arrive every few minutes)
  done <<< "$cand"
  [ $did = 0 ] && sleep 60
done
