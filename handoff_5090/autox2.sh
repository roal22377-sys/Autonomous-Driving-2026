#!/bin/bash
# (5090, 12/15 11:20) runs select_x.sh for every eval*M.pt of the runs in $RUNS as soon as it is written (age > 60 s); autogate.sh
# then runs the realobs car gate on each "selx" line. Newest checkpoints first is not needed: order = run, then step.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log; RUNS=${RUNS:-"248 249 250 251 252 253"}
while [ ! -f $R/autox.stop ]; do
  for r in $RUNS $(cat $R/autox_runs.txt 2>/dev/null); do
    for ck in $(ls $R/$r/adapt/eval*M.pt 2>/dev/null | sort -V); do
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      nm=${r}_$(basename $ck .pt | sed 's/eval//'); grep -qE "^selx${SEL_TAG:-} $nm " $L && continue
      PLAN=50 bash $W/handoff_5090/select_x.sh $ck
    done
  done
  sleep 60
done
