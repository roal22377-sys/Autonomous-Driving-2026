'''
utils/h2h unit tests (no ROS): synthetic UST-10LX scans on the Qualify1202 course (installation/maps_real/
Qualify1202_l1207.npz) with box obstacles.

    cd src/f1tenth && python -m pytest tests/test_h2h.py -q -s      (-s prints the numbers)
    cd src/f1tenth && python tests/test_h2h.py                       (without pytest: the same tests, plain runner)
'''
import os
import sys
import time

import numpy as np
try:
    import pytest
except ImportError:                                   # plain runner (__main__ below): minimal stand-ins
    import contextlib
    import types

    class _Approx:
        def __init__(self, v):
            self.v = v

        def __eq__(self, o):
            return bool(np.isclose(o, self.v, rtol=1e-6, atol=1e-12))

    @contextlib.contextmanager
    def _raises(exc):
        try:
            yield
        except exc:
            return
        raise AssertionError(f'{exc.__name__} not raised')
    pytest = types.SimpleNamespace(fixture=lambda **k: (lambda f: f), approx=_Approx, raises=_raises,
                                   mark=types.SimpleNamespace(parametrize=lambda *a, **k: (lambda f: f)))

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h2h_sim as hs  # noqa: E402

from utils.h2h import H2H, load_cfg, trailing_speed  # noqa: E402
from utils.h2h.detect import CourseMap, Detector  # noqa: E402
from utils.h2h.tracking import LineFrame, Tracker, TRACK_DEFAULT  # noqa: E402
from utils.h2h.spliner import profile_table  # noqa: E402
from utils.h2h.state_machine import SM_DEFAULT, preview_mod  # noqa: E402

# Qualify1202_l1207 race line (54.2 m): main straight s 7.5-20 (passable with a 0.3 m box on the line, left of it),
# narrow section around s 27 (1.06 m wide, the spline is invalid on both sides)
S_WIDE, S_NARROW = 14.0, 27.0


@pytest.fixture(scope='module')
def course():
    cm = CourseMap(hs.COURSE)
    tp = hs.make_tp()
    return cm, tp, LineFrame(tp, cm)


def ego_pose(lf, s, d=0.0):
    x, y = lf.xy_at(s, d)
    x2, y2 = lf.xy_at(s + 0.1, d)
    return float(x), float(y), float(np.arctan2(y2 - y, x2 - x))


def box_at(lf, s, d, size):
    cx, cy = lf.xy_at(s, d)
    c2 = lf.xy_at(s + 0.1, d)
    return float(cx), float(cy), float(np.arctan2(c2[1] - cy, c2[0] - cx)), size, size


# ---------------------------------------------------------------------------------------------- geometry
def test_profile_table():
    U, P = profile_table()
    assert abs(P.max() - 1.0) < 1e-9 and abs(U[P.argmax()]) < 0.2
    half = U[P > 0.5]
    assert -0.9 < half.min() < -0.75 and 1.1 < half.max() < 1.25      # ForzaETH spline: [-0.82, 1.17]
    assert P[(U < -2.5) | (U > 2.5)].max() < 0.08                       # the small same-side bumps (7 %)
    assert P[0] < 1e-3 and P[-1] < 1e-3
    d2 = np.gradient(np.gradient(P, U), U)
    assert np.abs(d2).max() < 1.6                                       # no kinks left (clipped spline: 50)


def test_trailing_speed():
    c = SM_DEFAULT
    assert trailing_speed(c['safe_gap'], 0.0, True) == 0.0
    v = [trailing_speed(g, 2.0, True) for g in np.linspace(0.5, 10, 20)]
    assert np.all(np.diff(v) >= 0)
    g, vo = 4.0, 3.0
    tr, ae = c['safe_t_react'], c['safe_a_ego']
    room = g - c['safe_gap']               # (12/10) RSS with the ego's reaction time: v tr + v^2/(2 ae) = room + vo^2/(2 ao)
    v = trailing_speed(g, vo, True)
    assert v == pytest.approx(np.sqrt((ae * tr) ** 2 + 2 * ae * room + ae / 4.5 * vo * vo) - ae * tr)
    assert v * tr + v * v / (2 * ae) == pytest.approx(room + vo * vo / (2 * 4.5))
    # a standing box: the stop distance includes the reaction time (12/10 fix; before: 1.73 m/s at 0.5 m of room)
    vb = trailing_speed(c['safe_gap'] + 0.5, 0.0, True)
    assert vb * tr + vb * vb / (2 * ae) == pytest.approx(0.5) and vb < np.sqrt(2 * ae * 0.5)
    # the v_blind floor (not seen, farther than blind_gap) binds only below sqrt(2 a_ego (blind_gap - safe_gap)) = 1.7
    # m/s with the defaults; with a weaker a_ego it shows
    c2 = dict(c, safe_a_ego=1.0)
    assert trailing_speed(1.2, 0.0, False, c2) < c['v_blind']          # not seen, closer than blind_gap: no floor
    assert trailing_speed(1.6, 0.0, False, c2) == c['v_blind']         # not seen, farther: floor
    assert trailing_speed(1.6, 0.0, True, c2) < c['v_blind']           # seen: no floor


