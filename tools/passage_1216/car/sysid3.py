import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car')
from sysid2 import *
A=segs(step=5); A=[q for q in A if q[1]<6.2]; print('all runs, v < 6.2:',len(A)); rep(A,TH0,'CB1 ')
out={}
for mu in (.75,.9,1.05,1.3):
    th0=TH0.copy(); th0[9]=mu; th0[11]=2.5; th0[0]=4.4; th0[7]=4.; c,th=fit(A,[0,2,3,4,5,6,7,8,10,11],th0=th0); out[mu]=list(th); print('mu %.2f cost %.3f'%(mu,c),dict(zip(NM,np.round(th,3)))); rep(A,th,'    ')
    for nm,f in (('lock',lambda q:abs(q[4][10:14,0]).mean()>.8),('mid',lambda q:.25<abs(q[4][10:14,0]).mean()<=.8),('slow v<2.8',lambda q:q[1]<2.8)): rep([q for q in A if f(q)],th,'      '+nm)
json.dump(out,open(D+'/car/carfit.json','w'))
