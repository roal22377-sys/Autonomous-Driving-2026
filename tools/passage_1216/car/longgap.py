import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car'); sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut')
import numpy as np, spread as P, geom as G
from scipy.ndimage import binary_dilation
from scipy.spatial import cKDTree
z=np.load('/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz'); a=z['occupancy']==0
G.obs=(np.argwhere(a&binary_dilation(~a))[:,::-1]+.5)*.05+z['origin'][:2]; G.tree=cKDTree(G.obs); L=P.L
for f in sys.argv[1:]:
    R=np.load(f)['R'].astype(float); out=[]; fails=[]
    for e in range(R.shape[1]):
        q=R[:,e]; d=np.nonzero(q[:,11]>.5)[0]; n=d[0]-1 if len(d) else len(q)
        if n<60: continue
        q=q[:n]; s,ey=P.proj(q[:,:2]); S=np.maximum.accumulate(np.unwrap(s*2*np.pi/L)*L/2/np.pi); g=G.gap(q[:,:2],q[:,4],True,k=40); lap=np.floor(S/L).astype(int)
        done5=(S[-1]-S[0])>2.95*L
        if not done5: fails.append((round(float(s[-1]),1),round(float(q[-1,3]),1),'L' if g[-5:,0].min()<g[-5:,1].min() else 'R'))
        for l in np.unique(lap):
            for k,(x0,x1) in enumerate(((5,10),(13.5,19),(30,37.5),(37.5,41),(41,47))):
                w=(lap==l)&(s>x0)&(s<x1)
                if w.sum()>15: out.append((k,g[w].min()))
    out=np.array(out); print(f,'fails (s on the long line, v, side):',fails,'| min body gap p5/p50 [cm] s 5-10, 13.5-19, 30-37.5, 37.5-41, 41-47:',' '.join('%.0f/%.0f'%tuple(np.percentile(out[out[:,0]==k,1],[5,50])*100) for k in range(5)))
