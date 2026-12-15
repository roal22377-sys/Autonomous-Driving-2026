#!/bin/bash
# (5090, 12/15 11:15) KEEPER: (1) GPU watchdog every 60 s — if fewer than 2 trainings run and the queue is empty, append a
# fallback run (P1 (a) recipe from 249@49M, new seed) so the GPU never idles; logs "keeper ..." in runs_5090.log.
# (2) every PUSH_EVERY s (default 1800): regenerate tables, commit RESULTS / runs log / selection files / packaged run folders
# (PKG="247 ..."), pull --rebase, push to claude/1214-rtx5090 only. Stops at STOP_AT (default 15:30) or on keeper.stop.
# start: PY=python setsid nohup bash handoff_5090/keeper_5090.sh > /dev/null 2>&1 < /dev/null &
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; L=$R/runs_5090.log; Q=$R/queue_5090.txt
PUSH_EVERY=${PUSH_EVERY:-1800}; STOP_AT=${STOP_AT:-15:30}; PY=${PY:-python}
CS=$W/handoff_5090/data/carstarts_q14_2103.npz; OV=configs/task/sim_override_1214_brake_sym_p50_r46w.yaml
next_idx() { local m=310; for d in $R/[0-9][0-9][0-9]*; do b=$(basename $d); [[ "$b" =~ ^[0-9]+$ ]] && [ "$b" -gt "$m" ] && m=$b; done
  for b in $(grep -oE "fallback run [0-9]+" $L | awk '{print $3}'); do [ "$b" -gt "$m" ] && m=$b; done
  for i in $(cut -d'|' -f1 $Q 2>/dev/null | grep -E '^[0-9]+$'); do [ "$i" -gt "$m" ] && m=$i; done; echo $((m + 1)); }
last=$(date +%s); fseed=60
while [ ! -f $R/keeper.stop ] && [ "$(date +%H:%M)" \< "$STOP_AT" ]; do
  n=$(pgrep -fc "[p]ython -u train_rma_gpu.py")
  if [ "$n" -lt 2 ] && [ ! -s $Q ] && [ "$(date +%H:%M)" \< "14:45" ]; then
    i=$(next_idx); fseed=$((fseed + 1))
    echo "$i|$OV|$fseed|loadx_brake=0.4 loadx_brake_min=0.0 loadx_acc=1.0 loadx_left_only=0 eval_every_steps=1.25e7 car_starts=$CS car_start_p=0.05 car_start_tag=Q14F lr=1e-5 lr_max=5e-4 front_fc_brake=0.6 front_fc_brake_min=0.2|START=results/rma_main1205/91/adapt/eval250M.pt STEPS=2.5e7 TRAIN=qspec14s" >> $Q
    echo "keeper $(date '+%m-%d %T'): only $n trainings and empty queue -> fallback run $i (91 + CAL: 91@250M + right lock [0.38,0.50] + FLB U[0.2,0.6], plan 5.0, seed $fseed)" >> $L
  fi
  if [ $(( $(date +%s) - last )) -ge $PUSH_EVERY ]; then
    last=$(date +%s)
    ( cd $W && PY=$PY bash handoff_5090/update_table.sh > /dev/null 2>&1
      git checkout -- handoff_5090/tools/__pycache__/ 2>/dev/null
      git add handoff_5090/RESULTS_5090.md > /dev/null 2>&1
      git add -f $R/runs_5090.log $R/cmd_2*.sh > /dev/null 2>&1
      # only FINISHED selection / CAL files (untouched > 12 min): committing a file that a job is still writing makes the next
      # pull --rebase rewrite it, and the job's output then goes to the deleted inode (lost text outputs 11:14 / 11:35)
      find $R/sel5090 $R/sel5090_s51 $R/sel5090_n02 $R/sel5090_l30s $R/cal -type f \( -name '*.txt' -o -name '*.jsonl' -o -name '*.yaml' \) -mmin +12 -print0 2>/dev/null | xargs -0 -r git add -f > /dev/null 2>&1
      for p in ${PKG:-247}; do for f in $R/$p/adapt/eval*M.pt; do [ -f "$f" ] && git add -f $f; done; git add -f $R/$p/backup $R/$p/sim2real > /dev/null 2>&1; done
      if ! git diff --cached --quiet; then
        git commit -qm "5090 $(date +%H:%M): auto push (selection files, runs log, tables)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
        for k in 1 2 3; do git pull -q --rebase --autostash origin claude/1214-rtx5090 && git push -q origin HEAD:claude/1214-rtx5090 && break; sleep 20; done
        echo "keeper $(date '+%m-%d %T'): pushed $(git log --oneline -1 | cut -c1-8)" >> $L
      fi ) > /dev/null 2>&1
  fi
  sleep 60
done
