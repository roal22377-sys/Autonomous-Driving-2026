import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car')
from sysid import *
def fit(S,free,p0=None,th0=TH0,lam=.02,up=8.):
    sc=np.array([1,20,1,.05,.05,.2,.2,1,1.5,.1,.03,1.,1.])
    def mk(p):
        th=th0.copy(); th[free]=th0[free]+p*sc[free]; th[1]=np.clip(th[1],4,40); th[2]=np.clip(th[2],.8,8); th[0]=np.clip(th[0],1.,9.); th[11]=np.clip(th[11],.3,up); return th
    def res(p):
        el,ey,g=sim(S,mk(p)); r=[]
        for h in (3,6,9,12,16,20): m=g[:,h]; r.append(np.where(m,el[:,h],0)/(.02+.004*h)); r.append(np.where(m,ey[:,h],0)/np.radians(1.+.25*h))
        return np.r_[np.concatenate(r)/np.sqrt(len(S)),lam*p]
    s=least_squares(res,np.zeros(len(free)) if p0 is None else p0,loss='soft_l1',f_scale=.05,diff_step=1e-2,max_nfev=40); return s.cost,mk(s.x)
if __name__=='__main__':
    R=list(DAT); S1=segs(runs=R[:3]); S2=segs(runs=R[3:]); print('train',R[:3],len(S1),'test',R[3:],len(S2)); rep(S2,TH0,'CB1')
    for nm,fr,th0 in (('delay only',[0],TH0),('delay+inertia',[0,11],TH0),('delay+inertia+offset+csf+lock',[0,3,4,7,10,11],TH0),('all',[0,2,3,4,5,6,7,8,9,10,11],TH0),('all, mu .75 fixed',[0,2,3,4,5,6,7,8,10,11],TH0),('all, CB1 inertia',[0,1,2,3,4,5,6,7,8,9,10],TH0)):
        c,th=fit(S1,fr,th0=th0); print(nm,'cost %.3f'%c,dict(zip(NM,np.round(th,3)))); rep(S2,th,'   test')
