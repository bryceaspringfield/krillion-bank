import asyncio, collections, math, json, os, re, sys, time, random, glob, subprocess
from curl_cffi.requests import AsyncSession
from curl_cffi import CurlHttpVersion
H = '/home/baspring/projects/independent/krillion/'
sys.path.insert(0, H + '10_io'); sys.path.insert(0, H + '30_quizlet/')
from io_common import answer_lists, key, others_misses
sys.path.insert(0, os.path.expanduser('~/.claude/skills/efficiency')); import backoff
K, FIRST = int(sys.argv[1]), int(sys.argv[2]); HOURS = float(os.environ.get('HOURS', '2.8'))
END = float(os.environ.get('KIO_END') or time.time() + HOURS * 3600)
PHI = float(os.environ.get('PHI', '0.924')); PROXY = os.environ.get('PROXY')
NOUNS = json.load(open(H + '10_io/bot_names.json'))['nouns']
TESTS = ["Kirk's Hairy Assfish", "Kirk's assfish", 'assfish', "Kirk's Dik-Dik", 'Ys'] + json.load(open(H + '30_quizlet/names_test.json'))['names']
LLMF = H + '10_io/llm_answers.json'; CL = H + '10_io/claims/'; os.makedirs(CL, exist_ok=True)
L, M = answer_lists()
OM = others_misses()
TF = open(H + f'10_io/party_tested_{FIRST}.jsonl', 'a')
AF = open(H + f'10_io/party_abbrev_{FIRST}.jsonl', 'a')
CF = open(H + f'10_io/party_chat_{FIRST}.jsonl', 'a')
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36'
HDR = {'origin': 'https://krillion.io', 'referer': 'https://krillion.io/party', 'user-agent': UA}
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)

SPOOL = os.environ.get('SPOOL', H + '10_io/guest_spool')
JOB = os.environ.get('SLURM_JOB_ID', str(os.getpid()))
RATED_EVERY = int(os.environ.get('RATED_EVERY', '10'))
V6OPT = None
if os.environ.get('V6') == '1':
    import socket
    from curl_cffi import CurlOpt
    a6 = socket.getaddrinfo('party.krillion.io', 443, socket.AF_INET6)[0][4][0]
    V6OPT = {CurlOpt.CONNECT_TO: [f'party.krillion.io:443:[{a6}]:443']}
    from curl_cffi import Curl
    import curl_cffi.curl as _cc
    _setopt = Curl.setopt
    def _setopt_ct(self, option, value):
        if option != CurlOpt.CONNECT_TO: return _setopt(self, option, value)
        sl = getattr(self, '_connect_to', None) or _cc.ffi.NULL
        for v in value: sl = _cc.lib.curl_slist_append(sl, v.encode() if isinstance(v, str) else v)
        self._connect_to = sl
        ret = _cc.lib._curl_easy_setopt(self._curl, option, sl); self._check_error(ret, 'setopt', option, value); return ret
    Curl.setopt = _setopt_ct
def running(j, live):
    return j in live or j.split('_')[0] in live
def reclaim():
    try: live = set(subprocess.run(['squeue', '-u', os.environ.get('USER', ''), '-h', '-o', '%A'], capture_output=True, text=True, timeout=60).stdout.split())
    except Exception: return 0
    if not live: return 0
    n = 0
    for f in glob.glob(SPOOL + '/guest_*.json.taken.*'):
        j = f.rsplit('.', 1)[1]
        try:
            if running(j, live): continue
            if time.time() - os.path.getmtime(f) > 11 * 3600: os.remove(f); continue
            os.rename(f, f.split('.taken.')[0]); n += 1
        except OSError: pass
    return n
GQ = {'t': 0.0, 'l': []}
async def guest():
    while True:
        if not GQ['l'] or time.time() - GQ['t'] > 60: GQ['l'] = sorted(glob.glob(SPOOL + '/guest_*.json'), reverse=True); GQ['t'] = time.time()
        while GQ['l']:
            f = GQ['l'].pop()
            t = f + '.taken.' + JOB
            try: os.rename(f, t)
            except OSError: continue
            return json.load(open(t)), os.path.getmtime(t), t
        await asyncio.sleep(3)

RJC = {'t': 0.0, 's': set()}
def rejoin_codes():
    now = time.time()
    if now - RJC['t'] > 10:
        RJC['t'] = now; out = set()
        try:
            for e in os.scandir(RJ):
                try: age = now - e.stat().st_mtime
                except OSError: continue
                if age < 900: out.add(e.name)
                elif age > 1800:
                    try: os.remove(e.path)
                    except OSError: pass
        except OSError: pass
        RJC['s'] = out
    return RJC['s']
CLL = {'t': 0.0, 's': set()}
def claimed_codes():
    if time.time() - CLL['t'] > 3:
        try: CLL['s'] = set(os.listdir(CL))
        except OSError: pass
        CLL['t'] = time.time()
    return CLL['s']
def claim(code, who):
    f = CL + code
    try:
        if os.path.exists(f) and time.time() - os.path.getmtime(f) > 90: os.remove(f)
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, who.encode()); os.close(fd); return True
    except OSError: return False
def owner(code):
    try: return open(CL + code).read().strip()
    except OSError: return None
def unclaim(code, who):
    try:
        if owner(code) == who: os.remove(CL + code)
    except OSError: pass
def touch(code):
    try: os.utime(CL + code)
    except OSError: pass

GATE = {'gap': float(os.environ.get('JOIN_GAP', '6')), 'last': 0.0, 'until': 0.0, 'lock': None, 'floor': 0.0}
ADDR_PACE = False
ADDR_RATE = 45
ADDRK = {'addr': os.environ.get('ADDR', '').strip(), 'n': 0, 'ok': 0, 'tm': 0, 'rate': float(ADDR_RATE)}
def addr_share():
    a = ADDRK['addr']
    if not a:
        from curl_cffi import requests as _rq
        a = _rq.get('https://checkip.amazonaws.com', proxy=PROXY or None, timeout=20).text.strip()
        if not re.fullmatch(r'[0-9a-f.:]+', a): return
        ADDRK['addr'] = a
    d = H + '10_io/gate/' + a + '/'; os.makedirs(d, exist_ok=True)
    me = d + JOB
    with open(me, 'a'): pass
    os.utime(me, None); t_me = os.stat(me).st_mtime
    n = sum(1 for e in os.scandir(d) if not e.name.startswith('_') and t_me - e.stat().st_mtime < 60)
    rf = d + '_rate'
    try: R = float(open(rf).read().strip() or ADDR_RATE)
    except (OSError, ValueError): R = float(ADDR_RATE)
    if ADDRK['ok'] or ADDRK['tm']:
        R = min(60.0, max(3.0, R * 0.8 ** ADDRK['tm'] + 0.3 * ADDRK['ok'])); ADDRK['ok'] = ADDRK['tm'] = 0
        with open(rf + '.' + JOB, 'w') as f: f.write(f'{R:.2f}')
        os.replace(rf + '.' + JOB, rf)
    if n != ADDRK['n'] or abs(R - ADDRK['rate']) > 5: log('address', a, 'shared by', n, 'groups at', round(R, 1), 'joins a minute; joins at least', round(max(1, n) * 60 / R, 1), 's apart')
    ADDRK['n'] = n; ADDRK['rate'] = R; GATE['floor'] = max(1, n) * 60 / R
async def join_slot():
    if GATE['lock'] is None: GATE['lock'] = asyncio.Lock()
    async with GATE['lock']:
        w = max(GATE['until'], GATE['last'] + max(GATE['gap'], GATE['floor'] if ADDR_PACE else 0)) - time.time()
        if w > 0: await asyncio.sleep(w)
        GATE['last'] = time.time()
