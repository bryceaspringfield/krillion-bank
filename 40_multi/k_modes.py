# Plays playdaily.org's two modes no other collector covers, MODE=duel (Krillion 1 vs 1: 7 prompts, one answer each) or MODE=race
# (Krillocity open races: 7 prompts, 30 s each, any number of answers), in headless Chrome with the game's profanity mask off.
# Writes each prompt shown to multi/modes_prompts.jsonl {ts, mode, match, k, category, prompt}, every answer the game scored
# (Krillocity's /blitz/answer replies) to multi/modes_answers.jsonl {ts, mode, prompt, answer, tier, points, ours}, and the page text
# at each Duel end to multi/modes_raw.jsonl. It types the test answers in both modes.
import json, os, re, sys, time, glob
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
sys.path.insert(0, D); from k_match import Matcher, key
MODE = os.environ.get('MODE', 'duel'); HOURS = float(os.environ.get('HOURS', '2.8')); END = time.time() + HOURS * 3600
PF, AF, RF = (open(D + '../40_multi/modes_' + x + '.jsonl', 'a') for x in ('prompts', 'answers', 'raw'))
def log(*a): print(time.strftime('%H:%M:%S'), MODE, *a, flush=True)
def lists():
    # every playdaily.org answer known for each prompt, rarest tier first
    L = {}
    for f in sorted(glob.glob(D + 'bank*.jsonl')):
        for l in open(f):
            r = json.loads(l)
            for t, a in r['answers'] or []: L.setdefault(key(r['text']), [r['text'], {}])[1].setdefault(a, t)
    for v in json.load(open(D + '../20_endless/answers.json')).values():
        for a, t in v['a']: L.setdefault(key(v['q']), [v['q'], {}])[1].setdefault(a, t)
    out = {k: (q, [a for a, t in sorted(m.items(), key=lambda x: -x[1]) if '*' not in a]) for k, (q, m) in L.items()}
    return out, Matcher([q for q, _ in out.values()])
