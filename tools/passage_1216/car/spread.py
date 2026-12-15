'''lap-to-lap spread of the lateral position and speed at fixed places (real car, aligned poses) vs the GPU sim'''
import sys, pickle, numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
z=np.load('/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz'); p=z['raceline'].astype(float); p=np.vstack((p,p[0])); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; F=CubicSpline(d,p,axis=0,bc_type='periodic'); L=d[-1]
gs=np.arange(0,L,.01); tr=cKDTree(F(gs))
def proj(xy):
    a=tr.query(xy)[1]*.01
    for _ in range(4): a=a+np.sum((xy-F(a))*F(a,1),1)
    return a%L,np.sum((xy-F(a))*F(a,1)[:,::-1]*[-1,1],1)
MK=np.arange(.5,L,.5)
def laps(xy,v,t):
    s,e=proj(xy); S=np.unwrap(s*2*np.pi/L)*L/2/np.pi; S=np.maximum.accumulate(S); out=[]
    k0=int(np.ceil(S[0]/L)); 
    for k in range(k0,int(S[-1]/L)):
        q=k*L+MK; ok=(q>S[0])&(q<S[-1]); out.append(np.c_[np.where(ok,np.interp(q,S,e),np.nan),np.where(ok,np.interp(q,S,v),np.nan)])
    return np.array(out)
def rep(nm,A):
    e,v=A[:,:,0],A[:,:,1]; m=np.nanmedian(v,0); sd=np.nanstd(e,0,ddof=1); sv=np.nanstd(v,0,ddof=1)
    cls=[('<2.5',m<2.5),('2.5-4',(m>=2.5)&(m<4)),('4-6',(m>=4)&(m<6)),('>6',m>=6)]
    print(nm,'laps',len(A),'lateral sd [cm] rms over places:',' '.join('%s %.1f'%(a,np.sqrt(np.nanmean(sd[b]**2))*100) for a,b in cls),'| speed sd:',' '.join('%s %.2f'%(a,np.sqrt(np.nanmean(sv[b]**2))) for a,b in cls))
if __name__=='__main__':
    D=pickle.load(open('/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car/aligned.pkl','rb'))
    for rn,(Z,X,UQ,T,V,DH,IN) in D.items():
        g=np.isfinite(Z[:,0]); i0=np.nonzero(V>1.5)[0][0]; g[:i0]=False; A=laps(Z[g,:2],V[g],T[g]); rep('CAR '+rn,A[1:] if len(A)>3 else A)