def join_result(ok, toomany):
    if toomany: ADDRK['tm'] += 1
    elif ok: ADDRK['ok'] += 1
    if toomany: GATE['gap'] = min(90.0, GATE['gap'] * 1.25); GATE['until'] = time.time() + 120; log('join gap', round(GATE['gap'], 1), 's after a refusal')
    elif ok: GATE['gap'] = max(4.0, GATE['gap'] * 0.9)
FULL = {}
FD = H + '10_io/full/'; os.makedirs(FD, exist_ok=True)
RJ = H + '10_io/rejoin/'; os.makedirs(RJ, exist_ok=True)
FULLPH = {}
def mark_full(code, skip=600):
    t = time.time() - (600 - skip); FULL[code] = max(FULL.get(code, 0), t) if skip == 600 else t
    try:
        with open(FD + code, 'w') as f_: f_.write(FULLPH.get(code) or '')
        os.utime(FD + code, (t, t))
    except OSError: pass
def read_full():
    now = time.time()
    try:
        for e in os.scandir(FD):
            try: t = e.stat().st_mtime
            except OSError: continue
            if now - t > 600:
                try: os.remove(e.path)
                except OSError: pass
            elif t > FULL.get(e.name, 0):
                FULL[e.name] = t
                try: FULLPH[e.name] = open(e.path).read().strip() or FULLPH.get(e.name)
                except OSError: pass
    except OSError: pass
RL = {'t': 0.0, 'rooms': [], 'lock': None}
async def rooms_cached(s, age=8):
    if RL['lock'] is None: RL['lock'] = asyncio.Lock()
    async with RL['lock']:
        if time.time() - RL['t'] > age: RL['rooms'], RL['whole'] = await rooms(s); RL['t'] = time.time(); read_full()
    return RL['rooms']
def rooms_now(s, age=20):
    if time.time() - RL['t'] > age and not (RL.get('task') and not RL['task'].done()):
        RL['task'] = asyncio.get_running_loop().create_task(rooms_cached(s, age))
    return RL['rooms']
async def rooms(s):
    try:
        d = json.load(open(H + '10_io/.cache/rooms.json'))
        if time.time() - d['t'] < 10: return d['rooms'], True
    except (OSError, ValueError, KeyError): pass
    out, cur = [], None
    for _ in range(400):
        r = await s.get('https://party.krillion.io/rooms' + (f'?cursor={cur}' if cur else ''), headers=HDR, timeout=20)
        if r.status_code != 200: return out, False
        d = r.json(); out += d.get('rooms', []); cur = d.get('nextCursor')
        if not cur: return out, True
    return out, False

NAMES = H + '10_io/names/'; os.makedirs(NAMES, exist_ok=True)
SEEN_NAMES = []; SEEN_SET = set(); NOUN_SET = {x.lower() for x in NOUNS}
SEENF = open(NAMES + f'seen_{FIRST}.txt', 'a')
def note_name(nm, write=True):
    if not isinstance(nm, str): return
    nm = nm.strip()
    if not nm or len(nm) > 15 or nm[-1].isdigit() or nm.lower() in NOUN_SET or nm in SEEN_SET: return
    SEEN_SET.add(nm); SEEN_NAMES.append(nm)
    if write: SEENF.write(nm + '\n'); SEENF.flush()
for _f in glob.glob(NAMES + 'seen_*.txt'):
    for _l in open(_f, errors='replace'): note_name(_l.rstrip('\n'), write=False)
MODE = {'t': 0.0, 'v': 'mix'}
def name_mode():
    if time.time() - MODE['t'] > 60:
        try: MODE['v'] = open(NAMES + 'mode').read().strip()
        except OSError: MODE['v'] = 'mix'
        MODE['t'] = time.time()
    return MODE['v']
NOUN_SHARE = 1.0
_BN = json.load(open(H + '10_io/bot_names.json'))
def _uniq(xs):
    out, s_ = [], set()
    for x in xs:
        if x.lower() not in s_: s_.add(x.lower()); out.append(x)
    return out
US_NAMES = _uniq(_BN.get('us_names', []) + _BN.get('global_names', [])); US_NAME_SHARE = 2 / 3
WORDS = _uniq(NOUNS + _BN.get('wiki_words', [])); NOUN_SET |= {x.lower() for x in WORDS}
def pick_name(noun):
    if US_NAMES and random.random() < US_NAME_SHARE:
        n = random.choice(US_NAMES); return n.capitalize() if random.random() < 0.5 else n.lower()
    if not SEEN_NAMES or random.random() < NOUN_SHARE: return random.choice(WORDS) if WORDS else noun
    return random.choice(SEEN_NAMES) + (str(random.randint(0, 9)) if random.random() < 0.5 else '')

