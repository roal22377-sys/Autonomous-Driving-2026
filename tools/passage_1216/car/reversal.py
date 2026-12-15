'''steering reversals on the car: measured yaw rate vs the CB1 model and the car fit (same commands, same start state)'''
import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car')
from sysid2 import *
CF=np.array(json.load(open(D+'/car/carfit.json'))['1.05']); S=segs(H=22,step=1); out=[]
for q in S:
    U=q[4][:,0]; a=U[10:16].mean(); b=U[20:30].mean()              # command before / after (index 16 = the start scan)
    z=np.nonzero(np.sign(U[14:20])!=np.sign(U[13:19]))[0]
    if abs(a)>.4 and abs(b)>.5 and a*b<0 and 2<q[1]<4.5 and U[16]*a>0 and U[17]*a<=0: out.append((q,np.sign(b)))
print('reversals',len(out)); Q=[o[0] for o in out]; sg=np.array([o[1] for o in out])
el,ey,g,X0=sim(Q,TH0,H=22,ret=True); _,_,_,X1=sim(Q,CF,H=22,ret=True)
P=np.array([q[8][:,2] for q in Q]); r=np.gradient(P,.025,axis=1)
r0=np.array([x[:,3] for x in X0]); r1=np.array([x[:,3] for x in X1])
np.set_printoptions(precision=2,suppress=True,linewidth=200)
print('time after the command crosses zero [ms]:',np.arange(0,23,2)*25)
for nm,y in (('measured',r),('CB1',r0),('car fit',r1)): print('  yaw rate %-9s'%nm,np.median(y*sg[:,None],0)[::2])
for nm,y in (('CB1',r0),('car fit',r1)): print('  rms yaw-rate error',nm,np.sqrt(np.mean((y-r)**2,0))[::2])
for nm,x,e in (('CB1',X0,el),('car fit',X1,sim(Q,CF,H=22)[0])): print('  lateral position error [cm] (+ = the car ends up further towards the NEW turn than the model)',nm,np.median(e*sg[:,None],0)[::2]*100)
