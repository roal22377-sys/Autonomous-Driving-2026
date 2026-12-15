import sys, os, json, time, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D); os.chdir(D)
import stsim as S
from ens import *
import importlib.util
sp=importlib.util.spec_from_file_location('ptcar',D+'/car/passage_tracker.py'); PC=importlib.util.module_from_spec(sp); sp.loader.exec_module(PC)
o=json.load(open('T_g1.json')); o['gain']='T_g1_g.npz'; n=1; tab=Tables('T_g1.npz'); lim=lambda vp,v,x3: min(max(v,vp-(3. if x3<3. else 9.)*S.DT),vp+6.*S.DT)
for kind in ('moving','standing'):
    x,u,v=handoff(64,11) if kind=='moving' else standing(tab,64,3); worst=np.zeros(3); tm=[]
    for e in (0,5,9,20):
        X=x[e:e+1].copy(); a=Tracker(tab,1,**o); b=PC.PassageTracker('port/pass_v1.npz'); a.uq[:]=u[e]; a.vq[:]=v[e]; b.uq=list(u[e]); b.vq=[v[e]]*3
        g=np.random.default_rng(0); p=S.nominal(1); uq=u[e:e+1].copy(); vq=np.repeat(v[e:e+1,None],3,1)
        for k in range(190):
            z=np.c_[X[:,:2]+g.normal(size=(1,2))*.02,X[:,4]+g.normal(size=1)*.02,X[:,3]]
            a.update(z); t0=time.perf_counter(); b.update(z[0,:3],z[0,3]); a.hint=None
            ua,va=a.command(lim_car); ub,vb=b.command(lim); tm.append(time.perf_counter()-t0)
            worst=np.maximum(worst,[abs(S.unlink(ua)[0]-ub),abs(va[0]-vb),abs(a.dhat[0]-b.dhat)])
            a.push(ua,va); b.push(ub,vb); uq=np.c_[ua,uq[:,:-1]]; vq=np.c_[va,vq[:,:-1]]; X=S.integrate(X,uq[:,6],vq[:,1],p)
    print(kind,'max difference steer, speed, delay',worst,'ms per step %.2f max %.2f'%(np.mean(tm)*1e3,np.max(tm)*1e3))