class Bot:
    def __init__(self, n):
        self.n = n; i = 4 + n - 101 if n < 200 else 100 + n - 201; self.name = NOUNS[i % len(NOUNS)]; self.who = f'{JOB}:{self.name}'; self.seat = None; self.pk = None; self.code = None
        self.rated = RATED_EVERY > 0 and n % RATED_EVERY == 0
        self.out = open(H + f'10_io/party_answers_L{n}.jsonl', 'a'); self.code = None
    async def token(self):
        r = await self.s.get('https://krillion.io/api/party/token', headers=HDR, timeout=20)
        return r.json().get('token') if r.status_code == 200 else None
    async def run(self):
        while time.time() < END:
            ho = HANDOFF.pop(self.n, None)
            if ho and os.path.exists(ho['gf']): g, t_guest, gf = ho['g'], ho['t_guest'], ho['gf']
            else: ho = None; g, t_guest, gf = await guest()
            self.g, self.t_guest, self.gf = g, t_guest, gf
            async with AsyncSession(impersonate='chrome', http_version=CurlHttpVersion.V1_1, proxy=PROXY or None, curl_options=V6OPT) as s:
                self.s = s
                for k, v in g.items(): s.cookies.set(k, v, domain='krillion.io')
                if ho and ho.get('code') and ho.get('pk') and ho.get('pid'):
                    try:
                        self.code, self.pk, self.jname = ho['code'], (ho['code'], ho['pk']), ho.get('jname') or pick_name(self.name)
                        claim(self.code, self.who); touch(self.code); tok = None
                        for i in range(3):
                            try:
                                tok = await asyncio.wait_for(self.token(), 20); backoff.ok('krill_party_token'); break
                            except Exception:
                                p_ = backoff.fail('krill_party_token'); await asyncio.sleep(p_)
                        if not tok: raise RuntimeError('no guest token')
                        log(self.name, self.code, 'seat taken back after the code update')
                        await self.play({'playerId': ho['pid'], 'playerKey': ho['pk']}, tok)
                    except Exception as e:
                        log(self.name, 'seat take-back failed', repr(e)[:80])
                        try: await asyncio.wait_for(leave_seat(s, ho['code'], ho['pk'], None), 10)
                        except Exception: pass
                        unclaim(ho['code'], self.who); self.code = None; self.pk = None
                while time.time() < END and time.time() - t_guest < 11.5 * 3600 and not getattr(self, 'newguest', False):
                    try: await self.room_once()
                    except Exception as e:
                        log(self.name, 'room error', str(e)[:100]); NETERR.append(time.time()) if 'proxy' in str(e).lower() or 'SOCKS' in str(e) else None
                        p_ = backoff.fail('krill_party_room'); await asyncio.sleep(p_)
            if time.time() - t_guest >= 11.5 * 3600 or getattr(self, 'newguest', False):
                self.newguest = False
                try: os.remove(gf)
                except OSError: pass
    async def rated_once(self):
        await join_slot(); tok = await self.token()
        if not tok: log(self.name, 'no token'); p_ = backoff.fail('krill_party_token'); await asyncio.sleep(p_); return
        self.jname = pick_name(self.name); size = random.choice(['party', 'crowd'])
        r = await self.s.post('https://party.krillion.io/quick-play', json={'name': self.jname, 'character': 'krill', 'size': size, 'rated': True, 'seen': [], 'guestToken': tok}, headers=HDR, timeout=90)
        d = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        join_result(bool(d.get('playerKey')), 'too many' in str(d.get('error', '')).lower())
        if d.get('playerKey'): backoff.ok('krill_party_quickplay')
        if not d.get('playerKey') or not d.get('code'):
            err = d.get('error') or r.status_code; log(self.name, 'rated queue refused', err, 'as', self.jname)
            if 'already in a lobby' in str(err).lower(): self.newguest = True
            if 'different name' in str(err).lower(): self.jname += str(random.randint(0, 9))
            p_ = backoff.fail('krill_party_quickplay'); await asyncio.sleep(p_); return
        self.code = d['code']; claim(self.code, self.who); log(self.name, 'rated', size, 'seat', self.code)
        await self.play(d, tok)
    async def quick_once(self):
        await join_slot(); tok = await self.token()
        if not tok: log(self.name, 'no token'); p_ = backoff.fail('krill_party_token'); await asyncio.sleep(p_); return
        self.jname = pick_name(self.name); size = random.choice(QUICK_SIZES)
        r = await self.s.post('https://party.krillion.io/quick-play', json={'name': self.jname, 'character': 'krill', 'size': size, 'rated': False, 'seen': [], 'guestToken': tok}, headers=HDR, timeout=90)
        d = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        join_result(bool(d.get('playerKey')), 'too many' in str(d.get('error', '')).lower())
        if d.get('playerKey'): backoff.ok('krill_party_quickplay')
        if not d.get('playerKey') or not d.get('code'):
            err = d.get('error') or r.status_code; log(self.name, 'quick play refused', err, 'as', self.jname)
            if 'already in a lobby' in str(err).lower(): self.newguest = True
            if 'different name' in str(err).lower(): self.jname += str(random.randint(0, 9))
            p_ = backoff.fail('krill_party_quickplay'); await asyncio.sleep(p_); return
        self.code = d['code']; ok = claim(self.code, self.who); touch(self.code)
        log(self.name, 'quick play', size, 'seat', self.code, '' if ok else '(another bot holds the claim)')
        await self.play(d, tok)
    async def room_once(self):
        if DRAIN['on']: await asyncio.sleep(5); return
        if self.rated and not self.code: return await self.rated_once()
        last0 = GATE['last']; await join_slot()
        rs = await rooms_cached(self.s)
        if not self.code:
            now = time.time()
            rs = [x for x in rs if x['maxPlayers'] >= MIN_SEATS and not x.get('rated') and x['players'] < x['maxPlayers'] and x['players'] >= MIN_PLAYERS
                  and (now - FULL.get(x['code'], 0) > 600 or (FULLPH.get(x['code']) == 'round' and x.get('phase') in ('lobby', 'over')))]
            rj = rejoin_codes()
            rs.sort(key=lambda x: (x['code'] not in rj, x.get('phase') not in ('lobby', 'countdown', 'over'), -x['players'], -x['players'] / x['maxPlayers']))
            taken = claimed_codes()
            for x in rs:
                if x['code'] in taken: continue
                if claim(x['code'], self.who):
                    self.code = x['code']
                    if x['code'] in rj:
                        try: os.remove(RJ + x['code'])
                        except OSError: pass
                        log(self.name, x['code'], 'rejoining a room a dead bot left')
                    break
            if not self.code:
                GATE['last'] = last0
                if QUICK and time.time() - GATE.get('quick_t', 0) > QUICK_GAP: GATE['quick_t'] = time.time(); return await self.quick_once()
                await asyncio.sleep(5); return
        else:
            if rs and RL.get('whole') and self.code not in {x['code'] for x in rs}:
                GATE['last'] = last0; unclaim(self.code, self.who); self.code = None; self.pk = None; return
            o = owner(self.code)
            if o is None and claim(self.code, self.who): o = self.who
            if o != self.who:
                GATE['last'] = last0; log(self.name, self.code, 'claim held by', o, '; another room'); self.code = None; self.pk = None; return
        touch(self.code)
        tok = await self.token()
        if not tok: log(self.name, 'no token'); p_ = backoff.fail('krill_party_token'); await asyncio.sleep(p_); return
        if getattr(self, 'rename', False): self.rename = False
        elif not (getattr(self, 'pk', None) and self.pk[0] == self.code and getattr(self, 'jname', None)): self.jname = pick_name(self.name)
        body = {'name': self.jname, 'character': 'krill', 'seen': [], 'guestToken': tok}
        if getattr(self, 'pk', None) and self.pk[0] == self.code: body['playerKey'] = self.pk[1]
        r = await self.s.post(f'https://party.krillion.io/rooms/{self.code}/join', json=body, headers=HDR, timeout=20)
        d = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        join_result(bool(d.get('playerKey')), 'too many' in str(d.get('error', '')).lower())
        if d.get('playerKey'): JOINOK['t'] = time.time(); backoff.ok('krill_party_join')
        if not d.get('playerKey'):
            err = d.get('error') or r.status_code
            if 'no room has that code' in str(err).lower(): mark_full(self.code, 600)
            if 'too many' in str(err).lower(): unclaim(self.code, self.who); self.code = None; self.pk = None; return
            if ('kicked' in str(err).lower() or 'removed you' in str(err).lower()) and 'playerKey' in body:
                self.pk = None; touch(self.code); log(self.name, self.code, 'removed; a fresh seat', 'as', self.jname); return
            if 'expired' in str(err).lower(): touch(self.code); return
            if 'different name' in str(err).lower():
                log(self.name, self.code, 'name refused', 'as', self.jname); self.jname += str(random.randint(0, 9)); self.rename = True; touch(self.code); return
            if 'full' in str(err).lower():
                x_ = next((x for x in RL.get('rooms') or [] if x['code'] == self.code), None)
                if x_: FULLPH[self.code] = x_.get('phase')
                mark_full(self.code, 30); unclaim(self.code, self.who); log(self.name, self.code, 'join refused', err, 'as', self.jname)
                GATE['last'] = last0; self.code = None; p_ = backoff.fail('krill_party_join'); await asyncio.sleep(p_); return
            if 'already in a lobby' in str(err).lower(): self.newguest = True
            log(self.name, self.code, 'join refused', err, 'as', self.jname)
            unclaim(self.code, self.who)
            self.code = None; p_ = backoff.fail('krill_party_join'); await asyncio.sleep(p_); return
        await self.play(d, tok)
    async def play(self, d, tok):
        me, pk = d['playerId'], d['playerKey']; self.pk = (self.code, pk); log(self.name, 'joined', self.code, 'as', self.jname)
        code0 = self.code
        url = f'wss://party.krillion.io/rooms/{self.code}/ws?key={pk}&token={tok}'
        ws = None
        for _try in range(2):
            try:
                ws = await self.s.ws_connect(url, headers=HDR); backoff.ok('krill_party_ws'); break
            except Exception as e:
                err = e; p_ = backoff.fail('krill_party_ws'); await asyncio.sleep(p_)
        if ws is None:
            log(self.name, code0, 'room socket failed; seat left', str(err)[:80]); await leave_seat(self.s, code0, pk)
            unclaim(code0, self.who); self.code = None; self.pk = None; p_ = backoff.fail('krill_party_ws'); await asyncio.sleep(p_); return
        self.seat = {'code': self.code, 'name': self.jname, 'since': int(time.time()), 'pid': me, 'pk': pk}
        st = {'cat': None, 'holder': None, 'alive': set(), 'all': set(), 'used': set(), 'tried': set(), 'tt': 0, 'last': 0, 'phase': None, 'game': None, 'seen': set(), 'act': time.time()}
        self.st, self.me = st, me
        cid = [0]
        async def act(a):
            cid[0] += 1; await ws.send_str(json.dumps({'t': 'act', 'cid': f'{int(time.time() * 1000):x}-{cid[0]}', 'action': a}))
        self.act = act
        async def pinger():
            while True:
                await asyncio.sleep(15); await ws.send_str('{"t":"ping"}'); touch(self.code)
                o = owner(self.code)
                if o is None: claim(self.code, self.who); o = owner(self.code)
                if o is not None and o != self.who: st['dup'] = o
        q = asyncio.Queue()
        async def reader():
            try:
                while True: await q.put(await ws.recv_str())
            except Exception as e: await q.put(None)
        pt = asyncio.create_task(pinger()); rt = asyncio.create_task(reader())
        try:
            while time.time() < END:
                try: msg = await asyncio.wait_for(q.get(), timeout=2)
                except asyncio.TimeoutError: msg = ''
                if msg is None and not st.get('leaving') and not st.get('gone'):
                    for i in range(4):
                        await asyncio.sleep(1.0 if i == 0 else backoff.pause('krill_party_ws_re'))
                        try:
                            tok = await asyncio.wait_for(self.token(), 10) or tok
                            ws = await self.s.ws_connect(f'wss://party.krillion.io/rooms/{self.code}/ws?key={pk}&token={tok}', headers=HDR)
                            rt.cancel(); rt = asyncio.create_task(reader()); st['ver'] = None; msg = ''
                            backoff.ok('krill_party_ws_re')
                            log(self.name, self.code, 'socket closed; reconnected', 'after', i + 1, 'tries'); break
                        except Exception as e:
                            err = e; backoff.fail('krill_party_ws_re')
                if msg is None: log(self.name, self.code, 'socket closed'); break
                if st.get('dup'):
                    log(self.name, self.code, 'room held by', st['dup'], '; leaving'); self.code = None; self.pk = None; self.newguest = True; break
                if msg:
                    if '"pong"' not in msg[:20]: st['rx'] = time.time()
                    try: m = json.loads(msg)
                    except ValueError: m = {}
                    if not isinstance(m, dict): m = {}
                    if m.get('t') not in ('snap', 'patch', 'pong'): log(self.name, 'frame', msg[:200])
                    elif m.get('t') != 'pong': st.setdefault('raw', collections.deque(maxlen=25)).append(time.strftime('%H:%M:%S ') + msg[:500])
                    sub = m.get('submit') if m.get('t') == 'ack' else None
                    if isinstance(sub, dict) and sub.get('accepted') is False and sub.get('why') == 'miss': note_miss(st['cat'], st.get('typed'))
                    self.frame(m, st, me)
                    if st.pop('need_sync', False):
                        st['sync_t'] = time.time(); st['syncs'] = st.get('syncs', 0) + 1; await ws.send_str('{"t":"sync"}')
                        if st['syncs'] <= 3 or st['syncs'] % 20 == 0: log(self.name, self.code, 'patch off its base; sync', st['syncs'])
                    if st.get('gone'): break
                if st['holder'] == me and st['phase'] == 'round' and time.time() - max(st.get('last', 0), st.get('hold_t', 0), st.get('ty_t', 0)) > 8 and time.time() - st.get('stall_t', 0) > 8:
                    st['stall_t'] = time.time(); log(self.name, self.code, 'silent turn: typing', st.get('typing'), 'cat', (st['cat'] or '')[:40], 'choose', repr(self.choose(st, me))[:40], 'alive', me in st['alive'])
                if st['holder'] == me and st['cat'] and not st.get('typing') and time.time() - st['last'] > st.get('pause', 1.0):
                    a = self.choose(st, me)
                    if a:
                        st['tried'].add(a.lower()); st['typing'] = True
                        asyncio.get_running_loop().create_task(self.type_out(a, act, st, me))
                if time.time() - st['act'] > 600:
                    rs = rooms_now(self.s); x = next((x for x in rs if x['code'] == self.code), None)
                    if (x and x.get('phase') != 'over' and x['players'] >= 2) or (not x and not RL.get('whole')): st['act'] = time.time(); continue
                    if not x:
                        log(self.name, self.code, 'quiet and gone; another room')
                        unclaim(self.code, self.who)
                        self.code = None; self.pk = None; break
                    log(self.name, self.code, 'quiet and empty; a new guest')
                    unclaim(self.code, self.who)
                    self.code = None; self.pk = None; self.newguest = True; break
                if time.time() - st.get('seen_t', 0) > 30:
                    st['seen_t'] = time.time(); rs = rooms_now(self.s)
                    if RL['t'] != st.get('seen_rt'):
                        st['seen_rt'] = RL['t']
                        if rs and RL.get('whole') and self.code not in {x['code'] for x in rs}: st['missing'] = st.get('missing', 0) + 1
                        else: st['missing'] = 0
                    if st['missing'] >= 4 and time.time() - st.get('rx', time.time()) > 90:
                        log(self.name, self.code, 'gone from the room list; another room'); unclaim(self.code, self.who)
                        self.code = None; self.pk = None; break
                if not st.get('autojoin') and st['phase']:
                    st['autojoin'] = True; await act({'type': 'auto-join', 'enabled': True})
                if st['phase'] in ('lobby', 'over') and st.get('me_ready') is False and time.time() - st.get('again_t', 0) > 30:
                    st['again_t'] = time.time(); await act({'type': 'again'}); log(self.name, self.code, 'ready for the next game')
                if st['phase'] == 'round': st['over_mark'] = False
                elif st.get('prev_phase') == 'round' and not st.get('over_mark'): st['over_mark'] = True; st['over_t'] = time.time(); st['over_wait'] = random.uniform(2, 3.5)
                hold = time.time() - st.get('over_t', 0) < st.get('over_wait', 0)
                if st['phase'] and not hold:
                    if st.get('conn', set()) - {me}: st.pop('alone_t', None)
                    elif STAY_ALONE and not (st['phase'] in ('lobby', 'over') and time.time() - st.setdefault('alone_t', time.time()) >= ALONE_MAX): pass
                    elif time.time() - st.setdefault('alone_t', time.time()) >= (5 if st['phase'] == 'round' else 0):
                        log(self.name, self.code, 'only player in the room; another room'); mark_full(self.code, 60); unclaim(self.code, self.who)
                        self.code = None; self.pk = None; break
                if st['phase'] and not st.get('greet_done'):
                    st['greet_done'] = True
                    if st['phase'] == 'lobby' and random.random() < GREET_SHARE: asyncio.get_running_loop().create_task(self.chat(act, st, random.choice(GREETS), 2, 6))
                if st['phase'] == 'round' and me in st['alive'] and len(st['alive']) == 2: st['last2'] = st['game']
                if st.get('prev_phase') == 'round' and st['phase'] != 'round':
                    if st.get('last2') is not None and st.get('last2') == st.get('prev_game') and random.random() < GG_SHARE:
                        asyncio.get_running_loop().create_task(self.chat(act, st, random.choice(GGS), 1, 3))
                    st['last2'] = None
                st['prev_phase'], st['prev_game'] = st['phase'], st['game']
                if DRAIN['on'] and not hold and st['phase'] not in ('round', 'countdown'):
                    log(self.name, self.code, 'process stopping; seat left'); unclaim(self.code, self.who); self.code = None; self.pk = None; break
                if st['phase'] == 'lobby':
                    now = time.time(); st.setdefault('lobby_t', now); ids = frozenset(st['all'])
                    if 'join_t' not in st or ids - st.get('seen_ids', frozenset()): st['join_t'] = now
                    st['seen_ids'] = ids | st.get('seen_ids', frozenset())
                    host = st.get('host') == me and not st.get('queue'); nr = len(st.get('ready', ()))
                    quiet = now - st['join_t'] > (5 if len(st.get('conn', ids)) <= 2 else 60)
                    if host and nr >= 3 and len(ids) >= 3 and (now - st['join_t'] > 15 or nr >= (st.get('maxp') or 99)):
                        if now - st.get('start_t', 0) > 15:
                            st['start_t'] = now; await act({'type': 'start'}); log(self.name, self.code, 'woke the puffer with', nr, 'ready')
                    elif LEAVE_LOBBY and not hold and len(st.get('conn', ids)) < BIG and ((quiet and not st.get('queue') and not (host and len(st.get('conn', ids)) >= 3) and now - st.get('start_t', 0) > 20) or now - st['lobby_t'] > 180):
                        log(self.name, self.code, 'no one joined for a minute with', len(ids), 'players', 'as host' if host else ''); mark_full(self.code, 60); unclaim(self.code, self.who)
                        self.code = None; self.pk = None; break
                else:
                    for k_ in ('lobby_t', 'join_t', 'seen_ids'): st.pop(k_, None)
                if st['phase'] == 'lobby' and st.get('host') == me and not st.get('queue') and st.get('maxp') and time.time() - st.get('seats_t', 0) > 30:
                    want = max(len(st['all']), 6) if st['maxp'] < 6 else (max(len(st['all']), 8) if st['maxp'] > 8 else None)
                    if want and want != st['maxp']:
                        st['seats_t'] = time.time(); await act({'type': 'settings', 'settings': {'maxPlayers': want}}); log(self.name, self.code, 'seats', st['maxp'], 'to', want)
                if time.time() - st.get('said', 0) > 30:
                    st['said'] = time.time(); log(self.name, self.code, 'phase', st['phase'], 'game', st['game'], 'ready', len(st.get('ready', ())), 'connected', len(st.get('conn', ())), 'others in', len(st['alive'] - {me}), 'me in', me in st['alive'], 'holder is me', st['holder'] == me, 'category', (st['cat'] or '')[:40])
        finally:
            self.seat = None; self.act = None; pt.cancel(); rt.cancel()
            leaving = (self.code != code0 or getattr(self, 'newguest', False)) and time.time() < END
            if leaving:
                st['leaving'] = True
                try: await act({'type': 'leave'}); await asyncio.sleep(0.5)
                except Exception: pass
            try: await ws.close()
            except Exception: pass
            if leaving:
                ok = await leave_seat(self.s, code0, pk, await self.token()); log(self.name, code0, 'left the seat' if ok is True else 'leave refused: ' + str(ok))
            backoff.ok('krill_party_room')
    def frame(self, m, st, me):
        p = m.get('room') if m.get('t') == 'snap' else (m.get('patch') or {})
        if m.get('t') == 'snap' and isinstance(p, dict): st['ver'] = p.get('version'); st['sync_t'] = 0
        elif m.get('t') == 'patch' and isinstance(p, dict):
            if st.get('ver') is not None and p.get('base') != st['ver'] and not SYNC_DEAD['on']:
                if not st.get('sync_t') or time.time() - st['sync_t'] < 5: st['need_sync'] = not st.get('sync_t'); return
                SYNC_DEAD['on'] = True; log(self.name, self.code, 'sync answered no room in 5 s; patches applied as they come')
            st['ver'] = p.get('v')
        s_ = p.get('set', p) if m.get('t') == 'patch' else p
        if not isinstance(s_, dict): return
        if 'phase' in s_: st['phase'] = s_['phase']
        pm = st.setdefault('pmap', {}); ch = False
        if m.get('t') == 'snap' and isinstance(p.get('players'), list):
            pm.clear(); pm.update({x['id']: x for x in p['players'] if isinstance(x, dict) and x.get('id')}); ch = True
        elif m.get('t') == 'patch':
            for x in p.get('players') or []:
                if isinstance(x, dict) and x.get('id'): pm[x['id']] = x; ch = True
            for i in p.get('drop') or []: pm.pop(i, None); ch = True
        plist = list(pm.values()) if ch else None
        for x in (p.get('players') or []) if isinstance(p.get('players'), list) else []:
            if isinstance(x, dict) and x.get('id') and x.get('typing'): st.setdefault('ptyp', {})[x['id']] = x['typing']
        if plist is not None:
            for x in plist:
                if isinstance(x, dict) and x.get('id') != me: note_name(x.get('name'))
            for x in plist:
                if isinstance(x, dict) and x.get('id'): st.setdefault('names', {})[x['id']] = (self.jname if x['id'] == me else x.get('name') or '?')
            st['alive'] = {x['id'] for x in plist if isinstance(x, dict) and x.get('alive') and not x.get('removed')}
            st['all'] = {x['id'] for x in plist if isinstance(x, dict) and not x.get('removed')}
            st['conn'] = {x['id'] for x in plist if isinstance(x, dict) and x.get('connected') and not x.get('removed')}
            st['ready'] = {x['id'] for x in plist if isinstance(x, dict) and x.get('ready') is not False and x.get('connected') and not x.get('removed')}
            for x in plist:
                if isinstance(x, dict) and x.get('id') == me: st['me_ready'] = x.get('ready')
        if 'hostId' in s_: st['host'] = s_['hostId']
        if 'queue' in s_: st['queue'] = s_['queue']
        if isinstance(s_.get('settings'), dict) and s_['settings'].get('maxPlayers'): st['maxp'] = s_['settings']['maxPlayers']
        if 'gameNumber' in s_ and s_['gameNumber'] != st['game']: st['game'] = s_['gameNumber']; st['alive'] = set(st['all'])
        if 'holderId' in s_:
            if s_['holderId'] == me and st['holder'] != me: st['hold_t'] = time.time(); st['tt'] = 0; st['dud'] = False; st['lose_turn'] = random.random() < (LOSE_DUEL if len(st['alive'] - {me}) == 1 else LOSE_SHARE); st['pre_wrong'] = random.choice((1, 2)) if len(st['alive'] - {me}) != 1 and random.random() < ATTEMPT_WRONG else 0
            st['holder'] = s_['holderId']
        cl = p.get('chatAll') or p.get('chat') or []
        if isinstance(cl, list) and cl:
            seen = st.setdefault('chat_seen', set()); us = ours() | {me}
            for c in cl:
                if not isinstance(c, dict): continue
                kc = json.dumps(c, sort_keys=True)
                if kc in seen: continue
                seen.add(kc); who = c.get('playerId') or c.get('from') or c.get('id')
                if who in us: continue
                CF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': self.code, 'game': st.get('game'), 'phase': st.get('phase'),
                                     'category': st.get('cat'), 'name': st.get('names', {}).get(who) or c.get('name'), 'msg': c,
                                     'at_join': m.get('t') == 'snap', 'system': c.get('playerId') is None}, ensure_ascii=False) + '\n'); CF.flush()
        evs = p.get('events', []) or []
        cseqs = [e['seq'] for e in evs if e.get('kind') == 'category' and isinstance(e.get('seq'), int)]
        if isinstance(s_.get('category'), dict) and s_['category'].get('text') != st['cat']:
            st['prev_cat'], st['prev_from'] = st['cat'], st.get('cat_from')
            st['cat'] = s_['category']['text']; st['used'] = set(); st['tried'] = set(); st['act'] = time.time()
            st['cat_t'] = time.time(); st['cat_wait'] = min(4.4, max(3.0, random.gauss(3.65, 0.3)))
            if m.get('t') == 'snap': st['cat_from'] = max([e['seq'] for e in evs if isinstance(e.get('seq'), int)] or [0])
            elif cseqs: st['cat_from'] = max(cseqs)
            elif (st.get('pending_cs') or -1) > (st['prev_from'] if st['prev_from'] is not None else -1): st['cat_from'] = st['pending_cs']
            else: st['cat_from'] = None
            st['pending_cs'] = None
        else:
            for S in cseqs:
                pf = st.get('prev_from')
                if st.get('cat_from') is None and st['cat'] and (pf is None or S > pf): st['cat_from'] = S
                elif S > (st.get('cat_from') if st.get('cat_from') is not None else -1): st['pending_cs'] = S
        def cat_of(q):
            if not isinstance(q, int): return None
            cf, pc, pf = st.get('cat_from'), st.get('pending_cs'), st.get('prev_from')
            if cf is not None and q > cf and not (pc is not None and pc > cf and q > pc): return st['cat']
            if pf is not None and q > pf and (cf is None or q < cf): return st.get('prev_cat')
            return None
        ecat = st['cat']
        for e in evs:
            k = e.get('kind')
            if k in ('pass', 'reject', 'out', 'join', 'leave', 'kick', 'category') and e.get('seq') not in st.setdefault('fseen', set()):
                st['fseen'].add(e.get('seq')); who = e.get('from') if k == 'pass' else e.get('playerId')
                if k == 'join' and e.get('name'): st.setdefault('names', {})[who] = e.get('name')
                txt = (s_.get('category') or {}).get('text', '') if k == 'category' and isinstance(s_.get('category'), dict) else (e.get('answer') or e.get('text') or '')
                st.setdefault('feed', []).append([time.strftime('%H:%M:%S'), st.get('names', {}).get(who, '') if who else '', k, txt[:80]]); st['feed'] = st['feed'][-15:]
            if k == 'join': st['all'].add(e.get('playerId')); st['alive'].add(e.get('playerId'))
            if k in ('out', 'leave'): st['alive'].discard(e.get('playerId'))
            if k == 'leave': st['all'].discard(e.get('playerId'))
            if k in ('leave', 'kick') and e.get('playerId') == me and not st.get('gone') and not st.get('leaving'):
                if st.get('last', 0) > 0 or st.get('phase') == 'round':
                    for r_ in st.get('raw', ()): log(self.name, self.code, 'frame before removal', r_)
                st['gone'] = True; log(self.name, self.code, 'removed from the room', json.dumps(e)[:300], 'holder was me', st.get('holder') == me, 'last answer', round(time.time() - st.get('last', 0)), 's ago')
            if k in ('pass', 'reject') and m.get('t') != 'snap' and e.get('seq') not in st['seen'] and cat_of(e.get('seq')):
                ecat = cat_of(e.get('seq')); st['seen'].add(e.get('seq')); st['act'] = time.time()
                a = e.get('answer') or e.get('text') or ''; who = e.get('from') if k == 'pass' else e.get('playerId'); (st['used'].add(a.lower()) if ecat == st['cat'] else None)
                typed_ = st.setdefault('ptyp', {}).pop(who, None)
                if k == 'pass' and who != me and who not in ours() and typed_ and a:
                    tp, ap = plain(typed_), plain(a)
                    if tp and len(tp) < len(ap) and norm(tp) != norm(ap) and not ap.startswith(tp):
                        AF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': self.code, 'player': who, 'category': ecat, 'answer': a, 'typed': tp}, ensure_ascii=False) + '\n'); AF.flush()
                if k == 'pass':
                    self.out.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': self.code, 'category': ecat, 'answer': a,
                                               'tier': e.get('tier'), 'why': e.get('why'), 'ours': who == me,
                                               'sent': st.get('typed') if who == me else None, 'client': 'light', 'filed': 'seq'}, ensure_ascii=False) + '\n'); self.out.flush()
                elif who == me:
                    TF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'category': ecat, 'sent': st.get('typed') or a, 'ours': True}, ensure_ascii=False) + '\n'); TF.flush()
    async def chat(self, act, st, text, lo, hi):
        if not CHAT_ON: return
        try:
            await asyncio.sleep(random.uniform(lo, hi))
            if self.st is st and not st.get('gone') and not st.get('leaving'): await act({'type': 'chat', 'text': text}); log(self.name, self.code, 'chat', text)
        except Exception: pass
    async def type_out(self, a, act, st, me):
        a = plain(a)
        ab = abbrevs().get(norm(a))
        if ab and random.random() < ABBR_SHARE: a = random.choices(list(ab), weights=list(ab.values()))[0]
        boxes = [a[:i + 1] for i in range(len(a))]
        if len(a) >= 4 and random.random() < TYPO_SHARE:
            p_ = random.randint(1, len(a) - 2); w = random.choice(NEAR.get(a[p_], 'asdfjkl')); extra = random.choice([0, 0, 1])
            slip = [a[:p_] + w] + [a[:p_] + w + a[p_:p_ + 1]] * extra
            back = [slip[-1][:-k] for k in range(1, len(slip) + 1)]
            boxes = boxes[:p_] + slip + back + boxes[p_:]
        try:
            await asyncio.sleep(max(random.uniform(0.35, 0.9), st.get('cat_t', 0) + st.get('cat_wait', 0) - time.time()))
            gaps, sent_t, prev = [], 0.0, ''
            base = math.log(min(0.165, 2.8 / max(1, len(a))))
            for box in boxes:
                if st['holder'] != me or self.st is not st: return
                g = random.lognormvariate(base, 0.35) + random.uniform(0, 0.012)
                if len(box) < len(prev):
                    g = random.uniform(0.07, 0.14) if st.get('_bs') else random.uniform(0.25, 0.6); st['_bs'] = True
                gaps.append(g * 1000); await asyncio.sleep(g); prev = box
                if time.time() - sent_t >= 0.22: sent_t = st['ty_t'] = time.time(); await act({'type': 'typing', 'text': box[:40]})
            st.pop('_bs', None)
            await act({'type': 'typing', 'text': a[:40]})
            if st['holder'] != me: return
            gs = gaps[1:]; m = sum(gs) / len(gs) if gs else None
            cv = (round((sum((x - m) ** 2 for x in gs) / (len(gs) - 1)) ** 0.5 / m, 2) if len(gs) >= 2 else None)
            st['typed'] = a; st['last'] = time.time(); st['pause'] = random.uniform(0.4, 1.1)
            await act({'type': 'submit', 'text': a, 'input': {'keys': len(boxes), 'pastes': 0, 'other': 0, 'synthetic': 0, 'gaps': len(gs), 'mean': round(m) if m else None, 'cv': cv}})
        finally:
            st['typing'] = False; st.pop('_bs', None)
    def choose(self, st, me):
        q = st['cat']
        k, sc = M.best(q, 0.75)
        gone = {norm(x) for x in st['used'] | st['tried'] | misses(q)}
        fresh = lambda xs: [x for x in xs if norm(x) and norm(x) not in gone]
        here = {norm(x) for x in st['used'] | st['tried']}
        wrong = [x for x in seen_wrong(q, k if sc >= 0.9 else None) if norm(x[0]) and norm(x[0]) not in here]
        if st.get('lose_turn') and wrong:
            if time.time() - st['last'] < 2.5: return None
            return random.choices([x[0] for x in wrong], weights=[x[1] for x in wrong])[0]
        if wrong and st.get('pre_wrong', 0) > 0 and len(st['alive'] - {me}) != 1:
            if time.time() - st['last'] < 2.5: return None
            st['pre_wrong'] -= 1
            return random.choices([x[0] for x in wrong], weights=[x[1] for x in wrong])[0]
        if k and sc >= 0.9:
            ans = L[k][1]; tiers = L[k][2] if len(L[k]) > 2 else [0] * len(ans)
            groups = {g: [a for a, t in zip(ans, tiers) if t in TG[g] and norm(a) and norm(a) not in gone] for g in TG}
            live = [g for g in TG if groups[g]]
            if live:
                g = random.choices(live, weights=[TW[x] for x in live])[0]; return random.choice(groups[g])
        llm = []
        try: llm = json.load(open(LLMF)).get(key(q), [])
        except Exception: pass
        for a in fresh(llm): return a
        if time.time() - st['last'] < 2.5: return None
        if st.get('sim_q') != q: st['sim_q'], st['sim'] = q, similar_answers(q)
        for a in fresh(st['sim']): return a
        if wrong: return random.choices([x[0] for x in wrong], weights=[x[1] for x in wrong])[0]
        return None

