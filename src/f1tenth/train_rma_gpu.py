'''
    RMA-style teacher / student training on the GPU simulator (utils/gpu_sim.py) with large batches.
    Run from src/f1tenth with the GPU environment (~/venv/f1tenth_gpu):

        export F1_TRACK_DIR=$PWD/installation_1201/maps_gen
        python -u train_rma_gpu.py --phase teacher --name rma --algo_idx 1 --il imitation/17init --init ppo_s2r/39w60 \
            --sim_override configs/task/sim_override_1203_rma.yaml --short_eval 1 [p39's reward options ...]
        python -u train_rma_gpu.py --phase student --name rma --algo_idx 1 --il imitation/17init --short_eval 1 ...

    phase teacher: PPO of pi(obs, z), z = mu(e), e = the episode's sim2real draws (GpuF1Env.extrinsics: grip,
        acceleration / braking limit, speed-loop gain, front cornering stiffness, steering / speed delay, linkage scales,
        steering locks, command / odom scale; 13 values in [-1, 1]). pi starts as --init with zero weights on z, so the
        first rollout drives exactly like that policy; mu is learned together with pi. Asymmetric critics (reward and
        crash) see obs + the simulator state (F1Wrapper.privileged) + e.
    phase student: the adaptation module phi(last --hist observations and commands) -> z_hat is regressed onto z while
        pi(obs, z_hat) drives (on-policy, as RMA); pi and mu stay frozen. On the car only pi + phi run.

    PPO settings / rewards / sim overrides / track mix come from train_ppo_s2r.py's options (same names, same
    meaning); the batch is large (--gpu_envs x --horizon) with a KL-adaptive learning rate. Schedules that the CPU
    script counts in its updates of --n_steps steps (line-guidance decay) are converted to steps.

    Evaluation runs the CPU protocol (train_il_s2r.evaluate: tracks x settings, sim_mode eval / worst, observation
    noise on, deterministic actions, 2 laps) on the GPU simulator: eval tracks, worst case, held-out hall / short /
    open-space courses and the real-course tracks.
'''
import argparse
import copy
import glob
import json
import math
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'installation'))
import numpy as np
import torch
import torch.nn as nn
from easydict import EasyDict

import train_il_s2r as IL
import train_ppo_s2r as TP
from utils.vectorize import RunningMeanStd
from utils.color import cprint
from algorithm.common.models import Critic, LOG_STD_MIN

F32, F64 = torch.float32, torch.float64


def rma_args():
    p = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    p.add_argument('--phase', choices=('teacher', 'student', 'adapt'), default='teacher',
                   help='adapt (A-RMA): PPO fine-tuning of pi on z_hat = phi(history) of the frozen student (pi from the\n'
                        'teacher checkpoint, critics as the teacher phase); checkpoints in <save_dir>/adapt/')
    p.add_argument('--student_ckpt', default='', help='adapt: student checkpoint (default <save_dir>/student/last.pt)')
    p.add_argument('--init', default='ppo_s2r/39w60', help='teacher start policy (results/<init>/sim2real/actor.pt)')
    p.add_argument('--gpu_envs', type=int, default=32768)
    p.add_argument('--horizon', type=int, default=64, help='steps per env per iteration (batch = gpu_envs x horizon)')
    p.add_argument('--minibatches', type=int, default=8)
    p.add_argument('--update_chunks', type=int, default=1,
                   help='(12/08) split each PPO minibatch into this many gradient-accumulation chunks (same update, less GPU memory)')
    p.add_argument('--rma_epochs', type=int, default=5)
    p.add_argument('--desired_kl', type=float, default=0.01, help='KL-adaptive actor learning rate target')
    p.add_argument('--lr_min', type=float, default=1e-6)
    p.add_argument('--lr_max', type=float, default=1e-3)
    p.add_argument('--bc_ref', default='init', help='(12/14 5090) BC reference: init = results/<init>/sim2real/actor.pt (old behaviour), '
                   'start = the adapt start policy (frozen copy of pi at step 0, sees obs + z): a pull toward 91 against drift')
    p.add_argument('--z_dim', type=int, default=8)
    p.add_argument('--rma_steps', type=float, default=1e9, help='env steps of this phase')
    p.add_argument('--eval_every_steps', type=float, default=100e6)
    p.add_argument('--warmup_iters', type=int, default=3, help='critic-only iterations at the start (teacher)')
    p.add_argument('--desync', type=int, default=1000, help='unrecorded steps to spread the episodes before the first rollout')
    p.add_argument('--hist', type=int, default=50, help='student: history length [steps] (50 = 1.25 s)')
    p.add_argument('--student_lr', type=float, default=3e-4)
    p.add_argument('--student_keep', type=float, default=0.125,
                   help='student: share of envs whose history is stored per step (memory: envs x hist x obs per step)')
    p.add_argument('--student_act_w', type=float, default=0.0,
                   help='student: + w x MSE between the action means of pi(obs, phi(h)) and pi(obs, z) (action matching,\n'
                        '12/10: the plain z regression loses ~7 pt on new courses with a rotation-using teacher); 0 = z only')
    p.add_argument('--teacher_ckpt', default='best', help='student: teacher checkpoint in <save_dir>/teacher/ (best / last / file)')
    p.add_argument('--crash_target', type=float, default=0.0,
                   help='> 0: adapt the collision cost every --crash_every iterations so that the training-episode success\n'
                        '(last 2000 episodes) stays at this value: above +0.02 -> x0.9, below -0.02 -> x1.1 (speed vs safety)')
    p.add_argument('--crash_every', type=int, default=5)
    p.add_argument('--teacher_init', default=None, help='teacher phase: continue from this teacher checkpoint (.pt: pi, mu, critics)')
    p.add_argument('--all_maps', type=int, default=0,
                   help='1: train on every track set (installation + installation_1203: generated, hall, short, open-space,\n'
                        'real courses incl. the qualifier and its 80 variants, the 2025 / qualifier style courses), held-out\n'
                        'splits excluded, families sampled by --family_shares')
    p.add_argument('--family_shares', default='hall=0.25,style=0.25,real=0.20,short=0.15,regular=0.10,open=0.05')
    p.add_argument('--family_targets', default='hall=0.95,style=0.95,real=0.95,short=0.88,regular=0.88,open=0.88',
                   help='with --crash_target > 0: training success target per family (one collision cost per family)')
    p.add_argument('--critic_hidden', type=int, default=0, help='critic width (0 = the actor width)')
    p.add_argument('--crash_ref_families', default='hall,short,regular,open',
                   help='global crash mode: the training success is measured on these families only (the run-3 mix; the\n'
                        'qualifier variants / style courses would hold the success below the target and push the cost up)')
    p.add_argument('--family_cost_mult', default='',
                   help='global crash mode: fixed multiples of the collision cost per family, e.g. style=2,real=2\n'
                        '(narrow courses more careful without a cost of their own spiralling up)')
    p.add_argument('--crash_mode', choices=('global', 'family'), default='global',
                   help='global: one collision cost, adapted to the training-episode success (--crash_target, as run 3);\n'
                        'family: one per track family from crashes per lap (--family_targets; run 4 spiralled up)')
    p.add_argument('--crash_min', type=float, default=300.0)
    p.add_argument('--h2h', default='',
                   help='(12/09) head-to-head: one opponent car per env (utils/gpu_h2h.py), overrides of its DEFAULT_H2H as\n'
                        'k=v pairs, ranges as lo:hi, e.g. prob=0.5,overtake_bonus=50,speed_scale=0.6:0.95; empty = off')
    p.add_argument('--device', default='cuda')
    a, rest = p.parse_known_args()
    return a, rest


# ----------------------------------------------------------------------------------------------------- networks
from utils.rma_nets import expand_actor, Encoder, Adaptation      # noqa: E402


class GpuRMS:
    '''running mean / variance on the device (critic inputs)'''
    def __init__(self, dim, device):
        self.mean = torch.zeros(dim, dtype=F64, device=device)
        self.var = torch.ones(dim, dtype=F64, device=device)
        self.count = 0.0

    def update(self, x):
        x = x.reshape(-1, x.shape[-1]).double()
        bm, bv, bc = x.mean(0), x.var(0, unbiased=False), x.shape[0]
        d = bm - self.mean
        tot = self.count + bc
        m2 = self.var * self.count + bv * bc + d * d * self.count * bc / tot
        self.mean, self.var, self.count = self.mean + d * bc / tot, m2 / tot, tot

    def norm(self, x):
        return ((x.double() - self.mean) / torch.sqrt(self.var + 1e-8)).float()

    def state(self):
        return dict(mean=self.mean.cpu(), var=self.var.cpu(), count=self.count)

    def load(self, st):
        self.mean, self.var, self.count = st['mean'].to(self.mean.device), st['var'].to(self.var.device), st['count']


# ----------------------------------------------------------------------------------------------------- environments
def parse_kv(text):
    return {k: float(v) for k, v in (kv.split('=') for kv in text.split(',') if kv)}


