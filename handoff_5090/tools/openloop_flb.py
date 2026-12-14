'''(CLOSED_LOOP=1: the policy drives in the sim from the real entry state, z fixed to the car's z at that moment)
SIM-TO-REAL CHECK at the hairpins: the policy actions the car actually used (recomputed from the replay states + z) are fed
open-loop into the simulator, starting from the car's real state (loc pose, odom speed, yaw rate) shortly before each
left-end hairpin. Compare the simulated path with the real one (line offset e_y, heading error, min speed).
Run from the ad_h2h tree:  python openloop.py RUN MODEL COURSE OVERRIDE'''
import os, sys, json
import numpy as np, pandas as pd, torch
sys.path.insert(0, os.getcwd())
run, model, course, override = sys.argv[1:5]
S = os.path.join(os.environ.get('H5', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')), 'car_replays')
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))   # (5090) checkout of branch claude/1205-car-next (car logs + maps)
from train_ppo_s2r import merge_sim_override
tmp = f'/tmp/ol_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', override, tmp)
import train_il_s2r as IL
from utils.gpu_sim import GpuF1Env, GpuTrackBank
from utils.observation import get_obs_config
args = IL.get_args([])
dev = torch.device('cpu')
from utils.vectorize import RunningMeanStd
rms = RunningMeanStd('agent_obs', args.obs_dim); rms.load('results/imitation/17init/sim2real', required=True)
mu_ = torch.as_tensor(rms.mean, dtype=torch.float32); sd_ = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32) + 1e-8)
CL = bool(os.environ.get('CLOSED_LOOP'))
# policy actions the car used
z = np.load(f'{S}/z{run}.npz'); Z, St = z['z'], z['s']
D = np.load(f'{S}/d{run}.npz')['drive']
n = min(len(Z), len(D)); Z, St, D = Z[:n], St[:n], D[:n]
ckp = model if model.endswith('.pt') else f'{CN}/src/f1tenth/results/rma_main1205/{model}/adapt/eval250M.pt'
ck = torch.load(ckp, map_location='cpu', weights_only=False)
if model.endswith('.pt'):            # another model: its own z from the car's observations (its own actions in the history)
    phi_, base_, H_ = ck['phi_module'].eval(), ck['base_module'].eval(), int(ck['hist'])
    hist = torch.zeros(1, H_, St.shape[1] + 2)
    Zn = []
    with torch.no_grad():
        for k_ in range(len(St)):
            s_ = torch.as_tensor(St[k_][None])
            z_ = phi_(hist); a_ = torch.clamp(base_(torch.cat([s_, z_], -1)).mean, -1, 1)
            hist = torch.cat([hist[:, 1:], torch.cat([s_, a_], 1)[:, None]], 1); Zn.append(z_.numpy().ravel())
    Z = np.array(Zn, np.float32)
with torch.no_grad():
    A = torch.clamp(ck['base_module'].eval()(torch.cat([torch.as_tensor(St), torch.as_tensor(Z)], -1)).mean, -1, 1).numpy()
tA = D[:, 0]
# real trajectory
lg = f'{CN}/logs/run_{run[:4]}_{run[4:]}_extracted' if len(run) == 8 else None
lg = {'1329': f'{CN}/logs/run_1211_1329_extracted'}.get(run, f'{CN}/logs/run_1213_{run}_extracted')
if not os.path.isdir(lg):     # (12/14) Qualify1214 runs (2103, 2110, 2126, 2236, ...)
    lg = f'{CN}/logs/run_1214_{run}_extracted'
d = pd.read_csv(f'{lg}/driving.csv')
a = d[d['mode'].astype(str).str.contains('auto', na=False) & (d.loc_valid > 0)].dropna(subset=['loc_x']).reset_index(drop=True)
t, x, y, yaw, v = a.t.values, a.loc_x.values, a.loc_y.values, np.unwrap(a.loc_yaw.values), a.odom_speed.values
from scipy.signal import savgol_filter
yi = lambda tq: np.interp(tq, t, yaw)
r = (yi(t + 0.1) - yi(t - 0.1)) / 0.2              # yaw rate: 0.2 s central difference of the unwrapped loc yaw
cz = np.load(course, allow_pickle=True); P = cz['raceline'].astype(float)
T_ = np.gradient(P, axis=0); T_ /= np.linalg.norm(T_, axis=1)[:, None]; N_ = np.c_[-T_[:, 1], T_[:, 0]]
def ey_psi(px, py, pyaw):
    i = np.array([int(np.argmin((P[:, 0] - a_) ** 2 + (P[:, 1] - b_) ** 2)) for a_, b_ in zip(px, py)])
    e = np.sum((np.c_[px, py] - P[i]) * N_[i], 1)
    ps = np.degrees(np.angle(np.exp(1j * (pyaw - np.arctan2(T_[i, 1], T_[i, 0])))))
    return e, ps
