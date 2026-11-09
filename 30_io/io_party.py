# Plays unrated Quick Play games of krillion.io's Puffer Party (Chrome on Xvfb, profile io/profile_party<N>): when it holds the puffer
# it types up to 3 test answers a turn, then the lowest-tier answer known, and nothing once one other player is left; it records every accepted answer (event
# pass, with its tier) of every player to 30_io/party_answers_<N>.jsonl (refused answers are not kept). Rejoins Quick Play when removed.
import json, os, time, sys, threading, re, difflib
from playwright.sync_api import sync_playwright
from io_common import H, CLICK, launch, tick, key, answer_lists
N = sys.argv[1] if len(sys.argv) > 1 else '1'
# each bot's name is one of the most frequent English nouns (io/bot_names.json): bots 1 to 4 the first four, room bots 101 on the next
_NOUNS = json.load(open('/home/baspring/projects/independent/krillion/30_io/bot_names.json'))['nouns']; _i = int(N) - 1 if int(N) < 100 else (4 + int(N) - 101 if int(N) < 200 else 100 + int(N) - 201)  # Quick Play bots 201 on take nouns 101 on
NAME = os.environ.get('PNAME') or _NOUNS[_i % len(_NOUNS)]
HOURS = float(os.environ.get('HOURS', '11.5')); END = time.time() + HOURS * 3600; STALE = 180
OUT = open(H + f'30_io/party_answers_{N}.jsonl', 'a')  # one file a bot: appends from several jobs to one NFS file interleave
L, M = answer_lists(); print('answer lists', len(L), flush=True)
S = {'me': None, 'holder': None, 'cat': None, 'used': set(), 'tried': set(), 'phase': None, 'room': None, 'removed': False, 'last': 0, 'act': time.time()}
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
SEEN = set()
class _Q:
    R = re.compile(r'“(.+?)”|"(.+?)"|‘([^’]+?)’')
    def findall(self, t): return [next(g for g in m if g) for m in self.R.findall(t)]
    def search(self, t):
        f = self.findall(t)
        return type('M', (), {'group': lambda self_, i: f[0]})() if f else None
QUOTE = _Q()
WORDS = [w.strip() for w in open('/usr/share/dict/words') if w.strip().isalpha() and w.strip().islower()]
def lexicon(q):
    # letter prompts (containing, starting, or ending with a quoted string) answered from the system word list, 7 to 12 letters first
    m = QUOTE.search(q)
    if not m: return []
    x = m.group(1).lower(); ql = q.lower()
    if 'start' in ql or 'begin' in ql: f = lambda w: w.startswith(x)
    elif 'end' in ql: f = lambda w: w.endswith(x)
    elif 'contain' in ql or 'with' in ql: f = lambda w: x in w
    else: return []
    ws = [w for w in WORDS if f(w) and w != x]
    return sorted(ws, key=lambda w: (not 7 <= len(w) <= 12, -len(w)))[:200]
# a category with no bank prompt gets answers from a free model (Groq's gpt-oss-120b through llm_api.py), asked once a category and
# cached in io/llm_answers.json; the call starts the moment the category shows, before the bot's turn
import subprocess
LLMF = H + '30_io/llm_answers.json'
LLMC = json.load(open(LLMF)) if os.path.exists(LLMF) else {}
PEND = set()
def prefetch(q):
    k = key(q)
    if k in LLMC or k in PEND: return
    PEND.add(k)
    def run():
        ask = (f'Krillion is a trivia game where rarer valid answers score more. Category: "{q}". List 40 different answers which are '
               'correct and checkable, the rarest and most obscure first, then more familiar ones. One answer a line, no numbering, no notes.')
        try:
            r = subprocess.run(['python3', '/home/baspring/.claude/skills/efficiency/llm_api.py', 'groq', ask, '--max-tokens', '2000'],
                               capture_output=True, text=True, timeout=40)
            ans = [re.sub(r'^[\s\-*\d.)]+', '', x).strip() for x in r.stdout.split('\n')]
            ans = [a for a in ans if 0 < len(a) < 60 and not a.startswith('route ')][:60]
            if ans:
                LLMC[k] = ans; t = LLMF + f'.{N}.t'; json.dump(LLMC, open(t, 'w'), ensure_ascii=False); os.replace(t, LLMF)
                log('model answers', len(ans), 'for', repr(q))
        except Exception as e: log('model failed', str(e)[:80])
        PEND.discard(k)
    threading.Thread(target=run, daemon=True).start()
