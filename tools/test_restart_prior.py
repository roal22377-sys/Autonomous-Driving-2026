#!/usr/bin/env python3
'''(12/17 restart) offline tests of the restart prior tier (utils/relocalize pt_*) and the node / config keys.
   ~/venv/f1tenth/bin/python tools/test_restart_prior.py        (no ROS; numpy + scipy)
Synthetic standing scans are ray-cast on the race map (maps/run_1216_1335) at chosen poses of the final course:
1. pt off (default): next_window() is the old crash window / full pass (no prior pass)
2. a turned put-down (40 deg off the race direction, 0.5 m from the crash place) is accepted by the prior tier, right pose
3. a car put down REVERSED (clockwise) is never accepted (prior tier and weak start)
4. the crash place 2.2 m behind the true place: no accept at the window rim, the window grows, right pose
5. weak start (pt_weak_s): a scan that fits poorly (half the beams blocked) -> 'prior weak' only after pt_weak_s, near the truth
6. node: every new key defaults to off; the _rs config = the 53 config + only the documented keys
7b. grid prior fix (12/17 08:03): no weak tier for the grid, click wins, start search first, auto from confirmed fixes only'''
import os
import re
import sys

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'src', 'f1tenth'))
from utils.localizer import wrap                      # noqa: E402
from utils.localizer_pf import ParticleLocalizer      # noqa: E402
from utils.relocalize import GlobalSearch, Relocator  # noqa: E402

MAP = os.path.join(REPO, 'maps/run_1216_1335')
COURSE = os.path.join(REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz')
CFG = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config')
NODE = os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')
RS = 'crash_relax_s=2.0,crash_loose_s=8.0,last_window=1,crash_head=1.309,win_yaw_max=1.484,win_top=8,win_iters=6,' \
     'win_per_full=4,win_rev=3,crash_loose_behind=0.15,pt=1,pt_rmax=2.5,pt_grow_s=1.5'
ANG = np.linspace(-0.75 * np.pi, 0.75 * np.pi, 1081)
fails = []


def check(name, cond, info=''):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f'   ({info})' if info else ''), flush=True)
    if not cond:
        fails.append(name)


def kv(txt):
    return {k.strip(): float(v) for k, v in (x.split('=', 1) for x in txt.split(',') if '=' in x)}


L = ParticleLocalizer(MAP, laser_x=0.13)
CL = np.load(COURSE)['centerline']


def scan_at(pose, block=0.0, seed=0):
    e, ok = L._expected(np.asarray(pose, float)[None], ANG)
    r = e[0].astype(float) * L.gres
    r[r >= L.pf['max_range'] - 0.05] = np.inf
    rng = np.random.default_rng(seed)
    r = r + rng.normal(0, 0.01, len(r))
    if block > 0:                                       # people / a box: a block of beams cut short
        n = int(block * len(r))
        i0 = len(r) // 2 - n // 2
        r[i0:i0 + n] = np.minimum(r[i0:i0 + n], 0.35)
    return r


def place(gs, s, d=0.0, dyaw=0.0):
    '''pose at course progress s, d m left of the centerline, heading dyaw from the race direction'''
    i = int(np.searchsorted(gs.cl_s, s % gs.cl_L)) % len(gs.cl)
    h = gs.cl_h[i]
    p = gs.cl[i] + d * np.array([-np.sin(h), np.cos(h)])
    return np.array([p[0], p[1], wrap(h + dyaw)])


def run_hold(gs, ov, truth, anchor, t_max=8.0, block=0.0, dt_scan=0.025, dt_search=0.3):
    '''the node's hold loop on a car standing at truth (scan every dt_scan, a search every dt_search) -> (t, pose, tier)'''
    rel = Relocator(gs, **ov)
    now = [0.0]
    rel.clock = lambda: now[0]
    rel.reset(prior=anchor[:2], anchors=[np.asarray(anchor[:2], float)])
    busy = None
    for k in range(int(t_max / dt_scan)):
        t = k * dt_scan
        now[0] = t
        r = scan_at(truth, block=block, seed=k)
        rel.still(t, r, 0.0, ANG)
        if busy is not None and t >= busy[0]:
            pose = rel.add(t, busy[1], busy[2], open_share=rel.open_share(r), local=busy[3])
            busy = None
            if pose is not None:
                return t, pose, (rel.last or {}).get('tier')
        if busy is None and rel.due(t):
            w = rel.next_window()
            busy = (t + dt_search, gs.search(r, ANG, window=w), t, w is not None)
    return None, None, (rel.last or {}).get('why')


