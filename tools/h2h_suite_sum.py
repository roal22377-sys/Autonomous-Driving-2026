#!/usr/bin/env python3
'''(12/17 h2h-verify) summary of tools/h2h_suite_5090.sh: one table per scenario, one row per config.
usage: h2h_suite_sum.py OUT [REF]   (REF = config name for the paired lap deltas, default c53)'''
import glob
import json
import os
import re
import sys
from collections import defaultdict

import numpy as np

out = sys.argv[1]
ref = sys.argv[2] if len(sys.argv) > 2 else 'c53'
R = defaultdict(list)          # (cfg, scen) -> [(chunk, res)]
for f in sorted(glob.glob(os.path.join(out, '*__*__k*_*.json'))):
    m = re.match(r'(.+?)__(.+?)__k(\d+)_', os.path.basename(f))
    if not m:
        continue
    try:
        for res in json.load(open(f)):
            R[(m.group(1), m.group(2))].append((int(m.group(3)), res))
    except Exception as e:     # noqa: BLE001
        print(f'<!-- {f}: {e!r} -->')
cfgs = sorted({c for c, _ in R}, key=lambda c: (c != ref, c))
scens = []
for _, s in R:
    if s not in scens:
        scens.append(s)


def med(x):
    return f'{np.median(x):.2f}' if len(x) else '-'


def p90(x):
    return f'{np.percentile(x, 90):.2f}' if len(x) else '-'


def laps(res):
    lt = [float(v) for v in (res.get('lap_times') or []) if v is not None]
    return lt


print(f'# H2H suite summary ({out})\n')
for sc in scens:
    print(f'## {sc}\n')
    print('| config | runs | contact | contact v max | crash (wall/any) | wrong pose | not restarted | restart med / p90 [s] | crash after restart | '
          'lap 1 med | flying med | paired flying delta vs ' + ref + ' (mean / max, n) | min gap ahead | wall min |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    refl = {}
    for ck, res in R.get((ref, sc), []):
        if not res.get('crash') and not res.get('contact'):
            for i, v in enumerate(laps(res)[1:]):
                refl[(ck, res.get('run'), i)] = v
    for c in cfgs:
        rs = [r for _, r in R.get((c, sc), [])]
        if not rs:
            continue
        n = len(rs)
        con = sum(bool(r.get('contact') or r.get('box_contact') or r.get('sim_contact')) for r in rs)
        cv = [float(r['contact_v']) for r in rs if r.get('contact_v') is not None]
        cra = sum(bool(r.get('crash') or r.get('wall_hit')) for r in rs)
        rc = [r for r in rs if 'restarted' in r]
        wp = sum(bool(r.get('wrong_pose')) for r in rc)
        nr = sum(not r.get('restarted') for r in rc)
        tr = [float(r['t_restart']) for r in rc if r.get('t_restart') is not None]
        c2 = sum(bool(r.get('crash2')) for r in rc)
        l1 = [laps(r)[0] for r in rs if laps(r) and not r.get('crash')]
        fl = [v for r in rs if not r.get('crash') for v in laps(r)[1:]]
        dl = []
        if c != ref:
            for ck, r in R.get((c, sc), []):
                if r.get('crash') or r.get('contact'):
                    continue
                for i, v in enumerate(laps(r)[1:]):
                    k = (ck, r.get('run'), i)
                    if k in refl:
                        dl.append(v - refl[k])
        gm = [float(r['min_gap_ahead']) for r in rs if r.get('min_gap_ahead') is not None]
        wm = [float(r.get('wall_min_after', r.get('wall_min'))) for r in rs if r.get('wall_min_after', r.get('wall_min')) is not None]
        cells = [c, n, con, max(cv) if cv else '-', cra, wp if rc else '-', nr if rc else '-',
                 (med(tr) + ' / ' + p90(tr)) if rc else '-', c2 if rc else '-', med(l1), med(fl),
                 f'{np.mean(dl):+.3f} / {np.max(np.abs(dl)):.3f} ({len(dl)})' if dl else '-',
                 f'{min(gm):.2f}' if gm else '-', f'{min(wm):.3f}' if wm else '-']
        print('| ' + ' | '.join(str(x) for x in cells) + ' |')
    print()
