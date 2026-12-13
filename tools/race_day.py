#!/usr/bin/env python3
'''
Race day (12/15 qualifying): new map of the course -> race lines -> checks -> localization tables -> simulator check
-> car config, in one command (plan: docs/RACE_DAY_1215.md).

Before this, on the car day: drive the mapping run and build map + course with the existing tool
    tools/map_session.sh --finish NAME [--t0 S --t1 S]          (maps/run_MMDD_HHMM/ + maps_real/NAME(_rev).npz)
Then:
    ~/venv/f1tenth/bin/python tools/race_day.py NAME --map maps/run_MMDD_HHMM [--base preview_<race model>]
        [--lines 1205|1207] [--block x0,y0,x1,y1 ...] [--steps ...]

Steps (--steps, default all, in this order):
  track   maps_real/NAME(_rev).npz from the map (tools/map_to_track.py); only when missing, or with --block / --poses
  recenter the course's centerline / widths replaced by the taut reference moved to the corridor middle (wall margin
          0.35 m), as tools/mintime_raceline.py --recenter did for Qualify1202 on 12/02: the training set's
          Qualify1202(_rev) went through this (12/09: map_to_track + this step reproduce it to 0.0 cm). Without it
          the MLTS reverse line failed at every wall margin (body corners 0.07 m) -> race_day/NAME/course/
  lines   MLTS race lines with the SAME settings as the race model's training lines (--lines 1205 / 1207; default:
          read from the --base config's course name, ..._l1205.npz -> 1205):
          course/NAME(_rev).npz -> maps_real/NAME_l<lines>(_rev).npz. Wall margins 0.35 / 0.30 / 0.25 m solved at once,
          the widest that works is kept (as planning/1203_raceline/gen/gen_asym.sh on branch
          claude/1203-mlts-raceline); never the old line
  check   per line: MLTS source, wall margin, body corners, per-side minimum radius vs the car's full-lock radius,
          planned lap vs the training set's line of the old course; picture lines.png
  cache   the localization tables next to the map (pf_glt_*.npz, nn_grid_125.npz), built on this PC (3-6 s here) and
          committed with the map, so the car does not build them when it starts
  diff    tools/map_diff.py old map vs new map: where the walls moved (map_diff.png)
  sim     the race model in the training simulator (tools/race_day_sim.py, run inside a checkout of branch
          claude/1205-rma-car-sim) on the new lines and on the training set's old-course lines, nominal car sim and
          car-matched 12/08 sim: completion, standing / flying lap
  config  src/f1tenth_ros/f1tenth_stack/config/agent_preview_race.yaml = the --base config with course / map_dir
          replaced -> on the car: MODEL=preview_race tools/drive_session.sh
Everything is written to race_day/NAME/ (report.md, logs, pictures). Nothing is committed: the report ends with the
git commands.
'''
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser('~')
CONFIG_DIR = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config')

# race-line settings of the training sets (the race model must drive the line family it was trained on).
# 1205 / 1207 = planning/1203_raceline/gen/gen_asym.sh (12/05, 12/07): per-side curvature from the 12/04 car's full-lock
# circles (left R 0.86 m, right R 0.95 m; check limits = measured full lock + 5 %), accel 4.3 / brake 4.5 m/s^2,
# cornering grip 6.0 (1205) or 7.0 (1207, car lateral p90). Real courses (maps_real): wall margin 0.35 m first.
LINESETS = {
    '1207': dict(a_lat=7.0, kmax_left=1.16, kmax_right=1.05, check_left=1.22, check_right=1.10, a_acc=4.3, a_brake=4.5,
                 clearances=(0.35, 0.30, 0.25),
                 trainset=f'{HOME}/projects/Autonomous-Driving-2026-codex-training/src/f1tenth/installation_1207'),
    '1205': dict(a_lat=6.0, kmax_left=1.16, kmax_right=1.05, check_left=1.22, check_right=1.10, a_acc=4.3, a_brake=4.5,
                 clearances=(0.35, 0.30, 0.25),
                 trainset=f'{HOME}/projects/Autonomous-Driving-2026-codex-training/src/f1tenth/installation_1205'),
}
STEPS = ('track', 'recenter', 'lines', 'check', 'cache', 'diff', 'sim', 'config')
SIM_OVERRIDES = (('nominal car', 'configs/task/sim_override_1204_car_main.yaml'),
                 ('car-matched 12/08', 'configs/task/sim_eval_car1208.yaml'))


