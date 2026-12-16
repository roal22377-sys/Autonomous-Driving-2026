#!/usr/bin/env python3
'''
(12/17 Codex r195 section 3) replay of the wheel-spike throttle shaping (utils/slip_shape.py, the node's code) on car logs.

  python tools/test_slip_shape.py [logs/run_1217_0240_extracted ...]     (default: 0130, 0236, 0240)

Inputs per command (/drive in the bag, joined to the node's ctl log by scan stamp): the raw /odom stream (header stamps, receive
time), the transmitted steering + speed, the command before the grip guard (gg_u, else node_v), the H2H station (ego_s) and mode.
Times are bag receive times (the node uses time.monotonic() at receive). Prints every trigger with its lap, the shaped commands,
the grip guard R cuts and VESC faults of the same pass. Expected (Codex r195): 0 triggers in the run-53 blocks 0130 / 0236,
triggers on 0240 L6/L7/L8/L9/L11 (L8 ~86 ms before fault 4).
'''
import glob, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'f1tenth'))
from utils.slip_shape import SlipShaper                      # noqa: E402


def load(d):
    O = pd.read_csv(d + '/odom.csv', usecols=['t', 'header.stamp', 'twist.twist.linear.x'])
    D = pd.read_csv(d + '/drive.csv', usecols=['t', 'header.stamp', 'drive.steering_angle', 'drive.speed'])
    C = pd.read_csv(glob.glob(d + '/ctl_*.csv')[0])
    H = pd.read_csv(glob.glob(d + '/h2h_*.csv')[0], usecols=['t', 'valid', 'ego_s', 'mode', 'v_cap'])
    S = pd.read_csv(d + '/sensors_core.csv', usecols=['t', 'state.fault_code'])
    D = D.rename(columns={'header.stamp': 'stamp', 'drive.steering_angle': 'steer', 'drive.speed': 'speed'}).sort_values('stamp')
    C = C.sort_values('t')
    keep = ['t', 'mono', 'wheel', 'node_v'] + [k for k in ('gg_u', 'gg_out', 'gg_why') if k in C.columns]
    M = pd.merge_asof(D, C[keep].rename(columns={'t': 'ct'}), left_on='stamp', right_on='ct', direction='nearest',
                      tolerance=2e-3)
    M = M[M.ct.notna()].reset_index(drop=True)
    Hv = H[H.valid > 0].sort_values('t')
    L_ = float(Hv.ego_s.max())                                # station wraps -> unwrapped station (laps = whole tracks)
    su = Hv.ego_s.values + L_ * np.r_[0, np.cumsum(np.diff(Hv.ego_s.values) < -0.5 * L_)]
    M['su'] = np.interp(M.stamp, Hv.t, su)
    M['s'] = np.mod(M.su, L_)
    Hm = H.sort_values('t')[['t', 'mode', 'v_cap']].rename(columns={'t': 'ht'})
    M = pd.merge_asof(M, Hm, left_on='stamp', right_on='ht', direction='backward')
    f = S[S['state.fault_code'] != 0]
    faults = f.t.values[np.r_[True, np.diff(f.t.values) > 0.5]] if len(f) else np.array([])
    return O.sort_values('t').reset_index(drop=True), M, faults


def replay(d, verbose=True):
    O, M, faults = load(d)
    sh = SlipShaper()
    oi, prev_sent, prev_mono, rows = 0, None, None, []
    ot, ost, ov = O.t.values, O['header.stamp'].values, O['twist.twist.linear.x'].values
    wr = M.t.values[1:][np.diff(np.floor(M.su.values / max(M.s.max(), 1e-3))) > 0]   # lap starts (station wraps)
    for r in M.itertuples(index=False):
        t = float(r.t)
        while oi < len(ot) and ot[oi] <= t:
            if np.isfinite(ov[oi]):
                sh.odom(ost[oi], ov[oi], ot[oi])
            oi += 1
        u = float(r.gg_u) if hasattr(r, 'gg_u') and r.gg_u == r.gg_u else float(r.node_v)
        dt = (float(r.mono) - prev_mono) if prev_mono is not None else 0.025
        clear = (r.mode == 'GB' or r.mode != r.mode) and not (r.v_cap == r.v_cap) and u > 0.05
        ep0 = sh.n_trig
        out, row = sh.step(t, float(r.s), u, float(r.wheel), prev_sent, dt, clear, chain=True)   # open loop (as Codex r195)
        if sh.n_trig > ep0:
            lap = int(np.searchsorted(wr, t))
            rows.append(dict(t=t, lap=lap, s=float(r.s), ep=dict(sh.ep), steps=[]))
        if row is not None and rows:
            rows[-1]['steps'].append((t, float(r.s), row['u'], row['out'], row['wheel'], float(r.speed)))
        sh.steer(t, float(r.steer))
        prev_sent, prev_mono = float(r.speed), float(r.mono)
    # grip guard R cuts per pass
    R = M[(M.get('gg_why', pd.Series(dtype=str)).astype(str).str.contains('R')) & (M.gg_out < M.gg_u - 1e-3)] \
        if 'gg_why' in M.columns else M.iloc[:0]
    if verbose:
        print(f'== {d}: commands {len(M)}, lap starts (bag t) {np.round(wr, 1).tolist()}, triggers {sh.n_trig}, shaped steps {sh.n_steps}, '
              f'VESC faults at bag t {np.round(faults, 2).tolist()}')
        for e in rows:
            t0 = e['t']
            rr = R[(R.t > t0 - 1.0) & (R.t < t0 + 2.0)]
            fl = [f for f in faults if t0 - 1.0 < f < t0 + 2.0]
            ep = e['ep']
            cut = max([a - b for _, _, a, b, _, _ in e['steps']] or [0.0])
            print(f"  L{e['lap']}: trigger t {t0:.2f} s {e['s']:.2f}: spike age {ep['spike_age'] * 1e3:.0f} ms (pre wheel "
                  f"{ep['pre_w']:.2f} +{ep['jump']:.2f}), steps {len(e['steps'])}, max cut {cut:.2f} m/s; first R cut "
                  f"{'-' if rr.empty else f'{(rr.t.iloc[0] - t0) * 1e3:+.0f} ms (s {rr.s.iloc[0]:.2f})'}"
                  f"{'' if not fl else f'; VESC fault {(fl[0] - t0) * 1e3:+.0f} ms'}")
            for (ts, ss, uu, oo, ww, _) in e['steps']:
                print(f'      +{(ts - t0) * 1e3:4.0f} ms s {ss:5.2f}: u {uu:.2f} -> {oo:.2f} (wheel {ww:.2f})')
    return sh, rows, R, faults, wr


