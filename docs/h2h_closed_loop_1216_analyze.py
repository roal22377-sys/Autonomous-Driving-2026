'''refined metrics over the agent_sim_h2h outputs (json + npz) -> markdown tables'''
import json, sys, glob, os
import numpy as np
COLS = ('t x y v s gap o_v o_x o_y cmd_v cmd_steer mode v_cap act_before act_after trk_vs trk_gap opp_id n_tracks contact '
        'laps trk_d o_d ego_d').split()
c = {k: i for i, k in enumerate(COLS)}
D = sys.argv[1]
rows = []
for jf in sorted(glob.glob(D + '/*.json')):
    tag = os.path.basename(jf)[:-5]
    R = json.load(open(jf)); Z = np.load(jf[:-5] + '.npz')
    n = len(R)
    ok = [r for r in R if 'error' not in r]
    # reclassify crashes from the traces: footprints touching at the last pre-reset row = contact (the old tool missed contact at done)
    for i, r in enumerate(ok):
        T = Z[f'run{i}'] if f'run{i}' in Z else None
        if r.get('crash') and T is not None and len(T) > 3:
            x = T[-2]
            if np.isfinite(x[c['gap']]) and abs(x[c['gap']]) < 0.75 and np.isfinite(x[c['o_d']]) and abs(x[c['ego_d']] - x[c['o_d']]) < 0.35:
                r['contact'] = True
                r['contact_kind'] = r.get('contact_kind') or ('rear-end (ours)' if x[c['gap']] > 0.3 else ('side' if x[c['gap']] > -0.3 else 'hit from behind'))
    crash = [r for r in ok if r.get('crash') and not r.get('contact')]
    cont = [r for r in ok if r.get('contact')]
    succ = sum(1 for r in ok if r.get('success'))
    laps = [x for r in ok for x in r.get('lap_times', [])[:-1] if 9 < x < 20] or [x for r in ok for x in r.get('lap_times', []) if 9 < x < 20]
    tt = lambda k: np.mean([r.get(k, 0) for r in ok])
    # refined phantom from traces (drop the last 2 rows = auto-reset)
    ph_n = ph_t = early_t = 0.0; ph_drop = 0.0; ph_vdrop = 0.0; first = []
    for i, r in enumerate(ok):
        T = Z[f'run{i}'] if f'run{i}' in Z else None
        if T is None or len(T) < 5:
            continue
        T = T[:-2]
        cap = T[:, c['act_after']] < T[:, c['act_before']] - 0.05
        g = T[:, c['gap']]
        near = np.isfinite(g) & (g > -1.0) & (g < 8.5)
        ph = cap & ~near
        early = cap & np.isfinite(g) & (g >= 6.0) & (g < 8.5)
        ph_t += ph.sum() * 0.025; early_t += early.sum() * 0.025
        e = np.diff(np.r_[0, ph.astype(int)]) == 1
        ph_n += e.sum()
        if ph.any():
            ph_drop = max(ph_drop, float(np.max((T[:, c['act_before']] - T[:, c['act_after']])[ph])))
        # first detection: first row with a target
        j = np.where(T[:, c['opp_id']] >= 0)[0]
        if len(j):
            j = j[:10]
            first.append((float(np.nanmean(T[j, c['trk_vs']] - T[j, c['o_v']])), float(np.nanmean(T[j, c['trk_gap']] - T[j, c['gap']])),
                          float(T[j[0], c['gap']]), float(np.nanmin(T[j, c['v_cap']])) if np.isfinite(T[j, c['v_cap']]).any() else np.nan,
                          float(T[j[0], c['v']])))
    ap = []
    for i, r in enumerate(ok):          # approach to a car on the upper straight, contiguous segments only
        T = Z[f'run{i}'] if f'run{i}' in Z else None
        if T is None or len(T) < 10:
            continue
        T = T[:-2]
        s_, g_ = T[:, c['s']], T[:, c['gap']]
        m = (s_ >= 16.9) & (s_ <= 29.3) & np.isfinite(g_) & (g_ > 0) & (g_ < 10.0)
        idx = np.where(m)[0]
        if len(idx) < 8:
            continue
        segs = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
        for sg in segs:
            if len(sg) < 8:
                continue
            cv = T[sg, c['cmd_v']]; vv = np.convolve(T[sg, c['v']], np.ones(4) / 4, 'valid')
            dc = -np.diff(cv) / 0.025; dv = -np.diff(vv) / 0.025
            ap.append(dict(cmd_decel_max=float(dc.max()), speed_decel_max=float(dv.max()) if len(dv) else 0.0,
                           v_in=float(T[sg[0], c['v']]), v_min=float(T[sg, c['v']].min()), steps_hard=int(np.sum(dc > 4.0))))
    rows.append(dict(tag=tag, runs=n, success=succ, wall=len(crash), contact=len(cont),
                     contact_kinds=','.join(sorted(set(r.get('contact_kind', '') for r in cont))),
                     wall_s=','.join(f"{r['wall_crash_s']}" for r in crash),
                     wall_mode=','.join(str(r.get('wall_crash_mode')) for r in crash),
                     wall_v=','.join(f"{r.get('wall_crash_v')}" for r in crash),
                     lap=round(float(np.median(laps)), 2) if laps else None, t_trail=round(tt('t_TRAIL'), 1), t_ot=round(tt('t_OT'), 2),
                     passes=sum(r.get('passes', 0) for r in ok), min_gap=round(min([r['min_gap_ahead'] for r in ok if r.get('min_gap_ahead') is not None], default=np.nan), 2),
                     phantom_n=int(ph_n), phantom_t=round(ph_t, 2), phantom_maxdrop=round(ph_drop, 2), early_cap_t=round(early_t, 2),
                     first_dv=round(float(np.mean([f[0] for f in first])), 2) if first else None,
                     first_dgap=round(float(np.mean([f[1] for f in first])), 2) if first else None,
                     first_gap=round(float(np.mean([f[2] for f in first])), 1) if first else None,
                     approach_cmd_decel=round(float(np.max([a['cmd_decel_max'] for a in ap])), 1) if ap else None,
                     approach_speed_decel=round(float(np.max([a['speed_decel_max'] for a in ap])), 1) if ap else None,
                     approach_n=len(ap), approach_hard_steps=int(sum(a_['steps_hard'] for a_ in ap)) if ap else 0, solo_track_steps=sum(r.get('solo_tracks_steps', 0) for r in ok)))