def on_frame(payload):
    try: m = json.loads(payload)
    except Exception: return
    if not isinstance(m, dict): return  # a frame holding a bare number (a heartbeat) ended a run on 2026-11-06
    p = m.get('room') if m.get('t') == 'snap' else m.get('patch') or {}
    st = p.get('set', p) if m.get('t') == 'patch' else p
    if 'phase' in st: S['phase'] = st['phase']
    # the players still in: alive and not removed, by the room's player list, then each out or leave event
    if isinstance(st.get('players'), list):
        S['alive'] = {x['id'] for x in st['players'] if isinstance(x, dict) and x.get('alive') and not x.get('removed')}
        S['all'] = {x['id'] for x in st['players'] if isinstance(x, dict) and not x.get('removed')}
    if 'gameNumber' in st and st['gameNumber'] != S.get('game'): S['game'] = st['gameNumber']; S['alive'] = set(S.get('all', set()))  # a new game: everyone is in
    if 'holderId' in st:
        if st['holderId'] == S['me'] and S['holder'] != S['me']: S['turn_tests'] = 0  # a new turn of ours
        S['holder'] = st['holderId']
    evs = p.get('events', []) or []; ecat = S['cat']  # events before a 'category' event belong to the category before it
    if st.get('category') and st['category'].get('text') != S['cat']:
        if not any(e.get('kind') == 'category' for e in evs): ecat = st['category']['text']
        S['cat'] = st['category']['text']; S['used'] = set(); S['tried'] = set(); S['act'] = time.time(); log('category', S['cat'])
        if not (QUOTE.findall(S['cat']) and lexicon(S['cat'])) and M.best(S['cat'], 0.75)[0] is None: prefetch(S['cat'])
    for e in evs:
        k = e.get('kind')
        if k == 'category': ecat = S['cat']
        if k in ('pass', 'reject'):
            if (S['room'], e.get('seq')) in SEEN or not ecat or m.get('t') == 'snap': continue
            SEEN.add((S['room'], e.get('seq'))); S['act'] = time.time()
            a = e.get('answer') or e.get('text'); who = e.get('from') if k == 'pass' else e.get('playerId')
            if ecat == S['cat']: S['used'].add(a.lower())
            if k == 'pass':
                OUT.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': S['room'], 'category': ecat, 'answer': a,
                                      'tier': e.get('tier'), 'why': e.get('why'), 'ours': who == S['me'],
                                      'sent': S.get('typed') if who == S['me'] else None}) + '\n'); OUT.flush()
            elif who == S['me']:  # our own refused answer, kept only to skip tests already tried
                TF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'category': ecat, 'sent': S.get('typed') or a, 'ours': True}) + '\n'); TF.flush()
            if who == S['me']: log('ours', k, a, e.get('tier') or e.get('why'))
        if k in ('out', 'leave') and e.get('playerId') == S['me']: S['removed'] = k == 'leave'
        if k in ('out', 'leave'): S.setdefault('alive', set()).discard(e.get('playerId'))
        if k == 'leave': S.setdefault('all', set()).discard(e.get('playerId'))
        if k == 'join': S.setdefault('all', set()).add(e.get('playerId')); S.setdefault('alive', set()).add(e.get('playerId'))
def on_resp(r):
    if 'cloudflare' in r.url and 'turnstile' in r.url and 'api.js' in r.url: log('turnstile script', r.status)
    if 'party/token' in r.url: log('token', r.status)
    if 'krillion.io' in r.url and r.request.method == 'POST' and ('play' in r.url or 'join' in r.url or 'match' in r.url or 'queue' in r.url):  # Quick Play, Rated, or a room code
        try:
            d = r.json()
            if d.get('playerId'): S['me'] = d['playerId']; S['room'] = d.get('code'); S['removed'] = False; log('joined', S['room'], S['me'])
            elif d.get('error'): log('join refused', d.get('error')); S['removed'] = True
        except Exception: pass
