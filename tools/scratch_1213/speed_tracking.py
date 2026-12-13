import sys, numpy as np, pandas as pd
d=sys.argv[1]
v=pd.read_csv(f'{d}/driving.csv',usecols=['t','mode','cmd_speed','odom_speed','motor_current','loc_valid'])
v=v[v['mode'].astype(str).str.contains('auto|agent',case=False)].dropna(subset=['cmd_speed','odom_speed'])
v['err']=v.cmd_speed-v.odom_speed
t0=v.t.iloc[0]; T=v.t.iloc[-1]-t0
print(d.split('/')[-1]); print(' window  speed  |err|  err_when_cmd<2  slow<1.2m/s_%  loc_ok%  |I|p99')
for a in np.arange(0,T,30):
    x=v[(v.t>=t0+a)&(v.t<t0+a+30)]
    if len(x)<50: continue
    lo=x[x.cmd_speed<2]
    print(f'{a:4.0f}  {x.odom_speed.mean():5.2f}  {x.err.abs().mean():5.2f}   {lo.err.mean() if len(lo) else float("nan"):6.2f}         {100*(x.odom_speed<1.2).mean():5.1f}       {100*x.loc_valid.astype(float).mean():5.1f}   {np.percentile(x.motor_current.abs(),99):5.0f}')
