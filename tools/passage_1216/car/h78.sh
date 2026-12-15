#!/bin/bash
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
HN="--set bank=1 --set bias=.015 --set white=.012 --set yawn=.3 --set yawb=.3"; M1="--pn .05,.01,.03,.1,.2"
for t in h7 h8; do MDL=car $MP evalw.py wcar.json $t > ev_$t.txt 2>&1; done
run() { ./car/carlike.sh $1 $C188 S 5 32 $2 $M1 --tab $D/T_$3.npz --win 21.0:43.0 $HN --cdelay $4; }
run G_h7a 21 h7 4; run G_h7b 22 h7 5
while ps -eo args | grep -q "[.]/car/gates.sh"; do python3 -c "import time; time.sleep(3)"; done
(run G_h7c 23 h7 4) & (run G_h7d 24 h7 5) & (run G_h8a 21 h8 4) & (run G_h8b 22 h8 5) & (run G_h8c 23 h8 4) & (run G_h8d 24 h8 5) & wait
(run G_h4c 23 h4 4) & (run G_h4d 24 h4 5) & wait
