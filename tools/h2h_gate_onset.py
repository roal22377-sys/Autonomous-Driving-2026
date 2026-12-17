'''real-object cap onset of replay TAG vs the v18q reference (run by tools/h2h_gate.sh; cwd = the rows folder)'''
import pandas as pd, numpy as np, sys
# real-object onset vs build 70/74 H2H (q_ = v18q) for logs with real objects; prints delay stats and the 0537 key boxes
tags=sys.argv[1:]
for tg in tags:
    allD=[]; lost=[]
    for L in ('0537','0458','0403','0024','0720'):
        try: B=pd.read_csv(f'{tg}_{L}.csv')
        except FileNotFoundError: continue
        A=pd.read_csv(f'q_{L}.csv'); a=A[A.cap.notna()].copy(); b=B[B.cap.notna()]
        a['ep']=(a.t.diff()>0.6).cumsum()
        for e,g in a.groupby('ep'):
            t0=g.t.min(); bb=b[(b.t>=t0-0.6)&(b.t<=g.t.max()+0.3)]
            if L in ('0720',) and t0<247: continue
            if len(bb): allD.append(bb.t.iloc[0]-t0)
            else: lost.append(f'{L}@{t0:.1f}(rows {len(g)}, gap {g.gap.iloc[0]:.1f})')
    d=np.array(allD)
    print(f'{tg}: kept {len(d)} median {np.median(d):+.2f} p90 {np.percentile(d,90):+.2f} max {d.max():+.2f} lost {len(lost)} {lost}')
    B=pd.read_csv(f'{tg}_0537.csv'); c=B[B.cap.notna()]
    print('   0537 key:', ' | '.join(f'{t0}: ' + (lambda w: f'{w.t.iloc[0]-t0:+.2f}s gap {w.gap.iloc[0]:.2f}' if len(w) else 'none')(c[(c.t>=t0-0.6)&(c.t<=t0+1.5)]) for t0 in (173.28,233.25,261.59,136.69)))
