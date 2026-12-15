R='/home/daehyeok/projects/ad_carnext'; D='/tmp/claude-1000/s/822700645467/scratchpad/shortcut'
s=open(R+'/tools/agent_sim_h2h.py').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
rep("REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))",f"REPO = '{R}'")
rep("    import agent_replay as AR\n",f"""    import agent_replay as AR
    if os.environ.get('NODE_FILE'):
        AR.NODE = os.environ['NODE_FILE']
    sys.path.insert(0, REPO + '/src/f1tenth')
    import utils, importlib.util as _iu
    sp_ = _iu.spec_from_file_location('utils.passage_tracker', '{D}/car/passage_tracker.py'); m_ = _iu.module_from_spec(sp_)
    sys.modules['utils.passage_tracker'] = m_; sp_.loader.exec_module(m_); utils.passage_tracker = m_
""")
# options for this test: sim car parameters (SIMSET) and start range (START_S lo:hi = standing starts on the line at lspr s)
rep("    env.min_speed = 0.0          # the car","""    simset = dict(kv.split('=') for kv in os.environ.get('SIMSET', '').split(',') if kv)
    orig_reset = env.reset
    def reset_(*a, **k):
        r_ = orig_reset(*a, **k)
        for kk, vv in simset.items():
            if kk.startswith('P_'):
                env.P[kk[2:]] = float(vv)
                continue
            t_ = getattr(env, kk)
            t_[:] = int(vv) if t_.dtype == torch.int64 else float(vv)
            if kk == 'C_Sf':
                env.C_Sf_L[:] = float(vv)
        return r_
    env.reset = reset_
    env.min_speed = 0.0          # the car""")
rep("        pa.send(dict(cmd='reset'))\n        st = pa.recv()\n        # localize","""        if os.environ.get('START_S'):                # standing starts inside / before the passage (lspr s), small offsets
            lo_, hi_ = (float(q) for q in os.environ['START_S'].split(':'))
            s0_ = lo_ + (hi_ - lo_) * ((r + 0.5) / a.runs)
            pa.send(dict(cmd='reset_at', s=s0_, d=float(rng.uniform(-0.05, 0.05)), dyaw_deg=float(rng.uniform(-4, 4))))
        else:
            pa.send(dict(cmd='reset'))
        st = pa.recv()
        # localize""")
rep("            s = Scan()\n            s.header.stamp = float(t)\n            s.ranges = list(rr)\n            n0 = len(drive_pub.msgs)\n            scan_cb(s)\n            return drive_pub.msgs[-1] if len(drive_pub.msgs) > n0 else None\n\n        if os.environ.get('START_S')",'''            if float(os.environ.get('SKEW', 0)) > 0:       # the LiDAR turns while the car moves: first beam = SKEW s before the last
                pv_ = getattr(feed, 'prev', None)
                cur = rr.copy()
                if pv_ is not None:
                    f_ = 1.0 - (1.0 - np.arange(CAR_N) / (CAR_N - 1.0)) * float(os.environ['SKEW']) / dt
                    both = np.isfinite(pv_) & np.isfinite(cur) & (np.abs(pv_ - cur) < .4)
                    rr = np.where(both, pv_ * (1 - f_) + cur * f_, cur)
                feed.prev = cur
            if float(os.environ.get('DROP', 0)) > 0 and rng.random() < float(os.environ['DROP']) and getattr(feed, 'nd', 0) < 2 and t > 2.0:
                feed.nd = getattr(feed, 'nd', 0) + 1
                nx_ = getattr(node, 'ptk_next', None)
                return node.ptkHoldover(nx_[0]) if nx_ is not None and not node.ptk_auto else None      # scan lost: the hold-over or the last command
            feed.nd = 0
            s = Scan()
            s.header.stamp = float(t)
            s.ranges = list(rr)
            n0 = len(drive_pub.msgs)
            scan_cb(s)
            return drive_pub.msgs[-1] if len(drive_pub.msgs) > n0 else None

        if os.environ.get('START_S')''')
rep("        install_filters(node, a, dt)\n        odom_cb",'''        install_filters(node, a, dt)
        if float(os.environ.get('PFNOISE', 0)) > 0 and getattr(node, 'ptk', None) is not None:     # pose jitter of the car's particle filter (yaw deg, 12/15-16 logs)
            ref0 = node.carpv.ref_pose
            def ref_(p, _r=ref0):
                q = list(_r(p)); sg = float(os.environ['PFNOISE']); q[2] += np.radians(sg) * rng.normal() * (3.0 if rng.random() < .1 else 1.0)
                q[0] += rng.normal() * .05; q[1] += rng.normal() * .05
                return tuple(q)
            node.ptk_ref = ref_
        if getattr(node, 'ptk', None) is not None:
            node.ptk_auto = False                         # simulated time: the harness calls the hold-over itself
        odom_cb''')
open(D+'/car/agent_sim_ptk.py','w').write(s)
