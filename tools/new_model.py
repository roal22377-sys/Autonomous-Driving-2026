#!/usr/bin/env python3
'''(12/17) ONE COMMAND: a 5090 checkpoint -> a car build on top of build 94, checked in the node simulator. Nothing is pushed.

    ~/venv/f1tenth/bin/python tools/new_model.py 804@12M                 # newest commit of the 5090 branch, next free build number >= 96
    ~/venv/f1tenth/bin/python tools/new_model.py 804@latest --wait 30    # wait up to 30 min until a checkpoint is there
    ~/venv/f1tenth/bin/python tools/new_model.py 804@12M --commit_only   # car-next moved: the same commit on its new tip (sims kept)
    ~/venv/f1tenth/bin/python tools/new_model.py 800@27M --base 85       # on another base build

1 takes results/rma_final/<run>/adapt/eval<step>M.pt from origin/claude/1214-rtx5090 (the car package is a byte copy: 767@38M was made so),
  refuses an old file (run numbers were reused: 404 / 405 of 12/15), another network layout or observation scale than the base model
2 node sim, paired seeds, base and candidate on the same code: solo 6 runs x 5 laps, obst 4, rearstart 4 (simlock.sh -p). The base result is
  kept per code version, so only the first candidate pays for it
3 PASS = no crash / contact, every run finished, 5-lap total (standing start -> 5 laps) faster, HP-S2 (s 4.8-17.3) median and p90 not worse,
  wall clearance not worse than 2 cm below the base
4 local branch claude/1217-model-<run>-<step>M = car-next + model + config + today.sh entry; prints the push command'''
import argparse, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = '/home/daehyeok/claude_scratch_1217/newmodel'
LOCK = '/home/daehyeok/claude_scratch_1217/simlock.sh'
PY = '/home/daehyeok/venv/f1tenth-gpu/bin/python'
TIP, B90 = 'origin/claude/1205-car-next', 'origin/claude/1214-rtx5090'
CF = 'src/f1tenth_ros/f1tenth_stack/config/agent_preview_race675g_finL_vgm_h2h_fastrel_b{}.yaml'
RES = 'src/f1tenth/results/'
JOBS = [('solo71', 'solo', 71, 2), ('solo72', 'solo', 72, 2), ('solo73', 'solo', 73, 2), ('obst', 'obst', 71, 4), ('rear', 'rearstart', 71, 4)]


def git(*a, raw=False, env=None, inp=None):
    r = subprocess.run(['git', *a], cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, input=inp)
    if r.returncode:
        raise SystemExit(f'[new_model] git {" ".join(a)[:150]}: {r.stderr.decode()[:300]}')
    return r.stdout if raw else r.stdout.decode().strip()


def fetch():
    subprocess.run(['git', 'fetch', '-q', 'origin', 'claude/1205-car-next', 'claude/1214-rtx5090'], cwd=REPO)


def steps_of(run):
    d = f'{RES}rma_final/{run}/adapt/'
    return sorted(int(m.group(1)) for f in git('ls-tree', '-r', '--name-only', B90, '--', d).split('\n') for m in [re.search(r'eval(\d+)M\.pt$', f)] if m)


def ctime(path):
    return int(git('log', '-1', '--format=%ct', B90, '--', path) or 0)


def layout(path):
    sys.path.insert(0, os.path.join(REPO, 'src/f1tenth'))
    import torch
    import utils.rma_nets      # noqa: F401  (pickled classes)
    ck = torch.load(path, map_location='cpu', weights_only=False)      # (our own 5090's file, loaded the same way on the car)
    sd = {f'{m}.{k}': v for m in ('base_module', 'phi_module') for k, v in ck[m].state_dict().items()}
    if not all(bool(torch.isfinite(v).all()) for v in sd.values() if v.is_floating_point()):
        raise SystemExit(f'[new_model] {path}: NaN / inf weights')
    return dict(hist=int(ck['hist']), z=int(ck['z_dim']), shapes={k: tuple(v.shape) for k, v in sd.items()}), sd


