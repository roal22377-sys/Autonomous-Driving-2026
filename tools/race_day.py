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
          (12/17) also race_map_dir = the new map (race-mode global search), every race-line station key of the base
          config (h2h_trail_*_sec, hairpin / trim / section windows, ...) and the H2H yaml's sm.ot_sectors re-projected
          from the base config's line onto the new one by position; prints a verification table. Config only (no
          sims, no line generation): --steps config [--line existing_forward_line.npz]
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


# ---------------------------------------------------------------------------------------------------------- config step
# (12/17) Race-line STATIONS in the node (agent_node.py): s = (hint % tp.n) * tp.ds with tp = utils/preview.TrackPreview of
# the course's raceline = resample_closed's chord length from raceline[0] around the closed line (Line.s below). Absolute
# windows written for the base config's line land on other corners when a remapped line starts at another point or has
# another length, so every such key present in the --base config is re-projected: endpoint s_old -> (x, y) on the old line
# -> nearest point of a new-line segment heading the same way (|angle| < 90 deg) -> s_new.
#   kind   'wins'  'a:b[:x]' windows (row separator ...) tested as a <= s <= b; the node does NOT wrap, so a window that now
#                  crosses the new start is split into a:<L> and 0:b (stateless membership tests only)
#          'win1'  the same, but one window must stay one piece (braking zone before a): crossing the start = no config
#          'chain' 'a:b[:c:d]' increasing points of one zone (blend ramps): must stay increasing (no wrap)
#          'table' 's:v,...' rows interpolated along s (first field = s): s must stay increasing (no wrap)
#          'scalar' one station
#          'hyb'   'CKPT:ALGO:s0:s1:blend' (hybrid_policy): s0, s1 moved, the rest kept (the node wraps s0 > s1)
STATION_KEYS = {                     # key: (kind, row separator, field separator), from agent_node.py declare_parameter
    'h2h_trail_curv_sec': ('wins', ',', ':'), 'h2h_trail_pp_sec': ('wins', ',', ':'), 'section_cap': ('wins', ',', ':'), 'lost_hold_win': ('wins', ',', ':'),
    'section_floor': ('wins', ';', ':'), 'push_sectors': ('wins', ';', ':'), 'passage_ctrl': ('win1', ';', ':'),
    'section_vfloor': ('wins', ',', ':'), 'section_rise': ('wins', ',', ':'),     # (12/17 P40 run 60) 's0:s1:v,...'
    's2_trim_win': ('chain', None, ':'), 'loop_trim': ('chain', None, ':'), 'steer_lead_win': ('chain', None, ':'),
    'hp_v_blend': ('chain', None, ':'), 'hp_z_win': ('chain', None, ':'), 'hsc_win': ('chain', None, ':'),
    'slip_shape_win': ('chain', None, ':'),
    'hp_h_table': ('table', ',', ':'), 'hp_h_vref': ('table', ',', ':'), 'hp_v_table': ('table', ',', ':'),
    's2_trim_floor': ('table', ',', ':'), 'passage_vtab': ('table', ';', ':'), 'hsc_tab': ('table', ';', ','),
    's2_trim_latch_s': ('scalar', None, None), 'ab_gate': ('scalar', None, None), 'hp_v_release': ('scalar', None, None),
    'hybrid_policy': ('hyb', None, ':'),     # (12/17) 'CKPT:ALGO:S0:S1:BLEND' (the node wraps S0 > S1)
}
# station keys with a NON-EMPTY node default: switched on in the base config without the key, the default stations (some
# other line's corners) would apply -> no config (write them into the base config first)
STATION_DEFAULTS = (('h2h_trail_curv_alat', ('h2h_trail_curv_sec',)), ('s2_trim', ('s2_trim_win',)),
                    ('s2_trim_latch', ('s2_trim_latch_s',)), ('steer_lead', ('steer_lead_win',)),
                    ('hp_h', ('hp_h_table', 'hp_h_vref')), ('hp_v', ('hp_v_table', 'hp_v_blend', 'hp_v_release')),
                    ('hp_z', ('hp_z_win',)), ('hsc', ('hsc_win',)), ('ab_pattern', ('ab_gate',)),
                    ('slip_shape', ('slip_shape_win',)))
