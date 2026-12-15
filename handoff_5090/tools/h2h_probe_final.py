'''(5090 12/15 22:30) run the claude/1215-h2h probe (h2h_probe_5090.py, cwd = the h2h_code tree) with the training command chain:
slew_low_v 3.0, braking-onset limit 4.0 m/s^2 / 0.15 s / < 4 m/s, spawn filter. Same args as h2h_probe_5090.py.'''
import os, sys, runpy
sys.path.insert(0, os.getcwd())
from utils import gpu_sim
for k, v in (('SLEW_LOW_V', 3.0), ('BRAKE_ONSET_RATE', 4.0), ('BRAKE_ONSET_T', 0.15), ('BRAKE_ONSET_VMAX', 4.0), ('START_FREE_CHECK', True)):
    setattr(gpu_sim.GpuF1Env, k, v)
sys.argv = ['h2h_probe_5090.py'] + sys.argv[1:]
runpy.run_path(os.path.join(os.getcwd(), 'h2h_probe_5090.py'), run_name='__main__')
