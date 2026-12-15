#!/bin/bash
# (5090, 12/15 13:45) P3 (NEWS 12:20): generalist benchmark on the corrected physics (N02: loadx 0.2, right lock 0.42, slew_low_down 3)
# for 91 / 92 / 247@25M / 249@49M / 264@13M: UNSEEN (style_check, 92 only; the others are in select_n02) and H2H probes
# (h2h_probe_5090.py on Qualify1214_l1207): A = trailing a 0.6-0.9 x plan opponent 3-10 m ahead (2400 steps), B = half-lap start, 10 laps.
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; R=$F/results/rma_main1205; O=$R/p3; C=$R/sel5090_n02/cfg; PY=${PY:-python}
cd $F
export SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=2
( $PY $W/handoff_5090/tools/style_check.py $W/handoff_5090/data/installation_1207 $C/car1211b_p45_r0.40_b5.3.yaml $R/92/adapt/eval200M.pt --reps 4 > $O/92_UNSEEN.txt 2>&1 ) &
for m in "91|91/adapt/eval250M|45" "92|92/adapt/eval200M|45" "247_25M|247/adapt/eval25M|50" "249_49M|249/adapt/eval49M|50" "264_13M|264/adapt/eval13M|50"; do
  IFS='|' read nm ck pl <<< "$m"
  ( $PY h2h_probe_5090.py $R/$ck.pt --override $C/car1211b_p${pl}_r0.42_b5.3.yaml --n 32 --steps 2400 > $O/${nm}_A_trail.txt 2>&1 ) &
  ( $PY h2h_probe_5090.py $R/$ck.pt --override $C/car1211b_p${pl}_r0.42_b5.3.yaml --n 32 --steps 6400 --half 1.0 > $O/${nm}_B_half10.txt 2>&1 ) &
done
wait
echo "p3 done $(date '+%m-%d %T')" >> $R/runs_5090.log