FOLD = str.maketrans({'ß': 'ss', 'æ': 'ae', 'œ': 'oe', 'ø': 'o', 'đ': 'd', 'ð': 'd', 'þ': 'th', 'ł': 'l', 'ı': 'i', '’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-'})
def plain(a):
    import unicodedata
    a = unicodedata.normalize('NFKD', a.lower().translate(FOLD))
    a = ''.join(c for c in a if not unicodedata.combining(c)).replace(' & ', ' and ').replace('&', '').replace('+', ' plus ')
    a = re.sub(r"['.]", '', a); a = re.sub(r'[^a-z0-9 ]+', ' ', a)
    return re.sub(r' +', ' ', a).strip()
CHAT_ON = False
GREET_SHARE, GREETS = 0.154, ['hi', 'hi guys', 'sup', 'hey', 'hello', 'hii', 'Hii', 'Hello']
GG_SHARE, GGS = 0.389, ['ggs', 'gg', 'good game']
ABBR_SHARE, ABBR_MIN = 0.5, 3
TYPO_SHARE = 0.08
NEAR = {c: n for row in ('qwertyuiop', 'asdfghjkl', 'zxcvbnm') for i, c in enumerate(row) for n in [row[max(0, i - 1):i] + row[i + 1:i + 2]]}
ABR = {'t': 0.0, 'd': {}}
def abbrevs():
    if time.time() - ABR['t'] > 1800:
        ABR['t'] = time.time(); c = {}
        for f in glob.glob(H + '10_io/party_abbrev_*.jsonl'):
            try:
                for line in open(f, errors='replace'):
                    try: d = json.loads(line)
                    except ValueError: continue
                    c.setdefault(norm(d['answer']), {}).setdefault(d['typed'], set()).add((d['room'], d['player']))
            except OSError: pass
        ABR['d'] = {k: {t: len(v) for t, v in m.items() if len(v) >= ABBR_MIN} for k, m in c.items()}
        ABR['d'] = {k: m for k, m in ABR['d'].items() if m}
    return ABR['d']
