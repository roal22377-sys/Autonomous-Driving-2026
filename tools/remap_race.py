#!/usr/bin/env python3
'''
(12/17 race day) The final course was mapped again (10:00) -> every build drives on the NEW walls with the SAME race line.

    ~/venv/f1tenth/bin/python tools/remap_race.py maps/run_1217_HHMM --builds 77,78,79 [--name Final1217L]
        [--steps align,map,course,check,config,sim] [--block x0,y0,x1,y1 ...]

The new map comes out of tools/map_session.sh --finish in its OWN frame (where the mapping drive started). The race line,
every race-line station key of the configs (hairpin / trim / section windows, h2h_trail_*_sec), the H2H sectors and the
start search all live in the RACE frame (maps/run_1216_1335 = the 12/15 + 12/16 course frame). So the new map is moved
into the race frame, the race line stays, and only the walls change (as 12/16 17:50: Final1216L_l1207 = Final1215L_l1207's
line and widths with the day's walls; with the 12/15 walls the PF sat 2 m ahead on the straight -> loop crashes).

Steps (--steps, default all, in this order):
  align   new map -> race frame (tools/map_diff.align: rotation search x FFT, then ICP) against --ref. Numbers: share of the
          new walls near the course within 5 / 10 cm of the reference walls, median; clusters = walls that moved.
          PROBLEM if fewer than 70 % within 10 cm (another course, a bad map, or a wrong match)
  map     maps/<run>_r/: the new map resampled on the race-frame grid (map.pgm / map.yaml / poses.csv in the race frame)
          + the PF tables (pf_glt_*, nn_grid_*), built here so the car does not build them
  course  maps_real/<name>_l1207.npz + _rev: the base course (race line, centerline, widths = the policy's inputs) with
          the occupancy rebuilt from the new map (tools/map_to_track.build on the race-frame map + path, as --finish does):
          the H2H mapped walls (detect.CourseMap EDT) and the simulator's walls
  check   clearance of the race line and the centerline to the NEW walls vs the old ones. PROBLEM: race line < 0.20 m
          from a new wall, or a half width off by > 0.15 m -> the walls moved into the course: the line must be made
          again (docs/RACE_DAY_1217.md 2.: tools/race_day.py on the race-frame map maps/<run>_r). H2H CourseMap loads.
  config  every build (tools/today.sh M[N] -> config/agent_<M>.yaml): course, map_dir, race_map_dir -> the new files,
          in place (git diff / revert per file). Other keys that name the old map / course are listed (PROBLEM)
  sim     per build: one solo real-node run on the new course (SIM_TRACK, SIM_PHYS=car, 2 laps = standing + flying),
          one at a time (MemAvailable >= 3.5 GB): crash / contact / lap time vs the same run on the old course (--old_sim)
Writes race_day/<name>_remap/report.md. Nothing is committed: the git commands are printed at the end.
'''
import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, 'tools'), os.path.join(REPO, 'src/f1tenth')]
CFG = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config')
MAPS_REAL = 'src/f1tenth/installation/maps_real'
STEPS = ('align', 'map', 'course', 'check', 'config', 'sim')


def rot(th):
    c, s = np.cos(th), np.sin(th)
    return np.array([[c, -s], [s, c]])


def read_yaml_map(d):
    meta = {}
    for line in open(os.path.join(d, 'map.yaml')):
        if ':' in line:
            k, v = line.split(':', 1)
            meta[k.strip()] = v.strip()
    raw = open(os.path.join(d, meta.get('image', 'map.pgm')), 'rb').read()
    hdr = raw.split(b'\n', 3)
    assert hdr[0].strip() == b'P5', f'{d}: map.pgm must be binary PGM (P5) without comments'
    W, H = map(int, hdr[1].split())
    img = np.frombuffer(hdr[3][:W * H], np.uint8).reshape(H, W)[::-1].copy()     # row 0 = lowest y
    org = np.array([float(x) for x in meta['origin'].strip('[]').split(',')][:2])
    return img, float(meta['resolution']), org, meta


def write_map(d, img, res, org, meta):
    os.makedirs(d, exist_ok=True)
    H, W = img.shape
    with open(os.path.join(d, 'map.pgm'), 'wb') as f:
        f.write(b'P5\n%d %d\n255\n' % (W, H))
        f.write(np.ascontiguousarray(img[::-1]).tobytes())
    with open(os.path.join(d, 'map.yaml'), 'w') as f:
        f.write(f'image: map.pgm\nresolution: {res}\norigin: [{org[0]:.4f}, {org[1]:.4f}, 0.0]\n'
                f'negate: {meta.get("negate", 0)}\noccupied_thresh: {meta.get("occupied_thresh", 0.65)}\n'
                f'free_thresh: {meta.get("free_thresh", 0.196)}\nmode: trinary\n')


