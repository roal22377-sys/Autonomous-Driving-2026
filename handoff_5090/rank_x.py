'''(5090) Rank the corrected-physics extra set (select_x.sh files *_X*.jsonl) against 91: per condition finished / 32 and the paired
median 5-lap delta (s, negative = faster). Sorted by the main condition XS02r42.
usage: python handoff_5090/rank_x.py [--dir .../sel5090] [--base 91_250M]'''
import argparse, collections, glob, json, os, re
import numpy as np
ap = argparse.ArgumentParser()
ap.add_argument('--base', default='91_250M')
ap.add_argument('--dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth/results/rma_main1205/sel5090'))
a = ap.parse_args()
T = collections.defaultdict(dict)
for f in glob.glob(os.path.join(a.dir, '*_X*.jsonl')):
    m = re.match(r'(.+?)_(X[A-Za-z0-9]+)\.jsonl$', os.path.basename(f))
    if m:
        T[m.group(1)][m.group(2)] = {r['env']: (r['total'] if r['finished'] else None) for r in map(json.loads, open(f))}
conds = ['XS02r42', 'XS00r42', 'XS04r42', 'XS02F', 'XLOWG02', 'XGRID02']
base = T.get(a.base)
if not base:
    raise SystemExit('no baseline')
fin = lambda d: sum(v is not None for v in d.values())
print('| checkpoint | ' + ' | '.join(conds) + ' |')
print('|---|' + '---|' * len(conds))
print(f'| {a.base} | ' + ' | '.join((f'{fin(base[c])}/32 {np.mean([v for v in base[c].values() if v is not None]):.2f}s' if c in base else '-') for c in conds) + ' |')
rows = []
for nm, cd in T.items():
    if nm == a.base:
        continue
    cells, key = [], np.nan
    for c in conds:
        if c not in cd or c not in base:
            cells.append('-'); continue
        both = [e for e in base[c] if base[c][e] is not None and cd[c].get(e) is not None]
        d = float(np.median([cd[c][e] - base[c][e] for e in both])) if both else float('nan')
        if c == 'XS02r42':
            key = d
        cells.append(f'{fin(cd[c])}/32 {d:+.2f}')
    rows.append((key, nm, cells))
for key, nm, cells in sorted(rows, key=lambda r: (np.isnan(r[0]), r[0])):
    print(f'| {nm} | ' + ' | '.join(cells) + ' |')
