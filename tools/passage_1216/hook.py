'''GpuF1Env subclass: the passage tracker replaces the hybrid expert inside the window (evaluation only, numpy on the CPU)'''
import numpy as np, torch
import stsim as S, geom as G
from tracker import Tables, Tracker, wrap


def make_env(Base, tab, win, opt):
    T = Tables(tab); lo, hi = (float(q) for q in (win or '21.0:38.0').split(':'))
    o = {k: (v if k == 'gain' else float(v)) for k, v in opt.items() if k not in ('noise', 'bias', 'white', 'yawn', 'yawb', 'holdover')}
    nz = opt.get('noise', 'own'); sb, sw, yn, yb = (float(opt.get(k, d)) for k, d in (('bias', .02), ('white', .02), ('yawn', 1.), ('yawb', 1.)))

    class Env(Base):
        HYBRID_WIN = (0., 1.)

        def hybrid_mask(self):
            n = self.N; st = self.state.numpy()
            if not hasattr(self, 'tk'):
                self.tk = Tracker(T, n, **o); self.g_ = np.random.default_rng(12345); self.b_ = self.g_.normal(size=(n, 3))*[sb, sb, np.radians(yb)]
                self.was = np.zeros(n, bool); self.hintv = np.zeros(n); self.log_ = []; self.age = np.zeros(n)
                u0 = np.zeros(n); v0 = np.zeros(n)
            else:
                u0 = S.link(self.last_action[:, 0].numpy(), self.tk.p); v0 = self.prev_speed_cmd.numpy().copy()
                vv = st[:, 3]; v0 = np.where((vv < .3) & (v0 > 0) & (v0 < 2.), 2., v0)
            tk = self.tk; tk.push(u0, v0)
            a = np.exp(-S.DT/.5); self.b_ = a*self.b_+np.sqrt(1-a*a)*self.g_.normal(size=(n, 3))*[sb, sb, np.radians(yb)]
            if nz == 'own':
                z = np.c_[st[:, :2]+self.b_[:, :2]+self.g_.normal(size=(n, 2))*sw, st[:, 4]+self.b_[:, 2]+self.g_.normal(size=n)*np.radians(yn)]
            else:                       # the env's localization noise (OU 5 cm / 1 deg, 1 cm jitter, turn-rate dependent heading jitter)
                lo_ = self.loc_off.numpy(); sdj = np.radians((2.1+1.4*abs(st[:, 5]))*self.yaw_jit.numpy())
                z = np.c_[st[:, :2]+lo_[:, :2]+self.g_.normal(size=(n, 2))*.01, st[:, 4]+lo_[:, 2]+self.g_.normal(size=n)*sdj]
            vm = st[:, 3]*self.speed_scale.numpy()+self.g_.normal(size=n)*.06
            z = np.c_[z, vm]
            new = (self.elapsed.numpy() <= self.dt*1.5) | (tk.x is None)
            if tk.x is None: tk.update(z)
            if new.any(): tk.reset(new, z)
            rx = ~getattr(self, 'drop_mask', np.zeros(n, bool)); self.rx = rx
            tk.update(z, rx)
            # window by the lspr progress of the estimated pose
            s, e = G.proj(tk.x[:, :2])
            s = np.where(s < lo, s+G.L, s); m = (s <= hi) & (abs(e) < 1.2)
            ent = m & ~self.was
            self.was = m; self.sprog = s
            return torch.as_tensor(m)

        def expert_action(self, *a, **k):
            tk = self.tk; tk.hint = None
            u, v = tk.command(lambda vp, v, x3: np.clip(v, vp-np.where(x3 < 3., 3., 9.)*S.DT, vp+6.*S.DT))
            lim_ = lambda vp, v, x3: np.clip(v, vp-np.where(x3 < 3., 3., 9.)*S.DT, vp+6.*S.DT)
            if not self.rx.all() or hasattr(self, 'nu'):                      # scans the node lost: the command predicted one scan before (hold-over)
                ho = float(opt.get('holdover', 1)) > 0
                u = np.where(self.rx, u, self.nu if (ho and hasattr(self, 'nu')) else tk.uq[:, 0]); v = np.where(self.rx, v, self.nv if (ho and hasattr(self, 'nu')) else tk.vq[:, 0])
            self.nu, self.nv = tk.ahead(u, v, lim_)
            x = S.unlink(u)
            return torch.as_tensor(np.stack([x, np.clip((v-4.25)/3.75, -1, 1)], 1))

        def pass_report(self):
            d = self.tk.dhat; print('   delay estimate at the end: true', self.steer_delay.numpy()[:12], 'est', np.round(d[:12], 2), 'rms err %.3f' % np.sqrt(np.mean((d-self.steer_delay.numpy())**2)))
    return Env