keys = list(rows[0].keys()) if rows else []
print('| ' + ' | '.join(keys) + ' |'); print('|' + '---|' * len(keys))
for r in rows:
    print('| ' + ' | '.join('' if r[k] is None else str(r[k]) for k in keys) + ' |')

# static obstacle detail: offset of the obstacle vs what the stack did
print()
for jf in sorted(glob.glob(D + '/*static*.json')):
    R = json.load(open(jf)); Z = np.load(jf[:-5] + '.npz')
    print('##', os.path.basename(jf))
    for i, r in enumerate(R):
        if f'run{i}' not in Z:
            continue
        T = Z[f'run{i}'][:-2] if len(Z[f'run{i}']) > 3 else Z[f'run{i}']
        od = T[:, c['o_d']]; od = od[np.isfinite(od)]
        g = T[:, c['gap']]
        tracked = np.any(T[:, c['opp_id']] >= 0)
        pas = r.get('passes', 0)
        out = 'contact' if r.get('contact') else ('wall' if r.get('crash') else ('waits' if r.get('t_TRAIL', 0) > 20 else ('ok' if r.get('success') else 'timeout')))
        print(f"  run {i}: obstacle offset {od[0] if len(od) else float('nan'):+.2f} m | tracked {int(tracked)} | TRAIL {r.get('t_TRAIL')} s OT {r.get('t_OT')} s | passes {pas} | min gap {r.get('min_gap_ahead')} | {out} | reasons {r.get('trail_reasons_all')}")
