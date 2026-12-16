#!/usr/bin/env python3
'''
(12/16) Localization / command RATE of agent_node on a slow computer, on the PC, from a recorded drive.

The car's Jetson runs the node about 10-15 x slower than this PC, in ONE Python process (one GIL). Instead of slowing the PC down, the
recorded scans are fed --speed times faster than real time: the node then has the same number of CPU cycles per scan as on the car.
Everything that depends on time is scaled with it: the node's clock and sleeps, the GIL switch interval (5 ms on the car) and the
detection process (H2H_PROC_SCALE). Scans that arrive while the callback is busy are dropped (QoS depth 1), as on the car.
Choose --speed so that the H2H-off config gives the rate measured on the car (12/16 run 1335: 34.8 Hz while driving), then compare configs.

    taskset -c 2-4 python3 tools/loc_rate_bench.py logs/run_1216_1335_extracted --t0 60 --t1 110 --click 61 --speed 12 --config A.yaml B.yaml
'''
import argparse
import array
import importlib.util
import json
import os
import subprocess
import sys
import time

import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Scan:
    '''sensor_msgs/LaserScan as generated for Foxy: `ranges` is an array('f'); assigning a list type-checks every element'''
    __slots__ = ('header', 'angle_min', 'angle_increment', 'range_min', 'range_max', '_ranges')

    @property
    def ranges(self):
        return self._ranges

    @ranges.setter
    def ranges(self, v):
        if isinstance(v, array.array):
            assert v.typecode == 'f'
            self._ranges = v
            return
        assert all(isinstance(q, float) for q in v) and True
        self._ranges = array.array('f', v)


