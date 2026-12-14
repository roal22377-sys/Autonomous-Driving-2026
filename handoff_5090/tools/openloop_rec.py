'''(5090) RECORDED-COMMAND open-loop replay (team NEWS 02:50, GPT r43 decisive test): for every pass of the C0 / C1 / C3 hairpins
in a Qualify1214 car run, start the sim from the car's state 0.8 s before the 1.2 m apex zone (pose, speed, wheel angle from the
measured yaw rate, steering / speed queues warmed with the car's own past commands) and feed the car's RECORDED /drive commands
(drive.csv: steering angle, speed) for 2.5 s. No policy involved. Compare with the car over the window: yaw change, max lateral
offset from the race line, and the time to a fixed gate GATE m (race-line arc length) past the pass's apex point.
Physics from env vars (LOADX_BRAKE / LOADX_ACC / LOADX_LEFT_ONLY / SLEW_LOW_DOWN / FRONT_FC_BRAKE) + the override yaml.
usage (from src/f1tenth): CARNEXT=... python openloop_rec.py RUN OVERRIDE [--gate 2.5] [--course Qualify1214_l1207]'''
import argparse, json, os, sys
import numpy as np, pandas as pd, torch
sys.path.insert(0, os.getcwd())
ap = argparse.ArgumentParser(); ap.add_argument('run'); ap.add_argument('override')
ap.add_argument('--gate', type=float, default=1.5); ap.add_argument('--win', type=float, default=4.0); ap.add_argument('--course', default='Qualify1214_l1207')
a = ap.parse_args()
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))
H5 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
from train_ppo_s2r import merge_sim_override
tmp = f'/tmp/olr_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override, tmp)
import train_il_s2r as IL
from utils.gpu_sim import GpuF1Env, GpuTrackBank
from utils.observation import get_obs_config
args = IL.get_args([]); dev = torch.device('cpu')
lg = f'{CN}/logs/run_1214_{a.run}_extracted'
d = pd.read_csv(f'{lg}/driving.csv')
dd = d[d['mode'].astype(str).str.contains('auto', na=False) & (d.loc_valid > 0)].dropna(subset=['loc_x']).reset_index(drop=True)
t, x, y, yaw, v = dd.t.values, dd.loc_x.values, dd.loc_y.values, np.unwrap(dd.loc_yaw.values), dd.odom_speed.values
dr = pd.read_csv(f'{lg}/drive.csv'); tD, sD, vD = dr['t'].values, dr['drive.steering_angle'].values, dr['drive.speed'].values
r = (np.interp(t + 0.1, t, yaw) - np.interp(t - 0.1, t, yaw)) / 0.2
cp = os.path.join(H5, 'data', 'carset', 'maps_real', a.course + '.npz'); cz = np.load(cp, allow_pickle=True)
P = cz['raceline'].astype(float); n = len(P); ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; Ltot = Ls[-1]
T_ = np.gradient(P, axis=0); T_ /= np.linalg.norm(T_, axis=1)[:, None]; N_ = np.c_[-T_[:, 1], T_[:, 0]]
near_i = lambda px, py: int(np.argmin((P[:, 0] - px) ** 2 + (P[:, 1] - py) ** 2))
PL = json.loads(os.environ.get('PLACES14', '{"C0": [9.03, 3.94], "C1": [-8.56, 4.32], "C3": [-8.26, -0.16]}'))
starts, labels, apex = [], [], []
for name, pl in PL.items():
    nz = np.flatnonzero(np.hypot(x - pl[0], y - pl[1]) < 1.2)
    for p in (np.split(nz, np.flatnonzero(np.diff(nz) > 20) + 1) if len(nz) else []):
        if len(p) < 5: continue
        j1 = p[0]; j0 = int(np.argmin(np.abs(t - (t[j1] - 0.8))))
        if t[j1] - t[j0] < 0.6 or t[j0] < tD[0] + 0.3: continue
        starts.append(j0); labels.append(name); apex.append(p[np.argmin(v[p])])
