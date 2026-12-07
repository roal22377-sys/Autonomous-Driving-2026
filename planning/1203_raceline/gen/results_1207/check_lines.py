'''Geometry check of a finished line set: every track has an MLTS line, per-side curvature over a 1 m span (3 points 0.5 m apart).
    python3 check_lines.py SET_DIR all_rels.txt'''
import sys, os, collections
import numpy as np
G, rels = sys.argv[1], [l.strip() for l in open(sys.argv[2])]
src = collections.Counter(); kl, kr, miss = [], [], []
for r in rels:
    f = os.path.join(G, r)
    if not os.path.exists(f):
        miss.append(r); continue
    z = np.load(f, allow_pickle=True); src[str(z.get('raceline_source'))] += 1
    p = z['raceline'][:, :2].astype(float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
    q = np.arange(0, s[-1], 0.05)
    Q = np.stack([np.interp(q, s, np.r_[p[:, 0], p[0, 0]]), np.interp(q, s, np.r_[p[:, 1], p[0, 1]])], 1)
    a, c = np.roll(Q, 10, 0), np.roll(Q, -10, 0)
    cr = (Q[:, 0] - a[:, 0]) * (c[:, 1] - Q[:, 1]) - (Q[:, 1] - a[:, 1]) * (c[:, 0] - Q[:, 0])
    k = 2 * cr / (np.linalg.norm(Q - a, axis=1) * np.linalg.norm(c - Q, axis=1) * np.linalg.norm(c - a, axis=1) + 1e-12)
    kl.append(k.max()); kr.append(-k.min())
kl, kr = np.array(kl), np.array(kr)
print('tracks', len(rels), 'with line', len(rels) - len(miss), 'missing', len(miss), dict(src))
print('left : min R %.3f m, p1 R %.3f m, over check 1.22x1.05: %d' % (1 / kl.max(), 1 / np.percentile(kl, 99), (kl > 1.22 * 1.05).sum()))
print('right: min R %.3f m, p1 R %.3f m, over check 1.10x1.05: %d' % (1 / kr.max(), 1 / np.percentile(kr, 99), (kr > 1.10 * 1.05).sum()))
for m in miss: print('missing', m)
