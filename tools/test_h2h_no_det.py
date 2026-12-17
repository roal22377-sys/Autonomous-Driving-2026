#!/usr/bin/env python3
'''(12/17 edge case A17) no detection OUTPUT vs an EMPTY one, at the H2H step (utils/h2h/planner.H2H), no ROS, no simulator:
    python3 tools/test_h2h_no_det.py
a moving opponent ahead gives a cap; then (a) empty detections: the track expires, the cap goes; (b) no output at all: the same after
no_det_s; (c) no_det_s 0 = old: the old track and its cap stay for good; (d) a short gap: the opponent is kept (no missed stop).'''
import os
import sys

import numpy as np
import yaml

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(REPO)
sys.path.insert(0, os.path.join(REPO, 'src', 'f1tenth'))
from utils.h2h import H2H, load_cfg                   # noqa: E402
from utils.preview import TrackPreview                # noqa: E402

COURSE = 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz'
CFG = 'src/f1tenth_ros/f1tenth_stack/config/h2h_final_L_trail_v18s3.yaml'
DT, V, S0, GAP = 0.025, 2.0, 20.0, 2.0


def run(mode, no_det_s=1.5, t_stop=2.0, t_back=None, t_end=8.0, stopped=False):
    cfg = load_cfg(CFG)
    cfg['detect']['process'] = False
    cfg['track']['no_det_s'] = no_det_s
    h = H2H(COURSE, mode='active', cfg=cfg)
    pv = yaml.safe_load(open('src/f1tenth/configs/task/f1tenth_preview.yaml'))
    tp = TrackPreview(np.asarray(np.load(COURSE)['raceline'], float), pv.get('track_preview', pv.get('preview')))
    lf = h.frame(tp)
    feat = np.zeros(64, np.float32)
    out = []
    for k in range(int(t_end / DT)):
        t = 100.0 + k * DT
        s = S0 + (0.0 if stopped else V * min(k * DT, 2.0))     # the ego stops after 2 s; stopped: both stand all the time
        i = int(lf.index(s))
        x, y = lf.xy_at(s, 0.0)
        x2, y2 = lf.xy_at(s + 0.1, 0.0)
        ref = (float(x), float(y), float(np.arctan2(y2 - y, x2 - x)))
        so = s + GAP                                   # the opponent the same: GAP m ahead
        dead = k * DT >= t_stop and not (t_back is not None and k * DT >= t_back)
        if k % 2 == 0 and not (dead and mode == 'none'):
            ox, oy = lf.xy_at(so, 0.0)
            obs = np.zeros((0, 7)) if dead else np.array([[ox, oy, 0.40, 40.0, GAP, 0.0, 0.0]])
            h.last_det = dict(stamp=t, pose=np.array(ref), obs=obs, soft=np.zeros((0, 7)), laser=ref, ms=1.0, n_raw=len(obs),
                              drops={}, drops_s='', cand=[], cand_s='', align=(0.0, 0.0, 0.0), align_ok=True)
        h.step(feat, tp, i, ref, V if (k * DT < 2.0 and not stopped) else 0.0, t)
        out.append((k * DT, None if h.v_cap is None else float(h.v_cap), len(h.trk.tracks)))
    return out, h


def at(out, t):
    return out[int(round(t / DT))]


bad = 0


def chk(name, ok, info):
    global bad
    bad += not ok
    print(('ok   ' if ok else 'FAIL ') + name + f'   [{info}]')


o, _ = run('empty')
chk('opponent 2 m ahead: a track and a cap', at(o, 1.9)[2] >= 1 and at(o, 1.9)[1] is not None, at(o, 1.9))
chk('(a) empty detections: track and cap gone', at(o, 7.9)[1:] == (None, 0), at(o, 7.9))
o, h = run('none')
chk('(b) no output: track and cap gone after no_det_s', at(o, 7.9)[1:] == (None, 0), at(o, 7.9))
chk('(b) kept for the first second (no missed stop)', at(o, 2.9)[2] >= 1 and at(o, 2.9)[1] is not None, at(o, 2.9))
chk('(b) dropped once, counted', h.stats.get('no_det_drop', 0) >= 1, h.stats.get('no_det_drop'))
o, _ = run('none', no_det_s=0.0)
chk('(c) old (no_det_s 0), MOVING opponent: the track stays but is moved on, no cap left', at(o, 7.9)[2] >= 1 and at(o, 7.9)[1] is None, at(o, 7.9))
o, _ = run('none', no_det_s=0.0, stopped=True)
chk('(c) old (no_det_s 0), STOPPED object: the cap stays for good = the fault', at(o, 1.9)[1] is not None and at(o, 7.9)[1] is not None, at(o, 7.9))
o, _ = run('none', stopped=True)
chk('(c) fixed, STOPPED object, no output: cap gone', at(o, 1.9)[1] is not None and at(o, 7.9)[1:] == (None, 0), at(o, 7.9))
o, _ = run('empty', stopped=True)
chk('(c) STOPPED object, empty detections: cap gone', at(o, 7.9)[1:] == (None, 0), at(o, 7.9))
o, h = run('none', t_back=2.8)
chk('(d) 0.8 s without output: opponent kept all the time', min(q[2] for q in o[80:]) >= 1 and h.stats.get('no_det_drop', 0) == 0,
    (min(q[2] for q in o[80:]), h.stats.get('no_det_drop', 0)))
print('ALL OK' if not bad else f'{bad} FAILED')
sys.exit(bool(bad))
