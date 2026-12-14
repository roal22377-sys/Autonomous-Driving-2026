#!/bin/bash
# 12/05: MLTS with per-side curvature from the 12/04 car (servo link changed): left 1.16 = R 0.86 m (13 car runs, full lock:
#   left median 0.82 m, right 0.91 m), right 1.05 = R 0.95 m;
#   accel / brake of the 12/04 car (4.3 / 4.5). 12/04 version: left 1.05, right 1.30, brake 3.0.
#   gen_asym.sh LIST SET DELTA     clearance = family base + DELTA; tracks without a line are retried at -0.05 / -0.10 /
#   env A_LAT (default 6.0; 12/07: 7.0 = 12/04 car lateral p90 at 2.5-3.5 m/s), WORKERS (default 10)
#   -0.15 (>= 0.25 m); still none -> no file in the set, listed in fail_SET.txt (12/05: never the old line)
set -u
LIST=$(realpath $1); SET=$2; DELTA=$3
cd ~/projects/raceline_ext/wt1201
S=~/projects/Autonomous-Driving-2026-codex-training/src/f1tenth/installation_1201
G=~/projects/raceline_ext/gen1203
O=$G/sets/$SET; L=$G/logs_$SET; mkdir -p $L
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
run() {  # dir clearance files...   (resume: files that already have an MLTS line in the set are skipped)
  local d=$1 c=$2; shift 2; mkdir -p $O/$d; local name=${d//\//_}_$c   # local: the caller's cl stays the family base
  set -- $(~/venv/mlts/bin/python -c "
import numpy as np,os,sys
for f in sys.argv[1:]:
    o='$O/$d/'+os.path.basename(f)
    try: ok=str(np.load(o,allow_pickle=True)['raceline_source'])=='mlts_1203'
    except Exception: ok=False
    if not ok: print(f)" "$@")
  [ $# -eq 0 ] && { echo "== $d clearance $c: all done before"; return; }
  [ -f $L/$name.log ] && mv $L/$name.log $L/$name.log.$(date +%H%M%S)
  echo "== $d clearance $c n $# $(date +%T)"
  ~/venv/mlts/bin/python tools/mlts_raceline.py "$@" --out $O/$d --clearance $c --kmax_left 1.16 --kmax_right 1.05 --check_left 1.22 --check_right 1.10 --a_lat ${A_LAT:-6.0} --a_acc 4.3 --a_brake 4.5 --workers ${WORKERS:-10} > $L/$name.log 2>&1
  cp $O/$d/report.json $L/$name.report.json; rm -f $O/$d/report.json; tail -1 $L/$name.log
}
for d in $(xargs -n1 dirname < $LIST | sort -u); do
  case $d in
    maps_style_1203/qual/*) base=0.40;;
    maps_real/Qualify1202_variants|maps_real) base=0.35;;
    *) base=0.45;;
  esac
  cl=$(python3 -c "print(round($base+$DELTA,2))")
  run $d $cl $(grep "^$d/[^/]*$" $LIST | sed "s|^|$S/|")
  missing() { ~/venv/mlts/bin/python -c "
import numpy as np,os
for r in open('$LIST'):
    r=r.strip()
    if not r.startswith('$d/') or '/' in r[len('$d/'):]: continue
    f='$O/'+r
    if not os.path.exists(f) or str(np.load(f,allow_pickle=True).get('raceline_source',''))!='mlts_1203': print('$S/'+r)"; }
  # 12/05: no old line as a fallback (its radius is tighter than the car's): retry at -0.05 / -0.10 / -0.15 clearance
  # (not below 0.25 m), then delete the copy of the stored line and list the track in $G/fail_$SET.txt
  for dd in 0.05 0.10 0.15; do
    miss=$(missing); [ -z "$miss" ] && break
    c2=$(python3 -c "print(round($cl-$dd,2))")
    python3 -c "import sys; sys.exit(0 if $c2 >= 0.249 else 1)" || break
    run $d $c2 $miss
  done
  for f in $(missing); do r=${f#$S/}; rm -f $O/$r; echo $r >> $G/fail_$SET.txt; echo "  FAILED (removed) $r"; done
done
echo "== done $(date +%T)"
