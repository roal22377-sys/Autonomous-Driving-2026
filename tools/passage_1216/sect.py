import sys, numpy as np, geom as G
np.set_printoptions(precision=2, suppress=True, linewidth=200)
for f in sys.argv[1:]:
    z=np.load(f); R=z['R'].astype(float); n=R.shape[1]; marks=[0.5,10.,17.,21.,26.59,34.77,38.]
    allS=[];mg=[];bad=[]
    for e in range(n):
        q=R[:,e]; end=np.nonzero(q[:,11]>.5)[0]; m=(end[0] if len(end) else len(q))-1
        q=q[:m]; s,ey=G.proj(q[:,:2]); S=np.unwrap(s*2*np.pi/G.L)*G.L/2/np.pi; S=np.maximum.accumulate(S); t=q[:,10]
        g=G.gap(q[:,:2],q[:,4],True,k=40); inp=(s>26.59)&(s<34.77)
        lap0=int(np.ceil((S[0]-marks[0])/G.L)); k=lap0
        while (k+1)*G.L+marks[0] < S[-1]:
            tt=[np.interp(k*G.L+mk,S,t) for mk in marks]+[np.interp((k+1)*G.L+marks[0],S,t)]
            w=(S>k*G.L+marks[0])&(S<(k+1)*G.L+marks[0]); gg=g.min(1)
            allS.append(np.r_[np.diff(tt),tt[-1]-tt[0]]); wi=w&inp; wo=w&~inp
            mg.append([gg[wi].min(),gg[w&(s>21)&(s<38)].min(),gg[wo].min()]); bad.append((e,k,s[wo][gg[wo].argmin()]))
            k+=1
    A=np.array(allS); M=np.array(mg)
    print(f, 'n laps',len(A),'sectors .5-10-17-21-26.59-34.77-38-.5, lap'); print('  median',np.median(A,0),'\n  mean  ',A.mean(0),'\n  max   ',A.max(0),'\n  min   ',A.min(0))
    print('  min gap passage: min %.3f p5 %.3f p50 %.3f | 21-38: min %.3f p5 %.3f | outside min %.3f p5 %.3f'%(M[:,0].min(),np.percentile(M[:,0],5),np.median(M[:,0]),M[:,1].min(),np.percentile(M[:,1],5),M[:,2].min(),np.percentile(M[:,2],5)))
    b=np.argsort(M[:,2])[:5]; print('  outside min at',[(bad[i],round(M[i,2],3)) for i in b]); b=np.argsort(-A[:,-1])[:3]; print('  slow laps',[(bad[i][0],bad[i][1],A[i]) for i in b])
