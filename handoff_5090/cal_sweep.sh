#!/bin/bash
# (5090, 12/15 11:35) CAL sweep (NEWS 11:15): eval physics candidates scored on (a) 91 section times vs the car, (c) the car ORDER
# 91 ~ 221 < 133 < 132 (5-lap totals, 32 matched trials, seeds 41, N02 protocol otherwise: Qualify1214_l1207, slew_low_down 3, car
# braking 5.3, grip 1211b, symmetric loadx). (b) the paired recorded-command yaw is tools/openloop_rec.py with the same env.
# A setting = name|loadx|right lock|left lock|csf scale[|FLB front-friction-circle share under braking]. Output: results/rma_main1205/cal/<setting>_<model>.txt (+ _0.npz traj dumps)
# (11:55) COURSE=Qualify1214_l30s TSET=handoff_5090/data/lines_1215 for the l30s line (give the settings their own names).
# SEED=51 = fresh trials (name those settings e.g. C02s51).
# usage: bash handoff_5090/cal_sweep.sh "R46|0.2|0.46|0.46|0.67" ["..."]   (MODELS="91:45 221:50 133:55 132:55" default)
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; H5=$W/handoff_5090; PY=${PY:-python}
TS=${TSET:-$H5/data/carset}; R=$F/results/rma_main1205; O=$R/cal; mkdir -p $O/cfg; TH=${TH:-2}
MODELS=${MODELS:-"91:45 221:50 133:55 132:55"}
ck() { case $1 in 91) echo $R/91/adapt/eval250M.pt;; 132|133) echo $R/$1/adapt/eval101M.pt;; 221|226|238) echo $R/$1/adapt/eval100M.pt;;
  *) echo $R/${1%@*}/adapt/eval${1#*@}.pt;; esac; }
cd $F
for s in "$@"; do IFS='|' read nm lx rl ll cs flb <<< "$s"
  for m in $MODELS; do md=${m%%:*}; pl=${m##*:}
    case $pl in 45) base=s9;; 50) base=brk50;; *) base=brk;; esac
    y=$O/cfg/${nm}_p$pl.yaml
    sed -e "s/^  steer_right_max_nominal: .*/  steer_right_max_nominal: $rl/" -e "s/^  steer_left_max_nominal: .*/  steer_left_max_nominal: $ll/" \
        -e "s/^  csf_scale_nominal: .*/  csf_scale_nominal: $cs/" -e "s/^  a_brake_nominal: .*/  a_brake_nominal: 5.3/" \
        $F/configs/task/sim_eval_car1211b_$base.yaml > $y
    f=$O/${nm}_${md//@/_}.txt; [ -s $f ] && grep -q forward $f && continue
    ( [ -n "$flb" ] && export FRONT_FC_BRAKE=$flb; TRAJ_DUMP=$O/${nm}_${md//@/_} SLEW_LOW_DOWN=3.0 LOADX_BRAKE=$lx LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=$TH \
      $PY $H5/tools/lap5_traj_lock.py $TS $y $(ck $md) --tracks ${COURSE:-Qualify1214_l1207} --n 32 --seed ${SEED:-41} > $f 2>&1 < /dev/null ) &
  done
done
wait
for s in "$@"; do nm=${s%%|*}
  echo "cal $nm ($s) $(date '+%m-%d %T'): $(for m in $MODELS; do md=${m%%:*}; echo -n "$md $(grep -E 'forward:' $O/${nm}_${md//@/_}.txt | grep -oE 'finished [0-9]+/[0-9]+|5-lap total [0-9.]+' | tr '\n' ' ')| "; done)" >> $R/runs_5090.log
done
