#!/bin/bash
# (5090 12/16 15:42, NEWS 15:30 rule) a checkpoint beat the current best on track v2 (realeval >= 62/64, lower 5-lap total):
#   update results/rma_final/best_v2.txt, point the not-yet-launched continuation line ($CONT, default 620) at it,
#   keep ONE "CURRENT BEST (v2)" line at the top of RESULTS_5090.md, push the checkpoint.      usage: newbest.sh TAG TOTAL [finished]
set -e
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; Q=$W/handoff_5090/queue_final.txt
CONT=${CONT:-$(cat $R/next_cont.txt 2>/dev/null || echo 620)}
tag=$1; tot=$2; fin=${3:-64/64}; run=${tag%%_eval*}; st=${tag#*_}; ck=results/rma_final/$run/adapt/$st.pt
cd $W
# (17:35, NEWS 17:30) only runs listed in newbest_runs.txt (the 622@38M lineage) may become the best; next_cont.txt = 0 -> start points stay put
if [ -s $R/newbest_runs.txt ] && ! grep -qw "$run" $R/newbest_runs.txt; then echo "newbest: $run not in newbest_runs.txt, skipped"; exit 0; fi
# (17:45, NEWS 17:10 / 17:30) HAIRPIN gate: 32 REAL_p50 trials with trajectory dumps, hairpin_gap.py s 8-10. Sim calibration on the car's pair:
#   622@38M (car clean) body-gap p10 15.0 cm, 622@100M (car hairpin crash) 12.7 cm -> clean = p10 >= 14 cm and no pass < 5 cm. Log: hairpin.log
E=$W/handoff_5090/eval_1216; PY=${PY:-/home/kh/venv/f1-5090/bin/python}; d=$(mktemp -d)
TSX=$(awk -v r=$run '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null || true)   # (18:55) new race line runs: their own line
(cd $W/../h2h_code/src/f1tenth && TRAJ_DUMP=$d/tr PROC_NOISE=0.025,0.005,0.015,0.1,0.2 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CORNER_DRAG=0.5 \
  CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 PYTHONDONTWRITEBYTECODE=1 timeout 900 $PY ../../handoff_5090/tools/lap5_traj_lock.py ${TSX:-$E/tset16} $E/REAL_p50.yaml $W/src/f1tenth/$ck \
  --tracks Final1215L_l1207 --n 32 --seed 41 > /dev/null 2>&1 < /dev/null)
hp=$($PY $W/handoff_5090/tools/hairpin_gap.py $E/tset16/maps_real/Final1215L_l1207.npz $d/tr_0.npz --win 8,10 2>&1 | tail -1); rm -rf $d
p10=$(echo "$hp" | sed -nE 's#.*body gap min/p1/p10/med [0-9.]+ / [0-9.]+ / ([0-9.]+) / .*#\1#p'); nlow=$(echo "$hp" | grep -oE "passes < 5 cm [0-9]+" | awk '{print $5}')
ok=$(awk -v p=${p10:-0} -v n=${nlow:-99} 'BEGIN{print (p >= 14 && n == 0) ? "CLEAN" : "NOT CLEAN"}')
echo "$tag $(date '+%m-%d %T') realeval $fin $tot | $hp | $ok" >> $R/hairpin.log
if [ "$ok" != CLEAN ]; then echo "newbest: $tag hairpin NOT CLEAN (p10 ${p10:-?} cm, < 5 cm ${nlow:-?}), not taken"; exit 0; fi
git checkout -q -- handoff_5090/tools/__pycache__ 2>/dev/null || true
git pull -q --rebase --autostash origin claude/1214-rtx5090 || true
echo "$tag $tot" > $R/best_v2.txt
if [ "$CONT" = 0 ]; then   # every not-yet-launched line of the 622@38M lineage starts from the new (hairpin-clean) best
  for i in $(cat $R/newbest_runs.txt); do grep -qx "$i" $R/launched.txt || sed -i -E "/^$i\|/ s#START=[^ ]+#START=$ck#" $Q; done
  echo "newbest: queued lineage lines now start from $tag (hairpin p10 $p10 cm)"
elif grep -qx "$CONT" $R/launched.txt; then   # (12/16 16:13) the continuation already runs: add a new line cloned from it, starting from the new best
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
        f"(results/rma_final/{run}/adapt/eval{st}.pt, pushed). " +
        ("Hairpin-clean (s 8-10 body-gap p10 >= 14 cm, hairpin.log): the queued 622@38M-lineage runs start from it.\n" if cont == '0' else f"Continuation {cont} ({cst}) starts from it.\n"))
i = s.find("## TO_TEAM (5090 -> 5060)"); j = s.find("\n", s.find("\n", i) + 1) + 1
k = s.find("- **CURRENT BEST (v2", j)
if k >= 0:
    e = s.find("\n", k) + 1; s = s[:k] + line + s[e:]
else:
    s = s[:j] + line + s[j:]
open(p, 'w').write(s)
EOF
git add handoff_5090/RESULTS_5090.md $Q
git add -f $R/best_v2.txt $R/next_cont.txt $R/gates.log $R/hairpin.log $R/newbest_runs.txt $W/src/f1tenth/$ck $R/$run/sim2real 2>/dev/null || true
git commit -qm "5090: new best $tag (realeval v2 $fin, $tot s); continuation $CONT from it

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
git pull -q --rebase --autostash origin claude/1214-rtx5090
git push -q origin HEAD:claude/1214-rtx5090
git log --oneline -1 | cut -c1-90
