#!/bin/bash
# real-node gates with the installed node (repo file) on the corrected CB1 physics + stress cases
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export PC_DEBUG=1; C=/home/daehyeok/projects/ad_carnext/src/f1tenth_ros/f1tenth_stack/config/agent_preview_race188g_finS_ptk.yaml
sed "s#src/f1tenth/installation/passage/Final1215S_v1.npz#$D/port/pass_car0_h1.npz#" $C > car/cfg_188_car0.yaml
sed "s#src/f1tenth/installation/passage/Final1215S_v1.npz#$D/port/pass_car0_h4.npz#" $C > car/cfg_188_car0h4.yaml
MDL=car0 $MP bundle.py h4 port/pass_car0_h4.npz > /dev/null
while ps -eo args | grep -q "[.]/car/rn.sh fin_s101"; do python3 -c "import time; time.sleep(2)"; done
PH="P_I=0.18396,P_C_Sr=6.333,P_sv_max=3.618,P_sv_min=-3.618,mu=1.05,C_Sf=3.314,steer_left_max=.44,steer_right_max=.447,scale_l=1.089,scale_r=.992,steer_delay=4"
(./car/rn.sh fin_s102 $C 102 8 3 > rn/fin_s102.txt 2>&1; PFNOISE=7 DROP=0.17 SKEW=0.0187 ./car/rn.sh fin_noise $C 104 8 3 > rn/fin_noise.txt 2>&1; SIMSET=steer_delay=5,steer_left_max=.47,steer_right_max=.47,C_Sf=3.77,mu=.81,speed_gain=4.2 ./car/rn.sh fin_d5 $C 107 4 3 > rn/fin_d5.txt 2>&1) &
(START_S=18:34.9 ./car/rn.sh fin_st $C 103 16 1 > rn/fin_st.txt 2>&1; SIMSET=$PH PFNOISE=7 DROP=0.17 ./car/rn.sh fin_carh1 car/cfg_188_car0.yaml 105 8 3 > rn/fin_carh1.txt 2>&1; SIMSET=steer_delay=7,steer_left_max=.45,steer_right_max=.45,C_Sf=3.35,speed_gain=3.6 ./car/rn.sh fin_d7 $C 106 4 3 > rn/fin_d7.txt 2>&1) &
wait