# keys tied to the OLD line / map beyond plain stations: moved where possible, always a PROBLEM (rebuild them)
LINE_KEYS = {'passage_line': 'a race line npz of the old map (the controller tracks it)',
             'passage_track': 'tracker tables of the old map (passage_track_win / _slow are in their own line coordinate)',
             'hsc_tab': 'its offsets d / headings e are measured against the old course line (only its s column moved)'}
H2H_STATION_KEYS = (('sm', 'ot_sectors'),    # utils/h2h/state_machine.py: [[a, b], ...], a > b = wraps through the start
                    ('detect', 'far_win'))   # (12/17 h2h-verify) utils/h2h/detect.py: the same form (laser stations with far_view)
SNAP = 0.005                         # [m] stations this close to the lap end are the start (0)
WIN_TOL = (0.10, 0.10)               # window / gap length change above max(10 %, 0.10 m) -> PROBLEM
LINE_TOL = 0.5                       # [m] endpoint farther from the new line -> PROBLEM; median of the whole line -> no config


def yload(txt):
    try:
        import yaml
        return yaml.safe_load(txt)
    except ImportError:
        from ruamel.yaml import YAML
        return YAML(typ='safe').load(txt)


def in_repo(p):
    return os.path.abspath(p).startswith(REPO + os.sep)


def repo_path(p):
    '''a config path as the node resolves it (run from the repo root, drive_session.sh)'''
    return p if os.path.isabs(p) else os.path.join(REPO, p)


def fmt_s(v):
    '''station for a config string: 2 decimals without trailing zeros (19.0 -> 19)'''
    t = f'{float(v):.2f}'.rstrip('0').rstrip('.')
    return '0' if t in ('-0', '') else t


def map_info(d):
    '''map dir -> (origin x, y, resolution, (W, H) of the image) from map.yaml + the pgm header; None if missing'''
    f = os.path.join(d, 'map.yaml')
    if not os.path.exists(f):
        return None
    y = yload(open(f).read()) or {}
    org = [float(q) for q in y.get('origin', [np.nan, np.nan])][:2]
    wh = None
    img = os.path.join(d, str(y.get('image', 'map.pgm')))
    try:
        with open(img, 'rb') as g:
            tok = []
            for line in g.read(512).split(b'\n'):
                tok += line.split(b'#')[0].split()
                if len(tok) >= 3:
                    break
            wh = (int(tok[1]), int(tok[2]))
    except (OSError, ValueError, IndexError):
        pass
    return org[0], org[1], float(y.get('resolution', np.nan)), wh


class Line:
    '''closed race line of a course npz with the node's stations (see STATION_KEYS)'''

    def __init__(self, path):
        z = np.load(path, allow_pickle=True)
        self.path = path
        P = np.asarray(z['raceline'], float)[:, :2]
        d = np.roll(P, -1, 0) - P
        self.P, self.d, self.ln = P, d, np.hypot(d[:, 0], d[:, 1])
        self.u = d / np.maximum(self.ln, 1e-12)[:, None]
        self.s = np.r_[0.0, np.cumsum(self.ln)]
        self.L = float(self.s[-1])
        x, y = P[:, 0], P[:, 1]
        self.area = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))      # > 0: counter-clockwise
        self.grid = (np.asarray(z['origin'], float)[:2], float(z['resolution']), tuple(np.asarray(z['occupancy']).shape[::-1])) \
            if all(k in z.files for k in ('origin', 'resolution', 'occupancy')) else None
        self.centerline = np.asarray(z['centerline'], float) if 'centerline' in z.files else None

    def at(self, s):
        '''(x, y), unit tangent at station s (taken mod L)'''
        s = float(s) % self.L
        i = int(np.clip(np.searchsorted(self.s, s, 'right') - 1, 0, len(self.P) - 1))
        return self.P[i] + (s - self.s[i]) / max(self.ln[i], 1e-12) * self.d[i], self.u[i]

    def project(self, xy, tan=None):
        '''-> (s in [0, L), distance [m], unit tangent there): nearest point on a segment heading the same way as tan
        (|angle| < 90 deg: never the neighbouring corridor of a hairpin, driven the other way); tan None: any segment'''
        w = np.asarray(xy, float)[None] - self.P
        t = np.clip(np.einsum('ij,ij->i', w, self.d) / np.maximum(self.ln ** 2, 1e-24), 0.0, 1.0)
        dist = np.hypot(*(w - t[:, None] * self.d).T)
        if tan is not None:
            same = self.u @ np.asarray(tan, float) > 0.0
            if same.any():
                dist = np.where(same, dist, np.inf)
        j = int(np.argmin(dist))
        s = float(self.s[j] + t[j] * self.ln[j])
        return (0.0 if s > self.L - SNAP else s), float(dist[j]), self.u[j]


