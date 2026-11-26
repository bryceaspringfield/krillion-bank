import glob, os, signal, subprocess, sys, time
H = '/home/baspring/projects/independent/krillion/'
LOGS = H + '99_overall/output/logs/'; SPOOL = H + '30_io/guest_spool'
JOB = os.environ.get('SLURM_JOB_ID', 'nojob'); END = float(os.environ.get('END', time.time() + 3600))
CORES = float(os.environ.get('SLURM_CPUS_PER_TASK') or os.environ.get('SLURM_CPUS_ON_NODE') or 1)
CPU_ADD = float(os.environ.get('CPU_ADD', '0.80'))
CPU_CUT = float(os.environ.get('CPU_CUT', '0.97'))
RESERVE_GB = float(os.environ.get('RESERVE_GB', '9.5'))
GROUP_GB = 1.3
STEP = int(os.environ.get('STEP', '600'))
MAXG = int(os.environ.get('MAXG', '99'))
WARP = sorted(glob.glob(os.path.expanduser('~/.config/warp/krill/k*/wgcf-profile.conf')))
CAND = [('direct', 60, 30001, '0')] + [('wg:' + c, 30, 30101 + 100 * i, '1') for i, c in enumerate(WARP)]
PY = '/home/baspring/.conda/envs/browser/bin/python'
LOG = open(LOGS + 'refresh_party.log', 'a')
def log(*a): print(time.strftime('%F %T'), *a, file=LOG, flush=True)

def cgroup():
    try:
        lines = open('/proc/self/cgroup').read().split('\n')
        def cut(p):
            i = p.find('/job_'); j = p.find('/', i + 1) if i >= 0 else -1
            return p if i < 0 else (p[:j] if j > 0 else p)
        num = lambda f: float(open(f).read().split()[0])
        v2 = next((l[3:] for l in lines if l.startswith('0::')), None)
        if v2 is not None and os.path.exists('/sys/fs/cgroup' + cut(v2) + '/cpu.stat'):
            d = '/sys/fs/cgroup' + cut(v2)
            cpu = next(float(l.split()[1]) for l in open(d + '/cpu.stat') if l.startswith('usage_usec')) / 1e6
            mx = open(d + '/memory.max').read().strip()
            anon = next(float(l.split()[1]) for l in open(d + '/memory.stat') if l.startswith('anon '))
            return cpu, anon, float('inf') if mx == 'max' else float(mx)
        path = {c: l.split(':', 2)[2] for l in lines if l.count(':') >= 2 for c in l.split(':')[1].split(',')}
        return (num('/sys/fs/cgroup/cpuacct' + cut(path['cpuacct']) + '/cpuacct.usage') / 1e9,
                next(float(l.split()[1]) for l in open('/sys/fs/cgroup/memory' + cut(path['memory']) + '/memory.stat') if l.startswith('total_rss ')),
                num('/sys/fs/cgroup/memory' + cut(path['memory']) + '/memory.limit_in_bytes'))
    except Exception as e:
        log('cgroup unreadable:', type(e).__name__, str(e)[:120]); return None

groups, minter, stopping = [], [None], []
def start_group(i):
    eg, k, first, v6 = CAND[i]; name = f'r{first}'
    hours = max(0.05, (END - time.time()) / 3600 - 0.05)
    env = dict(os.environ, EGRESS=eg, K=str(k), FIRST=str(first), PHI='0.8', V6=v6, POOL='1', SLURM_JOB_ID=f'{JOB}_{name}', HOURS=f'{hours:.3f}',
               REQUIRE='', PIN='', KRILL_REFRESH_PARTY='1', SPOOL=SPOOL, BANK_AGE='43200')
    f = open(LOGS + f'kio_fleet_{JOB}_{name}.log', 'a')
    p = subprocess.Popen(['bash', H + '30_io/kio_fleet.sbatch'], env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True, cwd=H + '30_io')
    groups.append({'i': i, 'p': p, 'k': k, 't': time.time(), 'name': name}); log('started', name, eg.split('/')[-2] if '/' in eg else eg, 'K', k)
