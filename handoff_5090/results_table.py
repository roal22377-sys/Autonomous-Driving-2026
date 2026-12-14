'''Markdown table of every evaluated checkpoint vs 91 from select.sh's per-trial files (same rule as rank.py).
usage: python handoff_5090/results_table.py [--dir .../sel5090] [--base 91_250M]
Cell = finished/32 and paired median 5-lap delta vs 91 (s, negative = faster); UNSEEN = ALL %; gate as rank.py.'''
import argparse, collections, glob, json, os, re
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--base', default='91_250M')
ap.add_argument('--dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth/results/rma_main1205/sel5090'))
a = ap.parse_args()
T = collections.defaultdict(dict)
for f in glob.glob(os.path.join(a.dir, '*.jsonl')):
    m = re.match(r'(.+?)_((?:L05|S0[56]|LOWG|GRID|FRESH|SHIFT)[A-Za-z0-9_]*)\.jsonl$', os.path.basename(f))
    if m:
        d = {r['env']: (r['total'] if r['finished'] else None) for r in map(json.loads, open(f))}
        c = m.group(2)
        if c.startswith('SHIFT'):         # 8 held-out variants pooled (as rank.py)
            T[m.group(1)].setdefault('SHIFT', {}).update({f'{c}:{e}': v for e, v in d.items()})
        else:
            T[m.group(1)][c] = d
U = {}
for f in glob.glob(os.path.join(a.dir, '*_UNSEEN.txt')):
    v = re.findall(r'ALL ([0-9.]+)%', open(f).read())
    U[os.path.basename(f)[:-11]] = float(v[0]) if v else None
base = T[a.base]
conds = ['L05_b53', 'L05_b46', 'S05r42', 'S05r44', 'S06r42', 'S06r44', 'S06r42_b46', 'LOWG', 'GRID', 'SHIFT', 'FRESH']
conds = [c for c in conds if c in base]
fin = lambda d: sum(v is not None for v in d.values())
print('| checkpoint | gate | worst d (s) | ' + ' | '.join(conds) + ' | UNSEEN % |')
print('|---|---|---|' + '---|' * len(conds) + '---|')
print(f'| {a.base} (base) | - | - | ' + ' | '.join(f'{fin(base[c])}/{len(base[c])} {np.mean([v for v in base[c].values() if v is not None]):.2f}s' for c in conds)
      + f' | {U.get(a.base)} |')
rows = []
for nm, cd in T.items():
    if nm == a.base or not all(c in cd for c in conds):
        continue
    gate, cells, med = True, [], []
    for c in conds:
        b, x = base[c], cd[c]
        both = [e for e in b if b[e] is not None and x.get(e) is not None]
        d = float(np.median([x[e] - b[e] for e in both])) if both else float('nan')
        gate &= fin(x) >= fin(b)
        if c != 'FRESH':
            med.append(d)
        cells.append(f'{fin(x)}/{len(x)} {d:+.2f}')
    ux, ub = U.get(nm), U.get(a.base)
    gate &= ux is not None and ub is not None and ux >= ub
    rows.append((not gate, round(np.nanmax(med), 1), nm, gate, np.nanmax(med), cells, ux))
for _, _, nm, gate, w, cells, ux in sorted(rows):
    print(f'| {nm} | {"PASS" if gate else "fail"} | {w:+.2f} | ' + ' | '.join(cells) + f' | {ux} |')