def parse_h2h(text):
    '''--h2h: k=v pairs, lo:hi -> tuple, true/false -> bool'''
    out = {}
    for kv in (q for q in text.split(',') if q):
        k, v = kv.split('=')
        if ':' in v:
            out[k] = tuple(float(q) for q in v.split(':'))
        elif v.lower() in ('true', 'false'):
            out[k] = v.lower() == 'true'
        else:
            out[k] = float(v)
    return out


def all_map_families(rotation=0):
    """every track set: installation (this PC) + installation_1203 (portable branch, MLTS race lines); held-out splits
    out (generated _w105, hall block 3 except the 2025 copies, short holdouts, open-space test, style eval splits)"""
    from utils.track_hall import is_holdout as hall_hold
    from utils.track_short import is_holdout as short_hold
    # (12/05) F1_MAP_ROOTS=dir1:dir2 replaces the two roots (e.g. a track set with the 12/05 race lines); the second
    # root holds maps_real / maps_style_1203
    env_roots = [r for r in os.environ.get('F1_MAP_ROOTS', '').split(':') if r]
    roots = env_roots or [os.path.join(HERE, 'installation'), os.path.join(HERE, 'installation_1203')]
    if len(roots) != 2:
        raise ValueError('F1_MAP_ROOTS: two directories (installation-style root, installation_1203-style root)')
    g = lambda pat: sorted(p for r in roots for p in glob.glob(os.path.join(r, pat)))
    fam = dict(
        regular=[p for p in g('maps_gen/*.npz') if IL.HOLDOUT not in os.path.basename(p)],
        open=g('maps_open_train/*.npz'),
        hall=[p for p in g('maps_hall/*.npz') if not hall_hold(p) or os.path.basename(p).startswith('Course2025')],
        short=[p for p in g('maps_short/*.npz') if not short_hold(p)],
        real=sorted(glob.glob(os.path.join(roots[1], 'maps_real', '*.npz')) + glob.glob(os.path.join(roots[1], 'maps_real', 'Qualify1202_variants', '*.npz'))),
        style=sorted(glob.glob(os.path.join(roots[1], 'maps_style_1203', '*', 'train', '*.npz'))))
    # (12/05) F1_MAP_MAX=n: at most n tracks per family on the GPU at a time (an 8 GB GPU / 16 GB PC holds ~650
    # tracks: 688 tracks = 2.2 GB of grids). A larger family is split into ceil(len / n) fixed slices (a seeded
    # shuffle, so every slice spreads over the family); `rotation` picks slice rotation % slices. With
    # F1_MAP_ROTATE (steps) the trainer moves to the next rotation periodically, so every track is used over a run.
    cap = int(os.environ.get('F1_MAP_MAX', '0') or 0)
    if cap > 0:
        out = {}
        for k, v in fam.items():
            if len(v) <= cap:
                out[k] = v
                continue
            order = np.random.default_rng(1205).permutation(len(v))
            n_sl = int(math.ceil(len(v) / cap))
            sl = np.array_split(order, n_sl)[rotation % n_sl]
            out[k] = [v[i] for i in sorted(sl)]
        fam = out
    return {k: [os.path.abspath(p) for p in v] for k, v in fam.items()}


def make_train_env(args, N, device, seed, bank=None, ra=None):
    from utils.gpu_sim import GpuF1Env
    from utils.training_mix import step_budgets, family
    cfg = TP.env_config(args)
    if ra is not None and ra.all_maps:
        fams_all = all_map_families()
        shares = parse_kv(ra.family_shares)
        alloc = step_budgets(shares, N)
        fams = {k: fams_all[k] for k in alloc}
        for g, ps in fams.items():
            if not ps:
                raise ValueError('empty env family: ' + g)
        env_family = np.concatenate([[i] * c for i, c in enumerate(alloc.values())])
        print('[all maps] ' + ', '.join(f'{k}: {len(v)} tracks, {alloc[k]} envs' for k, v in fams.items()), flush=True)
    elif args.get('training_mix'):
        tracks = TP.training_tracks(cfg['open_train'], cfg['real_train'], cfg['short_train'])
        alloc = step_budgets(args.training_mix, N)
        fams = {g: [p for p in tracks if family(p) == g] for g in alloc}
        for g, ps in fams.items():
            if not ps:
                raise ValueError('empty env family: ' + g)
        env_family = np.concatenate([[i] * c for i, c in enumerate(alloc.values())])
        print(f'[envs per family] {alloc}', flush=True)
    else:
        tracks = TP.training_tracks(cfg['open_train'], cfg['real_train'], cfg['short_train'])
        fams, env_family = {'all': tracks}, np.zeros(N, int)
    rw = {k: v for k, v in cfg.items() if k not in ('open_train', 'real_train', 'short_train', 'uncapped_prob')}
    kw = {}
    if ra is not None and getattr(ra, 'h2h', ''):
        from utils.gpu_h2h import GpuH2HEnv as GpuF1Env                # noqa: F811 (12/09 head-to-head)
        kw['h2h'] = parse_h2h(ra.h2h)
        print(f'[h2h] opponent cars: {kw["h2h"]}', flush=True)
    env = GpuF1Env(IL.get_args([]), fams, env_family, N, device, reward=rw, mode='train', obs_noise=True, seed=seed,
                   bank=bank, workers=int(os.environ.get('F1_SIM_WORKERS', 0)) or max(1, min(24, os.cpu_count() or 1)), **kw)
    # (12/05) F1_SIM_WORKERS: track-loading processes (~0.5 GB each; 24 ran a 16 GB PC out of memory)
    env.sl_cfg['uncapped_prob'] = cfg['uncapped_prob']
    return env


