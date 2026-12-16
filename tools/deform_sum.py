#!/usr/bin/env python3
'''
(12/17) summary of the deformed-track suite (tools/deform_suite.sh): one row per variant from the agent_sim_h2h solo logs
(<tag>.log) and traces (<tag>_solo.npz + per-run node h2h CSV <tag>_solo_h2h_run<r>.csv):
  laps (flying mean), contact / crash runs, H2H false reactions in SOLO (phantom cap events / time / speed drop, steps with a
  confirmed track, non-GB time, STOP rows), PF pose error vs the simulator's truth (p50 / p95 / max, metres), the longest launch
  delay (standing start -> moving; the start clearance gate holds up to 15 s on an unmapped return ahead).

  python tools/deform_sum.py OUT_DIR [tag_prefix=d_]
'''
import ast, glob, os, re, sys
import numpy as np


def runs_of(log):
    out = []
    for ln in open(log, errors='replace'):
        m = re.match(r'\[(\S+) (\S+) run (\d+)\] (.*)$', ln.strip())
        if not m:
            continue
        txt = m.group(4)
        r = {'scenario': m.group(2)}
        for k in ('contact', 'crash', 'success'):
            q = re.search(rf'\b{k} (True|False)', txt)
            r[k] = q is not None and q.group(1) == 'True'
        q = re.search(r'lap_times \[([^\]]*)\]', txt)
        r['laps'] = [float(x) for x in q.group(1).split(',') if x.strip()] if q else []
        for k in ('phantom_n', 'phantom_t', 'phantom_max_speed_drop', 'solo_tracks_steps', 'solo_nonGB_t', 't_capped', 't_TRAIL'):
            q = re.search(rf'\b{k} ([-0-9.]+)', txt)
            r[k] = float(q.group(1)) if q else 0.0
        out.append(r)
    return out


def pose_err(d, tag, sc='solo'):
    '''node pose (h2h CSV pose_x / pose_y at the scan stamp) vs the simulator's true pose (trace x / y at the same time)'''
    try:
        import pandas as pd
        z = np.load(os.path.join(d, f'{tag}_{sc}.npz'))
    except Exception:
        return None
    errs, stops, holds = [], 0, []
    for k in z.files:
        r = int(k.replace('run', ''))
        f = os.path.join(d, f'{tag}_{sc}_h2h_run{r}.csv')
        if not os.path.exists(f):
            continue
        H = pd.read_csv(f, usecols=lambda c: c in ('t', 'valid', 'pose_x', 'pose_y', 'reason', 'v_cap', 'mode', 'ego_v'))
        if 'ego_v' in H.columns and len(H):
            mv_ = H.t[H.ego_v.fillna(0) > 0.3]                   # launch delay: first row moving > 0.3 m/s after the first row
            holds.append(float(mv_.iloc[0] - H.t.iloc[0]) if len(mv_) else float('inf'))
        T = z[k]
        tt, xx, yy = T[:, 0], T[:, 1], T[:, 2]
        H = H[(H.valid > 0) & np.isfinite(H.pose_x)]
        if not len(H):
            continue
        best = None
        for off in np.arange(-0.5, 3.01, 0.025):              # trace t = sim t - t_start: find the start offset
            e = np.hypot(np.interp(H.t - off, tt, xx) - H.pose_x, np.interp(H.t - off, tt, yy) - H.pose_y)
            m_ = float(np.median(e))
            if best is None or m_ < best[0]:
                best = (m_, off, e)
        errs.append(np.asarray(best[2]))
        if 'v_cap' in H.columns:
            stops += int(((H.v_cap.fillna(99) <= 0.05)).sum())
    if not errs:
        return None
    e = np.concatenate(errs)
    return float(np.median(e)), float(np.percentile(e, 95)), float(e.max()), stops, (max(holds) if holds else float('nan'))


def main():
    d = sys.argv[1]
    pre = sys.argv[2] if len(sys.argv) > 2 else 'd_'
    rows = []
    for log in sorted(glob.glob(os.path.join(d, f'{pre}*.log'))):
        tag = os.path.basename(log)[:-4]
        R = runs_of(log)
        if not R:
            continue
        al = [x for r in R for x in r['laps']]
        fl = [x for x in al if x >= 0.8 * np.median(al)] if al else []     # (a partial last lap is listed too: dropped)
        pe = pose_err(d, tag, R[0]['scenario'])
        rows.append((tag[len(pre):], len(R), np.mean(fl) if fl else float('nan'), sum(r['contact'] for r in R), sum(r['crash'] for r in R),
                     sum(r['phantom_n'] for r in R), sum(r['phantom_t'] for r in R), max(r['phantom_max_speed_drop'] for r in R),
                     sum(r['solo_tracks_steps'] for r in R), sum(r['solo_nonGB_t'] for r in R), pe))
    print('| variant | runs | lap (all full laps) | contact | crash | phantom cap n / s / max speed drop | track steps | non-GB s | STOP rows | '
          'pose err p50 / p95 / max | launch delay max s |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    for v, n, lap, c, cr, pn, pt, pd_, ts, ng, pe in rows:
        pes = '-' if pe is None else f'{pe[0]:.3f} / {pe[1]:.3f} / {pe[2]:.2f}'
        st = '-' if pe is None else str(pe[3])
        hd = '-' if pe is None else f'{pe[4]:.1f}'
        print(f'| {v} | {n} | {lap:.3f} | {c} | {cr} | {int(pn)} / {pt:.2f} / {pd_:.2f} | {int(ts)} | {ng:.2f} | {st} | {pes} | {hd} |')


if __name__ == '__main__':
    main()
