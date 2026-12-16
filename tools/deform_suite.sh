#!/bin/bash
# (12/17) DEFORMED-TRACK ROBUSTNESS SUITE (5090 CPU job): race-day walls / cones moved a few cm .. tens of cm by other teams' crashes
# AFTER the morning remap. Only the simulator's world changes (tools/deform_track.py writes copies of the course npz with a changed
# occupancy); the node keeps its map (map_dir / race_map_dir / course of the config). The REAL node (agent_node.py in-process,
# tools/agent_sim_h2h_dev.py, no ROS) with the car physics.
#
# usage: tools/deform_suite.sh [-j WORKERS] [-k DEFORM_SEEDS] [-r RUNS] [-s SEED] [-o OUT] [-c "name=car.yaml:h2h.yaml ..."] [-x "scen ..."] [-n]
#   -j  parallel sim processes (each ~1.5-2 GB RAM, OMP_NUM_THREADS=2; CPU only)                                    default 12
#   -k  deformation seeds (each = other random wall segments / panel; base, pfobj and cones10 do not depend on it)   default 4
#   -r  runs per job (paired seeds: the same starts on every variant)                                                default 8
#   -s  simulator seed base                                                                                         default 71
#   -o  output dir (variants, logs, traces, SUMMARY.md)                                                             default /tmp/deform_suite_<time>
#   -c  configs "name=node.yaml:h2h.yaml" (repo-relative)                                                default: run 53 and run 65
#   -n  dry run: write the variants and the job list, run nothing
#   -x  scenarios: solo (H2H on, no opponent: every H2H reaction = false), dyn (moving opponent)                    default "solo dyn"
# env:  SIM_TREE  src/f1tenth of an origin/claude/1215-h2h checkout (utils/gpu_sim.py + utils/gpu_h2h.py + train_il_s2r.py)
#       SIM_CFG   physics yaml (default tools/sim_cfg/REAL_p50.yaml)      PY  python with torch numpy scipy pillow pyyaml easydict ruamel.yaml
# Variants (tools/deform_track.py): base (course as is), pfobj (+ the objects of the morning PF map inside the course mask = what
# the LiDAR sees today), wall05 / wall10 / wall20 (pfobj + 4 random wall stretches 0.5-1.5 m moved 5 / 10 / 20 cm in),
# cones10 (pfobj, hairpin + last-corner objects moved 10 cm toward the line), panel (pfobj + a 1.2 m panel turned 0 -> 10 cm in).
# Summary: tools/deform_sum.py OUT -> laps, contacts, crashes, H2H false reactions (phantom caps, confirmed tracks, non-GB time,
# STOP rows), the PF pose error against the simulator's truth and the longest launch delay (the start clearance gate: an unmapped
# return within 1.6 m ahead holds a standing start up to 15 s; local 12/17 04:40: cones10, start at s 43.4 -> 15.1 s).
set -u
W=$(cd "$(dirname "$0")/.." && pwd)
J=12; NK=4; RUNS=8; SEED=71; OUT=/tmp/deform_suite_$(date +%m%d_%H%M); ONLY="solo dyn"
C=src/f1tenth_ros/f1tenth_stack/config
CFGS="c53=$C/agent_preview_race675g_finL_vgm_h2h_fastrel.yaml:$C/h2h_final_L_trail.yaml c65=$C/agent_preview_race675g_finL_vgm_h2h_fastrel_sg.yaml:$C/h2h_final_L_trail.yaml"
DRY=0
while getopts "j:k:r:s:o:c:x:n" o; do case $o in j) J=$OPTARG;; k) NK=$OPTARG;; r) RUNS=$OPTARG;; s) SEED=$OPTARG;; o) OUT=$OPTARG;; c) CFGS=$OPTARG;; x) ONLY=$OPTARG;; n) DRY=1;; *) exit 2;; esac; done
PY=${PY:-python3}
TRACK0=$W/src/f1tenth/installation/maps_real/Final1216L_l1207.npz
export SIM_PHYS=car CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=${OMP_NUM_THREADS:-2}
export SIM_CFG=${SIM_CFG:-$W/tools/sim_cfg/REAL_p50.yaml} SIM_TMP=$OUT/tmp
[ -n "${SIM_TREE:-}" ] && [ -f "$SIM_TREE/utils/gpu_h2h.py" ] || { echo "SIM_TREE must be src/f1tenth of an origin/claude/1215-h2h checkout (utils/gpu_h2h.py)"; exit 2; }
export SIM_TREE
mkdir -p "$OUT/tmp" "$OUT/tracks"
$PY -c "import torch, numpy, scipy, PIL, yaml, easydict, ruamel.yaml" || { echo "python deps missing (torch numpy scipy pillow pyyaml easydict ruamel.yaml)"; exit 2; }
cd "$W"

# 1. variants (seed k: other wall stretches / panel)
for k in $(seq 1 "$NK"); do
  $PY tools/deform_track.py --track "$TRACK0" --pf-map maps/run_1216_1335 --out "$OUT/tracks/k$k" --seed "$k" > "$OUT/tracks/k$k.txt" 2>&1 \
    || { echo "deform_track.py failed (seed $k): $OUT/tracks/k$k.txt"; exit 1; }
done

# 2. jobs: config x variant x scenario (base / pfobj / cones10 once, the random ones per deformation seed)
JOBS=$OUT/jobs.txt; : > "$JOBS"
for cv in $CFGS; do
  name=${cv%%=*}; rest=${cv#*=}; car=${rest%%:*}; h2h=${rest#*:}
  for sc in $ONLY; do
    for v in base pfobj cones10; do
      echo "${name}__${v}__${sc}|$OUT/tracks/k1/Final1216L_l1207_$v.npz|--scenario $sc --laps 3 --paired --runs $RUNS --seed $SEED --config $car --h2h_cfg $h2h" >> "$JOBS"
    done
    for k in $(seq 1 "$NK"); do
      for v in wall05 wall10 wall20 panel; do
        echo "${name}__${v}k${k}__${sc}|$OUT/tracks/k$k/Final1216L_l1207_$v.npz|--scenario $sc --laps 3 --paired --runs $RUNS --seed $SEED --config $car --h2h_cfg $h2h" >> "$JOBS"
      done
    done
  done
done
echo "[deform] $(wc -l < "$JOBS") jobs, $J parallel, out $OUT (sim tree $SIM_TREE, physics $SIM_CFG)"
[ "$DRY" = 1 ] && { cat "$JOBS"; exit 0; }
run1() {
  IFS='|' read -r tag trk args <<< "$1"
  [ -s "$OUT/$tag.done" ] && return 0
  SIM_TRACK=$trk timeout 5400 $PY tools/agent_sim_h2h_dev.py $args --h2h_csv --out "$OUT" --tag "$tag" > "$OUT/$tag.log" 2>&1
  echo "rc $? $(date +%T)" > "$OUT/$tag.done"; echo "[deform] done $tag $(cat "$OUT/$tag.done")"
}
export -f run1; export OUT PY
tr '\n' '\0' < "$JOBS" | xargs -0 -P "$J" -I{} bash -c 'run1 "$@"' _ {}
{ echo "# deformed-track suite $(date '+%m/%d %H:%M'), $(git -C "$W" rev-parse --short HEAD)"; cat "$OUT"/tracks/k*.txt | grep -v '^   object'; echo;
  $PY tools/deform_sum.py "$OUT" ""; } | tee "$OUT/SUMMARY.md"
