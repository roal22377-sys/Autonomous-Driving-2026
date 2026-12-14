#!/bin/bash
# 12/14 22:40 run 136 = E4 (debate r26/r27): 135 + CAR-DERIVED HAIRPIN STARTS (5 % of resets on the Qualify1214 copies start from
# run 2103 apex states: off-line, heading lagging, 1-1.6 m/s) -> practise the car's real hairpin exit. Paired with 135 (same seed / recipe).
# 12/14 21:10 run 135 = SPECIALIST on the re-mapped course Qualify1214 (debate r14/r15): from 91@250M (debate r23; 132 over-brakes in the new-map hairpins), qspec14s
# (Qualify1214 35 % incl. 40 own-line + 40 original-line REAL wall-shift variants), left-only loadx U[0.4,1.0], plan 5.5, slew 9, 1e8 steps, eval every 25M.
# 12/14 17:45 run 132 = CAR-MATCHED SECTIONS + LATE BRAKING. Whole-lap section check of 91 on Qualify1213 (car 1427 / 1522:
# C0 4.36-4.73, C1 1.94-1.99, C2 1.70-1.74, C3 1.78-1.91 s): braking load transfer cut on LEFT turns only, scale 0.5 = 4.72 / 1.85 /
# 1.73 / 1.89, lap 15.14 (car 1522 15.16). 131 (loadx 0 both sides, acc 0.55) trained in a sim 1.4-1.9 s/lap slower than the car.
# Training: loadx_left_only, loadx_brake U[0.4, 0.8], loadx_acc 1.0 + sim_override_1214_brake (plan a_brake 5.5, a_brake 4.0-6.5
# nominal 5.5, slew down 9) + slew_low_down 3 + Qualify1213 x40. From 91@250M.
# 12/14 17:00 run 132 = LATE BRAKING (user: brake later, accelerate longer). Car logs 1522/1625/1636/1642: from top speed the
# model only ASKS for 3.7-4.3 m/s^2 (= old preview plan a_brake 4.5) and the car follows; the car can brake ~6 (manual stop
# 8 m/s -> 0 in 5.2 m) and follows 8+ m/s^2 commands with slew 9/12. Accel is already at the 30 A limit (4.0-4.6 m/s^2): unchanged.
# Sim: sim_override_1214_brake (plan a_brake 6.0, a_brake 4.5-7.0 nominal 6.0, slew down 9) + 131's car braking physics.
until grep -qE "^run 135 end" results/rma_main1205/runs.log 2>/dev/null || grep -qE "^run 135 end" runs.log 2>/dev/null; do sleep 60; done
# 12/13 23:10 run 125 (reviewed with the user): 91@250M with 91s OWN training settings, only (1) Qualify1213 x40 in the
# real family (tonight the car over-braked at the changed left hairpin: the LiDAR view drives it, swap test) and (2) gentle
# low-speed braking (slew_low_down 3.0 below 2.5 m/s = car config *g; faults 4.6 % sharp vs 0.5 % gentle; no sim cost).
# 12/13 23:00 run 125 = run 124 recipe + gentle low-speed braking (sim SLEW_LOW_DOWN 3.0 below 2.5 m/s = car slew_low_down), after 124.
# 12/13 21:00 run 122 = LOW-GRIP QUALIFIER from 91@250M (the car-proven model): 12/13 car in the left hairpins matched front
# csf ~0.45 (closed-loop replay of real entries), 91 nearly stopped there (0.7-1.0 m/s -> VESC judder / fault 4).
# Sim v4 (front grip 0.40-0.95) + low_speed_cost 0.6 (< 1.3 m/s) + Qualify1213 x10. After 121 leaves the GPU.
cd /home/daehyeok/projects/ad_rmasim/src/f1tenth
R=results/rma_main1205
RA=$PWD/$R
PY=/home/daehyeok/venv/f1tenth-gpu/bin/python
H=/home/daehyeok/projects/ad_h2h/src/f1tenth
T7=/home/daehyeok/projects/Autonomous-Driving-2026-codex-training/src/f1tenth/installation_1207
TSQ=/home/daehyeok/projects/ad_carnext/src/f1tenth/installation
CN=/home/daehyeok/projects/ad_carnext
eval "$(grep '^export F1_EVAL' $R/queue_r3.sh)"
eval "$(sed -n '/^checks22() {/,/^}/p' $R/queue_r22.sh)"
PACE40="lap_bonus=0 pace_reward=40 pace_slack=1.12 pace_floor=0.25 corner_time_cost=0.6 corner_v=4.0 lat_grip_share=1.0 speed_deficit_cost=0.6"
OV=configs/task/sim_override_1214_brake.yaml   # (12/13 23:10) back to 91s own training sim (csf 0.60-0.95, nominal 0.75): wider low-grip ranges made the car hairpins slower (111 vs 91)
B=/home/daehyeok/projects/ad_5090/handoff_5090/data/qspec14s   # qspec12 (Qualify1210 / 1211 wall-shift variants) + Qualify1213 x40 (12.8 % of the real family, like 91: Qualify1210 x10 of 82)
IDX=136
START=${START:-$RA/91/adapt/eval250M.pt}   # (debate r22/r23) from 91, not 132 (132 over-brakes C0/C1 on the car)
cmd=$(cd $H && $PY rma_continue_1205.py --name rma_main1205 --algo_idx $IDX --maps /home/daehyeok/projects/ad_rmasim/src/f1tenth/maps_none:$B/train_root --override $OV \
      --crash_start 900 --no_pull --set phase=adapt student_ckpt=$START teacher_ckpt=$START log_std_steer=-4.0 log_std_speed=-3.2 log_std_decay=0.1 \
      family_shares=hall=0.15,style=0.15,real=0.45,short=0.12,regular=0.08,open=0.05 $PACE40 slew_low_down=3.0 slew_low_v=2.5 loadx_brake=1.0 loadx_brake_min=0.4 loadx_acc=1.0 loadx_left_only=1 eval_every_steps=2.5e7 car_starts=/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/carstarts_q14_2103.npz car_start_p=0.05 car_start_tag=Q14F \
      --steps 1e8 --eval_every 50e6 --rotate 0 --map_max 0 --real $T7/maps_real/Practice1126b.npz $T7/maps_real/Practice1126b_rev.npz)
