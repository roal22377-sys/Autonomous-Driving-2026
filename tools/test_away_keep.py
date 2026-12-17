#!/usr/bin/env python3
'''(12/17) h2h_away_keep: when the line steering may not take over from the policy'''
import ast, os, time, types
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')).read()
fn = next(f for c in ast.parse(src).body if isinstance(c, ast.ClassDef) for f in c.body if getattr(f, 'name', '') == 'leadAway')
ns = dict(time=time, np=np); exec(compile(ast.Module([fn], []), 'away', 'exec'), ns)


def run(key='1.0,2.5', vw=1.9, gap=5.9, vs=4.7, kind='dynamic', latch=False, age=0.0, stopped=False, urg=0):
    n = types.SimpleNamespace(h2h=types.SimpleNamespace(res=dict(cap_by=dict(gap=gap, vs=vs, kind=kind))), odom_speed=vw, pps_latch=latch, h2h_stopped=stopped, h2h_urgent=urg,
                              pps_latch_t=time.monotonic() - age, get_parameter=lambda k: types.SimpleNamespace(value=key),
                              get_logger=lambda: types.SimpleNamespace(info=lambda *a, **k: None))
    return bool(ns['leadAway'](n)), n.pps_latch


T = [('s 17 case: the policy keeps the steering', run(), (True, False)), ('first scan, not classified yet', run(kind='new'), (True, False)),
     ('taken over 0.1 s ago: given back', run(latch=True, age=0.1), (True, False)), ('following for 1 s: unchanged', run(latch=True, age=1.0), (False, True)),
     ('it brakes to our speed: take over', run(vs=2.0), (False, False)), ('close (2 m): take over', run(gap=2.0), (False, False)),
     ('static object: take over', run(kind='static'), (False, False)), ('we stand / creep: take over', run(vw=0.5), (False, False)),
     ('H2H STOP: take over', run(stopped=True), (False, False)), ('key off: as before', run(key=''), (False, False))]
for n_, g, w in T:
    print('ok  ' if g == w else 'FAIL', n_, g)
print('ALL PASS' if all(g == w for _, g, w in T) else 'FAILED')
raise SystemExit(any(g != w for _, g, w in T))