# ---- sims
def run_jobs(snap, cfg, out):
    os.makedirs(out, exist_ok=True)

    def one(j):
        tag, sc, seed, n = j
        t0 = time.time()
        while subprocess.run(['pgrep', '-f', '--', f'--out {out} --tag {tag} '], stdout=subprocess.DEVNULL).returncode == 0:
            time.sleep(2)                      # another candidate's run is making the same (base) result
        if os.path.exists(f'{out}/{tag}_{sc}.json'):
            return tag, 0, 0.0
        with open(f'{out}/{tag}.log', 'w') as lf:
            rc = subprocess.call([LOCK, '-p', 'timeout', '900', PY, 'tools/agent_sim_h2h.py', '--scenario', sc, '--paired', '--seed', str(seed), '--runs',
                                  str(n), '--laps', '5', '--out', out, '--tag', tag, '--config', cfg], cwd=snap, stdout=lf, stderr=subprocess.STDOUT,
                                 env=dict(os.environ, SIM_PHYS='car'))
        print(f'[new_model] {os.path.basename(out)} {tag}: rc {rc}, {time.time() - t0:.0f} s with the queue ({time.strftime("%T")})', flush=True)
        return tag, rc, time.time() - t0
    return one


# ---- scores (HP-S2 as lap/wscore.py: progress on the race line, s 4.8 -> 17.3)
class Course:
    def __init__(self, npz):
        from scipy.ndimage import distance_transform_edt
        from scipy.spatial import cKDTree
        z = np.load(npz); rl = z['raceline'].astype(float)
        self.rl, self.o, self.r = rl, z['origin'], float(z['resolution'])
        self.E = distance_transform_edt(z['occupancy'] > 0) * self.r
        self.L = float(np.hypot(*(np.roll(rl, -1, 0) - rl).T).sum())
        self.q, self.T = np.r_[0, np.cumsum(np.hypot(*np.diff(rl, axis=0).T))], cKDTree(rl)

    def score(self, a):
        from scipy.ndimage import map_coordinates
        t, x, y, v, L = a[:, 0], a[:, 1], a[:, 2], a[:, 3], self.L
        s = self.q[self.T.query(np.c_[x, y])[1]]
        u = np.unwrap(s * 2 * np.pi / L) * L / 2 / np.pi
        up = np.maximum.accumulate(u); g = np.r_[True, np.diff(up) > 1e-6]
        cr = lambda S: float(np.interp(S, up[g], t[g], left=np.nan, right=np.nan))
        c = map_coordinates(self.E, [(y - self.o[1]) / self.r, (x - self.o[0]) / self.r], order=1, mode='nearest')
        hp = [cr(n * L + 17.3) - cr(n * L + 4.8) for n in range(int(u[0] // L), int(u[-1] // L) + 1)]
        return dict(total5=cr(u[0] + 5 * L) - t[0], hp=[h if np.isfinite(h) else None for h in hp], clr=float(c[v > 0.5].min()) - 0.15)


def collect(out, C):
    r = dict(solo={}, bad=[], obst=[], rear=[])
    for tag, sc, seed, n in JOBS:
        f = f'{out}/{tag}_{sc}.json'
        if not os.path.exists(f):
            r['bad'].append(f'{tag}: no result (see {out}/{tag}.log)'); continue
        rows = json.load(open(f))
        if len(rows) != n:
            r['bad'].append(f'{tag}: {len(rows)} of {n} runs')
        z = np.load(f'{out}/{tag}_solo.npz') if sc == 'solo' else None
        for k, w in enumerate(rows):
            hit = any(w.get(q) for q in ('crash', 'contact', 'box_contact', 'sim_contact'))
            if hit:
                r['bad'].append(f'{tag} run {k}: crash / contact at s {w.get("crash_s")}')
            if sc == 'solo':
                if not w.get('success'):
                    r['bad'].append(f'{tag} run {k}: not finished')
                r['solo'][(seed, k)] = C.score(z[f'run{k}'])
            elif sc == 'obst':
                r['obst'].append(w.get('clear_min'))
                if not w.get('stopped'):
                    r['bad'].append(f'obst run {k}: did not stop')
            else:
                r['rear'].append(w.get('min_gap_ahead'))
    return r


def judge(b, c):
    ks = sorted(set(b['solo']) & set(c['solo']))
    d5 = np.array([c['solo'][k]['total5'] - b['solo'][k]['total5'] for k in ks], float)
    hp = lambda r: np.array([h for k in ks for h in r['solo'][k]['hp'] if h is not None], float)
    H, G = hp(b), hp(c)
    clr = lambda r: min(r['solo'][k]['clr'] for k in ks)
    why = list(c['bad'])
    if len(ks) < 6 or not np.isfinite(d5).all():
        why.append(f'only {int(np.isfinite(d5).sum())} of 6 complete solo pairs')
    if not len(ks) or not len(G):
        return False, why, ['no comparable solo laps'], float('nan'), float('nan')
    m, se = float(np.mean(d5)), float(np.std(d5, ddof=1) / len(d5) ** .5) if len(d5) > 1 else float('nan')
    dm, dp = float(np.median(G) - np.median(H)), float(np.percentile(G, 90) - np.percentile(H, 90))
    dc = clr(c) - clr(b)
    if not m < 0:
        why.append(f'5-lap total not faster ({m:+.2f} s)')
    if dm > 0.005 or dp > 0.01:
        why.append(f'HP-S2 worse (median {dm:+.3f}, p90 {dp:+.3f} s)')
    if dc < -0.02:
        why.append(f'wall clearance {100 * dc:+.1f} cm')
    med = lambda r: float(np.median([r['solo'][k]['total5'] for k in ks]))
    txt = [f'5-lap total : {med(b):.2f} -> {med(c):.2f} s median, paired {m:+.2f} +- {se:.2f} s (per run {np.round(d5, 2).tolist()})'
           + ('' if abs(m) > 1.7 * se else '   <- WITHIN NOISE'),
           f'HP-S2       : median {np.median(H):.3f} -> {np.median(G):.3f} ({dm:+.3f}), p90 {np.percentile(H, 90):.3f} -> {np.percentile(G, 90):.3f} ({dp:+.3f}) s, '
           f'{len(G)} passes',
           f'wall        : smallest side clearance {100 * clr(b):.1f} -> {100 * clr(c):.1f} cm (centre distance - 15 cm half width)',
           f'obst        : bumper clearance {c["obst"]} (base {b["obst"]})', f'rearstart   : smallest gap {c["rear"]} (base {b["rear"]})']
    if b['bad']:
        txt.append(f'NOTE: the base had problems too: {b["bad"]}')
    return not why, why, txt, m, dm


# ---- commit without a checkout
def commit(a, files, msg, branch):
    idx = f'{W}/index_{os.getpid()}'
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git('read-tree', TIP, env=env)
    for p, data in files.items():
        sha = git('hash-object', '-w', '--stdin', inp=data)
        mode = '100755' if p.endswith('.sh') else '100644'
        git('update-index', '--add', '--cacheinfo', f'{mode},{sha},{p}', env=env)
    tree = git('write-tree', env=env)
    c = git('commit-tree', tree, '-p', TIP, '-F', '-', inp=msg.encode())
    git('update-ref', f'refs/heads/{branch}', c)
    os.remove(idx)
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('model', help='<run>@<step>M or <run>@latest')
    ap.add_argument('--build', type=int, default=0, help='0 = next free >= 96')
    ap.add_argument('--base', type=int, default=94)
    ap.add_argument('--wait', type=float, default=0, help='minutes to wait for the checkpoint')
    ap.add_argument('--since', default='2026-12-17 09:57', help='refuse a checkpoint committed before this (KST); --allow_old')
    ap.add_argument('--allow_old', action='store_true')
    ap.add_argument('--commit_only', action='store_true')
    ap.add_argument('--no_commit', action='store_true', help='dry run')
    ap.add_argument('--tip', default=TIP, help='the branch the build goes on')
    ap.add_argument('--base_only', action='store_true', help='only fill the base cache')
    a = ap.parse_args()
    globals()['TIP'] = a.tip
    T0 = time.time()
    run, st = a.model.split('@')
    since = time.mktime(time.strptime(a.since, '%Y-%m-%d %H:%M'))
    fetch()
    while True:
        av = steps_of(run)
        if not a.allow_old:
            av = [k for k in av if ctime(f'{RES}rma_final/{run}/adapt/eval{k}M.pt') >= since]
        step = (av[-1] if av else None) if st == 'latest' else int(st.rstrip('M'))
        if step in av:
            break
        if time.time() - T0 > 60 * a.wait:
            raise SystemExit(f'[new_model] {a.model}: no checkpoint newer than {a.since} on {B90} (new ones: {av}M, all: {steps_of(run)}M)')
        time.sleep(30); fetch()
    src = f'{RES}rma_final/{run}/'
    name, ck = f'{run}@{step}M', f'{src}adapt/eval{step}M.pt'
    cmd = git('show', f'{B90}:{RES}rma_final/cmd_{run}.sh') if git('ls-tree', B90, '--', f'{RES}rma_final/cmd_{run}.sh') else ''
    start = re.search(r'--student_ckpt \S*/(\d+)/adapt/eval(\d+M)', cmd)
    print(f'[new_model] {name}: committed {time.strftime("%m/%d %H:%M", time.localtime(ctime(ck)))}, trained from {"@".join(start.groups()) if start else "?"}', flush=True)

    # files of the car package
    base_yaml = git('show', f'{TIP}:{CF.format(a.base)}', raw=True).decode()
    bck = re.search(r"^    rma_ckpt: results/rma_main1205/(\d+)/adapt/(\S+)$", base_yaml, re.M)
    bid = bck.group(1)
    dest = run
    if git('ls-tree', TIP, '--', f'{RES}rma_main1205/{run}'):
        same = git('ls-tree', TIP, '--', f'{RES}rma_main1205/{run}/adapt/eval{step}M.pt')
        if not same or same.split()[2] != git('rev-parse', f'{B90}:{ck}'):
            dest = f'9{run}'                  # the number is taken on car-next by another model
            print(f'[new_model] {run} exists on car-next already -> packaged as {dest}')
    if not dest.isdigit():                    # lab276 -> 9276 (algo_idx is an integer)
        dest = '9' + re.sub(r'\D', '', dest)
        print(f'[new_model] {run} packaged as {dest}')
        if git('ls-tree', TIP, '--', f'{RES}rma_main1205/{dest}'):
            raise SystemExit(f'[new_model] {dest} exists on {TIP}')
    D = f'{RES}rma_main1205/{dest}/'
    sc_ = f'{src}sim2real/agent_obs_scale.pkl'
    scale = git('show', f'{B90}:{sc_}', raw=True) if git('ls-tree', B90, '--', sc_) else None
    if scale is None:                          # (lab276: pushed without it; the coordinator states the same scale as the base model)
        print(f'[new_model] NOTE: no agent_obs_scale.pkl for {name} on {B90}: the one of {bid} is used')
        scale = git('show', f'{TIP}:{RES}rma_main1205/{bid}/sim2real/agent_obs_scale.pkl', raw=True)
    files = {f'{D}adapt/eval{step}M.pt': git('show', f'{B90}:{ck}', raw=True),
             f'{D}sim2real/agent_obs_scale.pkl': scale}
    for f in ('f1tenth.yaml', 'rma_args_adapt.json'):
        files[f'{D}backup/{f}'] = git('show', f'{TIP}:{RES}rma_main1205/{bid}/backup/{f}', raw=True)
    os.makedirs(W, exist_ok=True)
    tmp = f'{W}/{run}_{step}M.pt'
    open(tmp, 'wb').write(files[f'{D}adapt/eval{step}M.pt'])
    open(f'{W}/base.pt', 'wb').write(git('show', f'{TIP}:{RES}rma_main1205/{bid}/adapt/{bck.group(2)}', raw=True))
    (la, sa), (lb, sb) = layout(tmp), layout(f'{W}/base.pt')
    if la != lb:
        raise SystemExit(f'[new_model] {name}: another network layout than {bid}: {la["hist"]}/{la["z"]} vs {lb["hist"]}/{lb["z"]}')
    dw = max(float((sa[k].float() - sb[k].float()).abs().max()) for k in sa)
    if dw == 0:
        raise SystemExit(f'[new_model] {name}: the same weights as the base model {bid}')
    if files[f'{D}sim2real/agent_obs_scale.pkl'] != git('show', f'{TIP}:{RES}rma_main1205/{bid}/sim2real/agent_obs_scale.pkl', raw=True):
        raise SystemExit(f'[new_model] {name}: another observation scale than {bid}')
    print(f'[new_model] layout and observation scale = {bid}, largest weight change {dw:.4f}')

    # config + build number
    ref = lambda b: git('for-each-ref', '--format=%(refname:short)', b)
    branch = f'claude/1217-model-{run}-{step}M'
    today = git('show', f'{TIP}:tools/today.sh', raw=True).decode()
    used = {int(q) for q in re.findall(r'^M\[(\d+)\]=', today, re.M)}
    num = a.build
    for b in ref('refs/heads/claude/1217-model-*').split():
        own = {int(q) for q in re.findall(r'^M\[(\d+)\]=', git('show', f'{b}:tools/today.sh'), re.M)} - used
        num = num or (min(own) if b == branch and own else 0)
        used |= own if b != branch else set()
    used.add(90)          # 90 = the final (today.sh race), never a test build
    num = num or next(k for k in range(96, 200) if k not in used)
    if num in used:
        raise SystemExit(f'[new_model] build {num} is taken')
    y = re.sub(r'^    algo_idx: \d+', f'    algo_idx: {dest}', base_yaml, count=1, flags=re.M)
    y = y.replace(bck.group(0), f'    rma_ckpt: results/rma_main1205/{dest}/adapt/eval{step}M.pt')
    y = f'# 12/17 RUN {num} = RUN {a.base} with the 5090 model {name} (tools/new_model.py; only algo_idx / rma_ckpt differ). Revert: run {a.base}.\n' + y
    import yaml
    P, Q = (yaml.safe_load(q)['agent_node']['ros__parameters'] for q in (base_yaml, y))
    diff = {k for k in set(P) | set(Q) if P.get(k) != Q.get(k)}
    if diff != {'algo_idx', 'rma_ckpt'}:
        raise SystemExit(f'[new_model] config differs in {diff}')

    # sims: one snapshot + base result per code version
    key = hashlib.sha1('\n'.join(git('rev-parse', f'{TIP}:{p}') for p in (
        'src/f1tenth_ros/f1tenth_stack/f1tenth_stack', 'src/f1tenth/utils', CF.format(a.base), P['h2h_cfg'], 'tools/agent_sim_h2h.py',
        'tools/agent_replay.py')).encode()).hexdigest()[:8]
    out = f'{W}/{run}_{step}M_{key}'
    if a.commit_only:
        old = sorted((q for q in os.listdir(W) if q.startswith(f'{run}_{step}M_') and os.path.exists(f'{W}/{q}/verdict.json')), key=lambda q: os.path.getmtime(f'{W}/{q}/verdict.json'))
        if not old:
            raise SystemExit('[new_model] no finished sims of this model')
        V = json.load(open(f'{W}/{old[-1]}/verdict.json'))
        if old[-1] != os.path.basename(out):
            print('[new_model] WARNING: the node code changed since those sims')
    else:
        snap = f'{W}/snap_{key}'
        if not os.path.exists(f'{snap}/.ok'):
            os.makedirs(snap, exist_ok=True)
            p = subprocess.Popen(['git', 'archive', TIP, 'tools', 'src', 'maps'], cwd=REPO, stdout=subprocess.PIPE)
            subprocess.check_call(['tar', 'x', '-C', snap], stdin=p.stdout)
            if p.wait():
                raise SystemExit('[new_model] git archive failed')
            open(f'{snap}/.ok', 'w').write(key)
        scfg = f'src/f1tenth_ros/f1tenth_stack/config/cand_{run}_{step}M.yaml'
        for p, data in {**files, scfg: y.encode()}.items():
            os.makedirs(os.path.dirname(f'{snap}/{p}'), exist_ok=True); open(f'{snap}/{p}', 'wb').write(data)
        bout = f'{W}/base{a.base}_{key}'
        f_b, f_c = run_jobs(snap, CF.format(a.base), bout), run_jobs(snap, scfg, out)
        todo = [(f_b, j) for j in JOBS if not os.path.exists(f'{bout}/{j[0]}_{j[1]}.json')] + ([] if a.base_only else [(f_c, j) for j in JOBS])
        print(f'[new_model] prepared in {time.time() - T0:.0f} s; sims: {sum(not os.path.exists(f"{bout}/{j[0]}_{j[1]}.json") for j in JOBS)} base + '
              f'{0 if a.base_only else len(JOBS)} candidate jobs', flush=True)
        C, shown = Course(f'{REPO}/{P["course"]}'), set()

        def go(q):
            q[0](q[1])
            if a.base_only or q[1][1] != 'solo':
                return
            try:                               # first numbers as soon as one seed is there for both
                b, c = collect(bout, C), collect(out, C)
                ks = sorted(set(b['solo']) & set(c['solo']))
                if ks and len(ks) not in shown:
                    shown.add(len(ks))
                    txt = judge(b, c)[2]
                    bad = [w for w in c['bad'] if 'no result' not in w]
                    print(f'[new_model] SO FAR {name}, {len(ks)} of 6 pairs, problems {bad}:\n  ' + '\n  '.join(txt[:3]), flush=True)
            except Exception as e:
                print(f'[new_model] no interim numbers: {e!r}', flush=True)
        with ThreadPoolExecutor(max(len(todo), 1)) as ex:
            list(ex.map(go, todo))
        if a.base_only:
            return
        ok, why, txt, m, dm = judge(collect(bout, C), collect(out, C))
        V = dict(ok=ok, why=why, txt=txt, m=m, dm=dm)
        json.dump(V, open(f'{out}/verdict.json', 'w'), indent=1)
    verdict = 'PASS' if V['ok'] else 'FAIL'
    print(f'\n===== {name} on build {a.base}: {verdict} =====')
    for q in V['txt'] + [f'REASON: {w}' for w in V['why']]:
        print('  ' + q)
    if not a.no_commit:
        note = f'시뮬 {"통과" if V["ok"] else "실패"}: 5랩 {V["m"]:+.2f}초, 헤어핀~S {V["dm"]:+.3f}초'
        m80 = [q for q in re.finditer(r'^M\[\d+\]=.*$', today, re.M)][-1]
        entry = f'\nN[{num}]="{a.base} + 5090 새 모델 {name} ({note}). 모델만 다름"\nM[{num}]={os.path.basename(CF.format(num))[len("agent_preview_"):-5]}'
        today = today[:m80.end()] + entry + today[m80.end():]
        subprocess.run(['bash', '-n'], input=today.encode(), check=True)
        files.update({CF.format(num): y.encode(), 'tools/today.sh': today.encode()})
        msg = f'Build {num} = {a.base} with the 5090 model {name} (node sim {verdict})\n\n' + '\n'.join(V['txt'] + V['why']) \
            + '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n'
        c = commit(a, files, msg, branch)
        print(f'  build {num}: local commit {c[:8]} on {branch} (NOT pushed)')
        print(f'  push: git -C {REPO} push origin {branch}:claude/1205-car-next   (rejected = car-next moved: run again with --commit_only)')
    print(f'  {(time.time() - T0) / 60:.1f} min in total')
    sys.exit(0 if V['ok'] else 1)


if __name__ == '__main__':
    main()
