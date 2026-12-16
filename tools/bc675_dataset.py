#!/usr/bin/env python3
'''
(12/17, Codex r188 section 8) BC dataset from car logs for fine-tuning 675@50M on the hairpin + S zone.

For every /drive the car published (drive.csv; header.stamp = the scan's stamp) the policy input is rebuilt the way the node
built it (agent_node.py scanCallbackImpl / trackPreview / getObs), with the 675 config:
  - LiDAR: that scan (scan.npz, matched by stamp), the node's pooling (make_observation)
  - speed: the latest /odom twist before the command
  - action history (obs) and the RMA history action slot: the command the car actually SENT (drive.csv), normalized
    like pushHistories (steer / 0.5, speed -> [-1, 1] over [0.5, 8.0]); the donor runs drove other models (622, 228, hpa),
    so their own command history is part of the state
  - preview: CarPreview.features_from_pose on the pose the car PUBLISHED for that scan (loc_pose.csv = the pose its preview
    was computed from; frame map = valid, map_lost = not valid), speed cap 8
  - resets: a /drive without a loc_pose (race HOLD publishes a zero command and resets the histories) or with a /teleop
    message in the 0.25 s before (TELEOP_HOLD) -> histories reset, as on the car
Outputs per run (npz): obs (normalized, N x 132), rows (N x 134 = [obs_norm, a_sent]; the RMA history of step k is rows[k-240:k]
within the segment), seg0 (segment start of each step), a_sent (N x 2), a675 (675's deterministic output on the rebuilt input),
s (station on the l1207 race line of Final1216L_l1207, from the published pose moved to the sim reference point), d, valid,
t (bag time), stamp, v_odom, raw policy speed / steer target. A check: a675 vs a_sent on the 675 run (2312).

    python3 tools/bc675_dataset.py RUN [RUN ...] --out DIR
'''
import argparse
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
CFG = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config/agent_preview_race675g_finL_vgm_h2h.yaml')
COURSE = os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz')


