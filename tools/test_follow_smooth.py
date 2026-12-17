"""(12/17 r83) unit test + open-loop replay of the node's follow smoothing / quick go (agent_node.followSmooth).
usage: ~/venv/f1tenth/bin/python tools/test_follow_smooth.py [logs/run_..._extracted]   (default: car 0853 if present)"""
import ast, glob, os, sys, time, types
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = open(os.path.join(ROOT, 'src/f1tenth_ros/f1tenth_stack/f1tenth_stack/agent_node.py')).read()
FN = {}
for c in ast.parse(SRC).body:
    if isinstance(c, ast.ClassDef):
        for f in c.body:
            if isinstance(f, ast.FunctionDef) and f.name in ('followSmooth', 'awayRelease'):
                ns = dict(np=np, time=time)
                exec(compile(ast.Module([f], []), 'agent_node', 'exec'), ns)
                FN[f.name] = ns[f.name]

SM, QG = '0.5,3.0,3.0,0.8,0.3', '0.3,0.10,0.10,0.8'
bad = 0


def check(name, ok, info=''):
    global bad
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + name + (f'  [{info}]' if info else ''))


def node(sm=SM, qg=QG):
    n = types.SimpleNamespace(P={'h2h_follow_smooth': sm, 'h2h_quick_go': qg}, odom_speed=0.0, h2h_urgent=0)
    n.get_parameter = lambda k: types.SimpleNamespace(value=n.P[k])
    n.get_logger = lambda: types.SimpleNamespace(warn=lambda *a, **k: None)
    n.h2h = types.SimpleNamespace(res={}, follow_on=False, f_vs=None)
    n.step = lambda raw, t: FN['followSmooth'](n, raw, t)
    return n


def run(n, seq, dt=0.05, t0=100.0):
    """seq: (raw cap, gap, vs, kind, wheel, urgent); returns the cap used (None = planner path)"""
    out = []
    for i, (raw, gap, vs, kind, vw, u) in enumerate(seq):
        n.h2h.res = {'cap_by': None if gap is None else dict(gap=gap, vs=vs, kind=kind)}
        n.odom_speed, n.h2h_urgent = vw, u
        out.append(n.step(raw, t0 + i * dt))
    return out


# 1 stopped box: never a go, whatever the gap jitter / label / KF noise of a static target
rng = np.random.default_rng(0)
o = run(node(), [(0.0, 1.2 + rng.normal(0, .03), abs(rng.normal(0, .1)), 'static', 0.0, 0) for _ in range(400)])
check('static box, standing: planner path', all(q is None for q in o))
o = run(node(), [(0.0, 1.2 + rng.normal(0, .03), abs(rng.normal(0, .1)), 'dynamic', 0.0, 0) for _ in range(400)])
check('stopped target labelled dynamic: no go', all(q is None for q in o))
o = run(node(), [(0.0, 1.2, 0.0, 'static', 0.0, 0)] * 20 + [(0.0, 1.5, 0.9, 'new', 0.0, 0)] * 20)
check('box-fit jump under a new label: no go', all(q is None for q in o))
# 2 the target drives away at 2 m/s^2: go <= 0.4 s after vs > 0.3 (and gap >= the physical limit)
seq, g, v, tm = [(0.0, 1.1, 0.0, 'static', 0.0, 0)] * 20, 1.1, 0.0, None
for i in range(30):
    v += 2.0 * .05; g += v * .05
    tm = i if tm is None and v > 0.3 else tm
    seq.append((0.0, g, v, 'dynamic', 0.0, 0))