class StationMap:
    '''old-line station -> new-line station by position; every call is one row of the verification table'''

    def __init__(self, old, new):
        self.old, self.new, self.rows = old, new, []

    def __call__(self, key, s):
        xy, tan = self.old.at(s)
        s2, dist, _ = self.new.project(xy, tan)
        self.rows.append((key, float(s), float(xy[0]), float(xy[1]), s2, dist))
        return s2


def move_key(key, val, f, Lo, Ln):
    '''one station key of the base config -> (new value, problems, fatal problems). f: StationMap'''
    kind, rsep, fsep = STATION_KEYS[key]
    probs, fatal = [], []

    def check(what, lo, ln):
        if abs(ln - lo) > max(WIN_TOL[0] * lo, WIN_TOL[1]):
            probs.append(f'{key}: {what} {lo:.2f} m on the old line -> {ln:.2f} m on the new one (> 10 %): check the new '
                         f'line there')

    if kind == 'scalar':
        return round(f(key, float(val)), 2), probs, fatal
    if kind == 'hyb':
        txt = str(val).strip()
        if not txt:
            return val, probs, fatal
        ck, al, s0, s1, bl = txt.rsplit(fsep, 4)
        s0, s1 = float(s0), float(s1)
        n0, n1 = f(key, s0 % Lo), f(key, s1 % Lo)
        check(f'window {fmt_s(s0)} -> {fmt_s(s1)}', (s1 - s0) % Lo, (n1 - n0) % Ln)
        return fsep.join([ck, al, fmt_s(n0), fmt_s(n1), bl]), probs, fatal
    txt = str(val).strip()
    if not txt:
        return val, probs, fatal
    if kind in ('chain', 'table'):
        rows = [txt] if rsep is None else [r.strip() for r in txt.split(rsep) if r.strip()]
        if kind == 'chain':
            pts, rest = [float(q) for q in rows[0].split(fsep)], None
        else:                                # (the node sorts hp_* tables by s; the others must be increasing already)
            rows = sorted(rows, key=lambda r: float(r.split(fsep)[0]))
            pts, rest = [float(r.split(fsep)[0]) for r in rows], [r.split(fsep)[1:] for r in rows]
        new = [f(key, pts[0])]
        for k in range(1, len(pts)):          # unwrapped: each gap keeps its direction (gap 0 stays 0)
            gap = 0.0 if abs(pts[k] - pts[k - 1]) < SNAP else (f(key, pts[k]) - f(key, pts[k - 1])) % Ln
            check(f'gap s {fmt_s(pts[k - 1])} -> {fmt_s(pts[k])}', abs(pts[k] - pts[k - 1]), gap)
            new.append(new[-1] + gap)
        if new[-1] - Ln > max(pts[-1] - Lo, 0.0) + SNAP:     # (past the lap end by no more than the base config was: ok)
            fatal.append(f'{key} = {txt}: s {fmt_s(new[0])} -> {fmt_s(new[-1])} crosses the new start / finish (L {Ln:.2f}): '
                         f'the node needs increasing s without a wrap')
        if kind == 'chain':
            return fsep.join(fmt_s(v) for v in new), probs, fatal
        return rsep.join(fsep.join([fmt_s(v)] + r) for v, r in zip(new, rest)), probs, fatal
    # windows
    out, cont = [], []
    for it in [r.strip() for r in txt.split(rsep) if r.strip()]:
        q = it.split(fsep)
        a, b, rest = float(q[0]), float(q[1]), q[2:]
        ae, be = max(a, 0.0), min(b, Lo)     # what the node can match on the old line (s in [0, L))
        if be <= ae:
            probs.append(f'{key}: window {it} never matches on the old line (L {Lo:.2f}): kept as it is')
            out.append(it)
            continue
        if ae <= SNAP and be >= Lo - SNAP:   # the whole lap
            out.append(fsep.join([fmt_s(a), fmt_s(max(b, np.ceil(Ln * 100) / 100))] + rest))
            continue
        a2, e2 = f(key, ae), f(key, be)
        ln = (e2 - a2) % Ln
        check(f'window {it}', be - ae, ln)
        b2, keep = a2 + ln, False
        if b > Lo and abs(b2 - Ln) <= SNAP:  # still ends at the lap end: keep the base config's overshoot (same meaning)
            b2, keep = Ln + (b - Lo), True
        if a < 0 and a2 <= SNAP:
            a2 = a
        if b2 <= Ln + SNAP or keep:
            out.append(fsep.join([fmt_s(a2), fmt_s(b2)] + rest))
        elif kind == 'win1':
            fatal.append(f'{key}: window {it} -> s {fmt_s(a2)} .. {fmt_s(b2 - Ln)} crosses the new start / finish (L {Ln:.2f}) '
                         f'and cannot be split (braking zone before its start)')
            out.append(fsep.join([fmt_s(a2), fmt_s(b2)] + rest))
        else:                                # split at the lap end (the node tests a <= s <= b, s < L)
            out.append(fsep.join([fmt_s(a2), fmt_s(np.ceil(Ln * 100) / 100)] + rest))
            cont.append((b2 - Ln, rest))
    for c, rest in cont:                     # 0:c unless a window from 0 already covers it
        if not any(float(o.split(fsep)[0]) <= SNAP and float(o.split(fsep)[1]) >= c - SNAP for o in out):
            out.append(fsep.join(['0', fmt_s(c)] + rest))
    return rsep.join(out), probs, fatal