echo "$cmd" > $R/cmd_$IDX.sh
echo "run $IDX start $(date '+%m-%d %T') CAR-MATCHED SECTIONS (loadx left only U[0.4,0.8], acc 1.0) + LATE BRAKING (plan a_brake 5.5, sim 4.0-6.5 nominal 5.5, slew 9) (loadx_brake 0, loadx_acc 0.55: no sim rotation under braking, matches the car radii) from $START: 91's own settings (sim 1210_car_j0 csf 0.60-0.95, log_std -4.0/-3.2, real 0.45, pace 40) + Qualify1213 x40 + slew_low_down 3.0 < 2.5 m/s below 2.5 m/s (car preview_race*g, fault 4 at sharp low-speed brake commands), Qualify1213 x10 (qspec13), real 0.60" >> $R/runs.log
(cd $H && F1_TRACK_DIR=$T7/maps_gen F1_EVAL_ROOT=$B/eval_root F1_BASELINE_CACHE=$H/$R/r3cache/base_$IDX.pt bash -c "${cmd/python /$PY }") > $R/train_$IDX.log 2>&1 < /dev/null
echo "run $IDX end $(date '+%m-%d %T') exit $? | $(sed 's/\x1b\[[0-9;]*m//g' $R/train_$IDX.log | grep -E 'baseline|eval @' | cut -c1-260 | sed -E 's/ top [0-9.]+m\/s//g' | tr '\n' ' ')" >> $R/runs.log
# post: 5 laps standing start on Qualify1213 (nominal car / 12/13 low grip) + hairpin entries of the 12/13 car (low grip)
mkdir -p $RA/lapchk/q13
for ck in $RA/91/adapt/eval250M.pt $(ls $RA/$IDX/adapt/eval*M.pt 2>/dev/null | sort -V); do
  nm=$(basename $(dirname $(dirname $ck)))_$(basename $ck .pt)
  [ -f $RA/lapchk/q13g/${nm}_hp2045.txt ] && continue
  for ov in sim_eval_car1211b_brk sim_eval_car1213_brk; do
    (cd $H && SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.5 LOADX_ACC=1.0 LOADX_LEFT_ONLY=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 nice -n 15 $PY $RA/tools_1209/lap5_check.py $TSQ configs/task/$ov.yaml $ck --tracks Qualify1213_l1207 --n 16 > $RA/lapchk/q13g/${nm}_$ov.txt 2>&1) &
  done
  for run in 1941 2045; do
    (cd $H && SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.5 LOADX_ACC=1.0 LOADX_LEFT_ONLY=1 CLOSED_LOOP=1 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=3 nice -n 15 $PY $RA/tools_1213/openloop.py $run $ck $TSQ/maps_real/Qualify1213_l1207.npz configs/task/sim_eval_car1211b_brk.yaml > $RA/lapchk/q13g/${nm}_hp$run.txt 2>&1) &
  done
  wait
  echo "q13g $nm $(date '+%m-%d %T'): $(for ov in sim_eval_car1211b_brk sim_eval_car1213_brk; do echo -n "$ov $(grep -E 'forward' $RA/lapchk/q13g/${nm}_$ov.txt | tail -1 | cut -c1-110) | "; done) hairpins(12/13 entries, nominal sim): $(for run in 1941 2045; do echo -n "$run $(grep -E 'min speed|hit the wall' $RA/lapchk/q13g/${nm}_hp$run.txt | tr -s ' ' | tr '\n' ' ' | cut -c1-160) | "; done)" >> $R/runs.log
done
checks22 $IDX adapt 16
echo "post $IDX done $(date '+%m-%d %T')" >> $R/runs.log
echo "queue_r56 done $(date '+%m-%d %T')" >> $R/runs.log
