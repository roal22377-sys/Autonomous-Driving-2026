#!/usr/bin/env python3
'''(5090 12/16, NEWS 12:35 item 3) RE-FIT the car-fit simulator from car logs: replay the car's own commands through the TRAINING
simulator's dynamics (GpuF1Env.integrate of claude/1215-h2h = the exact model the policy trains on) for many parameter candidates at
once on the GPU, and compare multi-step predictions with the logged pose (particle filter) and wheel speed.

Fitted (grid around the config's nominal values): a_brake, rear friction circle rear_fc_brake / rear_fc_drive, CORNER_DRAG,
front csf_scale, mu_scale. Kept at the config's nominal: yaw inertia, csr, steering delay / lock / linkage, speed gain, a_max.

    cd <h2h_code>/src/f1tenth
    python <ad_5090>/handoff_5090/tools/refit_1216.py --cfg <ad_5090>/handoff_5090/eval_1216/CAR_p50.yaml \
        --fit  logs/run_1216_1300_extracted logs/run_1216_1310_extracted ... \
        --held logs/run_1216_1320_extracted ...          [--device cuda] [--H 24] [--every 10] [--top 8]
    (a log argument run:1216_1305 is read straight from the car branch with git show)

Data: driving.csv rows in 'auto' mode with a valid pose; 25 ms grid; segments start every 0.25 s; horizon H steps (0.6 s).
Initial state from the smoothed pose (Savitzky-Golay), wheel speed, yaw rate and sideslip (velocity direction - heading).
Cost = soft-L1 of heading (2 deg), speed (0.2 m/s) and lateral position (0.05 m) errors at 0.15 / 0.3 / 0.45 / 0.6 s.
Segment classes over the window: corner_brake (decel > 3 and |a_lat| > 4 m/s^2: the r161 case), straight_brake, corner, accel.
Runs in ~1-5 min for 5-10 runs (1728 candidates). Fit runs and held-out runs must be different runs (or different laps cut by --t0/--t1).'''
import argparse, itertools, os, sys
import numpy as np
import torch
sys.path.insert(0, os.getcwd())


def load_run(d, dt, t0=None, t1=None):
    import pandas as pd
    df = pd.read_csv(os.path.join(d, 'driving.csv'))
    df = df[(df['mode'] == 'auto') & (df['loc_valid'] == 1)].dropna(subset=['loc_x', 'loc_y', 'loc_yaw', 'odom_speed', 'cmd_speed', 'cmd_steer'])
    if t0 is not None:
        df = df[df['t'] >= t0]
    if t1 is not None:
        df = df[df['t'] <= t1]
    t = df['t'].values
    if len(t) < 80:
        return []
    brk = np.r_[0, np.nonzero(np.diff(t) > 0.15)[0] + 1, len(t)]
    out = []
    for a, b in zip(brk[:-1], brk[1:]):
        if b - a < 80:
            continue
        tt = t[a:b]; g = np.arange(tt[0], tt[-1], dt)
        f = lambda c: np.interp(g, tt, df[c].values[a:b])                       # noqa: E731
        # the PF pose is updated slower than this log (held values = staircase): interpolate between the real updates only
        lx, ly, lyaw = df['loc_x'].values[a:b], df['loc_y'].values[a:b], np.unwrap(df['loc_yaw'].values[a:b])
        upd = np.r_[True, (np.diff(lx) != 0) | (np.diff(ly) != 0) | (np.diff(lyaw) != 0)]
        if upd.sum() < 40:
            continue
        fp = lambda q: np.interp(g, tt[upd], q[upd])                             # noqa: E731
        out.append(dict(run=os.path.basename(d.rstrip('/')), x=fp(lx), y=fp(ly), yaw=fp(lyaw), v=f('odom_speed'),
                        cs=f('cmd_speed'), cd=f('cmd_steer'), pf_hz=float(upd.sum() / (tt[-1] - tt[0]))))
    return out


