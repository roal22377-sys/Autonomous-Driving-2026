import sys, numpy as np, geom as G
mk=[20.69,24,26.6,28.5,30.2,32,33.2,34.8,36.5,38,40.26]
print('%-6s'%'s', mk)
for f in sys.argv[1:]:
    z=np.load(f+'.npz'); Q=z['Q']; t=np.arange(len(Q))*float(z['dt']); s=np.unwrap(G.proj(Q[:,:2])[0]*2*np.pi/G.L)*G.L/2/np.pi
    q=np.interp(mk,s,t); g=G.gap(Q[:,:2],Q[:,4],True); zz=lambda a,b: np.round(g[(s>a)&(s<b)].min(0),3)
    print('%-6s'%f, np.round(np.diff(q),3), 'tot %.3f'%(q[-1]-q[0]), 'v@ 29.8 %.2f 31.2 %.2f 32.5 %.2f 33.4 %.2f 35 %.2f'%tuple(np.interp([29.8,31.2,32.5,33.4,35],s,Q[:,3])), 'gap entry',zz(28.5,30.2),'exit',zz(32,34.8))
