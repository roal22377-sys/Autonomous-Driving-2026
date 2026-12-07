#!/bin/bash
# after c_chain: installation_1207 + geometry check + informational expert gate (same gate as 12/05) vs the 12/05 lines
cd ~/projects/raceline_ext/gen1203
until grep -q "chain done" c_chain.log; do sleep 60; done
I=~/projects/Autonomous-Driving-2026-codex-training/src/f1tenth; D=$I/installation_1207
mkdir -p $D; (cd $I/installation_1205 && find . -type f ! -name '*.npz' -exec cp --parents {} $D/ \;); cp -r sets/c_mlts/. $D/; find $D -name report.json -delete
echo "installation_1207: $(find $D -name '*.npz' | wc -l) tracks $(date +%T)"
python3 check_lines.py $D all_rels.txt > c_check.txt 2>&1; cat c_check.txt
GATE_CONFIG=configs/task/f1tenth_preview_1205_gate.yaml ~/venv/f1tenth/bin/python eval1203.py --root mlts=$PWD/sets/c_mlts --seeds 3 --workers 14 --out c_all.json > c_all.log 2>&1
echo "== verify done $(date +%T)"
