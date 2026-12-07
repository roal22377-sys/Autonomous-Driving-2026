#!/bin/bash
# 12/07 race lines: as 12/05 (b_chain) but cornering grip a_lat 7.0 (12/04 car logs: lateral p90 6.9 at 2.5-3.5 m/s).
# All tracks MLTS (no old line, no expert gate: user decision 12/05); resume-safe.
cd ~/projects/raceline_ext/gen1203
rm -f fail_c_mlts.txt
A_LAT=7.0 WORKERS=8 ./gen_asym.sh all_rels.txt c_mlts 0 > gen_c.log 2>&1
echo "gen done $(date +%T) failed $(cat fail_c_mlts.txt 2>/dev/null | wc -l)"
echo "== chain done $(date +%T)"
