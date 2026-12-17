#!/usr/bin/env python3
'''(12/17) h2h_away_keep: when the line steering may not take over from the policy, and when it is given back (r209)'''
import ast, os, types
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')).read()
fn = next(f for c in ast.parse(src).body if isinstance(c, ast.ClassDef) for f in c.body if getattr(f, 'name', '') == 'leadAway')
clk = types.SimpleNamespace(t=100.0)
ns = dict(time=types.SimpleNamespace(monotonic=lambda: clk.t), np=np); exec(compile(ast.Module([fn], []), 'away', 'exec'), ns)


def node(key='1.0,2.5', latch=False, age=0.0):
    return types.SimpleNamespace(h2h=types.SimpleNamespace(res=None), pps_latch=latch, pps_latch_t=clk.t - age, pps_ep_t0=clk.t - age, h2h_stopped=False,
                                 h2h_urgent=0, u=0, get_parameter=lambda k: types.SimpleNamespace(value=key),
                                 get_logger=lambda: types.SimpleNamespace(info=lambda *a, **k: None))


def step(n, vw=1.9, gap=5.9, vs=4.7, kind='dynamic', stopped=False, urg=0, last_urg=0):
    clk.t += 0.025
    n.odom_speed, n.h2h_stopped, n.h2h_urgent, n.h2hUrgency = vw, stopped, last_urg, lambda: urg
    n.h2h.res = dict(cap_by=None if gap == 'none' else dict(gap=gap, vs=vs, kind=kind))
    return bool(ns['leadAway'](n))


def one(node_kw={}, **kw):
    return step(node(**node_kw), **kw)


def seq(gaps, age=0.0, **kw):
    n = node(latch=True, age=age)
    return [step(n, gap=g, **kw) for g in gaps], n.pps_latch


up = [5.8, 5.87, 5.94]
n = node(latch=True); flap = []
for i in range(40):                          # the speed estimate alternates around + 1 m/s; the line steering takes over when it may
    a = step(n, gap=5.8 + 0.05 * i, vs=4.7 if i % 4 < 3 else 2.0)
    if not a and not n.pps_latch:
        n.pps_latch, n.pps_latch_t = True, clk.t
    flap.append(n.pps_latch)
changes = sum(x != y for x, y in zip(flap, flap[1:]))
n2 = node(latch=True); [step(n2, gap=g) for g in up]; n2.pps_latch, n2.pps_latch_t, n2.pps_ep_t0 = True, clk.t, clk.t; n2.away_gaps = []
again = [step(n2, gap=g) for g in up][-1]
T = [('s 17 case: the policy keeps the steering', one(), True), ('first scan, not classified yet', one(kind='new'), True),
     ('just taken over, the gap opens: given back on the 3rd scan', seq(up), ([False, False, True], False)),
     ('just taken over, the gap does not open: kept', seq([5.9, 5.9, 5.88]), ([False] * 3, True)),
     ('following for 1 s: unchanged', seq(up, age=1.0), ([False] * 3, True)),
     ('urgency 2 in this scan: not given back', seq(up, urg=2), ([False] * 3, True)), ('urgency 2 in the last scan', seq(up, last_urg=2), ([False] * 3, True)),
     ('gap < 2.5 m: not given back', seq([2.3, 2.35, 2.4]), ([False] * 3, True)), ('flapping estimate: one hand-back per episode', changes, 2),
     ('a new episode may hand back again', again, True),
     ('it brakes to our speed: take over', one(vs=2.0), False), ('close (2 m): take over', one(gap=2.0), False), ('static object', one(kind='static'), False),
     ('we creep', one(vw=0.5), False), ('H2H STOP', one(stopped=True), False), ('urgency 2', one(urg=2), False),
     ('speed unknown (None / nan / inf)', (one(vs=None), one(vs=float('nan')), one(vs=float('inf'))), (False, False, False)),
     ('gap or wheel speed unknown', (one(gap=None), one(vw=None)), (False, False)), ('no target', one(gap='none'), False), ('key off', one(dict(key='')), False)]
for n_, g, w in T:
    print('ok  ' if g == w else 'FAIL', n_, '' if g == w else (g, w))
print('ALL PASS' if all(g == w for _, g, w in T) else 'FAILED')
raise SystemExit(any(g != w for _, g, w in T))
