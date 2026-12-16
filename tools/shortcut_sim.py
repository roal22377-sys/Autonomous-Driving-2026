#!/usr/bin/env python3
'''
(12/16 night) SHORTCUT closed-loop test of the REAL car stack (agent_node.py + PF + passage controller) in the car-physics
simulator, built on tools/agent_sim_h2h.py (its simulator child process and node loader; solo, no opponent).

Each run: the car stands at s0 on the course line (optionally offset d [m] / yaw [deg]), the team clicks the true pose, the node
localizes, then it drives N laps (or until a crash / stuck). Per run it reports what the shortcut decision needs:
  total      time from the release to N completed laps (standing start), lap times (line crossings of s0)
  passage    time from s_a to s_b of the shortcut line (default 28.0 -> 33.6: branch -> rejoin with the long line) per pass
  handover   speed when the controller starts steering (window start) and at the branch (s 28.0)
  clearance  smallest body-to-wall distance [m] (0.60 x 0.30 m footprint of the simulator, the WORLD walls of SIM_TRACK) in
             the passage, per pass
  align      scan-to-map alignment accepted / tried while the controller pose was computed
  crash      wall contact / stuck (< 0.1 m/s for 3 s after the release) with its s

    SIM_TRACK=<world npz> python tools/shortcut_sim.py --config CFG [--set k=v ...] --runs 8 --laps 5 --seed 11
        [--s0 0.0[,19.85]] [--d 0.0] [--dyaw 0.0] [--pfnoise xy_m,yaw_deg] [--tag T] [--out DIR]

--s0 list is cycled over the runs; --pfnoise adds an AR(1) correlated + white error (each sigma) to the PF pose the node uses
(preview AND the passage controller's starting pose, which the scan alignment then corrects).
'''
import argparse
import json
import math
import os
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'tools'))
import agent_sim_h2h as AS   # noqa: E402


def world_edt(track):
    from scipy.ndimage import distance_transform_edt
    z = np.load(track)
    occ = np.asarray(z['occupancy'])
    res = float(z['resolution'])
    return distance_transform_edt(occ > 128) * res, np.asarray(z['origin'], float)[:2], res