BIG = 6
ATTEMPT_WRONG = 0.23
MIN_PLAYERS, LEAVE_LOBBY = 1, False
QUICK, QUICK_SIZES, QUICK_GAP = True, ['party', 'crowd'], 30
ALONE_MAX = 10
STAY_ALONE = True
MIN_SEATS = 2
LOSE_DUEL = 1 / 3
LOSE_SHARE = 0.08
TG = {'common': (0, 2), 'uncommon': (3, 1), 'rare': (4, 5)}
TW = {'common': 0.75, 'uncommon': 0.20, 'rare': 0.05}

def seen_wrong(q, k=None):
    d = {}
    for kk in {key(q), k} - {None}:
        for a, n in OM.get(kk, []): d[a.lower()] = max(d.get(a.lower(), 0), n)
    return list(d.items())
def similar_answers(q, n=6):
    from k_match import words, tag
    qw = words(q); T = getattr(M, 'T', None); t = tag(q)
    cands = set().union(*[M.idx.get(x, set()) for x in qw]) if qw else set()
    if T is not None: cands = {kk for kk in cands if T.get(kk) == t}
    ranked = sorted(cands, key=lambda kk: -len(qw & M.W[kk]) / max(1, len(qw | M.W[kk])))[:n]
    out = []
    for kk in ranked:
        if kk in L: out += list(reversed(L[kk][1]))[:20]
    return out

