# Exploration of krillion.io in real Chrome on Xvfb: the home page, the daily dive, Unlimited, and Puffer Party (multiplayer); saves each
# page's text, buttons, screenshot, and every API request and websocket the page makes, and clicks a Cloudflare checkbox when one shows.
import time, json, os, re, sys
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/30_io/explore/'
NET = open(D + 'net.tsv', 'w')
def snap(p, name):
    p.screenshot(path=D + name + '.png')
    open(D + name + '.txt', 'w').write(p.evaluate('() => document.body.innerText'))
    open(D + name + '.buttons.json', 'w').write(json.dumps(p.evaluate("() => [...document.querySelectorAll('button, a, input')].filter(b => b.offsetParent).map(b => (b.tagName + ' ' + (b.innerText || b.placeholder || b.getAttribute('aria-label') || b.href || '')).trim().slice(0, 80))")))
    print(name, p.url, repr(p.evaluate('() => document.body.innerText')[:200]), flush=True)
def tick(p):
    for f in p.frames:
        if 'challenges.cloudflare.com' in f.url:
            try: f.locator('input[type=checkbox], label').first.click(timeout=3000); print('clicked turnstile', flush=True)
            except Exception as e: print('turnstile', e, flush=True)
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=False, args=['--disable-blink-features=AutomationControlled'])
    ctx = b.new_context(viewport={'width': 1400, 'height': 1000})
    p = ctx.new_page()
    p.on('request', lambda r: NET.write(f"{time.strftime('%H:%M:%S')}\t{r.method}\t{r.resource_type}\t{r.url[:300]}\t{(r.post_data or '')[:300]}\n") if r.resource_type in ('xhr', 'fetch', 'websocket', 'eventsource', 'document') else None)
    p.on('websocket', lambda ws: (NET.write(f"WS\t{ws.url}\n"), ws.on('framereceived', lambda f: NET.write(f"WSIN\t{str(f)[:400]}\n")), ws.on('framesent', lambda f: NET.write(f"WSOUT\t{str(f)[:400]}\n"))))
    for name, url, act in [('0_home', 'https://krillion.io/', None), ('1_daily', 'https://krillion.io/', 'Daily dive'), ('2_unlimited', 'https://krillion.io/unlimited/classic', None),
                           ('3_party', 'https://krillion.io/party', None), ('4_archive', 'https://krillion.io/archive', None), ('5_packs', 'https://krillion.io/packs', None), ('6_faq', 'https://krillion.io/faq', None)]:
        p.goto(url, wait_until='domcontentloaded'); time.sleep(5); tick(p); time.sleep(3)
        if act: print('click', p.evaluate(CLICK, act)); time.sleep(5); tick(p); time.sleep(2)
        snap(p, name); NET.flush()
    # in the party page, try every visible button that looks like a room or a join
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(6)
    for i, t in enumerate(['Quick|Join|Play|Public|Find|Ranked|Casual|Room']):
        print('party click', p.evaluate(CLICK, t)); time.sleep(8); tick(p); snap(p, f'7_party_{i}')
    for k in range(12):
        time.sleep(5); snap(p, f'8_party_t{k:02d}'); NET.flush()
    NET.close()
