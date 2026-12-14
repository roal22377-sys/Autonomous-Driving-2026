#!/bin/bash
# (12/15 02:55) N02 = the same protocol at the CORRECTED braking physics (loadx 0.2 both sides; r44/r45), R06 = robustness at 0.6
# Selection protocol (docs/debate_1214 FINAL_CONSENSUS + r10 review) — CPU, runs while the GPU trains.
# usage: bash handoff_5090/select.sh 91              (the baseline, once; deployed plan 4.5)
#        bash handoff_5090/select.sh 201 202 ...     (polls results/rma_main1205/<run>/adapt/eval*M.pt as they appear)
#        bash handoff_5090/select.sh path/to/evalXM.pt
#   PLAN=50 for runs trained with preview plan a_brake 5.0 (default 55). TH = threads per job (default 2).
# Per checkpoint, 32 matched seeds (--seed 41, env e = trial e for every model), Qualify1213 forward, 5 laps standing start,
# slew 9, gentle low-speed braking; every trial is written to sel5090/<name>_<cond>.jsonl (rank with handoff_5090/rank.py):
#   L05_b53 / L05_b46     braking understeer on LEFT turns only, scale 0.5, right lock 0.40, car braking 5.3 / 4.6 m/s^2
#   S05r42 S05r44 S06r42 S06r44 (_b53)   both sides 0.5 / 0.6 x right lock 0.42 / 0.44, braking 5.3
#   S06r42_b46            the harshest symmetric case with braking 4.6
#   LOWG                  12/13 low-grip car (front csf 0.45) + L05_b53
#   GRID                  L05_b53 from the car's grid pose (-1.9, -0.05, 0.0)
#   SHIFT40-47            8 held-out wall-shifted Qualify1213 variants with the ORIGINAL line (barriers pushed, no re-map),
#                         4 seeds each = 32 trials pooled by rank.py (completion gate + paired time)
#   FRESH                 no braking understeer (loadx 1.0 = old physics, a rested car like run 1427): completion gate only,
#                         pace = tiebreaker (debate r13)
#   UNSEEN                unseen courses (style_check, 4 reps), deployed plan, slew 9, L05 physics: ALL % must stay >= 91
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; PY=${PY:-python}
T7=$H5/data/installation_1207; TS=$H5/data/carset; R=$F/results/rma_main1205; O=$R/sel5090${SEL_TAG:-_n02}; mkdir -p $O/cfg   # SEL_SEED=51 SEL_TAG=_s51 = fresh-seed check
TH=${TH:-2}
COURSE=${COURSE:-Qualify1214_l1207}; QS=${QS:-Qualify1214}   # (12/14 21:00) qualifying course re-mapped: Qualify1214 (Qualify1213 = old walls)
GRIDP=${GRIDP:--7.93,-0.73,-0.26}   # car grid pose on Qualify1214 (old grid -1.9,-0.05 transformed); on Qualify1213 use -1.9,-0.05,0.0
# name | left_only | loadx | right lock | car braking | grip base | grid
CONDS="N02r42|0|0.2|0.42|5.3|1211b| N02r44|0|0.2|0.44|5.3|1211b| N02b46|0|0.2|0.42|4.6|1211b| N00r42|0|0.0|0.42|5.3|1211b| N04r42|0|0.4|0.42|5.3|1211b| LOWG02|0|0.2|0.42|5.3|1213| GRID02|0|0.2|0.42|5.3|1211b|GRIDPOSE| R06r42|0|0.6|0.42|5.3|1211b|"
mkcfg() {  # plan(45|50|55) lock brake grip -> path of a generated eval yaml
  local base; case $1 in 45) base=s9;; 50) base=brk50;; *) base=brk;; esac
  local src=$F/configs/task/sim_eval_car$4_$base.yaml out=$O/cfg/car$4_p$1_r$2_b$3.yaml
  [ -f $out ] || sed -e "s/^  steer_right_max_nominal: .*/  steer_right_max_nominal: $2/" -e "s/^  a_brake_nominal: .*/  a_brake_nominal: $3/" $src > $out
  echo $out
}
done_ck() { [ -s $O/$1_UNSEEN.txt ] && grep -q "ALL" $O/$1_UNSEEN.txt || return 1
  for v in 40 41 42 43 44 45 46 47; do [ -s $O/$1_SHIFT$v.txt ] && grep -q forward $O/$1_SHIFT$v.txt || return 1; done
  for c in $CONDS; do [ -s $O/$1_${c%%|*}.txt ] && grep -q forward $O/$1_${c%%|*}.txt || return 1; done; }
