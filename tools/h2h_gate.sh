#!/bin/bash
# (12/17) H2H ghost + onset gate by log replay only (no sim), ~40 s: h2h_gate.sh TAG H2H_YAML NODE_YAML [sec.key=val ...]
# 7 solo logs must give 0 cap rows; on 5 logs with real objects the cap onset is compared with v18q (reference rows q_*.csv, made once).
# env H2H_LOGS (default ad_cn_merge/logs), H2H_GATE_OUT (default ~/claude_scratch_1217/h2h_gate), JOBS (3), PY
W=$(cd "$(dirname "$0")/.." && pwd); C=$W/src/f1tenth_ros/f1tenth_stack/config
export W L=${H2H_LOGS:-/home/daehyeok/projects/ad_cn_merge/logs} O=${H2H_GATE_OUT:-$HOME/claude_scratch_1217/h2h_gate} PY=${PY:-$HOME/venv/f1tenth-gpu/bin/python} OMP_NUM_THREADS=1
tag=$1 Y=$(realpath "$2") N=$(realpath "$3"); shift 3; mkdir -p "$O"
run() {  # TAG YAML NODE KV LOGS
  export T=$1 Y_=$2 N_=$3 KV=$4; shift 4
  echo "$@" | tr ' ' '\n' | xargs -P "${JOBS:-3}" -I{} bash -c 'PH_ROWS=$O/${T}_{}.csv nice $PY $W/tools/h2h_v18_replay.py $L/run_1217_{}_extracted $Y_ $N_ $KV > $O/${T}_{}.out 2>&1'
}
REAL="0537 0458 0403 0024 0720"
for q in $REAL; do [ -s "$O/q_$q.csv" ] || M="$M $q"; done
[ -n "$M" ] && run q "$C/h2h_final_L_trail_v18q.yaml" "$C/agent_preview_race675g_finL_vgm_h2h_fastrel_b74_767.yaml" "" $M
run "$tag" "$Y" "$N" "$*" 0610 0615 0716 0534 0454 0130 0849 $REAL 0811 0853
bad=0
for q in 0610 0615 0716 0534 0454 0130 0849; do n=$(grep -o 'cap rows [0-9]*' "$O/${tag}_$q.out" | grep -o '[0-9]*$'); echo -n "$q ${n:-ERR} | "; [ "$n" = 0 ] || bad=1; done
[ $bad = 0 ] && echo "GHOST GATE PASS" || echo "GHOST GATE FAIL"
for q in $REAL 0811 0853; do echo -n "$q $(grep -o 'cap rows [0-9]*' "$O/${tag}_$q.out" || echo ERR) | "; done; echo
cd "$O" && $PY "$W/tools/h2h_gate_onset.py" "$tag"
