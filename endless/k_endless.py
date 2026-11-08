# Plays Krillion Endless in the Mint's open Firefox tab: reads the prompt from Firefox's accessibility tree (AT-SPI), types the best
# answer from answers.json with xdotool, tries the next answer when the game refuses one, and presses NEXT after each result.
# Runs until the dive ends (the Begin Descent button returns). Log: ~/krillion/endless_log.tsv. Usage: python3 k_endless.py
import json, os, re, subprocess, sys, time
import pyatspi
H = os.path.expanduser('~/krillion/')
A = json.load(open(H + 'answers.json'))
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
LOG = open(H + 'endless_log.tsv', 'a')
def log(*a):
    s = '\t'.join([time.strftime('%H:%M:%S')] + [str(x) for x in a]); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()

def frame():
    d = pyatspi.Registry.getDesktop(0)
    for i in range(d.childCount):
        a = d.getChildAtIndex(i)
        if a and a.name == 'Firefox':
            for j in range(a.childCount):
                f = a.getChildAtIndex(j)
                if 'Endless' in (f.name or ''): return f

def scan(f):
    # returns the texts, the buttons by name, and the answer box
    texts, buttons = [], {}
    def walk(n, d=0):
        if n is None or d > 40: return
        try:
            r = n.getRoleName()
            if r == 'push button': buttons[(n.name or '').strip()] = n
            if r == 'entry': entry_list.append(n)
            try:
                t = n.queryText(); s = t.getText(0, min(t.characterCount, 300)).replace('￼', '').strip()
                if s: texts.append(s)
                if s and r == 'push button': buttons[s] = n
            except Exception: pass
            if r in ('heading', 'paragraph', 'label', 'static') and n.name: texts.append(n.name.strip())
            for i in range(n.childCount): walk(n.getChildAtIndex(i), d + 1)
        except Exception: pass
    entry_list = []
    walk(f)
    def ok(e):
        try: return 'search' not in (e.name or '').lower() and 'address' not in (e.name or '').lower()
        except Exception: return False
    entry = next((e for e in entry_list if ok(e)), None)
    return texts, buttons, entry

def pas(bs):
    return next((b for k, b in bs.items() if k.upper().startswith('PASS')), None)

def press(b):
    # the button's accessibility action: no mouse, no keyboard, no focus change
    try: return b.queryAction().doAction(0)
    except Exception: return False

def type_answer(entry, s, buttons):
    # writes the answer through the accessibility text interface and presses DIVE, leaving the focused window alone
    et = entry.queryEditableText()
    et.setTextContents(s)
    time.sleep(0.15)
    dive = next((b for k, b in buttons.items() if k.strip().upper().startswith('DIVE')), None)
    if dive: press(dive)

W = ''
f = frame(); started = '--continue' in sys.argv; n_prompts = 0; last = None; tried = {}
log('start', W)
def step():
    global n_prompts, last, started
    texts, buttons, entry = scan(f)
    nxt = [b for k, b in buttons.items() if k.startswith('NEXT')]
    bd = next((b for k, b in buttons.items() if 'BEGIN DESCENT' in k.upper()), None)
    if bd and not entry and n_prompts == 0 and not started:
        en = next((b for k, b in buttons.items() if k.strip().upper() == 'ENDLESS'), None)
        if en: press(en); time.sleep(0.5)
        press(bd); started = True; log('dive started'); time.sleep(1.5); return True
    if bd and not entry and started:
        log('dive over', ' | '.join(t for t in texts if re.search(r'\d+\s?k?m\b', t))[:300]); return False
    if nxt and not entry:
        log('result', ' | '.join(texts[:0] + [t for t in texts if t.isupper() or 'Not an answer' in t][:6])[:300])
        press(nxt[0]); time.sleep(0.6); return True
    pr = next((t for t in texts if key(t) in A), None)
    if not (entry and pr):
        if entry and not pr and last != 'unknown':
            cand = [t for t in texts if len(t) > 8 and t.lower().startswith(('name', 'a ', 'an ', 'the '))]
            log('unknown prompt', cand[:3]); last = 'unknown'
            # an unknown prompt: pass at once, since every answer would be a guess
            if pas(buttons): press(pas(buttons))
        time.sleep(0.25); return True
    k = key(pr); i = tried.get(k, 0)
    if k != last: n_prompts += 1; last = k; i = tried[k] = 0
    ans = A[k]['a']
    if i >= len(ans):
        log('no answer left', pr); press(pas(buttons)) if pas(buttons) else None; time.sleep(1); return True
    a, t = ans[i]; tried[k] = i + 1
    log(n_prompts, pr, f'try {i + 1}', a, f'tier {t}')
    before = texts
    type_answer(entry, a, buttons)
    for _ in range(40):  # up to 8 s for the game to judge
        time.sleep(0.2)
        t2, b2, e2 = scan(f)
        if any(x.startswith('NEXT') for x in b2) or t2 != before and any('Not an answer' in x or 'refused' in x.lower() for x in t2 if x not in before):
            break
    return True

while True:
    try:
        if not step(): break
    except Exception as e:
        log('error', repr(e)[:200]); time.sleep(0.3)
