import sys; sys.path.insert(0,'/tmp/claude-1000/s/822700645467/scratchpad/shortcut/car')
from sysid import *
def ss(th,x,v,T=40):
    S=[(np.zeros(3),v,0.,0.,np.full((16+T,1),x),np.zeros((T+1,3)),np.full(T+1,v),np.ones(T+1,bool),None)]
    return sim(S,th,H=T,ret=True)[3][0]
fit=np.array([4.205,40.,3.895,.601,.56,1.797,1.974,2.029,4.305,1.526,-.011,4.221,0.]); fit2=np.array([4.481,40,3.206,.857,.75,1.129,1.352,5.503,8.977,.75,-.013,3.325,0.])
print('steady turn radius [m] (v / yaw rate) and sideslip: CB1 | fit mu free | fit mu .75')
for x in (.3,.6,1.,-.3,-.6,-1.):
    for v in (1.6,2.2,3.0,4.5):
        o=[]
        for th in (TH0,fit,fit2):
            X=ss(th,x,v,60); o.append('%.2f (b %+.2f) t63 %.0f ms'%(v/abs(X[-1,3]),X[-1,4],25*np.argmax(np.abs(X[:,3])>.63*abs(X[-1,3]))))
        print('x %+.1f v %.1f : '%(x,v),' | '.join(o))