# the test answers (the playdaily.org bots' five assfish answers, then the world's 50 most common first names): each turn tries up to
# TURN_TESTS of those not yet typed on the category (in any earlier round, from every bot's file), then the real answers
TESTS = ["Kirk's Hairy Assfish", "Kirk's assfish", 'assfish', "Kirk's Dik-Dik", 'Ys'] + json.load(open(H + '10_quizlet/names_test.json'))['names']
TURN_TESTS = 3
TESTED = {}
TF = open(H + f'30_io/party_tested_{N}.jsonl', 'a')
for _f in __import__('glob').glob(H + '30_io/party_answers_*.jsonl') + __import__('glob').glob(H + '30_io/party_tested_*.jsonl'):
    for _l in open(_f, errors='replace'):
        try: _v = json.loads(_l)
        except ValueError: continue
        if _v.get('ours') and _v.get('category'): TESTED.setdefault(key(_v['category']), set()).add(((_v.get('sent') or _v.get('answer') or '')).lower())
def choose():
    q = S['cat']; qs = [x.lower() for x in QUOTE.findall(q)]
    if qs:
        # a prompt naming quoted letters matches only a prompt naming the same letters
        ks = [kk for kk in L if [x.lower() for x in QUOTE.findall(L[kk][0])] == qs]
        sc_ = {kk: difflib.SequenceMatcher(None, key(q), kk).ratio() for kk in ks}
        k = max(ks, key=sc_.get, default=None); sc = sc_.get(k, 0)
        if sc < 0.75: k = None
        cands = (L[k][1] if k else []) + lexicon(q)
    else:
        k, sc = M.best(q, 0.75)
        if not k: k, sc = M.best(q, 0.6)
        cands = L[k][1] if k else []
    # a weak match (under 0.75) is often another prompt (Frozen read as Friends at 0.66): the model's answers go first
    # the real answers go lowest tier first (the lists run rarest first, and so do the model's answers)
    cands = (LLMC.get(key(q), []) + cands) if sc < 0.75 else (cands + LLMC.get(key(q), []))
    cands = list(reversed(cands))
    # against the last other player the bot types nothing and lets the puffer pop
    if len(S.get('alive', set()) - {S['me']}) <= 1: return [], (L[k][0] if k else None), sc
    done = TESTED.setdefault(key(q), set())
    tests = [a for a in TESTS if a.lower() not in done] if S.get('turn_tests', 0) < TURN_TESTS else []
    return [a for a in tests + cands if a.lower() not in S['used'] and a.lower() not in S['tried']], (L[k][0] if k else None), sc
# room mode (ROOMS=1): joins public rooms from the party page's list instead of Quick Play
ROOMS = os.environ.get('ROOMS') == '1'; CL = H + '30_io/claims/'; os.makedirs(CL, exist_ok=True); MYCLAIM = [None]
def claim(code):
    f = CL + code
    try:
        if os.path.exists(f) and time.time() - os.path.getmtime(f) > 1200: os.remove(f)
        fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, NAME.encode()); os.close(fd)
    except OSError: return False
    if MYCLAIM[0] and MYCLAIM[0] != f:
        try: os.remove(MYCLAIM[0])
        except OSError: pass
    MYCLAIM[0] = f; return True
# each listed room: its code (4 capital letters), players and seats (5/6), whether it plays now, and whether it is open (JOIN, not FULL)
ROOMLIST = r'''() => { const t = document.body.innerText.split('\n').map(x => x.trim()).filter(x => x); const out = [];
  for (let i = 0; i + 3 < t.length; i++) { if (!/^[A-Z]{4}$/.test(t[i])) continue; const m = /^(\d+)\/(\d+) · (PLAYING|IN THE LOBBY)$/.exec(t[i + 2]); if (!m) continue;
    out.push({code: t[i], n: +m[1], cap: +m[2], playing: m[3] === 'PLAYING', open: /^JOIN/.test(t[i + 3]) && +m[1] < +m[2]}); } return out; }'''
