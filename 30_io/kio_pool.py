# One long allocation runs many fleet groups (2026-11-09): a group is kio_fleet.sbatch run as a process with POOL=1, its own EGRESS, K,
# FIRST, PHI, and V6, and the id <pool job>_<group>, which kio_light.py and kio_live.py count as running while the pool job runs. Each
# Slurm job (a group a job, 3-hour links, 14-minute page writer links, restarts for new code) had waited in the queue minutes to hours.
#   30_io/pool/groups.tsv   name, pool (a or b), egress, K, FIRST, PHI, V6, REQUIRE (an address prefix: 18.29. keeps a phone on MIT
#                           SECURE, never cellular); read every 10 s: a new line starts a group, a removed or changed
#                           line stops it (SIGTERM: the bots leave their seats), and a group which exits restarts after a pause
#   code changes            a group older than kio_light.py or kio_fleet.sbatch restarts, one every 20 s
#   page writer             pool a also keeps kio_live.py running (under the writer's lock, so one writer pushes at a time)
import os, signal, subprocess, sys, time
H = '/home/baspring/projects/independent/krillion/'
GROUPS = H + '30_io/pool/groups.tsv'; LOGS = H + '99_overall/output/logs/'
JOB = os.environ['SLURM_JOB_ID']; SLOT = os.environ.get('POOL_SLOT', 'a')
CODE = [H + '30_io/kio_light.py', H + '30_io/kio_fleet.sbatch']
PY = '/home/baspring/.conda/envs/followup/bin/python'
procs, backoff, last_roll = {}, {}, 0.0
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

def wanted():
    out = {}
    try:
        for line in open(GROUPS):
            p = line.rstrip('\n').split('\t')
            if not p[0] or p[0].startswith('#') or p[0] == 'name' or len(p) < 7 or p[1] != SLOT: continue
            out[p[0]] = tuple((p + [''])[2:8])
    except OSError: pass
    return out

def start(name, cfg):
    eg, k, first, phi, v6, req = cfg
    env = dict(os.environ, EGRESS=eg, K=k, FIRST=first, PHI=phi, V6=v6, POOL='1', SLURM_JOB_ID=f'{JOB}_{name}', HOURS='46', REQUIRE=req, PIN='')
    f = open(LOGS + f'kio_fleet_{JOB}_{name}.log', 'a')
    p = subprocess.Popen(['bash', H + '30_io/kio_fleet.sbatch'], env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True, cwd=H + '30_io')
    procs[name] = {'p': p, 'cfg': cfg, 't': time.time(), 'stopping': False}; log('started', name, eg.split('/')[-2] if '/' in eg else eg, 'K', k)

def stop(name, why):
    pr = procs[name]
    if pr['stopping']: return
    try: os.killpg(pr['p'].pid, signal.SIGTERM)
    except ProcessLookupError: pass
    pr['stopping'] = time.time(); log('stopping', name, why)

def writer():
    env = dict(os.environ, HOURS='48'); env.pop('DEADLINE', None)
    f = open(LOGS + 'kio_live.log', 'a')
    return subprocess.Popen(['flock', H + '.temp/live_repo.lock', PY, '-u', H + '30_io/kio_live.py'], env=env, stdout=f, stderr=subprocess.STDOUT,
                            start_new_session=True, cwd=H + '30_io')

def shutdown(*_):
    log('pool ending: every group leaves its seats')
    for n in list(procs): stop(n, 'pool end')
    if W[0]:
        try: os.killpg(W[0].pid, signal.SIGTERM)
        except ProcessLookupError: pass
    t = time.time()
    while time.time() - t < 25 and any(pr['p'].poll() is None for pr in procs.values()): time.sleep(1)
    sys.exit(0)
signal.signal(signal.SIGTERM, shutdown)

os.makedirs(H + '.temp/live_repo', exist_ok=True)
W = [writer() if SLOT == 'a' else None]
log('pool', SLOT, 'job', JOB)
while True:
    want = wanted(); now = time.time()
    for n, pr in list(procs.items()):
        if pr['p'].poll() is not None:
            ran = now - pr['t']; del procs[n]
            backoff[n] = now + (30 if ran > 120 else 300)  # a group failing at once (a dead egress) waits 5 minutes
            log('ended', n, 'after', int(ran), 's')
        # a group alive 90 s after SIGTERM is killed (2026-11-09: 74 groups reran their bots after SIGTERM, read from an edited script)
        elif pr['stopping'] and now - pr['stopping'] > 90:
            try: os.killpg(pr['p'].pid, signal.SIGKILL)
            except ProcessLookupError: pass
        elif n not in want: stop(n, 'removed')
        elif want[n] != pr['cfg']: stop(n, 'changed')
    for n, cfg in want.items():
        if n not in procs and now >= backoff.get(n, 0): start(n, cfg)
    newest = max(os.path.getmtime(f) for f in CODE)
    old = [n for n, pr in procs.items() if pr['t'] < newest and not pr['stopping']]
    # new code rolls out once it has gone 10 minutes without another change: each rollout restarts every group, and a group takes about
    # 5 minutes to seat its bots again (2026-11-09: ten edits in an hour kept the fleet restarting, 98 bots seated at 20:00 ET)
    if old and now - last_roll > 20 and now - newest > 600: stop(old[0], 'new code'); last_roll = now
    if W[0] is not None and W[0].poll() is not None: log('writer ended; restarting'); W[0] = writer()
    # a pool of this slot started later (its successor, queued to begin 47 hours in, or a replacement given more memory) takes over: this
    # one ends and its groups leave their seats; the start time decides, since a replacement has a higher job id than the successor
    q = subprocess.run(['squeue', '-u', os.environ.get('USER', 'baspring'), '-h', '-t', 'R', '-n', f'krill_pool_{SLOT}', '-o', '%S %i'], capture_output=True, text=True).stdout.split('\n')
    runs = [(s, int(j)) for s, _, j in (l.partition(' ') for l in q) if j.isdigit()]
    me = next((r for r in runs if r[1] == int(JOB)), None)
    if me and any(r > me for r in runs): shutdown()
    time.sleep(10)
