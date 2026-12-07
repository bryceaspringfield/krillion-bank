import glob, os, re, subprocess, time
H = '/home/baspring/projects/independent/krillion/'
LOGS = H + '99_overall/output/logs/'
K = int(os.environ.get('K', '30')); PHI = os.environ.get('PHI', '0.8')
MINT_MAX = int(os.environ.get('MINT_MAX', '60'))
AUTOSUB = ['bash', '/home/baspring/.claude/skills/efficiency/autosub.sh', '--parsable', '--requeue']
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

jobs = [l.split() for l in subprocess.run(['squeue', '-u', os.environ.get('USER', 'baspring'), '-h', '-o', '%i %j %T'],
                                          capture_output=True, text=True).stdout.splitlines()]
fleet = [j for j in jobs if j[1].startswith('krill_fleet_')]
GROUPS = H + '10_io/pool/groups.tsv'
POOLS = {j[1].rsplit('_', 1)[1]: j[0] for j in jobs if j[1].startswith('krill_pool_') and j[2] == 'RUNNING'}
GROWS = []
if os.path.exists(GROUPS):
    for line in open(GROUPS):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 7 and p[0] != 'name' and not p[0].startswith('#'): GROWS.append(p)
for p in GROWS:
    fleet.append((f'{POOLS[p[1]]}_{p[0]}' if p[1] in POOLS else 'x_' + p[0], 'krill_fleet_' + p[4], 'RUNNING' if p[1] in POOLS else 'POOLWAIT'))
def add(eg, k, first, phi, req=''):
    if POOLS:
        slot = min(POOLS, key=lambda s: sum(p[1] == s for p in GROWS))
        with open(GROUPS, 'a') as f: f.write(f'g{first}\t{slot}\t{eg}\t{k}\t{first}\t{phi}\t0\t{req}\n')
        GROWS.append([f'g{first}', slot, eg, str(k), str(first), str(phi), '0', req]); return f'pool {slot}'
    r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '1', '--mem=3G', f'--export=ALL,EGRESS={eg},REQUIRE={req},PIN=,K={k},FIRST={first},PHI={phi}',
                        '-J', f'krill_fleet_{first}', '--dependency=singleton', H + '10_io/kio_fleet.sbatch'], capture_output=True, text=True)
    return (r.stdout.strip().splitlines() or [''])[-1]
used, firsts = set(), set()
for p in GROWS: used.add(p[2])
for jid, name, state in fleet:
    firsts.add(int(name.rsplit('_', 1)[1]))
    try:
        with open(LOGS + f'kio_fleet_{jid}.log', errors='replace') as f:
            m = re.search(r' egress (\S+) .* address (\S+)', f.read(4000))
        if m: used.add(m.group(2)); used.add(m.group(1))
    except OSError: pass
for jid, name, state in fleet:
    if state == 'PENDING' and '_' not in jid:
        out = subprocess.run(['scontrol', 'show', 'job', jid], capture_output=True, text=True).stdout
        m = re.search(r'EGRESS=gw:([^,\s]+)', out)
        if m: used.add('gw:' + m.group(1))
BLOCK = {l.split('#')[0].strip() for l in open(H + '10_io/scale_block.txt') if l.split('#')[0].strip()} if os.path.exists(H + '10_io/scale_block.txt') else set()
LISTED = {}
for f in glob.glob(os.path.expanduser('~/.cache/wb_broker/egresses.d/*')):
    for line in open(f, errors='replace'):
        p = line.rstrip('\n').split('\t')
        if len(p) >= 6: LISTED[p[0]] = (p[2], p[5])
moved = {}
for p in GROWS:
    if not p[2].startswith('gw:') or p[2][3:] in LISTED or p[1] not in POOLS: continue
    try:
        with open(LOGS + f'kio_fleet_{POOLS[p[1]]}_{p[0]}.log', errors='replace') as f:
            m = re.search(r' egress (\S+) .* address (\S+)', f.read(4000))
    except OSError: m = None
    to = m and next((n for n, (a, ok) in sorted(LISTED.items()) if a == m.group(2) and ok == '1' and n not in BLOCK), None)
    if to: moved[p[0]] = 'gw:' + to
if moved:
    rows = open(GROUPS).read().split('\n')
    for i, line in enumerate(rows):
        q = line.split('\t')
        if q[0] in moved and len(q) > 2:
            log('group', q[0], 'moves from', q[2], 'to', moved[q[0]]); q[2] = moved[q[0]]; rows[i] = '\t'.join(q)
    with open(GROUPS + '.tmp', 'w') as f: f.write('\n'.join(rows))
    os.replace(GROUPS + '.tmp', GROUPS)
    used.update(moved.values())
