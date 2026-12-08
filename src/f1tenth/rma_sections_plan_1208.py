#!/usr/bin/env python3
'''
12/08 (from rma_sections_1205.py): per 5 m of the RACE LINE, one lap from 2 m after the start: driven time vs the line's
own speed plan (raceline_v), minimum speed, share of time at full lock, max lateral acceleration. With
configs/task/sim_eval_car1208.yaml it estimates the car lap (car-matched sim).

12/05 checkpoint selection: section times on the car course (Qualify1202 forward / reverse, 12/05 MLTS lines).
For each checkpoint (pi + phi): N runs per direction (eval car, cap 8, localization noise on, different noise seeds,
2 laps from the start line): completion, lap times, and per 5 m section of the course (centerline distance from the
start line) the time through it, the minimum speed and the run-to-run spread. Sections with a minimum speed under
2.5 m/s are the hairpins. (Centerline curvature from the occupancy map is too noisy to find the corners.)

    cd src/f1tenth
    python rma_sections_1205.py TRACKSET OVERRIDE CKPT [CKPT ...] [--n 8] [--device cuda]
'''
import argparse
import os
import sys

sys.path.insert(0, os.getcwd())
import numpy as np
import torch


def sections(L, seg=5.0):
    n = max(1, int(round(L / seg)))
    e = np.linspace(0.0, L, n + 1)
    return [(e[i], e[i + 1]) for i in range(n)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('trackset')
    ap.add_argument('override')
    ap.add_argument('ckpts', nargs='+')
    ap.add_argument('--n', type=int, default=8)
    ap.add_argument('--device', default='cuda')
    ap.add_argument('--max_steps', type=int, default=0, help='test: stop after this many steps')
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = '/tmp/rma_sections_cfg'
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
    tracks = [os.path.join(a.trackset, 'maps_real', f) for f in ('Qualify1202.npz', 'Qualify1202_rev.npz')]
    bank = GpuTrackBank(tracks, get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    for ck in a.ckpts:
        c = torch.load(ck, map_location='cpu', weights_only=False)
        base, phi, H = c['base_module'].to(dev).eval(), c['phi_module'].to(dev).eval(), int(c['hist'])
        print(f'== {ck}', flush=True)
        for t, name in enumerate(('forward', 'reverse')):
            N = a.n
            env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward={}, mode='eval', obs_noise=True,
                           seed=11 + t, bank=bank)
            env.fixed_cap[:] = 8.0
            obs, _ = env.reset(tracks=torch.full((N,), t, dtype=torch.int64, device=dev),
                               start_modes=torch.zeros(N, dtype=torch.int64, device=dev))
            L = float(bank.L[t])
            hist = torch.zeros(N, H, obs.shape[1] + 2, dtype=torch.float32, device=dev)
            done = torch.zeros(N, dtype=torch.bool, device=dev)
            ok = torch.zeros(N, dtype=torch.bool, device=dev)
            rec = []
            steps = int(env.max_steps.max()) + 5 if not a.max_steps else a.max_steps
            for _ in range(steps):
                with torch.no_grad():
                    act = base(torch.cat([norm(obs), phi(hist)], -1)).mean
                hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
                obs, _, _, te, tr, info = env.step(act)
                rec.append(torch.stack([env.elapsed, env.progress, env.state[:, 3], (~done).double(), env.state[:, 0], env.state[:, 1], env.state[:, 2].abs() / torch.where(env.state[:, 2] > 0, env.steer_left_max, env.steer_right_max), env.state[:, 3] * env.state[:, 5]], 1).cpu().numpy())
                d = (te | tr) & ~done
                ok = torch.where(d, info['success'], ok)
                done |= te | tr
                if bool(done.all()):
                    break
            R = np.stack(rec, 1)
            import numpy as _np
            z = _np.load(tracks[t], allow_pickle=True); P = z['raceline'].astype(float); V = z['raceline_v'].astype(float)
            ds = _np.linalg.norm(_np.diff(_np.r_[P, P[:1]], axis=0), axis=1); vm = 0.5 * (V + _np.r_[V[1:], V[:1]])
            Ls = _np.r_[0, _np.cumsum(ds)]; Tp = _np.r_[0, _np.cumsum(ds / vm)]
            nsec = int(round(Ls[-1] / 5)); edges = _np.linspace(0, Ls[-1], nsec + 1)
            drv = {i: [] for i in range(nsec)}; extra = {i: [] for i in range(nsec)}
            for e in range(N):
                r = R[e][R[e][:, 3] > 0]
                L0 = float(bank.L[t]); m = (r[:, 1] >= 2.0) & (r[:, 1] <= L0 + 2.0)   # one lap from 2 m after the start
                r = r[m]
                idx = _np.array([int(_np.argmin(_np.linalg.norm(P - q, axis=1))) for q in r[:, 4:6]])
                sl = Ls[idx]; sl = _np.unwrap(sl / Ls[-1] * 2 * _np.pi) * Ls[-1] / (2 * _np.pi)
                for i in range(nsec):
                    for off in (0.0, Ls[-1], -Ls[-1]):
                        a_, b_ = edges[i] + off, edges[i + 1] + off
                        if sl.min() <= a_ and sl.max() >= b_:
                            ia, ib = _np.argmax(sl >= a_), _np.argmax(sl >= b_)
                            seg = r[ia:ib + 1]
                            drv[i].append(r[ib, 0] - r[ia, 0]); extra[i].append((seg[:, 2].min(), (seg[:, 6] > 0.97).mean(), _np.abs(seg[:, 7]).max()))
                            break
            print(f'  {name}: per 5 m of the RACE LINE (one lap): driven vs plan', flush=True)
            tot_d = tot_p = 0
            for i in range(nsec):
                tp = _np.interp(edges[i + 1], Ls, Tp) - _np.interp(edges[i], Ls, Tp)
                pv = V[(Ls[:-1] >= edges[i]) & (Ls[:-1] <= edges[i + 1])].min()
                if drv[i]:
                    x = _np.array(extra[i]); td = _np.mean(drv[i]); tot_d += td; tot_p += tp
                    print(f'    line {edges[i]:5.1f}-{edges[i+1]:5.1f} m: driven {td:.2f} s plan {tp:.2f} s (+{td - tp:.2f}) | vmin {x[:, 0].mean():.2f} plan {pv:.2f} | full lock {x[:, 1].mean() * 100:.0f}% | max a_lat {x[:, 2].mean():.1f}', flush=True)
            print(f'    sum: driven {tot_d:.2f} plan {tot_p:.2f} (+{tot_d - tot_p:.2f})', flush=True)
            continue                                   # [N, T, 4]: elapsed, progress, speed, alive
            secs = sections(L)
            laps, rows = {0: [], 1: []}, {i: [] for i in range(len(secs))}
            for e in range(N):
                r = R[e][R[e][:, 3] > 0]
                tm, pg, v = r[:, 0], r[:, 1], r[:, 2]
                for lap in range(2):
                    if pg.max() >= (lap + 1) * L:
                        t1 = tm[np.argmax(pg >= (lap + 1) * L)]
                        t0 = tm[np.argmax(pg >= lap * L)] if lap else 0.0
                        laps[lap].append(t1 - t0)
                    for i, (sa, sb) in enumerate(secs):
                        pa = sa + lap * L          # progress from the start line (start mode 0 = the line)
                        pb = sb + lap * L
                        if pg.max() >= pb:
                            ia, ib = np.argmax(pg >= pa), np.argmax(pg >= pb)
                            rows[i].append((tm[ib] - tm[ia], v[ia:ib + 1].min()))
            okn = ok.cpu().numpy()
            f = lambda x: f'{np.mean(x):.2f} s (sd {np.std(x):.2f}, n {len(x)})' if x else '-'
            print(f'  {name}: completion {okn.mean() * 100:.0f}% ({okn.sum()}/{N}) | lap 1 (standing start) {f(laps[0])} | '
                  f'lap 2 (flying) {f(laps[1])}', flush=True)
            for i, (sa, sb) in enumerate(secs):
                x = np.array(rows[i])
                if len(x):
                    tag = 'hairpin' if x[:, 1].mean() < 2.5 else ''
                    print(f'    {sa:5.1f}-{sb:5.1f} m: {x[:, 0].mean():.2f} s (sd {x[:, 0].std():.2f}) | min speed '
                          f'{x[:, 1].mean():.2f} m/s | n {len(x)} {tag}', flush=True)
            del env


if __name__ == '__main__':
    main()