class GpuEvaluator:
    '''train_il_s2r.evaluate on the GPU simulator: one 2-lap episode per (track, setting), deterministic actions'''

    def __init__(self, args, device):
        from utils.gpu_sim import GpuTrackBank
        from utils.preview import get_preview_config
        from utils.observation import get_obs_config
        from utils.training_mix import hall_split
        from utils.track_short import short_tracks
        from utils.track_gen import variant_map
        self.args, self.device = args, device
        eval_tracks = sorted([t for t in IL.list_variants(IL.MAPS) if variant_map(t) in IL.EVAL_MAPS
                              and (IL.HOLDOUT in t or os.path.basename(t)[:-4] in [m + s for m in IL.EVAL_MAPS for s in ('', '_rev')])])[:args.eval_tracks]
        # (12/06) F1_EVAL_RACE_CAPS=1: race-speed caps only (cap 6-8; the car races at the top cap, slow runs only for mapping)
        rc = os.environ.get('F1_EVAL_RACE_CAPS', '') == '1'
        es = ((8.0, 'center'), (6.0, 'center'), (8.0, 'random')) if rc else IL.EVAL_SETTINGS
        sets = dict(eval=(eval_tracks, 'eval', es), worst=(eval_tracks, 'worst', es))
        if args.get('training_mix'):
            sets['hall'] = (hall_split()[1], 'eval', ((8.0, 'center'), (6.0 if rc else 4.0, 'center')))
        if args.short_eval:
            sets['short'] = (short_tracks(holdout=True), 'eval', ((8.0, 'center'), (6.0, 'random')) if rc else IL.SHORT_SETTINGS)
        if args.open_eval:
            sets['open'] = (sorted(glob.glob(os.path.join(TP.OPEN_TEST_DIR, args.open_level, '*.npz'))), 'eval',
                            tuple((c, 'center') for c in ((8.0, 6.0) if rc else args.open_caps)))
        real = [os.path.abspath(t) for t in (args.real_tracks or args.get('training_real_tracks', []) or [])]
        if real:
            sets['real'] = (real, 'eval', ((8.0, 'center'), (6.0 if rc else 4.0, 'center')))
        # (12/05) F1_EVAL_ROOT: the track set of the qualify / style evaluation sets (default installation_1203)
        eroot = os.environ.get('F1_EVAL_ROOT') or os.path.join(HERE, 'installation_1203')
        q = sorted(glob.glob(os.path.join(eroot, 'maps_real', 'Qualify1202*.npz')))
        if q:
            sets['qualify'] = (q, 'eval', ((8.0, 'center'), (7.0, 'center'), (6.0, 'center')) if rc else
                               ((8.0, 'center'), (6.0, 'center'), (5.0, 'center'), (4.0, 'center')))
        st = sorted(glob.glob(os.path.join(eroot, 'maps_style_1203', '*', 'eval', '*.npz')))
        if st:
            sets['style'] = (st, 'eval', ((8.0, 'center'), (6.0 if rc else 5.0, 'center')))
        # (12/06) race courses: the 2025 final course copy (Course2025, fwd / rev; a training track) and wall-shifted
        # Qualify1202 variants (training tracks), plus the qualifier and the 2025 course with the worst-case car
        c25 = sorted(glob.glob(os.path.join(eroot, 'maps_hall', 'Course2025*.npz')))
        qv = sorted(glob.glob(os.path.join(eroot, 'maps_real', 'Qualify1202_variants', '*.npz')))
        # (12/07) F1_EVAL_RACE_NAMES: a fixed list of variant names, so track sets with different missing variants
        # (installation_1205 vs _1207) evaluate the same race courses; default: every 6th variant
        rn = [n.strip() for n in os.environ.get('F1_EVAL_RACE_NAMES', '').split(',') if n.strip()]
        qv = [p for p in qv if os.path.basename(p) in rn] if rn else qv[::6]
        if c25 or qv:
            sets['race'] = (c25 + qv, 'eval', ((8.0, 'center'), (6.0, 'center')))
        if c25 or q:
            sets['race_worst'] = ([p for p in q if p.endswith(('Qualify1202.npz', 'Qualify1202_rev.npz'))] + c25, 'worst',
                                  ((8.0, 'center'),))
        self.sets = {k: v for k, v in sets.items() if v[0]}
        only = [k.strip() for k in os.environ.get('F1_EVAL_SETS', '').split(',') if k.strip()]
        if only:                                     # (12/08) screening runs: only these sets (faster evaluations)
            self.sets = {k: v for k, v in self.sets.items() if k in only}
        paths = sorted({os.path.abspath(p) for v in self.sets.values() for p in v[0]})
        pv = get_obs_config(IL.get_args([]))['preview']
        self.bank = GpuTrackBank(paths, pv if pv['enabled'] else None,
                                 None if pv['enabled'] else get_preview_config({'track_preview': {'enabled': True}}),
                                 device, workers=int(os.environ.get('F1_SIM_WORKERS', 0)) or max(1, min(24, os.cpu_count() or 1)), verbose=False)
        print('[eval sets] ' + ', '.join(f'{k}: {len(v[0])} tracks x {len(v[2])} ({v[1]})' for k, v in self.sets.items()), flush=True)

    def run(self, act_fn, need_hist=0):
        '''act_fn(env, obs, hist) -> deterministic action [n, 2]. Returns {set: (success, lap, results)}'''
        if os.environ.get('F1_EVAL_MERGE', '') == '1':
            return self.run_merged(act_fn, need_hist)
        from utils.gpu_sim import GpuF1Env
        out = {}
        self.vmax = {}
        for name, (tracks, mode, settings) in self.sets.items():
            ids = [self.bank.paths.index(os.path.abspath(p)) for p in sorted(tracks)]
            rows = [(t, cap, start) for cap, start in settings for t in ids]
            n = len(rows)
            env = GpuF1Env(IL.get_args([]), {'all': self.bank.paths}, np.zeros(n, int), n, self.device, reward={},
                           mode=mode, obs_noise=True, seed=7, bank=self.bank)
            env.fixed_cap[:] = torch.as_tensor([r[1] for r in rows], dtype=F64, device=self.device)
            tid = torch.as_tensor([r[0] for r in rows], device=self.device)
            sm = torch.as_tensor([0 if r[2] == 'center' else 2 for r in rows], device=self.device)
            obs, _ = env.reset(tracks=tid, start_modes=sm)
            hist = None
            if need_hist:
                hist = torch.zeros(n, need_hist, obs.shape[1] + 2, dtype=F32, device=self.device)
            done = torch.zeros(n, dtype=torch.bool, device=self.device)
            ok = torch.zeros(n, dtype=torch.bool, device=self.device)
            el = torch.zeros(n, dtype=F64, device=self.device)
            vmax = torch.zeros(n, dtype=F64, device=self.device)
            for _ in range(int(env.max_steps.max()) + 5):
                with torch.no_grad():
                    a = act_fn(env, obs, hist)
                obs2, _, _, te, tr, info = env.step(a)
                vmax = torch.where(done, vmax, torch.maximum(vmax, info['final_priv'][:, 2].double()))
                if hist is not None:
                    hist = torch.cat([hist[:, 1:], torch.cat([act_fn.norm(obs), a], 1)[:, None]], 1)
                d = (te | tr) & ~done
                ok = torch.where(d, info['success'], ok)
                el = torch.where(d, info['elapsed'], el)
                done |= te | tr
                obs = obs2
                if bool(done.all()):
                    break
            okc, elc = ok.cpu().numpy(), el.cpu().numpy()
            res = [(f'{self.bank.names[r[0]][:-4]}@{r[1]:g}/{r[2]}', bool(okc[i]), float(elc[i])) for i, r in enumerate(rows)]
            first = [r for r in res if r[0].endswith(f'@{settings[0][0]:g}/{settings[0][1]}') and r[1]]
            vm = vmax.cpu().numpy()
            k0 = [i for i, r in enumerate(rows) if (r[1], r[2]) == (settings[0][0], settings[0][1])]
            self.vmax[name] = float(np.mean(vm[k0])) if k0 else float('nan')
            out[name] = (float(np.mean(okc)), float(np.mean([r[2] for r in first])) if first else float('nan'), res)
        return out

    def run_merged(self, act_fn, need_hist=0):
        '''(12/08, F1_EVAL_MERGE=1) every set in ONE batch (mode 'mixed': worst-case rows by mask), same per-set output.
        The step loop is launch-bound (~30 ms per step at a few hundred envs), so one loop of the longest episode
        instead of one loop per set is ~3x faster. Results differ from run() by the random draws only (noise, start).'''
        from utils.gpu_sim import GpuF1Env
        out, self.vmax = {}, {}
        rows = []                                    # (set, track id, cap, start, worst)
        for name, (tracks, mode, settings) in self.sets.items():
            ids = [self.bank.paths.index(os.path.abspath(p)) for p in sorted(tracks)]
            rows += [(name, t, cap, start, mode == 'worst') for cap, start in settings for t in ids]
        n = len(rows)
        mixed = any(r[4] for r in rows)
        env = GpuF1Env(IL.get_args([]), {'all': self.bank.paths}, np.zeros(n, int), n, self.device, reward={},
                       mode='mixed' if mixed else 'eval', obs_noise=True, seed=7, bank=self.bank)
        env.worst_mask = torch.as_tensor([r[4] for r in rows], dtype=torch.bool, device=self.device)
        env.fixed_cap[:] = torch.as_tensor([r[2] for r in rows], dtype=F64, device=self.device)
        tid = torch.as_tensor([r[1] for r in rows], device=self.device)
        sm = torch.as_tensor([0 if r[3] == 'center' else 2 for r in rows], device=self.device)
        obs, _ = env.reset(tracks=tid, start_modes=sm)
        hist = torch.zeros(n, need_hist, obs.shape[1] + 2, dtype=F32, device=self.device) if need_hist else None
        done = torch.zeros(n, dtype=torch.bool, device=self.device)
        ok = torch.zeros(n, dtype=torch.bool, device=self.device)
        el = torch.zeros(n, dtype=F64, device=self.device)
        vmax = torch.zeros(n, dtype=F64, device=self.device)
        for _ in range(int(env.max_steps.max()) + 5):
            with torch.no_grad():
                a = act_fn(env, obs, hist)
            obs2, _, _, te, tr, info = env.step(a)
            vmax = torch.where(done, vmax, torch.maximum(vmax, info['final_priv'][:, 2].double()))
            if hist is not None:
                hist = torch.cat([hist[:, 1:], torch.cat([act_fn.norm(obs), a], 1)[:, None]], 1)
            d = (te | tr) & ~done
            ok = torch.where(d, info['success'], ok)
            el = torch.where(d, info['elapsed'], el)
            done |= te | tr
            obs = obs2
            if bool(done.all()):
                break
        okc, elc, vm = ok.cpu().numpy(), el.cpu().numpy(), vmax.cpu().numpy()
        for name, (tracks, mode, settings) in self.sets.items():
            ii = [i for i, r in enumerate(rows) if r[0] == name]
            res = [(f'{self.bank.names[rows[i][1]][:-4]}@{rows[i][2]:g}/{rows[i][3]}', bool(okc[i]), float(elc[i])) for i in ii]
            first = [r for r in res if r[0].endswith(f'@{settings[0][0]:g}/{settings[0][1]}') and r[1]]
            k0 = [i for i in ii if (rows[i][2], rows[i][3]) == (settings[0][0], settings[0][1])]
            self.vmax[name] = float(np.mean(vm[k0])) if k0 else float('nan')
            out[name] = (float(np.mean(okc[ii])), float(np.mean([r[2] for r in first])) if first else float('nan'), res)
        return out


def paired_time_gain(res, ref):
    '''mean time saved over runs both finished (all sets), and their number'''
    a = {k: r for v in res.values() for (k, ok, r) in v[2] if ok}
    b = {k: r for v in ref.values() for (k, ok, r) in v[2] if ok}
    common = sorted(set(a) & set(b))
    return (float(np.mean([b[k] - a[k] for k in common])) if common else float('nan')), len(common)


def eval_line(tag, ev, vmax=None):
    vmax = vmax or {}
    return f'[{tag}] ' + ' | '.join(f'{k} {v[0] * 100:.1f}%' + (f' {v[1]:.1f}s' if np.isfinite(v[1]) else '')
                                     + (f' top {vmax[k]:.1f}m/s' if k in vmax and np.isfinite(vmax[k]) else '') for k, v in ev.items())


