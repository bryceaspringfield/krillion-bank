# Live rooms page data: every minute, writes live.json (each running Puffer Party room, its phase and players, and the display name of
# the fleet bot seated there) and force-pushes it as the one commit of the krillion-bank repository's `live` branch, which the page
# https://bryceaspringfield.github.io/krillion-bank/live.html reads. A bot's seat comes from its job's status file (30_io/status/<job>.json,
# written every 20 s by kio_light.py since 2026-11-09) or, for a job started before then, from its log: a bot is seated in the room its
# last phase line names when that line is under 90 s old (bots log one every 30 s), under the name of its last join there.
import datetime, glob, json, os, re, subprocess, sys, time
from curl_cffi import requests
H = '/home/baspring/projects/independent/krillion/'
LOGS = H + '99_overall/output/logs/'; STATUS = H + '30_io/status/'
REPO = H + '.temp/live_repo/'; G = '/home/baspring/.local/bin/git'
HDR = {'origin': 'https://krillion.io', 'referer': 'https://krillion.io/party'}
END = float(os.environ['DEADLINE']) if os.environ.get('DEADLINE') else time.time() + float(os.environ.get('HOURS', '2.9')) * 3600

# the room list pages by a cursor <time ms>:<code>, newest first; a page of rooms open over half an hour costs about 0.8 s, where a
# page of newer rooms costs 0.1 s (2026-11-10 13:20 ET: 50 pages, 2,498 rooms, 39 s on one connection), so a read after the first
# splits the list into SEG stretches of equal time, measured from the previous read's pages, and reads them at once, each from a
# cursor made of its start time, until its next cursor passes the next stretch's start; a room two stretches name counts once
SEG = 8  # 2026-11-10: the slowest stretch bounds a read; 8 stretches bring 39 s to about 5 s
import concurrent.futures as _cf
_POOL = _cf.ThreadPoolExecutor(SEG * 2)
PREV = {'pages': []}  # (the time of the cursor which began the page, seconds the page took), from the last whole read
def _walk(start, stop):
    import threading as _t
    tl = globals().setdefault('_TLS', _t.local())
    if not hasattr(tl, 's'): tl.s = requests.Session(impersonate='chrome')
    out, pages, cur = [], [], start
    for _ in range(400):
        a = time.time()
        r = tl.s.get('https://party.krillion.io/rooms' + (f'?cursor={cur}' if cur else ''), headers=HDR, timeout=20)
        if r.status_code != 200: return None
        d = r.json(); tp = time.time(); out += [dict(x, _t=tp) for x in d.get('rooms', [])]
        pages.append((int(cur.split(':')[0]) if cur else 10 ** 15, tp - a)); cur = d.get('nextCursor')
        if not cur or (stop is not None and int(cur.split(':')[0]) < stop): break
    return out, pages
def rooms():
    pg = sorted(PREV['pages'], reverse=True)
    starts = [None]
    if len(pg) >= SEG * 2:
        tot = sum(t for _, t in pg); acc = 0
        for ts, t in pg:
            acc += t
            if acc >= tot * len(starts) / SEG and len(starts) < SEG and ts < 10 ** 15: starts.append(ts)
    stops = [s_ for s_ in starts[1:]] + [None]
    res = list(_POOL.map(lambda ab: _walk(f'{ab[0]}:ZZZZ' if ab[0] else None, ab[1]), zip(starts, stops)))
    if any(r_ is None for r_ in res): return None
    seen, out, pages = set(), [], []
    for o, p_ in res:
        pages += p_
        for x in o:
            if x['code'] not in seen: seen.add(x['code']); out.append(x)
    PREV['pages'] = pages
    return out

