#!/bin/bash
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export PC_DEBUG=1
PH="P_I=0.18396,P_C_Sr=6.333,P_sv_max=3.618,P_sv_min=-3.618,mu=1.05,C_Sf=3.314,steer_left_max=.44,steer_right_max=.447,scale_l=1.089,scale_r=.992,steer_delay=4"
SIMSET=$PH PFNOISE=7 DROP=0.17 ./car/rn.sh fin_carh1 $D/car/cfg_188_car0.yaml 105 8 3 > rn/fin_carh1.txt 2>&1
SIMSET=$PH PFNOISE=7 DROP=0.17 ./car/rn.sh fin_carh4 $D/car/cfg_188_car0h4.yaml 108 8 3 > rn/fin_carh4.txt 2>&1