L, M = lists()
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.getClientRects().length && !b.disabled && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 50) : null; }'''
# the answer box: a visible, enabled input which is no chat or name box
BOX = '''() => [...document.querySelectorAll('input, textarea')].findIndex(i => i.getClientRects().length && !i.disabled && !/chat|say something|message|your name|name in the room|code/i.test((i.placeholder || '') + (i.getAttribute('aria-label') || '')))'''
UNMASK = re.compile(r'if\(!(\w+)\)return"";let\{text:\w+,hate:\w+\}=\w+\(\1\);if\(\w+\)return \1\.replace\(/\\S/gu,"\*"\);try\{return \w+\(\)\.clean\(\w+\)\}catch\{return \w+\}')
S = {'prompt': None, 'k': None, 'cat': None, 'match': 0, 'typed': set(), 'ended': 0}
# Duel and races put the bot against real players: it types the test answers (the multiplayer listener's); RACE_ANSWERS=bank makes a
# race type the bank's rarest answers, which won races by 19,000 m on 2026-11-06
TEST = ["Kirk's Hairy Assfish", "Kirk's assfish", 'assfish', "Kirk's Dik-Dik", 'Ys']  # then the world's 50 most common first names (names_test.json)
_N = json.load(open('/home/baspring/projects/independent/krillion/10_quizlet/names_test.json')); TEST = TEST + _N['names']
# a Duel depth names its tier: 100 points a One in a Krillion, 85 Deep Cut, 60 Rare, 30 Schooler, 15 Too Clever, 10 Plankton
DEPTH = {1000: 'krillion', 850: 'deepcut', 600: 'rare', 300: 'schooler', 150: 'tooclever', 100: 'plankton', 0: 'miss'}
def ended(t):
    # the end screen: for each prompt its number, the prompt, our answer and depth, the opponent's answer and depth, and +
    n = 0
    for i in range(len(t) - 6):
        if re.match(r'^[1-7]$', t[i]) and t[i + 6] in ('+', '-', '=') and re.match(r'^[\d,]+m$', t[i + 3]) and re.match(r'^[\d,]+m$', t[i + 5]):
            for a, m, ours in ((t[i + 2], t[i + 3], True), (t[i + 4], t[i + 5], False)):
                tier = DEPTH.get(int(m[:-1].replace(',', '')))
                if tier and a not in ('—', '-', '', 'No catch'): AF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': MODE, 'match': S['match'], 'prompt': t[i + 1], 'answer': a, 'tier': tier, 'points': m, 'ours': ours}, ensure_ascii=False) + '\n'); n += 1
    AF.flush(); return n
def unmask(rt):
    try:
        r = rt.fetch(); body = r.text()
        if 'clean(' in body and UNMASK.search(body): body = UNMASK.sub(lambda m: 'return ' + m.group(1) + '||"";', body, count=1)
        rt.fulfill(response=r, body=body)
    except Exception: rt.continue_()
def on_resp(r):
    if '/api/krillion/blitz/answer' in r.url:
        try:
            d = r.json(); sent = (json.loads(r.request.post_data or '{}') or {}).get('answer')
            AF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': MODE, 'prompt': S['prompt'], 'answer': d.get('answer'), 'sent': sent,
                                               'tier': d.get('tier'), 'points': d.get('points'), 'reason': d.get('reason'), 'ours': True}, ensure_ascii=False) + '\n'); AF.flush()
        except Exception: pass
def read(p):
    t = [x.strip() for x in p.evaluate('() => document.body.innerText').split('\n') if x.strip()]
    k = next((x for x in t if re.match(r'^PROMPT \d+ OF \d+$', x)), None)
    if '▼ rarer answers sink deeper ▼' in t:
        j = t.index('▼ rarer answers sink deeper ▼'); return k, t[j - 2] if j >= 2 else '', t[j - 1], t
    q = next((x for x in t if re.match(r"^(Name|What'?s|Which|Give|List) ", x) and len(x) < 140 and not x.startswith('Name more')), None)
    return k, '', q, t
def go(p):
    p.goto('https://playdaily.org/krillion' if MODE == 'duel' else 'https://playdaily.org/krillocity', wait_until='domcontentloaded'); p.wait_for_timeout(5000)
    if MODE == 'duel': log('open', p.evaluate(CLICK, '1 VS 1')); p.wait_for_timeout(4000); log('find', p.evaluate(CLICK, 'FIND A MATCH'))
    else: log('open', p.evaluate(CLICK, '^PLAY MULTIPLAYER')); p.wait_for_timeout(4000); log('join', p.evaluate(CLICK, 'JOIN ▸$'))
    S['match'] += 1; S['last'] = time.time()
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    ctx = b.new_context(viewport={'width': 1400, 'height': 1000}); ctx.route(re.compile(r'playdaily\.org/_next/static/.*\.js'), unmask)
    p = ctx.new_page(); p.on('response', on_resp); go(p); lastload = time.time()
    while time.time() < END:
        if time.time() - lastload > 1800: L, M = lists(); lastload = time.time()
        try: k, cat, q, t = read(p)
        except Exception as e: log('read failed', str(e)[:80]); p.wait_for_timeout(3000); continue
        if MODE == 'duel' and S['ended'] != S['match'] and any(x.startswith('FIND ANOTHER MATCH') for x in t):
            S['ended'] = S['match']; log('match over,', ended(t), 'answers'); RF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'match': S['match'], 'text': t[:200]}, ensure_ascii=False) + '\n'); RF.flush()
            p.evaluate(CLICK, 'FIND ANOTHER MATCH'); S['match'] += 1; S['last'] = time.time(); p.wait_for_timeout(2000); continue
        if MODE == 'duel' and not k: q = None
        if MODE == 'race' and 'TIME!' in t and S.get('timed') != (S['match'], S['prompt']):  # the round's end, with everyone's answers
            S['timed'] = (S['match'], S['prompt']); RF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': 'race', 'end': S['prompt'], 'text': t[:600]}, ensure_ascii=False) + '\n'); RF.flush()
        if MODE == 'race' and not q and time.time() - S.get('dump', 0) > 30:  # the race page's text until its prompt layout is known
            S['dump'] = time.time(); RF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': 'race', 'text': t[:120]}, ensure_ascii=False) + '\n'); RF.flush()
        if q and (q != S['prompt'] or k != S['k']):
            if MODE == 'race' and S['prompt']: RF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': 'race', 'prompt': S['prompt'], 'text': t[:400]}, ensure_ascii=False) + '\n'); RF.flush()
            S.update(prompt=q, k=k, cat=cat, typed=set(), last=time.time())
            PF.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'mode': MODE, 'match': S['match'], 'k': k, 'category': cat, 'prompt': q}, ensure_ascii=False) + '\n'); PF.flush()
            log('prompt', k, cat, repr(q))
        if q:
            mk, sc = M.best(q, 0.7); cands = [a for a in (L[mk][1] if mk and os.environ.get('RACE_ANSWERS') == 'bank' and MODE == 'race' else TEST) if a not in S['typed']]
            i = p.evaluate(BOX)
            # a refused answer leaves the box open: the next answer goes 2.5 s later in a Duel, at once in a race
            if cands and i >= 0 and time.time() - S.get('tt', 0) > (0.3 if MODE == 'race' else 2.5):
                a = cands[0]; S['typed'].add(a); S['tt'] = time.time()
                try: box = p.locator('input, textarea').nth(i); box.fill(a); box.press('Enter'); log('typed', repr(a), 'match', round(sc, 2))
                except Exception as e: log('type failed', str(e)[:80])
        # between matches: start the next one; a page with nothing new for 3 minutes is reloaded
        if p.evaluate(CLICK, '^(▶ )?(FIND A MATCH|FIND ANOTHER MATCH|PLAY AGAIN|RACE AGAIN|NEXT RACE)'): S['last'] = time.time()
        if time.time() - S['last'] > 180: log('stale; reloading'); go(p)
        p.wait_for_timeout(350 if MODE == 'race' else 800)
    b.close()
