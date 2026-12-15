#!/bin/bash
# (5090, 12/15 12:20) P2 screen (NEWS 12:20) for the P1 runs: every eval*M.pt of $RUNS (age > 60 s) gets fresh-seed (51) CAL0.2 /
# CAL0.4 (cal/C02s51_*, C04s51_*) and then select_n02 (seeds 41: SHIFT / UNSEEN / LOWG02 / R06). select_x, realobs and seed-41 CAL run
# through autox2 / autogate / autocal.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); R=$W/src/f1tenth/results/rma_main1205; RUNS=${RUNS:-"260 261"}
while [ ! -f $R/p2.stop ]; do
  did=0
  for r in $RUNS; do for ck in $(ls $R/$r/adapt/eval*M.pt 2>/dev/null | sort -V); do
    [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
    tag=$(basename $ck .pt | sed 's/eval//'); nm=${r}_$tag
    if [ ! -f $R/cal/C04s51_${nm}_0.npz ]; then
      SEED=51 MODELS="$r@$tag:50" bash $W/handoff_5090/cal_sweep.sh "C02s51|0.2|0.46|0.46|0.67|0.6" "C04s51|0.4|0.46|0.46|0.67|0.6"; did=1
    fi
    if ! grep -qE "^seln02 $nm " $R/runs_5090.log; then PLAN=50 bash $W/handoff_5090/select_n02.sh $ck; did=1; fi
  done; done
  [ $did = 0 ] && sleep 60
done
