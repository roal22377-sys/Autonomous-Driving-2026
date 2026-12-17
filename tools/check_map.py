"""Did the course walls move since the 12/17 08:49 run?  (one driven lap with localization is enough)

    python3 tools/check_map.py logs/run_1217_HHMM_extracted          compare with the stored 08:49 wall positions
    python3 tools/check_map.py RUN --save                            store RUN as the new reference

For every metre of the centreline and each side, the wall position (lateral distance of the LiDAR points from the
centreline, after a small pose correction) is compared with the reference run.  A wall counts as moved when the change is
> 10 cm in 2 neighbouring metres.  Tested with one wall shifted in the scans: 20 cm was found in 4 of 5 places
(missed at s 40-44), 12 cm in 0 of 3, so OK means 'no big change', not 'exactly the same'.  Needs scan.npz, loc_pose.csv and h2h_*.csv.
"""
import argparse, glob, os
import numpy as np, pandas as pd, yaml
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check_map_ref_0849.npz')
COURSE = 'src/f1tenth/installation/maps_real/Final1216L_l1207.npz'


def walls(run, mapdir, shift=None):
    Y = yaml.safe_load(open(os.path.join(mapdir, 'map.yaml'))); r = Y['resolution']; ox, oy = Y['origin'][:2]
    D = distance_transform_edt(np.array(Image.open(os.path.join(mapdir, Y['image'])).convert('L'))[::-1] >= 100) * r
    C = np.load(COURSE, allow_pickle=True); c = C['centerline'][:, :2]; wl, wr = C['w_left'], C['w_right']; rl = C['raceline'][:, :2]
    t = np.roll(c, -1, 0) - np.roll(c, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; n = np.c_[-t[:, 1], t[:, 0]]; tree = cKDTree(c)
    sc = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; sr = np.r_[0, np.cumsum(np.hypot(*np.diff(rl, axis=0).T))]
    Z = np.load(os.path.join(run, 'scan.npz'), allow_pickle=True); P = pd.read_csv(os.path.join(run, 'loc_pose.csv'))
    H = pd.read_csv(glob.glob(os.path.join(run, 'h2h_*.csv'))[0]).sort_values('t'); H = H[H.valid == 1]; ht = H.t.values
    tp = P['header.stamp'].values; yaw = np.unwrap(2 * np.arctan2(P['pose.orientation.z'], P['pose.orientation.w'])); px, py = P['pose.position.x'].values, P['pose.position.y'].values
    ts, R = Z['stamp'], Z['ranges']; A = float(np.ravel(Z['angle_min'])[0]) + float(np.ravel(Z['angle_increment'])[0]) * np.arange(R.shape[1])
    g = np.arange(-.15, .151, .05); dX, dY = [m.ravel()[:, None] for m in np.meshgrid(g, g)]; S, L, K = [], [], 0
    for k in range(0, len(ts), 3):
        T = ts[k]; j = np.searchsorted(tp, T); h = np.searchsorted(ht, T)
        if j < 1 or j >= len(tp) or tp[j] - tp[j - 1] > .1 or h < 1 or h >= len(H) or H.ego_v.values[h] < 1.: continue
        x, y, th = (np.interp(T, tp, v) for v in (px, py, yaw)); q = R[k]; ok = np.isfinite(q) & (q > .15) & (q < 5); q, b = q[ok], A[ok]
        if len(q) < 100: continue
        if shift:                                  # test only: one wall moved inward by shift = (s0, s1, side, metres)
            p = np.c_[x + q * np.cos(th + b), y + q * np.sin(th + b)]; i = tree.query(p)[1]; l = ((p - c[i]) * n[i]).sum(1)
            m = (sc[i] >= shift[0]) & (sc[i] < shift[1]) & (np.sign(l) == shift[2]) & (abs(l) < 1.6); p[m] -= n[i[m]] * shift[2] * shift[3]
            q = np.hypot(p[:, 0] - x, p[:, 1] - y); b = np.arctan2(p[:, 1] - y, p[:, 0] - x) - th
        best = (-1,)
        for d in np.deg2rad([-2, -1, 0, 1, 2]):
            X, Q = x + dX + q * np.cos(th + d + b), y + dY + q * np.sin(th + d + b); u, v = ((X - ox) / r).astype(int), ((Q - oy) / r).astype(int)
            m = (u >= 0) & (u < D.shape[1]) & (v >= 0) & (v < D.shape[0]); e = np.full(X.shape, 9.); e[m] = D[v[m], u[m]]; s = (e < .10).mean(1); i = s.argmax()
            if s[i] > best[0]: best = (s[i], X[i], Q[i])
        if best[0] < .5: continue
        p = np.c_[best[1], best[2]]; i = tree.query(p)[1]; l = ((p - c[i]) * n[i]).sum(1); w = np.where(l > 0, wl[i], wr[i]); m = abs(abs(l) - w) < .45
        S.append(sc[i[m]] * np.sign(l[m] + 1e-9)); L.append(abs(l[m]) - w[m]); K += 1
    S, L = np.concatenate(S), np.concatenate(L); N = int(np.ceil(sc[-1])); W = np.full((2, N), np.nan)
    for a, sd in enumerate((1, -1)):
        for b in range(N):
            m = (S * sd >= b) & (S * sd < b + 1)
            if m.sum() >= 40: W[a, b] = np.median(L[m])
    cs = np.array([sr[np.hypot(*(rl - c[np.argmin(abs(sc - b - .5))]).T).argmin()] for b in range(N)])
    return W, cs, K


def compare(W, cs, K, name):
    W0 = np.load(REF)['W']; d = W - W0; N = d.shape[1]; hit = []; seen = np.isfinite(W).mean() / max(np.isfinite(W0).mean(), 1e-9)
    for a, sd in enumerate(('left', 'right')):
        b = abs(d[a]) > .10; b &= np.roll(b, 1) | np.roll(b, -1)
        for k in np.nonzero(b)[0]: hit.append(f'  {sd:5s} wall at race-line s {cs[k]:4.1f}: {abs(d[a, k]) * 100:3.0f} cm {"outward" if d[a, k] > 0 else "inward (track narrower)"}')
    print(f'{name}: {K} scans, change vs 08:49 median {np.nanmedian(abs(d)) * 100:.1f} cm, p95 {np.nanpercentile(abs(d), 95) * 100:.1f} cm, walls seen {seen * 100:.0f} %')
    print('\n'.join(hit)) if hit else None
    print('RESULT: WALL MOVED -> re-map' if hit else 'RESULT: NOT ENOUGH WALLS SEEN -> drive one full lap' if seen < .9 else 'RESULT: OK, keep the map'); return hit


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('run'); ap.add_argument('--map', default='maps/run_1216_1335'); ap.add_argument('--save', action='store_true'); a = ap.parse_args()
    r = walls(a.run, a.map)
    if a.save: np.savez(REF, W=r[0]); print('saved', REF)
    else: compare(*r, a.run)
