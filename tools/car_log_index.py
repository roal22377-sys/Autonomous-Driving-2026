#!/usr/bin/env python3
"""Index of car runs for the training PCs (lab PC, RTX 5090).

Every run pushed from the car PC gets logs/run_MMDD_HHMM_extracted/run_meta.json
(model, config, checkpoint, car commit, user notes, labels). This script reads
those files, adds lap times, VESC faults, battery and hairpin numbers computed
from the log, and writes:

  logs/CAR_LOG_INDEX.json   one entry per run, machine-readable
  logs/CAR_LOG_INDEX.md     the same as a table

Training PCs: `git pull`, read CAR_LOG_INDEX.json, and take every run whose
`run` is not in your own processed list. See docs/CAR_LOGS_FOR_TRAINING.md.

  python3 tools/car_log_index.py            # rebuild the index
  python3 tools/car_log_index.py --new-meta RUN MODEL "notes" [label ...]
"""
import argparse, glob, importlib.util, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_DIR = os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/config')
ZONE_CFG = os.path.join(CFG_DIR, 'agent_preview_race91g_b9_q14.yaml')


def cfg_field(cfg, key):
    try:
        for line in open(cfg):
            s = line.strip()
            if s.startswith(key + ':'):
                return s.split(':', 1)[1].strip().strip('"\'')
    except OSError:
        pass
    return None


def load_pulse_ab():
    sys.path.insert(0, os.path.join(ROOT, 'src/f1tenth'))
    spec = importlib.util.spec_from_file_location('pa', os.path.join(ROOT, 'tools/pulse_ab.py'))
    pa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pa)
    return pa


def stats(d, pa, tp, zone):
    out = {}
    try:
        x = pa.analyze(d, tp, zone)
        laps = [round(float(v), 2) for v in x['laps']]
        out['laps'] = laps
        out['sum5'] = round(sum(laps[:5]), 2) if len(laps) >= 5 else None
        out['fault_t'] = [round(float(v), 1) for v in x['fault_t']]
    except Exception as e:  # cut-off or odd logs: keep the entry, say why
        out['stats_error'] = str(e)[:200]
    try:
        v = pd.read_csv(os.path.join(d, 'driving.csv'))
        a = v[v['mode'] == 'auto']
        if len(a):
            out['auto_s'] = round(float(a.t.max() - a.t.min()), 1)
            out['battery_v'] = [round(float(a.battery_v.iloc[:30].median()), 2),
                                round(float(a.battery_v.iloc[-30:].median()), 2)]
            out['loc_valid_pct'] = round(100 * float((a.loc_valid == 1).mean()), 1)
            m = v['mode'].astype(str).values
            out['auto_stops'] = int(((m[:-1] == 'auto') & (m[1:] != 'auto')).sum())
    except Exception as e:
        out['driving_error'] = str(e)[:200]
    try:
        out['c0_wall_x'] = c0_wall_check(d)
    except Exception as e:
        out['c0_wall_error'] = str(e)[:200]
    return out


def c0_wall_check(d):
    """PF check at the main-straight end (C0 entry), method of debate r58.

    implied end-wall x = loc_x + cos(yaw) * LiDAR front range + 0.27 m, while heading
    along +x on the main straight with 0.4-2.5 m to the wall. With a correct PF this is
    the wall position, 9.6-10.1 on every 12/14 run. Lower = PF behind the real car
    (thinks it has more room than it does) by that many metres.
    """
    z = np.load(os.path.join(d, 'scan.npz'))
    st, R = z['t'], z['ranges']
    i0 = int(round((0 - float(z['angle_min'])) / float(z['angle_increment'])))
    win = R[:, i0 - 3:i0 + 4]
    front = np.nanmedian(np.where(np.isfinite(win) & (win > 0.05), win, np.nan), axis=1)
    v = pd.read_csv(os.path.join(d, 'driving.csv'))
    A = v[v['mode'] == 'auto'].dropna(subset=['loc_x'])
    fr = np.interp(A.t.values, st, front)
    ok = ((np.abs(A.loc_yaw.values) < 0.25) & (A.loc_y.values > -1.5) & (A.loc_y.values < 1)
          & (A.loc_x.values > 3) & (fr > 0.4) & (fr < 2.5))
    wall = A.loc_x.values + np.cos(A.loc_yaw.values) * fr + 0.27
    t = A.t.values[ok]; w = wall[ok]
    if not len(t):
        return []
    groups = np.cumsum(np.r_[True, np.diff(t) > 2])
    return [round(float(np.median(w[groups == g])), 2) for g in np.unique(groups)]


