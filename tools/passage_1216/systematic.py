import sys, json
from ens import *
np.set_printoptions(precision=3, suppress=True, linewidth=230)
t=sys.argv[1]; o=json.load(open('T_'+t+'.json')); o['gain']='T_'+t+'_g.npz'
for q in sys.argv[2:]:
    k,v=q.split('='); o[k]=float(v)
tab=Tables('T_'+t+'.npz'); n=96; x,u,v=handoff(n,11); sc=scen(n,11,'nom'); X,U,E,tr=run(tab,sc,x,u,v,opts=o,T=5.3); mn,tt,arg,s,e,gp,m=evalrun(X); summary('nom',mn,tt,arg)
mk=np.array([22,24,26,28,29,29.5,30,30.5,31,31.5,32,32.5,33,33.3,33.6,34,34.5,35,36,37,38,39])
i=tab.index(X[:-1,:,0].ravel(),X[:-1,:,1].ravel()); p,c=tab.at(i); ey=(-np.sin(c)*(X[:-1,:,0].ravel()-p[:,0])+np.cos(c)*(X[:-1,:,1].ravel()-p[:,1])).reshape(len(U),n)
vr=np.interp(i,np.arange(tab.n),tab.vref).reshape(len(U),n)
f=lambda y: np.array([[np.interp(q,s[:-1][m[:-1][:,k],k],y[m[:-1][:,k],k]) for q in mk] for k in range(n)])
A=f(ey); B=f(X[:-1,:,3]-vr); R=f(gp[:-1,:,1]); Lg=f(gp[:-1,:,0])
print(np.c_[mk,A.mean(0),A.std(0),B.mean(0),Lg.mean(0),R.mean(0)].T)
