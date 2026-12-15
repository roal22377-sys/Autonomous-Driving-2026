'''footprint gaps / tracking of real-node runs (PC_DEBUG npy): rngap.py TAG..'''
import sys, glob, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D); import geom as G
T=np.load(D+'/port/pass_v1.npz'); path=T['path']; chi=T['chi']; ls=T['lspr']
for t in sys.argv[1:]:
    M=[]; E=[]; V=[]
    for f in sorted(glob.glob(f'{D}/rn/{t}_pcdbg_run*.npy')):
        q=np.load(f); 
        if len(q)<20: continue
        s,ey=G.proj(q[:,1:3]); g=G.gap(q[:,1:3],q[:,3],True,k=40); S=np.unwrap(s*2*np.pi/G.L)*G.L/2/np.pi; lap=np.floor(S/G.L).astype(int)
        d=((q[:,None,1:3]-path[None])**2).sum(2); i=d.argmin(1); e=-np.sin(chi[i])*(q[:,1]-path[i,0])+np.cos(chi[i])*(q[:,2]-path[i,1])
        for l in np.unique(lap):
            w=(lap==l)&(s>28.5)&(s<34.8)
            if w.sum()>40: M.append([g[w,0].min(),g[w,1].min(),s[w][g[w].min(1).argmin()],g[(lap==l)].min()]); E.append(np.r_[e[w].mean(),np.abs(e[w]).max()]); V.append([np.interp(x,s[w],q[w,4]) for x in (29.8,31.2,33.2)])
    M=np.array(M); E=np.array(E); V=np.array(V)
    print(t,'passes',len(M),'gap L min %.3f med %.3f R min %.3f med %.3f'%(M[:,0].min(),np.median(M[:,0]),M[:,1].min(),np.median(M[:,1])),'min over pass: p5 %.3f'%np.percentile(M[:,:2].min(1),5),'worst s',np.round(M[np.argsort(M[:,:2].min(1))[:5],2],1),'| whole lap min %.3f'%M[:,3].min(),'| max |e| %.3f'%E[:,1].max(),'mean e %.3f'%E[:,0].mean(),'v',np.round(V.mean(0),2))
