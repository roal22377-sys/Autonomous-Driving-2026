'''(5090 12/16 20:35) copy of claude/1215-h2h h2h_probe_5090.py whose --trace also saves x, y, the policy steering action and the steering angle
(NEWS 20:25: does the policy steer away from a car 3-8 m ahead on the straight?). Run via h2h_probe_final.py-style flags (see h2h_straight.sh).'''
#!/usr/bin/env python3
'''
# (5090 12/15) copy of h2h_probe_1209.py: paths for this PC, Qualify1214_l1207 default, physics from env vars (LOADX_BRAKE / SLEW_LOW_DOWN / FRONT_FC_BRAKE) like lap5_check
12/09 head-to-head probe: does a (qualifying) model perceive an opponent car? Drives N envs on one course with an
opponent (utils/gpu_h2h.py) ahead at a slower speed and reports per run: contact (crash into the opponent), wall
crashes, passes, time spent trailing (opponent 0-3 m ahead), the closest free distance, and the speed while trailing
vs the opponent's speed. Also prints one scan check (the opponent visible in the policy's LiDAR bins).

    python h2h_probe_1209.py CKPT [--track PATH] [--n 32] [--device cpu] [--steps 2400] [--scale 0.6 0.9]
'''
import argparse
import os
import sys

sys.path.insert(0, os.getcwd())
import numpy as np
import torch

