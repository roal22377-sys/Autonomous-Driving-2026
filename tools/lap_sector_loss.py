# Sector times / slow points / 1 m speed profile per run on the 12/16 final map (Final1215L_l1207).
# Run on the car from ~/ros2_ws:  python3 tools/lap_sector_loss.py 1626 1631 1518   (reads ~/bags/run_1216_<run>_extracted/driving.csv)
import numpy as np, csv, math, sys
z=np.load("src/f1tenth/installation/maps_real/Final1215L_l1207.npz"); P=z["raceline"][:,:2]; RV=z["raceline_v"]
s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; L=s[-1]
F=lambda r,k_: float(r[k_]) if r.get(k_) else math.nan
SEC=[(0,4,"start straight"),(4,8.6,"hairpin entry"),(8.6,11,"hairpin exit"),(11,13.5,"S 1 (R)"),(13.5,17.3,"S 2 (L) / S exit"),(17.3,29,"long straight"),(29,33,"loop entry brake"),(33,37.9,"left loop"),(37.9,41.6,"loop exit"),(41.6,L,"last corner/finish")]
def laps_of(run):
    R=list(csv.DictReader(open(f"/home/jowonjun/bags/run_1216_{run}_extracted/driving.csv")))
    rows=[]
    for r in R:
        if r["mode"]!="auto": continue
        x,y=F(r,"loc_x"),F(r,"loc_y")
        if math.isnan(x): continue
        i=np.hypot(*(P-(x,y)).T).argmin()
        rows.append((F(r,"t"),s[i],F(r,"odom_speed"),F(r,"cmd_speed"),F(r,"cmd_steer"),float(r["loc_valid"] or 0),i,F(r,"agent_speed")))
    laps=[];cur=[]
    for q in rows:
        if cur and (q[1]<5 and cur[-1][1]>42 or q[0]-cur[-1][0]>1.0): laps.append(cur);cur=[]
        cur.append(q)
    laps.append(cur)
    return [np.array(l) for l in laps if len(l)>20 and l[0][1]<3 and l[-1][1]>45]
def sect_times(lp):
    t,ss=lp[:,0],lp[:,1]
    # monotone s for interpolation
    ss=np.maximum.accumulate(ss)
    out=[]
    for a,b,_ in SEC:
        ta=np.interp(a,ss,t); tb=np.interp(min(b,ss[-1]),ss,t); out.append(tb-ta)
    return out
allL={}
for run in sys.argv[1:]:
    ls=laps_of(run); allL[run]=ls
    print("== run",run,"full laps",len(ls),"times",[round(l[-1,0]-l[0,0],2) for l in ls])
    M=np.array([sect_times(l) for l in ls])
    print("%-22s %6s %6s %6s %7s %7s"%("sector","best","med","worst","vmin_med","vmax_med"))
    for k,(a,b,n) in enumerate(SEC):
        vmins=[];vmaxs=[]
        for l in ls:
            m=(l[:,1]>=a)&(l[:,1]<b)
            if m.any(): vmins.append(l[m,2].min()); vmaxs.append(l[m,2].max())
        print("%-22s %6.2f %6.2f %6.2f %7.2f %7.2f"%(f"{n} s{a:.1f}-{b:.1f}",M[:,k].min(),np.median(M[:,k]),M[:,k].max(),np.median(vmins),np.median(vmaxs)))
    print("sum best sectors %.2f"%M.min(0).sum())
    # slow points: speed < 1.3 m/s anywhere in a full lap
    for li,l in enumerate(ls):
        m=l[:,2]<1.3
        if m.any():
            idx=np.where(m)[0]; print("  lap%d slow<1.3: s %.1f-%.1f vmin %.2f cmd@vmin %.2f steer %.2f dur %.2fs"%(li,l[idx[0],1],l[idx[-1],1],l[idx,2].min(),l[idx[l[idx,2].argmin()],3],l[idx[l[idx,2].argmin()],4],l[idx[-1],0]-l[idx[0],0]))
# speed profile by 0.5 m bins, median across laps, vs raceline_v
print("\n== speed profile (median odom v / cmd v) per 1 m, runs", list(allL))
for b in np.arange(0,L,1.0):
    line="s%4.1f rl_v %.1f |"%(b,RV[(s>=b)&(s<b+1)].mean())
    for run,ls in allL.items():
        v=[];c=[];st=[]
        for l in ls:
            m=(l[:,1]>=b)&(l[:,1]<b+1)
            if m.any(): v.append(l[m,2].mean()); c.append(l[m,3].mean()); st.append(np.abs(l[m,4]).mean())
        line+=" %s v%.2f c%.2f |st|%.2f |"%(run,np.median(v),np.median(c),np.median(st)) if v else " - |"
    print(line)
