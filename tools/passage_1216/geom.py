'''map / line helpers: exact body-rectangle (0.60 x 0.30) distance to occupied 5 cm cells, lspr progress projection'''
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import binary_dilation
from scipy.spatial import cKDTree
SP = '/tmp/claude-1000/s/822700645467/scratchpad'
Z = np.load(SP+'/tsetF/maps_real/Final1215S_lspr.npz')
RES = .05
_wall = Z['occupancy'] == 0
obs = (np.argwhere(_wall & binary_dilation(~_wall))[:, ::-1]+.5)*RES+Z['origin'][:2]
tree = cKDTree(obs)
_p = Z['raceline'].astype(float)
_p = np.vstack((_p, _p[0]))
D = np.r_[0, np.cumsum(np.linalg.norm(np.diff(_p, axis=0), axis=1))]
F = CubicSpline(D, _p, axis=0, bc_type='periodic')
L = D[-1]
_gs = np.arange(0, L, .01)
_gt = cKDTree(F(_gs))
CORN = np.array([[.29, .15], [.29, -.15], [-.31, .15], [-.31, -.15]])   # CG -> bumpers (front axle .19 + .10, rear .15 + .16)


def gap(xy, h, side=False, k=80):
    '''distance body rectangle - nearest occupied cell square'''
    c = np.cos(h)[:, None]; s = np.sin(h)[:, None]
    dx, dy = np.moveaxis(obs[tree.query(xy, k)[1]]-xy[:, None, :], -1, 0)
    u = dx*c+dy*s; v = -dx*s+dy*c
    d = np.full_like(dx, 1e9)
    for i in (-.025, .025):
        for j in (-.025, .025):
            d = np.minimum(d, np.hypot(np.maximum(abs(u+.01+i*c+j*s)-.30, 0), np.maximum(abs(v-i*s+j*c)-.15, 0)))
    for a, b in CORN:
        d = np.minimum(d, np.hypot(np.maximum(abs(dx-a*c+b*s)-.025, 0), np.maximum(abs(dy-a*s-b*c)-.025, 0)))
    if side:
        return np.stack([np.min(np.where(sg*v >= 0, d, np.inf), 1) for sg in (1, -1)], 1)
    return d.min(1)


def proj(xy):
    a = _gt.query(xy)[1]*.01
    for _ in range(4):
        a = a+np.sum((xy-F(a))*F(a, 1), axis=1)
    return a % L, np.sum((xy-F(a))*F(a, 1)[:, ::-1]*[-1, 1], axis=1)


def yawl(s):
    a = F(s, 1); return np.arctan2(a[..., 1], a[..., 0])


def curv(s):
    a = F(s, 1); b = F(s, 2)
    return (a[..., 0]*b[..., 1]-a[..., 1]*b[..., 0])/np.linalg.norm(a, axis=-1)**3


def wrap(a): return (a+np.pi) % (2*np.pi)-np.pi
