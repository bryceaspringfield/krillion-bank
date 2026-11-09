# Scales the Puffer Party fleet to the addresses it can use: every 15 minutes (kio_scale.sbatch) it reads the egress gateway's list
# (~/.cache/wb_broker/egresses.d/*: name, URL, address, kind, time, ok) and submits a kio_fleet.sbatch job (EGRESS=gw:<name>, K bots)
# for each working egress whose address no running fleet job uses yet, e.g. an Oracle VM once it launches or a phone back on Wi-Fi;
# and it adds a guest minter (kio_mint.sbatch) while the guest spool is empty, up to MINT_MAX.
import glob, os, re, subprocess, time
H = '/home/baspring/projects/independent/krillion/'
LOGS = H + '99_overall/output/logs/'
K = int(os.environ.get('K', '30')); MINT_MAX = int(os.environ.get('MINT_MAX', '28'))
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
spool = len(glob.glob(H + '30_io/guest_spool/guest_*.json'))
mints = sorted(int(j[1].rsplit('_', 1)[1]) if j[1] != 'krill_mint' else 1 for j in jobs if j[1].startswith('krill_mint'))
log('spool', spool, 'minters', len(mints))
for n in range(max(mints + [1]) + 1, max(mints + [1]) + 1 + (min(4, MINT_MAX - len(mints)) if spool == 0 else 0)):  # up to 4 a run while the spool is empty
    r = subprocess.run(AUTOSUB + ['-t', '03:00:00', '-c', '2', '--mem=4G', '--export=ALL', '-J', f'krill_mint_{n}', '--dependency=singleton',
                        H + '30_io/kio_mint.sbatch'], capture_output=True, text=True)
    log('minter', n, (r.stdout.strip().splitlines() or [''])[-1])
