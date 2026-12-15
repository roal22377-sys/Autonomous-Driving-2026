#!/bin/bash
# optrun.sh name args... : optimize + tables (default weights)
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
nice -n 5 $MP opt.py $1.npz ${@:2} limit=250 > $1.log 2>&1; nice -n 5 $MP tables.py $1.npz t_$1.npz > t_$1.log 2>&1; echo "$1 $(grep '^final' $1.log) | $(grep -c Solve_Succ t_$1.log)"