RMA = os.getcwd() + '/'
TRACK = os.path.join(os.getcwd(), '../../handoff_5090/data/carset/maps_real/Qualify1214_l1207.npz')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ckpt')
    ap.add_argument('--track', nargs='+', default=[TRACK], help='one or more tracks (runs spread round-robin)')
    ap.add_argument('--half', type=float, default=0.0, help='share of runs starting half a lap apart (the race start)')
    ap.add_argument('--override', default=RMA + 'configs/task/sim_override_1204_car_main.yaml')
    ap.add_argument('--n', type=int, default=32)
    ap.add_argument('--device', default='cpu')
    ap.add_argument('--steps', type=int, default=2400)
    ap.add_argument('--scale', type=float, nargs=2, default=(0.6, 0.9))
    ap.add_argument('--gap', type=float, nargs=2, default=(3.0, 10.0))
    ap.add_argument('--offset_prob', type=float, default=0.3)
    ap.add_argument('--seed', type=int, default=5)
    ap.add_argument('--prob', type=float, default=1.0, help='share of runs with an opponent (0 = control)')
    ap.add_argument('--trace', default='', help='save per-step traces (npz) to this path')
    ap.add_argument('--planner', type=int, default=0, help='hybrid local planner (overtake offset / trailing cap) in the preview')
    ap.add_argument('--hard_cap', type=int, default=0, help='(12/15) car-like hard speed cap at the trailing speed (agent_node h2hClamp)')
    ap.add_argument('--extra', default='', help='(12/15) extra h2h overrides k=v,... (train_rma_gpu.parse_h2h syntax), e.g. static_prob=0.3,respawn=true')
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/h2h_probe_cfg_{os.getpid()}'
    os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override(RMA + 'results/rma/9/backup/f1tenth.yaml', a.override, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuTrackBank
    from utils.gpu_h2h import GpuH2HEnv
    from utils.observation import get_obs_config
    from utils.vectorize import RunningMeanStd
    args = IL.get_args([])
    dev = torch.device(a.device)
    rms = RunningMeanStd('agent_obs', args.obs_dim)
    rms.load(RMA + 'results/imitation/17init/sim2real', required=True)
    mu = torch.as_tensor(rms.mean, dtype=torch.float32, device=dev)
    sd = torch.sqrt(torch.as_tensor(rms.var, dtype=torch.float32, device=dev) + 1e-8)
    norm = lambda o: (o - mu) / sd        # noqa: E731
    bank = GpuTrackBank(list(a.track), get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    ntr = len(a.track)
    c = torch.load(a.ckpt, map_location='cpu', weights_only=False)
    teacher = c.get('phi_module') is None
    base = c['base_module'].to(dev).eval()
    enc = c['enc_module'].to(dev).eval() if teacher else None
    phi = None if teacher else c['phi_module'].to(dev).eval()
    H = 1 if teacher else int(c['hist'])
    N = a.n
    h2h = dict(prob=a.prob, gap_half_prob=a.half, gap_near=tuple(a.gap), speed_scale=tuple(a.scale), fast_prob=0.0,
               offset_prob=a.offset_prob, planner=bool(a.planner))
    if a.extra:                                    # (12/15) extra overrides (static obstacles, respawns, car safety values)
        from train_rma_gpu import parse_h2h
        h2h.update(parse_h2h(a.extra))
    sys.path.insert(0, os.path.join(os.getcwd(), '../../handoff_5090/tools')); from lap5_check import physics_from_env
    env = GpuH2HEnv(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward={**physics_from_env(), **({'H2H_HARD_CAP': True} if a.hard_cap else {})}, mode='eval', obs_noise=True,
                    seed=a.seed, bank=bank, h2h=h2h)
    env.fixed_cap[:] = 8.0
    tr_of = torch.arange(N, device=dev) % ntr
    obs, _ = env.reset(tracks=tr_of,
                       start_modes=torch.zeros(N, dtype=torch.int64, device=dev))
    # one scan check: the opponent in the policy's LiDAR bins
    obs, _, _, _, _, _ = env.step(torch.zeros(N, 2))
    nb = env.n_bins
    print(f'== planner {a.planner} | {a.ckpt} on {",".join(os.path.basename(t) for t in a.track)}: {N} runs, half-lap starts {a.half}, opponent {a.scale[0]}-{a.scale[1]} x plan, '
          f'{a.gap[0]}-{a.gap[1]} m ahead, {nb} LiDAR bins', flush=True)
    i = int(torch.argmin(env.gap.abs() + (~env.o_on) * 1e9))
    with torch.no_grad():
        lx = env.state[i:i + 1, 0] + env.P['lidar_pos_offset'] * torch.cos(env.state[i:i + 1, 4])
        ly = env.state[i:i + 1, 1] + env.P['lidar_pos_offset'] * torch.sin(env.state[i:i + 1, 4])
        idx = torch.tensor([i], device=dev)
        r_map = env._scan(env.tid[idx], lx, ly, env.state[i:i + 1, 4])
        r_opp = env._opp_ranges(idx, lx, ly, env.state[i:i + 1, 4])
    hitb = torch.isfinite(r_opp[0]) & (r_opp[0] < r_map[0])
    print(f'   scan check env {i}: opponent {float(env.gap[i]):.2f} m ahead on the line, box '
          f'{float(env.o_bl[i]):.2f} x {float(env.o_bw[i]):.2f} m -> {int(hitb.sum())} beams on it, '
          f'nearest {float(r_opp[0][hitb].min()) if hitb.any() else float("nan"):.2f} m '
          f'(map behind it {float(r_map[0][hitb].min()) if hitb.any() else float("nan"):.2f} m)', flush=True)
    hist = torch.zeros(N, H, obs.shape[1] + 2, dtype=torch.float32, device=dev)
    done = torch.zeros(N, dtype=torch.bool, device=dev)
    res = dict(contact=torch.zeros(N, dtype=torch.bool), wall=torch.zeros(N, dtype=torch.bool),
               passes=torch.zeros(N), trail=torch.zeros(N), mind=torch.full((N,), 9.0), succ=torch.zeros(N, dtype=torch.bool),
               laps=torch.zeros(N), t_ot=torch.zeros(N), t_tr=torch.zeros(N), time=torch.full((N,), float('nan')))
    dt = env.dt
    tr_keys = ('gap', 'free', 'v', 'ov', 'mode', 'otd', 'od', 'ey', 'live', 'contact', 'te', 'succ', 'stuck', 's', 'x', 'y', 'act_steer', 'steer', 'srel')
    trace = {k: [] for k in tr_keys}
    for t in range(a.steps):
        with torch.no_grad():
            z = enc(env.extrinsics()) if teacher else phi(hist)
            act = base(torch.cat([norm(obs), z], -1)).mean
        if not teacher:
            hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
        gap_before = env.gap.clone()
        obs, _, _, te, tr, info = env.step(act)
        live = ~done
        ct = (info['h2h_contact'] > 0).cpu() & live.cpu()
        res['contact'] |= ct
        res['wall'] |= (te.cpu() & ~info['success'].cpu() & ~ct & live.cpu())
        res['passes'] += ((info['h2h_overtake'] > 0).cpu() & live.cpu()).float()
        tr_m = ((gap_before > 0) & (gap_before < 3.0)).cpu() & live.cpu()
        res['trail'] += tr_m.float() * dt
        res['t_ot'] += ((info['h2h_mode'] == 1).cpu() & live.cpu()).float() * dt
        res['t_tr'] += ((info['h2h_mode'] == 2).cpu() & live.cpu()).float() * dt
        res['mind'] = torch.where(live.cpu(), torch.minimum(res['mind'], info['h2h_free'].cpu().float()), res['mind'])
        sn = info['success'].cpu() & live.cpu() & ~res['succ']
        res['time'] = torch.where(sn, info['elapsed'].cpu().float(), res['time'])
        res['succ'] |= info['success'].cpu() & live.cpu()
        res['laps'] = torch.where(live.cpu(), info['lap_count'].cpu().float(), res['laps'])
        if a.trace:
            for k, v in (('gap', info['h2h_gap']), ('free', info['h2h_free']), ('v', env.state[:, 3]), ('ov', env.o_v),
                         ('mode', info['h2h_mode']), ('otd', env.ot_d), ('od', env.o_d),
                         ('ey', env.ey_line(torch.arange(N, device=dev))), ('live', live), ('contact', info['h2h_contact']),
                         ('te', te), ('succ', info['success']), ('stuck', info['stuck']), ('s', env.progress),
                         ('x', env.state[:, 0]), ('y', env.state[:, 1]), ('act_steer', act[:, 0]), ('steer', env.state[:, 2]),
                         ('srel', getattr(env, 's_rel', env.state[:, 3] * 0 - 1))):   # (21:20) time since a scenario hold release   # (5090 20:35) + pose / steering
                trace[k].append(v.detach().cpu().float().numpy().copy())
        done |= te | tr
        if bool(done.all()):
            break
    if a.trace:
        np.savez(a.trace, dt=dt, **{k: np.stack(v) for k, v in trace.items()})
    n = N
    print(f'   contact with the opponent {int(res["contact"].sum())}/{n} | wall crash {int(res["wall"].sum())}/{n} | '
          f'finished {int(res["succ"].sum())}/{n} | passes {int(res["passes"].sum())} (runs with >= 1: '
          f'{int((res["passes"] > 0).sum())}) | trailing (0-3 m behind) mean {float(res["trail"].mean()):.1f} s | '
          f'closest free distance median {float(res["mind"].median()) if a.prob > 0 else float("nan"):.2f} m | '
          f'planner {a.planner}: OVERTAKE {float(res["t_ot"].mean()):.1f} s, TRAIL {float(res["t_tr"].mean()):.1f} s per run', flush=True)
    if ntr > 1:
        for k, t in enumerate(a.track):
            m = (tr_of.cpu() == k)
            tt = res['time'][m & res['succ']]
            print(f'     {os.path.basename(t)}: contact {int(res["contact"][m].sum())}/{int(m.sum())} wall {int(res["wall"][m].sum())} '
                  f'finished {int(res["succ"][m].sum())} (2 laps {float(tt.mean()) if tt.numel() else float("nan"):.1f} s) '
                  f'passes {int(res["passes"][m].sum())}', flush=True)


if __name__ == '__main__':
    main()
