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
def answer_lists():
    # krillion.io sheets first (that site's own tiers), then playdaily.org's bank and multiplayer answers; best tier first
    L = {}
    def add(q, a, t, src):
        if '*' in a: return  # a masked answer (the game's browser filter) types as itself and is refused
        L.setdefault(key(q), {'q': q, 'a': {}})['a'].setdefault(a.lower(), (t, a, src))
    for l in open(H + '30_io/io_bank.jsonl'):
        v = json.loads(l)
        for t, a, sc in v['answers']: add(v['text'], a, t + 10, 'io')
    # a multiplayer answer joins only once accepted in 2 rooms or more for the category: an answer recorded at a category change was
    # filed under the next category (2026-11-09: Bean, France, and cardboard under a racquet-sport category, each once, in one room)
    T = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0}
    # a record is also left out when the room's previous category holds the same answer in more rooms (filed at the category change:
    # 75 such answers held 2+ rooms on 2026-11-09, e.g. france under a shampoo brand, qatar under a gymnastics move)
    P, R = {}, []
    for f in glob.glob(H + '30_io/party_answers_*.jsonl'):
        for l in open(f, errors='replace'):
            try: v = json.loads(l)
            except ValueError: continue
            if v.get('tier') in T and v.get('category') and v.get('answer'):
                k_ = (key(v['category']), v['answer'].lower()); R.append((v.get('room'), v.get('ts', ''), k_))
                r = P.setdefault(k_, [v['category'], v['answer'], T[v['tier']] + 10, set()])
                r[3].add(v.get('room'))
    n = {k_: len(r[3]) for k_, r in P.items()}; good = {}
    R.sort(key=lambda x: (str(x[0]), x[1])); room = cur = prev = None
    for rm, ts, k_ in R:
        if rm != room: room, cur, prev = rm, None, None
        if k_[0] != cur: prev, cur = cur, k_[0]
        if prev and n.get((prev, k_[1]), 0) > n[k_]: continue
        good.setdefault(k_, set()).add(rm)
    for k_, rooms in good.items():
        if len(rooms) >= 2: q, a, t, _ = P[k_]; add(q, a, t, 'party')
    for f in sorted(glob.glob(H + '10_quizlet/bank*.jsonl')):
        for l in open(f):
            r = json.loads(l)
            for t, a in r['answers'] or []: add(r['text'], a, t, 'bank')
    A = json.load(open(H + '20_endless/answers.json'))
    for v in A.values():
        for a, t in v['a']: add(v['q'], a, t, 'bank')
    out = {k: (v['q'], [a for t, a, s in sorted(v['a'].values(), key=lambda x: -x[0])]) for k, v in L.items()}
    return out, Matcher([v[0] for v in out.values()])