def body_clear(edt, org, res, x, y, yaw, rect):
    rr, fr, hw = rect
    u = np.linspace(-rr, fr, 9)
    v = np.linspace(-hw, hw, 5)
    U, V = np.meshgrid(u, v)
    edge = (np.abs(U) >= rr - 1e-9) | (U >= fr - 1e-9) | (np.abs(V) >= hw - 1e-9)
    U, V = U[edge], V[edge]
    c, s = math.cos(yaw), math.sin(yaw)
    px, py = x + c * U - s * V, y + s * U + c * V
    j = np.clip(((px - org[0]) / res).astype(int), 0, edt.shape[1] - 1)
    i = np.clip(((py - org[1]) / res).astype(int), 0, edt.shape[0] - 1)
    return float(edt[i, j].min())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--config', required=True)
    ap.add_argument('--set', nargs='*', default=[])
    ap.add_argument('--runs', type=int, default=8)
    ap.add_argument('--laps', type=int, default=5)
    ap.add_argument('--seed', type=int, default=11)
    ap.add_argument('--s0', default='0.0')
    ap.add_argument('--d', type=float, default=0.0)
    ap.add_argument('--dyaw', type=float, default=0.0)
    ap.add_argument('--pfnoise', default='')
    ap.add_argument('--pass_s', default='28.0,33.6')
    ap.add_argument('--max_t', type=float, default=0.0, help='episode time limit [s] (default laps x 14 + 10)')
    ap.add_argument('--out', default='/tmp/claude-1000/s/822700645467/scratchpad/sc/out')
    ap.add_argument('--tag', default='t')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.environ.setdefault('SIM_PHYS', 'car')
    AR, mod, clock, params = AS.load_node(a.config, a.set, None, 'none')
    import multiprocessing as mp
    ctx = mp.get_context('spawn')
    pa, pb = ctx.Pipe()
    proc = ctx.Process(target=AS.sim_worker, args=(pb, 'solo', a.seed, a.laps + 2), daemon=True)
    proc.start()
    info0 = pa.recv()
    dt, L = info0['dt'], info0['L']
    vmid, vhalf = (info0['max_speed'] + info0['min_speed']) / 2.0, (info0['max_speed'] - info0['min_speed']) / 2.0
    edt, org, res_ = world_edt(AS.TRACK)
    car_ang = AS.CAR_A0 + np.arange(AS.CAR_N) * AS.CAR_INC
    LXO = 0.17 - float(params.get('laser_x', 0.13))
    s0s = [float(q) for q in a.s0.split(',')]
    sa, sb = (float(q) for q in a.pass_s.split(','))
    pcw = [tuple(float(q) for q in p.split(':')) for p in str(params.get('passage_ctrl') or '').split(';') if p.strip()]
    pfn = [float(q) for q in a.pfnoise.split(',')] if a.pfnoise else None
    results = []
    for r in range(a.runs):
        rng = np.random.default_rng(a.seed * 1000 + r)
        node = mod.AgentNode()
        odom_cb = node.subs.get('odom') or node.subs.get(params.get('odom_topic', 'odom'))
        scan_cb = node.subs[params.get('scan_topic', 'scan')]
        drive_pub = node.pubs[params.get('drive_topic', 'drive')]
        noise = dict(c=np.zeros(3))
        if pfn is not None:                              # PF pose error: AR(1) (tau ~0.5 s) + white, sigma each
            orig_ffp = node.carpv.features_from_pose

            def ffp(pose, valid, info, cap, _o=orig_ffp):
                if pose is not None:
                    sx, sy = pfn[0], math.radians(pfn[1])
                    al = 0.95
                    noise['c'] = al * noise['c'] + math.sqrt(1 - al * al) * rng.normal(0, 1, 3) * np.array([sx, sx, sy])
                    e = noise['c'] + rng.normal(0, 1, 3) * np.array([sx, sx, sy])
                    pose = np.asarray(pose, float).copy()
                    pose[:3] = pose[:3] + e
                return _o(pose, valid, info, cap)
            node.carpv.features_from_pose = ffp
        Odom = AR._msg(pose=AR._msg(pose=AR._msg(position=AR._msg(x=0.0, y=0.0, z=0.0), orientation=AR._msg(x=0.0, y=0.0, z=0.0, w=1.0))),
                       twist=AR._msg(twist=AR._msg(linear=AR._msg(x=0.0))))
        Scan = AR._msg(header=AR._msg(stamp=0.0), ranges=None, angle_min=float(AS.CAR_A0), angle_increment=float(AS.CAR_INC), range_max=30.0)

        def feed(st, t):
            clock.now, clock.t_call = float(t), time.perf_counter()
            o = Odom()
            bx, by = st['x'] + LXO * math.cos(st['yaw']), st['y'] + LXO * math.sin(st['yaw'])
            o.pose.pose.position.x, o.pose.pose.position.y = bx, by
            o.pose.pose.orientation.z, o.pose.pose.orientation.w = math.sin(st['yaw'] / 2), math.cos(st['yaw'] / 2)
            o.twist.twist.linear.x = float(st.get('vo', st['v']))
            odom_cb(o)
            sim_ang = st['beam0'] + np.arange(len(st['scan'])) * st['inc']
            j = np.clip(np.round((car_ang - sim_ang[0]) / st['inc']).astype(int), 0, len(sim_ang) - 1)
            rr = st['scan'][j].astype(float) + rng.normal(0.0, 0.01, AS.CAR_N)
            rr[rr > 10.0] = np.inf
            rr[rng.random(AS.CAR_N) < 0.003] = np.inf
            s = Scan()
            s.header.stamp = float(t)
            s.ranges = list(rr)
            n0 = len(drive_pub.msgs)
            scan_cb(s)
            return drive_pub.msgs[-1] if len(drive_pub.msgs) > n0 else None

        s0 = s0s[r % len(s0s)]
        pa.send(dict(cmd='reset_at', s=s0, d=a.d, dyaw_deg=a.dyaw, reseed=a.seed * 1000 + r))
        st = pa.recv()
        t = 0.0
        feed(st, t)
        click = AR._msg(header=AR._msg(frame_id='sim_click'), pose=AR._msg(pose=AR._msg(
            position=AR._msg(x=st['x'] + LXO * math.cos(st['yaw']), y=st['y'] + LXO * math.sin(st['yaw']), z=0.0),
            orientation=AR._msg(x=0.0, y=0.0, z=math.sin(st['yaw'] / 2), w=math.cos(st['yaw'] / 2)))))()
        node.subs['initialpose'](click)
        w0 = time.perf_counter()
        d = None
        while time.perf_counter() - w0 < 30.0:
            t += dt
            d = feed(st, t)
            if d is not None:
                break
            time.sleep(0.02)
        if d is None:
            results.append(dict(run=r, s0=s0, error='no localization in 30 s'))
            print(f'[{a.tag} run {r}] no localization', flush=True)
            continue
        pa.send(dict(cmd='go'))
        pa.recv()
        steer_cmd, speed_cmd = 0.0, 0.0
        t_start, wall0 = t, time.perf_counter()
        prog, s_prev = 0.0, float(st['s'])
        tr = []
        crash = stuck = False
        crash_s = None
        slow_t = 0.0
        max_t = a.max_t or (a.laps * 14.0 + 10.0)
        al_try = al_ok = 0
        last_dbg = None
        while (t - t_start) < max_t:
            if params.get('loc_async'):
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
            ds_ = float(st['s']) - s_prev
            ds_ = (ds_ + L / 2) % L - L / 2
            s_prev = float(st['s'])
            if st['done'] and not st['success']:
                crash = True
                crash_s = round(float(tr[-1][5]) if tr else float(st['s']), 2)
                break
            prog += ds_
            dbg = getattr(node, 'pc_dbg', None)
            if isinstance(dbg, dict) and dbg is not last_dbg and 'okA' in dbg:
                al_try += 1
                al_ok += int(dbg['okA'] > 0)
            last_dbg = dbg
            cl = body_clear(edt, org, res_, st['x'], st['y'], st['yaw'], st['rect'])
            tr.append((t - t_start, st['x'], st['y'], st['yaw'], st['v'], float(st['s']), prog, speed_cmd, steer_cmd, cl,
                       float(bool(getattr(node, 'pc_steer_on', False))), float(bool(getattr(node.carpv, 'was_valid', False))),
                       int(st['contact'])))
            if st['contact']:
                crash = True
                crash_s = round(float(st['s']), 2)
                break
            slow_t = slow_t + dt if (st['v'] < 0.1 and t - t_start > 3.0) else 0.0
            if slow_t > 3.0:
                stuck = True
                crash_s = round(float(st['s']), 2)
                break
            if prog >= a.laps * L - 1e-6:
                break
            d = feed(st, t)
        T = np.array(tr, float)
        res = dict(run=r, s0=s0, crash=crash, stuck=stuck, crash_s=crash_s, laps_done=round(float(prog / L), 2) if len(T) else 0.0,
                   rect=[round(float(q), 4) for q in st['rect']])
        if len(T):
            tt, P, sv, vv, cl, eng = T[:, 0], T[:, 6], T[:, 5], T[:, 4], T[:, 9], T[:, 10]
            done = prog >= a.laps * L - 1e-6 and not crash and not stuck
            res['complete'] = bool(done)
            if done:
                res['total'] = round(float(tt[-1]), 3)
            cross = [float(np.interp(k * L, P, tt)) for k in range(1, a.laps + 1) if P[-1] >= k * L]
            res['lap_times'] = [round(x, 3) for x in np.diff([0.0] + cross)]
            # passes through the passage: progress crossing (sa - s0) and (sb - s0) modulo L
            passes = []
            for k in range(-1, a.laps + 1):
                pA, pB = k * L + ((sa - s0) % L), k * L + ((sb - s0) % L)
                if pB < pA:
                    pB += L
                if pA < 0 or P[-1] < pA:
                    continue
                m = (P >= pA) & (P <= pB)
                rec = dict(k=k, v_at_a=round(float(np.interp(pA, P, vv)), 2))
                if pcw:
                    pw = k * L + ((pcw[0][0] - s0) % L)
                    if pw > pA:
                        pw -= L
                    if 0 <= pw <= P[-1]:
                        rec['v_at_win'] = round(float(np.interp(pw, P, vv)), 2)
                    i_on = np.where((eng > 0.5) & (P >= pw - 1.0) & (P <= pB))[0]
                    if len(i_on):
                        rec['v_handover'] = round(float(vv[i_on[0]]), 2)
                        rec['s_handover'] = round(float(sv[i_on[0]]), 2)
                if m.any():
                    rec['min_clear'] = round(float(cl[m].min()), 3)
                    rec['s_min_clear'] = round(float(sv[m][np.argmin(cl[m])]), 2)
                if P[-1] >= pB:
                    rec['t_pass'] = round(float(np.interp(pB, P, tt) - np.interp(pA, P, tt)), 3)
                passes.append(rec)
            res['passes'] = passes
            mc = [p['min_clear'] for p in passes if 'min_clear' in p]
            res['min_clear_passage'] = round(min(mc), 3) if mc else None
            res['min_clear_lap'] = round(float(cl.min()), 3)
            res['s_min_clear_lap'] = round(float(sv[np.argmin(cl)]), 2)
            res['align'] = [al_ok, al_try]
            res['loc_valid'] = round(float(T[:, 11].mean()), 3)
        results.append(res)
        np.save(os.path.join(a.out, f'{a.tag}_run{r}.npy'), T)
        short = {k: v for k, v in res.items() if k != 'passes'}
        tp = [p.get('t_pass') for p in res.get('passes', []) if p.get('t_pass') is not None]
        hv = [p.get('v_handover') for p in res.get('passes', []) if p.get('v_handover') is not None]
        print(f'[{a.tag} run {r}] {short} t_pass {tp} v_handover {hv}', flush=True)
    pa.send(dict(cmd='quit'))
    pa.recv()
    proc.join(5)
    json.dump(dict(config=a.config, set=a.set, track=AS.TRACK, phys=os.environ.get('SIM_PHYS'), seed=a.seed, s0=a.s0, d=a.d,
                   dyaw=a.dyaw, pfnoise=a.pfnoise, results=results), open(os.path.join(a.out, f'{a.tag}.json'), 'w'), indent=1,
              default=float)
    ok = [x for x in results if x.get('complete')]
    tot = [x['total'] for x in ok]
    print(f'== {a.tag}: complete {len(ok)}/{len(results)}, crashes {sum(bool(x.get("crash")) for x in results)}, stuck '
          f'{sum(bool(x.get("stuck")) for x in results)}, total mean {np.mean(tot) if tot else float("nan"):.2f} s', flush=True)


if __name__ == '__main__':
    main()
