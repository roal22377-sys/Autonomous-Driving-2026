'''(5090, 12/15 11:45) Ranking table for the 13:00 car order (NEWS 11:40): per candidate, finish count and the PAIRED median 5-lap
delta vs 91 (same 32 trials, seeds 41) SEPARATELY for N02 (= select_x XS02r42 jsonl), CAL0.2 (right lock 0.46 + FLB 0.6, loadx 0.2)
and CAL0.4 (same, loadx 0.4; cal_sweep.sh trajectory dumps cal/R46F6_*, cal/R46L4F6_*). Sorted by the mean of the three deltas.
usage: python handoff_5090/rank_cal.py [names ...]   (default: every name with both CAL dumps)'''
import glob, json, os, re, sys
import numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth/results/rma_main1205')
def tot_npz(f):
    D = np.load(f); tr, ok = D['tr'], D['ok'].astype(bool)
    return {e: (float(tr[:, e, 3][tr[:, e, 4] < 0.5].max()) if ok[e] else None) for e in range(len(ok))}
def tot_jsonl(f):
    return {r['env']: (r['total'] if r['finished'] else None) for r in map(json.loads, open(f))}
def get(nm, c):
    if c == 'N02':
        full = {'91': '91_250M', '132': '132_101M', '133': '133_101M', '221': '221_100M', '226': '226_100M', '238': '238_100M'}.get(nm, nm)
        f = f'{R}/sel5090/{full}_XS02r42.jsonl'; return tot_jsonl(f) if os.path.exists(f) else None
    f = f'{R}/cal/{"R46F6" if c == "CAL0.2" else "R46L4F6"}_{nm}_0.npz'
    return tot_npz(f) if os.path.exists(f) else None
names = sys.argv[1:] or sorted({re.match(r'.*/R46F6_(.+)_0\.npz', f).group(1) for f in glob.glob(f'{R}/cal/R46F6_*_0.npz')} - {'91'})
base = {c: get('91' if c != 'N02' else '91_250M', c) for c in ('N02', 'CAL0.2', 'CAL0.4')}
rows = []
for nm in names:
    cells, ds = [], []
    for c in ('N02', 'CAL0.2', 'CAL0.4'):
        d, b = get(nm, c), base[c]
        if not d or not b:
            cells.append('-'); continue
        both = [e for e in b if b[e] is not None and d.get(e) is not None]
        dd = float(np.median([d[e] - b[e] for e in both])); ds.append(dd)
        cells.append(f'{sum(v is not None for v in d.values())}/32 {dd:+.2f}')
    rows.append((np.mean(ds) if len(ds) == 3 else np.inf, nm, cells))
print('| checkpoint | N02 (loadx 0.2, lock 0.42) | CAL0.2 (lock 0.46 + FLB 0.6) | CAL0.4 (+ loadx 0.4) | mean |')
print('|---|---|---|---|---|')
print(f'| 91@250M (ref, 5-lap s) | ' + ' | '.join(f'{sum(v is not None for v in base[c].values())}/32 {np.mean([v for v in base[c].values() if v is not None]):.2f}' for c in ('N02', 'CAL0.2', 'CAL0.4')) + ' | |')
for m, nm, cells in sorted(rows):
    print(f'| {nm} | ' + ' | '.join(cells) + f' | {m:+.2f} |')
