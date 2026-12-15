import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car')
from sysid import *
np.set_printoptions(precision=2,suppress=True,linewidth=200)
allq=[]
for rn,(Z,X,UQ,T,V,DH,IN) in DAT.items():
    n=len(T); g=np.isfinite(Z[:,0]); tt=np.arange(n); yaw=np.interp(tt,tt[g],np.unwrap(Z[g,2])); x=np.interp(tt,tt[g],Z[g,0]); y=np.interp(tt,tt[g],Z[g,1])
    r=savgol_filter(yaw,9,2,deriv=1,delta=.025); sp=np.hypot(savgol_filter(x,9,2,deriv=1,delta=.025),savgol_filter(y,9,2,deriv=1,delta=.025)); U=UQ[:,0]
    for i in range(30,n-5):
        if T[i]-T[i-25]>.7 or V[i]<1.: continue
        allq.append((U[i-20:i-2].mean(),U[i-20:i-2].std(),V[i],sp[i],r[i],V[i-14:i].mean()))
    if rn=='run_1215_2345':
        j=np.nonzero((np.abs(U)>.9)&(V<2.5)&(V>1.2))[0]; a=j[40]-12; print('t  x  v  pose-speed  yaw rate'); print(np.c_[(T[a:a+44]-T[a]),U[a:a+44],V[a:a+44],sp[a:a+44],r[a:a+44]])
Q=np.array(allq); print('constant command (sd < 0.1 over 0.45 s): command bin, speed bin -> radius v/r, yaw rate, CB1 steady radius')
import ss
for lo,hi in ((.93,1.01),(.75,.93),(.5,.75),(.25,.5),(.12,.25),(-.25,-.12),(-.5,-.25),(-.75,-.5),(-.93,-.75),(-1.01,-.93)):
    for v0,v1 in ((1.2,1.8),(1.8,2.4),(2.4,3.2),(3.2,4.5),(4.5,6.5)):
        m=(Q[:,0]>lo)&(Q[:,0]<=hi)&(Q[:,1]<.1)&(Q[:,2]>v0)&(Q[:,2]<v1)
        if m.sum()>8:
            k=np.median(Q[m,4]/Q[m,2]); x0,vv=np.median(Q[m,0]),np.median(Q[m,2]); cb=ss.ss(TH0,x0,vv,60)[-1,3]/vv; f1=ss.ss(ss.fit,x0,vv,60)[-1,3]/vv
            print('x %+.2f v %.1f n %3d curvature %.2f 1/m (R %.2f) | CB1 %.2f | fit %.2f'%(x0,vv,m.sum(),k,1/abs(k),cb,f1))
