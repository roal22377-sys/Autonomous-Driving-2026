#!/bin/bash
# (5090 12/16 18:40, NEWS 18:25 / 18:35 P24) every new checkpoint of the runs in results/rma_final/p24_runs.txt: 32 REAL_p50 trials with trajectory dumps
# -> hairpin_gap.py = hairpin gap (s 8-10) + hairpin + S time (s 4-17.3), re-brakes/lap (cmd falls >= 1 m/s within 0.3 s below 5.5 m/s), vmin s 8-10.
# Output: results/rma_final/p24.log. Stop: touch results/rma_final/p24.stop (or stop_at.txt).
#   start: setsid nohup bash handoff_5090/tools/autop24.sh > /dev/null 2>&1 < /dev/null &
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; E=$W/handoff_5090/eval_1216; CODE=$W/../h2h_code/src/f1tenth; PY=/home/kh/venv/f1-5090/bin/python
OUT=$R/p24.log; touch $OUT $R/p24_runs.txt
stop_at() { [ -s $R/stop_at.txt ] && head -1 $R/stop_at.txt || echo "12-17 15:00"; }
while [ ! -f $R/p24.stop ] && [ "$(date '+%m-%d %H:%M')" \< "$(stop_at)" ]; do
  for run in $(cat $R/p24_runs.txt); do
    for ck in $(ls -tr $R/$run/adapt/eval*M.pt 2>/dev/null); do
      tag=${run}_$(basename $ck .pt); grep -q "^$tag " $OUT && continue
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      d=$(mktemp -d); TSX=$(awk -v r=$run '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null)
      CRS=$(awk -v r=$run '$1==r {c=$2} END {print c}' $R/eval_course.txt 2>/dev/null); CRS=${CRS:-Final1215L_l1207}   # (21:45) shortcut runs: own course
      read CFG LXB LXA <<< "$(awk -v r=$run '$1==r {c=$2" "$3" "$4} END {print c}' $R/eval_cfg.txt 2>/dev/null)"; CFG=${CFG:-REAL_p50}; LXB=${LXB:-0.2}; LXA=${LXA:-1.0}   # (22:25) per-run eval physics
      XE=$(awk -v r=$run '$1==r {$1=""; e=$0} END {print e}' $R/eval_env.txt 2>/dev/null)   # (23:55) e.g. HYBRID_TRACKER for shortcut runs
      HT=$E/tset16/maps_real/Final1215L_l1207.npz; WIN=8,10; [ $CRS != Final1215L_l1207 ] && [ -n "$TSX" ] && HT=$TSX/maps_real/$CRS.npz && WIN=30,35
      p=$(cd $CODE && env $XE TRAJ_DUMP=$d/tr PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=$LXB LOADX_ACC=$LXA LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
          CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 PYTHONDONTWRITEBYTECODE=1 timeout 900 $PY ../../handoff_5090/tools/lap5_traj_lock.py ${TSX:-$E/tset16} $E/$CFG.yaml $ck \
          --tracks $CRS --n 32 --seed 41 2>&1 < /dev/null | grep -m1 forward | grep -oE "finished [0-9]+/[0-9]+|5-lap total [0-9.na]+" | tr '\n' ' ')
      h=$($PY $W/handoff_5090/tools/hairpin_gap.py $HT $d/tr_0.npz --win $WIN 2>&1 | tail -1); rm -rf $d
      echo "$tag $(date '+%m-%d %T') $CRS | realeval32 $p| $h${CFG:+ [$CFG]}" >> $OUT
    done
  done
  sleep 60
done
