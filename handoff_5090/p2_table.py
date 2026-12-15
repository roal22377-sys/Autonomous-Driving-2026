'''(5090, 12/15 12:30) P2 table (NEWS 12:20): candidates vs 249@49M (paired median 5-lap delta, s; negative = faster than 249) at
N02 (select_x XS02r42, seeds 41), CAL0.2 / CAL0.4 seeds 41 (cal/R46F6, R46L4F6) and FRESH seeds 51 (cal/C02s51, C04s51), plus
XLOWG02, select_n02 SHIFT / UNSEEN / LOWG02 and the strict realobs line. usage: python handoff_5090/p2_table.py NAME [...]'''
import json, os, re, sys
import numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth/results/rma_main1205')
L = open(f'{R}/runs_5090.log').read().splitlines()
def npz(f):
    if not os.path.exists(f): return None
    D = np.load(f); tr, ok = D['tr'], D['ok'].astype(bool)
    return {e: (float(tr[:, e, 3][tr[:, e, 4] < 0.5].max()) if ok[e] else None) for e in range(len(ok))}
def jl(f):
    return {r['env']: (r['total'] if r['finished'] else None) for r in map(json.loads, open(f))} if os.path.exists(f) else None
SRC = {'N02': lambda n: jl(f'{R}/sel5090/{n}_XS02r42.jsonl'), 'LOWG02': lambda n: jl(f'{R}/sel5090/{n}_XLOWG02.jsonl'),
       'CAL0.2': lambda n: npz(f'{R}/cal/R46F6_{n}_0.npz'), 'CAL0.4': lambda n: npz(f'{R}/cal/R46L4F6_{n}_0.npz'),
       'CAL0.2 s51': lambda n: npz(f'{R}/cal/C02s51_{n}_0.npz'), 'CAL0.4 s51': lambda n: npz(f'{R}/cal/C04s51_{n}_0.npz')}
ref = '249_49M'
def pd(a, b):
    if not a or not b: return None
    both = [e for e in b if b[e] is not None and a.get(e) is not None]
    return float(np.median([a[e] - b[e] for e in both])), sum(v is not None for v in a.values())
cols = ['N02', 'CAL0.2', 'CAL0.4', 'CAL0.2 s51', 'CAL0.4 s51']
print('| checkpoint | ' + ' | '.join(f'{c} vs 249 (vs 91)' for c in cols) + ' | XLOWG02 | n02: LOWG02 / SHIFT / UNSEEN | realobs 2103 C0 / C1, 2110 C0 / C1 |')
print('|---|' + '---|' * (len(cols) + 3))
for n in [ref] + sys.argv[1:]:
    cells = []
    for c in cols:
        a = SRC[c](n); b = SRC[c](ref); g = SRC[c]('91_250M' if c == 'N02' else '91')
        x, y = pd(a, b), pd(a, g)
        cells.append('-' if not a else (f'{x[1]}/32 {x[0]:+.2f} ({y[0]:+.2f})' if x and y else '-'))
    lw = SRC['LOWG02'](n); lw = f'{sum(v is not None for v in lw.values())}/32' if lw else '-'
    s = [l for l in L if l.startswith(f'seln02 {n} ')]
    n02 = '-'
    if s:
        m = re.search(r'LOWG02 finished (\d+)/32.*SHIFT (\d+/32) UNSEEN ALL ([0-9.]+%)', s[-1]); n02 = f'{m.group(1)} / {m.group(2)} / {m.group(3)}' if m else '?'
    g = [l for l in L if l.startswith(f'cargate3 {n}:')]
    ro = '-'
    if g:
        v = re.findall(r'\(([+-][0-9.]+)\)', g[-1]); ro = f"{g[-1].split(':')[1].split('|')[0].strip()} {v[0]} / {v[1]}, {v[3]} / {v[4]}"
    print(f'| {n} | ' + ' | '.join(cells) + f' | {lw} | {n02} | {ro} |')
