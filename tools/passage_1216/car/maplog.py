'''mapping run (keyboard, through the shortcut): scan alignment residuals in the passage -> is the course map right there?'''
import sys, math, csv, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D+'/car'); sys.path.insert(0,D)
import scanloc as SL, geom as G
from realcheck import rd, L
np.set_printoptions(precision=3,suppress=True,linewidth=170)
d=L+'run_1215_2022_extracted/'; z=np.load(d+'scan.npz'); ang=float(z['angle_min'])+np.arange(1081)*float(z['angle_increment']); T=z['stamp']; R=z['ranges']
od=np.array(rd(d+'odom.csv',['header.stamp','twist.twist.linear.x']),float); loc=SL.ScanLoc('/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215S_lspr.npz')
p=np.array([-.04,0.,0.]); r=0.; t0=None; out=[]
for i,t in enumerate(T):
    v=float(np.interp(t,od[:,0],od[:,1])); dt=0.025 if t0 is None else min(max(t-t0,0.),.2); t0=t
    pr=np.array([p[0]+v*dt*math.cos(p[2]+r*dt/2),p[1]+v*dt*math.sin(p[2]+r*dt/2),p[2]+r*dt])
    X,Y=loc.points(R[i],ang,v,r,0.0187); q,inf=loc.align(X,Y,tuple(pr),(.06,.06,.10))
    if not (inf['ok'] and inf['frac']>.75):
        best=(inf.get('frac',0.),q,inf)
        for dy in np.radians([-8,8,-16,16,-25,25,-35,35]):
            q2,i2=loc.align(X,Y,(pr[0],pr[1],pr[2]+dy),(.15,.15,.3))
            if i2.get('frac',0.)>best[0]+.03: best=(i2['frac'],q2,i2)
        _,q,inf=best; inf['ok']=inf.get('frac',0.)>.6
    if inf['ok']:
        rn=((q[2]-p[2]+np.pi)%(2*np.pi)-np.pi)/max(dt,.01); r=.7*r+.3*np.clip(rn,-5,5); p=np.array(q)
    else: p=pr
    if i%2==0:
        # residual by side: beams within 1.5 m, left / right of the car
        yaw=p[2]; lx,ly=p[0]+.17*math.cos(yaw),p[1]+.17*math.sin(yaw); c,s=math.cos(yaw),math.sin(yaw); e,_,_=loc.lookup(lx+c*X-s*Y,ly+s*X+c*Y); rg=np.hypot(X,Y)
        lf=(Y>.15)&(np.abs(X)<.6)&(rg<1.5)&(np.abs(e)<.2); rt=(Y<-.15)&(np.abs(X)<.6)&(rg<1.5)&(np.abs(e)<.2)
        out.append((t-T[0],*p,v,inf.get('rms',9.),inf.get('frac',0.),np.median(e[lf]) if lf.sum()>5 else np.nan,np.median(e[rt]) if rt.sum()>5 else np.nan))
O=np.array(out); s,ey=G.proj(O[:,1:3]); print('scans',len(T),'duration',T[-1]-T[0],'final pose',O[-1,1:4],'rms median',np.median(O[:,5]),'frac',np.median(O[:,6]))
w=(s>28.5)&(s<35)&(np.abs(ey)<.5)&(O[:,4]>.2); tt=O[w,0]; print('passage samples',w.sum(),'times',np.round(tt[np.r_[True,np.diff(tt)>3]],0))
print('rms in the passage %.3f; signed residual (+ = the real wall is nearer than the map / free space): left med %.3f p10/p90 %.3f/%.3f, right med %.3f p10/p90 %.3f/%.3f'%(np.median(O[w,5]),*[f(O[w,7]) for f in (np.nanmedian,lambda a:np.nanpercentile(a,10),lambda a:np.nanpercentile(a,90))],*[f(O[w,8]) for f in (np.nanmedian,lambda a:np.nanpercentile(a,10),lambda a:np.nanpercentile(a,90))]))
for a in np.arange(28.5,35,.5):
    q=w&(s>=a)&(s<a+.5)
    if q.sum()>3: print('  s %.1f n %d left %.3f right %.3f'%(a,q.sum(),np.nanmedian(O[q,7]),np.nanmedian(O[q,8])))
np.savez(D+'/car/maplog.npz',O=O,s=s,ey=ey)
