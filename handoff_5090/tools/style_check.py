'''12/10 NEW-COURSE robustness on CPU (GPU is full during training): every held-out style track (maps_style_1203/*/eval,
never trained on; layouts in the 2025 final / qualifier style) x --reps random cars, cap 8, 2 laps, obs noise.
Prints completion + mean 2-lap time per family and the failed tracks, for teacher (privileged z) or student (phi) ckpts.
usage (from ad_rmasim/src/f1tenth): python results/rma_main1205/tools_1209/style_check.py TRACKSET OVERRIDE CKPT [CKPT ...]'''
import argparse, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lap5_check import physics_from_env   # (12/14 debate r10) same sim physics as the 5-lap check
import numpy as np
import torch
sys.path.insert(0, os.getcwd())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('trackset'); ap.add_argument('override'); ap.add_argument('ckpts', nargs='+')
    ap.add_argument('--reps', type=int, default=2); ap.add_argument('--steps', type=int, default=2000)
    ap.add_argument('--mode', default='eval'); ap.add_argument('--device', default='cpu')
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/style_check_cfg_{os.getpid()}'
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
    tracks = sorted(glob.glob(os.path.join(a.trackset, 'maps_style_1203', '*', 'eval', '*.npz')))
    fam = [os.path.basename(os.path.dirname(os.path.dirname(p))) for p in tracks]
    bank = GpuTrackBank(tracks, get_obs_config(args)['preview'], None, dev, workers=8, verbose=False)
    T = len(tracks); N = T * a.reps
    tid = torch.arange(N, device=dev) % T
    for ck in a.ckpts:
        c = torch.load(ck, map_location='cpu', weights_only=False)
        base = c['base_module'].to(dev).eval()
        teacher = 'phi_module' not in c
        if teacher:
            enc = c['enc_module'].to(dev).eval(); H = 1
        else:
            phi, H = c['phi_module'].to(dev).eval(), int(c['hist'])
        env = GpuF1Env(args, {'all': bank.paths}, np.zeros(N, int), N, dev, reward=physics_from_env(), mode=a.mode, obs_noise=True, seed=int(os.environ.get('UNSEEN_SEED', '21')), bank=bank)
        env.fixed_cap[:] = 8.0
        env.laps = 2
        obs, _ = env.reset(tracks=tid, start_modes=torch.zeros(N, dtype=torch.int64, device=dev))
        env.max_steps[:] = a.steps
        hist = torch.zeros(N, H, obs.shape[1] + 2, dtype=torch.float32, device=dev)
        done = torch.zeros(N, dtype=torch.bool, device=dev); ok = torch.zeros(N, dtype=torch.bool, device=dev)
        tl = torch.zeros(N, dtype=torch.float64, device=dev)
        for _ in range(a.steps + 5):
            with torch.no_grad():
                z = enc(env.extrinsics()) if teacher else phi(hist)
                act = base(torch.cat([norm(obs), z], -1)).mean
            hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), act], 1)[:, None]], 1)
            obs, _, _, te, tr, info = env.step(act)
            d = (te | tr) & ~done
            ok = torch.where(d, info['success'], ok); tl = torch.where(d, info['elapsed'].double(), tl)
            done |= te | tr
            if bool(done.all()):
                break
        okn, tln, tn = ok.cpu().numpy(), tl.cpu().numpy(), tid.cpu().numpy()
        out = [f'== {os.path.basename(os.path.dirname(os.path.dirname(ck)))}/{os.path.basename(ck)} | {os.path.basename(a.override)} | '
               f'ALL {okn.mean() * 100:.1f}% ({okn.sum()}/{N}) 2-lap {tln[okn].mean():.2f} s']
        for f in sorted(set(fam)):
            m = np.array([fam[t] == f for t in tn])
            out.append(f'{f} {okn[m].mean() * 100:.1f}% ({okn[m].sum()}/{m.sum()}) {tln[m & okn].mean():.2f} s')
        bad = sorted({os.path.basename(tracks[t])[:-4] for t, o in zip(tn, okn) if not o})
        print(' | '.join(out) + f' | failed: {" ".join(bad)}', flush=True)


if __name__ == '__main__':
    main()