NE = len(starts)
bank = GpuTrackBank([cp], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
rw = {}
for k, cast in (('SLEW_LOW_DOWN', float), ('LOADX_BRAKE', float), ('FRONT_FC_BRAKE', float)):
    if os.environ.get(k): rw[k] = cast(os.environ[k])
if 'LOADX_BRAKE' in rw:
    rw['LOADX_ACC'] = float(os.environ.get('LOADX_ACC', '1')); rw['LOADX_LEFT_ONLY'] = os.environ.get('LOADX_LEFT_ONLY', '0') == '1'
env = GpuF1Env(args, {'all': bank.paths}, np.zeros(NE, int), NE, dev, reward=rw, mode='eval', obs_noise=False, seed=1, bank=bank)
env.fixed_cap[:] = 8.0
poses = torch.tensor([[x[j], y[j], yaw[j]] for j in starts], dtype=torch.float64)
env.reset(tracks=torch.zeros(NE, dtype=torch.int64), poses=poses)
L = env.P['lf'] + env.P['lr']; ms = env.max_steer
cmd = lambda tq: (np.interp(tq, tD, sD), np.interp(tq, tD, vD))
with torch.no_grad():
    st = env.state.clone(); v0 = torch.tensor([v[j] for j in starts], dtype=torch.float64)
    st[:, 3] = v0
    st[:, 2] = torch.clamp(torch.atan(torch.tensor(r[starts], dtype=torch.float64) * L / torch.clamp(v0, min=0.5)), -ms, ms)
    st[:, 5] = torch.tensor(r[starts], dtype=torch.float64)
    env.state[:] = st
    for q_ in range(env.steer_q.shape[1]):              # warm the steering / speed queues with the car's past commands
        tq = np.array([t[j] for j in starts]) - (env.steer_q.shape[1] - q_) * env.dt
        env.steer_q[:, q_] = torch.clamp(torch.as_tensor(cmd(tq)[0], dtype=torch.float64), -ms, ms)
    for q_ in range(env.speed_q.shape[1]):
        tq = np.array([t[j] for j in starts]) - (env.speed_q.shape[1] - q_) * env.dt
        env.speed_q[:, q_] = torch.as_tensor(cmd(tq)[1], dtype=torch.float64)
    env.prev_speed_cmd[:] = torch.as_tensor(cmd(np.array([t[j] for j in starts]))[1]); env.has_prev_speed[:] = True
    env.prev_steer_out[:] = st[:, 2]
sim = np.zeros((NE, int(a.win / env.dt), 3)); crash = np.zeros(NE, bool); tcrash = np.full(NE, np.inf)
for kk in range(sim.shape[1]):
    tt = np.array([t[j] for j in starts]) + kk * env.dt
    s_, v_ = cmd(tt)
    act = torch.as_tensor(np.stack([np.clip(s_ / ms, -1, 1), np.clip((v_ - 4.25) / 3.75, -1, 1)], 1), dtype=torch.float32)
    _, _, _, te, _, _ = env.step(act)
    S = env.state.numpy(); sim[:, kk] = S[:, [0, 1, 4]]
    newc = te.numpy() & ~crash; tcrash[newc] = (kk + 1) * env.dt; crash |= te.numpy()
def metrics(px, py, pyaw, ts, sg):
    i = np.array([near_i(a_, b_) for a_, b_ in zip(px, py)])
    ey = np.abs(np.sum((np.c_[px, py] - P[i]) * N_[i], 1)).max()
    s = np.unwrap(Ls[i] / Ltot * 2 * np.pi) * Ltot / (2 * np.pi)
    tg = np.interp(sg, s, ts) if s[-1] >= sg else np.nan
    return np.interp(2.0, ts, pyaw) - pyaw[0], ey, tg          # yaw change at a FIXED 2.0 s
rows = []
for e, (j0, jA) in enumerate(zip(starts, apex)):
    m = (t >= t[j0]) & (t <= t[j0] + a.win)
    sA = Ls[near_i(x[jA], y[jA])]; s0 = Ls[near_i(x[j0], y[j0])]; sg = s0 + ((sA - s0) % Ltot) + a.gate
    car = metrics(x[m], y[m], yaw[m], t[m] - t[j0], sg)
    ts = np.arange(sim.shape[1]) * env.dt
    smt = metrics(sim[e, :, 0], sim[e, :, 1], np.unwrap(sim[e, :, 2]), ts, sg) if not crash[e] else (np.nan, np.nan, np.nan)
    rows.append((labels[e], car, smt, crash[e]))
ts_all = np.arange(sim.shape[1]) * env.dt
PAIR = {}
for e, (j0, jA) in enumerate(zip(starts, apex)):
    m = (t >= t[j0]) & (t <= t[j0] + a.win); tc, yc = t[m] - t[j0], yaw[m]
    ys = np.unwrap(sim[e, :, 2])
    for T in (1.0, 1.5, 2.0):
        if T < tcrash[e] - 0.05:
            PAIR.setdefault((labels[e], T), []).append(np.degrees((np.interp(T, ts_all, ys) - ys[0]) - (np.interp(T, tc, yc) - yc[0])))
print(f'== run {a.run} | window {a.win} s, gate {a.gate} m past the apex | {os.path.basename(a.override)} | {json.dumps(rw)} | {NE} passes, recorded /drive commands open loop', flush=True)
for name in PL:
    R = [rw_ for rw_ in rows if rw_[0] == name]
    if not R: continue
    c = np.array([q[1] for q in R]); s = np.array([q[2] for q in R]); cr = sum(q[3] for q in R)
    dt_ = s[:, 2] - c[:, 2]
    print(f'  {name}: n {len(R)} crash {cr} | yaw change car {np.degrees(np.nanmedian(c[:, 0])):.0f} sim {np.degrees(np.nanmedian(s[:, 0])):.0f} deg'
          f' (at 2.0 s) | max |e_y| car {np.nanmedian(c[:, 1]):.2f} sim {np.nanmedian(s[:, 1]):.2f} m | gate time car {np.nanmedian(c[:, 2]):.2f} sim {np.nanmedian(s[:, 2]):.2f} s'
          f' (sim-car {np.nanmedian(dt_):+.2f}, n {np.isfinite(dt_).sum()})')
    print(f'     paired yaw change sim-car before any sim contact: ' + ' | '.join(
          f't {T:.1f}s {np.median(PAIR[(name, T)]):+.0f} deg (n {len(PAIR[(name, T)])})' for T in (1.0, 1.5, 2.0) if PAIR.get((name, T))) +
          f' | sim contact median {np.median(np.where(np.isfinite(tcrash[[i for i, l in enumerate(labels) if l == name]]), tcrash[[i for i, l in enumerate(labels) if l == name]], np.nan)):.2f} s')
