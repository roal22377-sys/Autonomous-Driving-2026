'''
(12/16) H2H detection in its OWN PROCESS.

On the car (12/16 run 1342) switching H2H on slowed the node from 34.8 to 27.5 commands/s while driving: the detection (about 10 ms of Python
/ numpy per scan on the Jetson) shares one GIL with the particle filter and the policy, also from its own thread. Here the newest scan + pose
goes to a child process through a small memory-mapped file (/dev/shm) and the newest result comes back the same way. The node only copies
~17 kB per scan and unpickles a small dict per result. Numpy only, Python 3.8, no ROS in the child, no multiprocessing module
(no fork of a threaded torch / rclpy process).

Layout: [input] seq, stamp, pose[3], n | ranges f8[NMAX] | angles f8[NMAX]   [output] seq, nbytes | pickle bytes.   seq odd = being written.
Single writer / single reader per block; a torn read (seq changed) is retried by the reader at the next poll.
'''
import mmap
import os
import pickle
import subprocess
import sys
import time

import numpy as np

NMAX, OUT = 2048, 1 << 16
I_HEAD = 8                                   # doubles: seq, stamp, x, y, yaw, n, spare, spare
IN_B = 8 * (I_HEAD + 2 * NMAX)
SIZE = IN_B + 16 + OUT


def cand_str(cand):
    return ';'.join(f'{x:.2f}:{y:.2f}:{n}:{sz:.2f}:{e:.2f}:{why}' for x, y, n, sz, e, why in cand)


def drops_str(drops):
    return ' '.join(f'{k}{n}' for k, n in drops.items() if n)


def csv_row(r, fields):
    def fmt(k):
        v = r.get(k)
        if v is None:
            return ''
        if isinstance(v, (np.ndarray, list, tuple)):
            return ' '.join(f'{float(q):.4g}' for q in v)
        if isinstance(v, (float, np.floating)):
            return f'{float(v):.4f}' if k in ('t', 'det_stamp') else f'{float(v):.4g}'
        return str(v)
    return ','.join(fmt(k) for k in fields) + '\n'


def _map(path):
    f = open(path, 'r+b')
    m = mmap.mmap(f.fileno(), SIZE)
    f.close()
    head = np.frombuffer(m, np.float64, I_HEAD, 0)
    seq_in = np.frombuffer(m, np.int64, 1, 0)
    rng = np.frombuffer(m, np.float64, NMAX, 8 * I_HEAD)
    ang = np.frombuffer(m, np.float64, NMAX, 8 * (I_HEAD + NMAX))
    out = np.frombuffer(m, np.int64, 2, IN_B)
    return m, head, seq_in, rng, ang, out