# every public room, from the room list's API (party.krillion.io/rooms, 50 a page with a cursor; 600 rooms on 2026-11-07, the page shows 50)
ROOMAPI = '''async () => { const out = []; let cur = null;
  try { for (let i = 0; i < 30; i++) { const r = await fetch('https://party.krillion.io/rooms' + (cur ? '?cursor=' + encodeURIComponent(cur) : ''), {cache: 'no-store'});
      if (!r.ok) break; const d = await r.json();
      for (const x of d.rooms || []) out.push({code: x.code, n: x.players, cap: x.maxPlayers, playing: x.phase !== 'lobby', open: x.players < x.maxPlayers && x.phase !== 'over'});
      cur = d.nextCursor; if (!cur) break; } } catch (e) {}
  return out; }'''
# clicks the JOIN button of the room card naming the code
JOINROOM = r'''code => { const c = [...document.querySelectorAll('div, li, a, button')].filter(e => e.getClientRects().length && (e.innerText || '').trim().startsWith(code + '\n') && /JOIN/.test(e.innerText)).sort((a, b) => a.innerText.length - b.innerText.length)[0];
  if (!c) return null; const b = [...c.querySelectorAll('button, a')].find(b => /JOIN/.test(b.innerText)) || c; b.click(); return (b.innerText || '').trim().slice(0, 20); }'''
INP = '''() => { const i = [...document.querySelectorAll('input, textarea')].find(i => i.getClientRects().length && !i.disabled && !/say something/i.test(i.placeholder || ''));
  return i ? i.placeholder || 'input' : null; }'''
