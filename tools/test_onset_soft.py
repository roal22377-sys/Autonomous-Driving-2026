#!/usr/bin/env python3
'''(12/17) h2h_onset_soft: the replay of car 1045 t 339.9 (VESC fault 4) and the cases where the key must do nothing'''
import ast, os, sys, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')).read()
fn = next(f for c in ast.parse(src).body if isinstance(c, ast.ClassDef) for f in c.body if getattr(f, 'name', '') == 'h2hOnset')
ns = {}; exec(compile(ast.Module([fn], []), 'onset', 'exec'), ns)
bad = 0


def run(seq, urg=1, teleop=False, cfg=(0.3, 2, 2, 2.0), gap=4.3):
    '''seq: (wheel, wanted, limit or None, command after the H2H cut); 27 ms per cycle -> commands sent'''
    n = types.SimpleNamespace(on_cfg=cfg, prev_speed_cmd=None, h2h_urgent=urg, car_to_policy_speed=lambda v: v, h2h=types.SimpleNamespace(res=dict(cap_by=None if gap is None else dict(gap=gap))),
                              get_logger=lambda: types.SimpleNamespace(info=lambda *a, **k: None))
    out = []
    for i, (w, want, vc, cut) in enumerate(seq):
        n.odom_speed, n.on_want, act = w, want, [0.0, cut]
        ns['h2hOnset'](n, act, vc, teleop, 100.0 + 0.027 * i)
        n.prev_speed_cmd = act[1]; out.append(round(act[1], 3))
    return out


def check(name, ok, info=''):
    global bad
    bad += not ok
    print(('ok  ' if ok else 'FAIL'), name, info)


car = [(3.59, 5.68, None, 4.57), (4.15, 6.2, None, 4.87), (4.53, 6.10, 3.69, 3.69), (4.85, 4.59, 3.62, 3.62), (4.40, 4.06, 3.61, 3.61), (3.76, 4.0, 3.55, 3.55)]
o = run(car); check('car 1045 t 339.9: 4.87 -> 4.23 -> 4.23 -> as before', o == [4.57, 4.87, 4.23, 4.23, 3.61, 3.55], o)
raw = [q[3] for q in car]
check('urgency 2: unchanged (the car event was level 2: only with the third value 3 it is softened)', run(car, urg=2) == raw)
check('urgency 2 with level 3: softened', run(car, urg=2, cfg=(0.3, 2, 3, 2.0)) == o)
check('gap 1.9 m / no measured gap: unchanged', run(car, gap=1.9) == raw and run(car, gap=None) == raw)
check('keyboard: unchanged', run(car, teleop=True) == raw)
brk = [(5.0, 4.5, None, 4.6), (4.8, 4.2, 3.0, 3.0), (4.6, 4.0, 2.9, 2.9)]
check('already braking (command below the wheels): unchanged', run(brk) == [q[3] for q in brk])
solo = [(7.0, 7.5, None, 7.5), (7.1, 4.0, None, 4.0), (6.5, 3.5, None, 3.5)]
check('solo (no limit): unchanged', run(solo) == [q[3] for q in solo])
oth = [(4.0, 6.0, None, 4.8), (4.2, 6.0, 3.6, 2.5), (4.2, 6.0, 3.6, 2.4)]
check('another stage below the limit: unchanged', run(oth) == [q[3] for q in oth])
o = run([(4.0, 6, None, 4.8), (4.2, 6, 3.6, 3.6), (4.2, 6, 3.6, 3.6), (4.1, 6, None, 4.0), (4.1, 6, 3.5, 3.5)])
check('a one-cycle gap in the limit starts no new onset', o[-1] == 3.5, o)
o = run([(4.0, 6, None, 4.8), (4.2, 3.75, 3.6, 3.6)]); check('never above what the policy wants', o[-1] == 3.75, o)
check('sim on4 run 5: seen at 2.6 m at 4.5 m/s: unchanged', run(car, urg=2, cfg=(0.3, 2, 3, 2.0), gap=2.6) == raw)
print('ALL PASS' if not bad else f'{bad} FAILED'); sys.exit(bad > 0)