def resample(img_n, res_n, org_n, th, t, res, org_r, shape_r):
    '''new map (own frame) -> race-frame grid (lattice of the reference: res, origin org_r); the grid grows to hold the
    new map's walls (+ 1 m). Free / unknown by nearest-neighbour sampling, walls also splatted forward (cell centres) so a
    rotated one-cell wall stays closed'''
    occ_ij = np.argwhere(img_n < 50)
    pts = (occ_ij[:, ::-1] + 0.5) * res_n + org_n
    pr = pts @ rot(th).T + t                                               # race frame
    Hn, Wn = img_n.shape
    cr = np.r_[pr.min(0) - 1.0, pr.max(0) + 1.0].reshape(2, 2)            # the new walls + 1 m (not the empty image)
    lo = np.minimum(org_r, org_r + np.floor((cr.min(0) - org_r) / res) * res)
    hi_r = org_r + np.array(shape_r[::-1]) * res
    hi = np.maximum(hi_r, org_r + np.ceil((cr.max(0) - org_r) / res) * res)
    W, H = [int(round(v)) for v in (hi - lo) / res]
    yy, xx = np.mgrid[0:H, 0:W]
    cells = np.column_stack([lo[0] + (xx.ravel() + 0.5) * res, lo[1] + (yy.ravel() + 0.5) * res])
    src = (cells - t) @ rot(th)                                            # race frame -> new frame
    ij = np.floor((src - org_n) / res_n).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 0] < Wn) & (ij[:, 1] >= 0) & (ij[:, 1] < Hn)
    out = np.full(H * W, 205, np.uint8)
    out[ok] = img_n[ij[ok, 1], ij[ok, 0]]
    out = out.reshape(H, W)
    k = np.floor((pr - lo) / res).astype(int)
    k = k[(k[:, 0] >= 0) & (k[:, 0] < W) & (k[:, 1] >= 0) & (k[:, 1] < H)]
    out[k[:, 1], k[:, 0]] = 0
    return out, lo


def edt_of(npz):
    from scipy import ndimage
    z = np.load(npz)
    free = np.asarray(z['occupancy']) > 128
    res = float(z['resolution'])
    return ndimage.distance_transform_edt(free) * res, res, np.asarray(z['origin'], float)[:2]


def at(edt, res, org, xy):
    H, W = edt.shape
    ij = np.floor((np.asarray(xy, float)[:, :2] - org) / res).astype(int)
    ok = (ij[:, 0] >= 0) & (ij[:, 0] < W) & (ij[:, 1] >= 0) & (ij[:, 1] < H)
    d = np.zeros(len(ij))
    d[ok] = edt[ij[ok, 1], ij[ok, 0]]
    return d


def today_configs(builds):
    txt = open(os.path.join(REPO, 'tools/today.sh')).read()
    out = {}
    for b in builds:
        m = re.findall(rf'^\s*M\[{b}\]=(\S+)', txt, re.M)
        if not m:
            raise SystemExit(f'[error] build {b}: no M[{b}] in tools/today.sh')
        out[b] = os.path.join(CFG, f'agent_preview_{m[-1]}.yaml' if not m[-1].startswith('preview') else f'agent_{m[-1]}.yaml')
        if not os.path.exists(out[b]):
            out[b] = os.path.join(CFG, f'agent_{m[-1]}.yaml')
        if not os.path.exists(out[b]):
            raise SystemExit(f'[error] build {b}: config for M[{b}]={m[-1]} not found')
    return out


def set_line(txt, key, value, note):
    pat = re.compile(rf'^(    {key}:)[^\n]*$', re.M)
    n = len(pat.findall(txt))
    if n != 1:
        return txt, n
    return pat.sub(lambda m: f'{m.group(1)} {value}   # {note}', txt), 1