# recenter step, run with the MLTS python in the raceline checkout (its tools/mintime_raceline.py): the same code as
# mintime_raceline.py --recenter without the (slow) line optimization. argv: src.npz dst.npz clearance
RECENTER = r'''
import sys, numpy as np
sys.path[:0] = ['tools', 'src/f1tenth']
from mintime_raceline import taut_reference, centered_reference
from utils.raceline import resample_closed
from scipy.ndimage import distance_transform_edt
src, dst, clr = sys.argv[1], sys.argv[2], float(sys.argv[3])
z = np.load(src)
d = {k: z[k] for k in z.files}
res = float(z['resolution'])
org = np.asarray(z['origin'][:2], float)
dist = distance_transform_edt(z['occupancy'] > 128) * res
ref = taut_reference(resample_closed(z['centerline'].astype(float), 0.1)[0], dist, org, res, clr, log=None)
c, wl, wr = centered_reference(ref, dist, org, res)
k = int(np.argmin(np.sum((c - z['centerline'][0]) ** 2, 1)))
c, wl, wr = np.roll(c, -k, 0), np.roll(wl, -k), np.roll(wr, -k)
L = float(np.sum(np.linalg.norm(np.roll(c, -1, 0) - c, axis=1)))
d.update(centerline=c.astype(np.float32), w_left=wl.astype(np.float32), w_right=wr.astype(np.float32), length=L)
np.savez_compressed(dst, **d)
print(f'centerline {L:.2f} m (map_to_track {float(z["length"]):.2f} m), min width {(wl + wr).min():.2f} m')
'''


class Report:
    def __init__(self, path):
        self.path, self.lines, self.problems = path, [], []

    def add(self, s=''):
        print(s, flush=True)
        self.lines.append(s)

    def problem(self, s):
        self.problems.append(s)
        self.add(f'**PROBLEM:** {s}')

    def write(self):
        head = ['# Race day report', '', f'{time.strftime("%Y-%m-%d %H:%M")}', '']
        head += ['## Result: ' + ('OK' if not self.problems else f'{len(self.problems)} problem(s)'), '']
        head += [f'- {p}' for p in self.problems] + ([''] if self.problems else [])
        with open(self.path, 'w') as f:
            f.write('\n'.join(head + self.lines) + '\n')


def run(cmd, log, cwd=None, env=None, timeout=None):
    '''run a command, output to log; returns (exit code, seconds)'''
    t0 = time.time()
    with open(log, 'w') as f:
        f.write('$ ' + ' '.join(cmd) + '\n')
        f.flush()
        try:
            r = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = -9
    return code, time.time() - t0


def rel(p):
    '''path for the report: relative to the repo when inside it (git add from the repo root), else absolute'''
    p = os.path.abspath(p)
    return os.path.relpath(p, REPO) if p.startswith(REPO + os.sep) else p