with sync_playwright() as pw:
    ctx, p = launch(pw, os.environ.get('PROFILE', 'profile_party' + N))
    p.on('response', on_resp)
    if os.environ.get('PROBE'):  # logs every party request and WebSocket message sent, with bodies, to io/probe_<N>.jsonl
        PR = open(H + f'30_io/probe_{N}.jsonl', 'a')
        def _pr(kind, url, body): PR.write(json.dumps({'t': time.strftime('%H:%M:%S'), 'kind': kind, 'url': url[:200], 'body': (body or '')[:3000]}) + '\n'); PR.flush()
        p.on('request', lambda r: 'krillion.io' in r.url and ('/api/' in r.url or 'party.' in r.url) and _pr('req ' + r.method, r.url, r.post_data))
        def _rs(r):
            if 'krillion.io' in r.url and ('/api/party' in r.url or 'party.' in r.url):
                try: _pr('resp %d' % r.status, r.url, r.text())
                except Exception: pass
        p.on('response', _rs)
        p.on('websocket', lambda ws: (_pr('ws', ws.url, ''), ws.on('framesent', lambda f: _pr('sent', ws.url, f if isinstance(f, str) else f.decode('utf-8', 'replace')))))
    p.on('websocket', lambda ws: ws.on('framereceived', lambda f: on_frame(f if isinstance(f, str) else f.decode('utf-8', 'replace'))))
    if os.environ.get('PROTO') == '1':  # logs the frames the page sends (actions), for the light client
        _PF = open(H + '30_io/proto/sent_' + N + '.jsonl', 'a')
        p.on('websocket', lambda ws: ws.on('framesent', lambda f: (_PF.write(json.dumps({'t': time.time(), 'f': f if isinstance(f, str) else repr(f)}) + '\n'), _PF.flush())))
    def quick():
        S.update(me=None, room=None, removed=False, holder=None, cat=None, act=time.time())
        p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(5)
        try: p.locator('input[placeholder="what the ring calls you"]').fill(NAME)
        except Exception: pass
        if ROOMS:
            # room mode: the open public room with the most players (then the most seats) no other bot has claimed (io/claims/<code>, 20 minutes)
            pick = None
            for _ in range(6):
                rs = p.evaluate(ROOMAPI) or p.evaluate(ROOMLIST)
                if os.environ.get('PROTO') == '1': rs = [x for x in rs if not x['playing']] or rs  # the frame log plays a game from its start
                rs = sorted([x for x in rs if x['open'] and x['cap'] >= 3], key=lambda x: (x['cap'] - x['n'] < 2, -x['n'], -x['cap'], x['playing']))  # a room one seat from full often fills before the join
                for x in rs:
                    if claim(x['code']): pick = x; break
                if pick: break
                p.wait_for_timeout(5000)
            if not pick: log('no open room'); return
            how = p.evaluate(JOINROOM, pick['code'])
            if not how:  # a room from the API's list beyond the page's 50: join by its code
                try: p.locator('input[placeholder*="code" i], input[maxlength="4"]').first.fill(pick['code']); how = 'code ' + str(p.evaluate(CLICK, '^JOIN$'))
                except Exception as e: how = 'code failed ' + str(e)[:60]
            log('room', pick['code'], f"{pick['n']}/{pick['cap']}", 'playing' if pick['playing'] else 'lobby', '->', how)
        else:
            # each join takes the bot's room size (1V1, 3S, 4–6, or 8–10) and alternates Rated and Quick Play, since each mode deals its own rounds
            if os.environ.get('SIZE'): log('size', p.evaluate(CLICK, '^' + os.environ['SIZE'] + '$'))
            S['rated'] = not S.get('rated', True)
            log('rated' if S['rated'] else 'quick play', p.evaluate(CLICK, '^(▶ )?RATED' if S['rated'] else '^QUICK PLAY'))
        for _ in range(150):
            p.wait_for_timeout(1000)  # Playwright delivers response and websocket events only inside its own calls
            if tick(p): log('turnstile clicked')
            if S['me'] or S['removed']: return  # joined, or refused (the main loop tries the next room at once)
        p.screenshot(path=H + f'30_io/party_debug{N}.png'); open(H + f'30_io/party_debug{N}.txt', 'w').write(p.evaluate('() => document.body.innerText'))
        log('frames', [f.url[:90] for f in p.frames])
        log('no join;', repr(p.evaluate('() => document.body.innerText')[-400:]))
    quick(); lastok = time.time(); lastload = time.time()
    while time.time() < END:
        if time.time() - lastload > 900: L, M = answer_lists(); lastload = time.time()
        tick(p)
        if S['removed'] or (not S['me'] and time.time() - lastok > 60): p.wait_for_timeout(3000); quick(); lastok = time.time(); continue
        if S['me']: lastok = time.time()
        # a room with no new category, answer, or refusal for STALE seconds has ended or emptied: join another
        if S['me'] and time.time() - S['act'] > STALE: log('stale room', S['room'], 'phase', S['phase']); quick(); lastok = time.time(); continue
        if S['phase'] == 'lobby': p.evaluate(CLICK, '^READY$')
        if S['holder'] == S['me'] and S['me'] and S['cat'] and time.time() - S['last'] > 1.2:
            ph = p.evaluate(INP)
            if ph:
                c, match, sc = choose()
                if c:
                    a = c[0]; cat = S['cat']; S['tried'].add(a.lower()); S['last'] = time.time(); S['typed'] = a
                    if a in TESTS: S['turn_tests'] = S.get('turn_tests', 0) + 1; TESTED.setdefault(key(cat), set()).add(a.lower())
                    inp = p.locator('input:visible, textarea:visible').filter(has_not=p.locator('[placeholder*="say something"]'))
                    try:
                        box = next(x for x in p.locator('input:visible, textarea:visible').all() if 'say something' not in (x.get_attribute('placeholder') or '').lower())
                        box.fill(a); box.press('Enter'); log('typed', repr(a), 'for', repr(cat), 'match', round(sc, 2), repr(match), '| others in', len(S.get('alive', set()) - {S['me']}))
                    except Exception as e: log('type failed', str(e)[:100])
                elif time.time() - S['last'] > 3:
                    S['last'] = time.time(); log('no answer left for', repr(S['cat']), 'match', sc, repr(match))
        p.wait_for_timeout(300)
    ctx.close()
