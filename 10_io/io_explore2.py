import time, json, os, re
import sys
sys.path.insert(0, '/home/baspring/.claude/skills/efficiency')
import chrome_tuned
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/10_io/explore2/'; os.makedirs(D, exist_ok=True)
NET = open(D + 'net.tsv', 'w')
OK = re.compile(r'^(https://(krillion\.io|party\.krillion\.io|challenges\.cloudflare\.com)|data:|blob:)')
def w(*a): NET.write('\t'.join(str(x).replace('\n', ' ')[:600] for x in a) + '\n'); NET.flush()
def snap(p, name):
    p.screenshot(path=D + name + '.png')
    t = p.evaluate('() => document.body.innerText'); open(D + name + '.txt', 'w').write(t)
    open(D + name + '.buttons.json', 'w').write(json.dumps(p.evaluate("() => [...document.querySelectorAll('button, a, input, textarea')].filter(b => b.offsetParent).map(b => (b.tagName + ' | ' + (b.innerText || b.placeholder || b.getAttribute('aria-label') || b.getAttribute('href') || '')).trim().slice(0, 90))")))
    print(name, p.url, repr(t[:300]), flush=True)
def tick(p):
    for f in p.frames:
        if 'challenges.cloudflare.com' in f.url:
            try: f.locator('input[type=checkbox], label').first.click(timeout=3000); print('clicked turnstile', flush=True)
            except Exception as e: print('turnstile', str(e)[:100], flush=True)
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
CHAL = "() => window.location.href.includes('challenges.cloudflare.com') || [...document.querySelectorAll('iframe')].some(f => (f.src || '').includes('challenges.cloudflare.com'))"
def chal(p, ms):
    try: p.wait_for_function(CHAL, timeout=ms)
    except Exception: pass
with sync_playwright() as pw:
    b = chrome_tuned.launch(pw, headless=False, args=['--disable-blink-features=AutomationControlled'])
    ctx = b.new_context(viewport={'width': 1400, 'height': 1000})
    ctx.route('**/*', lambda rt: rt.continue_() if OK.match(rt.request.url) else rt.abort())
    p = ctx.new_page()
    def onresp(r):
        if 'krillion.io' in r.url and r.request.resource_type in ('xhr', 'fetch', 'eventsource'):
            try: body = r.text()[:600]
            except Exception: body = ''
            pd = r.request.post_data_buffer; w('RESP', r.status, r.request.method, r.url, (pd or b'')[:300].decode('utf-8', 'replace'), body)
    p.on('response', onresp)
    p.on('websocket', lambda ws: (w('WS', ws.url), ws.on('framereceived', lambda f: w('WSIN', f)), ws.on('framesent', lambda f: w('WSOUT', f))))
    p.goto('https://krillion.io/', wait_until='domcontentloaded'); chal(p, 5000); tick(p); snap(p, '0_home')
    print('click', p.evaluate(CLICK, '^Daily dive$|^DIVE IN|^Dive in')); chal(p, 5000); tick(p); snap(p, '1_daily')
    for k in range(3): time.sleep(3); snap(p, f'1_daily_t{k}')
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); chal(p, 6000); tick(p); snap(p, '2_party')
    for k, t in enumerate(['^QUICK PLAY|^Quick play', '^PLAY$|^Play$|^FIND|^JOIN']):
        print('party click', t, p.evaluate(CLICK, t)); chal(p, 6000); tick(p); snap(p, f'3_party_{k}')
    for k in range(18):
        time.sleep(5); tick(p); snap(p, f'4_party_t{k:02d}')
    NET.close()
