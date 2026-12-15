import sys
from ens import *
tab=Tables(sys.argv[1]); n=64; o={}
for q in sys.argv[2:]:
    k,v=q.split('='); o[k]=float(v)
x,u,v=handoff(n,1)
def go(tag,f):
    sc=scen(n,3,'nom'); f(sc); X,U,E,tr=run(tab,sc,x,u,v,opts=o); mn,t,arg,*_=evalrun(X); g=mn.min(1)
    print(f'{tag:12s} crash {(g<=0).sum():2d} gap p5 {np.percentile(g,5):.3f} p50 {np.median(g):.3f} L {np.median(mn[:,0]):.3f} R {np.median(mn[:,1]):.3f} t {np.nanmean(t):.3f} worst {np.round(arg[np.argsort(g)[:4]],1)}',flush=True)
S_=lambda k,val:(lambda sc:sc['p'][k].__setitem__(slice(None),val))
go('nominal',lambda sc:0)
for d in (5.,5.5,6.5,7.): go(f'delay {d}',lambda sc:sc.update(dly=np.full(n,d)))
def lk(val):
    def f(sc): sc['p']['lock_l'][:]=val; sc['p']['lock_r'][:]=val
    return f
go('lock .45',lk(.45)); go('lock .47',lk(.47))
go('csf .71',S_('csf',4.718*.71)); go('csf .80',S_('csf',4.718*.80)); go('mu 1.08',S_('mu',.75*1.08)); go('gain 3.6',S_('gain',3.6)); go('gain 4.2',S_('gain',4.2))
go('odom .96',lambda sc:sc.update(odom=np.full(n,.96))); go('odom 1.04',lambda sc:sc.update(odom=np.full(n,1.04)))
go('bias 2cm1deg',lambda sc:sc.update(bias=.02)); go('bias 4cm',lambda sc:sc.update(bias=.04)); go('white 4cm2deg',lambda sc:sc.update(nxy=.04,nyaw=np.radians(2)))