def test_load_cfg(tmp_path):
    p = tmp_path / 'h2h.yaml'
    p.write_text('detect:\n  infl0: 0.3\n  ignore: [[1.0, 2.0, 0.4]]\nsm:\n  gb_horizon: 5.0\n')
    cfg = load_cfg(str(p))
    assert cfg['detect']['infl0'] == 0.3 and cfg['sm']['gb_horizon'] == 5.0
    assert np.asarray(cfg['detect']['ignore']).shape == (1, 3)
    p.write_text('sm:\n  no_such_key: 1\n')
    with pytest.raises(KeyError):
        load_cfg(str(p))


# ---------------------------------------------------------------------------------------------- detection
def test_detect_box_ranges(course):
    '''0.30 m and 0.12 m boxes at 2-8 m ahead on two straights, on the line and to the side; range noise 1 cm.
    Boxes hit by fewer than 3 beams (hidden behind a corner) are counted as occluded, not as misses.'''
    cm, tp, lf = course
    det = Detector(cm, hs.LASER_X)
    rng = np.random.default_rng(1)
    table, stats = [], {}
    for size in (0.30, 0.12):
        for s_ego, lats in ((7.0, (0.0, 0.3, 0.5)), (38.5, (0.0, 0.3, -0.3))):
            for gap in range(2, 9):
                for d in lats:
                    b = box_at(lf, s_ego + gap, d, size)
                    if cm.dist(b[0], b[1]) < 0.75 * size + 0.25:     # not a free spot for the box (and not next to a wall)
                        continue
                    x, y, yaw = ego_pose(lf, s_ego)
                    lx, ly = x + hs.LASER_X * np.cos(yaw), y + hs.LASER_X * np.sin(yaw)
                    r0 = hs.cast(cm, lx, ly, yaw, [], 0.0)
                    r = hs.cast(cm, lx, ly, yaw, [b], 0.0)
                    n_hit = int((r < r0 - 1e-6).sum())                 # beams that hit the box (inf - inf: not)
                    r = r + rng.normal(0, 0.01, len(r))
                    O = det.detect(r, hs.angles(), (x, y, yaw))['obs']
                    e = np.hypot(O[:, 0] - b[0], O[:, 1] - b[1]) if len(O) else np.array([np.inf])
                    ok = e.min() < 0.2
                    stats.setdefault((size, gap), []).append((ok, e.min(), len(O) - int(ok), n_hit))
    for (size, gap), v in sorted(stats.items()):
        vis = [q for q in v if q[3] >= 3]
        ok = np.array([q[0] for q in vis])
        err = np.array([q[1] for q in vis if q[0]])
        table.append((size, gap, len(v), len(v) - len(vis), ok.mean() if len(ok) else np.nan,
                      err.mean() if len(err) else np.nan, err.max() if len(err) else np.nan, sum(q[2] for q in v)))
    print('\nbox size, gap [m]: placements, occluded (< 3 beams), detected of the visible, mean / max centre error [m], '
          'other clusters')
    for size, gap, n, occ, tpr, em, ex, extra in table:
        print(f'  {size:.2f} {gap}: {n} {occ}  {tpr * 100:5.1f}%  {em:.3f} / {ex:.3f}  {extra}')
    for size, gap, n, occ, tpr, em, ex, extra in table:
        assert extra == 0
        if np.isfinite(tpr):
            assert tpr == 1.0, (size, gap)
            assert ex < (0.12 if size >= 0.3 else 0.15), (size, gap, ex)