def segments(chunks, dt, H, every, D, Ds, beta0='zero', ref=0.0):
    from scipy.signal import savgol_filter
    S = []
    for c in chunks:
        n = len(c['x'])
        if n < 9 + H + D + 2:
            continue
        syaw = savgol_filter(c['yaw'], 9, 2)
        sx = savgol_filter(c['x'] + ref * np.cos(c['yaw']), 9, 2); sy = savgol_filter(c['y'] + ref * np.sin(c['yaw']), 9, 2)
        vx = savgol_filter(c['x'] + ref * np.cos(c['yaw']), 15, 2, deriv=1, delta=dt); vy = savgol_filter(c['y'] + ref * np.sin(c['yaw']), 15, 2, deriv=1, delta=dt)
        wz = savgol_filter(c['yaw'], 9, 2, deriv=1, delta=dt)
        v = savgol_filter(c['v'], 7, 2); ax = savgol_filter(c['v'], 9, 2, deriv=1, delta=dt); ay = v * wz
        # (localization glitches) PF pose jumps: heading or position steps the car cannot make in 25 ms (R_min 0.75 m), or such a yaw rate
        dyaw = np.abs(np.diff(c['yaw'], prepend=c['yaw'][0])); dpos = np.hypot(np.diff(c['x'], prepend=c['x'][0]), np.diff(c['y'], prepend=c['y'][0]))
        vm = np.maximum(c['v'], 0.5)
        bad = (dyaw > 1.6 * vm / 0.75 * dt + 0.05) | (dpos > 3.0 * vm * dt + 0.08) | (np.abs(wz) > 1.3 * np.maximum(v, 0.5) / 0.75 + 0.5)   # max yaw rate v / R_min (0.75 m)
        badc = np.convolve(bad.astype(float), np.ones(H + 12), mode='full')[:n] > 0   # any bad sample in [i - 5, i + H + 6]
        for i in range(max(D, Ds, 5), n - H - 1, every):
            if v[i] < 0.8 or badc[min(i + H + 6, n - 1)]:
                continue
            beta = float(np.clip((np.arctan2(vy[i], vx[i]) - syaw[i] + np.pi) % (2 * np.pi) - np.pi, -0.3, 0.3)) if beta0 == 'data' else 0.0
            w = slice(i, i + H + 1)
            cls = ('corner_brake' if ax[w].min() < -3 and np.abs(ay[w]).max() > 4 else 'straight_brake' if ax[w].min() < -3 and np.abs(ay[w]).max() < 2
                   else 'corner' if np.abs(ay[w]).max() > 4 and np.abs(ax[w]).max() < 1.5 else 'accel' if ax[w].max() > 2 else 'other')
            S.append(dict(run=c['run'], cls=cls, s0=np.array([sx[i], sy[i], 0.0, v[i], syaw[i] % (2 * np.pi), wz[i], beta]),
                          cd=c['cd'][i - D:i - D + H], cdi=c['cd'][i - D], cs=c['cs'][i - Ds:i - Ds + H],
                          tgt=np.stack([sx[i + 1:i + H + 1], sy[i + 1:i + H + 1], syaw[i + 1:i + H + 1], v[i + 1:i + H + 1]], 1)))
    return S


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cfg', required=True); ap.add_argument('--fit', nargs='+', required=True); ap.add_argument('--held', nargs='*', default=[])
    ap.add_argument('--track', default=None, help='any track npz (only to build the env); default: the cfg folder tset Final1215L_l1207')
    ap.add_argument('--device', default='cuda' if torch.cuda.is_available() else 'cpu'); ap.add_argument('--H', type=int, default=24)
    ap.add_argument('--every', type=int, default=10); ap.add_argument('--top', type=int, default=8)
    ap.add_argument('--a_brake', default='4.2,4.8,5.3,6.0'); ap.add_argument('--fc_b', default='0.2,0.4,0.6,0.8'); ap.add_argument('--fc_d', default='0.3,0.5,0.7')
    ap.add_argument('--csf', default='0.85,1.0,1.15', help='x the cfg csf_scale_nominal'); ap.add_argument('--mu', default='1.1,1.4,1.7', help='mu_scale (absolute)')
    ap.add_argument('--drag', default='0.3,0.6,1.0,1.4')
    ap.add_argument('--lock', default='1.0', help='x the cfg steering lock (wheel angle per command); csf / mu otherwise absorb a steering-gain error')
    ap.add_argument('--car_branch', default='claude/1205-car-next', help='for run:NAME arguments')
    ap.add_argument('--D', type=int, default=None, help='override the steering delay [steps] (cfg: steer_delay_nominal / dt); a lagging PF heading looks like extra delay')
    ap.add_argument('--beta0', default='data', choices=['zero', 'data'], help='initial sideslip from the pose derivative (clipped +-0.3 rad; lower error on 1216_0122/0127) or 0')
    ap.add_argument('--ref', type=float, default=0.0, help='pose reference point -> model point: shift along the heading [m] (e.g. lr if the PF pose is the rear axle)')
    a = ap.parse_args()
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/refit_cfg_{os.getpid()}'; os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', a.cfg, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuF1Env, GpuTrackBank
    from utils.observation import get_obs_config
    args = IL.get_args([]); dev = torch.device(a.device)
    trk = a.track or os.path.join(os.path.dirname(os.path.abspath(a.cfg)), 'tset', 'maps_real', 'Final1215L_l1207.npz')
    bank = GpuTrackBank([trk], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)
    env = GpuF1Env(args, {'all': bank.paths}, np.zeros(1, int), 1, dev, reward=dict(LOADX_BRAKE=0.2, LOADX_ACC=1.0, LOADX_LEFT_ONLY=False),
                   mode='eval', obs_noise=False, seed=0, bank=bank)
    env.reset(tracks=torch.zeros(1, dtype=torch.int64, device=dev), start_modes=torch.zeros(1, dtype=torch.int64, device=dev))
    dt = float(env.dt); g0 = lambda t: float(t[0])                                 # noqa: E731
    nom = dict(mu=g0(env.mu), C_Sf=g0(env.C_Sf), C_Sf_L=g0(env.C_Sf_L), a_acc=g0(env.a_acc), a_brake=g0(env.a_brake), gain=g0(env.speed_gain),
               loadx_b=g0(env.loadx_b), lockL=g0(env.steer_left_max), lockR=g0(env.steer_right_max), kL=g0(env.scale_l), kR=g0(env.scale_r),
               D=int(env.steer_delay[0]), Ds=int(env.speed_delay[0]), scs=g0(env.speed_cmd_scale), max_steer=float(env.max_steer))
    if a.D is not None:
        nom['D'] = a.D
    if getattr(env, 'fc_on', False):
        nom.update(fc_b=g0(env.fc_b), fc_d=g0(env.fc_d))
    I_eff = env.P['I'] * (g0(env.iz) if getattr(env, 'iz_on', False) else 1.0)
    CSr = env.P['C_Sr'] * (g0(env.csr) if getattr(env, 'csr_on', False) else 1.0)
    import yaml
    yc = yaml.safe_load(open(a.cfg)); s2r = yc.get('sim2real', yc)
    mu_nom = float(s2r.get('mu_scale_nominal', 1.0)); csf_nom = float(s2r.get('csf_scale_nominal', 1.0))
    print(f'nominal (cfg): {nom} | I {I_eff:.4f} C_Sr {CSr:.3f} | mu_scale {mu_nom} csf_scale {csf_nom} | CORNER_DRAG now {env.CORNER_DRAG} | dt {dt}', flush=True)

    def link(cmd_rad):
        x = np.clip(np.abs(cmd_rad) / nom['max_steer'], 0, 1); left = cmd_rad > 0
        lock = np.where(left, nom['lockL'], nom['lockR']); k = np.where(left, nom['kL'], nom['kR'])
        return np.sign(cmd_rad) * lock * x * (k + (1 - k) * x * x)

    def fetch(d):
        '''run:1216_1305 -> logs/run_1216_1305_extracted/driving.csv from the car branch (git show, no checkout)'''
        if not d.startswith('run:'):
            return d
        import subprocess, tempfile
        name = d[4:]; out = os.path.join(tempfile.gettempdir(), f'refit_logs_{os.getpid()}', f'run_{name}_extracted'); os.makedirs(out, exist_ok=True)
        repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        subprocess.run(['git', '-C', repo, 'fetch', '-q', 'origin', a.car_branch], check=False)
        with open(os.path.join(out, 'driving.csv'), 'wb') as f:
            subprocess.run(['git', '-C', repo, 'show', f'origin/{a.car_branch}:logs/run_{name}_extracted/driving.csv'], stdout=f, check=True)
        return out

    def build(dirs):
        ch = [c for d in dirs for c in load_run(fetch(d), dt)]
        S = segments(ch, dt, a.H, a.every, nom['D'], nom['Ds'], a.beta0, a.ref)
        return S
    SF, SH = build(a.fit), build(a.held)
    for nm, S in (('fit', SF), ('held-out', SH)):
        cl = {}
        for s in S:
            cl[s['cls']] = cl.get(s['cls'], 0) + 1
        print(f'{nm}: {len(S)} segments {cl} from {sorted(set(s["run"] for s in S))}', flush=True)
    if not SF:
        sys.exit('no fit segments')

    grid = list(itertools.product(*[[float(q) for q in getattr(a, k).split(',')] for k in ('a_brake', 'fc_b', 'fc_d', 'csf', 'mu', 'lock')]))
    drags = [float(q) for q in a.drag.split(',')]
    HZ = [h for h in (6, 12, 18, 24) if h <= a.H]
    sl1 = lambda z: 2.0 * (torch.sqrt(1.0 + z * z) - 1.0)                       # noqa: E731

    def rollout(S, drag):
        '''returns cost [C, nS] and per-horizon errors for every candidate'''
        C, nS, H = len(grid), len(S), a.H
        G = torch.tensor(grid, dtype=torch.float64, device=dev)                    # [C, 6]
        s0 = torch.tensor(np.stack([s['s0'] for s in S]), dtype=torch.float64, device=dev)
        s0[:, 2] = torch.tensor(link(np.array([s['cdi'] for s in S])), dtype=torch.float64, device=dev)
        lk = G[:, 5][:, None].expand(C, nS).reshape(-1)                            # steering lock scale per candidate
        st = s0[None].expand(C, nS, 7).reshape(-1, 7).clone(); st[:, 2] = st[:, 2] * lk
        stc = torch.tensor(link(np.stack([s['cd'] for s in S])), dtype=torch.float64, device=dev)       # [nS, H]
        spc = torch.tensor(np.stack([s['cs'] for s in S]) * nom['scs'], dtype=torch.float64, device=dev)
        tgt = torch.tensor(np.stack([s['tgt'] for s in S]), dtype=torch.float64, device=dev)            # [nS, H, 4]
        rep = lambda t: t[:, None].expand(C, nS).reshape(-1)                         # noqa: E731
        a_br, fcb, fcd = rep(G[:, 0]), rep(G[:, 1]), rep(G[:, 2])
        mu = rep(G[:, 4]) / mu_nom * nom['mu']; csf = rep(G[:, 3])
        prm = dict(mu=mu, C_Sf=csf * nom['C_Sf'], C_Sf_L=csf * nom['C_Sf_L'], loadx_b=torch.full_like(mu, nom['loadx_b']), fc_b=fcb, fc_d=fcd,
                   I=torch.full_like(mu, I_eff), C_Sr=torch.full_like(mu, CSr), lowv_scale=torch.ones_like(mu))
        gain = torch.full_like(mu, nom['gain'])
        env.CORNER_DRAG = drag
        cost = torch.zeros(C * nS, dtype=torch.float64, device=dev); errs = {}
        for k in range(H):
            sp = spc[:, k].repeat(C); sr = stc[:, k].repeat(C) * lk
            prm['a_max'] = torch.where(sp < st[:, 3] - 1e-3, a_br, torch.full_like(a_br, nom['a_acc']))
            st, _, _ = env.integrate(st, sr, sp, prm, gain)
            if (k + 1) in HZ:
                tg = tgt[:, k].repeat(C, 1)
                eyaw = torch.remainder(st[:, 4] - tg[:, 2] + np.pi, 2 * np.pi) - np.pi
                elat = -(st[:, 0] - tg[:, 0]) * torch.sin(tg[:, 2]) + (st[:, 1] - tg[:, 1]) * torch.cos(tg[:, 2])
                ev = st[:, 3] - tg[:, 3]
                cost += sl1(eyaw / np.radians(2.0)) + sl1(ev / 0.2) + sl1(elat / 0.05)
                errs[k + 1] = (eyaw.abs().view(C, nS), ev.abs().view(C, nS), elat.abs().view(C, nS))
        return cost.view(C, nS) / len(HZ), errs

    def summarize(S, cost):
        cls = np.array([s['cls'] for s in S]); out = {'all': cost.mean(1)}
        for c in ('corner_brake', 'straight_brake', 'corner', 'accel'):
            m = torch.tensor(cls == c, device=dev)
            if bool(m.any()):
                out[c] = cost[:, m].mean(1)
        return out

    res = []
    for drag in drags:
        cf, ef = rollout(SF, drag); sf = summarize(SF, cf)
        if SH:
            ch, eh = rollout(SH, drag); sh = summarize(SH, ch)
        for i, gv in enumerate(grid):
            res.append(dict(drag=drag, g=gv, fit={k: float(v[i]) for k, v in sf.items()},
                            held={k: float(v[i]) for k, v in sh.items()} if SH else {},
                            e06=[float(x[i].mean()) for x in ef[max(HZ)]]))
    # baseline = cfg nominal (nearest grid point to the nominal, at the cfg's CORNER_DRAG = what careval uses: 1.0)
    def tag(r):
        ab, fb, fd, cs, mu, lk = r['g']
        return f"a_brake {ab:.1f} fc_b {fb:.1f} fc_d {fd:.1f} csf x{cs:.2f} ({cs * csf_nom:.3f}) mu_scale {mu:.2f} lock x{lk:.2f} drag {r['drag']:.1f}"
    def line(r):
        f = r['fit']; h = r['held']
        cb = lambda d: ' '.join(f"{k[:6]} {d[k]:.3f}" for k in ('all', 'corner_brake', 'corner', 'straight_brake', 'accel') if k in d)   # noqa: E731
        return f"{tag(r)} | fit {cb(f)} | held {cb(h) if h else '-'} | 0.6 s err yaw {np.degrees(r['e06'][0]):.1f} deg v {r['e06'][1]:.2f} lat {r['e06'][2]:.3f}"
    base = min(res, key=lambda r: (abs(r['drag'] - 1.0), abs(r['g'][0] - nom['a_brake']), abs(r['g'][1] - nom.get('fc_b', 0.4)),
                                    abs(r['g'][2] - nom.get('fc_d', 0.5)), abs(r['g'][3] - 1.0), abs(r['g'][4] - mu_nom), abs(r['g'][5] - 1.0)))
    print('\nBASELINE (cfg nominal, drag 1.0):\n  ' + line(base))
    _, eb = rollout(SF, base['drag']); ib = res.index(base) % len(grid)
    print('  baseline fit error by horizon: ' + ' | '.join(f'{h * dt:.2f} s yaw {np.degrees(float(e[0][ib].mean())):.1f} deg v {float(e[1][ib].mean()):.2f} lat {float(e[2][ib].mean()):.3f}' for h, e in sorted(eb.items())))
    print(f'\nTOP {a.top} by FIT cost (all segments):')
    for r in sorted(res, key=lambda r: r['fit']['all'])[:a.top]:
        print('  ' + line(r))
    if any('corner_brake' in r['fit'] for r in res):
        print(f'\nTOP {a.top} by FIT cost on corner_brake segments (r161 case):')
        for r in sorted([r for r in res if 'corner_brake' in r['fit']], key=lambda r: r['fit']['corner_brake'])[:a.top]:
            print('  ' + line(r))
    best = min(res, key=lambda r: r['fit']['all'])
    ab, fb, fd, cs, mu, lk = best['g']
    print(f'\nSUGGESTED cfg / training values (check held-out first): a_brake_nominal {ab} | rear_fc_brake_nominal {fb} | rear_fc_drive_nominal {fd} | '
          f'csf_scale_nominal {cs * csf_nom:.4f} | mu_scale_nominal {mu} | steer_left/right_max x{lk} | training corner_drag={best["drag"]} (careval CORNER_DRAG={best["drag"]})')


if __name__ == '__main__':
    main()
