#!/bin/bash
# (5090) CAR GATE for checkpoints: tools/realobs14.py on runs 2103 and 2110 (model 91 included as the reference).
# NEWS 12/14 23:50 morning gate: PASS = on EACH of runs 2103 and 2110, unrounded min command >= 91's at C0 and C1 and
# >= 91's - 0.05 at C3. Run 2126 (held out, 132@101M) is replayed too and reported (not gated).
# (22:05 version: >= 91 - 0.05 at C0 / C1 / C3.) Appends "cargate ..." lines to runs_5090.log.
# usage (venv active): bash handoff_5090/cargate.sh /abs/path/evalXM.pt [...]
set -u
W=$(cd "$(dirname "$0")/.." && pwd); F=$W/src/f1tenth; R=$F/results/rma_main1205; O=$R/diag/realobs; PY=${PY:-python}; mkdir -p $O
tag=$(date +%H%M%S)
for run in 2103 2110 2126; do
  (cd $F && CARNEXT=${CARNEXT:-$HOME/Research/ad_carnext} RUNS14=$run CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=4 \
    $PY $W/handoff_5090/tools/realobs14.py $R/91/adapt/eval250M.pt "$@" > $O/gate_${tag}_$run.txt 2>&1)
done
$PY - $O/gate_${tag}_2103.txt $O/gate_${tag}_2110.txt $O/gate_${tag}_2126.txt <<'P' | tee -a $R/runs_5090.log
import re, sys, os
M = {}
for f in sys.argv[1:]:
    for line in open(f):
        m = re.match(r'(\S+/\S+\.pt): (\d+) C0: .*?min ([0-9.]+) \| \d+ C1: .*?min ([0-9.]+) \| \d+ C3: .*?min ([0-9.]+)', line)
        if m:
            M.setdefault(m.group(1), {})[m.group(2)] = [float(m.group(i)) for i in (3, 4, 5)]
ref = M.pop('91/eval250M.pt')
for nm, d in M.items():
    cells, ok = [], True
    for run in sorted(ref):
        x = d.get(run)
        if x is None:
            ok = False; cells.append(f'{run} missing'); continue
        dd = [a - b for a, b in zip(x, ref[run])]
        if run != '2126':                                  # 23:50 gate: C0, C1 >= 91 and C3 >= 91 - 0.05 on 2103 and 2110
            ok &= dd[0] >= -1e-9 and dd[1] >= -1e-9 and dd[2] >= -0.05 - 1e-9
        cells.append(f'{run}{" (info)" if run == "2126" else ""} C0/C1/C3 ' + ' '.join(f'{a:.3f}({v:+.3f})' for a, v in zip(x, dd)))
    print(f'cargate3 {nm.replace("/eval", "_").replace(".pt", "")}: {"PASS" if ok else "fail"} | ' + ' | '.join(cells))
P
