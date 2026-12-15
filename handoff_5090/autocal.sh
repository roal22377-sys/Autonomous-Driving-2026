#!/bin/bash
# (5090, 12/15 11:50) CAL0.2 / CAL0.4 (cal_sweep.sh R46F6 / R46L4F6) for every checkpoint that gets a "selx <run>_<tag>" line
# (runs >= MINRUN, plus EXTRA names), two checkpoints per round; rank with handoff_5090/rank_cal.py.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log; MINRUN=${MINRUN:-248}
while [ ! -f $R/autocal.stop ]; do
  todo=()
  for nm in ${EXTRA:-} $(grep -oE "^selx [0-9]+_[0-9]+M " $L | awk '{print $2}' | awk -F_ -v m=$MINRUN '$1 >= m' | sort -u -t_ -k1,1n -k2,2V); do
    [ -f $R/cal/R46F6_${nm}_0.npz ] && [ -f $R/cal/R46L4F6_${nm}_0.npz ] && continue
    todo+=("${nm%_*}@${nm#*_}:50"); [ ${#todo[@]} -ge 2 ] && break
  done
  if [ ${#todo[@]} -gt 0 ]; then
    MODELS="${todo[*]}" bash $W/handoff_5090/cal_sweep.sh "R46F6|0.2|0.46|0.46|0.67|0.6" "R46L4F6|0.4|0.46|0.46|0.67|0.6"
  else sleep 60; fi
done
