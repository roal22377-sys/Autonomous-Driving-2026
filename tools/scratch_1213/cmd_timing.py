import sys, numpy as np, pandas as pd
d=sys.argv[1]
sc=pd.read_csv(f'{d}/scan.csv',usecols=['t','header.stamp'])
off=np.median(sc['header.stamp']-sc['t'])          # wall = t + off (scan arrival ~= stamp)
dr=pd.read_csv(f'{d}/drive.csv',usecols=['t','header.stamp','drive.speed'])
dv=pd.read_csv(f'{d}/driving.csv',usecols=['t','mode','odom_speed','loc_valid'])
dr['lat']=(dr['t']+off-dr['header.stamp'])*1000      # scan stamp -> command recorded [ms]
t0=dr.t.iloc[0]; T=dr.t.iloc[-1]-t0
print(d.split('/')[-1], f'{T:.0f}s of commands, n={len(dr)}')
print(' window   cmd_Hz  dt_p50 dt_p99 dt_max  lat_p50 lat_p99  scan_Hz  mean_speed')
for a in np.arange(0,T,30):
    m=(dr.t>=t0+a)&(dr.t<t0+a+30); x=dr[m]
    if len(x)<20: continue
    dt=np.diff(x.t)*1000
    s=sc[(sc.t>=t0+a)&(sc.t<t0+a+30)]
    v=dv[(dv.t>=t0+a)&(dv.t<t0+a+30)].odom_speed.astype(float).abs()
    print(f'{a:4.0f}-{a+30:<4.0f} {len(x)/30:6.1f} {np.median(dt):6.1f} {np.percentile(dt,99):6.1f} {dt.max():6.0f}  {x.lat.median():7.1f} {np.percentile(x.lat,99):7.1f}  {len(s)/30:6.1f}  {v.mean():5.2f}')