def load_node(cfg_path, overrides):
    import agent_replay as ar
    from ruamel.yaml import YAML
    params = dict(YAML().load(open(cfg_path))['agent_node']['ros__parameters'])
    params.update(overrides)
    os.chdir(REPO)
    ar.install_ros_stubs()
    ar._Node.PARAMS = params
    import importlib.util
    spec = importlib.util.spec_from_file_location('agent_node', ar.NODE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    node = mod.AgentNode()
    return node, mod, params


class Station:
    '''continuous projection on the closed l1207 race line'''
    def __init__(self, course):
        z = np.load(course)
        self.xy = np.asarray(z['raceline'], float)[:, :2]
        d = np.diff(np.r_[self.xy, self.xy[:1]], axis=0)
        self.seg = d
        self.len = np.hypot(d[:, 0], d[:, 1])
        self.s0 = np.r_[0.0, np.cumsum(self.len)[:-1]]
        self.L = float(self.len.sum())

    def project(self, x, y):
        p = np.array([x, y])
        rel = p[None] - self.xy
        u = np.clip((rel * self.seg).sum(1) / np.maximum(self.len ** 2, 1e-9), 0, 1)
        q = self.xy + u[:, None] * self.seg
        dd = np.hypot(*(p[None] - q).T)
        i = int(np.argmin(dd))
        cr = self.seg[i, 0] * rel[i, 1] - self.seg[i, 1] * rel[i, 0]
        return (self.s0[i] + u[i] * self.len[i]) % self.L, float(np.sign(cr) * dd[i]), \
            float(np.arctan2(self.seg[i, 1], self.seg[i, 0]))


def build(run, node, mod, out_dir, st):
    from utils.observation import make_observation, ActionHistory
    import torch
    log = os.path.join(REPO, 'logs', f'run_1216_{run}_extracted')
    drv = pd.read_csv(f'{log}/drive.csv')
    lp = pd.read_csv(f'{log}/loc_pose.csv')
    od = pd.read_csv(f'{log}/odom.csv')
    tel = pd.read_csv(f'{log}/teleop.csv') if os.path.exists(f'{log}/teleop.csv') else pd.DataFrame({'t': []})
    z = np.load(f'{log}/scan.npz')
    sc_stamp, R = z['stamp'], z['ranges']
    sc_idx = {round(float(s), 4): i for i, s in enumerate(sc_stamp)}
    lp_idx = {round(float(s), 4): i for i, s in enumerate(lp['header.stamp'].values)}
    od_t, od_v = od['t'].values, od['twist.twist.linear.x'].values
    tel_t = np.sort(tel['t'].values) if len(tel) else np.zeros(0)
    args = node.prim.args
    H = node.actor.H
    obs_dim = node.obs_dim
    hist = ActionHistory(node.obs_cfg['history']['length'])
    cp = node.carpv
    cp.hint, cp.was_valid, cp.rev = None, False, 0
    if not cp.started:
        cp.started = True
    N = len(drv)
    OBS = np.zeros((N, obs_dim), np.float32)
    ROWS = np.zeros((N, obs_dim + 2), np.float32)
    SEG0 = np.zeros(N, np.int64)
    A = np.zeros((N, 2), np.float32)
    S = np.full(N, np.nan); D = np.full(N, np.nan); EPSI = np.full(N, np.nan)
    VAL = np.zeros(N, bool); USE = np.zeros(N, bool); VOD = np.zeros(N)
    PREV = np.zeros((N, 18), np.float32)
    seg0 = 0
    n_miss_scan = n_reset = 0
    for k in range(N):
        r = drv.iloc[k]
        stamp, tb = float(r['header.stamp']), float(r['t'])
        steer, speed = float(r['drive.steering_angle']), float(r['drive.speed'])
        a_s = np.clip([steer / (args.max_steer * 1.0), mod.normalize_speed(speed, args.min_speed, args.max_speed)], -1, 1)
        A[k] = a_s
        key = round(stamp, 4)
        si = sc_idx.get(key)
        li = lp_idx.get(key)
        tel_on = len(tel_t) and np.any((tel_t <= tb) & (tel_t > tb - 0.25))
        if si is None or li is None or tel_on:
            # race HOLD (zero command, histories reset) / keyboard / scan not recorded: reset, nothing pushed
            hist.reset()
            seg0 = k + 1
            n_reset += 1
            if si is None:
                n_miss_scan += 1
            SEG0[k] = seg0
            continue
        x, y = float(lp['pose.position.x'].iloc[li]), float(lp['pose.position.y'].iloc[li])
        qz, qw = float(lp['pose.orientation.z'].iloc[li]), float(lp['pose.orientation.w'].iloc[li])
        yaw = 2 * np.arctan2(qz, qw)
        valid = str(lp['header.frame_id'].iloc[li]) == 'map'
        feat, _, _, _ = cp.features_from_pose(np.array([x, y, yaw]), valid, {}, 8.0)
        j = np.searchsorted(od_t, tb - 0.012) - 1
        v = float(od_v[max(j, 0)])
        obs = make_observation(np.asarray(R[si][:1080], float), v, node.obs_cfg, hist, 8.0, feat)
        o_n = np.asarray(node.obs_rms.normalize(obs), np.float32)
        OBS[k] = o_n
        ROWS[k, :obs_dim] = o_n
        ROWS[k, obs_dim:] = a_s
        SEG0[k] = seg0
        xr, yr = x + 0.04 * np.cos(yaw), y + 0.04 * np.sin(yaw)       # base_link -> sim reference (laser 0.13 -> 0.17)
        s_, d_, h_ = st.project(xr, yr)
        S[k], D[k], EPSI[k] = s_, d_, (yaw - h_ + np.pi) % (2 * np.pi) - np.pi
        VAL[k], USE[k], VOD[k] = valid, True, v
        PREV[k] = feat
        hist.push(a_s)
    # 675 and the run's own model (donor) on the rebuilt inputs (batched); the donor's raw output = its pre-guard command
    import json
    ck_don = json.load(open(f'{log}/run_meta.json'))['checkpoint']
    def run_model(base, phi):
        out = np.zeros((N, 2), np.float32)
        idx = np.where(USE)[0]
        with torch.no_grad():
            for b in range(0, len(idx), 256):
                ii = idx[b:b + 256]
                hb = np.zeros((len(ii), H, obs_dim + 2), np.float32)
                for m, k in enumerate(ii):
                    lo = max(SEG0[k], k - H)
                    seq = ROWS[lo:k][USE[lo:k]]
                    if len(seq):
                        hb[m, H - len(seq):] = seq[-H:]
                zz = phi(torch.as_tensor(hb))
                out[ii] = torch.clamp(base(torch.cat([torch.as_tensor(OBS[ii]), zz], -1)).mean, -1, 1).numpy()
        return out
    A675 = run_model(node.actor.base, node.actor.phi)
    ck = torch.load(os.path.join(REPO, 'src/f1tenth', ck_don), map_location='cpu', weights_only=False)
    if int(ck['hist']) != H:
        raise SystemExit(f'{ck_don}: history {ck["hist"]} != {H}')
    ADON = run_model(ck['base_module'].eval(), ck['phi_module'].eval())
    np.savez_compressed(os.path.join(out_dir, f'{run}.npz'), obs=OBS, rows=ROWS, seg0=SEG0, a_sent=A, a675=A675, adon=ADON, s=S, d=D,
                        epsi=EPSI, valid=VAL, use=USE, v_odom=VOD, t=drv['t'].values, stamp=drv['header.stamp'].values,
                        preview=PREV)
    e = np.abs(ADON[USE & VAL] - A[USE & VAL])
    print(f'[{run}] {N} drives, {USE.sum()} rebuilt ({VAL.sum()} valid pose), {n_reset} reset steps ({n_miss_scan} without scan); '
          f'{ck_don}: |donor - sent| steer mean {e[:, 0].mean() * 0.5:.4f} rad p90 {np.percentile(e[:, 0], 90) * 0.5:.4f}, '
          f'speed mean {e[:, 1].mean() * 3.75:.3f} m/s p90 {np.percentile(e[:, 1], 90) * 3.75:.3f}', flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    out = os.path.abspath(a.out)
    node, mod, _ = load_node(CFG, {'h2h_mode': '', 'race_mode': False, 'policy_jit': False})
    import torch
    torch.set_num_threads(4)
    st = Station(COURSE)
    for run in a.runs:
        build(run, node, mod, out, st)


if __name__ == '__main__':
    main()