@pytest.mark.parametrize('align', [True, False])
def test_no_wall_detections_with_jitter(course, align):
    '''no obstacle on the course: poses every 0.5 m (d 0, +-0.2), the detector gets the pose with 3 deg yaw and
    5 cm position error (design C1). With the scan-to-map alignment: 0 detections; without: printed only.'''
    cm, tp, lf = course
    det = Detector(cm, hs.LASER_X, dict(align=align))
    rng = np.random.default_rng(2)
    n, bad, ms = 0, 0, []
    for s in np.arange(0.0, lf.L, 0.5):
        for d in (0.0, 0.2, -0.2):
            x, y, yaw = ego_pose(lf, s, d)
            if cm.dist(x, y) < 0.2:
                continue
            r = hs.cast(cm, x + hs.LASER_X * np.cos(yaw), y + hs.LASER_X * np.sin(yaw), yaw, (), 0.01, rng)
            for sy in (1.0, -1.0):
                e = rng.normal(0, 0.05 / np.sqrt(2), 2)
                t0 = time.perf_counter()
                out = det.detect(r, hs.angles(), (x + e[0], y + e[1], yaw + sy * np.radians(3.0)))
                ms.append((time.perf_counter() - t0) * 1e3)
                n += 1
                bad += int(len(out['obs']) > 0)
    print(f'\nalign {align}: {bad}/{n} scans with a false detection at 3 deg / 5 cm pose error; detect '
          f'{np.median(ms):.2f} ms median, p99 {np.percentile(ms, 99):.2f} ms')
    if align:
        assert bad == 0


def test_lap_with_pose_jitter_no_trigger(course):
    '''closed loop over a full lap, no obstacle, pose noise 3 deg / 3 cm per scan: no track confirmed, always GB'''
    cm, tp, lf = course
    h = H2H(hs.COURSE, mode='active')
    cl = hs.ClosedLoop(h, tp, h.frame(tp), 0.0, 3.0, yaw_jitter=np.radians(3.0), xy_jitter=0.03, cap=5.0, seed=3)
    while cl.s < lf.L - 1.0 and cl.t < 30:
        row = cl.step([])
        assert row['mode'] == 'GB' and row['v_cap'] is None
    assert cl.s > lf.L - 1.5
    assert not any(tr.confirmed for tr in h.trk.tracks)
    print('\nlap with pose jitter: ' + h.summary())


# ---------------------------------------------------------------------------------------------- closed loop
def run(boxes, s0, v0, T, sm=None, **kw):
    tp = hs.make_tp()
    cfg = None
    if sm:
        from utils.h2h.planner import H2H_DEFAULT
        cfg = {k: dict(v) for k, v in H2H_DEFAULT.items()}
        cfg['sm'].update(sm)
    h = H2H(hs.COURSE, mode='active', cfg=cfg)
    cl = hs.ClosedLoop(h, tp, h.frame(tp), s0, v0, **kw)
    modes = []
    for _ in range(int(T / 0.025)):
        r = cl.step(boxes)
        if not modes or modes[-1] != r['mode']:
            modes.append(r['mode'])
    return h, cl, modes


def test_static_box_wide_section_passes():
    h, cl, modes = run([dict(s=S_WIDE, d=0.0, v=0.0, size=0.3)], 6.0, 3.0, 5.0)
    L = cl.log
    clear = min(x['box'] for x in L)
    print(f'\nwide: modes {modes}, min box clearance {clear:.3f} m, min wall clearance {min(x["wall"] for x in L):.3f} m, '
          f'final gap {L[-1]["gaps"][0]:.1f} m; ' + h.summary())
    assert modes[:3] == ['GB', 'TRAIL', 'OT'] and modes[-1] == 'GB'
    assert L[-1]['gaps'][0] < -2.0                     # passed
    assert clear > 0.1 and min(x['wall'] for x in L) > 0.1
    ot = [x for x in L if x['mode'] == 'OT']
    assert all(x['valid'] for x in ot)


def test_static_box_narrow_section_trails_and_stops():
    h, cl, modes = run([dict(s=S_NARROW, d=0.0, v=0.0, size=0.3)], 21.0, 4.0, 6.0)
    L = cl.log
    print(f'\nnarrow: modes {modes}, final v {cl.v:.2f} gap {L[-1]["gaps"][0]:.2f} m (centre to centre), cap '
          f'{L[-1]["v_cap"]:.2f}, reason {L[-1]["reason"]!r}, min box clearance {min(x["box"] for x in L):.3f} m')
    assert 'OT' not in modes and L[-1]['mode'] == 'TRAIL'
    assert L[-1]['reason'] == 'bounds'
    assert cl.v < 0.05 and 0.9 <= L[-1]['gaps'][0] <= 1.6
    assert min(x['box'] for x in L) > 0.3