nxt = max([f for f in firsts if f >= 6001] + [5901]) + 100
for f in glob.glob(os.path.expanduser('~/.cache/wb_broker/egresses.d/*')):
    for line in open(f, errors='replace'):
        p = line.rstrip('\n').split('\t')
        if len(p) < 6 or p[5] != '1' or not p[2]: continue
        name, addr = p[0], p[2]
        if addr in used or 'gw:' + name in used or name in BLOCK: continue
        log('fleet group on', name, addr, 'first', nxt, add(f'gw:{name}', K, nxt, PHI))
        used.add(addr); nxt += 100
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
    try:
        if '_' in jid:
            st0 = re.findall(r'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) egress', txt)[-1]; up = (now - datetime.datetime.strptime(st0, '%Y-%m-%d %H:%M:%S')).total_seconds() / 60
        else: up = (now - datetime.datetime.strptime(starts.get(jid, ''), '%Y-%m-%dT%H:%M:%S')).total_seconds() / 60
    except (ValueError, IndexError): up = 0
    addr_jobs.setdefault(m.group(2), []).append(dict(egress=m.group(1), k=k, inroom=len(inroom), refused=refused, up=up))
for addr, js in sorted(addr_jobs.items()):
    K_, IN, REF, UP = sum(j['k'] for j in js), sum(j['inroom'] for j in js), sum(j['refused'] for j in js), min(j['up'] for j in js)
    eg = next((j['egress'] for j in js if not j['egress'].startswith('wg:')), None)
    grow = eg and REF <= 3 and K_ and IN >= 0.7 * K_ and UP >= 15
    step = 60 if REF == 0 else 30
    log('address', addr, 'jobs', len(js), 'bots', K_, 'in rooms', IN, 'refusals 30m', REF, 'newest up', round(UP), 'min', '-> more' if grow else '')
    if not grow: continue
    req = '18.29.' if addr.startswith('18.29.') and eg.startswith('exit:') else (addr if eg == 'direct' else '')
    if eg == 'direct' and POOLS: continue
    log('  more bots on', addr, 'via', eg.split('@')[-1], 'first', nxt, add(eg, step, nxt, PHI, req)); nxt += 100
spool = len(glob.glob(H + '10_io/guest_spool/guest_*.json'))
mints = sorted(int(j[1].rsplit('_', 1)[1]) if j[1] != 'krill_mint' else 1 for j in jobs if j[1].startswith('krill_mint'))
log('spool', spool, 'minters', len(mints))
for n in range(max(mints + [1]) + 1, max(mints + [1]) + 1 + (min(4, MINT_MAX - len(mints)) if spool < 100 else 0)):
    r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '2', '--mem=4G', '--export=ALL', '-J', f'krill_mint_{n}', '--dependency=singleton',
                        H + '10_io/kio_mint.sbatch'], capture_output=True, text=True)
    log('minter', n, (r.stdout.strip().splitlines() or [''])[-1])

NAMES = H + '10_io/names/'; os.makedirs(NAMES, exist_ok=True)
def mode():
    try: return open(NAMES + 'mode').read().strip()
    except OSError: return 'mix'
if mode() != 'copy':
    ev = []
    for jid, name, state in fleet:
        try: txt = open(LOGS + f'kio_fleet_{jid}.log', errors='replace').read()
        except OSError: continue
        day = time.strftime('%Y-%m-%d ')
        for line in txt.splitlines():
            m = re.match(r'(\d\d:\d\d:\d\d) \S+ (?:\S+ )?(joined \S+|join refused (.*)|removed; a fresh seat) as (.+)$', line)
            if m: ev.append((day + m.group(1), m.group(2), m.group(3) or '', m.group(4)))
    copied = [e for e in ev if e[3][-1:].isdigit()]
    if copied and not os.path.exists(NAMES + 'mix_since'): open(NAMES + 'mix_since', 'w').write(min(e[0] for e in copied))
    since = open(NAMES + 'mix_since').read().strip() if os.path.exists(NAMES + 'mix_since') else None
    if since:
        ev = [e for e in ev if e[0] >= since]
        def stats(es):
            j = sum(e[1].startswith('joined') for e in es); nm = sum('name' in e[2].lower() for e in es)
            bad = sum(e[1].startswith('removed') or 'banned' in e[2].lower() or 'removed you' in e[2].lower() for e in es)
            tries = j + sum(e[1].startswith('join refused') for e in es)
            return j, nm, bad, tries
        cj, cn, cb, ct = stats([e for e in ev if e[3][-1:].isdigit()]); nj, nn, nb, nt = stats([e for e in ev if not e[3][-1:].isdigit()])
        mins = (time.time() - time.mktime(time.strptime(since, '%Y-%m-%d %H:%M:%S'))) / 60
        ok = mins >= 30 and cj >= 30 and cn <= 0.02 * max(ct, 1) and cb / max(cj, 1) <= 1.5 * nb / max(nj, 1) + 0.02
        log('names since', since, f'({mins:.0f} min): copied joins {cj}, name refusals {cn} of {ct} tries, bans/removals {cb};',
            f'nouns joins {nj}, name refusals {nn} of {nt}, bans/removals {nb}', '-> copy only' if ok else '')
        if ok: open(NAMES + 'mode', 'w').write('copy\n')
