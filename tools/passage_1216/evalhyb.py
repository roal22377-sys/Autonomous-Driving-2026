'''closed-loop CB1 evaluation (as lap5_traj_lock.py / short_now.sh) with full-state dump; optional passage tracker (PASS=<tables npz>)
usage: evalhyb.py CKPT --n 32 --laps 5 --seed 41 --out x.npz [--old 0.7] [--pass tables.npz]'''
import argparse, os, sys, time
os.environ['CUDA_VISIBLE_DEVICES'] = ''
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
T = '/home/daehyeok/projects/ad_h2h15/src/f1tenth'
os.chdir(T); sys.path.insert(0, T)
import torch
ap = argparse.ArgumentParser()
ap.add_argument('ckpt'); ap.add_argument('--n', type=int, default=32); ap.add_argument('--laps', type=int, default=5); ap.add_argument('--seed', type=int, default=41)
ap.add_argument('--out', default=''); ap.add_argument('--old', type=float, default=0.); ap.add_argument('--tab', default=''); ap.add_argument('--win', default='')
ap.add_argument('--threads', type=int, default=2); ap.add_argument('--rand', type=int, default=0); ap.add_argument('--starts', default=''); ap.add_argument('--tmax', type=float, default=25.)
ap.add_argument('--set', action='append', default=[]); ap.add_argument('--phys', default=''); ap.add_argument('--pn', default=''); ap.add_argument('--cdelay', type=int, default=4); ap.add_argument('--dropp', type=float, default=0.); ap.add_argument('--mode', default='eval'); ap.add_argument('--override', default=''); ap.add_argument('--port', type=int, default=0); ap.add_argument('--passage', default=''); ap.add_argument('--est', type=int, default=1); ap.add_argument('--s2r', action='append', default=[])
a = ap.parse_args()
torch.set_num_threads(a.threads)
if a.port:                        # the new gpu_sim.py / passage_tracker.py before they are installed in the repo
    import importlib.util, utils
    for nm, fn in (('passage_tracker', 'passage_tracker.py'), ('gpu_sim', 'gpu_sim_new.py')):
        sp = importlib.util.spec_from_file_location('utils.'+nm, HERE+'/port/'+fn); md = importlib.util.module_from_spec(sp); sys.modules['utils.'+nm] = md; sp.loader.exec_module(md); setattr(utils, nm, md)
from train_ppo_s2r import merge_sim_override
tmp = f'{HERE}/cfg/{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
RA = '/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205'
os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override or RA+'/cal/cfg/CB1_p50.yaml', tmp)
import train_il_s2r as IL
from utils.gpu_sim import GpuF1Env, GpuTrackBank
from utils.observation import get_obs_config
from utils.vectorize import RunningMeanStd
args = IL.get_args([])
rms = RunningMeanStd('agent_obs', args.obs_dim); rms.load('results/imitation/17init/sim2real', required=True)
mu = torch.as_tensor(rms.mean, dtype=torch.float32); sd = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32)+1e-8)
norm = lambda o: (o-mu)/sd
TR = os.environ.get('TRACK', '/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215S_lspr.npz')
import glob as _g
TRS = sorted(_g.glob(TR)) if '*' in TR else [TR]
bank = GpuTrackBank(TRS, get_obs_config(args)['preview'], None, 'cpu', workers=1, verbose=False)
c = torch.load(a.ckpt, map_location='cpu', weights_only=False)
base, phi, H = c['base_module'].eval(), c['phi_module'].eval(), int(c['hist'])
rw = dict(START_FREE_CHECK=True, SLEW_LOW_DOWN=3., LOADX_BRAKE=.2, LOADX_ACC=1., LOADX_LEFT_ONLY=False, CORNER_DRAG=1.)
if a.old > 0:
    rw.update(HYBRID_WIN=(.657, .859), HYBRID_V_SCALE=a.old, HYBRID_V_TIGHT=9., HYBRID_A_BRAKE=3.5, EXPERT_STANLEY=(2., .6, 1.), EXPERT_DELAY=.15, EXPERT_INVERT=True)
if a.passage:
    lo, hi = (float(q) for q in (a.win or '21.0:43.0').split(':')); rw.update(HYBRID_TRACKER=a.passage, HYBRID_TRACKER_EST=a.est, HYBRID_TRACKER_WIN=(lo, hi))
    for q in a.s2r: k, v = q.split('='); rw[k] = eval(v)
Env = GpuF1Env
if a.tab:
    from hook import make_env
    import json
    W_ = json.load(open(a.tab[:-4]+'.json')) if os.path.exists(a.tab[:-4]+'.json') else {}; a.set = [f'{k}={v}' for k, v in W_.items()]+a.set
    Env = make_env(GpuF1Env, a.tab, a.win, dict([q.split('=') for q in a.set]+([('gain', a.tab[:-4]+'_g.npz')] if os.path.exists(a.tab[:-4]+'_g.npz') else [])))
if a.phys == 'car' or a.pn:        # (car-fit physics of car/sysid3.py, process noise sd: yaw rate, sideslip per step, wheel offset [rad], its time constant)
    _B = Env
    _pn = [float(q) for q in (a.pn or '0,0,0,.1').split(',')]
    _sc = (lambda st: (_pn[4]+(1-_pn[4])*st[:, 2].abs()/.4)) if len(_pn) > 4 else (lambda st: torch.ones(len(st), dtype=torch.float64))      # noise grows with the wheel angle
    class Env(_B):
        def integrate(self, st, steer, speed, prm, gain):
            n = len(steer); g = self.__dict__.setdefault('pn_gen', torch.Generator().manual_seed(a.seed+5))
            if _pn[2] > 0 and n == self.N:
                w = self.__dict__.setdefault('pn_w', torch.zeros(n, dtype=torch.float64)); q = np.exp(-.025/_pn[3])
                self.pn_w = q*w+np.sqrt(1-q*q)*torch.randn(n, generator=g, dtype=torch.float64)*_pn[2]; steer = steer+self.pn_w*(st[:, 3]/2.).clamp(0, 1)*_sc(st)
            s2, ac, sv = super().integrate(st, steer, speed, prm, gain)
            if n == self.N: s2[:, 5:7] += torch.randn(n, 2, generator=g, dtype=torch.float64)*torch.tensor(_pn[:2], dtype=torch.float64)*(s2[:, 3:4] > 1.)*_sc(st)[:, None]
            return s2, ac, sv