evalck() {  # ckpt name plan
  cd $F
  done_ck $2 && return
  for c in $CONDS; do IFS='|' read nm lo lb lock brk grip grid <<< "$c"
    f=$O/${2}_$nm.txt; [ -s $f ] && grep -q forward $f && continue
    rm -f $O/${2}_$nm.jsonl
    y=$(mkcfg $3 $lock $brk $grip)
    ([ "$grid" = GRIDPOSE ] && grid=$GRIDP; GRID_POSE=$grid SLEW_LOW_DOWN=3.0 LOADX_BRAKE=$lb LOADX_ACC=1.0 LOADX_LEFT_ONLY=$lo TRIALS_OUT=$O/${2}_$nm.jsonl CUDA_VISIBLE_DEVICES= \
      OMP_NUM_THREADS=$TH $PY $H5/tools/lap5_check.py $TS $y $1 --tracks $COURSE --n 32 --seed ${SEL_SEED:-41} > $f 2>&1 < /dev/null) &
  done
  # SHIFT: 8 held-out wall-shifted variants (walls moved 5-15 cm, ORIGINAL race line = no re-mapping), 4 seeds each, L05 physics
  for v in 40 41 42 43 44 45 46 47; do
    f=$O/${2}_SHIFT$v.txt; [ -s $f ] && grep -q forward $f && continue
    rm -f $O/${2}_SHIFT$v.jsonl; y=$(mkcfg $3 0.40 5.3 1211b)
    (SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 TRIALS_OUT=$O/${2}_SHIFT$v.jsonl CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 \
      $PY $H5/tools/lap5_check.py $H5/data/$( [ "$QS" = Qualify1213 ] && echo q13shift || echo q14shift ) $y $1 --tracks ${QS}v${v}o --n 4 --seed ${SEL_SEED:-41} > $f 2>&1 < /dev/null) &
  done
  f=$O/${2}_UNSEEN.txt
  if ! { [ -s $f ] && grep -q ALL $f; }; then
    y=$(mkcfg $3 0.40 5.3 1211b)
    (SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=$TH \
      $PY $H5/tools/style_check.py $T7 $y $1 --reps 4 > $f 2>&1 < /dev/null) &
  fi
  wait
  echo "seln02 $2 $(date '+%m-%d %T'): $(for c in $CONDS; do nm=${c%%|*}; echo -n "$nm $(grep -E 'forward:' $O/${2}_$nm.txt | grep -oE 'finished [0-9]+/[0-9]+|5-lap total [0-9.]+' | tr '\n' ' ')| "; done) SHIFT $(cat $O/${2}_SHIFT4?.txt | grep -oE 'finished [0-9]+' | awk '{s+=$2} END {print s"/32"}') UNSEEN $(grep -oE 'ALL [0-9.]+%' $O/${2}_UNSEEN.txt | tr '\n' ' ')" >> $R/runs_5090.log
}
PLAN=${PLAN:-55}
runs=()
for a in "$@"; do
  if [ "$a" = 91 ]; then evalck $R/91/adapt/eval250M.pt 91_250M 45
  elif [ -f "$a" ]; then evalck $(realpath $a) $(basename $(dirname $(dirname $(realpath $a))))_$(basename $a .pt | sed 's/eval//') $PLAN
  else runs+=("$a"); fi
done
[ ${#runs[@]} -eq 0 ] && exit 0
while true; do               # poll: evaluate every finished checkpoint as soon as it is written (age > 60 s)
  pending=0
  for r in "${runs[@]}"; do
    for ck in $(ls $R/$r/adapt/eval*M.pt 2>/dev/null | sort -V); do
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && { pending=1; continue; }
      nm=${r}_$(basename $ck .pt | sed 's/eval//'); done_ck $nm && continue
      evalck $ck $nm $PLAN
    done
    grep -qE "^run $r end" $R/runs_5090.log 2>/dev/null || pending=1
  done
  [ $pending = 0 ] && break
  sleep 60
done
echo "select done $(date '+%m-%d %T') runs ${runs[*]}" >> $R/runs_5090.log
