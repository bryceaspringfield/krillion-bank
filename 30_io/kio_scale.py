# Scales the Puffer Party fleet to the addresses it can use: every 15 minutes (kio_scale.sbatch) it reads the egress gateway's list
# (~/.cache/wb_broker/egresses.d/*: name, URL, address, kind, time, ok) and submits a kio_fleet.sbatch job (EGRESS=gw:<name>, K bots)
# for each working egress whose address no running fleet job uses yet, e.g. an Oracle VM once it launches or a phone back on Wi-Fi;
# and it adds a guest minter (kio_mint.sbatch) while the guest spool is empty, up to MINT_MAX.
import glob, os, re, subprocess, time
H = '/home/baspring/projects/independent/krillion/'
LOGS = H + '99_overall/output/logs/'
K = int(os.environ.get('K', '30')); MINT_MAX = int(os.environ.get('MINT_MAX', '40'))
AUTOSUB = ['bash', '/home/baspring/.claude/skills/efficiency/autosub.sh', '--parsable']
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

jobs = [l.split() for l in subprocess.run(['squeue', '-u', os.environ.get('USER', 'baspring'), '-h', '-o', '%i %j %T'],
                                          capture_output=True, text=True).stdout.splitlines()]
fleet = [j for j in jobs if j[1].startswith('krill_fleet_')]
used, firsts = set(), set()
for jid, name, state in fleet:
    firsts.add(int(name.rsplit('_', 1)[1]))
    try:
        with open(LOGS + f'kio_fleet_{jid}.log', errors='replace') as f:
            m = re.search(r' egress (\S+) .* address (\S+)', f.read(4000))
        if m: used.add(m.group(2)); used.add(m.group(1))
    except OSError: pass
# a pending fleet job has no log yet: its gateway name counts as used
for jid, name, state in fleet:
    if state == 'PENDING':
        out = subprocess.run(['scontrol', 'show', 'job', jid], capture_output=True, text=True).stdout
        m = re.search(r'EGRESS=gw:([^,\s]+)', out)
        if m: used.add('gw:' + m.group(1))
nxt = max([f for f in firsts if f >= 6001] + [5901]) + 100
for f in glob.glob(os.path.expanduser('~/.cache/wb_broker/egresses.d/*')):
    for line in open(f, errors='replace'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 6 or p[5] != '1' or not p[2]: continue
        name, addr = p[0], p[2]
        if addr in used or 'gw:' + name in used: continue
        r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '1', '--mem=2G', f'--export=ALL,EGRESS=gw:{name},REQUIRE=,PIN=,K={K},FIRST={nxt}',
                            '-J', f'krill_fleet_{nxt}', '--dependency=singleton', H + '30_io/kio_fleet.sbatch'], capture_output=True, text=True)
        log('fleet job on', name, addr, 'first', nxt, (r.stdout.strip().splitlines() or [''])[-1])
        used.add(addr); nxt += 100
# More bots on an address until the site refuses its joins: every running job's log gives its egress, address, bot count (K), the
# bots seen in a room in the last 5 minutes, and the join refusals in the last 30; an address with no refusal, 80% of its bots in rooms,
# and its newest job up 40 minutes gets another K-bot job on the same egress (WireGuard configs excepted: a second connection on one
# key drops the first).
import datetime
def hms(t): return t.strftime('%H:%M:%S')
now = datetime.datetime.now(); t5, t30 = hms(now - datetime.timedelta(minutes=5)), hms(now - datetime.timedelta(minutes=30))
starts = {l.split()[0]: l.split()[1] for l in subprocess.run(['squeue', '-u', os.environ.get('USER', 'baspring'), '-h', '-o', '%i %S'],
                                                             capture_output=True, text=True).stdout.splitlines()}
addr_jobs = {}
for jid, name, state in fleet:
    if state != 'RUNNING': continue
    try: txt = open(LOGS + f'kio_fleet_{jid}.log', errors='replace').read()
    except OSError: continue
    m = re.search(r' egress (\S+) .* address (\S+)', txt[:4000])
    if not m: continue
    k = re.findall(r'bots \d+ of (\d+)', txt); k = int(k[-1]) if k else 0
    inroom, refused = set(), 0
    for line in txt.splitlines():
        t = line[:8]
        if t >= t5 and ' phase ' in line: inroom.add(line.split()[1])
        if t >= t30 and 'join gap' in line: refused += 1
    try: up = (now - datetime.datetime.strptime(starts.get(jid, ''), '%Y-%m-%dT%H:%M:%S')).total_seconds() / 60
    except ValueError: up = 0
    addr_jobs.setdefault(m.group(2), []).append(dict(egress=m.group(1), k=k, inroom=len(inroom), refused=refused, up=up))
for addr, js in sorted(addr_jobs.items()):
    K_, IN, REF, UP = sum(j['k'] for j in js), sum(j['inroom'] for j in js), sum(j['refused'] for j in js), min(j['up'] for j in js)
    eg = next((j['egress'] for j in js if not j['egress'].startswith('wg:')), None)
    grow = eg and REF == 0 and K_ and IN >= 0.8 * K_ and UP >= 40
    log('address', addr, 'jobs', len(js), 'bots', K_, 'in rooms', IN, 'refusals 30m', REF, 'newest up', round(UP), 'min', '-> more' if grow else '')
    if not grow: continue
    req = '18.29.' if addr.startswith('18.29.') and eg.startswith('exit:') else (addr if eg == 'direct' else '')
    r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '1', '--mem=2G', f'--export=ALL,EGRESS={eg},REQUIRE={req},PIN=,K={K},FIRST={nxt}',
                        '-J', f'krill_fleet_{nxt}', '--dependency=singleton', H + '30_io/kio_fleet.sbatch'], capture_output=True, text=True)
    log('  more bots on', addr, 'via', eg.split('@')[-1], 'first', nxt, (r.stdout.strip().splitlines() or [''])[-1]); nxt += 100
spool = len(glob.glob(H + '30_io/guest_spool/guest_*.json'))
mints = sorted(int(j[1].rsplit('_', 1)[1]) if j[1] != 'krill_mint' else 1 for j in jobs if j[1].startswith('krill_mint'))
log('spool', spool, 'minters', len(mints))
for n in range(max(mints + [1]) + 1, max(mints + [1]) + 1 + (min(4, MINT_MAX - len(mints)) if spool == 0 else 0)):  # up to 4 a run while the spool is empty
    r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '2', '--mem=4G', '--export=ALL', '-J', f'krill_mint_{n}', '--dependency=singleton',
                        H + '30_io/kio_mint.sbatch'], capture_output=True, text=True)
    log('minter', n, (r.stdout.strip().splitlines() or [''])[-1])
