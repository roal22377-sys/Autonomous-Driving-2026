'''replay a car log through the node and record the RMA input state and latent z at every policy call'''
import os, sys, numpy as np, importlib.util, torch
REPO = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))   # checkout of claude/1205-car-next; usage: cd $CARNEXT && ZDUMP=z.npz REPLAY_DUMP=d.npz REPLAY_REALTIME=1 python zreplay.py logs/run_X_extracted --config <agent yaml> --set lost_cap=0.0 pf_gate=false
sys.path.insert(0, os.path.join(REPO, 'tools'))
out = os.environ['ZDUMP']
rec = {'z': [], 's': []}
def wrap_cls(cls):
    orig = cls.__call__
    def call(self, state):
        with torch.no_grad():
            z = self.phi(self.hist)
        r = orig(self, state)
        rec['z'].append(z.detach().cpu().numpy().ravel().copy())
        st = state.detach().cpu().numpy() if torch.is_tensor(state) else np.asarray(state)
        rec['s'].append(np.asarray(st, np.float32).ravel().copy())
        return r
    cls.__call__ = call
orig_sffl = importlib.util.spec_from_file_location
def sffl(name, path, *a, **k):
    spec = orig_sffl(name, path, *a, **k)
    if name == 'agent_node':
        orig_exec = spec.loader.exec_module
        def exec_module(m):
            orig_exec(m)
            if hasattr(m, 'RmaPolicy'):
                wrap_cls(m.RmaPolicy)
        spec.loader.exec_module = exec_module
    return spec
importlib.util.spec_from_file_location = sffl
import agent_replay as AR
try:
    AR.main()
finally:
    np.savez(out, z=np.array(rec['z']), s=np.array(rec['s']))
    print('[zreplay] calls', len(rec['z']), '->', out)
