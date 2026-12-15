#!/bin/bash
# (5090, 12/15 02:50 agreement) EXTRA selection set in the corrected physics (loadx_brake 0.0-0.4: the sim no longer spins at lock).
# Same protocol as select.sh (32 matched trials, seeds 41 or SEL_SEED, Qualify1214_l1207, 5 laps standing start, slew 9 + gentle
# low-speed braking), conditions (symmetric braking load scale, right lock, car braking, grip base, grid, FLB front share):
#   XS02r42  loadx 0.2 both sides, r 0.42, b 5.3     <- main pace condition
#   XS00r42  loadx 0.0             XS04r42  loadx 0.4         XS02F  loadx 0.2 + FLB 0.5 (front friction circle, experimental)
#   XLOWG02  low grip (1213) at loadx 0.2           XGRID02  car grid pose at loadx 0.2
# (11:40) COURSE=Qualify1214_l30s TSET=handoff_5090/data/lines_1215 SEL_TAG=_l30s = the same set on the l30s line.
# Files: sel5090${SEL_TAG}/<name>_X<cond>.jsonl/.txt (rank.py ignores them; rank_x.py ranks them).
# usage: PLAN=50 bash handoff_5090/select_x.sh /abs/ckpt.pt [...]   (or 91 for the baseline, plan 45)
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; PY=${PY:-python}
TS=${TSET:-$H5/data/carset}; R=$F/results/rma_main1205; O=$R/sel5090${SEL_TAG:-}; mkdir -p $O/cfg; TH=${TH:-2}
GRIDP=${GRIDP:--7.93,-0.73,-0.26}
CONDS="XS02r42|0.2|0.42|1211b||| XS00r42|0.0|0.42|1211b||| XS04r42|0.4|0.42|1211b||| XS02F|0.2|0.42|1211b||0.5| XLOWG02|0.2|0.42|1213||| XGRID02|0.2|0.42|1211b|GRIDPOSE||"
mkcfg() {  # plan lock grip
  local base; case $1 in 45) base=s9;; 50) base=brk50;; *) base=brk;; esac
  local out=$O/cfg/car$3_p$1_r$2_b5.3.yaml
  [ -f $out ] || sed -e "s/^  steer_right_max_nominal: .*/  steer_right_max_nominal: $2/" -e "s/^  a_brake_nominal: .*/  a_brake_nominal: 5.3/" $F/configs/task/sim_eval_car$3_$base.yaml > $out
  echo $out
}
evalx() {  # ckpt name plan
  cd $F
  for c in $CONDS; do IFS='|' read nm lx lock grip grid flb <<< "$c"
    f=$O/${2}_$nm.txt; [ -s $f ] && grep -q forward $f && continue
    rm -f $O/${2}_$nm.jsonl; y=$(mkcfg $3 $lock $grip)
    ( [ "$grid" = GRIDPOSE ] && export GRID_POSE=$GRIDP; [ -n "$flb" ] && export FRONT_FC_BRAKE=$flb
      SLEW_LOW_DOWN=3.0 LOADX_BRAKE=$lx LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 TRIALS_OUT=$O/${2}_$nm.jsonl CUDA_VISIBLE_DEVICES= \
      OMP_NUM_THREADS=$TH $PY $H5/tools/lap5_check.py $TS $y $1 --tracks ${COURSE:-Qualify1214_l1207} --n 32 --seed ${SEL_SEED:-41} > $f 2>&1 < /dev/null ) &
  done
  wait
  echo "selx${SEL_TAG:-} $2 $(date '+%m-%d %T'): $(for c in $CONDS; do nm=${c%%|*}; echo -n "$nm $(grep -E 'forward:' $O/${2}_$nm.txt | grep -oE 'finished [0-9]+/[0-9]+|5-lap total [0-9.]+' | tr '\n' ' ')| "; done)" >> $R/runs_5090.log
}
PLAN=${PLAN:-50}
for a in "$@"; do
  if [ "$a" = 91 ]; then evalx $R/91/adapt/eval250M.pt 91_250M 45
  else ck=$(realpath $a); evalx $ck $(basename $(dirname $(dirname $ck)))_$(basename $ck .pt | sed 's/eval//') $PLAN; fi
done
