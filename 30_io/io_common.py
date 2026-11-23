# Shared pieces of the krillion.io bots: Chrome on Xvfb with a persistent profile, ads blocked, Turnstile's one-click check clicked,
# button clicks by text (fixed-position buttons included), and the answer lists by prompt from every answer sheet and bank.
import json, os, re, glob, sys, time
H = '/home/baspring/projects/independent/krillion/'
sys.path.insert(0, H + '10_quizlet/'); from k_match import Matcher, key
OK = re.compile(r'^(https://(krillion\.io|party\.krillion\.io|challenges\.cloudflare\.com)|data:|blob:)')
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.getClientRects().length && !b.disabled && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
def launch(pw, profile):
    # bot profiles live on the node's own disk (Chrome's caches put about 2,000 files a bot in home, which filled its 1,000,000-file
    # quota on 2026-11-07); io_daily keeps its home profile (PROFILE_HOME=1), since it holds the day's progress
    base = H + '30_io/' if os.environ.get('PROFILE_HOME') == '1' else os.path.join(os.environ.get('TMPDIR', '/tmp'), 'kr_profiles_' + os.environ.get('USER', 'u')) + '/'
    os.makedirs(base, exist_ok=True)
    # a job ended by Slurm leaves Chrome's profile lock, naming its node, and the next Chrome refuses the profile (exit 21)
    for f in glob.glob(base + profile + '/Singleton*'):
        try: os.remove(f)
        except OSError: pass
    ctx = pw.chromium.launch_persistent_context(base + profile, executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=False,
                                                viewport={'width': 1400, 'height': 1000}, args=['--disable-blink-features=AutomationControlled'])
    ctx.route('**/*', lambda rt: rt.continue_() if OK.match(rt.request.url) else rt.abort())
    return ctx, (ctx.pages[0] if ctx.pages else ctx.new_page())
def tick(p):
    for f in p.frames:
        if 'challenges.cloudflare.com' in f.url:
            try: f.locator('input[type=checkbox], label, body').first.click(timeout=2000); return True
            except Exception: pass
    return False
PARTY_T = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0}
def party_good(path_glob=None):
    """The multiplayer answers fit to keep, {(category key, answer lower): (category, answer, tier)}: an answer recorded under its
    category's event (filed 'seq', from 2026-11-09 19:00 ET) counts from 1 room; an older record needs 2 rooms or more and is left out
    when its room's previous category holds the same answer in more rooms (filed at a category change: Bean under racquet sports,
    france under shampoo brands, Salami under countries with a coastline); the answer takes its most common spelling (China, never
    china, where both were typed)."""
    P, R, CASE = {}, [], {}
    for f in glob.glob(path_glob or H + '30_io/party_answers_*.jsonl'):
        for l in open(f, errors='replace'):
            try: v = json.loads(l)
            except ValueError: continue
            if v.get('tier') in PARTY_T and v.get('category') and v.get('answer'):
                k_ = (key(v['category']), v['answer'].lower()); R.append((v.get('room'), v.get('ts', ''), k_, v.get('filed') == 'seq'))
                r = P.setdefault(k_, [v['category'], PARTY_T[v['tier']], set(), False])
                r[2].add(v.get('room')); r[3] = r[3] or v.get('filed') == 'seq'
                CASE.setdefault(k_, {}); CASE[k_][v['answer']] = CASE[k_].get(v['answer'], 0) + 1
    n = {k_: len(r[2]) for k_, r in P.items()}; good = {}
    R.sort(key=lambda x: (str(x[0]), x[1])); room = cur = prev = None
    for rm, ts, k_, sq in R:
        if rm != room: room, cur, prev = rm, None, None
        if k_[0] != cur: prev, cur = cur, k_[0]
        if not sq and prev and n.get((prev, k_[1]), 0) > n[k_]: continue
        good.setdefault(k_, [set(), False]); good[k_][0].add(rm); good[k_][1] = good[k_][1] or sq
    out = {}
    for k_, (rooms, sq) in good.items():
        if sq or len(rooms) >= 2:
            spell = max(CASE[k_].items(), key=lambda x: (x[1], x[0][:1].isupper()))[0]
            out[k_] = (P[k_][0], spell, P[k_][1])
    return out
