#!/usr/bin/env python3
"""Keyboard driving for mapping (12/15): hold several keys at once, speed capped (default 1.5 m/s).

The PC window (pygame) reads which keys are held, every frame, so W + A (forward + left) works together, unlike
the terminal key_teleop that only sees the last auto-repeated key. It streams "SPEED STEER" lines at 30 Hz over
ssh into tools/key_drive_car.py on the car, which publishes /teleop (top mux priority) and stops the car by itself
if the lines stop for 0.3 s (window closed, Wi-Fi drop, PC hang).

    tools/map_session.sh --keys          # bringup + bag (mapping session) + this window
    python3 tools/map_keys.py [--max 1.5] [--host jowonjun@10.106.0.73]
    python3 tools/map_keys.py --selftest # logic check, no window, no car

Keys (hold):  W / Up = forward    S / Down = reverse (0.8 m/s max)    A / Left = left    D / Right = right
              Shift = half steering (gentle curves)    1 / 2 / 3 = speed 0.8 / 1.2 / cap
              Space = brake (speed 0 while held)       Esc / Q / closing the window = stop and quit
"""
import argparse, os, subprocess, sys, threading, time

STEER_FULL = 0.6       # /teleop full lock (keyboard_to_ackermann_drive uses the same value)
ACC = 1.0              # m/s^2 speed ramp up
DEC = 2.5              # m/s^2 ramp down (release / brake)
STEER_RATE = 2.4       # /teleop units per second (full left -> full right in 0.5 s)
REV_MAX = 0.8
SEND_HZ = 30.0


class Driver:
    """Keys held -> (speed, steer) with ramps. Pure logic: tested by --selftest."""

    def __init__(self, cap):
        self.cap = cap
        self.level = cap
        self.v = 0.0
        self.s = 0.0

    def step(self, keys, dt):
        """keys: set of 'fwd', 'rev', 'left', 'right', 'half', 'brake', 'l1', 'l2', 'l3'."""
        if 'l1' in keys:
            self.level = min(0.8, self.cap)
        elif 'l2' in keys:
            self.level = min(1.2, self.cap)
        elif 'l3' in keys:
            self.level = self.cap
        fwd, rev = 'fwd' in keys, 'rev' in keys
        if 'brake' in keys or fwd == rev:
            tv = 0.0
        elif fwd:
            tv = self.level
        else:
            tv = -min(REV_MAX, self.level)
        if (self.v > 0 and tv < 0) or (self.v < 0 and tv > 0):
            tv = 0.0                       # pass through zero before changing direction
        rate = ACC if abs(tv) > abs(self.v) else DEC
        dv = tv - self.v
        self.v += max(-rate * dt, min(rate * dt, dv))
        left, right = 'left' in keys, 'right' in keys
        ts = 0.0 if left == right else (STEER_FULL if left else -STEER_FULL)
        if 'half' in keys:
            ts *= 0.5
        ds = ts - self.s
        self.s += max(-STEER_RATE * dt, min(STEER_RATE * dt, ds))
        if abs(self.v) < 1e-3 and not (fwd or rev):
            self.v = 0.0
        return self.v, self.s


