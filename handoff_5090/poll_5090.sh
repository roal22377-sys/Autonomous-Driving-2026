#!/bin/bash
# (5090) One poller for all runs: evaluates every new checkpoint with select.sh (same conditions / seeds / gate), MAXJ at a time.
# CPU saving: UNSEEN first — if UNSEEN ALL % < 91's the checkpoint already fails the gate, so its 5-lap conditions are skipped
# (logged as "sel <name> prefilter ..."). Plan per run read from <run>/backup/f1tenth.yaml (track_preview.plan.a_brake).
#   runs to watch: results/rma_main1205/poll_runs.txt (one IDX per line); extra checkpoints: poll_extra.txt ("path plan").
# start (venv active): PY=python setsid nohup bash handoff_5090/poll_5090.sh > /dev/null 2>&1 < /dev/null &
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; R=$F/results/rma_main1205; O=$R/sel5090
PY=${PY:-python}; MAXJ=${MAXJ:-2}; T7=$H5/data/installation_1207; mkdir -p $O/cfg; touch $R/poll_runs.txt $R/poll_extra.txt
unseen_cfg() {  # plan -> UNSEEN eval yaml (same file select.sh's mkcfg makes)
  local base; case $1 in 45) base=s9;; 50) base=brk50;; *) base=brk;; esac
  local out=$O/cfg/car1211b_p$1_r0.40_b5.3.yaml
  [ -f $out ] || sed -e "s/^  steer_right_max_nominal: .*/  steer_right_max_nominal: 0.40/" -e "s/^  a_brake_nominal: .*/  a_brake_nominal: 5.3/" $F/configs/task/sim_eval_car1211b_$base.yaml > $out
  echo $out
}
evalone() {  # ckpt name plan
  local ck=$1 nm=$2 plan=$3 f=$O/$2_UNSEEN.txt
  if ! grep -q ALL $f 2>/dev/null; then
    (cd $F && SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.5 LOADX_ACC=1.0 LOADX_LEFT_ONLY=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=2 \
      $PY $H5/tools/style_check.py $T7 $(unseen_cfg $plan) $ck --reps 4 > $f 2>&1 < /dev/null)
  fi
  local u=$(grep -oE 'ALL [0-9.]+' $f | awk '{print $2}') b=$(grep -oE 'ALL [0-9.]+' $O/91_250M_UNSEEN.txt | awk '{print $2}')
  if [ -n "$u" ] && [ -n "$b" ] && awk "BEGIN{exit !($u < $b)}"; then
    echo "sel $nm prefilter $(date '+%m-%d %T'): UNSEEN ALL $u% < 91's $b% -> fails the gate; 5-lap conditions skipped" >> $R/runs_5090.log
    touch $O/$nm.prefail; return
  fi
  PLAN=$plan PY=$PY TH=2 bash $H5/select.sh $ck > /dev/null 2>&1 < /dev/null
}
planof() { local a=$(awk '/^  plan:/{p=1} p && /^    a_brake:/{print $2; exit}' $1/backup/f1tenth.yaml 2>/dev/null)
  case $a in 4.5) echo 45;; 5.0|5) echo 50;; *) echo 55;; esac; }
declare -A started
while [ ! -f $R/poll_5090.stop ]; do
  todo=()
  for r in $(cat $R/poll_runs.txt); do
    for ck in $(ls $R/$r/adapt/eval*M.pt 2>/dev/null | sort -V); do
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      todo+=("$ck|${r}_$(basename $ck .pt | sed 's/eval//')|$(planof $R/$r)")
    done
  done
  while read -r p pl; do [ -n "${p:-}" ] && [ -f "$p" ] && todo+=("$p|$(basename $(dirname $(dirname $p)))_$(basename $p .pt | sed 's/eval//')|$pl"); done < $R/poll_extra.txt
  for t in "${todo[@]}"; do
    IFS='|' read ck nm plan <<< "$t"
    [ -n "${started[$nm]:-}" ] && continue
    [ -f $O/$nm.prefail ] && continue
    grep -qE "^sel $nm " $R/runs_5090.log && [ -s $O/${nm}_FRESH.txt ] && continue
    while [ $(jobs -rp | wc -l) -ge $MAXJ ]; do sleep 10; done
    started[$nm]=1; evalone $ck $nm $plan &
    sleep 5
  done
  sleep 30
done
