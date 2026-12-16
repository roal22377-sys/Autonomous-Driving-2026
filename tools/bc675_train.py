#!/usr/bin/env python3
'''
(12/17, Codex r188 section 8.4) BC fine-tuning of 675@50M on the car's best hairpin + S passes (data: tools/bc675_dataset.py).

The RMA adaptation (phi) and the observation normalization stay frozen: z = phi(history) is computed once per sample with the
675 phi, then only the actor's last layers (fc2, fc_mean; fc1 frozen) are trained on (obs, z) -> action.
  BC-1: targets = the donor's measured action: steering = the steering the car SENT, speed = the donor model's own raw output on
        the rebuilt input (its pre-guard command: the deployed guard turns it into the speed the car sent)
  BC-2: (--mode bc2) BC-1 + reference corrections on compatible states of other clean flying passes (675's own F1-F4 included):
        speed target = own raw speed + w * clip(A_cmd(s) - own sent speed, 0, bound) in s 4.8-9.4 and 13.1-16.9 (where Table A is
        faster than 675; raise only; S1 / reversals keep the own action), steering = own. A = the PRIMARY donor windows rebuilt
        here (like-with-like annotations from the published poses), w = exp(-0.5 * ((dd/0.06)^2 + (de/0.08)^2 + (max(v - A_v, 0)
        /0.30)^2 + (dkappa/0.15)^2)), widths x --bc2_width
  anchor: outside the zone (s < 3.6 or > 17.9) every state of the non-held-out runs -> 675's own output (distillation)
Held out: 2312 F5-F7 (passes 5-7), all of 2159; 2018.5 and 2122.1 (validation of the zone imitation).
Saves a checkpoint in the 675 format (base / base_module replaced, everything else as 675).

    python3 tools/bc675_dataset.py 1709 1940 2018 2122 2127 2156 2159 2305 2312 --out DS      (CUDA_VISIBLE_DEVICES= , ~1 min)
    python3 tools/bc675_train.py --ds DS --out results/rma_main1205/7675/adapt/evalBC1.pt                     (BC-1, CPU 10 s)
    python3 tools/bc675_train.py --ds DS --mode bc2 --bc2_bound 0,0.3 --bc2_width 2 --out .../7676/adapt/evalBC2.pt   (BC-2)
'''
import argparse
import copy
import os
import sys

import numpy as np
import pandas as pd
import torch

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src/f1tenth'))
CK675 = os.path.join(REPO, 'src/f1tenth/results/rma_main1205/675/adapt/eval50M.pt')
STEER_RAD, V_SPAN = 0.5, 3.75          # normalized action -> rad, m/s

PRIMARY = [('1940', 3, 4.0, 6.3), ('2127', 0, 6.3, 8.5), ('1940', 0, 8.5, 10.7), ('2122', 0, 10.7, 13.2), ('1940', 0, 13.2, 17.5)]
SECONDARY = [('2122', 0, 4.8, 10.7), ('1940', 1, 9.5, 17.5), ('1709', 1, 9.7, 12.2), ('2018', 3, 8.6, 11.0),
             ('2127', 0, 11.5, 13.5), ('2018', 0, 13.8, 16.9), ('2305', 0, 5.5, 8.0), ('2305', 0, 14.0, 17.5),
             ('2312', 0, 5.5, 8.0), ('2312', 0, 14.0, 17.5)]
VALID = [('2018', 5, 8.6, 11.0), ('2122', 1, 4.8, 11.0)]
EMPH = [(4.0, 6.3, 0.6), (6.3, 8.3, 1.0), (8.3, 9.8, 2.0), (9.8, 11.0, 1.0), (11.0, 11.9, 0.6), (11.9, 13.1, 2.0),
        (13.1, 14.2, 1.5), (14.2, 15.6, 2.0), (15.6, 17.5, 1.2)]
RUNS = ['1709', '1940', '2018', '2122', '2127', '2156', '2159', '2305', '2312']
# whole-run exclusions (Codex r188 1.2 / 8.2): 1940 obstacle block (t > 390), 2018 compromised end (t > 115), 2156 hpa (negative)
CUT = {'1940': 390.0, '2018': 115.0}
HOLD_RUNS = {'2159'}
HOLD_PASSES = {('2312', 5), ('2312', 6), ('2312', 7)}
CLEAN_FLYING = {'2312': [1, 2, 3, 4], '2305': [1, 2, 3, 4], '2122': [0, 1], '1940': [0, 1, 2, 3, 4, 5], '2127': [0, 1, 2, 4],
                '1709': [0, 1, 2, 4, 5], '2018': [0, 1, 2, 3, 4, 5]}