def err(p, q):
    return float(np.hypot(*(np.asarray(p[:2]) - q[:2]))), float(np.degrees(abs(wrap(p[2] - q[2]))))


def main():
    gs0 = GlobalSearch(L, CL)
    print('1. pt off by default')
    rel = Relocator(gs0)
    rel.reset(prior=(0.3, 0.6), anchors=[np.array((0.3, 0.6))])
    w = rel.next_window()
    check('default next_window is the old crash window (3 values, no prior pass)', w is not None and len(w) == 3, str(w))
    check('Relocator.CFG pt = 0, pt_weak_s = 0', Relocator.CFG['pt'] == 0 and Relocator.CFG['pt_weak_s'] == 0)

    ov = kv(RS)
    gs = GlobalSearch(L, CL, **ov)
    print('2. turned put-down near the crash place')
    for s_, d_, yaw_ in ((9.9, -0.2, 40.0), (33.2, 0.2, -35.0), (24.0, 0.0, 30.0), (44.0, 0.1, 20.0)):
        tr = place(gs, s_, d_, np.radians(yaw_))
        an = place(gs, s_ + 0.4, 0.0)
        t, p, tier = run_hold(gs, ov, tr, an)
        e = err(p, tr) if p is not None else (9, 99)
        check(f's {s_} d {d_} yaw {yaw_:+.0f}: accepted <= 2 s, right pose', t is not None and t <= 2.0 and e[0] < 0.2 and e[1] < 5,
              f't {t}, tier {tier}, err {e[0]:.2f} m / {e[1]:.0f} deg')

    print('3. reversed (clockwise) put-down is never accepted')
    for s_ in (9.9, 33.2, 24.0):
        tr = place(gs, s_, 0.0, np.pi)
        an = place(gs, s_, 0.0)
        for name, o in (('prior', ov), ('prior + weak', dict(ov, pt_weak_s=1.0))):
            t, p, tier = run_hold(gs, o, tr, an, t_max=7.0)
            bad = p is not None and abs(wrap(p[2] - tr[2])) < np.radians(60)
            check(f's {s_} reversed, {name}: no pose with the car\'s (reversed) heading', not bad,
                  f'accepted {None if p is None else np.round(p, 2)} tier {tier}')

    print('4. crash place 2.2 m behind the true place (lost hold)')
    tr = place(gs, 33.2, 0.1, np.radians(-10))
    an = place(gs, 33.2 - 2.2, 0.0)
    t, p, tier = run_hold(gs, ov, tr, an)
    e = err(p, tr) if p is not None else (9, 99)
    check('accepted, right pose (not a rim place)', t is not None and e[0] < 0.2 and e[1] < 5, f't {t}, tier {tier}, err {e[0]:.2f} / {e[1]:.0f}')

    print('5. weak start')
    tr = place(gs, 20.0, 0.0, np.radians(20))
    an = place(gs, 20.3, 0.0)
    ow = dict(ov, pt_weak_s=2.5, pt_share=0.97, pt_fast_share=0.99)       # strict fit: only the weak start can take it
    t, p, tier = run_hold(gs, ow, tr, an, block=0.25)
    e = err(p, tr) if p is not None else (9, 99)
    check('poor fit -> prior weak after >= 2.5 s, near the truth', t is not None and t >= 2.5 and tier == 'prior weak' and e[0] < 0.5,
          f't {t}, tier {tier}, err {e[0]:.2f} / {e[1]:.0f}')
    t2, p2, tier2 = run_hold(gs, dict(ow, pt_weak_s=0.0), tr, an, block=0.25, t_max=5.0)
    check('... and never without pt_weak_s (before pt_full_s)', p2 is None, f'{tier2}')

    print('7. grid prior (race_grid, node defaults of race_grid_reloc / race_grid_gs)')
    import copy
    gg = copy.copy(gs)
    gg.c = dict(gs.c, win_top=16, win_iters=10)
    og = dict(Relocator.CFG, **kv('pt=1,pt_r=1.0,pt_rmax=1.5,pt_head=0.6,pt_head_max=0.8,pt_grow_s=1.0,pt_full_s=1e9,pt_still=0.3'))
    og['every'] = 0.3
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    from grid_replay import spots_xy
    spots = spots_xy(gg, '0.6,0.1;27.5,-0.15')

    def grid_hold(truth, t_max=4.0):
        rel = Relocator(gg, **og)
        rel.grid = spots
        rel.reset(anchors=[np.asarray(q) for q in spots])
        now = [0.0]
        rel.clock = lambda: now[0]
        busy = None
        for k in range(int(t_max / 0.025)):
            t = k * 0.025
            now[0] = t
            r = scan_at(truth, seed=k)
            rel.still(t, r, 0.0, ANG)
            if busy is not None and t >= busy[0]:
                pose = rel.add(t, busy[1], busy[2], open_share=rel.open_share(r), local=True)
                busy = None
                if pose is not None:
                    return t, pose
            if busy is None and rel.due(t):
                busy = (t + 0.4, gg.search(r, ANG, window=rel.next_window()), t)
        return None, None
    for s_, d_, yaw_ in ((0.6, 0.1, -10), (51.2, 0.0, 15), (1.3, 0.2, 25), (27.5, -0.15, 10)):
        tr = place(gs, s_, d_, np.radians(yaw_))
        t, p = grid_hold(tr)
        e = err(p, tr) if p is not None else (9, 99)
        check(f'grid spot s {s_} d {d_} yaw {yaw_:+d}: accepted <= 2 s, right pose', t is not None and t <= 2.0 and e[0] < 0.3 and e[1] < 5,
              f't {t}, err {e[0]:.2f} m / {e[1]:.0f} deg')
    tr = place(gs, 0.6, 0.1, np.pi)
    t, p = grid_hold(tr)
    check('grid spot reversed: no pose with the reversed heading', p is None or abs(wrap(p[2] - tr[2])) > np.radians(60), f'{p}')

    print('7b. (12/17 08:03 run 76 bug) grid prior: no weak tier, a click wins, a running start search goes first')
    src_ = open(NODE).read()
    gi_ = re.search(r"def raceGridInit\(self.*?return EasyDict", src_, re.S).group(0)
    check("grid Relocator: pt_weak_s forced to 0 before race_grid_reloc (race_reloc's weak start is not inherited)",
          "ov['pt_weak_s'] = 0.0" in gi_ and gi_.index("ov['pt_weak_s'] = 0.0") < gi_.index("ov.update(self._kv(self.get_parameter('race_grid_reloc')"), '')
    gw = dict(og, pt_weak_s=2.5)                        # the old grid config: race_reloc (pt_weak_s 2.5) + race_grid_reloc
    gn = dict(og, pt_weak_s=0.0)
    tr = place(gs, 27.5, -0.15, np.radians(10))

    def grid_hold_cfg(cfg, truth, block, t_max=4.0):
        rel = Relocator(gg, **cfg)
        rel.grid = spots
        rel.reset(anchors=[np.asarray(q) for q in spots])
        now = [0.0]
        rel.clock = lambda: now[0]
        busy = None
        for k in range(int(t_max / 0.025)):
            t = k * 0.025
            now[0] = t
            r = scan_at(truth, block=block, seed=60000 + k)
            rel.still(t, r, 0.0, ANG)
            if busy is not None and t >= busy[0]:
                pose = rel.add(t, busy[1], busy[2], open_share=rel.open_share(r), local=True)
                busy = None
                if pose is not None:
                    return t, pose, (rel.last or {}).get('tier')
            if busy is None and rel.due(t):
                busy = (t + 0.3, gg.search(r, ANG, window=rel.next_window()), t)
        return None, None, (rel.last or {}).get('why')
    t_w, p_w, tier_w = grid_hold_cfg(gw, tr, 0.35)
    t_n, p_n, why_n = grid_hold_cfg(gn, tr, 0.35)
    check('poor scan (35 % blocked) at s 27.5: the old grid config took a WEAK pose (lead not tested), the fixed one takes none',
          tier_w == 'prior weak' and p_n is None, f'old {tier_w} at {t_w}, new {why_n}')
    gs_ = re.search(r"def raceGridStep\(self.*?def raceGridSearch", src_, re.S).group(0)
    check('grid step: a pending click pauses the grid prior (no apply, no search)',
          "if getattr(self, 'click_pending', None) is not None:" in gs_ and gs_.index('click_pending') < gs_.index('G.thread = threading.Thread'), '')
    check('grid step: the apply waits while a course-wide start search runs; a grid pose replaces a start / click pose only with '
          'share + race_grid_share_margin', "th_.is_alive()" in gs_ and "race_grid_share_margin" in gs_ and "kept the" in gs_, '')
    check("grid step: 'auto' learns only from a confirmed fix (click / start / grid share >= race_grid_auto_share, stood >= 1 s there)",
          'fx_ok' in gs_ and "race_grid_auto_share" in gs_ and 'G.auto and st >= 1.0 and lvp is not None and fx_ok' in gs_, '')
    check('onInitialPose sets click_pending; startSearch clears it only on success of that click',
          'self.click_pending = self.pose_hint' in src_ and "getattr(self, 'click_pending', None) is click" in src_, '')

    print('8. placement helper (tools/live_status.py place_text, no ROS)')
    import types
    for m_ in ['rclpy', 'rclpy.node', 'ackermann_msgs', 'ackermann_msgs.msg', 'nav_msgs', 'nav_msgs.msg', 'sensor_msgs',
               'sensor_msgs.msg', 'geometry_msgs', 'geometry_msgs.msg']:
        sys.modules.setdefault(m_, types.ModuleType(m_))
    sys.modules['rclpy.node'].Node = object
    sys.modules.setdefault('rclpy.serialization', types.ModuleType('rclpy.serialization'))
    sys.modules['rclpy.serialization'].deserialize_message = lambda m, t: None
    for mod, n_ in (('ackermann_msgs.msg', 'AckermannDriveStamped'), ('nav_msgs.msg', 'Odometry'), ('sensor_msgs.msg', 'LaserScan'),
                    ('geometry_msgs.msg', 'PoseStamped')):
        setattr(sys.modules[mod], n_, object)
    import live_status as LS
    line = LS.load_line('agent_preview_race675g_finL_vgm_h2h_fastrel_sg_rs.yaml')
    check('race line loaded from the agent yaml', line is not None and len(line) > 100)
    seg = np.roll(line, -1, 0) - line
    i = 40
    h = np.arctan2(seg[i, 1], seg[i, 0])
    on = (line[i, 0], line[i, 1], h)
    check('on the line, along it: OK', ' OK ' in LS.place_text(line, on)[:9], LS.place_text(line, on))
    left = (line[i, 0] - 0.3 * np.sin(h), line[i, 1] + 0.3 * np.cos(h), h + np.radians(10))
    t_ = LS.place_text(line, left)
    check('0.3 m left, 10 deg left -> move RIGHT 0.30, turn RIGHT 10', 'move RIGHT 0.30' in t_ and 'turn RIGHT 10' in t_, t_)
    right = (line[i, 0] + 0.33 * np.sin(h), line[i, 1] - 0.33 * np.cos(h), h - np.radians(8))
    t_ = LS.place_text(line, right, td=-0.33, tyaw=-8)
    check('the 12/17 offset start with --target_d -0.33 --target_yaw -8: OK', ' OK ' in t_[:9], t_)
    # (P44) windowed nearest search: same answer as the full search, across the lap wrap and after a carry to the far side
    Ln = LS.Line(line)
    ok_ = True
    for j in list(range(len(line) - 6, len(line))) + list(range(0, 6)) + [len(line) // 2, 3]:
        hj = np.arctan2(seg[j, 1], seg[j, 0])
        pj = (line[j, 0] + 0.1 * np.sin(hj), line[j, 1] - 0.1 * np.cos(hj), hj)
        a_, b_ = LS.place_text(Ln, pj), LS.place_text(line, pj)
        ok_ = ok_ and a_ == b_
    check('PLACE windowed search = full search (lap wrap s 47.7 -> 0, carry to the far side and back)', ok_, f'{a_} | {b_}')
    check('live_status: PLACE only with --config (no env default), --place_only / --scan options',
          "default=''" in open(os.path.join(REPO, 'tools/live_status.py')).read().split("'--config'")[1][:40]
          and '--place_only' in open(os.path.join(REPO, 'tools/live_status.py')).read(), '')
    sess = open(os.path.join(REPO, 'tools/drive_session.sh')).read()
    check('drive_session status tab: no PLACE / --config by default (STATUS_ARGS empty)',
          "live_status.py '\"$STATUS_ARGS" in sess and 'STATUS_ARGS=${STATUS_ARGS:-}' in sess and 'PLACE_ARGS' not in sess, '')

    print('6. node defaults and the _rs config')
    src = open(NODE).read()
    for k, v in (('race_restart_clear', '0.0'), ('race_weak_cap', '0.0'), ('race_retry_clear_s', '0.0'), ('race_wall_block_t', '0.0'),
                 ('race_grid', "''"), ('race_grid_fallback', '1.0'), ('race_start_gate_still', 'False'), ('loc_still_m', '0.0'),
                 ('lost_hold_stale', '0.0')):
        m = re.search(rf"declare_parameter\('{k}', ([^)]+)\)", src)
        check(f'{k} defaults to {v} (off)', m is not None and m.group(1).strip() == v, m.group(1) if m else 'missing')

    def params(p):
        out, cur = {}, None
        for ln in open(p):
            ln = ln.split(' #')[0].rstrip()
            m = re.match(r'^\s{4}(\w+):\s*(.*)$', ln)
            if m:
                out[m.group(1)] = m.group(2).strip()
        return out
    a = params(os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h_fastrel.yaml'))
    b = params(os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h_fastrel_rs.yaml'))
    allowed = {'race_reloc', 'race_stuck', 'race_wall_clear', 'race_restart_clear', 'race_restart_mmax', 'race_weak_cap',
               'race_retry_clear_s', 'race_lock_dir', 'race_wall_block_t', 'race_grid', 'loc_still_m', 'race_start_gate_still'}
    diff = {k for k in set(a) | set(b) if a.get(k) != b.get(k)}
    check('_rs = 53 + only the restart keys', diff <= allowed, str(sorted(diff - allowed)))
    check('_rs race_reloc = the replayed rs string + weak start', b.get('race_reloc', '').strip("'\"") == RS + ',pt_weak_s=2.5',
          b.get('race_reloc'))
    c = params(os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h_fastrel_sg.yaml'))
    d = params(os.path.join(CFG, 'agent_preview_race675g_finL_vgm_h2h_fastrel_sg_rs.yaml'))
    diff2 = {k for k in set(c) | set(d) if c.get(k) != d.get(k)}
    check('_sg_rs = 65 (sg) + only the restart keys (+ P45 lost_hold_stale / lost_hold_expl)',
          diff2 <= allowed | {'lost_hold_stale', 'lost_hold_expl'}, str(sorted(diff2 - allowed)))
    check('_sg_rs restart keys = _rs restart keys', all(d.get(k) == b.get(k) for k in allowed), '')
    check('_rs / _sg_rs: standing age exception on and honoured by the start gate (P44)',
          b.get('loc_still_m') == '0.03' and d.get('loc_still_m') == '0.03' and b.get('race_start_gate_still') == 'true'
          and d.get('race_start_gate_still') == 'true', f"{b.get('loc_still_m')} {d.get('race_start_gate_still')}")
    # locFresh: 'age_still' passes the gate's age check only with race_start_gate_still
    m_ = re.search(r"def locFresh\(self.*?return True, ''", src, re.S)
    check("locFresh: the 'age_still' exception is behind race_start_gate_still",
          m_ is not None and "ld_[5] == 'age_still'" in m_.group(0) and 'self.sgStill()' in m_.group(0)
          and "get_parameter('race_start_gate_still')" in src, '')
    g_ = re.search(r"def raceGridStep\(self.*?def raceGridSearch", src, re.S).group(0)
    check('grid prior: need / fallback / confirm use lost_ (not lost while the PF holds a good match standing)',
          'need = (not self.carpv.started) or lost_ or G.carried' in g_ and '(lost_ or not self.carpv.started)' in g_
          and 'not lost_ and lvp is not None' in g_, '')
    print('FAILED: ' + ', '.join(fails) if fails else 'ALL PASS')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
