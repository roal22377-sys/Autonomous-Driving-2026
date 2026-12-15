#!/bin/bash
# (5090) Runs the CAR GATE (cargate.sh) automatically for every checkpoint that gets a "sel <name>" line in runs_5090.log
# (name = <run>_<tag> -> results/rma_main1205/<run>/adapt/eval<tag>.pt). Skips names that already have a "cargate" line.
# start (venv active): PY=python setsid nohup bash handoff_5090/autogate.sh > /dev/null 2>&1 < /dev/null &
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log
while [ ! -f $R/autogate.stop ]; do
  todo=()
  # only checkpoints selected on Qualify1214 (after the 21:10 baseline line), not 91 itself
  for nm in $(awk '/^sel 91_250M 12-14 21:1/{f=1} f' $L | grep -oE "^selx? [0-9a-z]+_[0-9a-zA-Z]+ [0-9]" | awk '{print $2}' | grep -v "^91_" | sort -u); do
    grep -qE "^cargate3 $nm:" $L && continue
    ck=$R/${nm%_*}/adapt/eval${nm##*_}.pt
    [ -f $ck ] && todo+=($ck)
  done
  [ ${#todo[@]} -gt 0 ] && bash $W/handoff_5090/cargate.sh "${todo[@]}" > /dev/null 2>&1
  sleep 60
done
