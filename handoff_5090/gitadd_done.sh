#!/bin/bash
# (5090) stage results safely: runs log + finished (untouched > 12 min) selection / CAL text files + given extra paths
R=$(cd "$(dirname "$0")/.." && pwd)/src/f1tenth/results/rma_main1205
git add -f $R/runs_5090.log
find $R/sel5090 $R/sel5090_s51 $R/sel5090_n02 $R/sel5090_l30s $R/cal -type f \( -name '*.txt' -o -name '*.jsonl' -o -name '*.yaml' \) -mmin +12 -print0 2>/dev/null | xargs -0 -r git add -f
[ $# -gt 0 ] && git add -f "$@"