BOTS = []
DRAIN = {'on': False}
KEEP = []
SYNC_DEAD = {'on': False}
STATUS = H + '10_io/status/'; os.makedirs(STATUS, exist_ok=True); os.chmod(STATUS, 0o700)
async def leave_seat(s, code, pk, tok=None):
    try:
        r = await s.post(f'https://party.krillion.io/rooms/{code}/act', json={'playerKey': pk, 'action': {'type': 'leave'}, 'guestToken': tok}, headers=HDR, timeout=10)
        d = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        if r.status_code in (200, 404, 410) and d.get('ok') is not False: return True
        if 'not in this room' in str(d.get('error', '')).lower(): return True
        return f'{r.status_code} {str(d.get("error") or d)[:120]}'
    except Exception as e: return 'error ' + str(e)[:100]
OURS = {'t': 0.0, 'ids': set()}
MISSF = H + '10_io/party_misses.tsv'; MISS = {'pos': 0, 't': 0.0, 'd': {}}
def misses(q):
    if time.time() - MISS['t'] > 60:
        try:
            with open(MISSF, errors='replace') as f:
                f.seek(MISS['pos'])
                for line in f:
                    k_, _, a_ = line.rstrip('\n').partition('\t')
                    if a_: MISS['d'].setdefault(k_, set()).add(a_.lower())
                MISS['pos'] = f.tell()
        except OSError: pass
        MISS['t'] = time.time()
    return MISS['d'].get(key(q), set())
