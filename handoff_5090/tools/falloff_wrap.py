#!/usr/bin/env python3
'''(5090 12/16 14:55) PROTOTYPE, not in claude/1215-h2h: front-tire force FALLOFF beyond the peak, patched into GpuF1Env._dyn at run time.
    F_yf = Fmax * tanh(x) * clip(1 - FALL_C * relu(|x| - FALL_X), 1 - FALL_MAX, 1),   x = C_Sf * alpha_f  (the sim's normalized slip)
The sim's tanh tire never falls off; the car loses grip at large slip (full lock at speed). Env: FALL_C (0 = off), FALL_X (1.5), FALL_MAX (0.4),
FALL_REAR=1 to apply it to the rear tire too.
Usage: python falloff_wrap.py <script.py> [args...]   (cwd = <h2h_code>/src/f1tenth; e.g. radius_fit.py, or as PY for careval.sh:
       PY="python .../falloff_wrap.py" bash careval.sh CKPT 32 CFG)'''
import inspect, os, runpy, sys, textwrap
sys.path.insert(0, os.getcwd())
from utils import gpu_sim

C, X, MX = float(os.environ.get('FALL_C', '0')), float(os.environ.get('FALL_X', '1.5')), float(os.environ.get('FALL_MAX', '0.4'))
if C > 0:
    src = textwrap.dedent(inspect.getsource(gpu_sim.GpuF1Env._dyn))
    def patch(src, line, var, slip):
        i = src.index(line); ind = src[src.rindex('\n', 0, i) + 1:i]          # the line's own indentation
        new = (f"{var} = {slip}\n{ind}" + line + f" * torch.clamp(1.0 - _FALL_C * torch.relu({var}.abs() - _FALL_X), min=1.0 - _FALL_MAX)")
        return src.replace(line, new)
    old_f = "F_yf = tire(mu * C_Sf * F_zf * alpha_f, ff_max)"
    assert old_f in src, 'gpu_sim._dyn changed: front tire line not found'
    src = patch(src, old_f, '_xf', 'C_Sf * alpha_f')
    if os.environ.get('FALL_REAR') == '1':
        src = patch(src, "F_yr = tire(mu * C_Sr * F_zr * alpha_r, fr_max)", '_xr', 'C_Sr * alpha_r')
    ns = dict(vars(gpu_sim)); ns.update(_FALL_C=C, _FALL_X=X, _FALL_MAX=MX)
    exec(src, ns)
    gpu_sim.GpuF1Env._dyn = ns['_dyn']
    print(f'[falloff] front{"+rear" if os.environ.get("FALL_REAR") == "1" else ""} tire falloff c {C} from |x| {X}, max drop {MX}', flush=True)
script = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(script, run_name='__main__')