def seats():
    jobs = [l.split() for l in subprocess.run(['squeue', '-u', 'baspring', '-h', '-o', '%i %j %T'], capture_output=True, text=True).stdout.splitlines()]
    live = {j[0] for j in jobs if j[2] == 'RUNNING'}
    # pool groups (kio_pool.py) report as <pool job>_<group>, in status files only
    pool = [(os.path.basename(f)[:-5], 'pool', 'RUNNING') for f in glob.glob(STATUS + '*_*.json') if os.path.basename(f).split('_')[0] in live]
    jobs = [j for j in jobs if j[1].startswith('krill_fleet') and j[2] == 'RUNNING'] + pool
    now = time.time(); t90 = (datetime.datetime.now() - datetime.timedelta(seconds=90)).strftime('%H:%M:%S')
    out = []  # (code, display name, seated since or None, job, the bot's view of the room or None)
    for jid, name, _ in jobs:
        try:
            st = json.load(open(STATUS + jid + '.json'))
            if now - st['t'] < 60:
                out += [(b['code'], b['name'], b['since'], jid, b.get('view')) for b in st['bots']]; continue
        except (OSError, ValueError, KeyError): pass
        try: lines = open(LOGS + f'kio_fleet_{jid}.log', errors='replace').read().splitlines()
        except OSError: continue
        last, jn = {}, {}
        for ln in lines:
            p = ln.split(' ')
            if len(p) < 4: continue
            if p[3] == 'phase': last[p[1]] = (p[0], p[2])
            elif p[2] == 'joined':
                m = re.match(r'\S+ \S+ joined (\S+)(?: as (.+))?$', ln)
                if m: jn[(p[1], m.group(1))] = (m.group(2) or p[1], p[0])
        for bot, (t, code) in last.items():
            if t >= t90:
                nm, tj = jn.get((bot, code), (bot, None))
                out.append((code, nm, None, jid, None))
    return out

# the room list is read in threads of their own while views go out every 5 s; a whole read misses some live rooms (the list changes
# during its pages), so a room seen in any read of the last 20 s counts, with the newest read's fields
import threading
LIST = {'rooms': None}; SEEN = {}  # room code -> (time of the read naming it, its fields)
# 2 readers of the room list, started 4 s apart, each reading the whole list (about 4 s on one kept connection) every 8 s, so a
# room's fields are about 4 s old; a room no read started in the last 20 s named has ended (2026-11-09)
def lister(delay):
    time.sleep(delay)
    while time.time() < END:
        t0 = time.time()
        try:
            rs = rooms()
            if rs is not None:
                # the whole read goes to a shared file the bots read in place of their own walks (kio_bots.py rooms)
                RF = H + '30_io/.cache/rooms.json'
                with open(RF + f'.{threading.get_ident()}', 'w') as fh: json.dump({'t': t0, 'rooms': rs}, fh, separators=(',', ':'))
                os.replace(RF + f'.{threading.get_ident()}', RF)
                # each room takes the time of the page naming it, and stays until a whole read has missed it: 20 s, or the last read's
                # length plus 10 s (2026-11-10 13:00 ET: a whole read grew to 39 s for 2,498 rooms, and the old rule, 20 s from the
                # read's start, dropped every room, showing 0 running rooms)
                for x in rs:
                    if x['code'] not in SEEN or SEEN[x['code']][0] < x['_t']: SEEN[x['code']] = (x['_t'], x)
                keep = max(20, time.time() - t0 + 10)
                for c in [c for c, (t, _) in list(SEEN.items()) if time.time() - t > keep]: SEEN.pop(c, None)
                LIST['rooms'] = [x for _, x in list(SEEN.values())]
        except Exception as e: print(time.strftime('%H:%M:%S'), 'list error', str(e)[:200], flush=True)
        time.sleep(max(1, 8 - (time.time() - t0)))
VIEWS = {}
def bot_state(v):
    # what a seated bot is doing, from its own view of the room: 'playing' in a round it is still in, 'watching' a round it is out of
    # (eliminated, or seated after the round began), 'waiting' in a lobby or countdown, 'between games' after a game
    if not v: return ''
    me = [p for p in v.get('players', []) if len(p) > 2 and p[2]]
    ph = v.get('phase')
    if ph == 'round': return 'playing' if me and me[0][1] else 'watching'
    if ph in ('lobby', 'countdown'): return 'waiting'
    if ph == 'over': return 'between games'
    return ''
