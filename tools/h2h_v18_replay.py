'''(12/17 v18) car-log H2H replay: detect -> track -> plan on the car's own scans and poses, the node's STOP latch / move hold emulated.
usage: h2h_v18_replay.py RUN_DIR H2H_YAML NODE_YAML [sec.key=val ...]
Uses the planner of the worktree this file is in (env PH_SRC=<worktree>/src/f1tenth: another tree).
env PH_ROWS=out.csv one row per plan step; PH_COURSE=course.npz (default maps_real/Final1216L_l1207.npz);
    PH_DETS=out.csv every raw detection; PH_TW="t0:t1" prints the tracks within 9 m ahead at each plan step in that log time.
poses: the car's logged detection pose (h2h csv det_x/det_y/det_yaw minus the logged alignment) where that scan was detected on the
car, else the logged localization (driving.csv loc_*) interpolated; elsewhere every 2nd scan (20 Hz), a plan step after each.
Run with OMP_NUM_THREADS=1. Replaces the scratch copies h2h_v18_replay_local.py / v18_pipe*.py (lost with /tmp 12/17 09:12).'''
import sys, os, glob, numpy as np, pandas as pd
SRC = os.environ.get('PH_SRC') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'f1tenth')
sys.path.insert(0, SRC)
from utils.h2h.planner import H2H, load_cfg
from utils.preview import TrackPreview, DEFAULT
run, yml, nyml = sys.argv[1], sys.argv[2], sys.argv[3]
import yaml as _y
NP = _y.safe_load(open(nyml))['agent_node']['ros__parameters']
cfg = load_cfg(yml); cfg['detect']['process'] = False
for kv in sys.argv[4:]:
    k, v = kv.split('='); b, kk = k.split('.'); cfg[b][kk] = (type(cfg[b][kk])(float(v)) if not isinstance(cfg[b][kk], (tuple, list)) else eval(v)) if kk in cfg[b] and cfg[b][kk] is not None else eval(v)
CN = os.environ.get('PH_COURSE') or os.path.join(SRC, 'installation', 'maps_real', 'Final1216L_l1207.npz')
pl = H2H(CN, mode='active', cfg=cfg, laser_x=0.13)
tp = TrackPreview(np.load(CN)['raceline'], DEFAULT)
z = np.load(os.path.join(run, 'scan.npz')); st = z['stamp']; R = z['ranges']; a = float(z['angle_min']) + np.arange(R.shape[1]) * float(z['angle_increment'])
h = pd.read_csv(glob.glob(os.path.join(run, 'h2h_*.csv'))[0])
hd = h[h.det_stamp.notna() & h.det_x.notna()].drop_duplicates('det_stamp')
dpose = {round(float(r.det_stamp), 4): r for _, r in hd.iterrows()}
d = pd.read_csv(os.path.join(run, 'driving.csv'))
# bag-relative t (driving.csv / scan.npz 't') vs ROS stamp: scan.npz has both
off = float(np.median(z['stamp'] - z['t']))
dv = d[(d.loc_valid == 1) & d.loc_x.notna()]
yaw_u = np.unwrap(dv.loc_yaw.values)
auto = d[d['mode'] == 'auto']
t_a0, t_a1 = (auto.t.min(), auto.t.max()) if len(auto) else (d.t.min(), d.t.max())

SB, GA, GT = float(NP.get('h2h_stop_below', 0) or 0), float(NP.get('h2h_go_above', 0) or 0), float(NP.get('h2h_go_time', 0.25) or 0.25)
MH, MD, MG = float(NP.get('h2h_move_hold', 0) or 0), float(NP.get('h2h_move_decel', 2.5)), float(NP.get('h2h_move_hard_gap', 0.8))
NCM = float(NP.get('h2h_stop_nocap_max', 1.0) or 0)
E = dict(prev=None, stopped=False, go=None, ft=-1e9, nc=None, t=None)
def emulate(ts, cap, follow_on, cg, mode, cbk=None, cbv=0.0):
    dt = min(max(ts - (E['t'] if E['t'] is not None else ts), 0.0), 0.1); E['t'] = ts
    if cap is None:
        E['prev'] = None
        if E['stopped']:
            E['nc'] = E['nc'] or ts
            if NCM > 0 and ts - E['nc'] > NCM:
                E['stopped'], E['go'], E['nc'] = False, None, None
            elif mode == 'GB':
                E['go'] = E['go'] or ts
                if ts - E['go'] >= GT:
                    E['stopped'] = False
            else:
                E['go'] = None
        return 0.0 if E['stopped'] else None
    E['nc'] = None
    vc, prev = float(cap), E['prev']
    if follow_on:
        E['ft'] = ts
    from utils.h2h.state_machine import trailing_speed as _ts
    MODE2 = os.environ.get('MH2') == '1'
    if MODE2:
        rss0 = _ts(cg, 0.0, True, dict(pl.sm.cfg, stop_below=0.0)) if cg < 9 else 9.0
        mv = MH > 0 and not follow_on and ts - E['ft'] < MH and prev is not None and cg >= MG and vc < prev and rss0 > 0.3
    else:
        mv = MH > 0 and not follow_on and ts - E['ft'] < MH and prev is not None and cg >= MG and vc < prev and cbk not in (None, 'static') and float(cbv) > 0.5
    if mv:
        vc = max(vc, min(prev - MD * dt, rss0) if MODE2 else prev - MD * dt); E['stopped'], E['go'] = vc <= 0.0, None
    elif follow_on:
        E['stopped'], E['go'] = vc <= 0.0, None
    elif SB > 0:
        if vc < SB:
            E['stopped'], E['go'] = True, None
        elif E['stopped']:
            if vc >= GA:
                E['go'] = E['go'] or ts
                if ts - E['go'] >= GT:
                    E['stopped'] = False
            else:
                E['go'] = None
    if E['stopped']:
        vc = 0.0
    E['prev'] = vc
    return vc
