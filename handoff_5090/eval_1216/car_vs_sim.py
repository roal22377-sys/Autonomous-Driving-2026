import numpy as np, pandas as pd, sys
from scipy.spatial import cKDTree
rl=np.load('src/f1tenth/installation/maps_real/Final1215L_l1207.npz',allow_pickle=True)['raceline'].astype(float); ds=np.hypot(*(np.roll(rl,-1,0)-rl).T); S=np.r_[0,np.cumsum(ds)[:-1]]; LL=ds.sum(); T=cKDTree(rl); nn=np.roll(rl,-1,0)-np.roll(rl,1,0); TH=np.arctan2(nn[:,1],nn[:,0])
G=np.r_[0,3,6,8,9.5,12.5,14,16,19,24,28,30,33,37,41,44.5,LL]
def prof(t,xy,v,st,cmd=None):
    i=T.query(xy)[1]; s=S[i]; e=-np.sin(TH[i])*(xy[:,0]-rl[i,0])+np.cos(TH[i])*(xy[:,1]-rl[i,1]); u=np.unwrap(s/LL*2*np.pi)*LL/2/np.pi; u=np.maximum.accumulate(u); laps=[]
    n0,n1=int(np.ceil(u[0]/LL)),int(np.floor(u[-1]/LL))
    for n in range(n0,n1):
        tt=np.interp(n*LL+G,u,t); m=(u>=n*LL)&(u<(n+1)*LL); r=dict(T=np.diff(tt),lap=tt[-1]-tt[0]); b=np.digitize(u[m]-n*LL,G)-1
        for k,q in (('vmin',v),('st',np.abs(st)),('e',e)): 
            qq=q[m]; r[k]=np.array([(qq[b==j].min() if k=='vmin' else np.median(qq[b==j])) if (b==j).any() else np.nan for j in range(len(G)-1)])
        r['vmax']=np.array([v[m][b==j].max() if (b==j).any() else np.nan for j in range(len(G)-1)]); laps.append(r)
    return laps
tr=np.load('/tmp/t437_0.npz'); X=tr['tr']; dt=float(tr['dt']); sim=[]
for k in range(X.shape[1]):
    q=X[:,k]; d=np.nonzero(q[:,4]>.5)[0]; q=q[:d[0]] if len(d) else q
    if len(q)>1200: sim+=prof(np.arange(len(q))*dt,q[:,:2],q[:,2],q[:,5])[1:]
d=pd.read_csv('logs/run_1216_1335_extracted/driving.csv'); d=d[(d['mode']=='auto')&d.loc_x.notna()]; car=[r for r in prof(d.t.values,d[['loc_x','loc_y']].values,d.odom_speed.values,d.cmd_steer.values) if 10.5<r['lap']<12.2]
print('car laps',[round(r['lap'],2) for r in car],'| sim laps',len(sim),round(np.median([r['lap'] for r in sim]),2))
M=lambda L,k: np.median([r[k] for r in L],0)
print('  s          car T   sim T   diff | vmin car/sim | vmax car/sim | |steer| car/sim | offset cm car/sim (left +)')
for j in range(len(G)-1): print(f'{G[j]:5.1f}-{G[j+1]:4.1f}  {M(car,"T")[j]:6.3f} {M(sim,"T")[j]:6.3f} {M(car,"T")[j]-M(sim,"T")[j]:+.3f} | {M(car,"vmin")[j]:.2f}/{M(sim,"vmin")[j]:.2f} | {M(car,"vmax")[j]:.2f}/{M(sim,"vmax")[j]:.2f} | {M(car,"st")[j]:.2f}/{M(sim,"st")[j]:.2f} | {100*M(car,"e")[j]:+.0f}/{100*M(sim,"e")[j]:+.0f}')