def selftest():
    ok = True

    def check(name, cond):
        nonlocal ok
        print(('PASS ' if cond else 'FAIL ') + name)
        ok &= bool(cond)

    d = Driver(1.5)
    for _ in range(300):
        v, s = d.step({'fwd', 'left'}, 1 / 30)
    check('forward + left together: speed reaches cap 1.5', abs(v - 1.5) < 1e-6)
    check('forward + left together: full left lock', abs(s - STEER_FULL) < 1e-6)
    for _ in range(300):
        v, s = d.step({'fwd', 'right', 'half'}, 1 / 30)
    check('forward + right + shift: half right', abs(s + STEER_FULL / 2) < 1e-6 and abs(v - 1.5) < 1e-6)
    t = 0
    while d.v > 0 and t < 300:
        d.step({'brake', 'fwd'}, 1 / 30); t += 1
    check('space brakes to 0 within 1 s from 1.5 m/s', d.v == 0 and t <= 31)
    for _ in range(300):
        v, _ = d.step({'rev'}, 1 / 30)
    check('reverse capped at 0.8', abs(v + 0.8) < 1e-6)
    d2 = Driver(5.0)
    for _ in range(600):
        v, _ = d2.step({'fwd'}, 1 / 30)
    check('cap argument respected (car side clamps to <= 2.0 again)', abs(v - 5.0) < 1e-6)
    d3 = Driver(1.5)
    for _ in range(300):
        d3.step({'fwd', 'l1'}, 1 / 30)
    check('key 1 = 0.8 m/s', abs(d3.v - 0.8) < 1e-6)
    d4 = Driver(1.5)
    for _ in range(300):
        d4.step({'fwd'}, 1 / 30)
    v_prev = d4.v; d4.step({'rev'}, 1 / 30)
    check('fwd -> rev passes through zero (no instant reverse)', 0 <= d4.v < v_prev)
    d5 = Driver(1.5)
    for _ in range(300):
        d5.step({'left', 'right'}, 1 / 30)
    check('left + right = straight, no keys = stopped', d5.s == 0 and d5.v == 0)
    print('SELFTEST', 'OK' if ok else 'FAILED')
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--max', type=float, default=1.5, help='forward speed cap [m/s] (car side clamps to 2.0)')
    ap.add_argument('--host', default=os.environ.get('CAR_HOST', 'jowonjun@10.106.0.73'))
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--dry', action='store_true', help='window only, print commands instead of sending')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest() else 1)

    import pygame
    car_env = ('source /opt/ros/foxy/setup.bash && cd ~/ros2_ws && source install/setup.bash && '
               'export ROS_DOMAIN_ID=6 && exec python3 -u tools/key_drive_car.py --max %.2f' % a.max)
    proc = None
    status = {'line': 'starting', 't': time.monotonic()}
    if not a.dry:
        proc = subprocess.Popen(['ssh', '-T', '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=2',
                                 '-o', 'ServerAliveCountMax=2', a.host, car_env],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                text=True, bufsize=1)

        def reader():
            for line in proc.stderr:
                status['line'] = line.strip()
                status['t'] = time.monotonic()
        threading.Thread(target=reader, daemon=True).start()

    pygame.init()
    scr = pygame.display.set_mode((640, 360))
    pygame.display.set_caption('MAP KEYS  W/A/S/D or arrows (hold several)  Space=brake  Esc=quit')
    font = pygame.font.SysFont('monospace', 22)
    small = pygame.font.SysFont('monospace', 16)
    d = Driver(a.max)
    clock = pygame.time.Clock()
    K = pygame
    running = True
    sent_err = False
    while running:
        dt = clock.tick(SEND_HZ) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key in (K.K_ESCAPE, K.K_q)):
                running = False
        p = pygame.key.get_pressed()
        keys = set()
        if p[K.K_w] or p[K.K_UP]: keys.add('fwd')
        if p[K.K_s] or p[K.K_DOWN]: keys.add('rev')
        if p[K.K_a] or p[K.K_LEFT]: keys.add('left')
        if p[K.K_d] or p[K.K_RIGHT]: keys.add('right')
        if p[K.K_LSHIFT] or p[K.K_RSHIFT]: keys.add('half')
        if p[K.K_SPACE]: keys.add('brake')
        if p[K.K_1]: keys.add('l1')
        if p[K.K_2]: keys.add('l2')
        if p[K.K_3]: keys.add('l3')
        if not pygame.key.get_focused():
            keys = {'brake'}                       # window lost focus -> brake
        v, s = d.step(keys, dt) if running else (0.0, 0.0)
        line = f'{v:.3f} {s:.3f}\n'
        if a.dry:
            print(line.strip(), flush=True)
        elif proc and proc.poll() is None:
            try:
                proc.stdin.write(line); proc.stdin.flush()
            except (BrokenPipeError, OSError):
                sent_err = True
        link_ok = (a.dry or (proc and proc.poll() is None and not sent_err
                             and time.monotonic() - status['t'] < 1.5 and 'DEAD' not in status['line']))
        scr.fill((20, 60, 20) if link_ok else (90, 20, 20))
        rows = [f'speed {v:+.2f} m/s   (level {d.level:.1f}, cap {a.max:.1f})',
                f'steer {s:+.2f}  ({"LEFT" if s > 0.05 else "RIGHT" if s < -0.05 else "straight"})',
                'keys: ' + (' '.join(sorted(k for k in keys if not k.startswith('l'))) or '-'),
                'CAR LINK OK' if link_ok else 'CAR LINK LOST -> car stops by itself',
                'car: ' + status['line'][:48]]
        for i, r in enumerate(rows):
            scr.blit(font.render(r, True, (255, 255, 255)), (16, 16 + 38 * i))
        help_rows = ['W/Up fwd  S/Down rev  A/Left  D/Right  (hold together)',
                     'Shift half steer  1/2/3 speed 0.8/1.2/cap  Space brake  Esc quit',
                     'Keep this window focused: losing focus = brake']
        for i, r in enumerate(help_rows):
            scr.blit(small.render(r, True, (220, 220, 160)), (16, 228 + 24 * i))
        pygame.display.flip()
    if proc:
        try:
            for _ in range(10):
                proc.stdin.write('0 0\n'); proc.stdin.flush(); time.sleep(0.03)
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate()
    pygame.quit()


if __name__ == '__main__':
    main()