def build():
    rs = LIST['rooms']
    if rs is None: return None
    seat = {}
    VIEWS.clear()
    for code, nm, since, jid, v in seats():
        seat.setdefault(code, []).append([nm, since, bot_state(v)])
        if v and code not in VIEWS: VIEWS[code] = dict(v, code=code, bot=nm, since=since, t=int(time.time()))
    # a room in phase 'over' with players is between games (it returns to a lobby or round), so it counts as running
    run = [x for x in rs if x.get('phase') != 'over' or x['players'] > 0]
    # a seated bot's own view gives the room's phase (10 s old), where the list's is up to 100 s old (2026-11-09: 12% of rooms with a bot differed)
    rows = [[x['code'], (VIEWS.get(x['code']) or {}).get('phase') or x.get('phase'), x['players'], x['maxPlayers'], seat.get(x['code'], [])] for x in run]
    # a room a bot sits in which the list misses (a full or running room, or one opened after the read) counts too, with its phase and
    # players from the bot's own view (2026-11-10 13:22 ET: 685 of 1,637 seated bots sat in rooms the list lacked, 481 of them in a round)
    have = {r[0] for r in rows}
    for code, bs in seat.items():
        v = VIEWS.get(code)
        if code in have or not v or not v.get('phase'): continue
        n = len(v.get('players', [])); rows.append([code, v['phase'], n, n, bs])
    rows.sort(key=lambda r: (not r[4], r[1] != 'lobby', -r[2]))
    cov = sum(bool(r[4]) for r in rows)
    return {'t': int(time.time()), 'rooms_running': len(rows), 'rooms_with_bot': cov,
            'rooms_full_without_bot': sum(not r[4] and r[2] >= r[3] for r in rows),
            'rooms_empty_without_bot': sum(not r[4] and r[2] == 0 for r in rows),
            'rooms_two_bots': sum(len(r[4]) > 1 for r in rows),
            'bots_seated': sum(len(v) for v in seat.values()),
            'bots_playing': sum(b[2] == 'playing' for v in seat.values() for b in v),
            'bots_watching': sum(b[2] == 'watching' for v in seat.values() for b in v),
            'bots_in_ended_rooms': sum(len(v) for k, v in seat.items() if k not in {r[0] for r in rows}),
            **(ANS['stats'] or {}),
            'cols': ['code', 'phase', 'players', 'max_players', 'bots'], 'rooms': rows}

def git(*a): return subprocess.run([G, '-C', REPO, *a], capture_output=True, text=True)

def setup():
    if not os.path.isdir(REPO + '.git'):
        os.makedirs(REPO, exist_ok=True); git('init', '-q'); git('remote', 'add', 'origin', 'https://github.com/bryceaspringfield/krillion-bank.git')
        git('checkout', '-q', '--orphan', 'live')
        git('config', 'user.name', 'Bryce Springfield'); git('config', 'user.email', 'bryceaspringfield@users.noreply.github.com')

