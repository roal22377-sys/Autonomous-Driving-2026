import sys, json
from ens import *
t=sys.argv[1]; o=json.load(open('T_'+t+'.json')); o['gain']='T_'+t+'_g.npz'; tab=Tables('T_'+t+'.npz'); n=160; x,u,v=handoff(n,21)
def go(tag,f=None,base='rand',**kw):
    sc=scen(n,22,base); nm=scen(n,22,'nom')
    if f: f(sc,nm)
    X,U,E,tr=run(tab,sc,x,u,v,opts=dict(o,**kw),T=5.6 if 'vs' not in kw else 5.6/kw['vs']); mn,tt,arg,*_=evalrun(X); g=mn.min(1)
    print(f'{tag:26s} crash {(g<=0).sum():3d}/{n} <5cm {(g<.05).sum():3d} p5 {np.percentile(g,5):.3f} p50 {np.median(g):.3f} t {np.nanmean(tt):.3f} worst {np.round(arg[np.argsort(g)[:5]],1)}',flush=True)
def noP(sc,nm):
    sc['p']=nm['p']; sc['dly']=nm['dly']; sc['odom']=nm['odom']
go('rand'); go('hold-over',lambda s,m:s.update(hold=1)); go('no drop',lambda s,m:s.pop('drop')); go('corner',base='corner'); go('corner hold-over',lambda s,m:s.update(hold=1),base='corner')
for vs in (.9,.8): go(f'vs {vs} hold-over',lambda s,m:s.update(hold=1),vs=vs)
