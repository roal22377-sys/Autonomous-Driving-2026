'''Rank checkpoints against model 91 from select.sh's per-trial files (debate r10 rule).
usage: python handoff_5090/rank.py [--base 91_250M] [--dir src/f1tenth/results/rma_main1205/sel5090]
Gate: in every condition finished count >= 91's, and UNSEEN ALL % >= 91's. Score: per condition the median of
(candidate - 91) 5-lap time over the trials both finished (paired by trial = env index, same seeds); the WORST condition's
median is the score (lower = better). Prints the paired counts so thin comparisons are visible.'''
import argparse, collections, glob, json, os, re
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--base', default='91_250M')
ap.add_argument('--dir', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src/f1tenth/results/rma_main1205/sel5090'))
a = ap.parse_args()
T = collections.defaultdict(dict)        # name -> cond -> {env: total or None}
for f in glob.glob(os.path.join(a.dir, '*.jsonl')):
    m = re.match(r'(.+?)_((?:L05|S0[56]|LOWG|GRID|FRESH|SHIFT)[A-Za-z0-9_]*)\.jsonl$', os.path.basename(f))
    if not m:
        continue
    d = {}
    for line in open(f):
        r = json.loads(line)
        d[r['env']] = r['total'] if r['finished'] else None
    c = m.group(2)
    if c.startswith('SHIFT'):                 # pool the 8 held-out variants into one condition (trial key = variant:env)
        T[m.group(1)].setdefault('SHIFT', {}).update({f'{c}:{e}': v for e, v in d.items()})
    else:
        T[m.group(1)][c] = d
U = {}
for f in glob.glob(os.path.join(a.dir, '*_UNSEEN.txt')):
    s = open(f).read(); v = re.findall(r'ALL ([0-9.]+)%', s)
    U[os.path.basename(f)[:-11]] = float(np.mean([float(x) for x in v])) if v else None
base = T.get(a.base)
if not base:
    raise SystemExit(f'no baseline {a.base} in {a.dir}')
conds = sorted(base)
rows = []
for nm, cd in sorted(T.items()):
    if nm == a.base or set(cd) != set(conds):
        continue
    gate, med, cells, fresh_d = True, [], [], np.nan
    for c in conds:
        b, x = base[c], cd[c]
        fb, fx = sum(v is not None for v in b.values()), sum(v is not None for v in x.values())
        both = [e for e in b if b[e] is not None and x.get(e) is not None]
        d = np.median([x[e] - b[e] for e in both]) if both else np.nan
        gate &= fx >= fb
        if c != 'FRESH':                      # FRESH: completion gate only, pace = tiebreaker (debate r13)
            med.append(d)
        else:
            fresh_d = d
        cells.append(f'{c} {fx}/{len(x)} vs {fb} d{d:+.2f} (n{len(both)})')
    ub, ux = U.get(a.base), U.get(nm)
    gate &= (ux is not None and ub is not None and ux >= ub)
    rows.append((gate, np.nanmax(med), nm, cells, ux, ub, fresh_d))
rows.sort(key=lambda r: (not r[0], round(r[1], 1), r[6]))   # ties within 0.1 s -> FRESH pace
for gate, score, nm, cells, ux, ub, fd in rows:
    print(f'{"PASS" if gate else "fail"} {nm:22s} worst median delta {score:+.2f} s | FRESH {fd:+.2f} s (tiebreak) | UNSEEN {ux} vs {ub}')
    print('      ' + ' | '.join(cells))
