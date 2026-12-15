#!/bin/bash
# (5090, 12/15 13:55) CAR GATE screen (NEWS 13:52) for every new checkpoint of $RUNS: N02-physics trajectories (cal_sweep FRN02, 32
# trials) -> tools/fault_risk.py -> "fr <name>: ..." line (gate: C0 drops > 1.0 m/s <= 5 % and full lock at <= 3.35 m/s) -> select_n02.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log; RUNS=${RUNS:-"320 321"}
while [ ! -f $R/autofr.stop ]; do
  did=0
  for r in $RUNS $(cat $R/autofr_runs.txt 2>/dev/null); do for ck in $(ls $R/$r/adapt/eval*M.pt 2>/dev/null | sort -V); do
    [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
    tag=$(basename $ck .pt | sed 's/eval//'); nm=${r}_$tag
    if ! grep -qE "^fr $nm:" $L; then
      MODELS="$r@$tag:50" bash $W/handoff_5090/cal_sweep.sh "FRN02|0.2|0.42|0.46|0.67"
      [ -f $R/cal/FRN02_${nm}_0.npz ] && echo "fr $nm: $(cd $W/handoff_5090/tools && COURSE=Qualify1214_l1207 ${PY:-python} fault_risk.py $R/cal/FRN02_${nm}_0.npz | cut -d: -f2-) | N02 $(${PY:-python} $W/handoff_5090/tools/npz_total.py $R/cal/FRN02_${nm}_0.npz | cut -d: -f2)" >> $L
      did=1
    fi
    if ! grep -qE "^seln02 $nm " $L; then PLAN=50 bash $W/handoff_5090/select_n02.sh $ck; did=1; fi
  done; done
  [ $did = 0 ] && sleep 30
done
