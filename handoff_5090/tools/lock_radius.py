'''(5090, 12/15 11:30) STEADY full-lock turning radius vs speed in the sim (for the CAL sweep, NEWS 11:15 / 11:25).
Each env holds a constant speed command and full right (or left) lock for 6 s on the sim's own speed / steering loops (no walls,
no policy); radius = V / yaw rate averaged over the last 2 s. Grid: lock angle x front cornering-stiffness scale x speed.
Car (mlts car1214 table, NEWS 11:25): 0.78 m at <= 1 m/s, 0.84 at 1.5, 0.95 at 2.0, 1.10 at 2.5.
usage (from src/f1tenth): python lock_radius.py OVERRIDE [--locks 0.40,0.42,...] [--csf 0.5,0.67,...] [--side right]'''
import argparse, itertools, os, sys
import numpy as np, torch
sys.path.insert(0, os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument('override')
ap.add_argument('--locks', default='0.40,0.42,0.44,0.46,0.48,0.50'); ap.add_argument('--csf', default='0.5,0.67,0.85,1.0')
ap.add_argument('--speeds', default='0.8,1.0,1.5,2.0,2.5,3.0'); ap.add_argument('--side', default='right')
ap.add_argument('--course', default='Qualify1214_l1207')
a = ap.parse_args()
H5 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
from train_ppo_s2r import merge_sim_override
tmp = f'/tmp/lockr_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override, tmp)
import train_il_s2r as IL
from utils.gpu_sim import GpuF1Env, GpuTrackBank
from utils.observation import get_obs_config
args = IL.get_args([]); dev = torch.device('cpu')
locks = [float(q) for q in a.locks.split(',')]; csfs = [float(q) for q in a.csf.split(',')]; spd = [float(q) for q in a.speeds.split(',')]
grid = list(itertools.product(locks, csfs, spd)); N = len(grid)
cp = os.path.join(H5, 'data', 'carset', 'maps_real', a.course + '.npz')
bank = GpuTrackBank([cp], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward={}, mode='eval', obs_noise=False, seed=1, bank=bank)
env.reset(tracks=torch.zeros(N, dtype=torch.int64))
C0 = float(env.P['C_Sf'])
G = torch.tensor(grid, dtype=torch.float64)
sgn = -1.0 if a.side == 'right' else 1.0
prm = dict(mu=env.mu.clone(), C_Sf=C0 * G[:, 1], C_Sf_L=C0 * G[:, 1], a_max=env.a_lim.clone(), lowv_scale=env.lowv_scale.clone(),
           loadx_b=env.loadx_b.clone(), fcf_b=env.fcf_b.clone())
if env.fc_on:
    prm.update(fc_b=env.fc_b.clone(), fc_d=env.fc_d.clone())
st = torch.zeros(N, env.state.shape[1], dtype=torch.float64)
st[:, 3] = G[:, 2]; st[:, 2] = sgn * G[:, 0]
steer = sgn * G[:, 0]; speed = G[:, 2]
T = int(6.0 / env.dt); rec = []
with torch.no_grad():
    for k in range(T):
        st, _, _ = env.integrate(st, steer, speed, prm, env.speed_gain.clone())
        if k >= T - int(2.0 / env.dt):
            rec.append(st[:, [3, 5]].clone())
R = torch.stack(rec)                     # [t, N, (v, r)]
v_m = R[:, :, 0].mean(0); r_m = R[:, :, 1].abs().mean(0)
rad = (v_m / r_m.clamp(min=1e-6)).numpy()
car = {0.8: 0.78, 1.0: 0.78, 1.5: 0.84, 2.0: 0.95, 2.5: 1.10}
print(f'== steady full-lock radius (m), side {a.side}, {os.path.basename(a.override)}, nominal C_Sf {C0:.3f}, lf+lr {env.P["lf"] + env.P["lr"]:.3f}')
print('lock csf | ' + ' | '.join(f'v{s:.1f}' for s in spd) + ' | rms err vs car (0.8-2.5)')
print('car      | ' + ' | '.join(f'{car.get(s, float("nan")):.2f}' for s in spd))
for l, c in itertools.product(locks, csfs):
    row = [rad[i] for i, g in enumerate(grid) if g[0] == l and g[1] == c]
    err = np.sqrt(np.mean([(row[j] - car[s]) ** 2 for j, s in enumerate(spd) if s in car]))
    print(f'{l:.2f} {c:.2f} | ' + ' | '.join(f'{q:.2f}' for q in row) + f' | {err:.3f}')