def test_moving_box_overtaken_on_straight():
    box = dict(s=10.0, d=0.0, v=1.5, size=0.3)
    h, cl, modes = run([box], 4.0, 3.0, 6.0)
    L = cl.log
    ot = [x for x in L if x['mode'] == 'OT']
    vs = [x['opp_vs'] for x in ot if x['opp_vs'] is not None]
    kinds = {x['kind'] for x in ot}
    t_pass = next((x['t'] for x in L if x['gaps'][0] < -1.0), None)
    print(f'\nmoving 1.5 m/s: modes {modes}, opponent kinds in OT {kinds}, vs in OT {np.mean(vs):.2f} '
          f'(+-{np.std(vs):.2f}), passed (1 m) at t {t_pass}, min box clearance {min(x["box"] for x in L):.3f} m; '
          + h.summary())
    assert 'OT' in modes and t_pass is not None and t_pass < 4.0
    assert 'dynamic' in kinds
    assert abs(np.mean(vs) - 1.5) < 0.3
    assert min(x['box'] for x in L) > 0.1


def test_static_line_tol_ignores_offline_static():
    """(12/12) static_line_tol: a box that never moved, 0.25 m (edge) off the race line, makes the default planner trail /
    pass but is ignored with tol 0.15 (a pushed wall piece); on the line it still counts; a moving box still counts"""
    off = [dict(s=S_WIDE, d=0.40, v=0.0, size=0.3)]
    _, _, m_def = run(off, 6.0, 3.0, 5.0)
    h, cl, m_tol = run(off, 6.0, 3.0, 5.0, sm=dict(static_line_tol=0.15))
    _, _, m_line = run([dict(s=S_WIDE, d=0.0, v=0.0, size=0.3)], 6.0, 3.0, 5.0, sm=dict(static_line_tol=0.15))
    _, _, m_mov = run([dict(s=10.0, d=0.0, v=1.5, size=0.3)], 4.0, 3.0, 6.0, sm=dict(static_line_tol=0.15))
    print(f'\nstatic_line_tol: off-line static default {m_def} -> tol {m_tol} (skipped {h.stats.get("static_skip", 0)}, '
          f'min box clearance {min(x["box"] for x in cl.log):.3f} m); on the line {m_line}; moving {m_mov}')
    assert m_def != ['GB'] and m_tol == ['GB']
    assert 'TRAIL' in m_line or 'OT' in m_line
    assert 'OT' in m_mov
    assert min(x['box'] for x in cl.log) > 0.05


def test_predicted_lateral_position():
    """(12/12) swept lateral prediction: a car 0.65 m off the line drifting toward it at 0.3 m/s counts as on the line
    when we close in (gap 3 m, closing 2 m/s -> 1.5 s -> 0.4 m of motion), not when it drifts away or prediction is off"""
    from utils.h2h.state_machine import predicted_d
    cfg = dict(SM_DEFAULT, pred_lat_t=1.5, pred_lat_max=0.4, edge_tresh=0.45)
    toward = dict(gap=3.0, d=0.65, vs=4.0, vd=-0.3, size=0.3)
    away = dict(toward, vd=0.3)
    dq = predicted_d(toward, 6.0, cfg)
    edge_now = abs(toward['d']) - 0.15
    edge_pred = min(abs(toward['d']), abs(dq)) - 0.15
    print(f'\npredicted d {dq:.2f} (now {toward["d"]}), edge now {edge_now:.2f} -> with prediction {edge_pred:.2f}; '
          f'away {predicted_d(away, 6.0, cfg):.2f}; off {predicted_d(toward, 6.0, SM_DEFAULT):.2f}')
    assert edge_now >= 0.45 and edge_pred < 0.45
    assert predicted_d(away, 6.0, cfg) > toward['d']
    assert predicted_d(toward, 6.0, SM_DEFAULT) == toward['d']


def test_unclassified_track_reports_fd_speed():
    tr = Tracker(dict(TRACK_DEFAULT, confirm_n=1))
    L = 50.0
    for k in range(4):                                  # 4 measurements: not classified yet (vote after 5)
        t = 0.025 * k
        tr.update(t, np.array([[10.0 + 2.0 * t, 0.0, 0.3]]), L, lambda s: 6.0, lambda _: True)
    s, d, vs, vd, kind = tr.tracks[0].report(0.075, L)
    assert kind == 'new' and abs(vs - 2.0) < 0.05