def mem_ok():
    for line in open('/proc/meminfo'):
        if line.startswith('MemAvailable'):
            return int(line.split()[1]) >= 3_500_000
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('new_map', help='maps/run_MMDD_HHMM (map_session.sh --finish output, own frame, with poses.csv)')
    ap.add_argument('--name', default='Final1217L', help='new course name (letters / digits)')
    ap.add_argument('--ref', default='maps/run_1216_1335', help='race-frame map (the frame of the race line)')
    ap.add_argument('--base_course', default=f'{MAPS_REAL}/Final1216L_l1207.npz', help='race line / widths kept from here')
    ap.add_argument('--builds', default='77,78,79', help='today.sh build numbers to point at the new map')
    ap.add_argument('--steps', default=','.join(STEPS))
    ap.add_argument('--block', action='append', default=[], metavar='x0,y0,x1,y1',
                    help='[m, RACE frame] not part of the course (map_to_track --block)')
    ap.add_argument('--max_half', type=float, default=2.5)
    ap.add_argument('--close_gaps', type=float, default=0.3)
    ap.add_argument('--min_match', type=float, default=0.70, help='align: new walls within 10 cm of the ref, at least')
    ap.add_argument('--sim_laps', type=int, default=2)
    ap.add_argument('--old_sim', action='store_true', help='sim: also each build on the old course (comparison)')
    ap.add_argument('--simlock', default='/home/daehyeok/claude_scratch_1217/simlock.sh', help='sim queue wrapper (max sims on the PC); missing = one at a time')
    ap.add_argument('--sim_py', default=os.path.expanduser('~/venv/f1tenth-gpu/bin/python'))
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    os.chdir(REPO)
    steps = [s for s in a.steps.split(',') if s]
    run = os.path.basename(os.path.normpath(a.new_map))
    rmap = f'maps/{run}_r'
    stem = os.path.basename(a.base_course)[:-4]                   # Final1216L_l1207
    tag = stem.split('_', 1)[1] if '_' in stem else 'l1207'
    course = f'{MAPS_REAL}/{a.name}_{tag}.npz'
    course_rev = course[:-4] + '_rev.npz'
    out = a.out or os.path.join(REPO, 'race_day', f'{a.name}_remap')
    os.makedirs(out, exist_ok=True)
    rep, probs = [f'# Re-map {a.name}: {a.new_map} -> race frame of {a.ref} ({time.strftime("%m/%d %H:%M")})', ''], []

    def say(s=''):
        print(s, flush=True)
        rep.append(s)

    def problem(s):
        probs.append(s)
        say(f'- **PROBLEM** {s}')

    tf_path = os.path.join(out, 'align.json')
    # ---- align
    if 'align' in steps:
        say('## Align (new map -> race frame)')
        from scipy.spatial import cKDTree
        from map_diff import align, clusters
        from utils.localizer import read_map
        ref, _, _ = read_map(a.ref)
        new, _, _ = read_map(a.new_map)
        th, t = align(ref, new)
        new_r = new @ rot(th).T + t
        cl = np.asarray(np.load(a.base_course)['centerline'], float)[:, :2]
        tc = cKDTree(cl)
        kn, ko = tc.query(new_r)[0] <= 1.5, tc.query(ref)[0] <= 1.5
        d_new = cKDTree(ref).query(new_r[kn])[0]
        d_old = cKDTree(new_r).query(ref[ko])[0]
        st = dict(yaw_deg=float(np.degrees(th)), tx=float(t[0]), ty=float(t[1]),
                  new_within_5cm=float((d_new <= 0.05).mean()), new_within_10cm=float((d_new <= 0.10).mean()),
                  ref_within_10cm=float((d_old <= 0.10).mean()), median_cm=float(np.median(d_new) * 100),
                  added=[dict(n=c['n'], size_m=round(c['extent'], 2), xy=np.round(c['center'], 2).tolist())
                         for c in clusters(new_r[kn][d_new > 0.10])[:8]],
                  removed=[dict(n=c['n'], size_m=round(c['extent'], 2), xy=np.round(c['center'], 2).tolist())
                           for c in clusters(ref[ko][d_old > 0.10])[:8]])
        json.dump(st, open(tf_path, 'w'), indent=1)
        say(f'- transform new -> race: yaw {st["yaw_deg"]:.2f} deg, t ({st["tx"]:.2f}, {st["ty"]:.2f}) m')
        say(f'- walls within 1.5 m of the centerline: new within 5 / 10 cm of the ref {st["new_within_5cm"] * 100:.1f} / '
            f'{st["new_within_10cm"] * 100:.1f} %, ref within 10 cm of new {st["ref_within_10cm"] * 100:.1f} %, '
            f'median {st["median_cm"]:.1f} cm')
        for k_, w_ in (('added', 'new walls not in the ref (moved in / new)'), ('removed', 'ref walls gone (moved out)')):
            for c in st[k_]:
                if c['n'] >= 6:
                    say(f'  - {w_}: {c["n"]} cells, {c["size_m"]:.2f} m at race ({c["xy"][0]:.2f}, {c["xy"][1]:.2f})')
        if st['new_within_10cm'] < a.min_match:
            problem(f'only {st["new_within_10cm"] * 100:.0f} % of the new walls near the course match the ref within 10 cm '
                    f'(< {a.min_match * 100:.0f} %): wrong alignment or another course -> look at map_diff.png '
                    f'(python3 tools/map_diff.py {a.ref} {a.new_map})')
        say()
    st = json.load(open(tf_path)) if os.path.exists(tf_path) else None
    if st is None and any(s in steps for s in ('map', 'course')):
        raise SystemExit('[error] no align.json: run the align step first')

    # ---- map
    if 'map' in steps:
        say(f'## Race-frame map {rmap}')
        th, t = np.radians(st['yaw_deg']), np.array([st['tx'], st['ty']])
        img_n, res_n, org_n, meta = read_yaml_map(a.new_map)
        img_r, res_r, org_r, _ = read_yaml_map(a.ref)
        img, lo = resample(img_n, res_n, org_n, th, t, res_r, org_r, img_r.shape)
        if os.path.isdir(rmap):
            for f in os.listdir(rmap):
                if f.startswith(('pf_glt_', 'nn_grid_')):
                    os.remove(os.path.join(rmap, f))           # tables of an older resample
        write_map(rmap, img, res_r, lo, meta)
        P = np.loadtxt(os.path.join(a.new_map, 'poses.csv'), delimiter=',', skiprows=1, ndmin=2)
        xy = P[:, 1:3] @ rot(th).T + t
        np.savetxt(os.path.join(rmap, 'poses.csv'), np.column_stack([P[:, 0], xy, P[:, 3] + th]), delimiter=',',
                   header='t,x,y,yaw', comments='', fmt=['%.4f', '%.4f', '%.4f', '%.5f'])
        with open(os.path.join(rmap, 'README.md'), 'w') as f:
            f.write(f'{a.new_map} moved into the race frame of {a.ref} by tools/remap_race.py {time.strftime("%m/%d %H:%M")}: '
                    f'yaw {st["yaw_deg"]:.3f} deg, t ({st["tx"]:.3f}, {st["ty"]:.3f}) m; grid {img.shape[1]} x {img.shape[0]} '
                    f'cells of {res_r} m, origin ({lo[0]:.4f}, {lo[1]:.4f})\n')
        say(f'- grid {img.shape[1]} x {img.shape[0]} (ref {img_r.shape[1]} x {img_r.shape[0]}), origin ({lo[0]:.4f}, {lo[1]:.4f}), '
            f'{int((img < 50).sum())} wall cells (ref {int((img_r < 50).sum())})')
        t0 = time.time()
        code = subprocess.call([sys.executable, '-c', 'import sys; sys.path.insert(0, "src/f1tenth"); '
                                'from utils.localizer_pf import ParticleLocalizer; ParticleLocalizer(sys.argv[1])', rmap],
                               stdout=subprocess.DEVNULL, stderr=open(os.path.join(out, 'cache.log'), 'w'))
        made = sorted(f for f in os.listdir(rmap) if f.startswith(('pf_glt_', 'nn_grid_')))
        say(f'- PF tables: exit {code}, {time.time() - t0:.0f} s: {", ".join(made)}')
        if code != 0 or not any(f.startswith('pf_glt_') for f in made):
            problem(f'PF tables not built ({out}/cache.log)')
        say()

    # ---- course
    if 'course' in steps:
        say(f'## Course walls {course} (+ _rev)')
        import map_to_track as mt
        free, res, org = mt.read_map(rmap)
        path = np.loadtxt(os.path.join(rmap, 'poses.csv'), delimiter=',', skiprows=1, ndmin=2)[:, 1:3]
        blocks = [tuple(float(v) for v in b.split(',')) for b in a.block]
        occ = mt.build(free, res, org, path, a.max_half, a.close_gaps, blocks)[0]
        for src, dst in ((a.base_course, course), (a.base_course[:-4] + '_rev.npz', course_rev)):
            z = dict(np.load(src, allow_pickle=False))
            z.update(occupancy=occ, origin=np.array([org[0], org[1], 0.0]), resolution=res)
            np.savez_compressed(dst, **z)
            say(f'- {dst}: race line / centerline / widths of {os.path.basename(src)}, occupancy {occ.shape[1]} x '
                f'{occ.shape[0]} from {rmap}')
        say()

    # ---- check
    if 'check' in steps:
        say('## Clearance on the new walls (race line, centerline)')
        zb = np.load(a.base_course)
        e_old, r_o, o_o = edt_of(a.base_course)
        e_new, r_n, o_n = edt_of(course)
        rl = np.asarray(zb['raceline'], float)[:, :2]
        cl = np.asarray(zb['centerline'], float)[:, :2]
        d_o, d_n = at(e_old, r_o, o_o, rl), at(e_new, r_n, o_n, rl)
        say(f'- race line to the nearest wall: old min {d_o.min():.2f} m, new min {d_n.min():.2f} m (at race '
            f'({rl[d_n.argmin(), 0]:.2f}, {rl[d_n.argmin(), 1]:.2f})); points closer by > 5 cm: {int((d_n < d_o - 0.05).sum())}')
        if d_n.min() < 0.20:
            problem(f'race line {d_n.min():.2f} m from a new wall (< 0.20 m) at ({rl[d_n.argmin(), 0]:.2f}, '
                    f'{rl[d_n.argmin(), 1]:.2f}): a wall moved into the line -> new line (race_day.py on {rmap})')
        c_o, c_n = at(e_old, r_o, o_o, cl), at(e_new, r_n, o_n, cl)
        # the half widths the policy sees (w_left / w_right) vs the corridor now: the centerline's wall distance
        dw = c_n - c_o
        say(f'- centerline wall distance new - old: p5 {np.percentile(dw, 5):+.2f}, median {np.median(dw):+.2f}, '
            f'p95 {np.percentile(dw, 95):+.2f} m')
        if np.abs(dw).max() > 0.15:
            i = int(np.abs(dw).argmax())
            msg = (f'corridor changed by {dw[i]:+.2f} m at ({cl[i, 0]:.2f}, {cl[i, 1]:.2f}) (the policy\'s widths are '
                   f'the old ones): look at the place; > 0.30 m or several places -> new course + line (race_day.py)')
            (problem if np.abs(dw).max() > 0.30 else say)(msg if np.abs(dw).max() > 0.30 else f'- note: {msg}')
        from utils.h2h.detect import CourseMap
        CourseMap(course)
        say('- H2H CourseMap loads the new course (mapped walls / EDT for the opponent detection)')
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            z = np.load(course)
            occ = np.asarray(z['occupancy'])
            fig, ax = plt.subplots(figsize=(13, 7.5))
            H, W = occ.shape
            ax.imshow(occ, origin='lower', cmap='gray', extent=[o_n[0], o_n[0] + W * r_n, o_n[1], o_n[1] + H * r_n])
            from utils.localizer import read_map
            ref, _, _ = read_map(a.ref)
            ax.plot(ref[:, 0], ref[:, 1], ',', c='tab:orange', alpha=0.5, label=f'ref walls {a.ref}')
            ax.plot(*np.r_[rl, rl[:1]].T, '-', c='tab:red', lw=1.0, label='race line (kept)')
            bad = d_n < 0.25
            ax.plot(rl[bad, 0], rl[bad, 1], 'x', c='m', label='line < 0.25 m from a new wall')
            ax.set_aspect('equal')
            ax.legend(fontsize=8, loc='upper right')
            ax.set_title(f'{a.name}: new walls (grey), ref walls (orange)')
            fig.tight_layout()
            fig.savefig(os.path.join(out, 'remap.png'), dpi=110)
            say(f'- picture {os.path.relpath(out, REPO)}/remap.png')
        except Exception as e:                       # noqa: BLE001
            say(f'- (remap.png not drawn: {e!r})')
        say()

    # ---- config
    builds = [int(b) for b in a.builds.split(',') if b.strip()]
    cfgs = today_configs(builds) if builds else {}
    if 'config' in steps:
        say('## Builds -> new map')
        stamp = time.strftime('%m/%d %H:%M')
        old_course_stem = stem.split('_')[0]
        for b, p in cfgs.items():
            txt = open(p).read()
            P = __import__('yaml').safe_load(txt)['agent_node']['ros__parameters']
            old = (P.get('course'), P.get('map_dir'), P.get('race_map_dir'))
            done = []
            for k, v in (('course', course), ('map_dir', rmap), ('race_map_dir', rmap)):
                txt, n = set_line(txt, k, v, f'({stamp} remap_race.py) {a.name} walls in the race frame; was {P.get(k)}')
                if n == 1:
                    done.append(k)
                elif k == 'race_map_dir' and n == 0:
                    say(f'  - build {b}: no race_map_dir key (the global search uses map_dir = new map)')
                else:
                    problem(f'build {b}: {k} found {n} times in {os.path.basename(p)}: set it by hand')
            left = [ln.strip()[:120] for ln in txt.splitlines() if not ln.lstrip().startswith('#')
                    and (old_course_stem in ln.split('#')[0] or os.path.basename(a.ref) in ln.split('#')[0])]
            open(p, 'w').write(txt)
            say(f'- build {b} {os.path.basename(p)}: {", ".join(done)} (was course {old[0]}, map {old[1]}, race map {old[2]})')
            for ln in left:
                problem(f'build {b}: still names the old map / course: {ln}')
            hc = P.get('h2h_cfg')
            if hc and os.path.exists(hc) and re.search(r'maps(_real)?/', open(hc).read()):
                problem(f'build {b}: H2H yaml {hc} names a map file: check it')
        say()

    # ---- sim
    if 'sim' in steps:
        say('## Real-node solo run per build on the new course (SIM_PHYS=car)')
        sd = os.path.join(out, 'sim')
        os.makedirs(sd, exist_ok=True)
        tracks = [('new', course)] + ([('old', a.base_course)] if a.old_sim else [])
        lock = [a.simlock] if a.simlock and os.path.exists(a.simlock) else []

        def one(job):
            b, p, tn, tr = job
            tg, t0 = f'b{b}_{tn}', time.time()
            env = dict(os.environ, SIM_PHYS='car', SIM_TRACK=os.path.join(REPO, tr))
            while not lock and not mem_ok():
                time.sleep(15)
            with open(os.path.join(sd, f'{tg}.log'), 'w') as lf:      # (the time limit is on the sim, not on the wait for the lock)
                code = subprocess.call(lock + ['timeout', '900', a.sim_py, 'tools/agent_sim_h2h.py', '--scenario', 'solo', '--runs', '1',
                                               '--laps', str(a.sim_laps + 1), '--seed', '71', '--config', os.path.relpath(p, REPO),
                                               '--out', sd, '--tag', tg], stdout=lf, stderr=subprocess.STDOUT, env=env)
            return code, time.time() - t0

        jobs = [(b, p, tn, tr) for b, p in cfgs.items() for tn, tr in tracks]
        with ThreadPoolExecutor(len(jobs) if lock else 1) as ex:      # the lock limits how many run at once on the whole PC
            res = list(ex.map(one, jobs))
        for (b, p, tn, tr), (code, el) in zip(jobs, res):
                tg = f'b{b}_{tn}'
                line = [ln for ln in open(os.path.join(sd, f'{tg}.log')) if re.match(rf'\[{tg} solo run 0\]', ln)]
                if not line:
                    problem(f'build {b} ({tn} course): no result (exit {code}, {sd}/{tg}.log)')
                    continue
                g = lambda k: (re.search(rf'{k} ([^,]+(?:\][^,]*)?)', line[0]) or [None, '?'])[1]
                lt = re.search(r'lap_times (\[[^\]]*\])', line[0])
                say(f'- build {b} {tn} course: crash {g("crash")}, contact {g("contact")}, laps {lt.group(1) if lt else "?"}, '
                    f'loc_valid {g("loc_valid")} ({el:.0f} s)')
                if 'crash True' in line[0] or 'contact True' in line[0] or 'success False' in line[0]:
                    problem(f'build {b} on the {tn} course: crash / contact / no success')
        say()

    say('## Result: ' + ('OK' if not probs else f'{len(probs)} PROBLEM(S)'))
    for p_ in probs:
        say(f'- {p_}')
    files = [rmap, course, course_rev] + [os.path.relpath(p, REPO) for p in cfgs.values()]
    say('')
    say('git add ' + ' '.join(files) + f' && git commit -m "{a.name}: re-mapped walls in the race frame, builds '
        f'{",".join(map(str, builds))} on it (remap_race.py)"')
    open(os.path.join(out, 'report.md'), 'w').write('\n'.join(rep) + '\n')
    print(f'[remap] report {os.path.relpath(out, REPO)}/report.md')
    sys.exit(1 if probs else 0)


if __name__ == '__main__':
    main()