setup(); first = git('rev-parse', '-q', '--verify', 'HEAD').returncode != 0
for _d in (0, 4): threading.Thread(target=lister, args=(_d,), daemon=True).start()
# the public bank page (10_quizlet/k_publish.sh: rebuilds site/index.html and pushes it on a change) every 30 minutes; it had run
# only by hand, last at 15:23 ET on 2026-11-09
def publisher():
    while time.time() < END:
        try:
            # a job of its own (1 core, 30 minutes), since run here on the pool's 4 busy cores it passed the 25-minute timeout in 8 of 10 hours
            # on 2026-11-10 and held the publish lock while it ran; its memory is k_publish.sh's own measured need, since a 7 GB job handed the
            # build to an 18 GB one and each publish waited for two nodes (28844089 then 28844574: 6 and 11 minutes, 2026-11-12); --requeue
            # admits mit_preemptable, since 12 publishes waited 1 to 10 minutes on the other partitions (28893376 to 28916747, 2026-11-12)
            try: mem = max(7168, int(open(H + '.temp/k_publish_need_mb').read().split()[0]))
            except (OSError, ValueError, IndexError): mem = 16384
            q = subprocess.run(['squeue', '-u', 'baspring', '-h', '-n', 'kbank_publish', '-o', '%i'], capture_output=True, text=True).stdout.split()
            if q: print(time.strftime('%H:%M:%S'), 'bank page job', q[0], 'still queued or running', flush=True)
            else:
                r = subprocess.run(['bash', '/home/baspring/.claude/skills/efficiency/autosub.sh', '--parsable', '--job-name=kbank_publish', '--cpus-per-task=1', '--requeue',
                                    f'--mem={mem}M', '--time=00:30:00', '--constraint=rocky8', '-o', H + '99_overall/output/logs/kbank_publish_%j.log',
                                    H + '10_quizlet/k_publish.sh'], capture_output=True, text=True, timeout=300)
                print(time.strftime('%H:%M:%S'), 'bank page job', (r.stdout.strip().splitlines() or [''])[-1][:40], r.stderr.strip()[-160:], flush=True)
        except Exception as e: print(time.strftime('%H:%M:%S'), 'bank page error', str(e)[:200], flush=True)
        time.sleep(1800)
