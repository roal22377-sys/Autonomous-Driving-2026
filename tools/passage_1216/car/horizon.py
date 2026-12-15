'''prediction error vs horizon on car logs (observer state -> model with the known commands -> aligned pose h steps later), split by steering use'''
import sys
from realloc import *
import io, contextlib
HS=(1,2,4,6,9,12)
def horizon(run,skew=0.):
    P,C,S,R,ang,od,ts=load(run); loc=SL.ScanLoc('/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz')
    k=PT.PassageTracker(D+'/port/pass_v1.npz'); t0=None; last=None; Z=[];X=[];UQ=[];T=[];V=[];DH=[];IN=[]
    for t in ts:
        x,y,yaw,ok=P[t]; v=float(np.interp(t,od[:,0],od[:,1])); pf=(x-.04*math.cos(yaw),y-.04*math.sin(yaw),yaw); n=1 if t0 is None else int(round((t-t0)/.025))
        if k.x is None or n>12 or n<0:
            k.clear(); pr=pf; r_=0.
            if not ok: t0=None; continue
            n=1
        else:
            for _ in range(n-1):
                k.update(None,v); k.push(*last); Z.append((np.nan,)*3); X.append(k.x); UQ.append(list(k.uq[:1])+[k.vq[0]]); T.append(t); V.append(v); DH.append(k.dhat); IN.append(np.nan)
            xp=k.M.step(k.x,k._uat(k.dhat),k.vq[1]); pr=(xp[0],xp[1],xp[4]); r_=xp[5]
        XX,YY=loc.points(R[S[t]],ang,v,r_,skew); z,inf=loc.align(XX,YY,pr); use=inf['ok']
        if not use and ok and math.hypot(pf[0]-pr[0],pf[1]-pr[1])>.5: k.x=None; t0=None; continue
        k.update(z if use else None,v); last=(C[t][0]/.5,C[t][1]); k.push(*last); t0=t
        Z.append(z if use else (np.nan,)*3); X.append(k.x); UQ.append([k.uq[0],k.vq[0]]); T.append(t); V.append(v); DH.append(k.dhat); IN.append((z[2]-pr[2]+np.pi)%(2*np.pi)-np.pi if use else np.nan)
    return np.array(Z,float),X,np.array(UQ),np.array(T),np.array(V),np.array(DH),np.array(IN)
w=lambda a:(a+np.pi)%(2*np.pi)-np.pi
def stat(Z,X,UQ,T,V,DH,IN,v0=1.6,v1=6.):
    n=len(X); H=max(HS); E={h:[] for h in HS}
    for i in range(16,n-H-1):
        if not (v0<V[i]<v1) or T[i+H]-T[i-8]>.6: continue
        xx=X[i]; d=DH[i]; um=UQ[i-5,0]
        for j in range(H):
            a=i-(d-1-j); lo=int(np.floor(a)); f=a-lo               # wheel target sent at (fractional) index a acts at step i + j
            u=UQ[lo,0]*(1-f)+UQ[min(lo+1,n-1),0]*f
            xx=k.M.step(xx,u,UQ[max(i+j-1,0),1] if j>0 else UQ[i-1,1])
            if j+1 in E and np.isfinite(Z[i+j+1,0]):
                z=Z[i+j+1]; c,s=math.cos(xx[4]),math.sin(xx[4]); E[j+1].append((-s*(z[0]-xx[0])+c*(z[1]-xx[1]),math.degrees(w(z[2]-xx[4])),abs(um)))
    return {h:np.array(q) for h,q in E.items()}
def show(nm,E):
    rs=lambda a:1.4826*np.median(np.abs(a-np.median(a))); out=[]
    for h,q in E.items():
        for lab,m in (('str',q[:,2]<.08),('mid',(q[:,2]>=.08)&(q[:,2]<.3)),('lock',q[:,2]>=.3)):
            out.append((h,lab,rs(q[m,0])*100,np.percentile(np.abs(q[m,0]),95)*100,rs(q[m,1]),np.percentile(np.abs(q[m,1]),95),np.median(q[m,1]),m.sum()))
    print(nm)
    for lab in ('str','mid','lock'): print('  %-5s'%lab,' '.join('h%d lat %.1f/%.1f yaw %.2f/%.2f (%+.2f) |'%(o[0],*o[2:7]) for o in out if o[1]==lab),'n',[o[7] for o in out if o[1]==lab][0])
if __name__=='__main__':
    A=None; ac=[]
    for run in sys.argv[1:]:
        r=horizon(run); E=stat(*r); A=E if A is None else {h:np.vstack((A[h],E[h])) for h in A}
        q=r[6]; m=(r[4]>1.6)&np.isfinite(q); q0=np.where(m,q,0); ac.append([np.sum(q0[l:]*q0[:len(q0)-l])/np.sum(q0*q0) for l in range(1,7)])
    show('CAR '+' '.join(sys.argv[1:]),A); print('  yaw innovation autocorrelation lag 1..6',np.round(np.mean(ac,0),2))
    np.save(D+'/car/horizon.npy',A,allow_pickle=True)
