'''system identification on the aligned car logs: multi-step (0.6 s) simulation error from smoothed initial states'''
import pickle, sys, time, json, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D)
from scipy.signal import savgol_filter
from scipy.optimize import least_squares
import stsim as _S
DAT=pickle.load(open(D+'/car/aligned.pkl','rb'))
for _k,_v in DAT.items(): _v[2][:,0]=_S.unlink(_v[2][:,0])          # stored as wheel angles -> normalized command
w=lambda a:(a+np.pi)%(2*np.pi)-np.pi
LF,LR,HC,M,I=.19,.15,.074,3.74,.04712; G=9.81
def segs(H=20,step=5,runs=None):
    S=[]
    for rn,(Z,X,UQ,T,V,DH,IN) in DAT.items():
        if runs and rn not in runs: continue
        n=len(T); ok=np.isfinite(Z[:,0]); brk=np.r_[0,np.nonzero(np.diff(T)>.3)[0]+1,n]
        for a,b in zip(brk[:-1],brk[1:]):
            if b-a<60: continue
            # uniform grid: scans at 25 ms (gaps filled with nan rows), interpolate the nans
            idx=np.arange(a,b); g=ok[idx]
            if g.mean()<.5: continue
            tt=np.arange(b-a)*.025; P=np.stack([np.interp(tt,tt[g],q[idx][g]) for q in (Z[:,0],Z[:,1],np.unwrap(np.where(ok,Z[:,2],0.)) if 0 else Z[:,2])],1)
            yy=np.unwrap(Z[idx][g][:,2]); P[:,2]=np.interp(tt,tt[g],yy)
            Sg=np.stack([savgol_filter(P[:,c],9,2) for c in range(3)],1); dS=np.stack([savgol_filter(P[:,c],9,2,deriv=1,delta=.025) for c in range(3)],1)
            v=savgol_filter(V[idx],7,2); chi=np.arctan2(dS[:,1],dS[:,0]); beta=w(chi-Sg[:,2])
            for i in range(20,b-a-H-1,step):
                if v[i-2:i+H].min()<1.5 or v[i:i+H].max()>7.5 or g[i:i+H].mean()<.6: continue
                S.append((Sg[i],v[i],dS[i,2],np.clip(beta[i],-.4,.4),UQ[idx[i-16:i+H]],P[i:i+H+1],v[i:i+H+1],g[i:i+H+1],Sg[i:i+H+1]))
    return S
