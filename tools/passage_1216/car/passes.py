'''count passages (entered s 26.6, left s 34.8 or contact) and contacts, shortcut runs of evalhyb.py'''
import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut')
import numpy as np, geom as G
for f in sys.argv[1:]:
    z=np.load(f); R=z['R'].astype(float); ok=z['ok']; n=c=scr=other=0; mg=[]
    for e in range(R.shape[1]):
        q=R[:,e]; d=np.nonzero(q[:,11]>.5)[0]; m=(d[0]-1 if len(d) else len(q)); q=q[:m]; s,_=G.proj(q[:,:2]); g=G.gap(q[:,:2],q[:,4],False,k=40)
        inside=(s>26.6)&(s<34.8); k=np.nonzero(np.diff(np.r_[0,inside.astype(int),0]))[0].reshape(-1,2)
        for a,b in k:
            if b-a<20: continue
            n+=1; mg.append(g[a:b].min())
            if b>=m-2 and not ok[e]: c+=1
            elif g[a:b].min()<=0: scr+=1
        if not ok[e] and not (len(k) and k[-1][1]>=m-2): other+=1
    print(f'{f}: passes {n} crashes in the passage {c} scrapes {scr} crashes elsewhere {other} | min gap p5 {np.percentile(mg,5)*100:.1f} cm')