def note_miss(q, a):
    if not q or not a or a.startswith('zq'): return
    k_ = key(q); MISS['d'].setdefault(k_, set()).add(a.lower())
    try:
        with open(MISSF, 'a') as f: f.write(f'{k_}\t{a}\n')
    except OSError: pass
def norm(a): return re.sub(r'[^a-z0-9]', '', re.sub(r'^the\s+', '', (a or '').lower().strip()))
def ours():
    if time.time() - OURS['t'] > 15:
        ids = set()
        for f in glob.glob(STATUS + '*.json'):
            try:
                d = json.load(open(f))
                if time.time() - d['t'] < 120: ids |= {b['pid'] for b in d['bots'] if b.get('pid')}
            except (OSError, ValueError, KeyError): pass
        OURS['t'], OURS['ids'] = time.time(), ids
    return OURS['ids']
async def leave_ended():
    run = set(subprocess.run(['squeue', '-u', os.environ.get('USER', 'baspring'), '-h', '-o', '%i'], capture_output=True, text=True).stdout.split())
    seats = []
    for f in glob.glob(STATUS + '*.json'):
        j = os.path.basename(f)[:-5]
        if j == JOB or running(j, run) or not run: continue
        try: os.rename(f, f + '.left'); d = json.load(open(f + '.left'))
        except (OSError, ValueError): continue
        seats += [(b['code'], b['pk']) for b in d.get('bots', []) if b.get('pk')]
        for b in d.get('bots', []):
            if b.get('code'):
                try: open(RJ + b['code'], 'w').close()
                except OSError: pass
    if seats:
        async with AsyncSession(impersonate='chrome', http_version=CurlHttpVersion.V1_1, proxy=PROXY or None, curl_options=V6OPT) as s:
            await asyncio.gather(*[leave_seat(s, c, k) for c, k in seats])
    return len(seats)
