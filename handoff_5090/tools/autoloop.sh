#!/bin/bash
# (5090 12/17 02:18, NEWS 02:15 r194) loop table (tools/loopeval.sh: keeper-identical realeval + loop_table.py) on every new checkpoint of the runs in
# results/rma_final/loop_runs.txt -> results/rma_final/loop.log. Stop: touch results/rma_final/loop.stop
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; OUT=$R/loop.log; touch $OUT $R/loop_runs.txt
D=/tmp/autoloop_dumps; mkdir -p $D
stop_at() { [ -s $R/stop_at.txt ] && head -1 $R/stop_at.txt || echo "12-17 15:00"; }
while [ ! -f $R/loop.stop ] && [ "$(date '+%m-%d %H:%M')" \< "$(stop_at)" ]; do
  for run in $(grep -vE '^#' $R/loop_runs.txt); do
    for ck in $(ls $R/$run/adapt/eval*M.pt 2>/dev/null); do
      tag=${run}_$(basename $ck .pt); grep -q " $tag:" $OUT && continue
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      l=$(OUTD=$D bash $W/handoff_5090/tools/loopeval.sh $tag 2>&1 | tail -1)
      echo "$(date '+%m-%d %T') $l" >> $OUT; rm -f $D/${tag}_*.npz
    done
  done
  sleep 60
done
