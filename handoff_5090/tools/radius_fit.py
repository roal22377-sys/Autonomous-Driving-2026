#!/usr/bin/env python3
'''(5090 12/16 14:30, NEWS 14:20) Fit the car-fit sim's grip at speed to the car's STEADY FULL-LOCK TURNING RADIUS vs speed, using the
training simulator's own dynamics (GpuF1Env.integrate, claude/1215-h2h): for every (mu_scale, csf_scale, CORNER_DRAG) candidate the car
drives in a circle at full lock and a held speed command for 4 s, and the radius R = v / yaw rate is read over the last 1.5 s.
Car targets (NEWS 14:20, run 1335): R 0.88 m at 2.0-2.5 m/s, 1.47 m at 2.5-3.0 m/s (sim CAR_p50: 0.89 / 1.10).

    cd <h2h_code>/src/f1tenth
    python <ad_5090>/handoff_5090/tools/radius_fit.py --cfg <ad_5090>/handoff_5090/eval_1216/CAR_p50.yaml [--targets 2.25:0.88,2.75:1.47]'''
import argparse, itertools, os, sys
import numpy as np
import torch
sys.path.insert(0, os.getcwd())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cfg', required=True); ap.add_argument('--targets', default='2.25:0.88,2.75:1.47')
    ap.add_argument('--mu', default='0.8,0.9,1.0,1.1,1.2,1.3,1.4'); ap.add_argument('--csf', default='0.5,0.6,0.7,0.8,0.9,1.0', help='x the cfg csf_scale_nominal')
    ap.add_argument('--drag', default='0,1.0'); ap.add_argument('--side', default='both', choices=['left', 'right', 'both'])
    ap.add_argument('--device', default='cuda' if torch.cuda.is_available() else 'cpu'); ap.add_argument('--top', type=int, default=10)
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/radfit_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.cfg, tmp)
    import train_il_s2r as IL, yaml
    from utils.gpu_sim import GpuF1Env, GpuTrackBank
    from utils.observation import get_obs_config
    args = IL.get_args([]); dev = torch.device(a.device)
    trk = os.path.join(os.path.dirname(os.path.abspath(a.cfg)), 'tset', 'maps_real', 'Final1215L_l1207.npz')
    bank = GpuTrackBank([trk], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    env = GpuF1Env(args, {'all': bank.paths}, np.zeros(1, int), 1, dev, reward=dict(LOADX_BRAKE=0.2, LOADX_ACC=1.0, LOADX_LEFT_ONLY=False),
                   mode='eval', obs_noise=False, seed=0, bank=bank)
    env.reset(tracks=torch.zeros(1, dtype=torch.int64, device=dev), start_modes=torch.zeros(1, dtype=torch.int64, device=dev))
    g0 = lambda t: float(t[0])                                                    # noqa: E731
    yc = yaml.safe_load(open(a.cfg)); s2r = yc.get('sim2real', yc)
    mu_nom = float(s2r.get('mu_scale_nominal', 1.0)); csf_nom = float(s2r.get('csf_scale_nominal', 1.0))
    nom = dict(mu=g0(env.mu), C_Sf=g0(env.C_Sf), C_Sf_L=g0(env.C_Sf_L), a_acc=g0(env.a_acc), a_brake=g0(env.a_brake), gain=g0(env.speed_gain),
               loadx_b=g0(env.loadx_b), lockL=g0(env.steer_left_max), lockR=g0(env.steer_right_max))
    I_eff = env.P['I'] * (g0(env.iz) if getattr(env, 'iz_on', False) else 1.0)
    CSr = env.P['C_Sr'] * (g0(env.csr) if getattr(env, 'csr_on', False) else 1.0)
    fc = (g0(env.fc_b), g0(env.fc_d)) if getattr(env, 'fc_on', False) else None
    tg = [(float(p.split(':')[0]), float(p.split(':')[1])) for p in a.targets.split(',')]
    sides = {'left': [1.0], 'right': [-1.0], 'both': [1.0, -1.0]}[a.side]
    grid = list(itertools.product([float(q) for q in a.mu.split(',')], [float(q) for q in a.csf.split(',')]))
    dt = float(env.dt); steps = int(4.0 / dt); last = int(1.5 / dt)
    print(f'nominal: mu_scale {mu_nom} csf_scale {csf_nom} (C_Sf {nom["C_Sf"]:.3f}) lock L {nom["lockL"]} R {nom["lockR"]} I {I_eff:.4f} C_Sr {CSr:.3f} | targets {tg}', flush=True)
    rows = []
    for drag in [float(q) for q in a.drag.split(',')]:
        env.CORNER_DRAG = drag
        # one batch: candidates x targets x sides
        vcmd = np.round(np.arange(1.6, 3.81, 0.2), 2)
        cand = [(m, c, v, sd) for (m, c) in grid for v in vcmd for sd in sides]
        n = len(cand)
        Mu = torch.tensor([m / mu_nom * nom['mu'] for m, _, _, _ in cand], dtype=torch.float64, device=dev)
        Cs = torch.tensor([c for _, c, _, _ in cand], dtype=torch.float64, device=dev)
        V = torch.tensor([v for _, _, v, _ in cand], dtype=torch.float64, device=dev)
        SD = torch.tensor([sd for _, _, _, sd in cand], dtype=torch.float64, device=dev)
        lock = torch.where(SD > 0, torch.full_like(SD, nom['lockL']), torch.full_like(SD, nom['lockR'])) * SD
        st = torch.zeros(n, 7, dtype=torch.float64, device=dev); st[:, 3] = V; st[:, 2] = lock
        prm = dict(mu=Mu, C_Sf=Cs * nom['C_Sf'], C_Sf_L=Cs * nom['C_Sf_L'], loadx_b=torch.full_like(Mu, nom['loadx_b']), I=torch.full_like(Mu, I_eff),
                   C_Sr=torch.full_like(Mu, CSr), lowv_scale=torch.ones_like(Mu), a_max=torch.full_like(Mu, nom['a_acc']))
        if fc:
            prm.update(fc_b=torch.full_like(Mu, fc[0]), fc_d=torch.full_like(Mu, fc[1]))
        gain = torch.full_like(Mu, nom['gain']); wz = []; vv = []
        for k in range(steps):
            st, _, _ = env.integrate(st, lock, V, prm, gain)          # hold the speed command V at full lock
            if k >= steps - last:
                wz.append(st[:, 5].abs().clone()); vv.append(st[:, 3].clone())
        w = torch.stack(wz).mean(0); v = torch.stack(vv).mean(0); R = (v / torch.clamp(w, min=1e-3)).cpu().numpy(); v = v.cpu().numpy()
        res = {}
        for i, (m, c, vt, sd) in enumerate(cand):
            res.setdefault((m, c), {}).setdefault(vt, []).append((R[i], v[i]))
        for (m, c), d in res.items():
            va = np.array([np.mean([q for _, q in d[vc]]) for vc in vcmd]); ra = np.array([np.mean([r for r, _ in d[vc]]) for vc in vcmd])
            o = np.argsort(va); va, ra = va[o], ra[o]
            Rs = {vt: float(np.interp(vt, va, ra)) for vt, _ in tg}; Vs = {vt: vt for vt, _ in tg}
            err = float(np.sqrt(np.mean([((Rs[vt] - rt) / rt) ** 2 for vt, rt in tg])))
            rows.append(dict(mu=m, csf=c, drag=drag, R=Rs, V=Vs, err=err))
    rows.sort(key=lambda r: r['err'])
    fmt = lambda r: (f"mu_scale {r['mu']:.2f} csf x{r['csf']:.2f} ({r['csf'] * csf_nom:.3f}) drag {r['drag']:.1f} | " +   # noqa: E731
                     ' '.join(f"R({vt:.2f}) {r['R'][vt]:.2f} m (v {r['V'][vt]:.2f}, a_lat {r['V'][vt] ** 2 / r['R'][vt]:.1f})" for vt, _ in tg) + f" | rel err {100 * r['err']:.1f} %")
    base = min(rows, key=lambda r: (abs(r['mu'] - mu_nom), abs(r['csf'] - 1.0), abs(r['drag'] - 1.0)))
    print('nominal-ish: ' + fmt(base))
    print(f'TOP {a.top}:')
    for r in rows[:a.top]:
        print('  ' + fmt(r))


if __name__ == '__main__':
    main()