SRC = [os.path.abspath(__file__), H + '10_io/io_common.py']
HOD = H + '10_io/handoff/'; HANDOFF = {}
NETERR = collections.deque(maxlen=400); JOINOK = {'t': time.time()}
LAG = {'beat': time.time()}
def stall_dump():
    import sys as _s, traceback as _tb, threading as _th
    main = _th.main_thread().ident; dumped = 0.0
    while True:
        time.sleep(2)
        if time.time() - LAG['beat'] > 8 and LAG['beat'] > dumped:
            dumped = LAG['beat']; fr = _s._current_frames().get(main)
            if fr: log('stall stack', ' <- '.join(f"{os.path.basename(f.filename)}:{f.lineno} {f.name}" for f in reversed(_tb.extract_stack(fr)[-6:])))
async def lag_watch():
    while True:
        t = time.time(); LAG['beat'] = t; await asyncio.sleep(1); LAG['beat'] = time.time(); d = time.time() - t - 1
        if d > 3: log('event loop stalled', round(d, 1), 's')
async def net_watch():
    while True:
        await asyncio.sleep(10)
        recent = [t for t in NETERR if time.time() - t < 180]
        if len(recent) >= 15 and time.time() - JOINOK['t'] > 180 and not DRAIN['on']:
            log('proxy failing:', len(recent), 'errors in 3 minutes and no join; the process ends for a fresh proxy')
            await leave_all(); os._exit(3)
async def code_watch():
    t0 = {f: os.path.getmtime(f) for f in SRC}
    while True:
        await asyncio.sleep(10)
        if os.environ.get('KIO_DEBUG'): log('code watch', [(f, os.path.getmtime(f) - t0[f]) for f in SRC])
        try: new = [f for f in SRC if os.path.getmtime(f) > t0[f] and time.time() - os.path.getmtime(f) > 60]
        except OSError: continue
        if not new: continue
        try:
            for f in SRC: compile(open(f).read(), f, 'exec')
        except SyntaxError as e:
            log('new code does not compile; kept the running code', str(e)[:100]); t0 = {f: os.path.getmtime(f) for f in SRC}; continue
        t1 = time.time(); ho = []
        for b in BOTS:
            if not getattr(b, 'g', None): continue
            st_ = getattr(b, 'seat', None) or {}
            ho.append({'n': b.n, 'g': b.g, 't_guest': b.t_guest, 'gf': b.gf, 'code': st_.get('code'), 'pk': st_.get('pk'), 'pid': st_.get('pid'), 'jname': st_.get('name')})
        os.makedirs(HOD, exist_ok=True)
        with open(HOD + JOB + '.json', 'w') as f_: json.dump({'t': time.time(), 'bots': ho}, f_)
        log('new code in', ', '.join(os.path.basename(f) for f in new), '; handing', sum(1 for h in ho if h['code']), 'seats and', len(ho), 'guests to the new code')
        for b in BOTS:
            try: b.out.flush()
            except Exception: pass
        log('restarting in place after', round(time.time() - t1), 's')
        os.environ['KIO_END'] = str(END); os.environ['KIO_WARM'] = '1'
        os.execv(sys.executable, [sys.executable, '-u', H + '10_io/kio_light.py'] + sys.argv[1:])
async def leave_all():
    async def one(b):
        st = getattr(b, 'seat', None); pk = getattr(b, 'pk', None)
        c, k = (st['code'], st['pk']) if st else ((pk[0], pk[1]) if pk and pk[0] else (None, None))
        if not c: return 0
        a = getattr(b, 'act', None)
        if a:
            try: await asyncio.wait_for(a({'type': 'leave'}), 3); await asyncio.sleep(0.5)
            except Exception: pass
        try: tok = await asyncio.wait_for(b.token(), 8)
        except Exception: tok = None
        try: r = await asyncio.wait_for(leave_seat(b.s, c, k, tok), 10)
        except Exception as e: r = str(e)[:80]
        if r is not True: log(b.name, c, 'leave at the end refused:', r)
        return 1
    n = sum(await asyncio.gather(*[one(b) for b in BOTS if getattr(b, 's', None)]))
    log('left', n, 'seats at the end')
def view(b):
    st, me = b.st, b.me; nm = st.get('names', {})
    return {'phase': st.get('phase'), 'game': st.get('game'), 'category': st.get('cat'), 'holder': nm.get(st.get('holder'), ''),
            'players': [[nm.get(i, '?'), i in st['alive'], i == me] for i in sorted(st['all'], key=lambda i: nm.get(i, ''))], 'feed': st.get('feed', [])}
async def status():
    while True:
        rows = []
        for b in BOTS:
            if getattr(b, 'seat', None):
                try: rows.append(dict(bot=b.name, view=view(b), **b.seat))
                except Exception: rows.append(dict(bot=b.name, **b.seat))
        try:
            with open(STATUS + JOB + '.t', 'w') as f: json.dump({'job': JOB, 'egress': os.environ.get('EGRESS', '').split(':')[0], 't': int(time.time()), 'bots': rows}, f)
            os.replace(STATUS + JOB + '.t', STATUS + JOB + '.json')
        except OSError: pass
        try: await asyncio.to_thread(addr_share)
        except Exception as e: log('address share error', str(e)[:120])
        await asyncio.sleep(10)
def take_back_own():
    n = r = 0
    try:
        d = json.load(open(HOD + JOB + '.json')); os.remove(HOD + JOB + '.json')
        if time.time() - d['t'] < 300: HANDOFF.update({h['n']: h for h in d['bots']})
    except (OSError, ValueError, KeyError): pass
    kept = {h['gf'] for h in HANDOFF.values()}; seats = {h['code'] for h in HANDOFF.values() if h.get('code')}
    for f in glob.glob(SPOOL + '/guest_*.json.taken.' + JOB):
        if f in kept: continue
        try:
            if time.time() - os.path.getmtime(f) > 11 * 3600: os.remove(f)
            else: os.rename(f, f.split('.taken.')[0]); n += 1
        except OSError: pass
    try:
        for b in json.load(open(STATUS + JOB + '.json')).get('bots', []):
            if b.get('code') and b['code'] not in seats:
                try: open(RJ + b['code'], 'w').close(); r += 1
                except OSError: pass
    except (OSError, ValueError): pass
    return n, r
async def main():
    log('guests and rooms of this group\'s previous process taken back', take_back_own())
    log('seats of ended jobs released', await leave_ended())
    log('guests reclaimed from ended jobs', reclaim())
    KEEP.append(asyncio.create_task(status()))
    import signal
    def on_term():
        if DRAIN.get('term'): return
        DRAIN['term'] = True
        async def bye():
            DRAIN['on'] = True; t0 = time.time()
            while time.time() - t0 < 70 and any(getattr(b, 'seat', None) for b in BOTS): await asyncio.sleep(1)
            await leave_all(); os._exit(0)
        asyncio.get_running_loop().create_task(bye())
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, on_term)
    KEEP.append(asyncio.create_task(code_watch())); KEEP.append(asyncio.create_task(net_watch())); KEEP.append(asyncio.create_task(lag_watch())); __import__('threading').Thread(target=stall_dump, daemon=True).start()
    bots, n = [], (float(K) if os.environ.get('KIO_WARM') else 0.0)
    while time.time() < END:
        n = n + (1 - PHI) * (K - n); want = min(K, round(n))
        while len(bots) < want:
            b = Bot(FIRST + len(bots)); BOTS.append(b); bots.append(asyncio.create_task(b.run()))
        log('bots', len(bots), 'of', K)
        await asyncio.sleep(60)
    await leave_all()
asyncio.run(main())