# ----------------------------------------------------------------------------------------------------- main
def main():
    ra, rest = rma_args()
    sys.argv = [sys.argv[0]] + rest
    args = TP.get_args()
    dev = torch.device(ra.device)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    save = args.save_dir
    os.makedirs(f'{save}/teacher', exist_ok=True)
    os.makedirs(f'{save}/student', exist_ok=True)
    os.makedirs(f'{save}/adapt', exist_ok=True)
    with open(f'{save}/backup/rma_args' + ('' if ra.phase == 'teacher' else f'_{ra.phase}') + '.json', 'w') as f:
        json.dump(dict(vars(ra), **{k: v for k, v in args.items() if isinstance(v, (int, float, str, bool, type(None)))}),
                  f, indent=1, default=str)
    rms = RunningMeanStd('agent_obs', args.obs_dim)
    rms.load(f'results/{args.il}/sim2real', required=True)
    o_mean = torch.as_tensor(rms.mean, dtype=F32, device=dev)
    o_sd = torch.sqrt(torch.as_tensor(rms.var, dtype=F32, device=dev) + 1e-8)
    norm = lambda o: (o - o_mean) / o_sd
    from utils.observation import get_obs_config
    preview_on = bool(get_obs_config(args)['preview']['enabled'])

    N, T = ra.gpu_envs, ra.horizon
    M = N * T
    env = make_train_env(args, N, dev, args.seed, ra=ra)
    E_DIM = len(env.EXTRINSICS)
    P = env.PRIV_DIM
    evaluator = GpuEvaluator(args, dev)

    # ---- networks
    phi = None
    if ra.phase == 'adapt':                          # A-RMA: pi (trainable) from the teacher, phi (frozen) from the student
        ref = torch.load(f'results/{ra.init}/sim2real/actor.pt', map_location='cpu', weights_only=False).to(dev).eval()
        ck = ra.teacher_ckpt if os.path.isfile(ra.teacher_ckpt) else f'{save}/teacher/{ra.teacher_ckpt}.pt'
        tck = torch.load(ck, map_location='cpu', weights_only=False)
        base = tck['base_module'].to(dev)
        enc = Encoder(E_DIM, tck['z_dim']).to(dev).eval()
        enc.load_state_dict(tck['enc'])
        ra.teacher_init_state = tck
        sp = ra.student_ckpt or f'{save}/student/last.pt'
        sck = torch.load(sp, map_location='cpu', weights_only=False)
        phi = Adaptation(args.obs_dim + 2, sck['z_dim'], sck['hist']).to(dev).eval()
        phi.load_state_dict(sck['phi'])
        for prm in list(enc.parameters()) + list(phi.parameters()):
            prm.requires_grad_(False)
        ra.hist = sck['hist']
        if ra.bc_ref == 'start':                     # (12/14 5090) anchor: BC toward the frozen start policy
            ra.ref0 = copy.deepcopy(base).eval()
            for prm in ra.ref0.parameters():
                prm.requires_grad_(False)
            cprint('[adapt] BC reference = frozen start policy (bc_ref start)', color='cyan', bold=True)
        cprint(f'[adapt] pi from {ck} ({tck["total"] / 1e6:.0f} M steps), phi from {sp} (history {sck["hist"]} steps, '
               f'{sck["total"] / 1e6:.0f} M steps)', color='cyan', bold=True)
    elif ra.phase == 'teacher':
        ref = torch.load(f'results/{ra.init}/sim2real/actor.pt', map_location='cpu', weights_only=False).to(dev).eval()
        base = expand_actor(ref, ra.z_dim).to(dev)
        enc = Encoder(E_DIM, ra.z_dim).to(dev)
        if ra.teacher_init:
            tck = torch.load(ra.teacher_init, map_location='cpu', weights_only=False)
            base = tck['base_module'].to(dev)
            enc = Encoder(E_DIM, tck['z_dim']).to(dev)
            enc.load_state_dict(tck['enc'])
            ra.teacher_init_state = tck
            cprint(f'[teacher] continuing from {ra.teacher_init} ({tck["total"] / 1e6:.0f} M steps)', color='cyan', bold=True)
    else:
        ck = ra.teacher_ckpt if os.path.isfile(ra.teacher_ckpt) else f'{save}/teacher/{ra.teacher_ckpt}.pt'
        tck = torch.load(ck, map_location='cpu', weights_only=False)
        base = tck['base_module'].to(dev).eval()
        enc = Encoder(E_DIM, tck['z_dim']).to(dev).eval()
        enc.load_state_dict(tck['enc'])
        for prm in list(base.parameters()) + list(enc.parameters()):
            prm.requires_grad_(False)
        cprint(f'[student] teacher {ck} (iteration {tck["it"]}, {tck["total"] / 1e6:.0f} M steps)', color='cyan', bold=True)
    act_mean = lambda o, z: base(torch.cat([norm(o), z], -1)).mean

    def teacher_act(env_, obs, hist):
        return act_mean(obs, enc(env_.extrinsics()))
    teacher_act.norm = norm

    def student_act(env_, obs, hist):
        return act_mean(obs, phi(hist))
    student_act.norm = norm

    # baseline: the start policy (teacher phase: z has zero weights -> exactly --init) / the teacher (student phase) /
    # the student = teacher pi + phi (adapt phase)
    t0 = time.time()
    # (12/08) F1_BASELINE_CACHE: reuse the start policy's evaluation across branch runs from the same checkpoint
    cache = os.environ.get('F1_BASELINE_CACHE', '')
    if cache and os.path.isfile(cache):
        ev0 = torch.load(cache, map_location='cpu', weights_only=False)
    else:
        ev0 = evaluator.run(student_act, need_hist=ra.hist) if phi is not None else evaluator.run(teacher_act)
        if cache:
            torch.save(ev0, cache)
    cprint(eval_line('baseline ' + {'teacher': ra.init, 'student': 'teacher', 'adapt': 'student'}[ra.phase], ev0, getattr(evaluator, 'vmax', {}))
           + f' ({time.time() - t0:.0f} s)', color='cyan', bold=True)
    best = dict(ev=ev0, score=np.mean([v[0] for v in ev0.values()]), name='baseline')

    if ra.phase in ('teacher', 'adapt'):
        train_teacher(args, ra, env, evaluator, base, enc, ref, norm, preview_on, dev, best, phi=phi)
    else:
        train_student(args, ra, env, evaluator, base, enc, norm, dev, best)


def live_cars(env, dev):
    """one env of every family (the live view shows their last rollout)"""
    fam = env.env_family.cpu().numpy()
    return torch.as_tensor([int(np.argmax(fam == f)) for f in range(len(env.family_names)) if (fam == f).any()][:6], device=dev)


def write_live(save_dir, row, env, sel, traj, dt):
    """<save_dir>/live/status.json (metrics so far) + traj.npz (last rollout of a few cars) for tools/rma_live_view.py;
    written atomically, read by a separate CPU process"""
    d = f'{save_dir}/live'
    os.makedirs(d, exist_ok=True)
    with open(f'{d}/status.json.tmp', 'w') as f:
        json.dump({k: v for k, v in row.items() if k != 'eval_res'}, f,
                  default=lambda o: o.item() if hasattr(o, 'item') else (list(o) if isinstance(o, tuple) else str(o)))
    os.replace(f'{d}/status.json.tmp', f'{d}/status.json')
    tr = traj.cpu().numpy()
    tid = tr[..., 4].astype(int)
    np.savez(f'{d}/traj.tmp.npz', xy=tr[..., :2], yaw=tr[..., 2], v=tr[..., 3], tid=tid, dt=dt,
             paths=np.array(env.bank.paths), family=np.array([env.family_names[int(env.env_family[i])] for i in sel.tolist()]))
    os.replace(f'{d}/traj.tmp.npz', f'{d}/traj.npz')


def desync(env, n_steps, act, dev):
    '''drive unrecorded, every env restarted once at a random step: episodes spread over their whole length'''
    N = env.N
    restart = torch.randint(0, n_steps, (N,), device=dev)
    obs = env.obs_now
    for t in range(n_steps):
        with torch.no_grad():
            a = act(obs)
        obs, _, _, te, tr, _ = env.step(a)
        r = torch.nonzero((restart == t) & ~(te | tr)).squeeze(1)
        if r.numel():
            o2, _ = env.reset(r)
            obs = obs.clone()
            obs[r] = o2
    env.obs_now = obs


