#!/bin/bash
# the long route in the car-like simulation: policies that drove on the car (407, 156) vs the new ones (191, 185, 188)
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1; M1="--pn .05,.01,.03,.1,.2"
C407=/home/daehyeok/projects/ad_carnext/src/f1tenth/results/rma_main1205/407/adapt/eval19M.pt; C156=/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/156/adapt/eval24M.pt
(./car/carlike.sh K_407a $C407 L 5 32 21 $M1 --cdelay 4; ./car/carlike.sh K_407b $C407 L 5 32 22 $M1 --cdelay 5) &
(./car/carlike.sh K_156a $C156 L 5 32 21 $M1 --cdelay 4; ./car/carlike.sh K_156b $C156 L 5 32 22 $M1 --cdelay 5) &
(./car/carlike.sh K_185a $C185 L 5 32 21 $M1 --cdelay 4; ./car/carlike.sh K_185b $C185 L 5 32 22 $M1 --cdelay 5) &
wait