def sim(S,th,H=20,ret=False):
    d,ks,rl,ll,lr,kl,kr,csf,csr,mu,off,Is,cr=th; n=len(S); L=LF+LR
    U=np.array([q[4][:,0] for q in S])+off; left=U>0; a=np.clip(np.abs(U),0,1); lock=np.where(left,ll,lr); k=np.where(left,kl,kr); WT=np.sign(U)*lock*a*(k+(1-k)*a*a)      # wheel target [n, 16+H]
    Vm=np.array([q[6] for q in S])
    def tgt(i):                                                            # target acting during step i (i = 0 at the initial scan)
        q=16+i-d; j=int(np.floor(q)); f=q-j; return WT[:,j]*(1-f)+WT[:,min(j+1,WT.shape[1]-1)]*f
    de=tgt(-8).copy()
    for i in range(-7,0): de=de+np.clip(ks*(tgt(i)-de)*.025,-rl*.025,rl*.025)
    x=np.array([np.r_[q[0],q[2],q[3]] for q in S]); X=[x.copy()]
    def f(x,de,v,ax):
        psi,r,b=x[:,2],x[:,3],x[:,4]; ah=ax*HC*np.where(ax<0,.2,1.); Fzf=M*(G*LR-ah)/L; Fzr=M*(G*LF+ah)/L
        Fyf=mu*Fzf*np.tanh(csf*(de-b-LF*r/v)); frm=1.15*mu*Fzr; Fx=M*ax*np.where(ax<0,.4,.5); frm=np.sqrt(np.maximum(frm**2-Fx**2,0)+(.1*frm)**2); Fyr=frm*np.tanh(mu*csr*Fzr*(-b+LR*r/v)/frm)
        return np.stack([v*np.cos(psi+b),v*np.sin(psi+b),r,(LF*Fyf-LR*Fyr)/(I*Is),(Fyf+Fyr)/(M*v)-r],1)
    for i in range(H):
        dn=de+np.clip(ks*(tgt(i)-de)*.025,-rl*.025,rl*.025); v=Vm[:,i]; v1=Vm[:,i+1]; ax=np.clip((v1-v)/.025,-5.5,5.5)
        for s in range(2):
            h=.0125; d0=de+(dn-de)*(s*.5); d1=de+(dn-de)*(s*.5+.5); v0=v+(v1-v)*(s*.5); vv=v+(v1-v)*(s*.5+.5)
            k1=f(x,d0,v0,ax); k2=f(x+h*k1/2,(d0+d1)/2,(v0+vv)/2,ax); k3=f(x+h*k2/2,(d0+d1)/2,(v0+vv)/2,ax); k4=f(x+h*k3,d1,vv,ax); x=x+h/6*(k1+2*k2+2*k3+k4)
        de=dn; X.append(x.copy())
    X=np.array(X).transpose(1,0,2); P=np.array([q[5] for q in S]); g=np.array([q[7] for q in S])
    ey=w(P[:,:,2]-X[:,:,2]); c,s=np.cos(X[:,:,2]+X[:,:,4]),np.sin(X[:,:,2]+X[:,:,4]); dx,dy=P[:,:,0]-X[:,:,0],P[:,:,1]-X[:,:,1]; el=-s*dx+c*dy
    return (el,ey,g,X) if ret else (el,ey,g)
NM=['d','ks','rl','ll','lr','kl','kr','csf','csr','mu','off','Is','cr']
TH0=np.array([5.7,40.,2.65,.46,.46,1.05,.90,4.718*.75,5.4562,.75,0.,1.,0.])
def rep(S,th,tag):
    el,ey,g=sim(S,th); o=[]
    for h in (4,6,8,12,20): m=g[:,h]; rm=lambda a:np.sqrt(np.mean(np.clip(a,-np.percentile(abs(a),99),np.percentile(abs(a),99))**2)); o.append('h%d lat %.1f yaw %.2f'%(h,rm(el[m,h])*100,np.degrees(rm(ey[m,h]))))
    print(tag,' | '.join(o),flush=True)
if __name__=='__main__':
    S=segs(); print('segments',len(S)); tr=S[::2]; te=S[1::2]; rep(te,TH0,'CB1 model')
    free=[0,1,2,3,4,5,6,7,8,9,10,11]; sc=np.array([1,20,1,.05,.05,.2,.2,1,1.5,.1,.03,.5,1.])
    def res(p):
        th=TH0.copy(); th[free]=TH0[free]+p*sc[free]; th[1]=np.clip(th[1],4,40); th[2]=np.clip(th[2],.8,8); th[0]=np.clip(th[0],1.,9.); th[11]=np.clip(th[11],.3,4)
        el,ey,g=sim(tr,th); r=[]
        for h in (3,6,9,12,16,20): m=g[:,h]; r.append(np.where(m,el[:,h],0)/(.02+.004*h)); r.append(np.where(m,ey[:,h],0)/np.radians(1.+.25*h))
        return np.r_[np.concatenate(r)/np.sqrt(len(tr)),.02*p]
    best=None
    for p0 in (np.zeros(len(free)),np.r_[-1.5,-1.2,0.,np.zeros(len(free)-3)],np.r_[-.5,0.,-1.,np.zeros(len(free)-3)]):
        s=least_squares(res,p0,loss='soft_l1',f_scale=.05,diff_step=1e-2,max_nfev=40); th=TH0.copy(); th[free]+=s.x*sc[free]; print('cost',s.cost,dict(zip(NM,np.round(th,3)))); rep(te,th,'  fitted'); best=(s.cost,th) if best is None or s.cost<best[0] else best
    json.dump(list(best[1]),open(D+'/car/sysid.json','w'))