# ---------------------------------------------------------------------------------------------- glue
def test_shadow_returns_features_unchanged(course):
    cm, tp, lf = course
    h = H2H(hs.COURSE, mode='shadow')
    cl = hs.ClosedLoop(h, tp, h.frame(tp), 6.0, 3.0)
    box = [dict(s=S_WIDE, d=0.0, v=0.0, size=0.3)]
    changed = 0
    for _ in range(60):
        rx, ry, yaw = cl.pose()
        feat = tp.features(rx, ry, yaw, 8.0, True, hint=cl.hint)
        out = h.step(feat.copy(), tp, tp.last_i, (rx, ry, yaw), cl.v, cl.t + 1e-4)
        assert np.array_equal(out, feat)
        changed += int(not np.array_equal(h.row['feat_after'], feat))
        cl.step(box)
    assert not h.active and changed > 0              # the modification is computed (logged), not returned


def test_preview_mod_without_path_is_identity(course):
    cm, tp, lf = course
    h = H2H(hs.COURSE, mode='active')
    x, y, yaw = ego_pose(lf, 12.0, 0.1)
    feat = tp.features(x, y, yaw, 8.0, True)
    f2, vmin = preview_mod(feat, lf, h.spl, tp.last_i, None, tp.ck, tp.cv)
    assert np.array_equal(f2, feat) and vmin is None
    f3, _ = preview_mod(feat, lf, h.spl, tp.last_i, None, tp.ck, tp.cv, v_trail=2.0)
    assert np.all(f3[10:14] <= 2.0) and np.array_equal(f3[:10], feat[:10])


def test_timing_per_call(course):
    '''detect (loc thread) and step (policy thread) on the PC with a box in view; budget on the car ~3 ms'''
    cm, tp, lf = course
    h = H2H(hs.COURSE, mode='active')
    rng = np.random.default_rng(4)
    scans = []
    for k in range(40):
        s = 8.0 + 0.1 * k
        x, y, yaw = ego_pose(lf, s)
        r = hs.cast(cm, x + hs.LASER_X * np.cos(yaw), y + hs.LASER_X * np.sin(yaw), yaw,
                    [box_at(lf, S_WIDE, 0.0, 0.3)], 0.01, rng)
        scans.append((r, (x, y, yaw)))
    td, ts = [], []
    for rep in range(5):
        for k, (r, p) in enumerate(scans):
            t = rep * 2.0 + 0.025 * k
            t0 = time.perf_counter()
            h.detect(r, hs.angles(), p, t)
            t1 = time.perf_counter()
            feat = tp.features(*p, 8.0, True)
            h.step(feat, tp, tp.last_i, p, 3.0, t)
            t2 = time.perf_counter()
            td.append((t1 - t0) * 1e3)
            ts.append((t2 - t1) * 1e3)
    print(f'\ntiming (PC): detect {np.median(td):.2f} ms median, p99 {np.percentile(td, 99):.2f}; step (track + spline + '
          f'state machine + preview) {np.median(ts):.2f} ms median, p99 {np.percentile(ts, 99):.2f}')
    assert np.median(td) < 3.0 and np.median(ts) < 2.0


if __name__ == '__main__':                           # plain runner where pytest is not installed
    import inspect
    import tempfile
    import pathlib
    cm_ = CourseMap(hs.COURSE)
    tp_ = hs.make_tp()
    fx = dict(course=(cm_, tp_, LineFrame(tp_, cm_)))
    failed = 0
    for name, fn in list(globals().items()):
        if not name.startswith('test_') or not callable(fn):
            continue
        params = inspect.signature(fn).parameters
        runs = [dict(align=True), dict(align=False)] if 'align' in params else [{}]
        for extra in runs:
            kw = {k: fx[k] for k in params if k in fx}
            if 'tmp_path' in params:
                kw['tmp_path'] = pathlib.Path(tempfile.mkdtemp())
            kw.update(extra)
            try:
                fn(**kw)
                print(f'PASS {name} {extra or ""}')
            except Exception as e:                    # noqa: BLE001
                failed += 1
                print(f'FAIL {name} {extra or ""}: {e!r}')
    sys.exit(1 if failed else 0)