def one(a):
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    import agent_replay as AR
    import pandas as pd
    from ruamel.yaml import YAML
    F = a.speed
    params = dict(YAML().load(open(a.config[0]))['agent_node']['ros__parameters'])
    for kv in a.set:
        k, v = kv.split('=', 1)
        o = params.get(k)
        params[k] = (v.lower() in ('1', 'true')) if isinstance(o, bool) or v.lower() in ('true', 'false') else (
            type(o)(v) if o is not None and not isinstance(o, str) else v)
    if not params.get('h2h_log') and params.get('h2h_mode'):          # same log work as on the car, not into logs/
        params['h2h_log'] = os.path.join(os.environ.get('TMPDIR', '/tmp'), f'bench_h2h_{os.getpid()}.csv')
    os.chdir(REPO)
    os.environ['H2H_PROC_SCALE'] = str(F)
    AR.install_ros_stubs()
    AR._Node.PARAMS = params
    spec = importlib.util.spec_from_file_location('agent_node', AR.NODE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.TELEOP_HOLD = -1.0
    W0 = [time.perf_counter(), 0.0]

    class Clock:                            # log time = t0 + F x wall time
        def monotonic(self):
            return W0[1] + (time.perf_counter() - W0[0]) * F

        def sleep(self, s):
            time.sleep(max(s, 0.0) / F)

        def __getattr__(self, k):
            return getattr(time, k)
    clock = Clock()
    mod.time = clock
    node = mod.AgentNode()
    sys.setswitchinterval(a.switch / F)
    cpu = {}

    def wrap(obj, name, key):
        fn = getattr(obj, name)

        def g(*q, **k):
            c, w = time.thread_time(), time.perf_counter()
            try:
                return fn(*q, **k)
            finally:
                s = cpu.setdefault(key, [0, 0.0, 0.0])
                s[0] += 1
                s[1] += time.thread_time() - c
                s[2] += time.perf_counter() - w
        setattr(obj, name, g)
    wrap(node.carpv, 'loc_step', 'PF step (own thread)')
    if node.h2h is not None:
        wrap(node.h2h, 'detect', 'H2H detect')
        wrap(node.h2h, 'step', ' H2H step (tracking, state machine)')
        wrap(node.h2h, 'write_log', ' H2H write_log')
        wrap(node, 'h2hClamp', ' H2H clamp + log')
    z = np.load(f'{a.log}/scan.npz')
    R, ts = z['ranges'].astype(np.float32), z['t']
    d = pd.read_csv(f'{a.log}/driving.csv')
    d = d[np.isfinite(d['x']) & np.isfinite(d['y']) & np.isfinite(d['yaw'])]
    m = (ts >= max(a.t0, d['t'].min())) & (ts <= min(a.t1, d['t'].max()))
    R, ts = R[m], ts[m]
    td, yaw = d['t'].values, np.unwrap(d['yaw'].values)
    sp = d['odom_speed'].values
    NS = AR.types.SimpleNamespace
    odom_cb, scan_cb = node.subs[params.get('odom_topic', 'odom')], node.subs[params.get('scan_topic', 'scan')]

    def odom(t):
        th = float(np.interp(t, td, yaw))
        odom_cb(NS(pose=NS(pose=NS(position=NS(x=float(np.interp(t, td, d['x'].values)), y=float(np.interp(t, td, d['y'].values)), z=0.0),
                                   orientation=NS(x=0.0, y=0.0, z=np.sin(th / 2), w=np.cos(th / 2)))),
                   twist=NS(twist=NS(linear=NS(x=float(np.interp(t, td, sp)))))))

    def scan(k, stamp):
        s = Scan()
        s.header, s.angle_min, s.angle_increment = NS(stamp=float(stamp), frame_id='laser'), float(z['angle_min']), float(z['angle_increment'])
        s.range_min, s.range_max = 0.02, 10.0
        rr = R[k].copy()
        rr[~np.isfinite(rr)] = np.inf
        s._ranges = array.array('f', rr.tobytes())
        return s
    # start: click, then real-time standing scans until localized
    v = d[(d['loc_valid'] == 1) & np.isfinite(d['loc_x'])]
    r = v.iloc[int(np.argmin(np.abs(v['t'].values - ts[0])))]
    k0 = int(np.argmin(np.abs(ts - float(r['t']))))
    W0[0], W0[1] = time.perf_counter(), float(ts[k0])
    odom(ts[k0])
    node.subs['initialpose'](NS(header=NS(frame_id='replay_click', stamp=0.0), pose=NS(pose=NS(
        position=NS(x=float(r['loc_x']), y=float(r['loc_y']), z=0.0),
        orientation=NS(x=0.0, y=0.0, z=float(np.sin(r['loc_yaw'] / 2)), w=float(np.cos(r['loc_yaw'] / 2)))))))
    t_w = time.perf_counter()
    while time.perf_counter() - t_w < 8.0 and not getattr(node.carpv, 'was_valid', False):
        W0[0] = time.perf_counter()
        odom(ts[k0])
        scan_cb(scan(k0, ts[k0]))
        time.sleep(0.02)
    if not getattr(node.carpv, 'was_valid', False):
        raise SystemExit('not localized at the start: choose another --t0')
    cpu.clear()
    lp0 = len(node.pubs['loc_pose'].msgs)
    drv = node.pubs[params.get('drive_topic', 'drive')].msgs
    W0[0], W0[1] = time.perf_counter(), float(ts[k0])
    k, kk, cb_cpu, cb_wall, used = k0, k0, 0.0, 0.0, 0
    prof = None
    if os.environ.get('BENCH_PROF'):                              # cProfile of the scan callback (main thread)
        import cProfile
        prof = cProfile.Profile()
    while True:
        now = clock.monotonic()
        if now > ts[-1]:
            break
        kk = int(np.searchsorted(ts, now, 'right')) - 1
        if kk <= k:
            time.sleep(0.0002)
            continue
        k = kk                                                    # the newest scan only
        odom(now)
        s = scan(k, ts[k])
        c, w = time.thread_time(), time.perf_counter()
        if prof is not None:
            prof.enable()
        scan_cb(s)
        if prof is not None:
            prof.disable()
        if a.ros_ms > 0:
            e_ = time.thread_time() + a.ros_ms * 1e-3 / F
            while time.thread_time() < e_:
                for _ in range(50):
                    pass
        cb_cpu += time.thread_time() - c
        cb_wall += time.perf_counter() - w
        used += 1
    T = float(ts[-1] - ts[k0])
    lp = node.pubs['loc_pose'].msgs[lp0:]
    ok = np.array([q.header.frame_id == 'map' for q in lp])
    tt = np.array([float(q.header.stamp) for q in lp])
    xy = np.array([(q.pose.position.x, q.pose.position.y, 2 * np.arctan2(q.pose.orientation.z, q.pose.orientation.w)) for q in lp])
    out = dict(config=os.path.basename(a.config[0]), set=a.set, scans_hz=round((len(ts) - k0) / T, 1), command_hz=round(used / T, 1),
               pf_hz=round(cpu.get('PF step (own thread)', [0])[0] / T, 1), valid=round(float(ok.mean()), 3) if len(ok) else 0.0,
               cb_ms_car=round(cb_wall / used * 1e3 * F, 1), cb_cpu_ms_car=round(cb_cpu / used * 1e3 * F, 1),
               parts={k_.strip(): dict(hz=round(v_[0] / T, 1), cpu_ms_car=round(v_[1] / v_[0] * 1e3 * F, 2), wall_ms_car=round(v_[2] / v_[0] * 1e3 * F, 2))
                      for k_, v_ in cpu.items()})
    if len(tt) > 5:
        dy = np.abs((np.diff(xy[:, 2]) + np.pi) % (2 * np.pi) - np.pi)
        dtt = np.diff(tt)
        vv = np.interp(tt[1:], td, sp)
        lim = np.minimum(6.0 / np.maximum(vv, 1.5) * 1.3, 4.5) * dtt
        g = ok[1:] & ok[:-1] & (dtt < 0.15) & (vv > 1.5)
        out['yaw_jumps_per_s'] = round(float(((dy - lim)[g] > 0.2).sum() / max(dtt[g].sum(), 1e-6)), 2)
    if node.h2h is not None:
        out['h2h'] = dict(detections_hz=round(getattr(node.h2h, 'n_results', node.h2h.stats['det']) / T, 1), used_hz=round(node.h2h.stats['det'] / T, 1),
                          modes=dict(node.h2h.stats['modes']), caps=int(getattr(node, 'bench_caps', 0)))
    if os.environ.get('BENCH_DUMP'):                              # poses: t (scan), x, y, yaw, valid
        np.save(os.environ['BENCH_DUMP'], np.column_stack([tt, xy, ok]))
    print('BENCH ' + json.dumps(out), flush=True)
    if prof is not None:
        import pstats
        print('PROF', used, 'callbacks')
        pstats.Stats(prof).dump_stats(os.environ['BENCH_PROF'])
    if node.h2h is not None:
        node.h2h.close()
    sys.stdout.flush()
    os._exit(0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('log')
    ap.add_argument('--config', nargs='+', required=True)
    ap.add_argument('--set', nargs='*', default=[])
    ap.add_argument('--t0', type=float, default=60.0)
    ap.add_argument('--t1', type=float, default=110.0)
    ap.add_argument('--speed', type=float, default=12.0)
    ap.add_argument('--switch', type=float, default=0.005, help='GIL switch interval of the car [s]')
    ap.add_argument('--ros_ms', type=float, default=0.0, help='extra pure-Python time per scan on the main thread [ms on the car]: rclpy executor, message '
                    'conversion and publishing, which the stand-ins here do not have')
    ap.add_argument('--repeat', type=int, default=1)
    a = ap.parse_args()
    if len(a.config) == 1 and a.repeat == 1:
        one(a)
    for c in a.config:
        for _ in range(a.repeat):
            p = subprocess.run([sys.executable, __file__, a.log, '--config', c, '--t0', str(a.t0), '--t1', str(a.t1), '--speed', str(a.speed),
                                '--switch', str(a.switch), '--ros_ms', str(a.ros_ms)] + (['--set'] + a.set if a.set else []), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
            o = [l for l in p.stdout.splitlines() if l.startswith('BENCH ')]
            print(o[0] if o else p.stdout[-1500:], flush=True)
