#!/bin/bash
# (5090 12/17 01:25, NEWS 01:35) shaper eval (tools/shapeeval.sh: 5 laps x 32 REAL_p50 WITH the node VESC shaper + zone time + shaper-changed share of
# zone steps) on every new checkpoint of the runs in results/rma_final/shape_runs.txt -> results/rma_final/shaper.log. Stop: touch results/rma_final/shape.stop
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; OUT=$R/shaper.log; touch $OUT $R/shape_runs.txt
D=/tmp/autoshape_dumps; mkdir -p $D
stop_at() { [ -s $R/stop_at.txt ] && head -1 $R/stop_at.txt || echo "12-17 15:00"; }
while [ ! -f $R/shape.stop ] && [ "$(date '+%m-%d %H:%M')" \< "$(stop_at)" ]; do
  for run in $(grep -vE '^#' $R/shape_runs.txt); do
    for ck in $(ls $R/$run/adapt/eval*M.pt 2>/dev/null); do
      tag=${run}_$(basename $ck .pt); grep -q "^$tag " $OUT && continue
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      l=$(OUTD=$D bash $W/handoff_5090/tools/shapeeval.sh $tag 2>&1 | tail -1)
      echo "$(echo "$l" | cut -d' ' -f1) $(date '+%m-%d %T') ${l#* }" >> $OUT; rm -f $D/${tag}_*.npz
    done
  done
  sleep 60
done