def emph(s):
    w = np.zeros_like(s)
    for lo, hi, v in EMPH:
        w[(s >= lo) & (s < hi)] = v
    return w


def cross(t, s, use, g, k0, k1):
    for k in range(max(k0, 1), k1):
        if use[k] and use[k - 1] and s[k - 1] < g <= s[k] and s[k] - s[k - 1] < 1.0:
            return t[k - 1] + (g - s[k - 1]) / (s[k] - s[k - 1]) * (t[k] - t[k - 1]), k
    return None, None


def find_passes(z):
    '''zero-based chronological traversals of s 4 (Codex r188 2.2): [(t4, k4, k_end)] with k_end = the step at s 17.9'''
    t, s, use = z['t'], z['s'], z['use']
    out, k, n = [], 1, len(t)
    while k < n:
        tc, kc = cross(t, s, use, 4.0, k, n)
        if tc is None:
            break
        ke = np.searchsorted(t, tc + 7.0)
        te, kend = cross(t, s, use, 17.9, kc, min(ke, n))
        out.append((tc, kc, kend if kend is not None else min(ke, n)))
        k = kc + 40
    return out


def pass_steps(z, P, pi, lo, hi, pre=60):
    '''steps of pass pi with lo <= s < hi (from a little before s 4 to s 17.9 of that pass)'''
    t4, k4, ke = P[pi]
    ks = np.arange(max(k4 - pre, 0), ke)
    m = z['use'][ks] & z['valid'][ks] & (z['s'][ks] >= lo) & (z['s'][ks] < hi)
    return ks[m]