def replay_all(ds):
    ok = True
    for d in ds:
        if not os.path.isdir(d):
            print(f'== {d}: not here (skipped)')
            continue
        sh, rows, R, faults, wr = replay(d)
        n5 = sum(1 for e in rows if len(wr) >= 5 and e['t'] < wr[4])
        print(f'   scored 5 laps (start -> 5th line crossing): {n5} trigger(s)')
        if '0130' in d or '0236' in d:                 # run 53: no shaping in its scored laps (0 lap change)
            ok &= n5 == 0
        if '0240' in d:                                # run 58: the fault-4 pass and both R crash passes trigger before them
            ok &= all(any(0.0 < f - e['t'] < 0.3 for e in rows) for f in faults)
            ok &= sum(1 for e in rows if not R[(R.t > e['t']) & (R.t < e['t'] + 0.6)].empty) >= 3
    print('REPLAY ' + ('PASS' if ok else 'FAIL'))
    return ok


def node_test():
    '''the node's slipInit / slipStep (AST-loaded from agent_node.py) on a synthetic hairpin exit: shadow leaves the command, on
    shapes it (policy units) and marks the step for the RMA history; not clear (H2H / restart / teleop) ends the episode'''
    import ast, time, types
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'f1tenth_ros', 'f1tenth_stack',
                            'f1tenth_stack', 'agent_node.py')).read()
    fns = {n.name: n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name in ('slipInit', 'slipStep')}
    ns = dict(time=time, np=np)
    for k in ('slipInit', 'slipStep'):
        mod = ast.Module(body=[fns[k]], type_ignores=[])
        exec(compile(ast.fix_missing_locations(mod), 'agent_node.py', 'exec'), ns)

    class Log:
        def __init__(self): self.lines = []
        def warn(self, m, **k): self.lines.append(m)
        error = warn

    def mk(mode):
        n = types.SimpleNamespace()
        prm = dict(slip_shape=mode, slip_shape_win='8.8:9.8:10.6')
        lg = Log()
        n.get_parameter = lambda k: types.SimpleNamespace(value=prm[k])
        n.get_logger = lambda: lg
        n.policy_to_car_speed = n.car_to_policy_speed = lambda v: v
        n.carpv = types.SimpleNamespace(hint=0, tp=types.SimpleNamespace(n=4200, ds=0.01))
        n.clear = True
        n.ruleClear = lambda *a: (n.clear, [] if n.clear else ['h2h'])
        for k in ('slipInit', 'slipStep'):
            setattr(n, k, types.MethodType(ns[k], n))
        n.slipInit()
        return n, lg

    ok = True
    for mode in (1, 2):
        n, lg = mk(mode)
        t0 = time.monotonic()
        S = n.slip
        S.steer(t0 - 0.2, 0.49)                       # full left lock 0.2 s ago
        S.odom(100.000, 1.50, t0 - 0.03)
        S.odom(100.020, 1.80, t0 - 0.01)              # +0.30 in 20 ms at 1.5 m/s: spike
        n.odom_speed, n.vs_sent, n.slip_row = 1.80, 2.40, None
        n.carpv.hint = 930                            # s 9.30
        act = [0.0, 2.60]
        n.slipStep(act, None, False, False, 0.0, 0.025)
        trig = S.n_trig == 1 and any('TRIGGER' in l for l in lg.lines)
        shaped = act[1] < 2.60 - 1e-3
        ok_m = trig and (shaped if mode == 2 else not shaped) and ((n.slip_row is not None) == (mode == 2))
        n.clear = False                               # H2H takes over: episode ends at once
        act2 = [0.0, 3.0]
        n.slipStep(act2, None, False, False, 0.0, 0.025)
        ok_m = ok_m and S.ep is None and act2[1] == 3.0
        print(f'node mode {mode}: trigger {trig}, command 2.60 -> {act[1]:.2f}, history mark {n.slip_row is not None}, '
              f'ends when not clear {S.ep is None}: {"OK" if ok_m else "FAIL"}')
        ok &= ok_m
    n, lg = mk(0)
    ok_off = n.slip is None
    print(f'node mode 0: no shaper object {ok_off}')
    return ok and ok_off


if __name__ == '__main__':
    ok_r = replay_all(sys.argv[1:] or ['logs/run_1217_0130_extracted', 'logs/run_1217_0236_extracted',
                                       'logs/run_1217_0240_extracted'])
    ok_n = node_test()
    print('ALL PASS' if ok_r and ok_n else 'FAIL')