def build():
    pa = load_pulse_ab()
    tp, zone = pa.load_zones(ZONE_CFG)
    runs = []
    for mf in sorted(glob.glob(os.path.join(ROOT, 'logs/run_*_extracted/run_meta.json'))):
        d = os.path.dirname(mf)
        meta = json.load(open(mf))
        cfg = os.path.join(ROOT, meta.get('config', ''))
        if meta.get('config') and os.path.exists(cfg) and os.path.abspath(cfg) != ZONE_CFG:
            try:
                ztp, zz = pa.load_zones(cfg)   # lap line / zones in the run's own map frame (e.g. first map q15f)
            except Exception:                  # configs without a course (mapping / keyboard runs)
                ztp, zz = tp, zone
        else:
            ztp, zz = tp, zone
        meta.update(stats(d, pa, ztp, zz))
        meta['dir'] = os.path.relpath(d, ROOT)
        runs.append(meta)
    json.dump({'runs': runs}, open(os.path.join(ROOT, 'logs/CAR_LOG_INDEX.json'), 'w'), indent=1, ensure_ascii=False)
    rows = ['| run | model | laps | sum5 | VESC faults | stops | battery | C0 wall x (PF check, ok 9.6-10.1) | labels | notes |',
            '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    for r in runs:
        rows.append('| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |'.format(
            r['run'], r.get('model', ''), ', '.join(f'{v:.2f}' for v in r.get('laps', [])),
            r.get('sum5') or '-', len(r.get('fault_t', [])), r.get('auto_stops', '-'),
            '→'.join(str(v) for v in r.get('battery_v', [])), ' '.join(str(v) for v in r.get('c0_wall_x', [])), ', '.join(r.get('labels', [])),
            r.get('notes', '').replace('|', '/')))
    open(os.path.join(ROOT, 'logs/CAR_LOG_INDEX.md'), 'w').write(
        '# Car log index (generated by tools/car_log_index.py, do not edit)\n\n'
        'How the training PCs use it: docs/CAR_LOGS_FOR_TRAINING.md\n\n' + '\n'.join(rows) + '\n')
    print(f'{len(runs)} runs indexed')


def new_meta(run, model, notes, labels, commit):
    d = os.path.join(ROOT, f'logs/run_{run}_extracted')
    cfg = os.path.join(CFG_DIR, f'agent_{model}.yaml')
    meta = {'run': run, 'model': model, 'config': os.path.relpath(cfg, ROOT),
            'checkpoint': cfg_field(cfg, 'rma_ckpt'), 'course': cfg_field(cfg, 'course'),
            'car_commit': commit, 'notes': notes, 'labels': labels}
    json.dump(meta, open(os.path.join(d, 'run_meta.json'), 'w'), indent=1, ensure_ascii=False)
    print('wrote', os.path.join(d, 'run_meta.json'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--new-meta', nargs='+', metavar='ARG', help='RUN MODEL NOTES [LABEL ...]')
    ap.add_argument('--commit', default=None)
    a = ap.parse_args()
    if a.new_meta:
        run, model, notes, *labels = a.new_meta
        new_meta(run, model, notes, labels, a.commit)
    build()
