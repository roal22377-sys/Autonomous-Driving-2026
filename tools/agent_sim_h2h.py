#!/usr/bin/env python3
'''
(12/16) CLOSED-LOOP head-to-head test of the REAL car stack in the simulator.

The car's agent_node (src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py, with the ROS stand-ins of
tools/agent_replay.py) drives a simulated car: every 25 ms step it gets a LaserScan in the car's layout (UST-10LX,
1081 beams from -135 deg, 0.25 deg) rendered by the GPU simulator with the opponent's body box in it, and /odom from
the simulated state. Everything on the car runs as on the car: its own particle-filter localization on the real map
(maps/run_1215_2022), the policy, the head-to-head stack (utils/h2h: LiDAR detection -> tracking -> Spliner -> state
machine GB / TRAIL / OT -> trailing cap h2hClamp + preview change) and the speed guards. Its /drive command goes back
into the simulator (steering angle -> the policy's normalized steering, so the simulator's linkage / servo delay act on
it as in training; the simulator's own command filters (slew, low-speed / braking-onset guards, start kick) are OFF
because the node already applies them).

The simulator runs in a child process (ad_h2h15 tree: utils/gpu_sim.py + utils/gpu_h2h.py, CB1 sim + cornering drag)
because both trees have a `utils` package. The opponent is gpu_h2h's kinematic car on the race line (or a static
obstacle); contact = the two footprints overlap (or the gym's TTC on the opponent).

    python3 tools/agent_sim_h2h.py --scenario solo|dyn|static|behind [--runs 4] [--laps 3] [--seed 1]
        [--config src/f1tenth_ros/f1tenth_stack/config/agent_preview_race161g_finL_vg.yaml]
        [--h2h_cfg src/f1tenth_ros/f1tenth_stack/config/h2h_final_L.yaml] [--set k=v ...] [--self_returns 0.35]
        [--out DIR] [--tag NAME]

Writes DIR/<tag>_<scenario>.json (per-run metrics) + .npz (per-step traces) and prints a summary. Metrics include the
user's straight-line concern: PHANTOM braking (an H2H cap below the policy's command with no opponent within 6 m ahead),
the first frames after a new track (tracked vs true opponent speed, the cap), the approach to a slower car on the upper
straight (s 16.9-29.3 of Final1215L_l1207: commanded / actual deceleration), and false detections in solo runs.
'''
import argparse
import json
import math
import os
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM_TREE = '/home/daehyeok/projects/ad_h2h15/src/f1tenth'
CB1 = '/home/daehyeok/projects/ad_rmasim/src/f1tenth/results/rma_main1205/cal/cfg/CB1_p50.yaml'
TRACK = os.environ.get('SIM_TRACK', '/tmp/claude-1000/s/822700645467/scratchpad/tsetF/maps_real/Final1215L_l1207.npz')   # (12/16) SIM_TRACK overrides
CAR_A0, CAR_INC, CAR_N = -0.75 * np.pi, np.radians(0.25), 1081      # UST-10LX layout the node checks
UPPER = (16.9, 29.3)                                                # upper straight of Final1215L_l1207 [m]

SCENARIOS = {
    # opponent settings for gpu_h2h (DEFAULT_H2H keys); 'behind' moves the opponent behind the ego after the spawn
    'solo': dict(prob=0.0),
    'dyn': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.5, gap_near=(3.0, 10.0), speed_scale=(0.6, 0.85),
                fast_prob=0.0, offset_prob=0.3, offset_max=0.25),
    'static': dict(prob=1.0, static_prob=1.0, static_offset=0.30, gap_half_prob=0.5, gap_near=(6.0, 14.0),
                   speed_scale=(0.6, 0.85), fast_prob=0.0),
    'behind': dict(prob=1.0, static_prob=0.0, gap_half_prob=0.0, gap_near=(3.0, 6.0), speed_scale=(1.05, 1.15),
                   fast_prob=0.0, offset_prob=0.3, offset_max=0.25),
}