def move_sectors(secs, f, Lo, Ln, key='sm.ot_sectors'):
    '''H2H [[a, b], ...] (a > b wraps through the start) -> new list, problems'''
    out, probs = [], []
    for a, b in secs:
        a, b = float(a), float(b)
        lo = min(b, Lo) - a if a <= b else (b - a) % Lo
        a2, e2 = f(key, a), f(key, min(b, Lo))
        ln = (e2 - a2) % Ln
        if abs(ln - lo) > max(WIN_TOL[0] * lo, WIN_TOL[1]):
            probs.append(f'{key}: sector [{a}, {b}] {lo:.2f} m -> {ln:.2f} m on the new line (> 10 %)')
        b2, keep = a2 + ln, False
        if b > Lo and abs(b2 - Ln) <= SNAP:
            b2, keep = Ln + (b - Lo), True
        out.append([round(a2, 2), round(b2 if b2 <= Ln + SNAP or keep else b2 - Ln, 2)])   # crossed the start: a > b (wraps)
    return out, probs


def set_key(txt, key, value, note, keep_comment=False):
    '''replace the one `key: value` line of a config text (indent kept); -> (text, ok)'''
    pat = re.compile(rf'^([ \t]*){re.escape(key)}:[ \t]*([^\n#]*?)[ \t]*(#[^\n]*)?$', re.M)
    m = list(pat.finditer(txt))
    if len(m) != 1:
        return txt, False
    old_c = (m[0].group(3) or '')[1:].strip()
    line = f'{m[0].group(1)}{key}: {value}   # {note}' + (f' | {old_c}' if keep_comment and old_c else '')
    return txt[:m[0].start()] + line + txt[m[0].end():], True


