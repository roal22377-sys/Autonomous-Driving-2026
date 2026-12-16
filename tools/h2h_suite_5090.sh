#!/bin/bash
# (12/17 h2h-verify) H2H / race-mode validation suite of the REAL car node (tools/agent_sim_h2h_dev.py: agent_node.py in-process with ROS
# stubs, no ROS needed) on Final1216L_l1207 with the car physics (REAL_p50), many seeds in parallel (5090 job 5).
#
# usage: tools/h2h_suite_5090.sh [-j WORKERS] [-n CHUNKS] [-r RUNS] [-s SEED] [-o OUT] [-c "name=car.yaml:h2h.yaml ..."] [-x "scen ..."]
#   -j  parallel sim processes (each ~1.5-2 GB RAM, OMP_NUM_THREADS=2 CPU threads; CPU only)                       default 12
#   -n  chunks per scenario and config (chunk k = seed SEED+k, 8 runs; scenario cycles restart per chunk)          default 2 (16 runs)
#   -r  runs per chunk (keep a multiple of 8: placement / object cycles)                                            default 8
#   -s  seed base (the SAME seeds for every config -> paired comparison)                                            default 71
#   -o  output dir (logs, json, traces + SUMMARY.md)                                                                default /tmp/h2h_suite_<time>
#   -c  configs "name=node.yaml:h2h.yaml" (repo-relative)                                     default: 53, v17a, v17b (see below)
#   -x  only these scenarios (names below)                                                                          default all
# env:  SIM_TREE  src/f1tenth of a checkout of origin/claude/1215-h2h (>= 48bc1a80: utils/gpu_sim.py + utils/gpu_h2h.py + train_il_s2r.py)
#       SIM_CFG   REAL_p50.yaml (default: tools/sim_cfg/REAL_p50.yaml of this branch = handoff_5090/eval_1216/REAL_p50.yaml)
#       PY        python with torch, numpy, easydict, ruamel.yaml (the f1tenth-gpu venv)                            default python3
# The model (results/rma_main1205/675/adapt/eval50M.pt), maps/run_1216_1335 and the course npz come from THIS repo (run it from the
# claude/1217-h2h-verify checkout). Summary: tools/h2h_suite_sum.py OUT (also run at the end).
set -u
W=$(cd "$(dirname "$0")/.." && pwd)
J=12; NCH=2; RUNS=8; SEED=71; OUT=/tmp/h2h_suite_$(date +%m%d_%H%M); ONLY=""
C=src/f1tenth_ros/f1tenth_stack/config
CFGS="c53=$C/agent_preview_race675g_finL_vgm_h2h_fastrel.yaml:$C/h2h_final_L_trail.yaml v17a=$C/agent_preview_race675g_finL_vgm_h2h_fastrel_v17a.yaml:$C/h2h_final_L_trail_v17a.yaml v17b=$C/agent_preview_race675g_finL_vgm_h2h_fastrel_v17b.yaml:$C/h2h_final_L_trail_v17a.yaml"
while getopts "j:n:r:s:o:c:x:" o; do case $o in j) J=$OPTARG;; n) NCH=$OPTARG;; r) RUNS=$OPTARG;; s) SEED=$OPTARG;; o) OUT=$OPTARG;; c) CFGS=$OPTARG;; x) ONLY=$OPTARG;; *) exit 2;; esac; done
PY=${PY:-python3}
export SIM_TRACK=$W/src/f1tenth/installation/maps_real/Final1216L_l1207.npz SIM_PHYS=car CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=${OMP_NUM_THREADS:-2}
export SIM_CFG=${SIM_CFG:-$W/tools/sim_cfg/REAL_p50.yaml} SIM_TMP=$OUT/tmp
[ -n "${SIM_TREE:-}" ] && [ -f "$SIM_TREE/utils/gpu_h2h.py" ] || { echo "SIM_TREE must be src/f1tenth of an origin/claude/1215-h2h checkout (utils/gpu_h2h.py)"; exit 2; }
export SIM_TREE
mkdir -p "$OUT/tmp"
$PY -c "import torch, numpy, easydict, ruamel.yaml" || { echo "python deps missing (torch numpy easydict ruamel.yaml)"; exit 2; }

# scenario table: name|ENV|sim args (8 runs per chunk). racecrash = crash (wheels turn, scan frozen) -> HOLD -> carried -> put down -> restart
SCEN="
solo|x=1|--scenario solo --laps 3 --paired
dyn|x=1|--scenario dyn --laps 3 --paired
static|x=1|--scenario static --laps 3 --paired
hardbrake|x=1|--scenario hardbrake --laps 2
pullaway|x=1|--scenario strail
slowlead|x=1|--scenario slowlead --lead_v replay
blind|x=1|--scenario obst --obst_set blind
apex|x=1|--scenario obst --obst_set apex
p38|x=1|--scenario obst --obst_set p38
rc_default|RACE_SEARCH_SLOW=8|--scenario racecrash
rc_hand|RC_PLACE=hand RACE_SEARCH_SLOW=10|--scenario racecrash
rc_nearwall|RC_PLACE=near_wall RC_WALL=0.10:0.18 RACE_SEARCH_SLOW=10|--scenario racecrash
rc_spin|RC_PLACE=spin RC_DYAW=30,-30,45,-45,60,-60,90,180 RACE_SEARCH_SLOW=10|--scenario racecrash
rc_mix|RC_PLACE=crash,back,lookalike,near,near_behind,kidnap RC_KID_YAW=90 RACE_SEARCH_SLOW=10|--scenario racecrash
rc_far|RC_PLACE=anywhere,far,back RACE_SEARCH_SLOW=8|--scenario racecrash
offstart|x=1|--scenario offstart --laps 1
"
JOBS=$OUT/jobs.txt; : > "$JOBS"
for cv in $CFGS; do
  name=${cv%%=*}; rest=${cv#*=}; car=${rest%%:*}; h2h=${rest#*:}
  echo "$SCEN" | while IFS='|' read -r sc envs args; do
    [ -z "$sc" ] && continue
    if [ -n "$ONLY" ] && ! echo " $ONLY " | grep -q " $sc "; then continue; fi
    for k in $(seq 0 $((NCH - 1))); do
      echo "${name}__${sc}__k$k|$envs|$args --runs $RUNS --seed $((SEED + k)) --config $car --h2h_cfg $h2h" >> "$JOBS"
    done
  done
done
echo "[suite] $(wc -l < "$JOBS") jobs, $J parallel, out $OUT (sim tree $SIM_TREE, physics $SIM_CFG)"
cd "$W"
run1() {
  IFS='|' read -r tag envs args <<< "$1"
  [ -s "$OUT/$tag.done" ] && return 0
  env $envs timeout 5400 $PY tools/agent_sim_h2h_dev.py $args --out "$OUT" --tag "$tag" > "$OUT/$tag.log" 2>&1
  echo "rc $? $(date +%T)" > "$OUT/$tag.done"; echo "[suite] done $tag $(cat "$OUT/$tag.done")"
}
export -f run1; export OUT PY
tr '\n' '\0' < "$JOBS" | xargs -0 -P "$J" -I{} bash -c 'run1 "$@"' _ {}
$PY tools/h2h_suite_sum.py "$OUT" | tee "$OUT/SUMMARY.md"
