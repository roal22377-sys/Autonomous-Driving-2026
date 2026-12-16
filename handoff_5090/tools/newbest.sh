#!/bin/bash
# (5090 12/16 15:42, NEWS 15:30 rule) a checkpoint beat the current best on track v2 (realeval >= 62/64, lower 5-lap total):
#   update results/rma_final/best_v2.txt, point the not-yet-launched continuation line ($CONT, default 620) at it,
#   keep ONE "CURRENT BEST (v2)" line at the top of RESULTS_5090.md, push the checkpoint.      usage: newbest.sh TAG TOTAL [finished]
set -e
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; Q=$W/handoff_5090/queue_final.txt
CONT=${CONT:-$(cat $R/next_cont.txt 2>/dev/null || echo 620)}
tag=$1; tot=$2; fin=${3:-64/64}; run=${tag%%_eval*}; st=${tag#*_}; ck=results/rma_final/$run/adapt/$st.pt
cd $W
git checkout -q -- handoff_5090/tools/__pycache__ 2>/dev/null || true
git pull -q --rebase --autostash origin claude/1214-rtx5090 || true
echo "$tag $tot" > $R/best_v2.txt
if grep -qx "$CONT" $R/launched.txt; then   # (12/16 16:13) the continuation already runs: add a new line cloned from it, starting from the new best
  new=$(( $(grep -oE "^6[0-9][0-9]\|" $Q | tr -d '|' | sort -n | tail -1) + 1 )); line=$(grep "^$CONT|" $Q | head -1)
  nl=$(echo "$line" | sed -E "s/^$CONT\|/$new|/; s#START=[^ ]+#START=$ck#")
  nl=$(echo "$nl" | awk -F'|' -v OFS='|' -v n=$new '{$3 = 200 + n % 100; print}')
  printf '# %s = (5090 newbest.sh %s) clone of %s starting from the new best %s\n%s\n' "$new" "$(date +%H:%M)" "$CONT" "$tag" "$nl" >> $Q
  CONT=$new
else
  sed -i -E "/^$CONT\|/ s#START=[^ ]+#START=$ck#" $Q
fi
echo $CONT > $R/next_cont.txt
python3 - "$tag" "$tot" "$fin" "$CONT" "$(grep -qx "$CONT" $R/launched.txt && echo launched || echo queued)" <<'EOF'
import sys, time
tag, tot, fin, cont, cst = sys.argv[1:6]
p = 'handoff_5090/RESULTS_5090.md'; s = open(p).read()
run, st = tag.split('_eval')
line = (f"- **CURRENT BEST (v2, updated {time.strftime('%H:%M')}): {run}@{st} realeval REAL_p50 {fin}, 5 laps {tot} s** "
        f"(results/rma_final/{run}/adapt/eval{st}.pt, pushed). Continuation {cont} ({cst}) starts from it.\n")
i = s.find("## TO_TEAM (5090 -> 5060)"); j = s.find("\n", s.find("\n", i) + 1) + 1
k = s.find("- **CURRENT BEST (v2", j)
if k >= 0:
    e = s.find("\n", k) + 1; s = s[:k] + line + s[e:]
else:
    s = s[:j] + line + s[j:]
open(p, 'w').write(s)
EOF
git add handoff_5090/RESULTS_5090.md $Q
git add -f $R/best_v2.txt $R/next_cont.txt $R/gates.log $W/src/f1tenth/$ck $R/$run/sim2real 2>/dev/null || true
git commit -qm "5090: new best $tag (realeval v2 $fin, $tot s); continuation $CONT from it

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git pull -q --rebase --autostash origin claude/1214-rtx5090
git push -q origin HEAD:claude/1214-rtx5090
git log --oneline -1 | cut -c1-90
