#!/bin/bash
# simspread.sh tag ckpt args : long route, 8 cars x 6 laps -> spread
. /tmp/claude-1000/s/822700645467/scratchpad/shortcut/env.sh; cd $D; export OMP_NUM_THREADS=1
TRACK=/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz nice -n 5 $PY evalhyb.py $2 --n 12 --laps 6 --threads 1 --seed 7 ${@:3} --out $D/sp_$1.npz 2>&1 | grep RESULT | cut -c1-150
$MP - $1 <<'PYE'
import sys, numpy as np
sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car'); import spread as P
R=np.load(f'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/sp_{sys.argv[1]}.npz')['R'].astype(float); A=[]; 
import io
q=[]
for e in range(R.shape[1]):
    r=R[:,e]; m=r[:,11]<.5; a=P.laps(r[m,:2],r[m,3],r[m,10]) if m.sum()>700 else np.zeros((0,0,2))
    if len(a)>3: q.append(a[1:])
if q:
    sd=np.sqrt(np.nanmean([np.nanvar(a[:,:,0],0,ddof=1) for a in q],0)); sv=np.sqrt(np.nanmean([np.nanvar(a[:,:,1],0,ddof=1) for a in q],0)); m=np.nanmedian(np.concatenate(q)[:,:,1],0)
    cls=[('<2.5',m<2.5),('2.5-4',(m>=2.5)&(m<4)),('4-6',(m>=4)&(m<6)),('>6',m>=6)]
    print('  SIM',sys.argv[1],'cars',len(q),'lateral sd [cm]',' '.join('%s %.1f'%(a,np.sqrt(np.nanmean(sd[b]**2))*100) for a,b in cls),'| speed sd',' '.join('%s %.2f'%(a,np.sqrt(np.nanmean(sv[b]**2))) for a,b in cls))
PYE
