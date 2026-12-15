# (5090) = segs_sim.py with the course from $COURSE (default Qualify1213_l1207)
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from corner import corners, plan_time
z=np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'carset', 'maps_real', os.environ.get('COURSE', 'Qualify1213_l1207') + '.npz'),allow_pickle=True)
P=z['raceline'].astype(float); vp=z['raceline_v'].astype(float); n=len(P)
ds=np.linalg.norm(np.diff(np.r_[P,P[:1]],axis=0),axis=1); Ls=np.r_[0,np.cumsum(ds)]; L=Ls[-1]
C=corners(vp,Ls); segs=[]
for k,(s0,s1,vm) in enumerate(C):
    segs.append((f'C{k}',s0,s1)); segs.append((f'S{k}',s1,C[(k+1)%len(C)][0]+(L if k+1==len(C) else 0)))
for f in sys.argv[1:]:
    D=np.load(f); tr=D['tr']; dt=D['dt']; R={}
    for e in range(tr.shape[1]):
        x,y,v,el,dn=tr[:,e,:5].T; m=dn<0.5; x,y,v,el=x[m],y[m],v[m],el[m]
        idx=[int(np.argmin((P[:,0]-x[0])**2+(P[:,1]-y[0])**2))]
        for a,b in zip(x[1:],y[1:]):
            w=(idx[-1]+np.arange(-10,60))%n; idx.append(int(w[np.argmin((P[w,0]-a)**2+(P[w,1]-b)**2)]))
        sc=np.unwrap(Ls[np.array(idx)]/L*2*np.pi)*L/(2*np.pi); t=np.arange(len(x))*dt
        for lap in range(int(np.ceil(sc[0]/L))+1, int(sc[-1]//L)):
            for nm,s0,s1 in segs:
                A0,A1=lap*L+s0,lap*L+s1
                if A1>sc[-1]: continue
                ta,tb=np.interp(A0,sc,t),np.interp(A1,sc,t); mm=(t>=ta)&(t<=tb)
                if mm.sum()<2: continue
                R.setdefault(nm,[]).append((tb-ta,plan_time(vp,Ls,s0,s1),np.interp(ta,t,v),v[mm].min(),np.interp(tb,t,v),np.sum(mm&(v<float(os.environ.get('VTH','2.0'))))*dt,v[mm].max()))
    print('==',f); tot=[0,0]
    for nm,s0,s1 in segs:
        q=np.median(np.array(R[nm]),0); tot[0]+=q[0]; tot[1]+=q[1]
        print(f'  {nm:3s} sim {q[0]:.2f} plan {q[1]:.2f} (+{q[0]-q[1]:.2f}) | v in {q[2]:.2f} min {q[3]:.2f} out {q[4]:.2f} | <2 m/s {q[5]:.2f} s | max {q[6]:.2f}')
    print(f'  lap: sim {tot[0]:.2f} plan {tot[1]:.2f}')
