#!/bin/bash
# regenerate the checkpoint tables in RESULTS_5090.md: TABLE14 = sel5090 (Qualify1214), TABLE = sel5090_q13 (old course)
H=$(cd "$(dirname "$0")" && pwd); PY=${PY:-python}; R=$H/../src/f1tenth/results/rma_main1205
fill() {  # marker dir
  $PY $H/results_table.py --dir $2 > /tmp/rt_$$.md 2>/dev/null || echo "(baseline 91 not evaluated yet)" > /tmp/rt_$$.md
  python3 - "$H/RESULTS_5090.md" /tmp/rt_$$.md $1 <<'P'
import sys, re
p, t, m = sys.argv[1], open(sys.argv[2]).read(), sys.argv[3]
s = open(p).read()
s = re.sub(rf'<!-- {m} -->.*?<!-- /{m} -->', lambda _: f'<!-- {m} -->\n' + t + f'<!-- /{m} -->', s, flags=re.S)
open(p, 'w').write(s)
P
}
fill TABLE14 $R/sel5090; fill TABLE $R/sel5090_q13; rm -f /tmp/rt_$$.md
