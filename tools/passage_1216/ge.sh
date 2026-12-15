#!/bin/bash
# ge.sh tag tab ckpt(191|416) win n laps seed extra...
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D
ck=$C191; [ $3 = 416 ] && ck=$C416
[ -f "$3" ] && ck=$3
T="--tab $D/$2"; case $2 in P:*) T="--passage $D/${2#P:}";; esac
nice -n 5 $PY evalhyb.py $ck $T --win $4 --n $5 --laps $6 --seed $7 ${@:8} --out $D/ge_$1.npz 2>&1 | grep -A40 -E "RESULT|Error|error" > ge_$1.txt; $MP sect.py ge_$1.npz >> ge_$1.txt
