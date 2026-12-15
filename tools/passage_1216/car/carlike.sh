#!/bin/bash
# carlike.sh tag ckpt track(S|L) laps n seed args... : car-fit physics + process noise + lost scans; S = shortcut with the car tables
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1
T=/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz; [ $3 = S ] && T=/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215S_lspr.npz
MDL=car0 TRACK=$T nice -n 5 $PY evalhyb.py $2 --n $5 --laps $4 --threads 1 --seed $6 --phys car --dropp .17 ${@:7} --out $D/cl_$1.npz 2>&1 | grep -A20 -E "RESULT|Error|error" > cl_$1.txt
[ $3 = S ] && $MP sect.py cl_$1.npz >> cl_$1.txt; true