class DetectProcess:
    '''parent side. submit(): hand over the newest scan; poll(): the newest result or None; ok(): child alive, started and answering'''

    def __init__(self, course_npz, laser_x, cfg, hz=20.0, nice=5):
        base = '/dev/shm' if os.path.isdir('/dev/shm') else None
        import tempfile
        fd, self.path = tempfile.mkstemp(prefix='h2h_det_', dir=base)
        os.truncate(fd, SIZE)
        os.close(fd)
        self.m, self.head, self.seq_in, self.rng, self.ang, self.out = _map(self.path)
        self.k, self.last, self.ready = 0, 0, False
        self.t_sub, self.t_res = None, None
        env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', CUDA_VISIBLE_DEVICES='')
        blob = pickle.dumps(dict(course=os.path.abspath(course_npz), laser_x=float(laser_x), cfg=dict(cfg), hz=float(hz), nice=int(nice)), protocol=4)
        self.p = subprocess.Popen([sys.executable, os.path.abspath(__file__), self.path], stdin=subprocess.PIPE, env=env)
        self.p.stdin.write(len(blob).to_bytes(4, 'little') + blob)
        self.p.stdin.flush()
        # the pipe stays open: its end tells the child that the node is gone

    def submit(self, ranges, angles, pose, stamp):
        n = min(len(ranges), len(angles), NMAX)
        self.k += 2
        self.seq_in[0] = self.k - 1
        self.head[1], self.head[2], self.head[3], self.head[4], self.head[5] = stamp, pose[0], pose[1], pose[2], n
        self.rng[:n] = ranges[:n]
        self.ang[:n] = angles[:n]
        self.seq_in[0] = self.k
        self.t_sub = time.perf_counter()

    def poll(self):
        s = int(self.out[0])
        if s == self.last or s & 1:
            return None
        n = int(self.out[1])
        b = self.m[IN_B + 16:IN_B + 16 + n]
        if int(self.out[0]) != s:
            return None
        self.last = s
        r = pickle.loads(b)
        self.t_res = time.perf_counter()
        self.ready = True                    # any message (the first result may overwrite the 'ready' note before it is read)
        return None if isinstance(r, str) else r

    def ok(self, max_wait=1.0):
        if self.p.poll() is not None:
            return False
        if not self.ready:
            return False
        return self.t_sub is None or self.t_res is None or self.t_sub - self.t_res < max_wait

    def close(self):
        try:
            self.p.stdin.close()                     # the child sees the end of the pipe and stops
            self.p.wait(timeout=1.0)
        except Exception:      # noqa: BLE001
            try:
                self.p.terminate()
            except OSError:
                pass
        try:
            os.unlink(self.path)
        except OSError:
            pass


def child(path):
    fd = sys.stdin.fileno()

    def need(n):
        b = b''
        while len(b) < n:
            q = os.read(fd, n - len(b))
            if not q:
                raise SystemExit
            b += q
        return b
    a = pickle.loads(need(int.from_bytes(need(4), 'little')))
    os.set_blocking(fd, False)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))      # src/f1tenth
    try:
        os.nice(a['nice'])
    except OSError:
        pass
    from utils.h2h.detect import CourseMap, Detector
    m, head, seq_in, rng, ang, out = _map(path)
    det = Detector(CourseMap(a['course']), a['laser_x'], a['cfg'])
    scale = float(os.environ.get('H2H_PROC_SCALE', '1') or 1)          # tools/loc_rate_bench.py only
    k = [0]

    def put(r):
        b = pickle.dumps(r, protocol=4)
        if len(b) > OUT:
            r['cand'] = []
            b = pickle.dumps(r, protocol=4)
        k[0] += 2
        out[0] = k[0] - 1
        m[IN_B + 16:IN_B + 16 + len(b)] = b
        out[1] = len(b)
        out[0] = k[0]
    put('ready')
    last, t_next, n_idle = 0, 0.0, 0
    min_dt = (1.0 / a['hz'] if a['hz'] > 0 else 0.0) / scale
    while True:
        s = int(seq_in[0])
        now = time.perf_counter()
        if s == last or s & 1 or now < t_next:
            n_idle += 1
            if n_idle % 50 == 0:
                try:
                    if not os.read(fd, 1):                             # end of the pipe: the node closed it or is gone
                        try:
                            os.unlink(path)
                        except OSError:
                            pass
                        return
                except BlockingIOError:
                    pass
            time.sleep(0.002 / scale)
            continue
        n = int(head[5])
        stamp, pose, r, g = float(head[1]), np.array(head[2:5]), rng[:n].copy(), ang[:n].copy()
        if int(seq_in[0]) != s:
            continue
        last, t_next = s, now + min_dt
        try:
            t0 = time.perf_counter()
            res = det.detect(r, g, pose)
            res['stamp'], res['pose'] = stamp, np.array(pose[:3], float)
            res['ms'] = (time.perf_counter() - t0) * 1e3
            res['cand_s'], res['drops_s'] = cand_str(res['cand']), drops_str(res['drops'])
            put(res)
        except Exception as e:      # noqa: BLE001
            print(f'[h2h] detection process: {e!r}', file=sys.stderr, flush=True)


if __name__ == '__main__':
    try:
        child(sys.argv[1])
    except KeyboardInterrupt:
        pass