# ====================================================================== simulator process
def sim_worker(conn, scenario, seed, laps):
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    os.chdir(SIM_TREE)
    sys.path.insert(0, SIM_TREE)
    import torch
    torch.set_num_threads(int(os.environ.get('OMP_NUM_THREADS', '2')))
    from train_ppo_s2r import merge_sim_override
    tmp = f'/tmp/claude-1000/s/822700645467/scratchpad/h2hsim/cfg_{os.getpid()}'
    os.makedirs(tmp, exist_ok=True)
    os.environ['F1_TASK_CONFIG'] = merge_sim_override('results/rma/9/backup/f1tenth.yaml', CB1, tmp)
    import train_il_s2r as IL
    from utils.gpu_sim import GpuTrackBank, F64
    from utils.gpu_h2h import GpuH2HEnv
    from utils.observation import get_obs_config
    args = IL.get_args([])
    dev = torch.device('cpu')
    bank = GpuTrackBank([TRACK], get_obs_config(args)['preview'], None, dev, workers=1, verbose=False)

    class Env(GpuH2HEnv):
        def _sim_step(self, idx, steer, speed):
            scan, coll = super()._sim_step(idx, steer, speed)
            self.raw_scan = scan.clone()
            sc = getattr(self, 'step_contact', None)      # sticky until read: the auto-reset's own _sim_step must not clear it
            self.step_contact = self.contact.clone() if sc is None else (sc | self.contact)
            self.step_coll = coll.clone()
            return scan, coll

    h2h = dict(SCENARIOS[scenario], planner=False, respawn=False)
    env = Env(args, {'all': bank.paths}, np.zeros(1, int), 1, dev,
              reward=dict(CORNER_DRAG=1.0, START_FREE_CHECK=True), mode='eval', obs_noise=False, seed=seed, bank=bank, h2h=h2h)
    # the node applies the command filters: off here (no double slew / guards / kick)
    env.slew, env.kick = None, None
    env.SLEW_LOW_DOWN, env.BRAKE_ONSET_RATE, env.LOCK_VFLOOR, env.PUSH_DV = 0.0, 0.0, 0.0, 0.0
    env.hold_prob = 0.0
    env.min_speed = 0.0          # the car can be told 0 m/s (trailing stop, braking); the policy's floor 0.5 is the node's business
    ln = env.line
    P = ln['xy'][0, :int(ln['n'][0])].numpy().astype(float)
    ds_line = float(ln['ds'][0])
    freeze = [True]
    orig_adv = env._opp_advance
    env._opp_advance = lambda: None if freeze[0] else orig_adv()

    def read_contact():
        sc = getattr(env, 'step_contact', None)
        if sc is None:
            return False
        v = bool(sc[0])
        env.step_contact = torch.zeros_like(sc)
        return v

    def state():
        st = env.state[0].numpy().astype(float)
        env.e_i[:1] = env._ego_index(torch.arange(1), full=False) if env.o_on[0] else env._ego_index(torch.arange(1), full=True)
        e_i = int(env.e_i[0])
        o = dict(on=bool(env.o_on[0]), x=float(env.o_x[0]), y=float(env.o_y[0]), yaw=float(env.o_yaw[0]), v=float(env.o_v[0]),
                 d=float(env.o_d[0]), static=bool(env.o_static[0]), p=float(env.o_p[0]))
        return dict(x=st[0], y=st[1], yaw=st[4], v=st[3], steer=st[2], e_i=e_i, s=e_i * ds_line, gap=float(env.gap[0]),
                    contact=read_contact(), opp=o, scan=env.raw_scan[0].numpy().astype(np.float32),
                    beam0=float(env._beam_ang[0]), inc=float(env._beam_ang[1] - env._beam_ang[0]))

    conn.send(dict(ok=True, dt=float(env.dt), min_speed=float(env.min_speed), max_speed=float(env.max_speed), L=float(ds_line * len(P)),
                   line=P, scale_l=float(env.scale_l[0]) if torch.is_tensor(env.scale_l) else float(env.scale_l),
                   scale_r=float(env.scale_r[0]) if torch.is_tensor(env.scale_r) else float(env.scale_r),
                   lock_l=float(env.steer_left_max[0]), lock_r=float(env.steer_right_max[0])))
    while True:
        msg = conn.recv()
        cmd = msg['cmd']
        if cmd == 'reset':
            freeze[0] = True
            env.reset(tracks=torch.zeros(1, dtype=torch.int64), start_modes=torch.zeros(1, dtype=torch.int64))
            env.fixed_cap[:] = 8.0
            env.laps = laps + 1
            env.max_steps[:] = 10 ** 7
            if scenario == 'behind' and bool(env.o_on[0]):         # opponent 3-6 m BEHIND, faster
                g = float(env.gap[0])
                env.o_p[0] = env.e_i[0].to(F64) - g / ds_line
                env.gap[0] = -g
                env._opp_pose_update(torch.arange(1))
            conn.send(state())
        elif cmd == 'go':
            freeze[0] = False
            conn.send(True)
        elif cmd == 'step':
            a = torch.tensor([msg['a']], dtype=torch.float32)
            _, _, _, te, tr, info = env.step(a)
            out = state()
            out.update(done=bool((te | tr)[0]), success=bool(info['success'][0]), lap_count=float(info['lap_count'][0]),
                       elapsed=float(info['elapsed'][0]), collision=bool(env.collision[0]) if hasattr(env, 'collision') else False,
                       overtake=bool(env.overtake[0]), passed=bool(env.passed[0]))
            conn.send(out)
        elif cmd == 'quit':
            conn.send(True)
            return


