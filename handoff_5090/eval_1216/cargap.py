import numpy as np, sys
from scipy.ndimage import distance_transform_edt, map_coordinates
d=np.load(sys.argv[2],allow_pickle=True); rl=d['raceline'].astype(float); res=float(d['resolution']); ox,oy=d['origin'][:2]
dt=distance_transform_edt(d['occupancy']>0.5)*res; ds=np.hypot(*(np.roll(rl,-1,0)-rl).T); s=np.r_[0,np.cumsum(ds)[:-1]]; W=((5,10),(13.5,15),(15,18.5),(30,37.5),(37.5,41),(41,47))
tr=np.load(sys.argv[1])['tr']; out={w:[] for w in W}
for e in range(tr.shape[1]):
    q=tr[:,e]; k=np.nonzero(q[:,4]>.5)[0]; q=q[:k[0] if len(k) else len(q)]
    if len(q)<200: continue
    si=s[np.argmin((q[:,None,0]-rl[None,:,0])**2+(q[:,None,1]-rl[None,:,1])**2,1)]; g=map_coordinates(dt,[(q[:,1]-oy)/res-.5,(q[:,0]-ox)/res-.5],order=1); lap=np.cumsum(np.r_[0,np.diff(si)<-20])
    for l in range(1,lap[-1]+1):
        for w in W:
            z=(lap==l)&(si>=w[0])&(si<w[1])
            if z.sum()>3: out[w].append(100*g[z].min())
print(' | '.join(f's {w[0]}-{w[1]}: '+' '.join('%.0f'%v for v in np.percentile(out[w],[1,10,50])) for w in W))