o = run(node(), seq)
k = next((i for i, q in enumerate(o) if q is not None), None)
check('go <= 0.4 s after it moves', k is not None and (k - 20 - tm) * .05 <= 0.4, f'{(k - 20 - tm) * .05 if k else None} s')
o = run(node(), [(0.0, 0.62 + .01 * i, 0.4, 'dynamic', 0.0, 0) for i in range(15)])
check('too close (< 0.8 m): no go', all(q is None for q in o))
# 3 following a 1.5 m/s car at 1.6 m, the planner cap flips 1.5 <-> 0: no zero, <= 3 m/s^2
o = run(node(), [((1.5 if (i // 4) % 2 else 0.0), 1.6, 1.5, ('dynamic' if (i // 4) % 2 else 'new'), 1.4, 0) for i in range(4, 204)])
o = [0.0 if q is None else q for q in o]
d = np.abs(np.diff(o))
check('cap flips 1.5 <-> 0 behind a moving car: smooth', min(o) > 0.5 and d.max() <= 0.151, f'min {min(o):.2f}, max step {d.max():.2f}')
# 4 emergencies at once
n = node(); o = run(n, [(2.5, 2.0, 2.0, 'dynamic', 2.2, 0)] * 20 + [(0.0, 1.2, 1.0, 'dynamic', 2.2, 2)])
check('urgent 2: planner cap at once', o[-1] is None and o[-2] is not None)
n = node(); o = run(n, [(2.5, 2.0, 2.0, 'dynamic', 2.2, 0)] * 20 + [(0.0, 0.75, 1.0, 'dynamic', 1.5, 0)] * 3)
check('gap < 0.8 m: no cap kept above the physical stop', all(q is None or q <= 0.6 for q in o[21:]), str(o[-2:]))
# 5 the leader brakes to a stop at 4 m/s^2: the cap never exceeds a speed that stops behind it
g, v, vw, ok = 1.8, 2.0, 2.0, True
n = node(); t = 100.0
for i in range(80):
    n.h2h.res = {'cap_by': dict(gap=g, vs=v, kind='dynamic' if v > .3 else 'static')}; n.odom_speed = vw
    c = n.step(0.0, t); c = 0.0 if c is None else c
    vw = max(vw - 3.0 * .05, c) if c < vw else vw
    v = max(v - 4.0 * .05, 0.0) if i > 10 else v
    g += (v - vw) * .05; t += .05
check('leader brakes to a stop: centre gap left', g > 0.7, f'{g:.2f} m')
# 6 off = untouched
check("both '' -> clamp never calls it (guard in h2hClamp)", "get_parameter('h2h_follow_smooth').value or self.get_parameter('h2h_quick_go').value" in SRC)

# 7 away release: no cap / TRAIL for 0.2 s, nothing within 8 m (or opening > 0.5 m/s), near the line and aligned
def away(v_cap=None, mode='GB', obs=(), quiet=0.3, pose=(5.0, 0.1, 0.05), lost=0.0, stopped=False, key='8,0.5,0.2,0.30,0.30', vw=3.0):
    n = node(); n.P['h2h_away_release'] = key; n.odom_speed, n.h2h_stopped, n.pps_trail_t = vw, stopped, 100.0 - quiet
    n.h2h.v_cap, n.h2h.res, n.h2h.obs_last = v_cap, dict(mode=mode), (100.0, list(obs))
    n.carpv = types.SimpleNamespace(hint=50, tp=types.SimpleNamespace(n=100, ds=0.1, heading=np.zeros(100), xy=np.c_[np.arange(100) * .1, np.zeros(100)]))
    return bool(FN['awayRelease'](n, 100.0, pose, lost))


check('away release: leader gone, on the line', away())
check('away release: leader 5 m ahead opening 1 m/s', away(obs=[dict(gap=5.0, vs=4.0)]))
check('no away release: leader 5 m ahead at our speed', not away(obs=[dict(gap=5.0, vs=3.2)]))
check('no away release: cap / TRAIL / STOP / just ended / off', not any((away(v_cap=2.0), away(mode='TRAIL'), away(stopped=True), away(quiet=0.1), away(key=''))))
check('no away release: 0.5 m off the line / 30 deg / no pose / lost', not any((away(pose=(5.0, .5, 0)), away(pose=(5.0, 0, .52)), away(pose=None), away(lost=.2))))

# replay (open loop: the logged wheel speed)
d_ = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'logs/run_1217_0853_extracted')
f = sorted(glob.glob(os.path.join(d_, 'h2h_*.csv')))
if f:
    H = pd.read_csv(f[0]); t = H.t.values.astype(float); n = node()
    raw, new, urg = [], [], []
    for i in range(len(H)):
        cap = H.v_cap[i]
        g = H.gap[i]
        if not np.isfinite(cap):
            n.fs = None; raw.append(np.nan); new.append(np.nan); continue
        n.odom_speed = float(H.ego_v[i]) if np.isfinite(H.ego_v[i]) else 0.0
        n.h2h.res = {'cap_by': dict(gap=float(g), vs=float(H.opp_vs[i]), kind=H.opp_kind[i]) if np.isfinite(g) else None}
        q = n.step(float(cap), t[i])
        raw.append(float(cap)); new.append(float(cap) if q is None else q)
    raw, new = np.array(raw), np.array(new)
    mv = np.isfinite(raw) & (H.opp_vs.values.astype(float) > 0.3) & (H.gap.values.astype(float) > 0.8)

    def stat(c):
        dc = np.diff(c); both = mv[1:] & mv[:-1] & np.isfinite(dc)
        s = np.sign(np.where(np.abs(dc) > 0.02, dc, 0)); s = s[both]; s = s[s != 0]
        return dict(steps_gt_0p5=int((np.abs(dc[both]) > 0.5).sum()), zero_share=round(float((c[mv] <= 0.05).mean()), 3),
                    reversals=int((np.diff(s) != 0).sum()), n=int(mv.sum()))
    a, b = stat(raw), stat(new)
    print('replay', os.path.basename(d_), 'moving target, gap > 0.8 m:\n  planner cap', a, '\n  smoothed   ', b)
    if os.environ.get('FS_DEBUG'):
        for i in np.flatnonzero((np.abs(np.diff(new)) > 0.5) & mv[1:] & mv[:-1]):
            for j in (i, i + 1):
                print(f"  t {t[j] - t[0]:.2f} raw {raw[j]:.2f} new {new[j]:.2f} gap {H.gap[j]:.2f} vs {H.opp_vs[j]:.2f} {H.opp_kind[j]} id {H.opp_id[j]:.0f} ego {H.ego_v[j]:.2f}")
    # stops behind a target -> go: the target's departure (dynamic, vs > 0.3, gap >= 0.8 m, gap 0.05 m above its minimum) -> first go
    # command here / wheels > 0.1 m/s on the car
    v = np.nan_to_num(H.ego_v.values.astype(float)); st_ = (v < 0.1) & np.isfinite(raw); i = 0
    while i < len(H):
        if not st_[i]:
            i += 1; continue
        j = i
        while j + 1 < len(H) and v[j + 1] < 0.1 and t[j + 1] - t[j] < 0.5:
            j += 1
        if t[j] - t[i] > 0.4:
            gm, dep = np.inf, None
            for q in range(i, j + 1):
                g = H.gap[q]
                if np.isfinite(g):
                    gm = min(gm, g)
                    if dep is None and H.opp_kind[q] == 'dynamic' and H.opp_vs[q] > 0.3 and g >= 0.8 and g >= gm + 0.05:
                        dep = q
            go = next((q for q in range(dep if dep is not None else i, j + 1) if np.isfinite(new[q]) and new[q] >= 0.5), None)
            print(f"  stop {t[i] - t[0]:.1f}-{t[j] - t[0]:.1f} s: departure {'-' if dep is None else f'{t[dep] - t[0]:.2f}'}, car wheels after "
                  f"{'-' if dep is None else f'{t[j] - t[dep]:.2f}'} s, new go after {'-' if go is None or dep is None else f'{t[go] - t[dep]:.2f}'} s")
        i = j + 1
    # (left over on 0853: the go itself (0 -> 0.5-1 m/s, wanted), a NEW target close ahead at > 3 m/s and first locks: safety, not smoothed)
    check('steps > 0.5 m/s per tick more than halved', b['steps_gt_0p5'] <= 0.5 * a['steps_gt_0p5'])
    check('reversals at least halved', b['reversals'] <= 0.5 * a['reversals'])
print('ALL PASS' if not bad else f'{bad} FAILED')
sys.exit(bool(bad))
