#!/usr/bin/env python3
'''Weight average ("model soup") of RMA adapt checkpoints fine-tuned from the same start (all from 91@250M): averages the policy pi
(base / base_module) only; phi (frozen history encoder) must be identical in all inputs and is copied. Same interface (obs 132,
z 8, history 240, action 2) -> the car loads it like any eval*.pt. The first input's run folder supplies backup/ + sim2real/.
usage (from src/f1tenth): python ../../handoff_5090/soup.py OUT_RUN_DIR TAG CKPT [CKPT ...]   -> OUT_RUN_DIR/adapt/eval<TAG>.pt'''
import copy, os, shutil, sys
import torch
sys.path.insert(0, os.getcwd())
out, tag, cks = sys.argv[1], sys.argv[2], sys.argv[3:]
C = [torch.load(p, map_location='cpu', weights_only=False) for p in cks]
for c in C[1:]:
    assert c['hist'] == C[0]['hist'] and c['z_dim'] == C[0]['z_dim']
    for k, v in C[0]['phi'].items():
        assert torch.equal(v, c['phi'][k]), f'phi differs ({k}): not the same frozen encoder'
sd = {k: sum(c['base'][k].float() for c in C) / len(C) for k in C[0]['base']}
o = copy.copy(C[0])
o['base'] = sd
m = copy.deepcopy(C[0]['base_module']); m.load_state_dict(sd); o['base_module'] = m
o['soup'] = [os.path.relpath(p) for p in cks]
os.makedirs(os.path.join(out, 'adapt'), exist_ok=True)
torch.save(o, os.path.join(out, 'adapt', f'eval{tag}.pt'))
src = os.path.dirname(os.path.dirname(cks[0]))
for d in ('backup', 'sim2real'):
    if os.path.isdir(os.path.join(src, d)) and not os.path.exists(os.path.join(out, d)):
        shutil.copytree(os.path.join(src, d), os.path.join(out, d))
print('soup', os.path.join(out, 'adapt', f'eval{tag}.pt'), '<-', ' '.join(cks))
