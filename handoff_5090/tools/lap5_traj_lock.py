'''(5090 copy for lock-braking events: TR rows also hold the steering angle and the active lock) 12/11 QUALIFIER metric (official: 5-lap run from a standing start, 3 attempts, a crash = scored by waypoints only):
N runs per direction of 5 laps from a standing start at cap 8 with observation noise. Prints per direction: share of runs that
finish all 5 laps (= 1 - crash risk per attempt), the 5-lap total (mean / sd / best), lap 1 (standing) and laps 2-5, and the
chance that the best of 3 attempts finishes. Run from a simulator tree (ad_h2h for the rear friction circle).
usage: python lap5_check.py TRACKSET OVERRIDE CKPT [CKPT ...] [--tracks Qualify1211_l1207,Qualify1211_l1207_rev] [--n 16] [--laps 5]'''
import argparse, os, sys
import numpy as np
import torch
sys.path.insert(0, os.getcwd())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('trackset'); ap.add_argument('override'); ap.add_argument('ckpts', nargs='+')
    ap.add_argument('--tracks', default='Qualify1211_l1207,Qualify1211_l1207_rev')
    ap.add_argument('--n', type=int, default=16); ap.add_argument('--laps', type=int, default=5)
    ap.add_argument('--mode', default='eval'); ap.add_argument('--device', default='cpu'); ap.add_argument('--seed', type=int, default=31)
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/lap5_cfg_{os.getpid()}'
    os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuF1Env, GpuTrackBank
    from utils.observation import get_obs_config
    from utils.vectorize import RunningMeanStd
    args = IL.get_args([])
    dev = torch.device(a.device)
    rms = RunningMeanStd('agent_obs', args.obs_dim)
    rms.load('results/imitation/17init/sim2real', required=True)
    mu = torch.as_tensor(rms.mean, dtype=torch.float32, device=dev)
    sd = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32, device=dev) + 1e-8)
    norm = lambda o: (o - mu) / sd
    tracks = [next(p for p in (os.path.join(a.trackset, d, f + '.npz') for d in ('maps_real', 'maps_hall')) if os.path.isfile(p))
              for f in a.tracks.split(',')]
    bank = GpuTrackBank(tracks, get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    for ck in a.ckpts:
        c = torch.load(ck, map_location='cpu', weights_only=False)
        base = c['base_module'].to(dev).eval()
        teacher = 'phi_module' not in c
        if teacher:
            enc = c['enc_module'].to(dev).eval(); H = 1
        else:
            phi, H = c['phi_module'].to(dev).eval(), int(c['hist'])
        out = [f'== {os.path.basename(os.path.dirname(os.path.dirname(ck)))}/{os.path.basename(ck)} | {os.path.basename(a.override)} | {a.laps} laps from a standing start, cap 8']
        allfin = []
        for t, name in enumerate(('forward', 'reverse')[:len(tracks)]):
            N = a.n
            env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward=dict(([('NOBRAKE_V', float(os.environ['NOBRAKE_V']))] if os.environ.get('NOBRAKE_V') else []) + ([('SLEW_LOW_DOWN', float(os.environ['SLEW_LOW_DOWN']))] if os.environ.get('SLEW_LOW_DOWN') else []) + ([('LOADX_BRAKE', float(os.environ['LOADX_BRAKE'])), ('LOADX_ACC', float(os.environ.get('LOADX_ACC', '1'))), ('LOADX_LEFT_ONLY', os.environ.get('LOADX_LEFT_ONLY', '0') == '1')] if os.environ.get('LOADX_BRAKE') else []) + ([('FRONT_FC_BRAKE', float(os.environ['FRONT_FC_BRAKE']))] if os.environ.get('FRONT_FC_BRAKE') else []) + ([('HYBRID_WIN', tuple(float(q) for q in os.environ['HYBRID_WIN'].split(','))), ('HYBRID_V_SCALE', float(os.environ.get('HYBRID_V_SCALE', '0.8'))), ('HYBRID_V_TIGHT', float(os.environ.get('HYBRID_V_TIGHT', '1.5'))), ('HYBRID_A_BRAKE', float(os.environ.get('HYBRID_A_BRAKE', '3.5'))), ('HYBRID_ALAT', float(os.environ.get('HYBRID_ALAT', '0')))] if os.environ.get('HYBRID_WIN') else []) + ([('HYBRID_TRACKER', os.environ['HYBRID_TRACKER']), ('HYBRID_TRACKER_EST', int(os.environ.get('HYBRID_TRACKER_EST', '1'))), ('HYBRID_TRACKER_WIN', tuple(float(q) for q in os.environ.get('HYBRID_TRACKER_WIN', '21.0,43.0').split(','))), ('HYBRID_TRACKER_TRACKS', os.environ.get('HYBRID_TRACKER_TRACKS', 'Final1215S,FSR'))] if os.environ.get('HYBRID_TRACKER') else []) + ([('START_FREE_CHECK', True)] if os.environ.get('START_FREE_CHECK') == '1' else []) + ([('PROC_NOISE', tuple(float(q) for q in os.environ['PROC_NOISE'].split(',')))] if os.environ.get('PROC_NOISE') else []) + ([('CORNER_DRAG', float(os.environ['CORNER_DRAG']))] if os.environ.get('CORNER_DRAG') else []) + ([('EXPERT_DELAY', float(os.environ['EXPERT_DELAY']))] if os.environ.get('EXPERT_DELAY') else []) + ([('EXPERT_STANLEY', tuple(float(q) for q in os.environ['EXPERT_STANLEY'].split(',')))] if os.environ.get('EXPERT_STANLEY') else []) + ([('EXPERT_INVERT', os.environ['EXPERT_INVERT'] == '1')] if os.environ.get('EXPERT_INVERT') else []) + ([('EXPERT_NOISY', os.environ['EXPERT_NOISY'] == '1')] if os.environ.get('EXPERT_NOISY') else []) + ([('EXPERT_WALL', float(os.environ['EXPERT_WALL']))] if os.environ.get('EXPERT_WALL') else []) + ([('STEER_LEAD', float(os.environ['STEER_LEAD'])), ('STEER_LEAD_WIN', tuple(float(q) for q in os.environ['STEER_LEAD_WIN'].split(',')))] if os.environ.get('STEER_LEAD') else []) + ([('EXPERT_LD', tuple(float(q) for q in os.environ['EXPERT_LD'].split(',')))] if os.environ.get('EXPERT_LD') else []) + ([(k, float(os.environ[k])) for k in ('PUSH_DV', 'PUSH_EPS', 'PUSH_STEER', 'PUSH_SCALE', 'PUSH_ABRAKE') if os.environ.get(k)]) + ([('SECTION_CAPS', tuple(tuple(float(q) for q in p.split(':')) for p in os.environ['SECTION_CAPS'].split(';') if p.strip()))] if os.environ.get('SECTION_CAPS') else []) + ([('SECTION_FLOOR', tuple(tuple(float(q) for q in p.split(':')) for p in os.environ['SECTION_FLOOR'].split(';') if p.strip()))] if os.environ.get('SECTION_FLOOR') else [])), mode=a.mode, obs_noise=True,
                           seed=a.seed + t, bank=bank)
            env.fixed_cap[:] = 8.0
            env.laps = a.laps
            gp = None
            if os.environ.get('GRID_POSE'):                  # (12/14 debate) standing start at the car's grid pose x,y,yaw (+ small jitter)
                gx, gy, gyaw = (float(q) for q in os.environ['GRID_POSE'].split(','))
                rg = np.random.default_rng(a.seed + 100 + t)
                gp = torch.as_tensor(np.stack([gx + rg.normal(0, 0.05, N), gy + rg.normal(0, 0.05, N), gyaw + rg.normal(0, 0.03, N)], 1), dtype=torch.float64, device=dev)
            obs, _ = env.reset(tracks=torch.full((N,), t, dtype=torch.int64, device=dev),
                               start_modes=torch.zeros(N, dtype=torch.int64, device=dev), poses=gp)
            env.max_steps[:] = int(a.laps * 25 / env.dt) + 400        # 25 s per lap at most
            hist = torch.zeros(N, H, obs.shape[1] + 2, dtype=torch.float32, device=dev)
            done = torch.zeros(N, dtype=torch.bool, device=dev); ok = torch.zeros(N, dtype=torch.bool, device=dev)
            total = torch.zeros(N, dtype=torch.float64, device=dev)
            lap_t = [[] for _ in range(N)]; prev_lc = torch.zeros(N, dtype=torch.float64, device=dev)
            TR = []
            for _ in range(int(env.max_steps.max()) + 5):
                with torch.no_grad():
                    z = enc(env.extrinsics()) if teacher else phi(hist)
                    act = base(torch.cat([norm(obs), z], -1)).mean
                hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
                obs, _, _, te, tr, info = env.step(act)
                lock_ = torch.where(env.state[:, 2] > 0, env.steer_left_max, env.steer_right_max)
                TR.append(torch.cat([torch.stack([env.state[:, 0], env.state[:, 1], env.state[:, 3], info['elapsed'].float(), done.float(), env.state[:, 2], lock_], 1).float(), act.float().clamp(-1, 1)], 1).cpu().numpy())   # + (13:30) raw policy actions [steer, speed] (cols 7, 8)
                lc = info['lap_count'].double()
                inc = (lc > prev_lc) & ~done
                for e in torch.nonzero(inc).flatten().tolist():
                    lap_t[e].append(float(info['elapsed'][e]))
                prev_lc = torch.where(done, prev_lc, lc)
                d = (te | tr) & ~done
                ok = torch.where(d, info['success'], ok); total = torch.where(d, info['elapsed'].double(), total)
                done |= te | tr
                if bool(done.all()):
                    break
            okn, tot = ok.cpu().numpy(), total.cpu().numpy()
            if os.environ.get('TRAJ_DUMP'):
                np.savez(os.environ['TRAJ_DUMP'] + f'_{t}.npz', tr=np.array(TR), ok=okn, dt=float(env.dt))
            allfin.append(okn)
            laps = [np.diff([0.0] + lt) for lt in lap_t if len(lt) >= a.laps]
            l1 = np.mean([x[0] for x in laps]) if laps else np.nan
            lr = np.mean([np.mean(x[1:]) for x in laps]) if laps else np.nan
            f = tot[okn]
            p = okn.mean()
            out.append(f'  {name}: finished {okn.sum()}/{N} ({p * 100:.0f} %, best of 3 attempts {100 * (1 - (1 - p) ** 3):.1f} %) | '
                       f'{a.laps}-lap total {f.mean() if len(f) else np.nan:.2f} s (sd {f.std() if len(f) else np.nan:.2f}, best {f.min() if len(f) else np.nan:.2f}) | '
                       f'lap 1 (standing) {l1:.2f} s, laps 2-{a.laps} mean {lr:.2f} s')
            del env
        print('\n'.join(out), flush=True)


if __name__ == '__main__':
    main()