TW = tuple(float(x) for x in os.environ['PH_TW'].split(':')) if os.environ.get('PH_TW') else None
rows, dets = [], []
i_hint = None
n_logged = 0
dkeys = np.array(sorted(dpose.keys()))
for k in range(len(st)):
    tb = float(z['t'][k])
    if tb < t_a0 or tb > t_a1:
        continue
    key = round(float(st[k]), 4)
    r = dpose.get(key)
    if r is None:                     # not detected on the car: only every 2nd scan away from the car's own detections (+-0.06 s)
        jj = np.searchsorted(dkeys, key)
        near = any(0 <= q < len(dkeys) and abs(dkeys[q] - key) < 0.06 for q in (jj - 1, jj))
        if near or k % 2:
            continue
    if r is not None:
        y0 = float(r.det_yaw - (r.align_dth if np.isfinite(r.align_dth) else 0.0))
        lx = float(r.det_x - (r.align_dx if np.isfinite(r.align_dx) else 0.0)); ly = float(r.det_y - (r.align_dy if np.isfinite(r.align_dy) else 0.0))
        pose = (lx - 0.13 * np.cos(y0), ly - 0.13 * np.sin(y0), y0); n_logged += 1
    else:
        j = np.searchsorted(dv.t.values, tb)
        if j <= 0 or j >= len(dv) or dv.t.values[j] - dv.t.values[j - 1] > 0.3:
            continue
        pose = (float(np.interp(tb, dv.t, dv.loc_x)), float(np.interp(tb, dv.t, dv.loc_y)), float(np.interp(tb, dv.t, yaw_u)))
    v = float(np.interp(tb, d.t, d.odom_speed.fillna(0)))
    ts = float(st[k])
    pl.detect(R[k].astype(float), a, pose, ts)
    if os.environ.get('PH_DETS'):
        for o_ in (pl.last_det or {}).get('obs', []):
            dets.append((tb,) + tuple(float(q) for q in o_[:7]) + (float(pose[0]), float(pose[1]), float(pose[2]), v))
    i_hint = tp.project(pose[0], pose[1], i_hint)
    feat = tp.features(pose[0], pose[1], pose[2], hint=i_hint)
    pl.step(feat, tp, i_hint, pose, v, ts + 0.01)
    res = pl.res or {}
    tg = (pl.row or {})
    if TW and TW[0] <= tb <= TW[1]:
        se_ = tg.get('ego_s', np.nan)
        for tr in pl.trk.tracks:
            g_ = float(pl.lf.gap(tr.x[0], se_)) if se_ is not None and np.isfinite(se_) else np.nan
            if -1 < g_ < 9:
                print(f'{tb:7.2f} s_e {se_:5.1f} d_e {tg.get("ego_d", np.nan):+5.2f} v {v:4.2f} id {tr.id:4d} age {ts + 0.01 - tr.t_first:4.2f} n {tr.n:3d} cons {tr.consec:2d} conf {int(tr.confirmed)} '
                      f'st {tr.static} vis {int(tr.visible)} size {tr.size:4.2f} s {tr.x[0]:5.1f} d {tr.x[2]:+5.2f} gap {g_:4.1f} cap {pl.v_cap}', flush=True)
    cb_ = res.get('cap_by') or {}
    out_ = emulate(ts, pl.v_cap, bool(getattr(pl, 'follow_on', False)), float(cb_.get('gap', 9.0)), res.get('mode'), cb_.get('kind') if cb_ else None, float(cb_.get('vs', 0.0)) if cb_ else 0.0)
    rows.append(dict(t=tb, cbk=cb_.get('kind'), cbv=cb_.get('vs'), cbg=cb_.get('ghost'), vtr=res.get('v_trail'), out=out_, gap=cb_.get('gap'), fvs=getattr(pl, 'f_vs', None), fon=bool(getattr(pl, 'follow_on', False)), cid=cb_.get('id'), ovs=cb_.get('vs'), s=tg.get('ego_s'), v=v, cap=pl.v_cap, kind=tg.get('opp_kind'), opp_s=tg.get('opp_s'), opp_d=tg.get('opp_d'),
                     mode=res.get('mode'), reason=res.get('reason'), ntr=len(pl.trk.tracks), path=int(res.get('path') is not None), ego_d=tg.get('ego_d'),
                     sd=getattr(pl, 'sd_cap', None), sdid=(getattr(pl, 'sd', None) or {}).get('id'), sdg=(getattr(pl, 'sd', None) or {}).get('gap')))
D = pd.DataFrame(rows)
D.to_csv(os.environ.get('PH_ROWS', '/dev/null'), index=False)
print(f"{os.path.basename(run)} {os.path.basename(yml)}: steps {len(D)}, cap rows {int(D.cap.notna().sum())}")
if os.environ.get('PH_DETS'):
    pd.DataFrame(dets, columns=['t', 'x', 'y', 'size', 'npts', 'rng', 'edt', 'th', 'px', 'py', 'pyaw', 'v']).to_csv(os.environ['PH_DETS'], index=False)
