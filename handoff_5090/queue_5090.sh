#!/bin/bash
# GPU slot queue for the 5090 (2 runs x 16384 envs = 24 GB of 32 GB; a third does not fit).
# Keeps MAXRUN run_recipe.sh runs going; pops the first line of results/rma_main1205/queue_5090.txt when a slot frees:
#   IDX|OV|SEED|SET|extra env (k=v ..., e.g. START=... STEPS=... TRAIN=...);  S2||||IDX=240 runs handoff_5090/s2_rma.sh (one slot)
# start (venv active): PY=python setsid nohup bash handoff_5090/queue_5090.sh > /dev/null 2>&1 < /dev/null &
# stop: touch results/rma_main1205/queue_5090.stop
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; Q=$R/queue_5090.txt; MAXRUN=${MAXRUN:-2}; PY=${PY:-python}
touch $Q
while [ ! -f $R/queue_5090.stop ]; do
  # slots in use = run_recipe runs not started by s2_rma.sh + running s2_rma.sh scripts (one slot for the whole S2 pipeline)
  n=0; for p in $(pgrep -f "[b]ash handoff_5090/s2_rma.sh"); do pp=$(ps -o ppid= -p $p | tr -d ' '); grep -q s2_rma /proc/$pp/cmdline 2>/dev/null || n=$((n + 1)); done   # top-level S2 only
  for p in $(pgrep -f "[b]ash handoff_5090/run_recipe.sh"); do pp=$(ps -o ppid= -p $p | tr -d ' '); grep -q s2_rma /proc/$pp/cmdline 2>/dev/null || n=$((n + 1)); done
  if [ "$n" -lt "$MAXRUN" ] && [ -s $Q ]; then
    line=$(head -1 $Q); sed -i 1d $Q
    IFS='|' read idx ov seed set envs <<< "$line"
    if [ "$idx" = S2 ]; then (cd $W && env $envs PY=$PY setsid nohup bash handoff_5090/s2_rma.sh > /dev/null 2>&1 < /dev/null &)   # line: S2||||IDX=240 ...
    else (cd $W && env $envs IDX=$idx OV=$ov SEED=$seed SET="$set" PY=$PY setsid nohup bash handoff_5090/run_recipe.sh > /dev/null 2>&1 < /dev/null &); fi
    echo "queue launch $idx $(date '+%m-%d %T') | $line" >> $R/runs_5090.log
    sleep 90; continue
  fi
  sleep 30
done