# ====================================================================== node side
def load_node(config, sets, h2h_cfg, h2h_log):
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import agent_replay as AR
    from ruamel.yaml import YAML
    params = dict(YAML().load(open(config))['agent_node']['ros__parameters'])
    params.update(h2h_mode='active', h2h_cfg=h2h_cfg, h2h_log=h2h_log)
    if os.environ.get('AGENT_SIM_SYNC') == '1':
        params['loc_async'] = False
    for kv in sets:
        k, v = kv.split('=', 1)
        params[k] = type(params[k])(v) if k in params and not isinstance(params[k], (str, bool)) and params[k] is not None else (
            v.lower() in ('1', 'true') if isinstance(params.get(k), bool) else v)
    os.chdir(REPO)
    AR.install_ros_stubs()
    AR._Node.PARAMS = params
    import importlib.util
    spec = importlib.util.spec_from_file_location('agent_node', AR.NODE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.TELEOP_HOLD = -1.0

    class SimClock:
        def __init__(self):
            self.now, self.t_call = 0.0, time.perf_counter()

        def monotonic(self):
            return self.now + (time.perf_counter() - self.t_call)

        def __getattr__(self, k):
            return getattr(time, k)
    clock = SimClock()
    mod.time = clock
    return AR, mod, clock, params


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def run(a):
    import multiprocessing as mp
    out_dir = a.out
    os.makedirs(out_dir, exist_ok=True)
    h2h_log = os.path.join(out_dir, f'{a.tag}_{a.scenario}_h2h.csv') if a.h2h_csv else 'none'
    AR, mod, clock, params = load_node(a.config, a.set, a.h2h_cfg, h2h_log)
    ctx = mp.get_context('spawn')
    pa, pb = ctx.Pipe()
    proc = ctx.Process(target=sim_worker, args=(pb, a.scenario, a.seed, a.laps), daemon=True)
    proc.start()
    info0 = pa.recv()
    dt, L, line = info0['dt'], info0['L'], info0['line']
    vmid, vhalf = (info0['max_speed'] + info0['min_speed']) / 2.0, (info0['max_speed'] - info0['min_speed']) / 2.0
    rng = np.random.default_rng(a.seed + 1000)
    car_ang = CAR_A0 + np.arange(CAR_N) * CAR_INC
    LXO = 0.17 - float(params.get('laser_x', 0.13))       # sim LiDAR at CG + 0.17; the node assumes base_link + laser_x
    results, traces = [], []
    for r in range(a.runs):
        if a.h2h_csv:                                  # one node CSV per run (the node opens it at start)
            params['h2h_log'] = os.path.join(out_dir, f'{a.tag}_{a.scenario}_h2h_run{r}.csv')
        node = mod.AgentNode()
        rows = []
        orig_wl = node.h2h.write_log

        def wl(before=None, after=None, applied=False, _o=orig_wl):
            if node.h2h.row is not None:
                rw = dict(node.h2h.row)
                rw.update(act_v_before=before, act_v_after=after, applied=int(bool(applied)))
                rows.append(rw)
            _o(before, after, applied)
        node.h2h.write_log = wl
        install_filters(node, a, dt)
        odom_cb = node.subs.get('odom') or node.subs.get(params.get('odom_topic', 'odom'))
        scan_cb = node.subs[params.get('scan_topic', 'scan')]
        drive_pub = node.pubs[params.get('drive_topic', 'drive')]
        Odom = AR._msg(pose=AR._msg(pose=AR._msg(position=AR._msg(x=0.0, y=0.0, z=0.0), orientation=AR._msg(x=0.0, y=0.0, z=0.0, w=1.0))),
                       twist=AR._msg(twist=AR._msg(linear=AR._msg(x=0.0))))
        Scan = AR._msg(header=AR._msg(stamp=0.0), ranges=None, angle_min=float(CAR_A0), angle_increment=float(CAR_INC), range_max=30.0)

        def feed(st, t):
            clock.now, clock.t_call = float(t), time.perf_counter()
            o = Odom()
            bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
            o.pose.pose.position.x, o.pose.pose.position.y = bx, by
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(st['yaw'] / 2), math.cos(st['yaw'] / 2)
            o.twist.twist.linear.x = float(st['v'])
            odom_cb(o)
            sim_ang = st['beam0'] + np.arange(len(st['scan'])) * st['inc']
            j = np.clip(np.round((car_ang - sim_ang[0]) / st['inc']).astype(int), 0, len(sim_ang) - 1)
            rr = st['scan'][j].astype(float) + rng.normal(0.0, 0.01, CAR_N)
            rr[rr > 10.0] = np.inf                       # UST-10LX: no returns beyond 10 m
            rr[rng.random(CAR_N) < 0.003] = np.inf       # dropouts
            if a.self_returns > 0 and rng.random() < a.self_returns:     # our detection box on the right rear
                m = (car_ang >= np.radians(-130)) & (car_ang <= np.radians(-50)) & (rng.random(CAR_N) < 0.35)
                rr[m] = rng.uniform(0.22, 0.31, int(m.sum()))
            s = Scan()
            s.header.stamp = float(t)
            s.ranges = list(rr)
            n0 = len(drive_pub.msgs)
            scan_cb(s)
            return drive_pub.msgs[-1] if len(drive_pub.msgs) > n0 else None

        pa.send(dict(cmd='reset'))
        st = pa.recv()
        # localize at the start: click the true pose (as the team does at the grid), wait for the background start search
        t = 0.0
        feed(st, t)
        click = AR._msg(header=AR._msg(frame_id='sim_click'), pose=AR._msg(pose=AR._msg(
            position=AR._msg(x=st['x'] + LXO * math.cos(st['yaw']), y=st['y'] + LXO * math.sin(st['yaw']), z=0.0),
            orientation=AR._msg(x=0.0, y=0.0, z=math.sin(st['yaw'] / 2), w=math.cos(st['yaw'] / 2)))))()
        node.subs['initialpose'](click)
        w0 = time.perf_counter()
        while time.perf_counter() - w0 < 30.0:
            t += dt
            d = feed(st, t)
            if d is not None:
                break
            time.sleep(0.02)
        if d is None:
            results.append(dict(run=r, error='no localization in 30 s'))
            continue
        pa.send(dict(cmd='go'))
        pa.recv()
        steer_cmd, speed_cmd = 0.0, 0.0
        tr = []
        pcdbg = []
        k = 0
        t_start = t
        max_t = a.laps * 16.0 + 10.0
        done = False
        last = None
        wall0 = time.perf_counter()
        while not done and (t - t_start) < max_t:
            if params.get('loc_async'):               # car timing: the localization thread runs in real time -> pace the loop
                lag = (t - t_start) - (time.perf_counter() - wall0)
                if lag > 0:
                    time.sleep(lag)
            if d is not None:
                steer_cmd, speed_cmd = float(d.drive.steering_angle), float(d.drive.speed)
            g = node.prim.cmd_gain[0] if steer_cmd > 0 else node.prim.cmd_gain[1]
            sg = node.gain_left if steer_cmd > 0 else node.gain_right
            x = float(np.clip(steer_cmd / (node.prim.args.max_steer * g * sg), -1.0, 1.0))
            vp = float(node.car_to_policy_speed(speed_cmd))
            s_ = float(np.clip((vp - vmid) / vhalf, -1.0, 1.0))
            pa.send(dict(cmd='step', a=[x, s_]))
            st = pa.recv()
            t += dt
            k += 1
            row = rows[-1] if rows else {}
            tr.append((t - t_start, st['x'], st['y'], st['v'], st['s'], st['gap'] if st['opp']['on'] else np.nan,
                       st['opp']['v'] if st['opp']['on'] else np.nan, st['opp']['x'], st['opp']['y'], speed_cmd, steer_cmd,
                       {'GB': 0, 'TRAIL': 1, 'OT': 2}.get(row.get('mode'), -1) if row.get('valid') else -1,
                       row.get('v_cap') if row.get('v_cap') is not None else np.nan,
                       row.get('act_v_before') if row.get('act_v_before') is not None else np.nan,
                       row.get('act_v_after') if row.get('act_v_after') is not None else np.nan,
                       row.get('opp_vs') if row.get('opp_vs') is not None else np.nan,
                       row.get('gap') if row.get('gap') is not None else np.nan,
                       row.get('opp_id') if row.get('opp_id') is not None else -1,
                       int(row.get('n_tracks') or 0), int(st['contact']), st['lap_count'],
                       row.get('opp_d') if row.get('opp_d') is not None else np.nan, st['opp']['d'] if st['opp']['on'] else np.nan,
                       float(row.get('ego_d') or np.nan) if row.get('valid') else np.nan))
            last = st
            if os.environ.get('PC_DEBUG'):            # (12/16) passage-controller debug trace (default off)
                pp = getattr(node, 'pc_pose', None); pr = getattr(node, 'pc_dbg', {}) or {}
                pcdbg.append([t - t_start, st['x'], st['y'], st['yaw'], st['v'], st['steer'], st['s'], steer_cmd, speed_cmd,
                              pp[0] if pp else np.nan, pp[1] if pp else np.nan, pp[2] if pp else np.nan,
                              pr.get('raw', (np.nan,) * 3)[0], pr.get('raw', (np.nan,) * 3)[1], pr.get('raw', (np.nan,) * 3)[2],
                              float(pr.get('okA', np.nan)), float(getattr(node, 'pc_hits', 0)), float(pr.get('ey', np.nan)),
                              float(pr.get('epsi', np.nan)), float(pr.get('delta', np.nan)), float(pr.get('v_t', np.nan)),
                              float(pr.get('engaged', 0))])
            if st['done']:
                done = True
                break
            d = feed(st, t)
        T = np.array(tr, dtype=float)
        if os.environ.get('PC_DEBUG'):
            np.save(os.path.join(out_dir, f'{a.tag}_pcdbg_run{r}.npy'), np.array(pcdbg, dtype=float))
        res = summarize(T, last, dt, L, a.scenario, done)
        from collections import Counter              # why no overtake: state-machine reasons while trailing
        cu = Counter(str(rw.get('reason') or 'none') for rw in rows if rw.get('mode') == 'TRAIL' and rw.get('ego_s') is not None
                     and UPPER[0] <= float(rw['ego_s']) <= UPPER[1])
        ca = Counter(str(rw.get('reason') or 'none') for rw in rows if rw.get('mode') == 'TRAIL')
        res['trail_reasons_upper'] = dict(cu.most_common(6))
        res['trail_reasons_all'] = dict(ca.most_common(6))
        res.update(run=r, seed=a.seed, steps=k, h2h_stats=dict(trail_trig=node.h2h.stats['trail_trig'], ot_trig=node.h2h.stats['ot_trig'],
                                                               modes={str(kk): int(v) for kk, v in node.h2h.stats['modes'].items()}),
                   loc_valid=float(node.carpv.n_valid / max(node.carpv.n, 1)))
        results.append(res)
        traces.append(T)
        print(f"[{a.tag} {a.scenario} run {r}] " + ', '.join(f'{kk} {v}' for kk, v in res.items() if kk not in ('first_det', 'approach', 'phantom_events', 'h2h_stats', 'trail_reasons_all')), flush=True)
        try:
            node.h2h.close()
        except Exception:      # noqa: BLE001
            pass
    pa.send(dict(cmd='quit'))
    pa.recv()
    proc.join(5)
    base = os.path.join(out_dir, f'{a.tag}_{a.scenario}')
    json.dump(results, open(base + '.json', 'w'), indent=1, default=float)
    np.savez_compressed(base + '.npz', **{f'run{i}': T for i, T in enumerate(traces)})
    print(f'-> {base}.json / .npz')
    return results


def install_filters(node, a, dt):
    '''PROTOTYPE filters (monkeypatched here only; the car code is unchanged):
       f_prior     a not yet classified ('new') track reports at least f_prior x the race-line plan speed at its position
                   (car: utils/h2h/tracking.py Track.report, the `kind = 'new'` branch)
       f_capslew   the H2H speed cap may fall at most f_capslew m/s^2 unless the tracked gap is inside the RSS distance
                   safe_gap + v * safe_t_react (car: agent_node.py h2hClamp, before `vc = self.car_to_policy_speed(h.v_cap)`)
       f_farconfirm a confirmed track farther than 5 m ahead must have >= f_farconfirm measurements before it counts
                   (car: utils/h2h/planner.py H2H.step, the `if not tr.confirmed: continue` loop)'''
    h = node.h2h
    import utils.h2h.tracking as TR
    if a.f_prior > 0:
        prior = {'f': None}
        orig_report = TR.Track.report

        def report(self, t, L, _o=orig_report):
            s, d, vs, vd, kind = _o(self, t, L)
            if kind == 'new' and prior['f'] is not None:
                vs = max(vs, prior['f'](s))
            return s, d, vs, vd, kind
        TR.Track.report = report
        orig_step0 = h.step

        def step_p(feat, tp, i, ref, v, t, _o=orig_step0):
            lf = h.frame(tp)
            prior['f'] = lambda s_: a.f_prior * float(lf.v[int(lf.index(s_))])
            return _o(feat, tp, i, ref, v, t)
        h.step = step_p
    if a.f_farconfirm > 0:
        orig_step1 = h.step

        def step_c(feat, tp, i, ref, v, t, _o=orig_step1):
            lf = h.frame(tp)
            s_e, _ = lf.ego(ref[0], ref[1], i)
            held = []
            for tr in h.trk.tracks:
                if tr.confirmed and len(tr.hs) < a.f_farconfirm and float(lf.gap(tr.x[0], s_e)) > 5.0:
                    tr.confirmed = False
                    held.append(tr)
            out = _o(feat, tp, i, ref, v, t)
            for tr in held:
                tr.confirmed = True
            return out
        h.step = step_c
    if a.f_capslew > 0:
        sm = h.sm.cfg
        st = {'eff': None}
        orig_clamp = node.h2hClamp

        def clamp(action, fb_now, preview, _o=orig_clamp):
            vc = h.v_cap
            if vc is None:
                st['eff'] = None
            else:
                v = float(node.odom_speed or 0.0)
                g = (h.row or {}).get('gap')
                rss = g is not None and g < float(sm.get('safe_gap', 1.0)) + v * float(sm.get('safe_t_react', 0.2))
                if st['eff'] is not None and not rss:
                    vc = max(vc, st['eff'] - a.f_capslew * dt)
                st['eff'] = vc
                h.v_cap = vc
            return _o(action, fb_now, preview)
        node.h2hClamp = clamp


COLS = ('t x y v s gap o_v o_x o_y cmd_v cmd_steer mode v_cap act_before act_after trk_vs trk_gap opp_id n_tracks contact '
        'laps trk_d o_d ego_d').split()


def summarize(T, last, dt, L, scenario, done):
    c = {k: i for i, k in enumerate(COLS)}
    if len(T) == 0:
        return dict(error='no steps')
    t, v, s = T[:, c['t']], T[:, c['v']], T[:, c['s']]
    gap, ov, mode = T[:, c['gap']], T[:, c['o_v']], T[:, c['mode']]
    cap_on = (T[:, c['act_after']] < T[:, c['act_before']] - 0.05)
    res = dict(sim_time=round(float(t[-1]), 2), laps=float(T[-1, c['laps']]), done=bool(done),
               contact=bool(T[:, c['contact']].max() > 0) if len(T) else False,
               crash=bool(done and not (last or {}).get('success', False)),
               success=bool((last or {}).get('success', False)))
    # lap times (s wraps)
    wraps = np.where(np.diff(s) < -L / 2)[0]
    lt = np.diff(t[wraps]) if len(wraps) > 1 else []
    res['lap_times'] = [round(float(x), 2) for x in lt]
    res['t_GB'], res['t_TRAIL'], res['t_OT'] = [round(float(np.sum(mode == m) * dt), 2) for m in (0, 1, 2)]
    res['t_invalid'] = round(float(np.sum(mode < 0) * dt), 2)
    res['t_capped'] = round(float(np.sum(cap_on) * dt), 2)
    # contact classification at the first contact step
    ci = np.where(T[:, c['contact']] > 0)[0]
    if len(ci):
        i = max(ci[0] - 1, 0)
        g0 = gap[max(i - 3, 0)]
        res['contact_kind'] = 'rear-end (ours)' if (np.isfinite(g0) and g0 > 0 and abs(T[i, c['ego_d']] - T[i, c['o_d']]) < 0.25) else (
            'side' if np.isfinite(g0) and abs(g0) < 0.7 else ('hit from behind' if np.isfinite(g0) and g0 < 0 else 'other'))
        res['contact_s'] = round(float(s[i]), 1)
        res['contact_v'] = round(float(v[i]), 2)
    if res['crash'] and not len(ci):           # the last row is the simulator's auto-reset state: use the one before
        j = max(len(s) - 2, 0)
        res['wall_crash_s'] = round(float(s[j]), 1)
        res['wall_crash_mode'] = int(mode[j])
        res['wall_crash_v'] = round(float(v[j]), 2)
        res['wall_crash_vcap'] = None if not np.isfinite(T[j, c['v_cap']]) else round(float(T[j, c['v_cap']]), 2)
    ahead = np.isfinite(gap) & (gap > 0)
    res['min_gap_ahead'] = round(float(np.min(gap[ahead])), 2) if ahead.any() else None
    # (a) PHANTOM braking: cap below the policy's command while no real opponent is within 6 m ahead
    real_near = np.isfinite(gap) & (gap > -1.0) & (gap < 6.0)
    ph = cap_on & ~real_near
    ev = []
    i = 0
    while i < len(ph):
        if ph[i]:
            j = i
            while j + 1 < len(ph) and ph[j + 1]:
                j += 1
            drop = float(np.nanmax(T[i:j + 1, c['act_before']] - T[i:j + 1, c['act_after']]))
            vdrop = float(v[max(i - 1, 0)] - np.min(v[i:min(j + 20, len(v))]))
            ev.append(dict(s=round(float(s[i]), 1), dur=round(float((j - i + 1) * dt), 2), cmd_drop=round(drop, 2),
                           speed_drop=round(vdrop, 2), true_gap=None if not np.isfinite(gap[i]) else round(float(gap[i]), 1),
                           trk_gap=None if not np.isfinite(T[i, c['trk_gap']]) else round(float(T[i, c['trk_gap']]), 1),
                           trk_vs=None if not np.isfinite(T[i, c['trk_vs']]) else round(float(T[i, c['trk_vs']]), 2)))
            i = j + 1
        else:
            i += 1
    res['phantom_n'] = len(ev)
    res['phantom_t'] = round(float(np.sum(ph) * dt), 2)
    res['phantom_max_speed_drop'] = round(max([e['speed_drop'] for e in ev], default=0.0), 2)
    res['phantom_events'] = ev[:12]
    # false tracks: confirmed tracks while no opponent (solo) / non-GB time in solo
    if scenario == 'solo':
        res['solo_tracks_steps'] = int(np.sum(T[:, c['n_tracks']] > 0))
        res['solo_nonGB_t'] = round(float(np.sum(mode > 0) * dt), 2)
    # (b) first frames after a new target id
    fd = []
    ids = T[:, c['opp_id']]
    for oid in [x for x in np.unique(ids) if x >= 0][:6]:
        j = np.where(ids == oid)[0][:12]
        fd.append(dict(id=int(oid), s=round(float(s[j[0]]), 1), true_gap=[round(float(x), 1) for x in gap[j[::3]]],
                       trk_gap=[round(float(x), 1) for x in T[j[::3], c['trk_gap']]],
                       true_v=[round(float(x), 2) for x in ov[j[::3]]], trk_v=[round(float(x), 2) for x in T[j[::3], c['trk_vs']]],
                       v_cap=[None if not np.isfinite(x) else round(float(x), 2) for x in T[j[::3], c['v_cap']]],
                       ego_v=[round(float(x), 2) for x in v[j[::3]]]))
    res['first_det'] = fd
    # (c) approach on the upper straight with the opponent 0-10 m ahead
    m = (s >= UPPER[0]) & (s <= UPPER[1]) & np.isfinite(gap) & (gap > 0) & (gap < 10.0)
    if m.sum() > 8:
        cv = T[m, c['cmd_v']]
        vv = v[m]
        dcmd = np.diff(cv) / dt
        dv = np.diff(vv) / dt
        res['approach'] = dict(n=int(m.sum()), v_in=round(float(vv[0]), 2), v_min=round(float(vv.min()), 2),
                               cmd_decel_max=round(float(-dcmd.min()), 2) if len(dcmd) else 0.0,
                               speed_decel_max=round(float(-dv.min()), 2) if len(dv) else 0.0,
                               cmd_reversals=int(np.sum(np.diff(np.sign(np.round(dcmd, 1))) != 0)) if len(dcmd) > 2 else 0,
                               t_trail=round(float(np.sum(mode[m] == 1) * dt), 2), t_ot=round(float(np.sum(mode[m] == 2) * dt), 2))
    res['passes'] = int(np.sum(np.diff((np.isfinite(gap) & (gap < -1.0)).astype(int)) == 1)) if np.isfinite(gap).any() else 0
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--scenario', default='solo', choices=list(SCENARIOS))
    ap.add_argument('--runs', type=int, default=4)
    ap.add_argument('--laps', type=int, default=3)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--config', default=os.path.join(REPO, 'src/f1tenth_ros/f1tenth_stack/config/agent_preview_race161g_finL_vg.yaml'))
    ap.add_argument('--h2h_cfg', default='src/f1tenth_ros/f1tenth_stack/config/h2h_final_L.yaml')
    ap.add_argument('--set', nargs='*', default=[])
    ap.add_argument('--self_returns', type=float, default=0.0, help='share of scans with our box at 0.22-0.31 m, -130..-50 deg')
    ap.add_argument('--f_prior', type=float, default=0.0, help='filter prototype: new-track speed prior x plan speed')
    ap.add_argument('--f_capslew', type=float, default=0.0, help='filter prototype: cap fall limit [m/s^2] outside the RSS gap')
    ap.add_argument('--f_farconfirm', type=int, default=0, help='filter prototype: measurements needed for a track > 5 m ahead')
    ap.add_argument('--h2h_csv', action='store_true', help='also write the node\'s h2h CSV log')
    ap.add_argument('--out', default='/tmp/claude-1000/s/822700645467/scratchpad/h2hsim/out')
    ap.add_argument('--tag', default='t')
    a = ap.parse_args()
    run(a)


if __name__ == '__main__':
    main()