N = a.n
env = Env(args, {'all': bank.paths}, np.zeros(N, int), N, 'cpu', reward=rw, mode=a.mode, obs_noise=True, seed=a.seed, bank=bank)
env.fixed_cap[:] = 8.; env.laps = a.laps
poses = None
if a.starts:                       # lspr progress range of the standing starts 'lo:hi' (on the line + small offsets)
    import geom as G
    g = np.random.default_rng(a.seed); lo, hi = (float(q) for q in a.starts.split(':'))
    s = np.linspace(lo, hi, N); P = G.F(s); h = G.yawl(s); d = g.uniform(-.06, .06, N)
    poses = torch.as_tensor(np.c_[P[:, 0]-d*np.sin(h), P[:, 1]+d*np.cos(h), h+g.normal(0, .05, N)])
obs, _ = env.reset(tracks=torch.arange(N) % len(TRS), start_modes=torch.zeros(N, dtype=torch.int64), poses=poses)
if a.phys == 'car':
  import stsim as S_; m_ = S_.CARFIT
  def car_phys():
    env.P.update(I=m_['I'], C_Sr=m_['csr'], sv_min=-m_['rl'], sv_max=m_['rl']); env.mu[:] = m_['mu']; env.C_Sf[:] = m_['csf']; env.C_Sf_L[:] = m_['csf']
    env.steer_left_max[:] = m_['lock_l']; env.steer_right_max[:] = m_['lock_r']; env.scale_l[:] = m_['k_l']; env.scale_r[:] = m_['k_r']; env.steer_delay[:] = a.cdelay
  car_phys()
if a.rand:                         # dynamics randomization (task step 3 ranges)
    g = np.random.default_rng(a.seed+7)
    env.steer_delay[:] = torch.as_tensor(g.integers(5, 8, N))
    lk = torch.as_tensor(g.uniform(.45, .47, N)); env.steer_left_max[:] = lk; env.steer_right_max[:] = lk
    cs = torch.as_tensor(4.718*g.uniform(.71, .80, N)); env.C_Sf[:] = cs; env.C_Sf_L[:] = cs
    env.mu[:] = torch.as_tensor(.75*g.uniform(1., 1.08, N)); env.speed_gain[:] = torch.as_tensor(g.uniform(3.6, 4.2, N))
env.max_steps[:] = int(a.laps*a.tmax/env.dt)+400
hist = torch.zeros(N, H, obs.shape[1]+2)
done = np.zeros(N, bool); ok = np.zeros(N, bool); lapt = [[] for _ in range(N)]; prev = np.zeros(N)
R = []; t0 = time.time()
for k in range(int(env.max_steps.max())+5):
    with torch.no_grad():
        act = base(torch.cat([norm(obs), phi(hist)], -1)).mean
    hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
    if a.dropp > 0 and k > 0:                 # scans the car's node loses: the last command stays
        dm = torch.rand(N) < a.dropp; env.drop_mask = dm.numpy(); act = torch.where(dm[:, None], lact, act)
    lact = act.clone()
    obs, _, _, te, tr, info = env.step(act)
    R.append(np.c_[env.state.numpy().copy(), env.last_action.numpy().copy(), env.prev_speed_cmd.numpy().copy(), info['elapsed'].numpy(), done.astype(float), act.numpy().clip(-1, 1)].astype(np.float32))
    lc = info['lap_count'].double().numpy()
    for e in np.nonzero((lc > prev) & ~done)[0]: lapt[e].append(float(info['elapsed'][e]))
    prev = np.where(done, prev, lc)
    d = (te | tr).numpy(); new = d & ~done
    ok[new] = info['success'].numpy()[new]; done |= d
    if done.all(): break
R = np.array(R)
laps = [np.diff([0]+q) for q in lapt]
fl = np.concatenate([q[1:] for q in laps if len(q) > 1]) if any(len(q) > 1 for q in laps) else np.array([np.nan])
tot = [q[a.laps-1] for q in lapt if len(q) >= a.laps]
print(f'RESULT {os.path.basename(a.ckpt)} finished {ok.sum()}/{N} total {np.mean(tot) if tot else np.nan:.2f} s, flying laps n {len(fl)} mean {np.mean(fl):.3f} median {np.median(fl):.3f} max {np.max(fl):.3f} | wall {time.time()-t0:.0f} s')
import geom as G
for e in np.nonzero(~ok)[0]:
    q = R[:, e]; j = np.nonzero(q[:, 11] > .5)[0]; j = max((j[0] if len(j) else len(q))-2, 0)
    s, ey = G.proj(q[j:j+1, :2].astype(float)); print('  fail', e, 't %.2f s %.2f ey %.2f v %.2f laps %d' % (q[j, 10], s[0], ey[0], q[j, 3], len(lapt[e])))
if a.out: np.savez_compressed(a.out, R=R, ok=ok, flying=fl)
if hasattr(env, 'pass_report'): env.pass_report()
