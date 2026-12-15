'''scan-to-map pose refinement with a motion-model prior (numpy, one scan)'''
import math
import numpy as np


class ScanLoc:
    def __init__(self, course_npz, laser=0.17, stride=3, rmax=8.0, dmax=.25, huber=.04, it=5, inflate=1):
        from scipy import ndimage
        z = np.load(course_npz)
        free = np.asarray(z['occupancy']) > 128
        self.res = r = float(z['resolution']); self.org = np.asarray(z['origin'], float)[:2]
        d = np.where(free, ndimage.distance_transform_edt(free)-.5, -(ndimage.distance_transform_edt(~free)-.5))*r     # + free, - wall, 0 at the wall face
        self.sd = ndimage.gaussian_filter(d, .6)
        gy, gx = np.gradient(self.sd, r); self.gx, self.gy = gx, gy
        self.H, self.W = d.shape
        self.laser, self.stride, self.rmax, self.dmax, self.huber, self.it = laser, stride, rmax, dmax, huber, it

    def lookup(self, x, y):
        u = (x-self.org[0])/self.res-.5; v = (y-self.org[1])/self.res-.5
        u = np.clip(u, 0, self.W-1.001); v = np.clip(v, 0, self.H-1.001)
        i, j = v.astype(int), u.astype(int); a, b = v-i, u-j
        w00, w01, w10, w11 = (1-a)*(1-b), (1-a)*b, a*(1-b), a*b
        f = lambda t: t[i, j]*w00+t[i, j+1]*w01+t[i+1, j]*w10+t[i+1, j+1]*w11
        return f(self.sd), f(self.gx), f(self.gy)

    def points(self, ranges, angles, v=0., r=0., skew=0.):
        '''laser-frame points; motion over the scan removed (skew = time of the last beam relative to the first [s], pose = at the END)'''
        ranges = np.asarray(ranges, float)[::self.stride]; a = np.asarray(angles, float)[::self.stride]
        ok = np.isfinite(ranges) & (ranges > .12) & (ranges < self.rmax)
        n = len(ranges); t = (np.arange(n)/max(n-1, 1)-1.)*skew           # <= 0 : before the end of the scan
        q = ranges[ok]; a = a[ok]; t = t[ok]
        x, y = q*np.cos(a), q*np.sin(a)
        if skew:
            th = r*t; dx = v*t; c, s = np.cos(th), np.sin(th)
            # laser moves with the body: position of the laser at t relative to the laser at the end (body frame at the end)
            lx = dx-self.laser*(1-c); ly = self.laser*s
            x, y = lx+c*x-s*y, ly+s*x+c*y
        return x, y

    def align(self, x, y, pose, sig=(.05, .05, .05), sr=.03):
        '''pose (x, y, yaw) of the CG predicted for this scan -> (refined pose, info dict)'''
        yaw = pose[2]; lx = pose[0]+self.laser*math.cos(yaw); ly = pose[1]+self.laser*math.sin(yaw)
        T = np.zeros(3); P0 = np.diag(1/np.asarray(sig)**2); n = len(x)
        if n < 40: return pose, dict(ok=False, n=n, rms=9.)
        ds = max(n/60., 1.)                                     # the beams are correlated (map errors): at most ~60 independent ones
        for k in range(self.it):
            th = yaw+T[2]; c, s = math.cos(th), math.sin(th)
            rx, ry = c*x-s*y, s*x+c*y
            e, gx, gy = self.lookup(lx+T[0]+rx, ly+T[1]+ry)
            J = np.column_stack([gx, gy, gx*-ry+gy*rx]); ar = np.abs(e)
            w = np.where(ar < self.huber, 1., self.huber/np.maximum(ar, 1e-9))*(ar < (self.dmax if k else 2*self.dmax))
            A = (J*w[:, None]).T@J/(sr*sr*ds)+P0; g = (J*w[:, None]).T@e/(sr*sr*ds)+P0@T
            dT = np.linalg.solve(A, g); T = T-dT
            if abs(dT).max() < 2e-4: break
        m = ar < self.dmax
        C = np.linalg.inv(A)
        yw = yaw+T[2]; X = lx+T[0]-self.laser*math.cos(yw); Y = ly+T[1]-self.laser*math.sin(yw)
        return (X, Y, yw), dict(ok=bool(m.mean() > .5 and m.sum() >= 40), n=int(n), frac=float(m.mean()), rms=float(np.sqrt(np.mean(e[m]**2))) if m.any() else 9., T=T, C=C)
