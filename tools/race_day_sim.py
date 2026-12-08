#!/usr/bin/env python3
'''
Race-day simulator check (tools/race_day.py, step 'sim'): the race model (RMA checkpoint: base + phi) drives the given
courses in the training simulator, cap 8, 2 laps from the start line, N runs per course with different noise seeds.
Prints completion and lap times per course (a run that ends early counts as not completed). The setup is that of rma_sections_plan_1208.py (branch
claude/1205-rma-car-sim): the same configs, normalizer and policy loop. Differences: any course files, all courses in one
batch, its own temporary config folder, and completion / flying lap instead of per-section times.

Run from <train_repo>/src/f1tenth with the training python (it imports the GPU simulator code from there):
    python /path/to/tools/race_day_sim.py --override configs/task/sim_override_1204_car_main.yaml --ckpt CKPT \\
        --tracks A.npz A_rev.npz [B.npz ...] [--n 8] [--device cpu]
Machine-readable lines: RESULT <file> <completion %> <ok> <n> <lap1 mean|nan> <flying mean|nan> <flying min|nan> <flying max|nan>
'''
import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())
import numpy as np
import torch


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--override', required=True, help='sim override yaml (relative to src/f1tenth of the train repo)')
    ap.add_argument('--ckpt', required=True)
    ap.add_argument('--tracks', nargs='+', required=True)
    ap.add_argument('--n', type=int, default=8, help='runs per course')
    ap.add_argument('--device', default='cpu')
    ap.add_argument('--cap', type=float, default=8.0)
    ap.add_argument('--seed', type=int, default=11, help='noise seed: the same seed and course count give the same noise '
                    'per run, so two calls (new / old course) are a paired comparison')
    ap.add_argument('--laps', type=int, default=2)
    a = ap.parse_args()
    if not os.path.exists('results/rma/9/backup/f1tenth.yaml'):
        sys.exit('run from <train_repo>/src/f1tenth (results/rma/9/backup/f1tenth.yaml not found)')
    from train_ppo_s2r import merge_sim_override
    tmp = tempfile.mkdtemp(prefix='race_day_sim_')      # not /tmp/rma_sections_cfg: the training side uses that one
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.override, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuF1Env, GpuTrackBank
    from utils.observation import get_obs_config
    from utils.vectorize import RunningMeanStd
    args = IL.get_args([])
    try:
        args['laps'] = a.laps                              # GpuF1Env reads args.get('laps', 1)
    except TypeError:
        setattr(args, 'laps', a.laps)
    dev = torch.device(a.device)
    rms = RunningMeanStd('agent_obs', args.obs_dim)
    rms.load('results/imitation/17init/sim2real', required=True)
    mu = torch.as_tensor(rms.mean, dtype=torch.float32, device=dev)
    sd = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32, device=dev) + 1e-8)
    norm = lambda o: (o - mu) / sd
    tracks = [os.path.abspath(t) for t in a.tracks]
    bank = GpuTrackBank(tracks, get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    c = torch.load(a.ckpt, map_location='cpu', weights_only=False)
    base, phi, H = c['base_module'].to(dev).eval(), c['phi_module'].to(dev).eval(), int(c['hist'])
    T, n = len(tracks), a.n
    N = T * n
    tid = torch.arange(T, device=dev).repeat_interleave(n)
    env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward={}, mode='eval', obs_noise=True,
                   seed=a.seed, bank=bank)
    env.fixed_cap[:] = a.cap
    obs, _ = env.reset(tracks=tid, start_modes=torch.zeros(N, dtype=torch.int64, device=dev))
    hist = torch.zeros(N, H, obs.shape[1] + 2, dtype=torch.float32, device=dev)
    done = torch.zeros(N, dtype=torch.bool, device=dev)
    ok = torch.zeros(N, dtype=torch.bool, device=dev)
    t_end = torch.full((N,), float('nan'), dtype=torch.float64, device=dev)
    rec = []
    for _ in range(int(env.max_steps.max()) + 5):
        with torch.no_grad():
            act = base(torch.cat([norm(obs), phi(hist)], -1)).mean
        hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
        obs, _, _, te, tr, info = env.step(act)
        rec.append(torch.stack([env.elapsed, env.progress, (~done).double()], 1).cpu().numpy())
        d = (te | tr) & ~done
        ok = torch.where(d, info['success'], ok)
        # the env resets finished runs inside step(): env.progress / elapsed are already the new episode's there,
        # info['elapsed'] is the finished one's (the 2-lap time of a completed run)
        t_end = torch.where(d, info['elapsed'].to(torch.float64), t_end)
        done |= te | tr
        if bool(done.all()):
            break
    R = np.stack(rec, 1)                                   # [N, steps, (elapsed, progress, alive)]
    ok = ok.cpu().numpy()
    t_end = t_end.cpu().numpy()
    print(f'model {a.ckpt}, override {a.override}, cap {a.cap:g}, {n} runs per course, {a.laps} laps, '
          f'max steps {int(env.max_steps.max())}, {a.device}', flush=True)
    for t, path in enumerate(tracks):
        L = float(bank.L[t])
        lap1, fly = [], []
        for e in range(t * n, (t + 1) * n):
            r = R[e][R[e][:, 2] > 0]
            pg, tm = r[:, 1], r[:, 0]
            if len(pg) and pg.max() >= L:
                t1 = tm[np.argmax(pg >= L)]
                lap1.append(t1)
                if ok[e] and np.isfinite(t_end[e]) and a.laps == 2:
                    fly.append(t_end[e] - t1)
        k = int(ok[t * n:(t + 1) * n].sum())
        f = lambda v: f'{np.mean(v):.2f} s ({np.min(v):.2f}-{np.max(v):.2f})' if v else '-'
        print(f'{os.path.basename(path)}: completion {k / n * 100:.0f}% ({k}/{n}) | lap 1 (standing start) {f(lap1)} | '
              f'lap 2 (flying) {f(fly)}', flush=True)
        g = lambda v, fn: f'{fn(v):.3f}' if v else 'nan'
        print(f'RESULT {path} {k / n * 100:.1f} {k} {n} {g(lap1, np.mean)} {g(fly, np.mean)} {g(fly, np.min)} '
              f'{g(fly, np.max)}', flush=True)


if __name__ == '__main__':
    main()