def compute_z(z, phi, H, obs_dim):
    N = len(z['t'])
    Z = np.zeros((N, phi.out[1].out_features), np.float32)
    rows, seg0, use = z['rows'], z['seg0'], z['use']
    idx = np.where(use)[0]
    with torch.no_grad():
        for b in range(0, len(idx), 512):
            ii = idx[b:b + 512]
            hb = np.zeros((len(ii), H, obs_dim + 2), np.float32)
            for m, k in enumerate(ii):
                lo = max(seg0[k], k - H)
                seq = rows[lo:k][use[lo:k]]
                if len(seq):
                    hb[m, H - len(seq):] = seq[-H:]
            Z[ii] = phi(torch.as_tensor(hb)).numpy()
    return Z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ds', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--mode', default='bc1', choices=['bc1', 'bc2'])
    ap.add_argument('--lr', type=float, default=3e-6)
    ap.add_argument('--updates', type=int, default=1500)
    ap.add_argument('--batch', type=int, default=128)
    ap.add_argument('--share', default='0.25,0.30,0.45', help='primary, secondary(+bc2 ref), anchor shares of a minibatch')
    ap.add_argument('--w_speed', type=float, default=0.65)
    ap.add_argument('--w_anchor', type=float, default=0.5)
    ap.add_argument('--layers', default='fc2,fc_mean')
    ap.add_argument('--bc2_bound', default='0.10,0.40', help='bc2: max reference correction (steer rad, speed m/s)')
    ap.add_argument('--bc2_width', type=float, default=1.0, help='bc2: compatibility widths x this (1 = r188: 0.06 m, 0.08 rad, 0.30 m/s, 0.15 1/m)')
    ap.add_argument('--bc2_win', default='4.8:9.4,13.1:16.9', help='bc2: station ranges with reference corrections')
    ap.add_argument('--keep675', default='', help="station ranges 'a:b,c:d' where the target is 675's own output on every state "
                    "(donor windows included; in-zone anchor states added): r188 8.4 'preserve 675's S1' (A is 0.10 s slower there)")
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--save_data', default='')
    a = ap.parse_args()
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    torch.set_num_threads(8)
    import utils.rma_nets  # noqa: F401
    ck = torch.load(CK675, map_location='cpu', weights_only=False)
    base0, phi = ck['base_module'].eval(), ck['phi_module'].eval()
    H = int(ck['hist'])
    obs_dim = base0.fc1.in_features - int(ck['z_dim'])
    D = {}
    for run in RUNS:
        z = dict(np.load(os.path.join(a.ds, f'{run}.npz')))
        z['Z'] = compute_z(z, phi, H, obs_dim)
        z['P'] = find_passes(z)
        D[run] = z
    print('[data] passes per run:', {r: len(D[r]['P']) for r in RUNS}, flush=True)

    KEEP = [tuple(float(q) for q in r_.split(':')) for r_ in a.keep675.split(',') if r_.strip()]

    def in_keep(s):
        m = np.zeros(len(s), bool)
        for lo, hi in KEEP:
            m |= (s >= lo) & (s < hi)
        return m

    def collect(spec, kind):
        X, ZZ, Y, W, S_, tag = [], [], [], [], [], []
        for run, pi, lo, hi in spec:
            z = D[run]
            ks = pass_steps(z, z['P'], pi, lo, hi)
            ok = np.abs(z['adon'][ks, 0] - z['a_sent'][ks, 0]) * STEER_RAD < 0.02      # no intervention on the donor's steering
            ks = ks[ok]
            y = np.stack([z['a_sent'][ks, 0], z['adon'][ks, 1]], 1)
            kp = in_keep(z['s'][ks])
            y[kp] = z['a675'][ks][kp]                    # keep675 ranges: 675's own action on this state
            X.append(z['obs'][ks]); ZZ.append(z['Z'][ks]); Y.append(y); W.append(emph(z['s'][ks])); S_.append(z['s'][ks])
            tag += [f'{run}.{pi}'] * len(ks)
            print(f'[data] {kind} {run}.{pi} s{lo}-{hi}: {len(ks)} samples (t {z["t"][ks[0]]:.2f}-{z["t"][ks[-1]]:.2f})', flush=True)
        return (np.concatenate(X), np.concatenate(ZZ), np.concatenate(Y).astype(np.float32), np.concatenate(W).astype(np.float32),
                np.concatenate(S_), np.array(tag))

    Pd = collect(PRIMARY, 'primary')
    Sd = collect(SECONDARY, 'secondary')
    Vd = collect(VALID, 'valid')

    # anchor: outside the zone, non-held-out runs / passes, 675's own output
    def held(run, z):
        m = np.zeros(len(z['t']), bool)
        for (r_, pi) in HOLD_PASSES:
            if r_ == run and pi < len(z['P']):
                t4, k4, ke = z['P'][pi]
                m[max(k4 - 200, 0):ke + 200] = True
        return m
    AX, AZ, AY, HX, HZ, HY, HS, HR = [], [], [], [], [], [], [], []
    for run in RUNS:
        z = D[run]
        base_m = z['use'] & z['valid']
        if run in CUT:
            base_m &= z['t'] < CUT[run]
        if run == '2156':
            base_m &= False
        out_zone = (z['s'] < 3.6) | (z['s'] > 17.9) | in_keep(z['s'])
        hm = held(run, z) | (run in HOLD_RUNS)
        m_tr = base_m & out_zone & ~hm
        AX.append(z['obs'][m_tr]); AZ.append(z['Z'][m_tr]); AY.append(z['a675'][m_tr])
        m_ho = z['use'] & z['valid'] & hm
        HX.append(z['obs'][m_ho]); HZ.append(z['Z'][m_ho]); HY.append(z['a675'][m_ho]); HS.append(z['s'][m_ho])
        HR += [run] * int(m_ho.sum())
    Ad = (np.concatenate(AX), np.concatenate(AZ), np.concatenate(AY).astype(np.float32))
    Hd = (np.concatenate(HX), np.concatenate(HZ), np.concatenate(HY).astype(np.float32), np.concatenate(HS), np.array(HR))
    print(f'[data] primary {len(Pd[0])}, secondary {len(Sd[0])}, valid {len(Vd[0])}, anchor {len(Ad[0])}, held-out steps {len(Hd[0])}',
          flush=True)

    Rd = None
    if a.mode == 'bc2':
        # Table A rebuilt from THIS reconstruction of the same donor windows (PRIMARY): station, lateral offset, heading error,
        # speed along the line, path curvature and sent speed, so the compatibility compares like with like (r188's v_body / r
        # come from its scan-refined trajectory, the published poses here differ by 0.5-1 m/s in ds/dt). Corrections: speed only,
        # RAISE only (clip(A_cmd - sent, 0, bound)), where A is faster than 675 (r188 3.3: s 4.8-9.4 hairpin entry / apex, s 13.1-16.9
        # S2); S1 and the reversals keep the own action (r188 8.4: preserve 675's S1); steering = own. Compatibility (r188 8.4) with
        # one-sided speed (a car slower than A at the same place / heading / curvature may be raised toward A's command; faster: no)
        # and curvature (r / v) instead of yaw rate: w = exp(-0.5 ((dd/0.06)^2 + (de/0.08)^2 + (max(v - A_v, 0)/0.30)^2 + (dk/0.15)^2))
        sys.path.insert(0, os.path.join(REPO, 'tools'))
        from bc675_dataset import Station, COURSE
        st = Station(COURSE)
        bv = float(a.bc2_bound.split(',')[1])

        def annot(z, ks):
            s, t = z['s'][ks], z['t'][ks]
            su = np.unwrap(s, period=st.L)
            sm = lambda q: np.convolve(np.r_[q[:2], q, q[-2:]], np.ones(5) / 5, 'valid')
            v = sm(np.gradient(su, t))
            i_ = np.clip(np.searchsorted(st.s0, s % st.L, 'right') - 1, 0, len(st.s0) - 1)
            yaw = np.unwrap(np.arctan2(st.seg[i_, 1], st.seg[i_, 0]) + z['epsi'][ks])
            r = sm(np.gradient(yaw, t))
            return s, z['d'][ks], z['epsi'][ks], v, r / np.maximum(v, 0.5), z['a_sent'][ks, 1] * V_SPAN + 4.25
        ref = []
        for run, pi, lo, hi in PRIMARY:
            z = D[run]
            ks = pass_steps(z, z['P'], pi, lo - 0.6, hi + 0.6)
            q = annot(z, ks)
            m = (q[0] >= lo) & (q[0] < hi)
            ref.append(np.stack([c[m] for c in q], 1))
        ref = np.concatenate(ref)
        ref = ref[np.argsort(ref[:, 0])]
        R_ = lambda j, s: np.interp(s, ref[:, 0], ref[:, j])
        X, ZZ, Y, W, S_, info = [], [], [], [], [], []
        for run, plist in CLEAN_FLYING.items():
            z = D[run]
            for pi in plist:
                if pi >= len(z['P']) or (run, pi) in HOLD_PASSES:
                    continue
                ks = pass_steps(z, z['P'], pi, 3.0, 18.5)
                if run in CUT:
                    ks = ks[z['t'][ks] < CUT[run]]
                if len(ks) < 20:
                    continue
                s, d, e, v, k, sent_v = annot(z, ks)
                m = np.zeros(len(s), bool)
                for r_ in a.bc2_win.split(','):
                    lo_, hi_ = (float(q) for q in r_.split(':'))
                    m |= (s >= lo_) & (s < hi_)
                ks, s, d, e, v, k, sent_v = ks[m], s[m], d[m], e[m], v[m], k[m], sent_v[m]
                cw = a.bc2_width
                w = np.exp(-0.5 * (((d - R_(1, s)) / (0.06 * cw)) ** 2 + ((e - R_(2, s)) / (0.08 * cw)) ** 2
                                   + (np.maximum(v - R_(3, s), 0) / (0.30 * cw)) ** 2 + ((k - R_(4, s)) / (0.15 * cw)) ** 2))
                corr = np.clip(R_(5, s) - sent_v, 0.0, bv)
                own_v = z['adon'][ks, 1] * V_SPAN + 4.25
                y = np.stack([z['a_sent'][ks, 0], np.clip((own_v + w * corr - 4.25) / V_SPAN, -1, 1)], 1)
                kp = in_keep(s)
                y[kp] = z['a675'][ks][kp]
                keep = w > 0.05
                X.append(z['obs'][ks][keep]); ZZ.append(z['Z'][ks][keep]); Y.append(y[keep])
                W.append((emph(s) * np.maximum(w, 0.3))[keep]); S_.append(s[keep])
                info.append((f'{run}.{pi}', int(keep.sum()), float((w * corr).mean()), float(np.median(w)),
                             float(np.median(v - R_(3, s))), float(corr.mean())))
        Rd = (np.concatenate(X), np.concatenate(ZZ), np.concatenate(Y).astype(np.float32), np.concatenate(W).astype(np.float32),
              np.concatenate(S_))
        for q in info:
            print(f'[bc2] {q[0]}: {q[1]} samples (w > 0.05), mean applied correction {q[2]:+.3f} m/s (unweighted {q[5]:+.3f}), '
                  f'median w {q[3]:.2f}, median v - A_v {q[4]:+.2f}', flush=True)
        print(f'[bc2] reference samples {len(Rd[0])}', flush=True)

    base = copy.deepcopy(base0)
    train_names = a.layers.split(',')
    params = []
    for n_, p_ in base.named_parameters():
        p_.requires_grad_(any(n_.startswith(l_ + '.') for l_ in train_names))
        if p_.requires_grad:
            params.append(p_)
    opt = torch.optim.Adam(params, lr=a.lr)
    T_ = lambda x: torch.as_tensor(x)

    def act(net, X, Z):
        with torch.no_grad():
            return torch.clamp(net(torch.cat([T_(X), T_(Z)], -1)).mean, -1, 1).numpy()

    def report(tag):
        out = {}
        for name, d_ in (('primary', Pd), ('secondary', Sd), ('valid', Vd)):
            p = act(base, d_[0], d_[1])
            e = p - d_[2]
            out[name] = (np.sqrt((e[:, 0] ** 2).mean()) * STEER_RAD, np.sqrt((e[:, 1] ** 2).mean()) * V_SPAN, e[:, 1].mean() * V_SPAN)
        p = act(base, Hd[0], Hd[1])
        e = p - Hd[2]
        oz = (Hd[3] < 3.6) | (Hd[3] > 17.9)
        iz = (Hd[3] > 4.8) & (Hd[3] < 16.9)
        out['held_out_zone'] = (np.sqrt((e[oz, 0] ** 2).mean()) * STEER_RAD, np.sqrt((e[oz, 1] ** 2).mean()) * V_SPAN,
                                np.percentile(np.abs(e[oz, 0]), 99) * STEER_RAD)
        out['held_in_zone'] = (e[iz, 0].mean() * STEER_RAD, e[iz, 1].mean() * V_SPAN, np.sqrt((e[iz, 0] ** 2).mean()) * STEER_RAD)
        print(f"[{tag}] primary rms steer {out['primary'][0]:.4f} rad speed {out['primary'][1]:.3f} m/s (bias {out['primary'][2]:+.3f}) | "
              f"secondary {out['secondary'][0]:.4f} / {out['secondary'][1]:.3f} ({out['secondary'][2]:+.3f}) | "
              f"valid {out['valid'][0]:.4f} / {out['valid'][1]:.3f} ({out['valid'][2]:+.3f}) | held-out vs 675 OUTSIDE zone rms steer "
              f"{out['held_out_zone'][0]:.4f} rad (p99 {out['held_out_zone'][2]:.4f}) speed {out['held_out_zone'][1]:.3f} m/s | "
              f"IN zone mean change steer {out['held_in_zone'][0]:+.4f} rad speed {out['held_in_zone'][1]:+.3f} m/s", flush=True)
        return out

    r0 = report('675   ')
    nb = [int(round(float(q) * a.batch)) for q in a.share.split(',')]
    sec = Sd if Rd is None else (np.concatenate([Sd[0], Rd[0]]), np.concatenate([Sd[1], Rd[1]]), np.concatenate([Sd[2], Rd[2]]),
                                 np.concatenate([Sd[3], Rd[3]]))
    hub = torch.nn.SmoothL1Loss(reduction='none', beta=0.02)
    for it in range(1, a.updates + 1):
        ip = rng.choice(len(Pd[0]), nb[0], p=Pd[3] / Pd[3].sum())
        is_ = rng.choice(len(sec[0]), nb[1], p=sec[3] / sec[3].sum())
        ia = rng.integers(0, len(Ad[0]), nb[2])
        X = np.concatenate([Pd[0][ip], sec[0][is_]]); Z = np.concatenate([Pd[1][ip], sec[1][is_]])
        Y = np.concatenate([Pd[2][ip], sec[2][is_]])
        pred = torch.clamp(base(torch.cat([T_(X), T_(Z)], -1)).mean, -1, 1)
        l_ = hub(pred, T_(Y))
        loss = (l_[:, 0] + a.w_speed * l_[:, 1]).mean()
        pa = base(torch.cat([T_(Ad[0][ia]), T_(Ad[1][ia])], -1)).mean
        la = hub(torch.clamp(pa, -1, 1), T_(Ad[2][ia])).sum(1).mean()
        tot = loss + a.w_anchor * la
        opt.zero_grad()
        tot.backward()
        torch.nn.utils.clip_grad_norm_(params, 0.5)
        opt.step()
        if it % 250 == 0 or it == a.updates:
            print(f'[it {it}] loss {loss.item():.5f} anchor {la.item():.6f}', flush=True)
            report(f'it {it:4d}')
    ck2 = dict(ck)
    ck2['base_module'] = base.eval()
    ck2['base'] = base.state_dict()
    ck2['bc'] = dict(bc2_win=a.bc2_win, keep675=a.keep675, bc2_bound=a.bc2_bound, bc2_width=a.bc2_width, mode=a.mode, lr=a.lr, updates=a.updates, layers=a.layers, share=a.share, src='675@50M', note='Codex r188 8.4')
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    torch.save(ck2, a.out)
    print(f'[save] {a.out}', flush=True)


if __name__ == '__main__':
    main()
