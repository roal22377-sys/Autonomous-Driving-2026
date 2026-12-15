'''recorded car drive: observer + scan alignment (tight) vs the node's PF pose. realloc.py RUN [skew] [course]'''
import sys, csv, math, time, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D+'/car'); sys.path.insert(0,D)
import passage_tracker as PT, scanloc as SL
from realcheck import rd, L
np.set_printoptions(precision=3,suppress=True,linewidth=180)
def load(run):
    d=L+run+'_extracted/'
    lp=rd(d+'loc_pose.csv',['header.stamp','header.frame_id','pose.position.x','pose.position.y','pose.orientation.z','pose.orientation.w'])
    dr=rd(d+'drive.csv',['header.stamp','drive.steering_angle','drive.speed']); od=np.array(rd(d+'odom.csv',['header.stamp','twist.twist.linear.x','t']),float)
    z=np.load(d+'scan.npz'); ang=float(z['angle_min'])+np.arange(1081)*float(z['angle_increment'])
    P={round(float(r[0]),4):(float(r[2]),float(r[3]),2*math.atan2(float(r[4]),float(r[5])),r[1]=='map') for r in lp}
    C={round(float(r[0]),4):(float(r[1]),float(r[2])) for r in dr}; S={round(float(q),4):i for i,q in enumerate(z['stamp'])}
    ts=np.array(sorted(set(P)&set(C)&set(S)))
    return P,C,S,z['ranges'],ang,od,ts
def go(run,skew=0.,course='Final1215L_l1207',verbose=True,bank=1,sig=(.05,.05,.05),ob=None,tmax=1e9,stampoff=0.):
    P,C,S,R,ang,od,ts=load(run); loc=SL.ScanLoc('/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/'+course+'.npz')
    k=PT.PassageTracker(D+'/port/pass_v1.npz',bank=bank); t0=None; out=[]; last=None; tm=[]
    if ob: ob(k)
    for t in ts[ts<ts[0]+tmax]:
        x,y,yaw,ok=P[t]; v=float(np.interp(t+stampoff,od[:,0],od[:,1])); pf=(x-.04*math.cos(yaw),y-.04*math.sin(yaw),yaw)
        n=1 if t0 is None else int(round((t-t0)/.025))
        if k.x is None or n>12 or n<0:
            k.clear(); 
            if not ok: t0=None; continue
            pr=pf; r_=0.
        else:
            for _ in range(n-1): k.update(None,v); k.push(*last)
            xp=k.M.step(k.x,k._uat(k.dhat),k.vq[1]); pr=(xp[0],xp[1],xp[4]); r_=xp[5]
        a=time.perf_counter(); X,Y=loc.points(R[S[t]],ang,v,r_,skew); z,inf=loc.align(X,Y,pr,sig); tm.append(time.perf_counter()-a)
        use=inf['ok'] and math.hypot(z[0]-pr[0],z[1]-pr[1])<.4
        if not use and ok and math.hypot(pf[0]-pr[0],pf[1]-pr[1])>.5: k.x=None; t0=None; continue        # lost: restart from the PF
        zz=z if use else None
        k.update(zz,v)
        xx=k.x; pred=[]
        for j in range(6):
            q=max(k.dhat-1-j,0.); a_=int(q); f=q-a_; xx=k.M.step(xx,k.uq[a_]*(1-f)+k.uq[a_+1]*f,k.vq[0])
        out.append((t,)+tuple(z)+(v,)+tuple(pf)+(float(use),inf['rms'],k.dhat)+tuple(pr)+tuple(xx[:2])+(xx[4],C[t][0]/.5,k.x[5],k.q,k.x[3])+(k.x[0],k.x[1],k.x[4])+tuple(k.J))
        last=(C[t][0]/.5,C[t][1]); k.push(*last); t0=t
    O=np.array(out)
    t,z,v,pf,use,rms,dh,pr,xx,u,r,q=O[:,0],O[:,1:4],O[:,4],O[:,5:8],O[:,8]>0,O[:,9],O[:,10],O[:,11:14],O[:,14:17],O[:,17],O[:,18],O[:,19]
    mv=(v>1.5)
    w=lambda a:(a+np.pi)%(2*np.pi)-np.pi
    c,s=np.cos(pr[:,2]),np.sin(pr[:,2]); dx,dy=z[:,0]-pr[:,0],z[:,1]-pr[:,1]; il=-s*dx+c*dy; ia=c*dx+s*dy; iy=np.degrees(w(z[:,2]-pr[:,2])); g=mv&use
    cs=lambda a,w_:'sd %.3f p95 %.3f'%(1.4826*np.median(np.abs(a[w_]-np.median(a[w_]))),np.percentile(np.abs(a[w_]),95))
    print(f'== {run} skew {skew*1e3:.0f} ms: scans {len(O)} moving {mv.sum()*.025:.0f} s, aligned {use[mv].mean()*100:.1f} %, residual rms {np.median(rms[g]):.3f} m, align {np.median(tm)*1e3:.2f} ms | speed scale {np.median(q[mv]):.3f} | delay {np.median(dh[mv]):.2f} (p10 {np.percentile(dh[mv],10):.2f} p90 {np.percentile(dh[mv],90):.2f}) -> J {np.round(np.median(O[mv,-8:],0),2)}')
    print('   1-step innovation (scan - model): lateral',cs(il,g),'along',cs(ia,g),'yaw deg',cs(iy,g),'| PF - aligned: lateral',cs(-s*(pf[:,0]-z[:,0])+c*(pf[:,1]-z[:,1]),g),'yaw deg',cs(np.degrees(w(pf[:,2]-z[:,2])),g))
    j=np.searchsorted(t,t+.150-.004); ok=j<len(t); ok[ok]&=np.abs(t[j[ok]]-t[ok]-.15)<.006; i=np.nonzero(ok&mv)[0]; jj=j[i]; a=use[jj]; i,jj=i[a],jj[a]
    c,s=np.cos(xx[i,2]),np.sin(xx[i,2]); dx,dy=z[jj,0]-xx[i,0],z[jj,1]-xx[i,1]; la=-s*dx+c*dy; lo=c*dx+s*dy; ya=np.degrees(w(z[jj,2]-xx[i,2]))
    um=u[i]
    for nm,ww in (('all',np.ones(len(i),bool)),('straight',np.abs(um)<.15),('left lock',um>.6),('right lock',um<-.6)):
        if ww.sum()>20: print(f'   150 ms prediction {nm:10s} n {ww.sum():5d} lateral med {np.median(la[ww]):+.3f} {cs(la,ww)} | along med {np.median(lo[ww]):+.3f} {cs(lo,ww)} | yaw med {np.median(ya[ww]):+.2f} {cs(ya,ww)}')
    return O
if __name__=='__main__':
    for sk in [float(q) for q in sys.argv[2].split(',')]: go(sys.argv[1],sk,sys.argv[3] if len(sys.argv)>3 else 'Final1215L_l1207')