def train_teacher(args, ra, env, evaluator, base, enc, ref, norm, preview_on, dev, best, phi=None):
    '''PPO of pi(obs, z): z = mu(e) (teacher phase, mu trained with pi) or z = phi(history) of the frozen student (adapt)'''
    from utils.line_guidance import coefficient as line_coefficient, imitation_multiplier
    N, T = ra.gpu_envs, ra.horizon
    M = N * T
    P, E_DIM = env.PRIV_DIM, len(env.EXTRINSICS)
    cargs = EasyDict({**args, 'obs_dim': args.obs_dim + P + E_DIM, 'hidden_dim': ra.critic_hidden or ref.hidden1_units})
    critic = Critic(cargs).to(dev)
    critic.initialize()
    ccritic = Critic(cargs).to(dev) if args.cost_critic else None
    if ccritic is not None:
        ccritic.initialize()
    tck = getattr(ra, 'teacher_init_state', None)
    if tck is not None:                          # continue: critics and their input normalizer too
        if tck['critic']['fc1.weight'].shape == critic.fc1.weight.shape:
            critic.load_state_dict(tck['critic'])
            if ccritic is not None and tck.get('ccritic') is not None:
                ccritic.load_state_dict(tck['ccritic'])
        else:
            print(f'[teacher] new critics of width {cargs.hidden_dim} (warm-up first)', flush=True)
    actor_params = [p for n_, p in base.named_parameters() if 'log_std' not in n_] + (list(enc.parameters()) if phi is None else [])
    out_dir = 'teacher' if phi is None else 'adapt'
    Z_DIM = ra.z_dim if phi is None else int(base.fc1.in_features - args.obs_dim)
    lr = args.lr
    opt_a = torch.optim.Adam(actor_params, lr=lr)
    opt_c = torch.optim.Adam(critic.parameters(), lr=args.critic_lr)
    opt_cc = torch.optim.Adam(ccritic.parameters(), lr=args.critic_lr) if ccritic is not None else None
    std0 = torch.as_tensor([args.log_std_steer, args.log_std_speed], dtype=F32, device=dev)

    def set_log_std(frac):
        with torch.no_grad():
            # (12/14 debate r25) optional separate speed decay: speed log std -2.6 -> -3.2 while steering keeps its schedule
            dec = torch.as_tensor([args.log_std_decay, args.log_std_decay_speed if getattr(args, 'log_std_decay_speed', None) is not None else args.log_std_decay], dtype=F32, device=dev)
            base.log_std.copy_(torch.clamp(std0 - dec * frac, min=LOG_STD_MIN + 0.1))
    set_log_std(0.0)
    priv_rms = GpuRMS(P, dev)
    if tck is not None:
        priv_rms.load(tck['priv_rms'])
    ret_rms = RunningMeanStd('return', 1)
    crash_cost = args.crash_start or args.collision_cost
    fam_cc = np.full(len(env.family_names), float(crash_cost))            # one collision cost per track family
    fam_target = parse_kv(ra.family_targets)
    env_fam = env.env_family

    fam_laps = np.zeros(len(env.family_names))              # decayed laps driven / crashes per family (adaptation)
    fam_crash = np.zeros(len(env.family_names))

    fam_mult = np.array([parse_kv(ra.family_cost_mult).get(nm, 1.0) for nm in env.family_names]) if ra.family_cost_mult else np.ones(len(env.family_names))

    def cc_env():
        return torch.as_tensor(fam_cc * fam_mult, dtype=F64, device=dev)[env_fam]
    env.set_attr('COLLISION_COST', cc_env())
    bc_dim = torch.tensor([1.0, args.bc_speed], device=dev)
    if ra.all_maps:                                  # within a family: equal steps per track (weight 1 / length)
        base_w = {nm: 1.0 / max(float(L), 10.0) for nm, L in zip(env.bank.names, env.bank.length)}
    else:
        base_w = TP.base_track_weights(args) if args.get('training_mix') or args.open_train_share > 0 or args.real_train_share > 0 or args.short_share > 0 else None
    tstat = {}
    if base_w is not None:
        env.set_track_weights(*TP.track_weights(tstat, args.track_focus, base=base_w, by_group=args.focus_by_group)[:2])
    obs, priv = env.reset()
    env.obs_now = obs
    act_sample = lambda o: torch.clamp(base(torch.cat([norm(o), enc(env.extrinsics())], -1)).sample(), -1, 1)
    t0 = time.time()
    desync(env, ra.desync, act_sample, dev)
    obs = env.obs_now
    priv = env._privileged(torch.arange(N, device=dev))
    print(f'[desync] {ra.desync} steps ({ra.desync * N / 1e6:.0f} M unrecorded) in {time.time() - t0:.0f} s', flush=True)
    hist = None
    if phi is not None:                              # adapt: fill the histories (student driving, unrecorded)
        H = ra.hist
        hist = torch.zeros(N, H, args.obs_dim + 2, dtype=F32, device=dev)
        for _ in range(H):
            with torch.no_grad():
                a = torch.clamp(base(torch.cat([norm(obs), phi(hist)], -1)).sample(), -1, 1)
            nobs, _, _, te, tr, _ = env.step(a)
            hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), a], 1)[:, None]], 1)
            hist = torch.where((te | tr)[:, None, None], torch.zeros_like(hist), hist)
            obs = nobs
        priv = env._privileged(torch.arange(N, device=dev))
    ep_ret = torch.zeros(N, dtype=F64, device=dev)
    ep_len = torch.zeros(N, dtype=torch.int64, device=dev)
    ep_speed = torch.zeros(N, dtype=F64, device=dev)
    ep_vmax = torch.zeros(N, dtype=F64, device=dev)
    disc = torch.zeros(N, dtype=F64, device=dev)
    done_stats, log = [], []
    total, it, actor_start, next_eval = 0, 0, None, ra.eval_every_steps
    n_iters = int(ra.rma_steps // M)
    line_cost = args.line_cost
    sel = live_cars(env, dev)
    hist_rows = []
    T_START = time.time()
    rot_every = float(os.environ.get('F1_MAP_ROTATE', '0') or 0)
    rotation, next_rot = 0, rot_every
    while it < n_iters:
        if ra.all_maps and rot_every > 0 and total >= next_rot:          # (12/05) next slice of every family
            rotation += 1
            next_rot += rot_every
            tsw = time.time()
            fams_all = all_map_families(rotation)
            env.swap_tracks({k: fams_all[k] for k in env.family_names},
                            workers=int(os.environ.get('F1_SIM_WORKERS', 0)) or 4)
            base_w = {nm: 1.0 / max(float(L), 10.0) for nm, L in zip(env.bank.names, env.bank.length)}
            env.set_track_weights(*TP.track_weights(tstat, args.track_focus, base=base_w, by_group=args.focus_by_group)[:2])
            obs, priv = env.reset()
            env.obs_now = obs
            desync(env, ra.desync, act_sample, dev)
            obs = env.obs_now
            priv = env._privileged(torch.arange(N, device=dev))
            if hist is not None:
                hist.zero_()                         # every episode restarted: empty histories, as after a reset
            ep_ret.zero_(); ep_len.zero_(); ep_speed.zero_(); ep_vmax.zero_(); disc.zero_()
            print(f'[maps] rotation {rotation}: ' + ', '.join(f'{k} {len(v)}' for k, v in fams_all.items())
                  + f' tracks ({time.time() - tsw:.0f} s)', flush=True)
        tr0 = time.time()
        if dev.type == 'cuda':
            torch.cuda.reset_peak_memory_stats()
        LV = torch.empty(T, sel.numel(), 5, dtype=F64, device=dev)
        # ---- schedules (in steps since the actor started; CPU-script updates of --n_steps steps for line guidance)
        steps_actor = 0 if actor_start is None else total - actor_start
        frac = min(1.0, steps_actor / max(1.0, ra.rma_steps - (actor_start or 0)))
        if args.line_cost_end is not None:
            pseudo = int(steps_actor // args.n_steps) + (0 if actor_start is None else 0)
            line_cost = line_coefficient(args.line_cost, args.line_cost_end, args.line_cost_decay_updates,
                                         pseudo if actor_start is not None else 0, 0 if actor_start is not None else None)
            env.set_attr('LINE_COST', line_cost)
        im = imitation_multiplier(args.line_cost, line_cost, args.anneal_imitation_with_line) if args.line_cost > 0 else 1.0
        bc_w = min(args.bc_start * args.bc_max, args.bc_start * (args.bc_end / args.bc_start) ** frac) * im
        # ---- rollout
        if ra.bc_ref == 'expert' and ra.phase == 'adapt':
            EXPB = torch.empty(T, N, 2, dtype=F32, device=dev)   # (12/15) expert labels of the visited states (DAgger-style BC)
        B = dict(obs=torch.empty(T, N, args.obs_dim, dtype=F32, device=dev), nobs=torch.empty(T, N, args.obs_dim, dtype=F32, device=dev),
                 priv=torch.empty(T, N, P, dtype=F32, device=dev), npriv=torch.empty(T, N, P, dtype=F32, device=dev),
                 ext=torch.empty(T, N, E_DIM, dtype=F32, device=dev), act=torch.empty(T, N, 2, dtype=F32, device=dev),
                 logp=torch.empty(T, N, dtype=F32, device=dev), mean=torch.empty(T, N, 2, dtype=F32, device=dev),
                 rew=torch.empty(T, N, dtype=F64, device=dev), done=torch.empty(T, N, dtype=torch.bool, device=dev),
                 fail=torch.empty(T, N, dtype=torch.bool, device=dev),
                 z=torch.empty(T, N, Z_DIM, dtype=F32, device=dev) if phi is not None else None)
        comp = {}
        HT = torch.zeros(T, N, dtype=torch.bool, device=dev) if getattr(env, 'HYBRID_TRACKER', '') else None
        ccE = cc_env()                                # collision cost of every env this iteration
        lap_acc = torch.zeros(N, dtype=F64, device=dev)       # laps driven (progress / track length) per env
        crash_acc = torch.zeros(N, dtype=F64, device=dev)
        h2h_acc = torch.zeros(3, dtype=F64, device=dev)             # contacts, passes, steps with an opponent
        v_hi = torch.zeros(2, dtype=F64, device=dev)
        rows, dmom = [], torch.empty(T, 2, dtype=F64, device=dev)
        for t in range(T):
            e = env.extrinsics()
            with torch.no_grad():
                zin = enc(e) if phi is None else phi(hist)
                d = base(torch.cat([norm(obs), zin], -1))
                a = d.sample()
                logp = d.log_prob(a).sum(-1)
            if ra.bc_ref == 'expert' and ra.phase == 'adapt':
                EXPB[t] = env.expert_action()
            nobs, npriv, rew, term, trunc, info = env.step(torch.clamp(a, -1, 1))
            done = term | trunc
            if phi is not None:
                B['z'][t] = zin
                hist = torch.cat([hist[:, 1:], torch.cat([norm(obs), torch.clamp(a, -1, 1)], 1)[:, None]], 1)
                hist = torch.where(done[:, None, None], torch.zeros_like(hist), hist)     # a new episode starts empty
            succ = done & info['success']
            fail = term & ~trunc & ~succ
            for k in TP.REWARD_KEYS:
                comp[k] = comp.get(k, 0.0) + info[k].sum()
            lap_acc += info['forward_reward'] / env.PROGRESS_COEFF / env.bank.L[info['track']]
            if 'h2h_contact' in info:
                h2h_acc[0] += info['h2h_contact'].sum()
                h2h_acc[1] += info['h2h_overtake'].sum()
                h2h_acc[2] += env.o_on.sum()
            crash_acc += fail.double()
            ep_speed += priv[:, 2].double()
            ep_vmax = torch.maximum(ep_vmax, priv[:, 2].double())
            v_hi[0] += (priv[:, 2] > 6.0).sum()
            v_hi[1] += (priv[:, 2] > 7.5).sum()
            if bool(done.any()):
                di = torch.nonzero(done).squeeze(1)
                rows.append(torch.stack([(ep_ret[di] + rew[di]), (ep_len[di] + 1).double(), info['lap_count'][di].double(),
                                         fail[di].double(), succ[di].double(), info['stuck'][di].double(),
                                         ep_speed[di] / (ep_len[di] + 1).double(), info['track'][di].double(), ep_vmax[di], env_fam[di].double()], 1))
            disc = disc * args.gamma + ((rew + ccE * fail.double()) if ccritic is not None else rew)
            dmom[t, 0], dmom[t, 1] = disc.mean(), disc.var(unbiased=False)
            disc = torch.where(done, torch.zeros_like(disc), disc)
            B['obs'][t], B['priv'][t], B['ext'][t], B['act'][t], B['logp'][t], B['mean'][t] = obs, priv, e, a, logp, d.mean
            B['rew'][t], B['done'][t], B['fail'][t] = rew, done, fail
            if HT is not None:
                HT[t] = env.hyb_mask                 # (12/16 GPT r163) the passage tracker drove this step
            B['nobs'][t], B['npriv'][t] = info['final_obs'], info['final_priv']
            ep_ret = torch.where(done, torch.zeros_like(ep_ret), ep_ret + rew)
            ep_len = torch.where(done, torch.zeros_like(ep_len), ep_len + 1)
            ep_speed = torch.where(done, torch.zeros_like(ep_speed), ep_speed)
            ep_vmax = torch.where(done, torch.zeros_like(ep_vmax), ep_vmax)
            obs, priv = nobs, npriv
            st_ = env.state[sel]
            LV[t] = torch.stack([st_[:, 0], st_[:, 1], st_[:, 4], st_[:, 3], env.tid[sel].double()], 1)
        total += M
        for m_, v_ in dmom.cpu().numpy():
            ret_rms.update_from_moments(np.array([m_]), np.array([v_]), N)
        if rows:
            for r in torch.cat(rows).cpu().numpy():
                done_stats.append(dict(ret=r[0], len=r[1], laps=r[2], crash=bool(r[3]), success=bool(r[4]), stuck=bool(r[5]), speed=r[6], vmax=r[8], fam=int(r[9])))
                v = tstat.setdefault(env.bank.names[int(r[7])], [0.0, 0.0])
                v[0], v[1] = 0.9 * v[0] + 1.0, 0.9 * v[1] + float(not r[4])
        if (args.track_focus > 0 and tstat) or base_w is not None:
            env.set_track_weights(*TP.track_weights(tstat, args.track_focus, base=base_w, by_group=args.focus_by_group)[:2])
        nF = len(env.family_names)
        fam_laps = 0.7 * fam_laps + torch.zeros(nF, dtype=F64, device=dev).index_add_(0, env_fam, lap_acc).cpu().numpy()
        fam_crash = 0.7 * fam_crash + torch.zeros(nF, dtype=F64, device=dev).index_add_(0, env_fam, crash_acc).cpu().numpy()
        priv_rms.update(B['priv'])
        t_roll = time.time() - tr0
        # ---- GAE (reward critic + crash critic, as train_ppo_s2r.py)
        tu0 = time.time()
        r_scale = float(np.sqrt(ret_rms.var[0] + 1e-8)) if args.ret_norm else 1.0
        # (12/08) memory: S is a view of C (no second copy), the raw/next observations are freed as soon as they are used
        # (on the 8 GB card the update spilled into system memory over PCIe: 55 s per update)
        E = B['ext'].reshape(M, -1)
        C = torch.cat([norm(B['obs']).reshape(M, -1), priv_rms.norm(B['priv']).reshape(M, -1), E], 1)
        S = C[:, :args.obs_dim]
        BCM = (B['obs'][..., -1].reshape(M) > 0.5).float() if (args.bc_lost_off and preview_on) else None
        del B['obs']
        Cn = torch.cat([norm(B.pop('nobs')).reshape(M, -1), priv_rms.norm(B.pop('npriv')).reshape(M, -1), E], 1)

        def values(x, net):
            with torch.no_grad():
                return torch.cat([net(x[i:i + 262144]).squeeze(-1) for i in range(0, M, 262144)]).reshape(T, N)
        failf, donef = B['fail'].double(), B['done'].double()

        def gae(r, Vt, Vn):
            adv = torch.empty(T, N, dtype=F32, device=dev)
            last = torch.zeros(N, dtype=F64, device=dev)
            for t in reversed(range(T)):
                last = r[t] + args.gamma * (1.0 - failf[t]) * Vn[t].double() - Vt[t].double() + args.gamma * args.gae * (1.0 - donef[t]) * last
                adv[t] = last.float()
            return adv
        rew_n = ((B['rew'] + ccE[None, :] * failf) if ccritic is not None else B['rew']) / r_scale
        V, Vn = values(C, critic), values(Cn, critic)
        adv = gae(rew_n, V, Vn)
        R = (adv + V).reshape(M)
        ev = float(1.0 - (R - V.reshape(M)).double().var() / (R.double().var() + 1e-8))
        RC, evc = None, float('nan')
        if ccritic is not None:
            Vc, Vcn = values(C, ccritic), values(Cn, ccritic)
            advc = gae(failf, Vc, Vcn)
            RC = (advc + Vc).reshape(M)
            evc = float(1.0 - (RC - Vc.reshape(M)).double().var() / (RC.double().var() + 1e-8))
            adv = adv - (ccE[None, :].float() / r_scale) * advc
        del Cn
        ADV = adv.reshape(M)
        OWN = (~HT).reshape(M).float() if HT is not None else None     # actor loss / KL only on the steps the policy drove itself
        if OWN is not None:
            m1_ = (ADV * OWN).sum() / OWN.sum()
            ADV = (ADV - m1_) / (((ADV - m1_) ** 2 * OWN).sum() / OWN.sum()).sqrt().add(1e-8) * OWN
            if it % 10 == 0:
                print(f'[tracker] drove {100 * float(1 - OWN.mean()):.1f} % of the steps (masked from the actor loss)', flush=True)
        else:
            ADV = (ADV - ADV.mean()) / (ADV.std() + 1e-8)
        A, LP, OM = B['act'].reshape(M, 2), B['logp'].reshape(M), B['mean'].reshape(M, 2)
        ZB = B['z'].reshape(M, Z_DIM) if phi is not None else None
        with torch.no_grad():                         # BC teacher = the start policy (sees obs only)
            if ra.phase == 'adapt' and ra.bc_ref == 'expert':   # (12/15) BC toward the pure-pursuit expert (narrow final shortcut)
                REF = EXPB.reshape(M, 2)
            elif ra.phase == 'adapt' and ra.bc_ref == 'start':
                REF = torch.cat([ra.ref0(torch.cat([S[i:i + 262144], ZB[i:i + 262144]], -1)).mean for i in range(0, M, 262144)])
            else:
                REF = torch.cat([ref(S[i:i + 262144]).mean for i in range(0, M, 262144)])
        old_std = torch.exp(torch.clamp(base.log_std.detach(), min=LOG_STD_MIN))
        # ---- update
        it += 1
        if actor_start is None and it > ra.warmup_iters and (ev >= args.warmup_ev or it > args.max_warmup):
            actor_start = total
        warm = actor_start is None
        mb = M // ra.minibatches
        kls, cfs, n_mb = [], [], 0
        for ep_ in range(ra.rma_epochs):
            perm = torch.randperm(M, device=dev)
            for i in range(0, M - mb + 1, mb):
                idx_mb = perm[i:i + mb]
                chunks = idx_mb.chunk(max(1, ra.update_chunks))   # (12/08) gradient accumulation: same gradient, less memory
                wch = [c_.numel() / idx_mb.numel() for c_ in chunks]
                opt_c.zero_grad()
                for idx, w_ in zip(chunks, wch):
                    (((critic(C[idx]).squeeze(-1) - R[idx]) ** 2).mean() * w_).backward()
                nn.utils.clip_grad_norm_(critic.parameters(), 1.0)
                opt_c.step()
                if ccritic is not None:
                    opt_cc.zero_grad()
                    for idx, w_ in zip(chunks, wch):
                        (((ccritic(C[idx]).squeeze(-1) - RC[idx]) ** 2).mean() * w_).backward()
                    nn.utils.clip_grad_norm_(ccritic.parameters(), 1.0)
                    opt_cc.step()
                if warm:
                    continue
                opt_a.zero_grad()
                kl_t = torch.zeros((), device=dev)
                cf_t = torch.zeros((), device=dev)
                for idx, w_ in zip(chunks, wch):
                    d = base(torch.cat([S[idx], enc(E[idx]) if phi is None else ZB[idx]], -1))
                    ratio = torch.exp(d.log_prob(A[idx]).sum(-1) - LP[idx])
                    pg = -torch.min(ratio * ADV[idx], torch.clamp(ratio, 1 - args.clip, 1 + args.clip) * ADV[idx])
                    pg = pg.mean() if OWN is None else (pg * OWN[idx]).sum() / OWN[idx].sum().clamp(min=1.0)
                    t_mean = REF[idx]
                    m_ = BCM[idx][:, None] if BCM is not None else 1.0
                    w = 1.0 + args.bc_steer_weight * t_mean[:, 0].clamp(-1, 1) ** 2
                    bc = (((d.mean - t_mean) ** 2) * bc_dim * torch.stack([w, torch.ones_like(w)], -1) * m_).mean()
                    ((pg + bc_w * bc) * w_).backward()
                    with torch.no_grad():
                        ns = d.stddev
                        kl_ = (torch.log(ns / old_std) + (old_std ** 2 + (OM[idx] - d.mean) ** 2) / (2 * ns ** 2) - 0.5).sum(-1)
                        kl_t += (kl_.mean() if OWN is None else (kl_ * OWN[idx]).sum() / OWN[idx].sum().clamp(min=1.0)) * w_
                        cf_t += ((ratio - 1).abs() > args.clip).float().mean() * w_
                nn.utils.clip_grad_norm_(actor_params, 0.5)
                opt_a.step()
                kl = float(kl_t)
                cfs.append(float(cf_t))
                kls.append(kl)
                n_mb += 1
                if kl > 2.0 * ra.desired_kl:          # KL-adaptive learning rate (large-batch PPO)
                    lr = max(ra.lr_min, lr / 1.5)
                elif 0.0 < kl < 0.5 * ra.desired_kl:
                    lr = min(ra.lr_max, lr * 1.5)
                for g in opt_a.param_groups:
                    g['lr'] = lr
            if not warm and kls and np.mean(kls[-(M // mb):]) > 4.0 * ra.desired_kl:
                break
        set_log_std(frac)
        ref_f = {f for f, nm in enumerate(env.family_names) if nm in ra.crash_ref_families.split(',') or nm == 'all'}
        ref_eps = [d_['success'] for d_ in done_stats[-20000:] if d_.get('fam', 0) in ref_f][-2000:]
        if ra.crash_target > 0 and not warm and it % ra.crash_every == 0 and ra.crash_mode == 'global' and len(ref_eps) >= 500:
            sr = float(np.mean(ref_eps))
            old_cc = float(fam_cc[0])
            new_cc = max(ra.crash_min, old_cc * 0.9) if sr > ra.crash_target + 0.02 else (
                min(args.crash_max, old_cc * 1.1) if sr < ra.crash_target - 0.02 else old_cc)
            fam_cc[:] = new_cc
            env.set_attr('COLLISION_COST', cc_env())
            crash_cost = new_cc
            if new_cc != old_cc:
                print(f'[crash cost] {old_cc:.0f} -> {new_cc:.0f} (training success of {ra.crash_ref_families} {sr * 100:.1f}% vs target {ra.crash_target * 100:.0f}%)', flush=True)
            est = ', '.join(f'{nm} {np.clip(1.0 - fam_crash[f] / fam_laps[f], 0, 1) ** env.laps * 100:.0f}%'
                            for f, nm in enumerate(env.family_names) if fam_laps[f] >= 200)
            print(f'[2-lap success per family, from crashes per lap] {est}', flush=True)
        if ra.crash_target > 0 and not warm and it % ra.crash_every == 0 and ra.crash_mode == 'family':
            # 2-lap success estimated from crashes per lap driven (the success of finished episodes is biased early on:
            # on long courses only the early crashes have finished)
            msg = []
            for f, name in enumerate(env.family_names):
                if fam_laps[f] < 200:
                    continue
                sr = float(np.clip(1.0 - fam_crash[f] / fam_laps[f], 0.0, 1.0) ** env.laps)
                target, old_cc = fam_target.get(name, ra.crash_target), fam_cc[f]
                if sr > target + 0.02:
                    fam_cc[f] = max(ra.crash_min, fam_cc[f] * 0.9)
                elif sr < target - 0.02:
                    fam_cc[f] = min(args.crash_max, fam_cc[f] * 1.1)
                msg.append(f'{name} {sr * 100:.0f}%/{target * 100:.0f}% {old_cc:.0f}' + (f'->{fam_cc[f]:.0f}' if fam_cc[f] != old_cc else ''))
            env.set_attr('COLLISION_COST', cc_env())
            crash_cost = float(np.mean(fam_cc))
            if msg:
                print('[crash cost per family] (2-lap success from crashes per lap) ' + ', '.join(msg), flush=True)
        t_upd = time.time() - tu0
        # ---- log
        recent = done_stats[-2000:]
        mean_ = lambda k: float(np.mean([d_[k] for d_ in recent])) if recent else float('nan')
        rc = {k: float(v) / M for k, v in comp.items()}
        row = dict(it=it, total=total, warm=warm, ev=ev, evc=evc, crash_cost=crash_cost, fam_cc=dict(zip(env.family_names, fam_cc.tolist())), kl=float(np.mean(kls)) if kls else float('nan'), lr=lr, bc_w=bc_w,
                   line_cost=line_cost, crash=mean_('crash'), success=mean_('success'), stuck=mean_('stuck'), laps=mean_('laps'),
                   speed=mean_('speed'), vmax=mean_('vmax'), vmax_p90=float(np.quantile([d_['vmax'] for d_ in recent], 0.9)) if recent else float('nan'),
                   over6=float(v_hi[0]) / M, over75=float(v_hi[1]) / M,
                   episodes=len(rows and torch.cat(rows)), reward=rc, t_roll=t_roll, t_upd=t_upd)
        if float(h2h_acc[2]) > 0:
            row['h2h'] = dict(contacts=float(h2h_acc[0]), passes=float(h2h_acc[1]), opp_time=float(h2h_acc[2]) * env.dt)
        log.append(row)
        sps = M / (t_roll + t_upd)
        print(f'[it {it}/{n_iters}] {total / 1e6:.0f} M steps | ' + ('critic warm-up' if warm else
              f'kl {row["kl"]:.4f} lr {lr:.1e} clip {np.mean(cfs) if cfs else 0:.2f} bc_w {bc_w:.3f} line {line_cost:.2f}')
              + f' | EV {ev:.2f} crash EV {evc:.2f} | episodes (last {len(recent)}): crash {row["crash"] * 100:.0f}% '
              f'success {row["success"] * 100:.0f}% stuck {row["stuck"] * 100:.1f}% laps {row["laps"]:.2f} speed {row["speed"]:.2f}'
              f' | top speed mean {row["vmax"]:.2f} p90 {row["vmax_p90"]:.2f} | time >6 m/s {row["over6"] * 100:.1f}% >7.5 {row["over75"] * 100:.2f}%'
              f' | per step: prog {rc["forward_reward"]:.2f} lat -{rc["lat_cost"]:.3f} crash -{rc["collision_cost"]:.2f}'
              f' | rollout {t_roll:.1f}s update {t_upd:.1f}s ({sps / 1e3:.0f} k steps/s, total {IL._hms(time.time() - T_START)})'
              + (f' | h2h per 1000 s with an opponent: contacts {float(h2h_acc[0]) / max(float(h2h_acc[2]) * env.dt, 1e-9) * 1e3:.1f}'
                 f' passes {float(h2h_acc[1]) / max(float(h2h_acc[2]) * env.dt, 1e-9) * 1e3:.1f}' if float(h2h_acc[2]) > 0 else '')
              + (f' | GPU mem peak {torch.cuda.max_memory_reserved() / 2**30:.1f} GB' if dev.type == 'cuda' else ''),
              flush=True)
        del B, S, E, C, A, LP, OM, ADV, R, REF, ZB
        if total >= next_eval or it == n_iters:
            next_eval += ra.eval_every_steps
            te0 = time.time()
            base.eval()
            if phi is None:
                ev_ = evaluator.run(lambda env_, o, h: base(torch.cat([norm(o), enc(env_.extrinsics())], -1)).mean)
            else:
                def adapt_act(env_, o, h):
                    return base(torch.cat([norm(o), phi(h)], -1)).mean
                adapt_act.norm = norm
                ev_ = evaluator.run(adapt_act, need_hist=ra.hist)
            score = float(np.mean([v[0] for v in ev_.values()]))
            gain, n_common = paired_time_gain(ev_, best['ev'])
            better = score > best['score'] + 1e-9 or (score >= best['score'] - 1e-9 and np.isfinite(gain) and gain > 0)
            cprint(eval_line(f'eval @ {total / 1e6:.0f} M', ev_, evaluator.vmax) + f' | mean success {score * 100:.2f}% (best {best["name"]} '
                   f'{best["score"] * 100:.2f}%) | {gain:+.2f} s per run vs best on {n_common} runs' + (' -> best' if better else '')
                   + f' ({time.time() - te0:.0f} s)', color='green' if better else 'cyan', bold=True)
            row.update(eval={k: (v[0], v[1]) for k, v in ev_.items()}, eval_res={k: v[2] for k, v in ev_.items()}, score=score, best=better)
            ck = dict(base=base.state_dict(), enc=enc.state_dict(), critic=critic.state_dict(),
                      ccritic=ccritic.state_dict() if ccritic is not None else None, priv_rms=priv_rms.state(),
                      it=it, total=total, eval={k: (v[0], v[1]) for k, v in ev_.items()},
                      base_module=copy.deepcopy(base).cpu(), enc_module=copy.deepcopy(enc).cpu(), z_dim=ra.z_dim,
                      extrinsics=list(env.EXTRINSICS), il=args.il, init=ra.init)
            if phi is not None:                     # a student checkpoint (pi + phi) for the recorders / deployment
                ck.update(phi=phi.state_dict(), phi_module=copy.deepcopy(phi).cpu(), hist=ra.hist, z_dim=Z_DIM)
            torch.save(ck, f'{args.save_dir}/{out_dir}/last.pt')
            torch.save(ck, f'{args.save_dir}/{out_dir}/eval{total / 1e6:.0f}M.pt')   # (12/05) every evaluated checkpoint (~6 MB) for the selection
            if better:
                best = dict(ev=ev_, score=score, name=f'{total / 1e6:.0f} M')
                torch.save(ck, f'{args.save_dir}/{out_dir}/best.pt')
        with open(f'{args.save_dir}/train_log.pkl', 'wb') as f:
            pickle.dump(log, f)
        hist_rows.append({k: v for k, v in row.items() if k not in ('eval_res', 'reward')} | dict(prog=rc.get('forward_reward'), sps=sps))
        write_live(args.save_dir, dict(phase='teacher', rows=hist_rows[-2000:], best=best['name'], best_score=best['score'],
                                       n_iters=n_iters, eval_every=ra.eval_every_steps), env, sel, LV, env.dt)
    cprint(f'[done] teacher best: {best["name"]} mean success {best["score"] * 100:.2f}%', bold=True)


def train_student(args, ra, env, evaluator, base, enc, norm, dev, best):
    '''RMA phase 2: phi(history) -> z_hat regressed onto mu(e) while pi(obs, z_hat) drives (pi, mu frozen)'''
    N, H = ra.gpu_envs, ra.hist
    D = args.obs_dim + 2
    phi = Adaptation(D, ra.z_dim, H).to(dev)
    opt = torch.optim.Adam(phi.parameters(), lr=ra.student_lr)
    for prm in base.parameters():                  # (12/10) pi is frozen here; no grads into it from the action-matching loss
        prm.requires_grad_(False)
    obs, _ = env.reset()
    hist = torch.zeros(N, H, D, dtype=F32, device=dev)
    total, it, next_eval = 0, 0, ra.eval_every_steps
    T = ra.horizon
    n_iters = int(ra.rma_steps // (N * T))
    T_START = time.time()
    log = []
    print(f'[student] {N} envs x {T} steps per iteration, history {H} steps, {ra.student_keep * 100:.1f}% of the envs stored '
          f'per step (~{N * T * ra.student_keep * H * D * 2 / 1e9:.1f} GB)', flush=True)
    while it < n_iters:
        t0 = time.time()
        X, Z, O = [], [], []
        act_w = float(getattr(ra, 'student_act_w', 0.0) or 0.0)
        for t in range(T):
            with torch.no_grad():
                z = enc(env.extrinsics())
                zh = phi(hist)
                a = torch.clamp(base(torch.cat([norm(obs), zh], -1)).sample(), -1, 1)
            keep = torch.rand(N, device=dev) < ra.student_keep        # a subset per step (memory), stored as float16
            X.append(hist[keep].half())
            Z.append(z[keep])
            if act_w > 0:
                O.append(norm(obs)[keep].half())
            nobs, _, _, te, tr, info = env.step(a)
            done = te | tr
            step_feat = torch.cat([norm(obs), a], 1)
            hist = torch.cat([hist[:, 1:], step_feat[:, None]], 1)
            hist = torch.where(done[:, None, None], torch.zeros_like(hist), hist)        # a new episode starts empty
            obs = nobs
        total += N * T
        X, Z = torch.cat(X), torch.cat(Z)
        O = torch.cat(O) if act_w > 0 else None
        losses, alosses = [], []
        mbs = X.shape[0] // ra.minibatches
        for ep_ in range(ra.rma_epochs):
            perm = torch.randperm(X.shape[0], device=dev)
            for i in range(0, X.shape[0] - mbs + 1, mbs):
                idx = perm[i:i + mbs]
                zh_ = phi(X[idx].float())
                l = ((zh_ - Z[idx]) ** 2).mean()
                if act_w > 0:                     # (12/10) action matching through the frozen pi (only phi is optimised)
                    o_ = O[idx].float()
                    with torch.no_grad():
                        a_t = base(torch.cat([o_, Z[idx]], -1)).mean
                    la = ((base(torch.cat([o_, zh_], -1)).mean - a_t) ** 2).mean()
                    alosses.append(la.item())
                    l = l + act_w * la
                opt.zero_grad()
                l.backward()
                nn.utils.clip_grad_norm_(phi.parameters(), 1.0)
                opt.step()
                losses.append(l.item())
        it += 1
        del X, Z, O
        log.append(dict(it=it, total=total, loss=float(np.mean(losses)), act_loss=float(np.mean(alosses)) if alosses else None))
        print(f'[student it {it}/{n_iters}] {total / 1e6:.0f} M steps | z regression {np.mean(losses[-ra.minibatches:]):.5f} '
              + (f'| action mse {np.mean(alosses[-ra.minibatches:]):.6f} (w {act_w:g}) ' if alosses else '') +
              f'({time.time() - t0:.1f} s, total {IL._hms(time.time() - T_START)})', flush=True)
        if total >= next_eval or it == n_iters:
            next_eval += ra.eval_every_steps
            phi.eval()

            def student_act(env_, o, h):
                return base(torch.cat([norm(o), phi(h)], -1)).mean
            student_act.norm = norm
            ev_ = evaluator.run(student_act, need_hist=H)
            phi.train()
            score = float(np.mean([v[0] for v in ev_.values()]))
            gain, n_common = paired_time_gain(ev_, best['ev'])
            cprint(eval_line(f'student eval @ {total / 1e6:.0f} M', ev_, evaluator.vmax) + f' | mean success {score * 100:.2f}% '
                   f'(teacher {best["score"] * 100:.2f}%) | {gain:+.2f} s per run vs teacher on {n_common} runs', color='cyan', bold=True)
            torch.save(dict(phi=phi.state_dict(), phi_module=copy.deepcopy(phi).cpu(), base_module=copy.deepcopy(base).cpu(),
                            hist=H, z_dim=ra.z_dim, it=it, total=total, eval={k: (v[0], v[1]) for k, v in ev_.items()}, il=args.il),
                       f'{args.save_dir}/student/last.pt')
            with open(f'{args.save_dir}/student_log.pkl', 'wb') as f:
                pickle.dump(log, f)


if __name__ == '__main__':
    main()