def stop_group(g, why):
    try: os.killpg(g['p'].pid, signal.SIGTERM)
    except ProcessLookupError: pass
    g['stop'] = time.time(); stopping.append(g); log('stopping', g['name'], why)
def start_minter():
    want = sum(g['k'] for g in groups) + 60
    env = dict(os.environ, SPOOL=SPOOL, BUF=str(min(120, max(20, want // 6))), PACE='6', HOURS=f'{max(0.05, (END - time.time()) / 3600 - 0.05):.3f}')
    f = open(LOGS + f'kio_mint_refresh_{JOB}.log', 'a')
    minter[0] = subprocess.Popen(['xvfb-run', '-a', 'timeout', '-k', '30', str(int(max(120, END - time.time()))), PY, '-u', 'kio_mint.py'], env=env, stdout=f,
                                 stderr=subprocess.STDOUT, start_new_session=True, cwd=H + '30_io')
    log('minter started, buffer', env['BUF'])
def shutdown(*_):
    log('ending: every group leaves its seats')
    for g in groups: stop_group(g, 'job end')
    if minter[0] and minter[0].poll() is None:
        try: os.killpg(minter[0].pid, signal.SIGTERM)
        except ProcessLookupError: pass
    t = time.time()
    while time.time() - t < 100 and any(g['p'].poll() is None for g in groups): time.sleep(1)
    for g in groups:
        if g['p'].poll() is None:
            try: os.killpg(g['p'].pid, signal.SIGKILL)
            except ProcessLookupError: pass
    sys.exit(0)
signal.signal(signal.SIGTERM, shutdown); signal.signal(signal.SIGINT, shutdown)

old = [f for f in glob.glob(SPOOL + '/guest_*') if time.time() - os.path.getmtime(f) > 12 * 3600]
for f in old:
    try: os.remove(f)
    except OSError: pass
log('controller for job', JOB, 'cores', CORES, 'candidates', len(CAND), '; expired guests cleared', len(old))
start_minter(); time.sleep(45); start_group(0)
last = cgroup(); t_last = time.time(); t_step = time.time(); use = []; high = 0; failed = set()
while time.time() < END:
    time.sleep(60)
    if minter[0].poll() is not None: start_minter()
    for g in list(stopping):
        if g['p'].poll() is not None: stopping.remove(g)
        elif time.time() - g['stop'] > 110:
            try: os.killpg(g['p'].pid, signal.SIGKILL)
            except ProcessLookupError: pass
    for g in list(groups):
        if g['p'].poll() is not None and g not in stopping:
            groups.remove(g); ran = time.time() - g['t']; log('ended', g['name'], 'after', int(ran), 's')
            if ran < 300: failed.add(g['i'])
        elif g in stopping and g['p'].poll() is not None: groups.remove(g)
    now = cgroup(); t = time.time()
    if not now or not last: last, t_last = now, t; continue
    cores = (now[0] - last[0]) / (t - t_last); last, t_last = now, t; use.append(cores)
    free_gb = (now[2] - now[1]) / 2**30
    log('groups', len(groups), 'bots', sum(g['k'] for g in groups), 'cores', round(cores, 2), 'of', CORES, 'GB used', round(now[1] / 2**30, 1), 'free', round(free_gb, 1))
    if t - t_step < STEP: continue
    avg = sum(use) / len(use) / CORES; use = []; t_step = t
    live = [g for g in groups if g not in stopping]
    if (avg >= CPU_CUT or free_gb < 1.0) and len(live) > 1:
        high += 1
        if high >= 2 or free_gb < 1.0: stop_group(live[-1], f'cpu {avg:.2f}, free {free_gb:.1f} GB'); high = 0
    elif avg < CPU_ADD and free_gb > RESERVE_GB + GROUP_GB and len(live) < MAXG and live and t - min(g['t'] for g in live) > 3600:
        high = 0; used = {g['i'] for g in groups}
        nxt = next((i for i in range(len(CAND)) if i not in used and i not in failed), None)
        if nxt is not None: start_group(nxt)
        else: log('every egress is in use:', len(live), 'groups; the core has', round((1 - avg) * CORES, 2), 'to spare')
    else: high = 0
shutdown()
