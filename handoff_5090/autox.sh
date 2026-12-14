#!/bin/bash
# (5090) runs select_x.sh (corrected-physics extra set) for every checkpoint of the runs in $RUNS that gets a "sel <name>" line
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log; RUNS=${RUNS:-"242 243 244 245 246 239 241"}
while [ ! -f $R/autox.stop ]; do
  for nm in $(grep -oE "^sel [0-9a-z]+_[0-9a-zA-Z]+ [0-9]" $L | awk '{print $2}' | sort -u); do
    r=${nm%_*}; echo " $RUNS " | grep -q " $r " || continue
    grep -qE "^selx $nm " $L && continue
    ck=$R/$r/adapt/eval${nm##*_}.pt; [ -f $ck ] && PLAN=50 bash $W/handoff_5090/select_x.sh $ck
  done
  sleep 60
done
