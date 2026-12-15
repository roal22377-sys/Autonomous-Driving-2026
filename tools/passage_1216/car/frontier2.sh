#!/bin/bash
# time / risk in the car-like simulation, 188 outside; 4 seeds x 32 cars x 5 laps per case (physics fit +- noise m1; half with 4, half with 5 steps of delay)
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
HN="--set bank=1 --set bias=.015 --set white=.012 --set yawn=.3 --set yawb=.3"; M1="--pn .05,.01,.03,.1,.2"
run() { ./car/carlike.sh $1 $C188 S 5 32 $2 $M1 --tab $D/T_$3.npz --win 21.0:43.0 $HN --cdelay $4 ${@:5}; }
lng() { ./car/carlike.sh $1 $C188 L 5 32 $2 $M1 --cdelay $3; }
(run G_h1a 21 h1 4; run G_h1b 22 h1 5; lng G_La 21 4) & (run G_h1c 23 h1 4; run G_h1d 24 h1 5; lng G_Lb 22 5) & (run G_h4a 21 h4 4; run G_h4b 22 h4 5; lng G_Lc 23 4) & (run G_h1v 21 h1 4 --set vs=.9; run G_h1w 22 h1 5 --set vs=.9; lng G_Ld 24 5) & (run G_h2a 21 h2 4; run G_h2b 22 h2 5) &
wait
