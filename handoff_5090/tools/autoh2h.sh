#!/bin/bash
# (5090 12/15 22:35) H2H gate probes on every new checkpoint of the H2H runs listed in results/rma_final/h2h_runs.txt (lines: RUN COURSE OT_SECTORS).
# Probes (32 runs, planner + hard clamp, CB0 eval yaml, training command chain via h2h_probe_final.py, code = h2h_code tree):
#   T = trailing: one moving opponent 0.6-0.9 x plan, 3-10 m ahead   (gate: contact <= 1, wall <= 4)
#   S = static obstacle 0.3 m off the line                            (gate: contact 0-1)
# -> results/rma_final/h2h_probes.log (one line per checkpoint). Stop: touch results/rma_final/h2h.stop (keeper.stop does NOT stop it), or stop_at.txt.
# start: setsid nohup bash handoff_5090/tools/autoh2h.sh > /dev/null 2>&1 < /dev/null &
W=$(cd "$(dirname "$0")/../.." && pwd); R=$W/src/f1tenth/results/rma_final; CODE=$W/../h2h_code/src/f1tenth; PY=/home/kh/venv/f1-5090/bin/python
OUT=$R/h2h_probes.log; touch $OUT $R/h2h_runs.txt
SAFE="safe_gap=${SAFE_GAP:-1.8},safe_a_ego=${SAFE_A:-2.5},safe_a_opp=5.4,safe_t_react=${SAFE_T:-0.4},free_margin=0.15,ot_width=0.68"   # (23:50) car proposal; was 1.2 / 4.0 / 0.25
probe() {   # CKPT COURSE EXTRA [--scale lo hi]; env PSCEN = H2H_SCEN through tools/h2h_scen.py   (17:58, NEWS 17:55: runs >= 636 = REAL physics -> REAL_p50 + track v2 + car TRAIL expert below 2 m/s)
  local ov=$R/cb0.yaml trk=$W/handoff_5090/data/carset/maps_real/$2.npz xe= ex=$3; local rn=$(basename $(dirname $(dirname $1)))
  if [ "${rn%%[!0-9]*}" -ge 636 ] 2>/dev/null; then ov=$W/handoff_5090/eval_1216/REAL_p50.yaml; trk=$W/handoff_5090/eval_1216/tset16/maps_real/$2.npz
    xe="PROC_NOISE=0.025,0.005,0.015,0.1,0.2 CORNER_DRAG=0.5"; ex="$3,trail_expert_below=2.0"; fi
  local tsx=$(awk -v r=$rn '$1==r {t=$2} END {print t}' $R/eval_tset.txt 2>/dev/null); [ -n "$tsx" ] && [ -f $tsx/maps_real/$2.npz ] && trk=$tsx/maps_real/$2.npz   # (19:32) new-line runs: their own line
  local pw=; [ -n "$PSCEN" ] && pw=$W/handoff_5090/tools/h2h_scen.py && xe="$xe H2H_SCEN=$PSCEN"
  (cd $CODE && env $xe PYTHONDONTWRITEBYTECODE=1 SLEW_LOW_DOWN=3.0 LOADX_BRAKE=0.2 LOADX_ACC=1.0 LOADX_LEFT_ONLY=0 CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 timeout 900 $PY $pw $W/handoff_5090/tools/h2h_probe_final.py \
     $1 --track $trk --override $ov --n 32 --planner 1 --hard_cap 1 --extra "$ex" ${4:+$4 $5 $6} 2>&1 < /dev/null) \
   | grep -m1 "contact with the opponent" | sed -E 's/contact with the opponent/contact/; s/ \(runs with[^)]*\)//; s/closest free distance median/closest/; s/planner 1: //; s/^ +//'
}
stop_at() { [ -s $R/stop_at.txt ] && head -1 $R/stop_at.txt || echo "12-17 15:00"; }
while [ ! -f $R/h2h.stop ] && [ "$(date '+%m-%d %H:%M')" \< "$(stop_at)" ]; do
  while read run course sect; do
    [ -z "$run" ] && continue; case $run in \#*) continue;; esac
    for ck in $(ls $R/$run/adapt/eval*M.pt 2>/dev/null); do
      tag=${run}_$(basename $ck .pt); grep -q "^$tag " $OUT && continue
      [ $(( $(date +%s) - $(stat -c %Y $ck) )) -lt 60 ] && continue
      t=$(probe $ck $course "ot_sectors=$sect,static_prob=0.0,respawn=false,$SAFE")
      s=$(probe $ck $course "ot_sectors=$sect,static_prob=1.0,static_offset=0.3,ot_static_anywhere=true,respawn=false,$SAFE")
      l=$(probe $ck $course "ot_sectors=$sect,static_prob=0.0,respawn=false,$SAFE" --scale 0.4 0.6)
      rr=; [ "${run%%[!0-9]*}" -ge 636 ] 2>/dev/null && rr=$(PSCEN=a3=1.0 probe $ck $course "prob=0.0,ot_sectors=$sect,respawn=false,$SAFE")   # (18:40, NEWS 18:25) RESTART probe
      echo "$tag $(date '+%m-%d %T') $course | T: $t | S: $s | SLOW(0.4-0.6): $l${rr:+ | RESTART (standstill behind an obstacle removed after 1-3 s, heading +-0.6 rad, offset +-0.45 m): $rr}" >> $OUT
    done
  done < $R/h2h_runs.txt
  sleep 60
done
