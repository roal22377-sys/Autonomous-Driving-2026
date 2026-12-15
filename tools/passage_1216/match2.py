import sys, json
from ens import *
def met(tab,o,n=96,quiet=False,T=4.6,seed=12,mode='rand',H=6,start=None,**k):
    x,u,v=handoff(n,seed) if start is None else start
    sc=scen(n,seed,mode); sc['dknow']=.3; sc.update(k); X,U,E,tr=run(tab,sc,x,u,v,opts=o,T=T); P=tr.PRD[30:]; rm=lambda a:np.sqrt(np.mean(np.clip(a,-np.percentile(abs(a),99),np.percentile(abs(a),99))**2))
    xp=P[:-H,:,4:11]; z=P[H:,:,11:15]; c,s=np.cos(xp[...,4]),np.sin(xp[...,4]); dx,dy=z[...,0]-xp[...,0],z[...,1]-xp[...,1]; la=-s*dx+c*dy; ya=np.degrees(wrap(z[...,2]-xp[...,4]))
    q=P[...,2]; ac=[np.sum(q[l:]*q[:-l])/np.sum(q**2) for l in (1,2,3,4)]
    mn,tt,arg,*_=evalrun(X); m=mn.min(1); bad=m<=0
    r=dict(lat=rm(la)*100,latp=np.percentile(abs(la),95)*100,yaw=rm(ya),yawp=np.percentile(abs(ya),95),ac=np.round(ac,2),crash=int(bad.sum()),lt5=int((m<.05).sum()),p5=float(np.percentile(m,5)),p50=float(np.median(m)),t=float(np.nanmean(tt)),worst=np.round(arg[np.argsort(m)[:5]],1))
    if not quiet: print({a:b for a,b in k.items()},'| 150 ms lat rms %.1f p95 %.1f cm, yaw rms %.2f p95 %.2f | acf'%(r['lat'],r['latp'],r['yaw'],r['yawp']),r['ac'],'| crash %d/%d <5cm %d p5 %.3f p50 %.3f t %.2f'%(r['crash'],n,r['lt5'],r['p5'],r['p50'],r['t']),r['worst'],flush=True)
    return r
if __name__=='__main__':
    tn=sys.argv[1]; o=json.load(open(f'T_{tn}.json')); o['gain']=f'T_{tn}_g.npz'; tab=Tables(f'T_{tn}.npz'); print('CAR with the fitted gains: lat rms 3.3 p95 6.7 yaw rms 2.5 p95 5.3 acf [-.03 -.15 -.01 -.01]')
    for pr,wd,ny,by in (((0.,0.),(0.,.1),.2,.3),((0.,0.),(.03,.1),.2,.3),((0.,0.),(.05,.1),.2,.3),((.05,.01),(.03,.1),.1,.3),((.1,.01),(.03,.1),.1,.3),((.1,.02),(.04,.1),.05,.3),((.15,.02),(.03,.1),.05,.3)):
        met(tab,o,pr=pr,nxy=.014,nyaw=np.radians(ny),wd=wd,byaw=by)
