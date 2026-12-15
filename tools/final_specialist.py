#!/usr/bin/env python3
# (12/15 19:05, debate r96/r97) committed copy; tested end-to-end on Qualify1215f (variants need --min_half 0.32 on narrow courses)
'''12/15 evening (19:25: default = OVERFIT, r98/r99: 100 % course family = 80 copies + 40 course-line + 40 own-line variants, shift 0.03-0.10 m): final-course SPECIALIST training set (as qspec14s for Qualify1214, debate r96/r97).
usage: make_spec.py NAME [--n_o 40] [--n_v 40] [--n_hold 8] [--copies 67] [--tag FIN] [--out DIR] [--base qspec14s] [--keep_q14 0]
needs: race_day.py NAME already run (maps_real/NAME.npz + NAME_l1207.npz on the car checkout).
builds: DIR/train_root/maps_real = base set without its Q14* files (unless --keep_q14) + TAGF (copies of NAME_l1207) + TAGO (wall-shift
variants with the course line) + TAGV (variants with their own MLTS 1207 line); DIR/eval_root = base eval_root; DIR/../<tag>shift = held-out
variants (course line) for the SHIFT gate; carset gets NAME_l1207(_rev).'''
import argparse, glob, os, shutil, subprocess, sys, numpy as np, json
CN='/home/daehyeok/projects/ad_carnext'; I=f'{CN}/src/f1tenth/installation/maps_real'
D5='/home/daehyeok/projects/ad_5090/handoff_5090/data'
MLTS_REPO=os.path.expanduser('~/projects/raceline_ext/wt1201'); MLTS_PY=os.path.expanduser('~/venv/mlts/bin/python')
ap=argparse.ArgumentParser(); ap.add_argument('name'); ap.add_argument('--n_o',type=int,default=40); ap.add_argument('--n_v',type=int,default=40)
ap.add_argument('--n_hold',type=int,default=8); ap.add_argument('--copies',type=int,default=80); ap.add_argument('--tag',default='FIN')
ap.add_argument('--out',default=None); ap.add_argument('--base',default='qspec14s'); ap.add_argument('--keep_q14',type=int,default=0)
ap.add_argument('--workers',type=int,default=6); ap.add_argument('--seed',type=int,default=0)
ap.add_argument('--only',type=int,default=1,help='(12/15 user: overfit) 1 = ONLY the course family (no base courses)')
ap.add_argument('--shift',type=float,nargs=2,default=(0.03,0.10))
ap.add_argument('--min_half',type=float,default=0.32)
ap.add_argument('--line',default=None,help='race line npz to use (default maps_real/NAME_l1207.npz)')
a=ap.parse_args()
out=a.out or f'{D5}/qspec_{a.name}'; tmp=out+'_work'; os.makedirs(tmp,exist_ok=True)
line=dict(np.load(a.line or f'{I}/{a.name}_l1207.npz',allow_pickle=True))
# 1) wall-shift variants of the course (forward), O + V + held-out
n_all=a.n_o+a.n_v+a.n_hold
vd=f'{tmp}/variants'
if not glob.glob(f'{vd}/*v*.npz'):
    subprocess.check_call([sys.executable, f'{CN}/tools/real_variants.py', f'{I}/{a.name}.npz','--n',str(n_all),'--out',vd,'--seed',str(a.seed),'--min_half',str(a.min_half),'--shift',str(a.shift[0]),str(a.shift[1])])
V=sorted(f for f in glob.glob(f'{vd}/{a.name}v*.npz') if not f.endswith('_rev.npz'))
assert len(V)>=n_all, (len(V), n_all)
def relined(src, dst):
    d=dict(np.load(src,allow_pickle=True)); d['raceline'],d['raceline_v'],d['raceline_source']=line['raceline'],line['raceline_v'],np.array('course_l1207'); np.savez(dst,**d)
# 2) own MLTS lines for the V variants (1207 settings, clearance 0.35 -> 0.30)
ls=dict(a_lat=7.0,kmax_left=1.16,kmax_right=1.05,check_left=1.22,check_right=1.10,a_acc=4.3,a_brake=4.5)
vv=V[a.n_o:a.n_o+a.n_v]; md=f'{tmp}/mlts'; os.makedirs(md,exist_ok=True)
todo=[f for f in vv if not os.path.exists(f'{md}/c35/{os.path.basename(f)}')]
procs=[]
def launch(f,c):
    od=f'{md}/c{int(c*100)}'; os.makedirs(od,exist_ok=True)
    cmd=[MLTS_PY,f'{MLTS_REPO}/tools/mlts_raceline.py',f,'--out',od,'--clearance',str(c)]+sum([[f'--{k}',str(v)] for k,v in ls.items()],[])+['--workers','1']
    return subprocess.Popen(cmd,cwd=MLTS_REPO,stdout=open(f'{od}/{os.path.basename(f)}.log','w'),stderr=subprocess.STDOUT)
import time
q=list(todo)
while q or procs:
    while q and len(procs)<a.workers: f=q.pop(0); procs.append((f,launch(f,0.35)))
    time.sleep(2); procs=[(f,p) for f,p in procs if p.poll() is None]
ok_v=[]
for f in vv:
    g=f'{md}/c35/{os.path.basename(f)}'
    if os.path.exists(g) and str(np.load(g,allow_pickle=True).get('raceline_source',''))=='mlts_1203': ok_v.append(g)
print(f'own-line MLTS ok {len(ok_v)}/{len(vv)}')
# 3) assemble
B=f'{D5}/{a.base}'
if os.path.exists(out): shutil.rmtree(out)
os.makedirs(f'{out}/train_root/maps_real')
for f in glob.glob(f'{B}/train_root/maps_real/*.npz'):
    b=os.path.basename(f)
    if a.only: continue
    if b.startswith('Q14') and not a.keep_q14: continue
    os.link(f,f'{out}/train_root/maps_real/{b}')
for sub in os.listdir(f'{B}/train_root'):
    if sub!='maps_real': os.symlink(f'{B}/train_root/{sub}',f'{out}/train_root/{sub}')
os.symlink(f'{B}/eval_root',f'{out}/eval_root')
T=f'{out}/train_root/maps_real'
for k in range(a.copies): shutil.copy(a.line or f'{I}/{a.name}_l1207.npz',f'{T}/{a.tag}F{k:02d}.npz')
for k,f in enumerate(V[:a.n_o]): relined(f,f'{T}/{a.tag}O{k:02d}.npz')
for k,g in enumerate(ok_v): shutil.copy(g,f'{T}/{a.tag}V{k:02d}.npz')
hd=f'{D5}/{a.tag.lower()}shift/maps_real'; os.makedirs(hd,exist_ok=True)
for k,f in enumerate(V[a.n_o+a.n_v:n_all]): relined(f,f'{hd}/{a.name}v{40+k}o.npz')
for s in ('','_rev'):
    if os.path.exists(f'{I}/{a.name}_l1207{s}.npz'): shutil.copy(f'{I}/{a.name}_l1207{s}.npz',f'{D5}/carset/maps_real/')
n=len(glob.glob(f'{T}/*.npz')); nf=len(glob.glob(f'{T}/{a.tag}*.npz'))
print(json.dumps(dict(out=out,train_files=n,course_family=nf,share=round(nf/n,3),held_out=hd,carset=f'{D5}/carset/maps_real/{a.name}_l1207.npz')))
