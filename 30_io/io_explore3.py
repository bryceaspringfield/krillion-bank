# Third look, in a persistent Chrome profile (io/profile) on Xvfb: plays today's daily dive with each prompt's One in a Krillion answer
# from the day's answer sheet (io/raw/daily/<date>.json), then joins an unrated Quick Play game of Puffer Party and watches it for
# 4 minutes, logging the party token's answer, every party request, websocket frame, and event-stream message.
import time, json, os, re, glob
from playwright.sync_api import sync_playwright
H = '/home/baspring/projects/independent/krillion/30_io/'; D = H + 'explore3/'; os.makedirs(D, exist_ok=True)
NET = open(D + 'net.tsv', 'w')
OK = re.compile(r'^(https://(krillion\.io|party\.krillion\.io|challenges\.cloudflare\.com)|data:|blob:)')
def w(*a): NET.write('\t'.join(str(x).replace('\n', ' ')[:1500] for x in a) + '\n'); NET.flush()
def snap(p, name):
    try: p.screenshot(path=D + name + '.png')
    except Exception: pass
    t = p.evaluate('() => document.body.innerText'); open(D + name + '.txt', 'w').write(t)
    open(D + name + '.buttons.json', 'w').write(json.dumps(p.evaluate("() => [...document.querySelectorAll('button, a, input, textarea')].filter(b => b.offsetParent).map(b => (b.tagName + ' | ' + (b.innerText || b.placeholder || b.getAttribute('aria-label') || b.getAttribute('href') || '')).trim().slice(0, 90))")))
    print(time.strftime('%H:%M:%S'), name, repr(t[:240]), flush=True)
def tick(p):
    for f in p.frames:
        if 'challenges.cloudflare.com' in f.url:
            try: f.locator('input[type=checkbox], label, body').first.click(timeout=3000); print('clicked turnstile', f.url[:80], flush=True)
            except Exception as e: print('turnstile', str(e)[:100], flush=True)
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
day = json.load(open(sorted(glob.glob(H + 'raw/daily/*.json'))[-1]))
BEST = {key(pr['text']): [a['answer'] for a in pr['answers'] if a['tier'] == 'krillion'] + [a['answer'] for a in pr['answers'] if a['tier'] == 'deepcut'][:3] for pr in day['reveal']['prompts']}
with sync_playwright() as pw:
    ctx = pw.chromium.launch_persistent_context(H + 'profile', executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=False,
                                                viewport={'width': 1400, 'height': 1000}, args=['--disable-blink-features=AutomationControlled'])
    ctx.route('**/*', lambda rt: rt.continue_() if OK.match(rt.request.url) else rt.abort())
    p = ctx.pages[0] if ctx.pages else ctx.new_page()
    def onresp(r):
        if 'krillion.io' in r.url and r.request.resource_type in ('xhr', 'fetch', 'eventsource'):
            try: body = r.text()[:1500] if r.request.resource_type != 'eventsource' else ''
            except Exception: body = ''
            pd = r.request.post_data_buffer; w('RESP', r.status, r.request.method, r.url, (pd or b'')[:400].decode('utf-8', 'replace'), body)
    p.on('response', onresp)
    p.on('websocket', lambda ws: (w('WS', ws.url), ws.on('framereceived', lambda f: w('WSIN', f)), ws.on('framesent', lambda f: w('WSOUT', f))))
    p.on('console', lambda m: w('CONSOLE', m.type, m.text) if 'krill' in m.text.lower() or m.type == 'error' else None)
    # the daily
    p.goto('https://krillion.io/', wait_until='domcontentloaded'); time.sleep(5); tick(p)
    print('begin', p.evaluate(CLICK, 'BEGIN DESCENT')); time.sleep(4); snap(p, '1_daily_start')
    done = set()
    for k in range(120):
        t = p.evaluate('() => document.body.innerText')
        q = next((x for x in t.split('\n') if key(x) in BEST), None)
        inp = p.locator('input:visible, textarea:visible').first
        if q and key(q) not in done and inp.count():
            a = BEST[key(q)][0]
            try: inp.fill(a); inp.press('Enter'); done.add(key(q)); print('daily', q, '->', a, flush=True); time.sleep(3); snap(p, f'2_daily_{len(done)}')
            except Exception as e: print('fill', str(e)[:120])
        else:
            for b in ['^NEXT', 'CONTINUE', 'SURFACE', '^DIVE', 'DESCEND']:
                if p.evaluate(CLICK, b): break
        if len(done) == 7 and k > 5 and not q: break
        time.sleep(1)
    time.sleep(5); snap(p, '3_daily_end')
    # Puffer Party: unrated Quick Play
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(6); tick(p)
    try: p.locator('input[placeholder="what the ring calls you"]').fill('Krill42')
    except Exception: pass
    print('quick', p.evaluate(CLICK, '^QUICK PLAY')); 
    for k in range(48):
        time.sleep(5); tick(p); snap(p, f'4_party_t{k:02d}')
    NET.close(); ctx.close()