threading.Thread(target=publisher, daemon=True).start()
# answer counts for the page (2026-11-10): every party_answers_*.jsonl is read once at start, then only its new lines each minute. An
# answer is new the first time its (prompt, answer) pair, both reduced to letters and digits as in coverage_estimate.py, appears
# accepted in any file; the page shows new answers and new prompts first seen in the last hour, accepted answers recorded in the last
# hour, and the distinct accepted answers held
ANS = {'off': {}, 'first_a': {}, 'first_p': {}, 'last_a': {}, 'min': {}, 'stats': None}
def answer_stats():
    import re as _re
    kk = lambda t: _re.sub(r'[^a-z0-9]', '', (t or '').lower())
    recent = []  # accepted answers' times, for the hour's count
    while time.time() < END:
        try:
            for f in glob.glob(H + '30_io/party_answers_*.jsonl'):
                try: n = os.path.getsize(f)
                except OSError: continue
                o = ANS['off'].get(f, 0)
                if n <= o: continue
                with open(f, 'rb') as fh:
                    fh.seek(o); chunk = fh.read(n - o)
                cut = chunk.rfind(b'\n') + 1  # a line still being written waits for the next pass
                ANS['off'][f] = o + cut
                for ln in chunk[:cut].decode('utf-8', 'replace').splitlines():
                    try: d = json.loads(ln)
                    except ValueError: continue
                    if d.get('tier') == 'miss' or d.get('why'): continue
                    c, a, ts = kk(d.get('category')), kk(d.get('answer')), d.get('ts') or ''
                    if not c or not a: continue
                    if ts < ANS['first_p'].get(c, '~'): ANS['first_p'][c] = ts
                    if ts < ANS['first_a'].get((c, a), '~'): ANS['first_a'][(c, a)] = ts
                    recent.append(ts); ANS['last_a'][(c, a)] = max(ts, ANS['last_a'].get((c, a), ''))
                    ANS['min'][ts[:16]] = ANS['min'].get(ts[:16], 0) + 1
            hr = (datetime.datetime.now() - datetime.timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%S')
            recent = [t for t in recent if t >= hr]
            ANS['stats'] = {'new_answers_hour': sum(t >= hr for t in ANS['first_a'].values()),
                            'new_prompts_hour': sum(t >= hr for t in ANS['first_p'].values()),
                            'answers_recorded_hour': len(recent), 'answers_distinct': len(ANS['first_a']), 'prompts_distinct': len(ANS['first_p'])}
            # the last 24 hours: accepted answers recorded (per-minute counts), distinct prompt-answer pairs seen, and pairs first seen
            day = (datetime.datetime.now() - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%S')
            for m in [m for m in ANS['min'] if m < day[:16]]: ANS['min'].pop(m)
            ANS['stats'].update({'answers_recorded_day': sum(ANS['min'].values()), 'answers_unique_day': sum(t >= day for t in ANS['last_a'].values()),
                                 'new_answers_day': sum(t >= day for t in ANS['first_a'].values())})
        except Exception as e: print(time.strftime('%H:%M:%S'), 'answer stats error', str(e)[:200], flush=True)
        time.sleep(60)
threading.Thread(target=answer_stats, daemon=True).start()
def claim_pruner():
    # removes claims no bot has touched for 90 s (a seated bot touches its room every 15 s), since the bots now skip any claimed room
    # by name and leave the pruning to this one process (2026-11-10)
    D_ = H + '30_io/claims/'
    while time.time() < END:
        now = time.time()
        try:
            for e in os.scandir(D_):
                try:
                    if now - e.stat().st_mtime > 90: os.remove(e.path)
                except OSError: pass
        except OSError: pass
        time.sleep(20)
threading.Thread(target=claim_pruner, daemon=True).start()
EVERY = 5; LAST = [0]
while time.time() < END:
    t0 = time.time()
    try:
        d = build()
        if d:
            json.dump(d, open(REPO + 'live.json.t', 'w'), separators=(',', ':')); os.replace(REPO + 'live.json.t', REPO + 'live.json')
            # raw.githubusercontent.com serves each path from a 5-minute cache whatever the query string (2026-11-09: a copy 93 s old and
            # aging while pushes went out every 20 s), so every push writes new paths, which no cache holds: s/<slot>.json (the rooms) and
            # s/<slot>_<letter>.json (the seated bots' views of the rooms whose code starts with the letter, read by watch.html), slot
            # being the time in 5 s units; a slot the loop skipped gets a copy, and slots over 3 minutes old are removed
            import shutil
            if os.path.isdir(REPO + 'rooms'): shutil.rmtree(REPO + 'rooms')
            os.makedirs(REPO + 's', exist_ok=True)
            slot = int(time.time()) // 5; by = {}
            for code, v in VIEWS.items(): by.setdefault(code[:1], {})[code] = v
            for k in range(max(LAST[0] + 1, slot - 6) if LAST[0] else slot, slot + 1):
                shutil.copyfile(REPO + 'live.json', REPO + f's/{k}.json')
                for L in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ': json.dump(by.get(L, {}), open(REPO + f's/{k}_{L}.json', 'w'), separators=(',', ':'), ensure_ascii=False)
            LAST[0] = slot
            for f in os.listdir(REPO + 's'):
                if int(f.split('.')[0].split('_')[0]) < slot - 36: os.remove(REPO + 's/' + f)
            git('add', '-A', '.')
            # one commit only: the branch holds the newest state and no history
            r = git('commit', '-q', *([] if first else ['--amend']), '-m', 'live rooms ' + time.strftime('%Y-%m-%d %H:%M:%S ET'))
            first = False
            p = git('push', '-q', '-f', 'origin', 'live')
            print(time.strftime('%H:%M:%S'), 'running', d['rooms_running'], 'with bot', d['rooms_with_bot'], 'two bots', d['rooms_two_bots'],
                  'bots', d['bots_seated'], 'views', len(VIEWS), 'push', p.returncode, p.stderr.strip()[:200], flush=True)
    except Exception as e: print(time.strftime('%H:%M:%S'), 'error', str(e)[:200], flush=True)
    time.sleep(max(3, EVERY - (time.time() - t0)))