def radius_by_side(P, chord=1.0, ds=0.05):
    '''minimum turn radius [m] per side (left = counter-clockwise) from circles through points +-chord/2 apart'''
    P = np.asarray(P, float)[:, :2]
    seg = np.linalg.norm(np.diff(np.r_[P, P[:1]], axis=0), axis=1)
    s = np.r_[0.0, np.cumsum(seg)]
    L = s[-1]
    t = np.arange(0.0, L, ds)
    Q = np.c_[np.interp(t, s, np.r_[P[:, 0], P[0, 0]]), np.interp(t, s, np.r_[P[:, 1], P[0, 1]])]
    k = int(round(chord / 2 / ds))
    a, b, c = np.roll(Q, k, 0), Q, np.roll(Q, -k, 0)
    cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    la, lb, lc = (np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(c - a, axis=1))
    curv = 2 * cross / np.maximum(la * lb * lc, 1e-9)            # signed: + left
    left = 1 / curv.max() if curv.max() > 1e-6 else np.inf
    right = 1 / -curv.min() if curv.min() < -1e-6 else np.inf
    return float(left), float(right)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('name', help='course name as in map_session.sh --finish NAME (letters / digits)')
    ap.add_argument('--map', required=True, help='maps/run_MMDD_HHMM (tools/map_offline.py output)')
    ap.add_argument('--steps', default=','.join(STEPS), help=f'comma list of {",".join(STEPS)}')
    ap.add_argument('--lines', default=None, choices=sorted(LINESETS), help='race-line settings = the race model\'s '
                    'training set (1207: cornering grip 7.0, the round-2 long teacher; 1205: 6.0, model 20). Default: '
                    'from the --base config\'s course file name (..._l1205.npz -> 1205)')
    ap.add_argument('--base', default='preview_rma_next', help='car config to copy (config/agent_<base>.yaml): the race '
                    'model, its checkpoint and every other setting')
    ap.add_argument('--old_map', default='maps/run_1202_1938')
    ap.add_argument('--old_name', default='Qualify1202', help='the old course\'s name in the training set (sim baseline)')
    ap.add_argument('--block', action='append', default=[], metavar='x0,y0,x1,y1', help='map_to_track.py --block')
    ap.add_argument('--poses', default=None, help='map_to_track.py --poses (e.g. without the lead-in to the course)')
    ap.add_argument('--maps_real', default=os.path.join(REPO, 'src/f1tenth/installation/maps_real'))
    ap.add_argument('--config_out', default=os.path.join(CONFIG_DIR, 'agent_preview_race.yaml'))
    ap.add_argument('--out', default=None, help='report folder (default race_day/NAME)')
    ap.add_argument('--py', default=None, help='python for the car-repo tools (default ~/venv/f1tenth)')
    ap.add_argument('--raceline_repo', default=f'{HOME}/projects/raceline_ext/wt1201',
                    help='checkout of branch claude/1203-mlts-raceline (tools/mlts_raceline.py)')
    ap.add_argument('--mlts_py', default=f'{HOME}/venv/mlts/bin/python', help='python with casadi (setup_mlts_env.sh)')
    ap.add_argument('--train_repo', default=f'{HOME}/projects/ad_rmasim',
                    help='checkout of branch claude/1205-rma-car-sim (rma_sections_plan_1208.py, sim configs)')
    ap.add_argument('--train_py', default=f'{HOME}/venv/f1tenth-gpu/bin/python')
    ap.add_argument('--ckpt', default=None, help='race model checkpoint (default: rma_ckpt of the --base config)')
    ap.add_argument('--sim_n', type=int, default=16, help='simulator runs per course and direction')
    ap.add_argument('--sim_device', default='cpu', help='cpu (default: the GPU may be training) or cuda')
    a = ap.parse_args()
    steps = [s for s in a.steps.split(',') if s]
    bad = [s for s in steps if s not in STEPS]
    if bad:
        sys.exit(f'unknown steps {bad}')
    os.chdir(REPO)
    py = a.py or next((p for p in (f'{HOME}/venv/torch210/bin/python', f'{HOME}/venv/f1tenth/bin/python')
                       if os.path.exists(p)), sys.executable)
    base_yaml = os.path.join(CONFIG_DIR, f'agent_{a.base}.yaml')
    why = 'given'
    if a.lines is None:
        # the base config's course is the line family its model was trained on (Qualify1202_l1205.npz = 1205)
        m = re.search(r'^\s*course:\s*\S*_l(\d{4})(?:_rev)?\.npz', open(base_yaml).read(), re.M) \
            if os.path.exists(base_yaml) else None
        if not m or m.group(1) not in LINESETS:
            sys.exit(f'--lines not given and not readable from {base_yaml} (course ..._lNNNN.npz): pass --lines '
                     f'{"/".join(sorted(LINESETS))} = the line settings the race model was trained on')
        a.lines, why = m.group(1), f'from the course of agent_{a.base}.yaml'
    ls = LINESETS[a.lines]
    out = os.path.abspath(a.out or os.path.join(REPO, 'race_day', a.name))
    os.makedirs(out, exist_ok=True)
    rep = Report(os.path.join(out, 'report.md'))
    mapdir = os.path.abspath(a.map)
    trk = {d: os.path.join(a.maps_real, f'{a.name}{d}.npz') for d in ('', '_rev')}
    tag = f'{a.name}_l{a.lines}'
    lines = {d: os.path.join(a.maps_real, f'{tag}{d}.npz') for d in ('', '_rev')}
    rep.add(f'- course `{a.name}`, map `{rel(mapdir)}`, line settings {a.lines} ({why}) '
            f'(cornering grip {ls["a_lat"]}, kmax left {ls["kmax_left"]} / right {ls["kmax_right"]}, accel {ls["a_acc"]}, '
            f'brake {ls["a_brake"]}), base config `agent_{a.base}.yaml`')
    rep.add(f'- steps: {", ".join(steps)}')
    rep.add()
    if not os.path.exists(os.path.join(mapdir, 'map.yaml')):
        sys.exit(f'no map at {mapdir} (map.yaml)')

    # ---- track
    if 'track' in steps:
        rep.add('## Course files (map_to_track)')
        if a.block or a.poses or not all(os.path.exists(p) for p in trk.values()):
            cmd = [py, 'tools/map_to_track.py', mapdir, '--name', a.name, '--out', a.maps_real]
            cmd += [f'--block={b}' for b in a.block] + (['--poses', a.poses] if a.poses else [])
            code, dt = run(cmd, os.path.join(out, 'track.log'))
            tail = open(os.path.join(out, 'track.log')).read().strip().splitlines()[-3:]
            rep.add(f'- map_to_track: exit {code}, {dt:.0f} s: ' + ' / '.join(t.strip() for t in tail))
            if code != 0:
                rep.problem('map_to_track failed (see track.log): fix the map / --block / --poses first')
                rep.write()
                sys.exit(1)
        else:
            rep.add('- course files exist (made by map_session.sh --finish): kept')
        for d, p in trk.items():
            z = np.load(p, allow_pickle=True)
            wl, wr = np.asarray(z['w_left'], float), np.asarray(z['w_right'], float)
            rep.add(f'- `{os.path.basename(p)}`: length {float(z["length"]):.1f} m, half width p5 left {np.percentile(wl, 5):.2f} / '
                    f'right {np.percentile(wr, 5):.2f} m, min {wl.min():.2f} / {wr.min():.2f} m')
            if min(wl.min(), wr.min()) < 0.15:
                rep.problem(f'{os.path.basename(p)}: corridor half width {min(wl.min(), wr.min()):.2f} m somewhere: a wall '
                            f'cuts the course (smeared map or a closed gap) -> look at {a.name}{d}_check.png')
        rep.add()

    # ---- recenter
    course = {d: os.path.join(out, 'course', f'{a.name}{d}.npz') for d in ('', '_rev')}
    if 'recenter' in steps:
        rep.add('## Course centerline (taut reference, re-centred)')
        os.makedirs(os.path.join(out, 'course'), exist_ok=True)
        for d, p in trk.items():
            if os.path.exists(course[d]):
                os.remove(course[d])            # never a stale file from an earlier run
            code, dt = run([a.mlts_py, '-c', RECENTER, p, course[d], '0.35'], os.path.join(out, f'recenter{d}.log'),
                           cwd=a.raceline_repo)
            last = open(os.path.join(out, f'recenter{d}.log')).read().strip().splitlines()[-1]
            rep.add(f'- `{a.name}{d}`: exit {code}, {dt:.0f} s: {last}')
            if code != 0:
                rep.problem(f'recenter {a.name}{d} failed (recenter{d}.log)')
        rep.add()

    # ---- lines
    if 'lines' in steps:
        rep.add(f'## Race lines (MLTS, settings {a.lines})')
        mlts = os.path.join(a.raceline_repo, 'tools/mlts_raceline.py')
        for p in (mlts, a.mlts_py):
            if not os.path.exists(p):
                rep.problem(f'missing {p}: see docs/RACE_DAY_1215.md (setup)')
                rep.write()
                sys.exit(1)
        env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
        # every direction x wall margin at once (12/09 rehearsal: the reverse Qualify1202 fails at 0.35 / 0.30 after
        # 5 / 3 min each, one after the other 10+ min): take the widest margin that solved
        for d in trk:                           # never a stale line from an earlier run
            for f in (lines[d], os.path.join(out, f'line{d or "_fwd"}.json')):
                if os.path.exists(f):
                    os.remove(f)
        src_ = {d: course[d] if os.path.exists(course[d]) else trk[d] for d in trk}
        if src_ != course:
            rep.problem('lines from the raw map_to_track course (recenter step not run): may differ from the training '
                        'course processing')
        procs = {}
        for d, p in src_.items():
            for c in ls['clearances']:
                od = os.path.join(out, f'mlts_c{int(round(c * 100))}{d or "_fwd"}')
                if os.path.isdir(od):
                    shutil.rmtree(od)
                os.makedirs(od)
                cmd = [a.mlts_py, mlts, p, '--out', od, '--clearance', str(c), '--kmax_left', str(ls['kmax_left']),
                       '--kmax_right', str(ls['kmax_right']), '--check_left', str(ls['check_left']),
                       '--check_right', str(ls['check_right']), '--a_lat', str(ls['a_lat']), '--a_acc', str(ls['a_acc']),
                       '--a_brake', str(ls['a_brake']), '--workers', '1']
                lf = open(od + '.log', 'w')
                procs[(d, c)] = (subprocess.Popen(cmd, cwd=a.raceline_repo, env=env, stdout=lf, stderr=subprocess.STDOUT),
                                 od, lf)
        t0 = time.time()
        rep.add(f'- {len(procs)} MLTS runs in parallel (2 directions x wall margin {", ".join(map(str, ls["clearances"]))} m)')
        todo = dict(src_)
        for (d, c), (pr, od, lf) in procs.items():
            pr.wait()
            lf.close()
            f = os.path.join(od, os.path.basename(src_[d]))
            src = ''
            if os.path.exists(f):
                src = str(np.load(f, allow_pickle=True).get('raceline_source', ''))
            ok = src == 'mlts_1203'
            rj = os.path.join(od, 'report.json')
            info = {}
            if os.path.exists(rj):              # {'tracks': [{'track', 'clearance_used', 'best': {...}, ...}]}
                r = json.load(open(rj))
                tr = r.get('tracks', []) if isinstance(r, dict) else []
                if tr and isinstance(tr[0], dict):
                    info = dict(tr[0].get('best') or {}, clearance_used=tr[0].get('clearance_used'),
                                seconds=tr[0].get('seconds'))
            took = info.get('seconds')
            rep.add(f'- `{a.name}{d}` wall margin {c:.2f} m: {"OK" if ok else "no MLTS line"}'
                    + (f' ({took:.0f} s)' if took else ''))
            if ok and d in todo:                 # clearances in decreasing order: the first OK is the widest margin
                shutil.copy(f, lines[d])
                with open(os.path.join(out, f'line{d or "_fwd"}.json'), 'w') as g:
                    json.dump(dict(clearance=c, info=info), g, indent=1, default=float)
                del todo[d]
        rep.add(f'- all MLTS runs done in {time.time() - t0:.0f} s')
        for d in todo:
            rep.problem(f'{a.name}{d}: no MLTS line down to wall margin {ls["clearances"][-1]} m '
                        f'(see {out}/mlts_*.log); the old-map line config stays the fallback')
        rep.add()

    # ---- check
    if 'check' in steps:
        rep.add('## Line check')
        rlim = (1 / ls['check_left'], 1 / ls['check_right'])
        rep.add(f'| line | source | wall margin used | closest wall (centre) | body corners | min radius left / right '
                f'(limit {rlim[0]:.2f} / {rlim[1]:.2f}) | length | planned lap | training-set old course |')
        rep.add('|---|---|---|---|---|---|---|---|---|')
        old_lines = {d: os.path.join(ls['trainset'], 'maps_real', f'{a.old_name}{d}.npz') for d in ('', '_rev')}
        for d, p in lines.items():
            if not os.path.exists(p):
                rep.problem(f'{os.path.basename(p)} missing (lines step not run or failed)')
                continue
            z = np.load(p, allow_pickle=True)
            src = str(z.get('raceline_source', ''))
            jf = os.path.join(out, f'line{d or "_fwd"}.json')
            j = json.load(open(jf)) if os.path.exists(jf) else {}
            info = j.get('info', {})
            rl, rr = radius_by_side(z['raceline'])
            lap = info.get('lap_s_combined')
            old = ''
            if os.path.exists(old_lines[d]):
                zo = np.load(old_lines[d], allow_pickle=True)
                orl, orr = radius_by_side(zo['raceline'])
                old = f'radius {orl:.2f} / {orr:.2f} m'
            rep.add(f'| `{os.path.basename(p)}` | {src} | {j.get("clearance", float("nan")):.2f} m | '
                    f'{info.get("clearance_m", float("nan")):.3f} m | {info.get("body_clearance_m", float("nan")):.3f} m | '
                    f'{rl:.2f} / {rr:.2f} m | {info.get("length_m", float("nan")):.1f} m | '
                    f'{lap if lap is None else round(lap, 2)} s | {old} |')
            if src != 'mlts_1203':
                rep.problem(f'{os.path.basename(p)}: not an MLTS line ({src})')
            if rl < rlim[0] - 0.01 or rr < rlim[1] - 0.01:
                rep.problem(f'{os.path.basename(p)}: radius {rl:.2f} / {rr:.2f} m tighter than the car can turn')
            if info and not info.get('feasible', True):
                rep.problem(f'{os.path.basename(p)}: MLTS check not passed ({info})')
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            fig, axs = plt.subplots(1, 2, figsize=(16, 8))
            for ax, (d, p) in zip(axs, lines.items()):
                if not os.path.exists(p):
                    continue
                z = np.load(p, allow_pickle=True)
                occ, org, res = np.asarray(z['occupancy']), np.asarray(z['origin'], float), float(z['resolution'])
                H, W = occ.shape
                ax.imshow(occ > 128, origin='lower', cmap='gray', extent=(org[0], org[0] + W * res, org[1], org[1] + H * res),
                          vmin=0, vmax=1)            # corridor white, walls / outside black
                c, r = np.asarray(z['centerline'], float), np.asarray(z['raceline'], float)
                ax.plot(*np.r_[c, c[:1]][:, :2].T, '-', c='tab:blue', lw=0.6, label='centerline')
                ax.plot(*np.r_[r, r[:1]][:, :2].T, '-', c='tab:red', lw=1.2, label='race line')
                ax.plot(*r[0, :2], 'o', c='k')
                ax.set_title(os.path.basename(p))
                ax.set_aspect('equal')
                ax.legend(fontsize=8)
            fig.tight_layout()
            fig.savefig(os.path.join(out, 'lines.png'), dpi=110)
            rep.add('')
            rep.add('![lines](lines.png)')
        except Exception as e:                   # noqa: BLE001 (a picture must not stop the race-day run)
            rep.add(f'- (lines.png not drawn: {e!r})')
        rep.add()

    # ---- cache
    if 'cache' in steps:
        rep.add('## Localization tables')
        code_ = ('import sys, time; sys.path.insert(0, "src/f1tenth"); t = time.time(); '
                 'from utils.localizer_pf import ParticleLocalizer; ParticleLocalizer(sys.argv[1]); '
                 'print(f"built in {time.time() - t:.1f} s")')
        code, dt = run([py, '-c', code_, mapdir], os.path.join(out, 'cache.log'))
        made = sorted(f for f in os.listdir(mapdir) if f.startswith(('pf_glt_', 'nn_grid_')))
        rep.add(f'- exit {code}, {dt:.0f} s: {", ".join(made)} in `{rel(mapdir)}`')
        if code != 0 or not any(f.startswith('pf_glt_') for f in made):
            rep.problem('localization tables not built (cache.log)')
        rep.add()

    # ---- diff
    if 'diff' in steps:
        rep.add('## Map change vs the old map')
        if os.path.exists(os.path.join(a.old_map, 'map.yaml')):
            cmd = [py, 'tools/map_diff.py', a.old_map, mapdir, '--out', os.path.join(out, 'map_diff.png'),
                   '--json', os.path.join(out, 'map_diff.json')]
            if os.path.exists(trk['']):
                cmd += ['--course', trk['']]
            code, dt = run(cmd, os.path.join(out, 'diff.log'))
            for line in open(os.path.join(out, 'diff.log')).read().splitlines()[1:]:
                if not line.startswith('->'):
                    rep.add(f'    {line}')
            if code != 0:
                rep.problem('map_diff failed (diff.log)')
            else:
                rep.add('')
                rep.add('![map diff](map_diff.png)')
        else:
            rep.add(f'- old map {a.old_map} not found: skipped')
        rep.add()

    # ---- sim
    if 'sim' in steps:
        rep.add('## Simulator check (race model, cap 8)')
        ck = a.ckpt
        if ck is None and os.path.exists(base_yaml):
            m = re.search(r'^\s*rma_ckpt:\s*(\S+)', open(base_yaml).read(), re.M)
            ck = os.path.join(REPO, 'src/f1tenth', m.group(1)) if m else None
        tool = os.path.join(REPO, 'tools/race_day_sim.py')
        tcwd = os.path.join(a.train_repo, 'src/f1tenth')
        if not ck or not os.path.exists(ck) or not os.path.isdir(tcwd) or not os.path.exists(a.train_py):
            rep.problem(f'sim check skipped: checkpoint {ck}, train repo {tcwd}, python {a.train_py} (one is missing)')
        elif not all(os.path.exists(p) for p in lines.values()):
            rep.problem('sim check skipped: race lines missing')
        else:
            rep.add(f'- model `{rel(ck) if ck.startswith(REPO) else ck}`, {a.sim_n} runs per '
                    f'course, 2 laps from the start line, cap 8, {a.sim_device}')
            courses = [('new', d, lines[d]) for d in ('', '_rev')]
            old = {d: os.path.join(ls['trainset'], 'maps_real', f'{a.old_name}{d}.npz') for d in ('', '_rev')}
            courses += [('old (training set)', d, old[d]) for d in ('', '_rev') if os.path.exists(old[d])]
            rep.add('| sim | course | forward: completion, standing lap, flying lap | reverse: completion, standing lap, '
                    'flying lap |')
            rep.add('|---|---|---|---|')
            res = {}
            for sname, ov in SIM_OVERRIDES:
                for cname in dict.fromkeys(c[0] for c in courses):
                    # one call per course group with the same seed: run k on the new and on the old course gets the
                    # same noise (12/09: identical lines in one batch gave 88 vs 100 % from the noise alone)
                    group = [c for c in courses if c[0] == cname]
                    log = os.path.join(out, f'sim_{"car" if "matched" in sname else "nominal"}_{cname.split()[0]}.log')
                    code, dt = run([a.train_py, '-u', tool, '--override', ov, '--ckpt', ck, '--n', str(a.sim_n),
                                    '--device', a.sim_device, '--seed', '11', '--tracks'] + [c[2] for c in group],
                                   log, cwd=tcwd)
                    got = {}
                    for line in open(log):
                        if line.startswith('RESULT '):
                            f = line.split()
                            got[os.path.abspath(f[1])] = (float(f[2]), float(f[5]), float(f[6]), float(f[7]), float(f[8]))
                    cells = []
                    for d in ('', '_rev'):
                        p = next((c[2] for c in group if c[1] == d), None)
                        v = got.get(os.path.abspath(p)) if p else None
                        res[(sname, cname, d)] = v
                        cells.append('–' if v is None else
                                     f'{v[0]:.0f} %, {v[1]:.2f} s, {v[2]:.2f} s ({v[3]:.2f}–{v[4]:.2f})')
                    rep.add(f'| {sname} | {cname} | {cells[0]} | {cells[1]} |')
                    if code != 0 or not got:
                        rep.problem(f'sim {sname} {cname}: exit {code}, no results ({log})')
            # judged against the old course with the same noise (paired), not against 100 %: the race model also
            # fails some runs on the course it was trained on
            for sname, _ in SIM_OVERRIDES:
                for d in ('', '_rev'):
                    v, o = res.get((sname, 'new', d)), res.get((sname, 'old (training set)', d))
                    if v is None:
                        continue
                    if v[0] < 75 or (o is not None and v[0] < o[0] - 15):
                        rep.problem(f'sim {sname}: {a.name}{d} completion {v[0]:.0f} % on the new line'
                                    + (f' vs {o[0]:.0f} % on the old course' if o is not None else ''))
                    if o is not None and np.isfinite(v[2]) and np.isfinite(o[2]) and v[2] > o[2] + 0.5:
                        rep.problem(f'sim {sname}: {a.name}{d} flying lap {v[2]:.2f} s vs {o[2]:.2f} s on the old course '
                                    f'(+{v[2] - o[2]:.2f}): look at the line / corridor')
            rep.add('- judged against the old course with the same noise: completion >= 75 % and at most 15 points below '
                    'it, flying lap at most 0.5 s slower')
        rep.add()

    # ---- config
    if 'config' in steps:
        rep.add('## Car config')
        if not os.path.exists(base_yaml):
            rep.problem(f'base config {base_yaml} not found')
        elif not os.path.exists(lines['']):      # (12/13) the car drives the forward line only (course: ...)
            rep.problem('car config not written: forward race line missing')
        else:
            txt = open(base_yaml).read()
            rel_course = rel(lines[''])
            rel_map = rel(mapdir)
            stamp = time.strftime('%m/%d %H:%M')
            txt, n1 = re.subn(r'^(\s*)course:\s*\S+.*$',
                              lambda m: f'{m.group(1)}course: {rel_course}   # race day {stamp}: tools/race_day.py '
                                        f'({a.lines} line settings)', txt, count=1, flags=re.M)
            txt, n2 = re.subn(r'^(\s*)map_dir:\s*\S+.*$',
                              lambda m: f'{m.group(1)}map_dir: {rel_map}   # race day {stamp}', txt, count=1, flags=re.M)
            if n1 != 1 or n2 != 1:
                rep.problem(f'course / map_dir not found in {base_yaml}')
            else:
                hdr = (f'# Race day {stamp}: written by tools/race_day.py from agent_{a.base}.yaml (only course and map_dir '
                       f'changed).\n# Old map: MODEL={a.base} tools/drive_session.sh\n')
                with open(a.config_out, 'w') as f:
                    f.write(hdr + txt)
                model = os.path.basename(a.config_out)[len('agent_'):-len('.yaml')]
                rep.add(f'- `{rel(a.config_out)}` (from `agent_{a.base}.yaml`): course `{rel_course}`, '
                        f'map_dir `{rel_map}`')
                rep.add(f'- drive: `MODEL={model} tools/drive_session.sh` (old map: `MODEL={a.base} tools/drive_session.sh`)')
        rep.add()

    rep.add('## Next')
    files = [rel(p) for p in list(lines.values()) + list(trk.values()) if os.path.exists(p)]
    rep.add('```bash')
    rep.add(f'git add {rel(mapdir)} {" ".join(files)} {rel(a.config_out)} '
            f'race_day/{a.name}')
    model = os.path.basename(a.config_out)[len('agent_'):-len('.yaml')]
    rep.add(f'git commit -m "race day: {a.name} map, {a.lines} lines, {model} config" && git push')
    rep.add(f'MODEL={model} tools/drive_session.sh        # pushes, the car pulls')
    rep.add('```')
    rep.write()
    print(f'\n-> {rep.path}' + (f'\n{len(rep.problems)} problem(s): ' + '; '.join(rep.problems) if rep.problems else '\nall OK'))
    sys.exit(1 if rep.problems else 0)


if __name__ == '__main__':
    main()
