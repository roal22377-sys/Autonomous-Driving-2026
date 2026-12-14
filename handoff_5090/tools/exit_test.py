'''(5090) EXIT TEST (team NEWS 02:40 request 1, P1): start each model from held-out CAR apex states (npz from
carstarts_from_log.py, e.g. run 2126 = not used in E4 training) and time it to a FIXED exit gate GATE metres of race-line arc
length past the apex; also crash count and the minimum lateral margin to the track edge (centre-line widths minus the
car half-width) on the way. Same states, same seed, same physics for every model (paired). History starts empty (as in E4).
usage (from src/f1tenth): python exit_test.py STATES.npz OVERRIDE CKPT [CKPT ...] [--reps 8] [--gate 4.0] [--track Qualify1214_l1207]'''
import argparse, os, sys
import numpy as np, torch
sys.path.insert(0, os.getcwd())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('states'); ap.add_argument('override'); ap.add_argument('ckpts', nargs='+')
    ap.add_argument('--reps', type=int, default=8); ap.add_argument('--gate', type=float, default=4.0)
    ap.add_argument('--track', default='Qualify1214_l1207'); ap.add_argument('--seed', type=int, default=61)
    ap.add_argument('--trackset', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'carset'))
    a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from lap5_check import physics_from_env
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/exit_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuF1Env, GpuTrackBank
    from utils.observation import get_obs_config
    from utils.vectorize import RunningMeanStd
    args = IL.get_args([]); dev = torch.device('cpu')
    rms = RunningMeanStd('agent_obs', args.obs_dim); rms.load('results/imitation/17init/sim2real', required=True)
    mu = torch.as_tensor(rms.mean, dtype=torch.float32); sd = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32) + 1e-8)
    norm = lambda o: (o - mu) / sd
    tp = os.path.join(a.trackset, 'maps_real', a.track + '.npz')
    Z = np.load(tp, allow_pickle=True)
    P = Z['raceline'].astype(float); n = len(P); ds = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1); Ls = np.r_[0, np.cumsum(ds)]; L = Ls[-1]
    Cl = Z['centerline'].astype(float); wl = Z['w_left'].astype(float); wr = Z['w_right'].astype(float); nc = len(Cl)
    S = np.load(a.states); K = len(S['x']); N = K * a.reps
    rep = lambda q: np.tile(np.asarray(q, float), a.reps)
    sx, sy, syaw, sv, sdl, scor = rep(S['x']), rep(S['y']), rep(S['yaw']), rep(S['v']), rep(S['delta']), rep(S['corner'])
    i0 = np.array([int(np.argmin((P[:, 0] - x) ** 2 + (P[:, 1] - y) ** 2)) for x, y in zip(sx, sy)])
    gate = Ls[i0] + a.gate
    bank = GpuTrackBank([tp], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    for ck in a.ckpts:
        c = torch.load(ck, map_location='cpu', weights_only=False)
        base = c['base_module'].eval(); phi, H = c['phi_module'].eval(), int(c['hist'])
        env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward=physics_from_env(), mode='eval', obs_noise=True, seed=a.seed, bank=bank)
        env.fixed_cap[:] = 8.0

        orig = env._start_pose

        def start_pose(tid, modes=None):
            if tid.numel() != N:                   # internal partial resets: keep the normal start
                return orig(tid, modes)
            env._start_v = torch.as_tensor(sv, dtype=torch.float64); env._start_delta = torch.as_tensor(sdl, dtype=torch.float64)
            return torch.as_tensor(np.stack([sx, sy, syaw], 1), dtype=torch.float64)
        env._start_pose = start_pose
        obs, _ = env.reset(tracks=torch.zeros(N, dtype=torch.int64), start_modes=torch.zeros(N, dtype=torch.int64))
        hist = torch.zeros(N, H, obs.shape[1] + 2)
        idx = i0.copy(); sc = Ls[i0].copy(); t_gate = np.full(N, np.nan); crash = np.zeros(N, bool); done = np.zeros(N, bool)
        margin = np.full(N, np.inf)
        for step in range(int(8.0 / env.dt)):
            with torch.no_grad():
                act = base(torch.cat([norm(obs), phi(hist)], -1)).mean
            hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
            obs, _, _, te, tr, info = env.step(act)
            st = env.state.numpy(); x, y = st[:, 0], st[:, 1]
            for e in np.flatnonzero(~done):
                w = (idx[e] + np.arange(-5, 30)) % n; j = int(w[np.argmin((P[w, 0] - x[e]) ** 2 + (P[w, 1] - y[e]) ** 2)])
                dj = (j - idx[e]) % n; sc[e] += Ls[j] - Ls[idx[e]] + (L if j < idx[e] and dj < n // 2 else 0); idx[e] = j
                k = int(np.argmin((Cl[:, 0] - x[e]) ** 2 + (Cl[:, 1] - y[e]) ** 2)); t_ = Cl[(k + 1) % nc] - Cl[k]
                off = ((x[e] - Cl[k, 0]) * -t_[1] + (y[e] - Cl[k, 1]) * t_[0]) / (np.hypot(*t_) + 1e-9)
                margin[e] = min(margin[e], (wl[k] - off if off > 0 else wr[k] + off) - 0.15)
                if sc[e] >= gate[e]:
                    t_gate[e] = (step + 1) * env.dt; done[e] = True
            te_ = te.numpy() & ~done
            crash |= te_; done |= te_
            if done.all():
                break
        name = f'{os.path.basename(os.path.dirname(os.path.dirname(ck)))}/{os.path.basename(ck)}'
        cells = []
        for ci, cn in enumerate(('C0', 'C1', 'C3')):
            m = scor == ci
            ok = m & ~crash & np.isfinite(t_gate)
            cells.append(f'{cn} t {np.nanmedian(t_gate[ok]):.3f} s (n {ok.sum()}/{m.sum()}, crash {int((crash & m).sum())}) margin p10 {np.percentile(margin[m & ~crash], 10):.3f} m')
        print(f'{name}: ' + ' | '.join(cells), flush=True)
        np.savez(f'/tmp/exit_{os.path.basename(os.path.dirname(os.path.dirname(ck)))}_{os.path.basename(ck)[:-3]}_{os.getpid()}.npz', t=t_gate, crash=crash, margin=margin, corner=scor)


if __name__ == '__main__':
    main()
