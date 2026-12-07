#!/usr/bin/env python3
'''
12/05: RMA9 continued (A-RMA adapt phase) on the simulator matched to the 12/04 car. Prints the train_rma_gpu.py
command (RMA9's saved options + the overrides below); it starts nothing.

    cd src/f1tenth
    python3 rma_continue_1205.py --name rma --algo_idx 10 [--maps ROOT1:ROOT2] [--steps 150e6] > cmd.sh

Overrides vs RMA9 (results/rma/9/backup/rma_args_adapt.json):
    sim_override  configs/task/sim_override_1204_car.yaml (12/04 car: steering lock, accel / brake, jerk, plan, gains)
    line_cost 2   (RMA9 10) and bc_start 0.1 (RMA9 0.5): a continued run starts with weak pulls toward the race line
                  and the expert, so RMA9 is not dragged back to the expert's driving in the first ~5 M steps
                  (both decay to 0 within line_cost_decay_updates x n_steps = 120 x 44000 = 5.3 M steps as before)
    gae 0.98      (RMA9 0.95): longer credit assignment (a hairpin costs time seconds after the braking point)
    moving starts before tight corners: sim_override approach_start_prob 0.2
    teacher / student checkpoints: results/rma/9/adapt/eval302M.pt (pi and phi of RMA9)
    gpu_envs 16384 (RTX 5060 Ti 8 GB: 32768 is slower), checkpoints / evaluation every 15 M steps
Environment for the 8 GB GPU / 16 GB PC: F1_MAP_MAX=100 (tracks per family on the GPU), F1_SIM_WORKERS=4,
F1_MAP_ROTATE=30e6: next slice of every family every 30 M steps (a swap takes ~3 min), so all tracks get used.
'''
import argparse
import json
import re

OVERRIDES = dict(
    phase='adapt', sim_override='configs/task/sim_override_1204_car.yaml',
    teacher_ckpt='results/rma/9/adapt/eval302M.pt', student_ckpt='results/rma/9/adapt/eval302M.pt',
    il='imitation/17init', init='ppo_s2r/39w60',
    line_cost=2.0, bc_start=0.1, gae=0.98,
    gpu_envs=16384, eval_every_steps=15e6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='rma')
    ap.add_argument('--algo_idx', type=int, required=True)
    ap.add_argument('--steps', type=float, default=150e6)
    ap.add_argument('--maps', default='', help='F1_MAP_ROOTS (two roots, ":"-separated); empty = installation + installation_1203')
    ap.add_argument('--map_max', type=int, default=100)
    ap.add_argument('--plain', action='store_true', help='control: no moving starts (sim_override_1204_car_plain), GAE 0.95')
    ap.add_argument('--override', default='', help='sim_override yaml instead of sim_override_1204_car.yaml')
    ap.add_argument('--eval_every', type=float, default=15e6)
    ap.add_argument('--seed', type=int, default=None)
    ap.add_argument('--from_ckpt', default='', help='continue from this checkpoint (pi + critic + phi) instead of RMA9')
    ap.add_argument('--crash_start', type=float, default=None)
    ap.add_argument('--no_pull', action='store_true', help='no race-line cost / imitation (a continuation of a continuation)')
    ap.add_argument('--real', nargs='*', default=[], help='real-course evaluation tracks (--real_tracks)')
    ap.add_argument('--set', nargs='*', default=[], help='extra overrides k=v (e.g. lap_bonus=60)')
    ap.add_argument('--rotate', type=float, default=30e6, help='steps between track-set rotations (0 = off)')
    a = ap.parse_args()
    args = json.load(open('results/rma/9/backup/rma_args_adapt.json'))
    args.update(OVERRIDES, name=a.name, algo_idx=a.algo_idx, rma_steps=a.steps)
    args['eval_every_steps'] = a.eval_every
    if a.seed is not None:
        args['seed'] = a.seed
    if a.from_ckpt:
        args.update(teacher_ckpt=a.from_ckpt, student_ckpt=a.from_ckpt)
    if a.crash_start is not None:
        args['crash_start'] = a.crash_start
    if a.no_pull:
        args.update(line_cost=0.0, bc_start=1e-6, bc_end=1e-6, anneal_imitation_with_line=0)
    for kv in a.set:
        k, v = kv.split('=', 1)
        args[k] = (int(v) if v.lstrip('-').isdigit() else
                   float(v) if v.replace('.', '', 1).replace('e', '', 1).replace('-', '', 1).isdigit() else v)
        if k.endswith('_updates') and isinstance(args[k], float):
            args[k] = int(args[k])          # line_guidance.validate wants an int update count
    if a.override:
        args['sim_override'] = a.override
    if a.plain:
        args.update(sim_override='configs/task/sim_override_1204_car_plain.yaml', gae=0.95)
    src = open('train_rma_gpu.py').read() + open('train_ppo_s2r.py').read()
    flags = set(re.findall(r"add_argument\('--([a-zA-Z0-9_]+)'", src))
    store_true = set(re.findall(r"add_argument\('--([a-zA-Z0-9_]+)'[^)]*store_true", src))
    out = []
    for k, v in args.items():
        # crash_target: defined by both parsers (the saved value is train_ppo_s2r's); save_dir / device: derived
        if k not in flags or v is None or v == '' or k in ('save_dir', 'device', 'crash_target'):
            continue
        if k in store_true:
            if v:
                out.append(f'--{k}')
            continue
        out += [f'--{k}', str(int(v) if isinstance(v, bool) else v)]
    if a.real:
        out += ['--real_tracks'] + a.real
    env = f'F1_MAP_MAX={a.map_max} F1_SIM_WORKERS=4 F1_MAP_ROTATE={a.rotate:g}' + (f' F1_MAP_ROOTS={a.maps}' if a.maps else '')
    print(f'{env} python -u train_rma_gpu.py ' + ' '.join(out))


if __name__ == '__main__':
    main()