def others_misses():
    """Wrong answers other players sent, {category key: [(answer, rooms), ...] most rooms first}: refused answers ('miss') from players
    who are not our bots, filed under their category's event (filed 'seq') or seen in 2 rooms or more, and never an answer the game
    accepted for that category; cached like the bank (30_io/.cache/misses.pkl, rebuilt every 30 minutes). A bot losing a turn on purpose
    sends these, since the refused answers of our own bots were name probes (Maria, Kirk's Dik-Dik) under every category (2026-11-09)."""
    import pickle, fcntl
    C = H + '30_io/.cache/'; os.makedirs(C, exist_ok=True); f = C + 'misses.pkl'
    age = time.time() - os.path.getmtime(f) if os.path.exists(f) else None
    if age is None or age > BANK_AGE:
        lk = open(C + 'misses.lock', 'w')
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | (fcntl.LOCK_NB if age is not None else 0))
            age2 = time.time() - os.path.getmtime(f) if os.path.exists(f) else None
            if age2 is None or age2 > BANK_AGE:
                out = _others_misses_build()
                with open(f + '.t', 'wb') as g: pickle.dump(out, g, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(f + '.t', f); return out
        except BlockingIOError: pass
        finally: lk.close()
    with open(f, 'rb') as g: return pickle.load(g)
def _others_misses_build():
    W, ok = {}, set()
    for f in glob.glob(H + '30_io/party_answers_*.jsonl'):
        for l in open(f, errors='replace'):
            try: v = json.loads(l)
            except ValueError: continue
            if not v.get('category') or not v.get('answer') or '*' in v['answer']: continue
            k_ = key(v['category']); a = v['answer'].strip()
            if v.get('tier') in PARTY_T and v['tier'] != 'miss': ok.add((k_, a.lower())); continue
            if v.get('tier') != 'miss' or v.get('ours'): continue
            r = W.setdefault((k_, a.lower()), [{}, set(), False])
            r[0][a] = r[0].get(a, 0) + 1; r[1].add(v.get('room')); r[2] = r[2] or v.get('filed') == 'seq'
    out = {}
    for (k_, al), (sp, rooms, sq) in W.items():
        if (k_, al) in ok or not (sq or len(rooms) >= 2): continue
        out.setdefault(k_, []).append((max(sp.items(), key=lambda x: x[1])[0], len(rooms)))
    for k_ in out: out[k_].sort(key=lambda x: -x[1])
    return out
# How old a cache may get before a process rebuilds it: 30 minutes for the fleet's many-core pools; the daily-dive job's one core sets
# BANK_AGE to 12 hours (refresh_party.py, 2026-11-23: a rebuild held 11 GB and over 38 minutes of its shared core)
BANK_AGE = float(os.environ.get('BANK_AGE', '1800'))
def answer_lists():
    """The bank, from a cache file one process rebuilds every 30 minutes (under a lock): every bot process had built it from about 2
    million multiplayer records at its start, and 84 groups filled both 48 GB pools until the kernel killed bots mid-game (2026-11-09
    19:16 ET: 984,872 memory refusals on one pool), their seats then kicked for idling."""
    import pickle, fcntl
    C = H + '30_io/.cache/'; os.makedirs(C, exist_ok=True); f = C + 'bank.pkl'
    age = time.time() - os.path.getmtime(f) if os.path.exists(f) else None
    if age is None or age > BANK_AGE:
        lk = open(C + 'bank.lock', 'w')
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | (fcntl.LOCK_NB if age is not None else 0))
            age2 = time.time() - os.path.getmtime(f) if os.path.exists(f) else None
            if age2 is None or age2 > BANK_AGE:
                out = _answer_lists_build()
                with open(f + '.t', 'wb') as g: pickle.dump(out, g, protocol=pickle.HIGHEST_PROTOCOL)
                os.replace(f + '.t', f); return out
        except BlockingIOError: pass
        finally: lk.close()
    with open(f, 'rb') as g: return pickle.load(g)
def _answer_lists_build():
    # krillion.io sheets first (that site's own tiers), then playdaily.org's bank and multiplayer answers; best tier first
    L = {}
    def add(q, a, t, src):
        if '*' in a: return  # a masked answer (the game's browser filter) types as itself and is refused
        L.setdefault(key(q), {'q': q, 'a': {}})['a'].setdefault(a.lower(), (t, a, src))
    for l in open(H + '30_io/io_bank.jsonl'):
        v = json.loads(l)
        for t, a, sc in v['answers']: add(v['text'], a, t, 'io')
    for (k_, a_), (q, a, tier) in party_good().items(): add(q, a, tier, 'party')
    for f in sorted(glob.glob(H + '10_quizlet/bank*.jsonl')):
        for l in open(f):
            r = json.loads(l)
            for t, a in r['answers'] or []: add(r['text'], a, t, 'bank')
    A = json.load(open(H + '20_endless/answers.json'))
    for v in A.values():
        for a, t in v['a']: add(v['q'], a, t, 'bank')
    # best tier first (the bots read it reversed, the lowest tier first); every source states tiers 0 (plankton, the most common
    # answers) to 5 (krillion), and krillion.io's own answers and the multiplayer ones come first within a tier: the +10 they had
    # carried put every krillion.io answer behind every other source's, whatever its tier (2026-11-09: rare answers sent first)
    PREF = {'io': 0, 'party': 1, 'bank': 2}
    # each entry: (prompt, answers, their tiers in the same order); the bots draw answers by tier (kio_bots.py TG, TW)
    out = {}
    for k, v in L.items():
        r = sorted(v['a'].values(), key=lambda x: (-x[0], -PREF.get(x[2], 3))); out[k] = (v['q'], [a for t, a, s in r], [t for t, a, s in r])
    return out, Matcher([v[0] for v in out.values()])
