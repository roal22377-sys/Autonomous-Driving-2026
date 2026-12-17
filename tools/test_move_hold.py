#!/usr/bin/env python3
'''(12/17 r208 2) h2h_move_hold: a followed leader that becomes a 'new' track while the planner cap falls; at urgency 2 the cap must not be held'''
import ast, os, time, types
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/')
fn = next(f for c in ast.parse(open(D + 'f1tenth_stack/agent_node.py').read()).body if isinstance(c, ast.ClassDef) for f in c.body
          if getattr(f, 'name', '') == 'h2hClamp')
ns = dict(time=time); exec(compile(ast.Module([fn], []), 'clamp', 'exec'), ns)
P = yaml.safe_load(open(D + 'config/agent_preview_race675g_finL_vgm_h2h_fastrel_b94.yaml'))['agent_node']['ros__parameters']


def limit(urg, cap=1.5, prev=4.5, gap=2.5):
    '''the node's limit one cycle (40 ms) after a followed leader (limit prev) turned into a 'new' track at 0.9 m/s'''
    log = types.SimpleNamespace(warn=print, info=print, error=lambda *a, **k: (_ for _ in ()).throw(AssertionError(a)), warning=print)
    h = types.SimpleNamespace(active=True, v_cap=cap, follow_on=False, res=dict(mode='GB', cap_by=dict(gap=gap, vs=0.9, kind='new', d=0.0)), sp=None,
                              write_log=lambda *a: None)
    now = time.monotonic()
    n = types.SimpleNamespace(h2h=h, h2hUrgency=lambda: urg, get_parameter=lambda k: types.SimpleNamespace(value=P.get(k)), get_logger=lambda: log,
                              car_to_policy_speed=lambda v: v, policy_to_car_speed=lambda v: v, h2h_vc_prev=prev, h2h_vc_t=now - 0.04, h2h_follow_t=now - 0.04,
                              h2hMidHold=lambda *a: None, followSmooth=lambda *a: None, h2hRamp=lambda c, cut: cut, odom_speed=4.6, kick_cfg=None,
                              trailCeiling=lambda *a: None)
    ns['h2hClamp'](n, [0.0, 6.0], False, [0.0, 1.0])
    return n.h2h_vc


a, b = limit(1), limit(2)
ok = 4.3 < a < 4.5 and b == 1.5
print(f'limit after 40 ms, planner cap 1.5: urgency 1 {a:.2f} (held, as before), urgency 2 {b:.2f} m/s', 'ALL PASS' if ok else 'FAIL')
raise SystemExit(not ok)
