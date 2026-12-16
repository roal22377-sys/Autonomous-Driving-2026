#!/usr/bin/env python3
'''
(12/17) Checks of tools/race_day.py's config step (no sims, a few seconds, writes only to a temp dir):
    ~/venv/f1tenth/bin/python tools/test_race_day_config.py
  1. identity: today's map + the base config's own line -> every key of the base config unchanged
  2. the same line with its start rotated by 100 points -> the station windows move by that arc length, map to the same
     (x, y) and match the same places (the node's a <= s <= b test, sampled every 5 cm)
  3. a non-empty H2H sm.ot_sectors (incl. a wrapped one) -> a re-projected copy next to the config, h2h_cfg points at it
  4. single keys: a window crossing the new start is split ('wins'), a chain / one-piece window crossing it -> no config
  5. the reverse-direction line -> no config
'''
import contextlib
import io
import os
import re
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import race_day as rd  # noqa: E402

BASE = 'preview_race675g_finL_vgm_h2h'
BASE_YAML = os.path.join(rd.CONFIG_DIR, f'agent_{BASE}.yaml')
LINE = os.path.join(rd.REPO, 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz')
MAP = os.path.join(rd.REPO, 'maps/run_1216_1335')
TOL = 0.05


def params(path):
    return rd.yload(open(path).read())['agent_node']['ros__parameters']


def wins(txt):
    return [tuple(float(q) for q in w.split(':')[:2]) for w in str(txt).split(',') if ':' in w]


def node_in(s, ws):
    '''agent_node.py trailCeiling / h2h_trail_pp_sec: any window with a <= s <= b (no wrap)'''
    return any(a <= s <= b for a, b in ws)


def sm_in(s, secs):
    '''utils/h2h/state_machine.py StateMachine._in_sector'''
    return any(a <= s <= b if a <= b else (s >= a or s <= b) for a, b in secs)


def rotated(tmp, k, name):
    z = np.load(LINE, allow_pickle=True)
    d = {q: z[q] for q in z.files}
    d['raceline'] = np.roll(d['raceline'], -k, 0)
    if 'raceline_v' in d:
        d['raceline_v'] = np.roll(d['raceline_v'], -k, 0)
    p = os.path.join(tmp, name)
    np.savez_compressed(p, **d)
    return p


def run(tmp, tag, line, base_yaml=BASE_YAML):
    out = os.path.join(tmp, f'agent_{tag}.yaml')
    rep = rd.Report(os.path.join(tmp, f'report_{tag}.md'))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = rd.config_step(rep, base_yaml, line, MAP, out, BASE, '1207', stamp='12/17 test')
    return res, out, buf.getvalue()


def only_outside_repo(problems):
    return all('outside the repo' in p for p in problems)


def main():
    old = rd.Line(LINE)
    with tempfile.TemporaryDirectory() as tmp:
        # ---- 1. identity
        res, out, log = run(tmp, 'id', LINE)
        assert res['written'] and not res['fatal'] and not res['problems'], (res['fatal'], res['problems'])
        P, Q = params(BASE_YAML), params(out)
        assert P == Q, sorted(k for k in set(P) | set(Q) if P.get(k) != Q.get(k))
        for _, s0, _, _, s1, d in res['rows']:
            assert d < 1e-6 and abs((s1 - s0 + old.L / 2) % old.L - old.L / 2) < TOL, (s0, s1, d)
        print(f'1 identity: OK (every key equal; windows {Q["h2h_trail_curv_sec"]} / {Q["h2h_trail_pp_sec"]}; '
              f'race_map_dir = map_dir = {Q["map_dir"]})')

        # ---- 2. start rotated by 100 points
        K = 100
        rl = rotated(tmp, K, 'Final1216L_rot100.npz')
        new = rd.Line(rl)
        shift = float(old.s[K])
        res, out, log = run(tmp, 'rot', rl)
        assert res['written'] and not res['fatal'] and only_outside_repo(res['problems']), (res['fatal'], res['problems'])
        Q = params(out)
        for _, s0, x, y, s1, d in res['rows']:            # every endpoint: same place, moved by the arc length
            want = (s0 - shift) % new.L
            err = abs((s1 - want + new.L / 2) % new.L - new.L / 2)
            assert d < 1e-3 and err < TOL, (s0, s1, want, d)
            xy, _ = new.at(s1)
            assert np.hypot(xy[0] - x, xy[1] - y) < TOL, (s0, s1, xy, x, y)
        for key in ('h2h_trail_curv_sec', 'h2h_trail_pp_sec'):
            wo, wn = wins(P[key]), wins(Q[key])
            ends = [e for w in wo for e in w]
            bad = 0
            for s in np.arange(0.0, old.L, 0.05):            # the node's membership at the same place, old vs new
                if min(abs((s - e + old.L / 2) % old.L - old.L / 2) for e in ends) < 0.1:
                    continue
                bad += node_in(s, wo) != node_in((s - shift) % new.L, wn)
            assert bad == 0, (key, P[key], Q[key], bad)
            for a, b in wn:                                  # every written endpoint is one of the old places
                for v in (a, b):
                    if v <= rd.SNAP or v >= new.L - 0.01:    # the split at the new lap end (0 / L): not an old place
                        continue
                    xy, _ = new.at(v)
                    dmin = min(np.hypot(*(xy - old.at(e)[0])) for e in ends)
                    assert dmin < TOL, (key, v, dmin)
        print(f'2 rotated {K} points (shift {shift:.2f} m): OK  {P["h2h_trail_curv_sec"]} -> {Q["h2h_trail_curv_sec"]} '
              f'(same places, same node membership every 5 cm)')

        # ---- 3. non-empty ot_sectors -> copy of the H2H yaml
        h_src = os.path.join(rd.REPO, P['h2h_cfg'])
        htxt = re.sub(r'^(\s*)ot_sectors:\s*\[\][^\n]*$', r'\1ot_sectors: [[16.9, 26.0], [40.0, 5.0]]   # test',
                      open(h_src).read(), count=1, flags=re.M)
        h_tmp = os.path.join(tmp, 'h2h_test.yaml')
        open(h_tmp, 'w').write(htxt)
        b_tmp = os.path.join(tmp, f'agent_{BASE}.yaml')
        btxt, ok = rd.set_key(open(BASE_YAML).read(), 'h2h_cfg', f"'{h_tmp}'", 'test')
        assert ok
        open(b_tmp, 'w').write(btxt)
        res, out, log = run(tmp, 'ot', rl, b_tmp)
        assert res['written'] and res['h2h_out'] and os.path.exists(res['h2h_out']), (res['fatal'], res['problems'])
        assert only_outside_repo(res['problems']), res['problems']
        Q = params(out)
        assert os.path.abspath(rd.repo_path(Q['h2h_cfg'])) == os.path.abspath(res['h2h_out']), Q['h2h_cfg']
        so = [[16.9, 26.0], [40.0, 5.0]]
        sn = rd.yload(open(res['h2h_out']).read())['sm']['ot_sectors']
        ends = [e for w in so for e in w]
        bad = 0
        for s in np.arange(0.0, old.L, 0.05):
            if min(abs((s - e + old.L / 2) % old.L - old.L / 2) for e in ends) < 0.1:
                continue
            bad += sm_in(s, so) != sm_in((s - shift) % new.L, sn)
        assert bad == 0, (so, sn, bad)
        hold = rd.yload(htxt)
        hnew = rd.yload(open(res['h2h_out']).read())
        hold['sm'].pop('ot_sectors'), hnew['sm'].pop('ot_sectors')
        assert hold == hnew                                  # nothing else in the H2H yaml changed
        print(f'3 ot_sectors {so} -> {sn} in {os.path.basename(res["h2h_out"])}, h2h_cfg -> it: OK')

        # ---- 4. single keys on a line whose start moved 5 m BACK (new s = old s + 5)
        rl2 = rotated(tmp, -50, 'Final1216L_rotm50.npz')
        new2 = rd.Line(rl2)
        sh2 = (new2.L - float(old.s[len(old.P) - 50]))
        f = rd.StationMap(old, new2)
        v, p_, fa = rd.move_key('section_cap', '40:46:3.0', f, old.L, new2.L)        # 45 .. 51 -> split
        w_ = [tuple(float(q) for q in x.split(':')) for x in v.split(',')]
        assert not fa and len(w_) == 2 and all(x[2] == 3.0 for x in w_), v
        assert abs(w_[0][0] - (40 + sh2)) < TOL and abs(w_[1][1] - (46 + sh2 - new2.L)) < TOL and w_[1][0] == 0, v
        v, p_, fa = rd.move_key('loop_trim', '40:43:46:47', f, old.L, new2.L)
        assert fa and 'crosses' in fa[0], (v, fa)
        v, p_, fa = rd.move_key('passage_ctrl', '40:46:0.9', f, old.L, new2.L)
        assert fa, (v, fa)
        v, p_, fa = rd.move_key('hp_v_table', '6.2:3.8,8.95:1.6,7.2:2.77', f, old.L, new2.L)  # unsorted (the node sorts)
        s_ = [float(x.split(':')[0]) for x in v.split(',')]
        assert not fa and s_ == sorted(s_) and abs(s_[0] - (6.2 + sh2)) < TOL, v
        v, p_, fa = rd.move_key('ab_gate', 20.0, f, old.L, new2.L)
        assert abs(v - (20 + sh2)) < TOL, v
        print(f'4 single keys (start {sh2:.2f} m back): section_cap split, loop_trim / passage_ctrl across the start refused, '
              f'tables sorted + moved, ab_gate moved: OK')

        # ---- 5. the reverse line -> no config
        rev = LINE[:-4] + '_rev.npz'
        res, out, log = run(tmp, 'rev', rev)
        assert not res['written'] and not os.path.exists(out) and any('other way' in p for p in res['fatal']), res['fatal']
        print(f'5 reverse line: refused OK ({res["fatal"][0][:70]}...)')
    print('ALL OK')


if __name__ == '__main__':
    main()