# hairpin passes: the two tightest points of the line (left end), start 0.8 s before the 1.2 m zone
k = np.abs(np.gradient(np.arctan2(T_[:, 1], T_[:, 0]) * 0 + np.unwrap(np.arctan2(T_[:, 1], T_[:, 0]))))
places = json.loads(os.environ.get('PLACES', '[[-2.36, 0.48], [-1.92, 4.3]]'))
starts = []
for pl in places:
    near = np.hypot(x - pl[0], y - pl[1]) < 1.2
    idx = np.flatnonzero(near)
    for p in (np.split(idx, np.flatnonzero(np.diff(idx) > 20) + 1) if len(idx) else []):
        if len(p) < 5:
            continue
        t0 = t[p[0]] - 0.8
        j = int(np.searchsorted(t, t0))
        if j > 0 and t[j] >= tA[0] and t[j] + 2.5 <= tA[-1]:
            starts.append(j)
NE = len(starts)
course_name = os.path.basename(course)[:-4]
bank = GpuTrackBank([course], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
env = GpuF1Env(args, {'all': bank.paths}, np.zeros(NE, int), NE, dev, reward=dict(([('NOBRAKE_V', float(os.environ['NOBRAKE_V']))] if os.environ.get('NOBRAKE_V') else []) + ([('SLEW_LOW_DOWN', float(os.environ['SLEW_LOW_DOWN']))] if os.environ.get('SLEW_LOW_DOWN') else []) + ([('LOWV_ACC', int(os.environ['LOWV_ACC']))] if os.environ.get('LOWV_ACC') else []) + ([('LOADX_BRAKE', float(os.environ['LOADX_BRAKE'])), ('LOADX_ACC', float(os.environ.get('LOADX_ACC', '1'))), ('LOADX_LEFT_ONLY', os.environ.get('LOADX_LEFT_ONLY', '0') == '1')] if os.environ.get('LOADX_BRAKE') else [])), mode='eval', obs_noise=False, seed=1, bank=bank)
env.fixed_cap[:] = 8.0
if os.environ.get('FLB'):
    env.FRONT_FC_BRAKE = float(os.environ['FLB'])
if os.environ.get('SV_MAX'):              # (12/14) steering-rate test: the servo's rate limit [rad/s] (dynamic.yaml 2.65)
    env.P['sv_max'] = float(os.environ['SV_MAX'])
poses = torch.tensor([[x[j], y[j], yaw[j]] for j in starts], dtype=torch.float64)
env.reset(tracks=torch.zeros(NE, dtype=torch.int64), poses=poses, start_modes=torch.zeros(NE, dtype=torch.int64))
if os.environ.get('STEER_DELAY'):        # (12/14) steering delay test [s] (after reset: reset draws it)
    env.steer_delay[:] = int(round(float(os.environ['STEER_DELAY']) / env.dt))
L = env.P['lf'] + env.P['lr']
idx_all = torch.arange(NE)
with torch.no_grad():
    j0 = np.array(starts)
    v0 = torch.tensor(v[j0], dtype=torch.float64)
    a0 = np.array([A[int(np.clip(np.searchsorted(tA, t[j]), 0, n - 1))] for j in j0])
    st = env.state.clone()
    st[:, 3] = v0
    st[:, 5] = torch.tensor(r[j0], dtype=torch.float64)
    st[:, 2] = torch.clamp(torch.tensor(a0[:, 0], dtype=torch.float64) * env.max_steer, -env.max_steer, env.max_steer)
    if not os.environ.get('REAL_R'):
        st[:, 5] = v0 * torch.tan(st[:, 2]) / L
    if os.environ.get('DELTA_FROM_R'):    # (12/14) actual wheel angle from the real yaw rate (the servo lags the command)
        st[:, 2] = torch.clamp(torch.atan(torch.tensor(r[j0], dtype=torch.float64) * L / torch.clamp(v0, min=0.5)), -env.max_steer, env.max_steer)
        st[:, 5] = torch.tensor(r[j0], dtype=torch.float64)
        # the steering queue: the car's past commands over the delay window
        for q_ in range(env.steer_q.shape[1]):
            tq_ = np.array([t[j] for j in j0]) - (env.steer_q.shape[1] - q_) * env.dt
            aq_ = np.array([A[int(np.clip(np.searchsorted(tA, x_), 0, n - 1))] for x_ in tq_])
            env.steer_q[:, q_] = torch.as_tensor(aq_[:, 0], dtype=torch.float64) * env.max_steer
    env.state[:] = st
    ns = ((v0 - (env.max_speed + env.min_speed) / 2.0) / ((env.max_speed - env.min_speed) / 2.0))
    env.prev_speed_cmd[:] = v0; env.has_prev_speed[:] = True
    env.speed_q[:] = v0[:, None]; env.prev_steer_out[:] = st[:, 2]
    if not os.environ.get('DELTA_FROM_R'):
        env.steer_q[:] = st[:, 2][:, None]
    env.last_action[:, 1] = ns
sim = [[] for _ in range(NE)]
dt = env.dt
zfix = torch.as_tensor(np.array([Z[int(np.clip(np.searchsorted(tA, t[j]), 0, n - 1))] for j in starts]), dtype=torch.float32)
base = ck['base_module'].eval()
# (12/14 debate r01/r03) ZUPDATE (default on with a .pt model): the history encoder keeps running during the rollout. Start
# history = the model's own last H (car observation, own action) pairs before the start; then (sim observation, action).
ZUPD = CL and model.endswith('.pt') and os.environ.get('ZUPDATE', '1') == '1'
if ZUPD:
    phi_r = ck['phi_module'].eval(); H_r = int(ck['hist'])
    kst = [int(np.clip(np.searchsorted(tA, t[j]), 0, n - 1)) for j in starts]
    hist_r = torch.zeros(len(starts), H_r, St.shape[1] + 2)
    for e_, k_ in enumerate(kst):
        lo = max(0, k_ - H_r)
        blk = np.concatenate([St[lo:k_], A[lo:k_]], 1)
        if len(blk):
            hist_r[e_, H_r - len(blk):] = torch.as_tensor(blk, dtype=torch.float32)
obs = None
OBSREC, TREC = [], []
for kk in range(int(2.5 / dt)):
    tt = np.array([t[j] + kk * dt for j in starts])
    if CL and obs is not None and kk > 0:
        with torch.no_grad():
            on_ = (obs - mu_) / sd_
            if ZUPD:
                zfix = phi_r(hist_r)
            act = torch.clamp(base(torch.cat([on_, zfix], -1)).mean, -1, 1)
            if ZUPD:
                hist_r = torch.cat([hist_r[:, 1:], torch.cat([on_.float(), act.float()], 1)[:, None]], 1)
    else:
        ai = np.clip(np.searchsorted(tA, tt), 0, n - 1)
        act = torch.as_tensor(A[ai], dtype=torch.float32)
    out_ = env.step(act)
    obs = out_[0]
    if os.environ.get('OBS_DUMP'):
        OBSREC.append(((obs - mu_) / sd_).numpy().copy())
        TREC.append(tt.copy())
    s_ = env.state.cpu().numpy()
    for e in range(NE):
        sim[e].append((tt[e], s_[e, 0], s_[e, 1], s_[e, 4], s_[e, 3], s_[e, 5], s_[e, 2], float(act[e, 0]), float(act[e, 1])))
res = []
for e, j in enumerate(starts):
    q = np.array(sim[e])
    jump = np.flatnonzero(np.hypot(np.diff(q[:, 1]), np.diff(q[:, 2])) > 0.5)
    crashed = len(jump) > 0
    if crashed:
        q = q[:jump[0] + 1]
    m = (t >= t[j]) & (t <= t[j] + 2.5)
    er, pr = ey_psi(x[m], y[m], yaw[m]); es, ps = ey_psi(q[:, 1], q[:, 2], q[:, 3])
    gap = np.hypot(np.interp(q[:, 0], t[m], x[m]) - q[:, 1], np.interp(q[:, 0], t[m], y[m]) - q[:, 2])
    ka = int(np.argmin(q[:, 4]))
    qq = q[ka:]
    kin = qq[:, 4] * np.tan(qq[:, 6]) / L
    use = (np.abs(qq[:, 6]) > 0.2) & (qq[:, 4] > 1.0)
    rot = float(np.median(qq[use, 5] / kin[use])) if use.sum() > 3 else np.nan
    res.append((np.abs(er).max(), np.abs(es).max(), np.abs(pr).max(), np.abs(ps).max(), v[m].min(), q[:, 4].min(), gap.max(), float(crashed), rot))
R_ = np.array(res)
print(f'{run} model {os.path.basename(os.path.dirname(os.path.dirname(model))) + "/" + os.path.basename(model) if model.endswith(".pt") else model} on {course_name} ({os.path.basename(override)}): {NE} hairpin passes, same policy actions fed open-loop')
print(f'   max |e_y|  real {np.median(R_[:, 0]):.2f} m   sim {np.median(R_[:, 1]):.2f} m')
print(f'   max |e_psi| real {np.median(R_[:, 2]):.0f} deg  sim {np.median(R_[:, 3]):.0f} deg')
print(f'   min speed  real {np.median(R_[:, 4]):.2f}   sim {np.median(R_[:, 5]):.2f} m/s')
print(f'   real-sim path gap max (median over passes) {np.median(R_[:, 6]):.2f} m | sim hit the wall in {int(R_[:, 7].sum())}/{NE} passes')
print(f'   sim yaw rate / kinematic after the apex (rotation > 1, understeer < 1): {np.nanmedian(R_[:, 8]):.2f}')
if os.environ.get('OL_DEBUG'):
    for e, j in enumerate(starts[:3]):
        q = np.array(sim[e])
        print(f'-- pass {e}: start real x {x[j]:.2f} y {y[j]:.2f} yaw {np.degrees(yaw[j]):.0f} v {v[j]:.2f} r {r[j]:.2f}')
        for kk in (0, 4, 8, 12, 20, 30, 40, 60, 80, 99):
            if kk >= len(q): break
            tq = q[kk, 0]; xr, yr = np.interp(tq, t, x), np.interp(tq, t, y)
            print(f'   +{kk*dt:.2f}s real ({xr:.2f},{yr:.2f}) v {np.interp(tq,t,v):.2f} | sim ({q[kk,1]:.2f},{q[kk,2]:.2f}) yaw {np.degrees(q[kk,3]):.0f} v {q[kk,4]:.2f} | act {A[int(np.clip(np.searchsorted(tA,tq),0,n-1))].round(2)}')
if os.environ.get('OBS_DUMP'):
    np.savez(os.environ['OBS_DUMP'], sim=np.array(OBSREC), t=np.array(TREC), real=St, treal=tA, starts=np.array([t[j] for j in starts]))

if os.environ.get('TRACE'):   # (12/14) median time profile over the passes: real vs sim, aligned at the entry start
    ofs = np.arange(0, 2.5, 0.1)
    rows = {k_: [] for k_ in ('rv', 'sv', 'rc', 'sc', 'rey', 'sey', 'rps', 'sps', 'rst', 'sst', 'rr', 'sr')}
    for e, j in enumerate(starts):
        q = np.array(sim[e])
        jj = np.flatnonzero(np.hypot(np.diff(q[:, 1]), np.diff(q[:, 2])) > 0.5)
        if len(jj):
            q = q[:jj[0] + 1].copy()
        tq = t[j] + ofs
        ai = np.clip(np.searchsorted(tA, tq), 0, n - 1)
        er, pr = ey_psi(np.interp(tq, t, x), np.interp(tq, t, y), np.interp(tq, t, yaw))
        k_ = np.clip((ofs / dt).astype(int), 0, len(q) - 1)
        bad = (ofs / dt).astype(int) > len(q) - 1
        es, ps = ey_psi(q[k_, 1], q[k_, 2], q[k_, 3])
        nanb = lambda arr: np.where(bad, np.nan, arr)
        es, ps, er, pr = nanb(es), nanb(ps), nanb(er), nanb(pr)
        rows['rv'].append(nanb(np.interp(tq, t, v))); rows['sv'].append(nanb(q[k_, 4]))
        rows['rc'].append(D[ai, 2] if D.shape[1] > 2 else 3.75 * A[ai, 1] + 4.25); rows['sc'].append(3.75 * q[k_, 8] + 4.25)
        rows['rey'].append(er); rows['sey'].append(es); rows['rps'].append(pr); rows['sps'].append(ps)
        rows['rst'].append(D[ai, 1] if D.shape[1] > 2 else A[ai, 0] * 0.4189); rows['sst'].append(nanb(q[k_, 6]))
        rows['rr'].append(nanb(np.interp(tq, t, r))); rows['sr'].append(nanb(q[k_, 5]))
    M = {k_: np.nanmedian(np.array(v_, float), 0) for k_, v_ in rows.items()}
    NV = np.sum(~np.isnan(np.array(rows['sv'], float)), 0)
    print(f'TRACE ({len(rows["rv"])} passes)  t | speed real/sim | cmd real/sim | e_y real/sim | e_psi real/sim | steer real/sim | yawrate real/sim')
    for i, o in enumerate(ofs):
        print(f'  {o:3.1f} n{NV[i]:2d} | {M["rv"][i]:4.2f} {M["sv"][i]:4.2f} | {M["rc"][i]:4.2f} {M["sc"][i]:4.2f} | {M["rey"][i]:+5.2f} {M["sey"][i]:+5.2f} | {M["rps"][i]:+4.0f} {M["sps"][i]:+4.0f} | {M["rst"][i]:+5.2f} {M["sst"][i]:+5.2f} | {M["rr"][i]:+5.2f} {M["sr"][i]:+5.2f}')