def config_step(rep, base_yaml, line_path, mapdir, config_out, base_name='', lines_tag='', stamp=None):
    '''(12/17) the race config for the new map + line (see STATION_KEYS); -> dict(written, h2h_out, values, rows, fatal)'''
    stamp = stamp or time.strftime('%m/%d %H:%M')
    txt = open(base_yaml).read()
    P = (yload(txt) or {}).get('agent_node', {}).get('ros__parameters', {})
    fatal, notes = [], []
    new = Line(line_path)
    course_rel, map_rel = rel(line_path), rel(mapdir)
    old_course = str(P.get('course') or '')
    old = Line(repo_path(old_course)) if old_course and os.path.exists(repo_path(old_course)) else None
    present = [k for k in STATION_KEYS if k in P and str(P[k]).strip() != '']
    if old is None and present:
        fatal.append(f'old line {old_course!r} (base course) not found: cannot re-project {", ".join(present)}')
    f = StationMap(old, new) if old is not None else None

    # ---- the two lines: same direction, same frame
    match = None
    if old is not None:
        prj = [new.project(p) for p in old.P + 0.5 * old.d]    # every old segment's middle -> nearest point, any direction
        dist = np.array([q[1] for q in prj])
        dot = np.array([float(u @ q[2]) for u, q in zip(old.u, prj)])
        match = dict(dot=float(dot.mean()), dot_min=float(dot.min()), med=float(np.median(dist)), max=float(dist.max()))
        if match['dot'] <= 0.0:
            fatal.append(f'the new line runs the other way (mean tangent dot {match["dot"]:.2f}): wrong direction file?')
        if match['med'] > LINE_TOL:
            fatal.append(f'the old line is {match["med"]:.2f} m (median) from the new one: another map frame or another '
                         f'course; the stations cannot be moved by position')

    # ---- station keys
    values, probs = {}, []
    for k in present:
        if f is None:
            break
        try:
            v, p_, fa = move_key(k, P[k], f, old.L, new.L)
        except (ValueError, IndexError) as e:
            v, p_, fa = P[k], [], [f'{k} = {P[k]!r}: not parsed ({e})']
        values[k], probs, fatal = v, probs + p_, fatal + fa
    for on, keys in STATION_DEFAULTS:
        if P.get(on) and str(P.get(on)).strip().lower() not in ('0', '0.0', 'false', ''):
            miss = [k for k in keys if k not in P]
            if miss:
                fatal.append(f'{on} is on but {", ".join(miss)} not in the base config: the node default stations (another '
                             f'line) would apply -> write them into agent_{base_name}.yaml first')
    for k, why in LINE_KEYS.items():
        if str(P.get(k) or '').strip():
            probs.append(f'{k} is set: {why} -> rebuild it for the new map / line')

    # ---- H2H yaml
    h2h_in = str(P.get('h2h_cfg') or '')
    h2h_rel, h2h_out, h2h_txt, h2h_vals = h2h_in, None, None, {}
    if h2h_in:
        hp = repo_path(h2h_in)
        if not os.path.exists(hp):
            fatal.append(f'h2h_cfg {h2h_in} not found (the node does not start without it)')
        else:
            htxt = open(hp).read()
            H = yload(htxt) or {}
            for blk, k in H2H_STATION_KEYS:
                secs = (H.get(blk) or {}).get(k)
                if not secs:
                    continue
                if f is None:
                    fatal.append(f'{blk}.{k} = {secs} in {h2h_in}: old line missing, cannot re-project')
                    continue
                v, p_ = move_sectors(secs, f, old.L, new.L, f'{blk}.{k}')
                probs += p_
                h2h_vals[f'{blk}.{k}'] = (secs, v)
                htxt, ok = set_key(htxt, k, '[' + ', '.join(f'[{fmt_s(a)}, {fmt_s(b)}]' for a, b in v) + ']',
                                   f'race day {stamp}: re-projected from {secs} ({os.path.basename(old.path)} s)')
                if not ok:
                    fatal.append(f'{blk}.{k} in {h2h_in}: not one flow-style line, cannot rewrite it')
            if h2h_vals:
                stem = os.path.splitext(os.path.basename(config_out))[0]
                h2h_out = os.path.join(os.path.dirname(os.path.abspath(config_out)),
                                       'h2h_' + (stem[len('agent_'):] if stem.startswith('agent_') else stem) + '.yaml')
                h2h_txt = (f'# Race day {stamp}: tools/race_day.py copy of {h2h_in} with race-line stations re-projected onto '
                           f'{course_rel}\n') + htxt
                h2h_rel = rel(h2h_out)

    # ---- config text
    out = txt
    note = f'race day {stamp}: tools/race_day.py'
    out, n1 = set_key(out, 'course', course_rel, f'{note} ({lines_tag} line settings)')
    out, n2 = set_key(out, 'map_dir', map_rel, note)
    if not (n1 and n2):
        fatal.append(f'course / map_dir not found once in {base_yaml}')
    # race_map_dir = the new map, written explicitly. '' would make initRace hand the PF's own ParticleLocalizer
    # (carpv.loc, used by the localization thread at the same time) to the race-mode GlobalSearch thread: a code path no
    # race config has run. The explicit dir is the 12/16 tested path (its own ParticleLocalizer on the dir, 0 wrong poses
    # in ~45 restarts) and keeps the PF and the recovery on the SAME new map (a stale dir would still exist on the car).
    race_on = bool(P.get('race_mode')) or 'race_map_dir' in P
    if 'race_map_dir' in P:
        out, n3 = set_key(out, 'race_map_dir', map_rel, f'{note}: the race-mode global search on the same map as map_dir')
        if not n3:
            fatal.append(f'race_map_dir not found once in {base_yaml}')
    elif race_on and n2:
        m = re.search(r'^([ \t]*)map_dir:[^\n]*$', out, re.M)
        out = out[:m.end()] + f'\n{m.group(1)}race_map_dir: {map_rel}   # {note}: the race-mode global search on the same map' \
            + out[m.end():]
    for k, v in values.items():
        sv = f"'{v}'" if isinstance(P[k], str) else v
        out, ok = set_key(out, k, sv, f'{note}: re-projected from {P[k]!r} ({os.path.basename(old.path)} s)',
                          keep_comment=True)
        if not ok:
            fatal.append(f'{k} not found once in {base_yaml}')
    if h2h_out:
        out, ok = set_key(out, 'h2h_cfg', f"'{h2h_rel}'", f'{note}: copy of {h2h_in} with re-projected stations')
        if not ok:
            fatal.append(f'h2h_cfg not found once in {base_yaml}')
    moved = ['course', 'map_dir'] + (['race_map_dir'] if race_on else []) + list(values) + (['h2h_cfg'] if h2h_out else [])
    hdr = (f'# Race day {stamp}: written by tools/race_day.py from agent_{base_name}.yaml (changed: {", ".join(moved)}).\n'
           f'# Old map: MODEL={base_name} tools/drive_session.sh\n')
    out = hdr + out

    # ---- verification table: the paths as the GENERATED text says (parsed back), not as meant
    O = (yload(out) or {}).get('agent_node', {}).get('ros__parameters', {})
    oc = str(O.get('course') or '')
    R = {'map_dir': str(O.get('map_dir') or '(not set)'), 'race_map_dir': str(O.get('race_map_dir') or '(not set)'),
         'course': oc or '(not set)', 'course _rev': oc[:-4] + '_rev.npz' if oc else '(not set)',
         'h2h_cfg': str(O.get('h2h_cfg') or '(not set)')}
    rep.add('### Verification')
    rep.add('| key | value (as the node on the car resolves it, from the repo root) | exists | in repo | base config |')
    rep.add('|---|---|---|---|---|')
    base_v = {'map_dir': P.get('map_dir'), 'race_map_dir': P.get('race_map_dir'), 'course': old_course,
              'course _rev': old_course[:-4] + '_rev.npz' if old_course else '', 'h2h_cfg': h2h_in}
    for k, v in R.items():
        ex = os.path.exists(repo_path(v)) or (k == 'h2h_cfg' and h2h_out is not None)
        if v.startswith('('):
            rep.add(f'| {k} | {v} | – | – | `{base_v[k]}` |')
            continue
        rep.add(f'| {k} | `{v}` | {"yes" if ex else "NO"} | {"yes" if in_repo(repo_path(v)) else "NO"} | `{base_v[k]}` |')
        if not ex and k != 'course _rev':
            fatal.append(f'{k} {v} does not exist')
        elif not ex:
            notes.append(f'{v} missing: CarPreview has no reverse line (only matters if the car is put down backwards)')
        if ex and not in_repo(repo_path(v)):
            probs.append(f'{k} {v} is outside the repo: the car will not have it')
    rep.add('')
    rep.add('| grid | origin x, y | resolution | size (W x H) |')
    rep.add('|---|---|---|---|')
    grids = {}
    for name, v in (('map_dir', R['map_dir']), ('race_map_dir', R['race_map_dir']),
                    ('map_dir (base)', str(P.get('map_dir') or '(not set)')),
                    ('race_map_dir (base)', str(P.get('race_map_dir') or '(not set)'))):
        if v.startswith('('):
            continue
        mi = map_info(repo_path(v))
        grids[name] = mi
        rep.add(f'| {name} `{v}` map.yaml | ' + ('missing |  |  |' if mi is None else
                f'{mi[0]:.4f}, {mi[1]:.4f} | {mi[2]:.3f} | {mi[3][0] if mi[3] else "?"} x {mi[3][1] if mi[3] else "?"} |'))
    for name, ln_ in (('course npz walls (H2H detection, recovery corridor)', new), ('course (base) npz walls', old)):
        if ln_ is not None and ln_.grid is not None:
            g = ln_.grid
            rep.add(f'| {name} | {g[0][0]:.4f}, {g[0][1]:.4f} | {g[1]:.3f} | {g[2][0]} x {g[2][1]} |')
    rep.add('')
    if R['race_map_dir'].startswith('('):
        rep.add('- map_dir == race_map_dir: n/a (race_mode off, no race_map_dir)')
    else:
        same = os.path.realpath(repo_path(R['map_dir'])) == os.path.realpath(repo_path(R['race_map_dir']))
        rep.add(f'- map_dir == race_map_dir: {"yes" if same else "NO"}')
        if not same:
            fatal.append(f'map_dir {R["map_dir"]} != race_map_dir {R["race_map_dir"]} in the generated text')
    mi = grids.get('map_dir')
    if mi is not None and new.grid is not None:
        g = new.grid
        ok = np.allclose([mi[0], mi[1]], g[0], atol=1e-3) and abs(mi[2] - g[1]) < 1e-9 and (mi[3] is None or mi[3] == g[2])
        rep.add(f'- course npz grid == map_dir grid (same frame for the PF and the H2H walls): {"yes" if ok else "NO"}')
        if not ok:
            probs.append(f'the course {course_rel} walls are not on the map_dir {map_rel} grid (origin / resolution / size '
                         f'differ): course made from another map?')
    rep.add('')
    rep.add('| line | points | length | signed area | direction |')
    rep.add('|---|---|---|---|---|')
    for name, ln_ in (('old (base course)', old), ('new', new)):
        if ln_ is not None:
            rep.add(f'| {name} `{rel(ln_.path)}` | {len(ln_.P)} | {ln_.L:.2f} m | {ln_.area:+.1f} m^2 | '
                    f'{"CCW" if ln_.area > 0 else "CW"} |')
    if old is not None:
        rep.add('')
        rep.add(f'- new length vs old: {new.L - old.L:+.2f} m ({100 * (new.L / old.L - 1):+.1f} %); direction '
                f'{"same" if (old.area > 0) == (new.area > 0) else "DIFFERENT"}')
        rep.add(f'- matched points (every old-line segment middle -> nearest new-line point): mean tangent dot '
                f'{match["dot"]:.3f} '
                f'(min {match["dot_min"]:.3f}, must be > 0), distance median {match["med"]:.3f} m, max {match["max"]:.3f} m')
        if (old.area > 0) != (new.area > 0):
            fatal.append('old and new line go round in different directions (signed area)')
    rep.add('')
    if f is not None and f.rows:
        rep.add('| key | s_old [m] | x, y on the old line | s_new [m] | distance to the new line |')
        rep.add('|---|---|---|---|---|')
        seen = set()
        for key, s0, x, y, s1, d in f.rows:
            if (key, round(s0, 3)) in seen:
                continue
            seen.add((key, round(s0, 3)))
            rep.add(f'| {key} | {s0:.2f} | {x:.3f}, {y:.3f} | {s1:.2f} | {d:.3f} m' + (' **far**' if d > LINE_TOL else '') + ' |')
            if d > LINE_TOL:
                probs.append(f'{key}: s {s0:.2f} at ({x:.2f}, {y:.2f}) is {d:.2f} m from the new line (> {LINE_TOL} m): the '
                             f'line moved there, check the window by hand')
        rep.add('')
        rep.add(f'- a window end past the old lap end (L {old.L:.2f}) is projected from L (= the start); if it still ends at '
                f'the new lap end its overshoot is kept (e.g. 24:48 = from 24 to the end of the lap)')
        rep.add('')
    rep.add('| key | base config (old line) | written (new line) |')
    rep.add('|---|---|---|')
    for k in present:
        rep.add(f'| {k} | `{P[k]}` | `{values.get(k, P[k])}` |')
    for k, (a_, b_) in h2h_vals.items():
        rep.add(f'| {k} (h2h_cfg) | `{a_}` | `{b_}` |')
    hk = ', '.join(f'{b}.{k} = {(yload(open(repo_path(h2h_in)).read()) or {}).get(b, {}).get(k)!r}'
                   for b, k in H2H_STATION_KEYS) if h2h_in and os.path.exists(repo_path(h2h_in)) else ''
    if h2h_in and not h2h_vals:
        rep.add(f'| h2h_cfg stations | {hk} (nothing to move: `{h2h_in}` kept) | |')
    if not present and not h2h_vals:
        rep.add('| (no station keys in the base config) | | |')
    absent = [k for k in STATION_KEYS if k not in P]
    rep.add('')
    rep.add(f'- station keys not in the base config (node defaults, rules off unless STATION_DEFAULTS): {", ".join(absent)}')
    for n_ in notes:
        rep.add(f'- note: {n_}')
    for p_ in probs:
        rep.problem(p_)

    # ---- write + read back
    written = False
    if fatal:
        for p_ in fatal:
            rep.problem(f'car config not written: {p_}')
    else:
        if h2h_out:
            with open(h2h_out, 'w') as g:
                g.write(h2h_txt)
        with open(config_out, 'w') as g:
            g.write(out)
        written = True
        Q = (yload(open(config_out).read()) or {}).get('agent_node', {}).get('ros__parameters', {})
        want = dict(course=course_rel, map_dir=map_rel, **({'race_map_dir': map_rel} if race_on else {}),
                    **{k: v for k, v in values.items()}, **({'h2h_cfg': h2h_rel} if h2h_out else {}))
        bad = [k for k, v in want.items() if str(Q.get(k)) != str(v)]
        if set(Q) - set(P) - {'race_map_dir'} or set(P) - set(Q):
            bad.append(f'key set changed: {sorted(set(Q) ^ set(P))}')
        bad += [k for k in P if k not in want and Q.get(k) != P[k]]
        if bad:
            rep.problem(f'{rel(config_out)} read back: {bad} differ from what was meant')
        else:
            rep.add(f'- read back `{rel(config_out)}`: every key as meant, all other keys = the base config')
    return dict(written=written, h2h_out=h2h_out if written else None, values=values, rows=f.rows if f else [],
                fatal=fatal, problems=probs, old=old, new=new, h2h=h2h_vals, text=out)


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
    ap.add_argument('--line', default=None, help='(12/17) forward race line npz for the config step (default: '
                    'maps_real/NAME_l<lines>.npz of the lines step); with --steps config nothing else is generated')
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
    h2h_copy = None
    if 'config' in steps:
        rep.add('## Car config')
        fwd = os.path.abspath(a.line) if a.line else lines['']
        if not os.path.exists(base_yaml):
            rep.problem(f'base config {base_yaml} not found')
        elif not os.path.exists(fwd):            # (12/13) the car drives the forward line only (course: ...)
            rep.problem(f'car config not written: forward race line {rel(fwd)} missing')
        else:
            # (12/17) course / map_dir + race_map_dir + re-projected race-line stations (+ H2H yaml copy if it has any)
            res = config_step(rep, base_yaml, fwd, mapdir, a.config_out, a.base, a.lines)
            if res['written']:
                h2h_copy = res['h2h_out']
                model = os.path.basename(a.config_out)[len('agent_'):-len('.yaml')]
                rep.add(f'- `{rel(a.config_out)}` (from `agent_{a.base}.yaml`): course `{rel(fwd)}`, map_dir / race_map_dir '
                        f'`{rel(mapdir)}`' + (f', h2h_cfg `{rel(h2h_copy)}`' if h2h_copy else ''))
                rep.add(f'- drive: `MODEL={model} tools/drive_session.sh` (old map: `MODEL={a.base} tools/drive_session.sh`)')
        rep.add()

    rep.add('## Next')
    files = [rel(p) for p in list(lines.values()) + list(trk.values()) + ([os.path.abspath(a.line)] if a.line else [])
             + ([h2h_copy] if h2h_copy else []) if os.path.exists(p)]
    rep.add('```bash')
    rep.add(f'git add {rel(mapdir)} {" ".join(dict.fromkeys(files))} {rel(a.config_out)} '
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
