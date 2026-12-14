#!/bin/bash
# Polls the team's car branch for new driving logs and analyses each new session automatically (start it once, detached):
#   CARNEXT=$HOME/ad_carnext PY=python setsid nohup bash handoff_5090/watch_carlogs.sh > /dev/null 2>&1 &
# Every 10 min: git pull in $CARNEXT (branch claude/1205-car-next); for every logs/run_MMDD_HHMM_extracted not seen before,
# runs tools/car_check.py and writes src/f1tenth/results/rma_main1205/carlogs/<MMDD_HHMM>.txt plus one line in runs_5090.log:
#   "carlog <run> <time>: laps ... | sections ... | braking ... | radius ... | faults ..."
# Also copies the newest session notes (docs/sessions/SESSION_*.md, docs/CAR_RUN_*.md) next to them for reading.
# (5090 copy of watch_carlogs.sh: Qualify1214 course for sessions after 12/14 21:00)
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; PY=${PY:-python}; CN=${CARNEXT:-$HOME/ad_carnext}
O=$F/results/rma_main1205/carlogs; mkdir -p $O
while true; do
  git -C $CN pull -q --ff-only 2>/dev/null || git -C $CN fetch -q
  # our own branch: new commits from the team? (fetch only; pulling under running scripts is unsafe)
  git -C $W fetch -q origin 2>/dev/null
  NEW=$(git -C $W log --oneline HEAD..origin/claude/1214-rtx5090 2>/dev/null | head -5 | tr '\n' ' ')
  if [ -n "$NEW" ] && [ "$NEW" != "${LASTNEW:-}" ]; then
    echo "UPDATE $(date '+%m-%d %T'): new team commits on claude/1214-rtx5090: $NEW -> stop select.sh, git pull --rebase, read handoff_5090/NEWS_5090.md, restart" >> $F/results/rma_main1205/runs_5090.log
    LASTNEW=$NEW
  fi
  cp $CN/docs/sessions/SESSION_121[45]*.md $CN/docs/CAR_RUN_121[45]*.md $O/ 2>/dev/null
  for d in $(ls -d $CN/logs/run_121[4-7]_*_extracted 2>/dev/null | sort); do
    r=$(basename $d); r=${r#run_}; r=${r%_extracted}
    [ -s $O/$r.txt ] && continue
    [ -f $d/driving.csv ] || continue
    crs=Qualify1213_l1207; [[ "$r" > "1214_2059" ]] && crs=Qualify1214_l1207   # (5090) new map from 12/14 21:00
    (cd $F && CARNEXT=$CN $PY $W/handoff_5090/tools/car_check.py $r --course $crs > $O/$r.txt 2>&1)
    echo "carlog $r $(date '+%m-%d %T'): $(grep -E 'lap times|sections|braking|radius|fault' $O/$r.txt | sed 's/^  //' | tr '\n' '|' | cut -c1-600)" >> $F/results/rma_main1205/runs_5090.log
  done
  sleep 600
done
