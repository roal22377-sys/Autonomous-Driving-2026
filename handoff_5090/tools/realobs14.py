'''Real-observation hairpin-entry test (12/13): feed the CAR's recorded observations (replays of 12/13 runs, normalized obs) to
a model, with its own adaptation latent rebuilt from those observations and its own actions (open loop), and report the speed
it commands in the entry window of the two left hairpins (0.6 .. 0.2 s before the slowest point of each real pass).
12/13 model 91: ~0.9 m/s at -0.3 s (over-braking, driven by the LiDAR view); on 12/11 the same model commanded ~2.2.
usage: python realobs_entry.py CKPT [CKPT ...]   (run from any dir; CPU)'''
import os, sys, numpy as np, pandas as pd, torch
CN = os.environ.get('CARNEXT', os.path.expanduser('~/ad_carnext'))   # checkout of claude/1205-car-next (car logs)
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'car_replays')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'src', 'f1tenth'))
import utils.rma_nets  # noqa: F401
v_of = lambda a: 3.75 * a + 4.25
import json
PLACES = json.loads(os.environ.get('PLACES14', '{"C0": [9.03, 3.94], "C1": [-8.56, 4.32], "C3": [-8.26, -0.16]}'))   # Qualify1214 apexes
OFFS = (-0.6, -0.4, -0.2, 0.0, 0.2, 0.4)


def windows(run):
    z = np.load(f'{T}/z{run}.npz'); St = z['s']
    D = np.load(f'{T}/d{run}.npz')['drive']
    n = min(len(St), len(D)); St, D = St[:n], D[:n]
    d = pd.read_csv(f'{CN}/logs/run_1214_{run}_extracted/driving.csv')
    a = d[d['mode'].astype(str).str.contains('auto', na=False) & (d.loc_valid > 0)].dropna(subset=['loc_x'])
    t, x, y, v = a.t.values, a.loc_x.values, a.loc_y.values, a.odom_speed.values
    out = {}
    for name, pl in PLACES.items():
        near = np.flatnonzero(np.hypot(x - pl[0], y - pl[1]) < 1.2)
        passes = [p for p in (np.split(near, np.flatnonzero(np.diff(near) > 20) + 1) if len(near) else []) if len(p) >= 5]
        idx = []
        for p in passes:
            tk = t[p[np.argmin(v[p])]]
            idx.append([int(np.argmin(np.abs(D[:, 0] - (tk + o)))) for o in OFFS])
        out[name] = np.array(idx)
    return St, out


def model_commands(ck_path, St):
    ck = torch.load(ck_path, map_location='cpu', weights_only=False)
    base, phi, H = ck['base_module'].eval(), ck['phi_module'].eval(), int(ck['hist'])
    hist = torch.zeros(1, H, St.shape[1] + 2)
    V = np.zeros(len(St))
    with torch.no_grad():
        for k in range(len(St)):
            s = torch.as_tensor(St[k][None], dtype=torch.float32)
            a = torch.clamp(base(torch.cat([s, phi(hist)], -1)).mean, -1, 1)
            hist = torch.cat([hist[:, 1:], torch.cat([s, a], 1)[:, None]], 1)
            V[k] = v_of(float(a[0, 1]))
    return V


if __name__ == '__main__':
    data = {run: windows(run) for run in os.environ.get('RUNS14', '2103').split(',')}
    print('commanded speed [m/s] at ' + ' '.join(f'{o:+.1f}' for o in OFFS) + ' s around the slowest point (median over the real passes), plus the model min command in -0.6..+0.4')
    for ck in sys.argv[1:]:
        name = os.path.basename(os.path.dirname(os.path.dirname(ck))) + '/' + os.path.basename(ck)
        parts = []
        for run, (St, W) in data.items():
            V = model_commands(ck, St)
            for pl, idx in W.items():
                if len(idx):
                    med = np.median(V[idx], 0); mn = np.median([V[i[0]:i[-1] + 1].min() for i in idx])
                    parts.append(f'{run} {pl}: ' + ' '.join(f'{q:.2f}' for q in med) + f' | min {mn:.3f}')
        print(f'{name}: ' + ' | '.join(parts), flush=True)
