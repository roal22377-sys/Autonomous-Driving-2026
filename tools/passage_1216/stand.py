'''standing starts in the sector. stand.py TRJ [opts]'''
import sys, json
from ens import *
t=sys.argv[1]; o=json.load(open('T_'+t+'.json')); o['gain']='T_'+t+'_g.npz'
for q in sys.argv[2:]:
    k,v=q.split('='); o[k]=float(v)
tab=Tables('T_'+t+'.npz'); n=256; g=np.random.default_rng(5)
for name,lo,hi,dy,dh in (('before',18.5,26.6,.25,6),('passage',26.6,34.7,.05,4),('after',34.8,38.,.15,6)):
  for mode in ('nom','rand'):
    s0=g.uniform(lo,hi,n); d=g.uniform(-dy,dy,n)
    i=np.clip(np.interp(s0,tab.lspr,np.arange(tab.n)),0,tab.n-1.001); pt,chi=tab.at(i)
    if name=='before' : s0=np.maximum(s0,21.); 
    x=np.zeros((n,7)); x[:,0]=pt[:,0]-d*np.sin(chi); x[:,1]=pt[:,1]+d*np.cos(chi); x[:,4]=chi+np.radians(g.uniform(-dh,dh,n))
    ok=G.gap(x[:,:2],x[:,4])>.05
    sc=scen(n,21,mode); X,U,E,tr=run(tab,sc,x,np.zeros((n,16)),np.zeros(n),T=9.,opts=o); mn,tt,arg,*_=evalrun(X,slo=18.)
    print('start',name,end=' '); summary(mode,mn[ok],tt[ok],arg[ok]); b=np.argsort(mn.min(1)+9*~ok)[:5]; print('     worst: s0',np.round(i[b]*.05+21.,1),'d',np.round(d[b],2),'gap',np.round(mn.min(1)[b],3),'at',np.round(arg[b],1))
