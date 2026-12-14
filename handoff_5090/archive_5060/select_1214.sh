#!/bin/bash
# 12/14 debate consensus selection: every new checkpoint of the listed runs (and 91 once) on 32 matched seeds in 5 conditions.
# usage: select_1214.sh RUN [RUN ...]   (waits for checkpoints; candidate preview plan 5.5 (*_brk), 91 plan 4.5 (*_s9))
RA=/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205; H=/home/daehyeok/projects/ad_h2h/src/f1tenth
PY=/home/daehyeok/venv/f1tenth-gpu/bin/python; TS=/home/daehyeok/projects/ad_carnext/src/f1tenth/installation; O=$RA/lapchk/sel14; mkdir -p $O
CONDS="L05|1|0.5|sim_eval_car1211b_brk|sim_eval_car1211b_s9| S05|0|0.5|sim_eval_car1211b_brk_r044|sim_eval_car1211b_s9_r044| S06|0|0.6|sim_eval_car1211b_brk_r042|sim_eval_car1211b_s9_r042| LOWG|1|0.5|sim_eval_car1213_brk|sim_eval_car1213_s9| GRID|1|0.5|sim_eval_car1211b_brk|sim_eval_car1211b_s9|-1.9,-0.05,0.0"
evalck() {  # ck name is91
  for c in $CONDS; do IFS='|' read nm lo lb ycand y91 grid <<< "$c"; y=$ycand; [ "$3" = 1 ] && y=$y91
    f=$O/${2}_$nm.txt; [ -s $f ] && grep -q forward $f && continue
    (cd $H && GRID_POSE=$grid SLEW_LOW_DOWN=3.0 LOADX_BRAKE=$lb LOADX_ACC=1.0 LOADX_LEFT_ONLY=$lo CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=3 nice -n 15 $PY $RA/tools_1209/lap5_check.py $TS configs/task/$y.yaml $1 --tracks Qualify1213_l1207 --n 32 --seed 41 > $f 2>&1 < /dev/null) &
  done; wait
  echo "sel14 $2 $(date '+%m-%d %T'): $(for c in $CONDS; do nm=${c%%|*}; echo -n "$nm $(grep -E 'forward:' $O/${2}_$nm.txt | grep -oE 'finished [0-9]+/[0-9]+|5-lap total [0-9.]+' | tr '\n' ' ')| "; done)" >> $RA/runs.log
}
evalck $RA/91/adapt/eval250M.pt 91_250M 1
while true; do
  for run in "$@"; do for ck in $(ls $RA/$run/adapt/eval*M.pt 2>/dev/null | sort -V); do
    nm=${run}_$(basename $ck .pt | sed 's/eval//'); [ -f $O/${nm}_GRID.txt ] && grep -q forward $O/${nm}_GRID.txt && continue
    sleep 30; evalck $ck $nm 0
  done; done
  all=1; for run in "$@"; do grep -qE "^run $run end" $RA/runs.log || all=0; done
  [ $all = 1 ] && { n=0; for run in "$@"; do for ck in $RA/$run/adapt/eval*M.pt; do nm=${run}_$(basename $ck .pt | sed 's/eval//'); [ -f $O/${nm}_GRID.txt ] || n=1; done; done; [ $n = 0 ] && break; }
  sleep 120
done
echo "sel14 done $(date '+%m-%d %T') $*" >> $RA/runs.log
