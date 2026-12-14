#!/bin/bash
# 12/14 00:10 run tools_1213/realobs_entry.py on every new checkpoint of 125 / 126 (real-observation hairpin-entry test)
cd /home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205
PY=/home/daehyeok/venv/f1tenth-gpu/bin/python
done_list=""
while true; do
  for ck in $(ls 129/adapt/eval*M.pt 2>/dev/null | sort -V); do
    case " $done_list " in *" $ck "*) continue;; esac
    sleep 30   # let the checkpoint finish writing
    out=$(CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 nice -n 12 $PY tools_1213/realobs_entry.py $ck 2>&1 | tail -1)
    echo "realobs $(date '+%m-%d %T') $out" >> runs.log
    done_list="$done_list $ck"
  done
  grep -qE "^run 129 end" runs.log && [ $(ls 129/adapt/eval*M.pt 2>/dev/null | wc -l) -gt 0 ] && n=$(echo $done_list | wc -w) && [ $n -ge $(ls 129/adapt/eval*M.pt 2>/dev/null | wc -l) ] && break
  sleep 120
done
echo "realobs_watch done $(date '+%m-%d %T')" >> runs.log
