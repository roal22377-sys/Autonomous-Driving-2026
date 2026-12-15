#!/bin/bash
# rn.sh TAG CONFIG SEED RUNS LAPS : real node + simulator on the shortcut track (env START_S / SIMSET / SIM_TRACK pass through)
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd /home/daehyeok/projects/ad_carnext; mkdir -p $D/rn
export SIM_TRACK=${SIM_TRACK:-/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215S_lspr.npz} CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 NODE_FILE=${NODE_FILE:-/home/daehyeok/projects/ad_carnext/src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py}
nice -n 2 timeout 3600 $PY $D/car/agent_sim_ptk.py --scenario solo --runs $4 --laps $5 --seed $3 --config $2 --out $D/rn --tag $1 > $D/rn/$1.log 2>&1
$PY - $1 <<'PYE'
import sys, json, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D); import geom as G
t=sys.argv[1]; d=json.load(open(f'{D}/rn/{t}_solo.json')); z=np.load(f'{D}/rn/{t}_solo.npz')
lt=[x for q in d for x in q.get('lap_times',[])]
cr=[(q['run'],q.get('wall_crash_s'),q.get('wall_crash_v'),q.get('laps')) for q in d if q.get('crash')]
print(f'RN {t}: runs {len(d)} crashes {len(cr)} {cr} err {sum("error" in q for q in d)} laps {len(lt)} flying median {np.median(lt) if lt else float("nan"):.3f} max {np.max(lt) if lt else float("nan"):.3f} loc_valid {np.mean([q.get("loc_valid",np.nan) for q in d]):.3f}')
PYE
