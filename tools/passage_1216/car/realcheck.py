'''the tracker's observer / delay identification / prediction on recorded CAR drives (pose = the node's localization, commands = /drive)'''
import sys, csv, math, numpy as np
D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'; sys.path.insert(0,D+'/car'); sys.path.insert(0,D)
import passage_tracker as PT
L='/home/daehyeok/projects/ad_carnext/logs/'
def rd(f,cols):
    with open(f) as h:
        r=csv.DictReader(h); return [[row[c] for c in cols] for row in r]
np.set_printoptions(precision=3,suppress=True,linewidth=180)
tot=[]
for run in (sys.argv[1:] if __name__=='__main__' else []):
    d=L+run+'_extracted/'
    lp=rd(d+'loc_pose.csv',['header.stamp','header.frame_id','pose.position.x','pose.position.y','pose.orientation.z','pose.orientation.w'])
    dr=rd(d+'drive.csv',['header.stamp','drive.steering_angle','drive.speed']); od=np.array(rd(d+'odom.csv',['header.stamp','twist.twist.linear.x']),float)
    P={round(float(r[0]),4):(float(r[2]),float(r[3]),2*math.atan2(float(r[4]),float(r[5])),r[1]=='map') for r in lp}
    C={round(float(r[0]),4):(float(r[1]),float(r[2])) for r in dr}
    ts=sorted(set(P)&set(C)); ts=np.array(ts); k=PT.PassageTracker(D+'/port/pass_v1.npz'); H=[]; t0=None; seg=0
    X=[]
    for i,t in enumerate(ts):
        x,y,yaw,ok=P[t]; v=float(np.interp(t,od[:,0],od[:,1])); pose=(x-.04*math.cos(yaw),y-.04*math.sin(yaw),yaw) if ok else None
        if t0 is not None:
            n=int(round((t-t0)/.025))
            if n>12 or n<0: k.x=None; k.uq=[0.]*16; k.vq=[0.]*3; seg+=1
            else:
                for _ in range(n-1): k.update(None,v); k.push(*last)
        k.update(pose,v)
        # forward prediction over the identified delay with the commands under way (as command() does)
        xx=k.x
        if xx is not None:
            dd=k.dhat; vq=k.vq[0]; pr=[xx]
            for j in range(6):
                q=max(dd-1-j,0.); a=int(q); f=q-a; xx=k.M.step(xx,k.uq[a]*(1-f)+k.uq[a+1]*f,vq); pr.append(xx)
            X.append((t,seg,pose if pose else (np.nan,)*3,v,k.x,pr[-1],k.dhat,k.J.copy(),C[t][0]/.5))
        last=(C[t][0]/.5,C[t][1]); k.push(*last); t0=t
    T=np.array([q[0] for q in X]); V=np.array([q[3] for q in X]); Z=np.array([q[2] for q in X],float); XE=np.array([q[4] for q in X]); PR=np.array([q[5] for q in X]); DH=np.array([q[6] for q in X]); U=np.array([q[8] for q in X])
    mv=V>1.5
    print(f'== {run}: {len(T)} scans, moving {mv.sum()*.025:.0f} s, delay estimate (steps of 25 ms): median {np.median(DH[mv]):.2f} p10 {np.percentile(DH[mv],10):.2f} p90 {np.percentile(DH[mv],90):.2f}  -> {np.median(DH[mv])*25:.0f} ms + servo; J curve {np.round(np.median(np.array([q[7] for q in X])[mv],0),2)}')
    # compare prediction (made at i) with the measured pose 6 steps later
    j=np.searchsorted(T,T+.150-.004); ok=(j<len(T)); ok[ok]&=np.abs(T[j[ok]]-T[ok]-.15)<.006
    i=np.nonzero(ok&mv)[0]; jj=j[i]; dx=Z[jj,0]-PR[i,0]; dy=Z[jj,1]-PR[i,1]; c,s=np.cos(PR[i,4]),np.sin(PR[i,4])
    lat=-s*dx+c*dy; lon=c*dx+s*dy; ya=np.degrees(PT.wrap(Z[jj,2]-PR[i,4])); g=np.isfinite(lat)
    i,lat,lon,ya=i[g],lat[g],lon[g],ya[g]; tr=np.abs(U[i])>.6; st=np.abs(U[i])<.15
    f=lambda q:'med %+.3f p50|.| %.3f p95|.| %.3f'%(np.median(q),np.median(np.abs(q)),np.percentile(np.abs(q),95))
    for nm,w in (('all',np.ones(len(i),bool)),('straight',st),('|steer|>0.6 left',tr&(U[i]>0)),('|steer|>0.6 right',tr&(U[i]<0))):
        if w.sum()>20: print(f'   150 ms prediction vs measured pose, {nm:18s} n {w.sum():5d}: lateral {f(lat[w])} m | along {f(lon[w])} m | yaw {f(ya[w])} deg')
    # yaw-rate level at lock: measured (0.2 s pose difference) / model estimate
    w=np.nonzero(tr)[0]
    tot.append(np.median(DH[mv]))
