# Plays in every public Krillion multiplayer room (one tab a room): submits the five test answers not yet scored on each prompt, and
# writes each reveal to multi/answers.jsonl {ts, room, category, prompt, rank, answer, tier, points} and our scored answers to ours.jsonl.
import time, json, re, os, sys
from playwright.sync_api import sync_playwright
OUT = '/home/baspring/projects/independent/krillion/40_multi/answers.jsonl'
HOURS = float(os.environ.get('HOURS', '11.5'))
ROOMS = {}  # room title: the regex of its lobby card; filled from the lobby every 5 minutes
MAXROOMS = int(os.environ.get('MAXROOMS', '24'))  # one Chrome tab a room took 450 to 750 MB (2026-11-04); the sbatch sizes memory for this cap
EXCLUDE = set(os.environ.get('EXCLUDE', '').split('|'))  # rooms left out, if any
CARDS = '''() => [...document.querySelectorAll('button, a')].filter(b => b.offsetParent && /prompts/.test(b.innerText)).map(b => b.innerText.trim().split('\\n')[0].trim())'''
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 40) : null; }'''
TEST = ["Kirk's Hairy Assfish", "Kirk's assfish", "assfish", "Kirk's Dik-Dik", "Ys"]  # then the world's 50 most common first names (names_test.json)
_N = json.load(open('/home/baspring/projects/independent/krillion/10_quizlet/names_test.json')); TEST = TEST + _N['names']
OURS = '/home/baspring/projects/independent/krillion/40_multi/ours.jsonl'
key = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
KNOWN = {k: {a.lower() for a, _ in v['a']} for k, v in json.load(open('/home/baspring/projects/independent/krillion/20_endless/answers.json')).items()}
for l in (open(OURS) if os.path.exists(OURS) else []):
    d = json.loads(l); KNOWN.setdefault(key(d['prompt']), set()).add(d['answer'].lower())
TYPE = '''a => { const i = document.querySelector('input[aria-label="Your answer"]'); if (!i || i.disabled) return false;
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, a); i.dispatchEvent(new Event('input', {bubbles: true}));
  return true; }'''
ST = '''() => { const i = document.querySelector('input[aria-label="Your answer"]');
  return {others: (() => { const t = document.body.innerText.split('\\n').map(x => x.trim()); let n = 0;
    for (let i = 0; i < t.length; i++) if (t[i] === 'ANSWERED' && t[i - 1] !== '(you)') n++; return n; })(), inp: !!i && !i.disabled, val: i ? i.value : null, st: [...document.querySelectorAll('[role=status]')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' | ')}; }'''
WATCH = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'watch.js')).read()
DRAIN = '() => { const k = window.__kr2 || {}; window.__kr2 = {}; return k; }'
TIERS = {'ONE IN A KRILLION', 'DEEP CUT', 'RARE', 'SCHOOLER', 'TOO CLEVER', 'PLANKTON', 'NO CATCH'}

def join(p, room):
    p.goto('https://playdaily.org/krillion', wait_until='domcontentloaded'); time.sleep(4)
    p.evaluate(CLICK, '^PLAY MULTIPLAYER'); time.sleep(5)
    r = p.evaluate(CLICK, ROOMS[room]); time.sleep(5)
    print(time.strftime('%H:%M:%S'), 'join', room, repr(r), flush=True)
    return r

def parse(t):
    L = [x.strip() for x in t.split('\n')]
    try: i = next(k for k, x in enumerate(L) if re.match(r'^PROMPT \d+ OF \d+$', x))
    except StopIteration: return None
    L = L[i:]
    if '▼ rarer answers sink deeper ▼' in L:
        j = L.index('▼ rarer answers sink deeper ▼'); nb = [x for x in L[:j] if x]
        return ('ask', nb[-2], nb[-1])
    for mark in ("Everyone's answers", 'No catch this time.'):
        if mark in L:
            R = [x for x in L[L.index(mark) + 1:] if x]; j = 0; rows = []
            while j + 4 < len(R) and R[j].isdigit() and R[j + 3] in TIERS:
                rows.append((int(R[j]), R[j + 2], R[j + 3], R[j + 4])); j += 5
            return ('reveal', rows)
    return ('other',)

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    ctx = b.new_context(viewport={'width': 1400, 'height': 1000})
    # the game masks profanity in the browser (bad-words' clean() and a slur check, in one chunk of its script); the listener's copy
    # returns each answer unmasked, since a masked answer ("Moby ****") records no answer
    UNMASK = re.compile(r'if\(!(\w+)\)return"";let\{text:\w+,hate:\w+\}=\w+\(\1\);if\(\w+\)return \1\.replace\(/\\S/gu,"\*"\);try\{return \w+\(\)\.clean\(\w+\)\}catch\{return \w+\}')
    def unmask(rt):
        try:
            r = rt.fetch(); body = r.text()
            if 'clean(' in body and UNMASK.search(body):
                body = UNMASK.sub(lambda m: 'return ' + m.group(1) + '||"";', body, count=1); print('profanity mask off in', rt.request.url[-30:], flush=True)
            rt.fulfill(response=r, body=body)
        except Exception: rt.continue_()
    ctx.route(re.compile(r'playdaily\.org/_next/static/.*\.js'), unmask)
    from collections import defaultdict
    pages = {}; lobby = ctx.new_page(); lastlobby = 0.0
    def scan_lobby():
        lobby.goto('https://playdaily.org/krillion', wait_until='domcontentloaded'); time.sleep(4)
        lobby.evaluate(CLICK, '^PLAY MULTIPLAYER'); time.sleep(5)
        for t in lobby.evaluate(CARDS):
            if t and t not in EXCLUDE and t not in pages and len(pages) < MAXROOMS:
                ROOMS[t] = '^' + re.escape(t).replace('\\ ', '\\s+') + '\\n'; pages[t] = ctx.new_page(); join(pages[t], t)
        print(time.strftime('%H:%M:%S'), 'rooms', sorted(pages), flush=True)
    cur = defaultdict(lambda: None); pend = defaultdict(lambda: None); lost = defaultdict(int); n = 0
    end = time.time() + HOURS * 3600
    f = open(OUT, 'a'); g = open(OURS, 'a')
    sent = defaultdict(list); todo = defaultdict(list); tried = defaultdict(float); lastd = defaultdict(float); held = {}; mine = {}; missed = defaultdict(set); t0 = defaultdict(float)
    def submit(r, p):
        # submits the next test answer for this prompt; the game accepts one answer a prompt and lets a refused one be replaced
        a = todo[r].pop(0)
        if not p.evaluate(TYPE, a): todo[r].insert(0, a); return
        before = p.evaluate(ST)['st']; p.evaluate(CLICK, '^DIVE$'); sent[r].append(a); tried[r] = time.time(); mine.setdefault((r, cur[r][1] if cur[r] else ''), set()).add(a.lower())
        for _ in range(16):
            time.sleep(0.25); S = p.evaluate(ST)
            if not S['inp'] or S['st'] != before: break
        print(time.strftime('%H:%M:%S'), r, 'sent', repr(a), '| inp', S['inp'], '| st', S['st'][:120], flush=True)
        if not S['inp']: todo[r] = []
    def flush(r):
        global n
        if pend[r]:
            # the game may autocorrect the accepted answer (the last one sent): its reveal row is the exact match, else the row
            # spelled the same in letters and digits, else the closest row at 0.75 or more; ours.jsonl keeps the typed form as sent
            import difflib
            acc = sent[r][-1] if sent[r] else None; ourrow = None
            if acc:
                rs = [row for row in pend[r][1] if row[2] != 'NO CATCH']
                ourrow = next((row for row in rs if row[1].lower() == acc.lower()), None) or next((row for row in rs if key(row[1]) == key(acc)), None)
                if ourrow is None and rs:
                    bst = max(rs, key=lambda row: difflib.SequenceMatcher(None, row[1].lower(), acc.lower()).ratio())
                    if difflib.SequenceMatcher(None, bst[1].lower(), acc.lower()).ratio() >= 0.75: ourrow = bst
            for row in pend[r][1]:
                if row[2] != 'NO CATCH':
                    f.write(json.dumps({'ts': pend[r][0], 'room': r, 'category': cur[r][0], 'prompt': cur[r][1], 'rank': row[0],
                                        'answer': row[1], 'tier': row[2], 'points': row[3]}) + '\n'); n += 1
                if (row[1].lower() in [x.lower() for x in sent[r]] or row is ourrow) and cur[r]:
                    g.write(json.dumps({'ts': pend[r][0], 'room': r, 'prompt': cur[r][1], 'answer': row[1], 'tier': row[2], 'points': row[3], 'sent': acc if row is ourrow else row[1]}) + '\n')
                    KNOWN.setdefault(key(cur[r][1]), set()).add(row[1].lower())
            f.flush(); g.flush(); pend[r] = None
    while time.time() < end:
        if time.time() - lastlobby > 300:
            try: scan_lobby()
            except Exception as e: print('lobby', e, flush=True)
            lastlobby = time.time()
        for r, p in list(pages.items()):
            try: s = parse(p.evaluate('() => document.body.innerText'))
            except Exception as e: s = None
            if s is None or s[0] == 'other':
                flush(r); lost[r] += 1
                if lost[r] > 40:
                    lost[r] = 0
                    try: ok = join(p, r)
                    except Exception as e:  # a crashed tab gets a new tab, instead of ending the run
                        print(time.strftime('%H:%M:%S'), r, 'tab lost:', str(e).split('\n')[0], flush=True)
                        try: p.close()
                        except Exception: pass
                        try: pages[r] = p = ctx.new_page(); ok = join(p, r)
                        except Exception: ok = None
                    if ok is None:  # the room left the lobby: close its tab, and a later lobby scan reopens it if it returns
                        try: p.close()
                        except Exception: pass
                        del pages[r]; print(time.strftime('%H:%M:%S'), r, 'closed', flush=True)
                continue
            lost[r] = 0
            if s[0] == 'ask':
                flush(r)
                if cur[r] != (s[1], s[2]): print(time.strftime('%H:%M:%S'), r, s[1], '|', s[2], '| rows', n, flush=True)
                if cur[r] != (s[1], s[2]):
                    k = key(s[2]); todo[r] = [a for a in TEST if a.lower() not in KNOWN.get(k, set())]; sent[r] = []; missed[r] = set(); t0[r] = time.time()
                cur[r] = (s[1], s[2])
                for a in re.findall(r'"(.+?)" was not accepted', p.evaluate(ST)['st']):
                    if a in sent[r] and a not in missed[r]:
                        missed[r].add(a); KNOWN.setdefault(key(s[2]), set()).add(a.lower())
                        g.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': r, 'prompt': s[2], 'answer': a, 'tier': 'miss', 'points': '0'}) + '\n'); g.flush()
                if todo[r] and time.time() - tried[r] > 2 and (sent[r] or p.evaluate(ST)['others'] >= 1 or time.time() - t0[r] > 10): submit(r, p)  # first answer waits for another player's answer or 10 s
            if time.time() - lastd[r] > 10:
                try:
                    p.evaluate(WATCH)
                    for q, m in p.evaluate(DRAIN).items():
                        h = held.setdefault(r, {}).setdefault(q, {}); h.update(m)
                except Exception: pass
                lastd[r] = time.time()
                for q in [q for q in held.get(r, {}) if not cur[r] or q != cur[r][1]]:
                    for k in sorted(held[r][q], key=int):
                        a_, t_, p_ = held[r][q][k]
                        if t_ != 'NO CATCH':
                            f.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': r, 'prompt': q, 'rank': int(k), 'answer': a_, 'tier': t_, 'points': p_}) + '\n'); n += 1
                        if a_.lower() in [x.lower() for x in sent.get(r, [])] or a_.lower() in mine.get((r, q), set()):
                            g.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': r, 'prompt': q, 'answer': a_, 'tier': t_, 'points': p_}) + '\n')
                    f.flush(); g.flush(); del held[r][q]
        time.sleep(1.5)
    print('done rows', n, flush=True)
