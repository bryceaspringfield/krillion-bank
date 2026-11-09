# Exploration of krillion.io's multiplayer: opens the home page and /party, records the visible text, buttons, links, and every
# request URL (to learn the API), then joins the first public room it can and snapshots the room every 5 s for 3 minutes.
import time, json, os
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/40_multi/kio_explore/'
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
reqs = []
def snap(p, name):
    p.screenshot(path=D + name + '.png')
    open(D + name + '.txt', 'w').write(p.evaluate('() => document.body.innerText'))
    open(D + name + '.buttons.json', 'w').write(json.dumps(p.evaluate("() => [...document.querySelectorAll('button, a')].filter(b => b.offsetParent).map(b => [b.tagName, b.innerText.trim().slice(0, 80), b.getAttribute('href')])")))
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    p = b.new_page(viewport={'width': 1400, 'height': 1000})
    p.on('request', lambda r: reqs.append([r.method, r.url[:200]]))
    p.on('websocket', lambda w: reqs.append(['WS', w.url[:200]]))
    p.goto('https://krillion.io/', wait_until='domcontentloaded'); time.sleep(5); snap(p, '0_home')
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(6); snap(p, '1_party')
    for pat in ['^JOIN', 'PUBLIC', 'QUICK', 'PLAY', 'FIND', 'OPEN']:
        r = p.evaluate(CLICK, pat); print('click', pat, r, flush=True)
        if r: time.sleep(6); snap(p, '2_after_' + pat.strip('^')); break
    for i in range(36):
        time.sleep(5); snap(p, f'3_t{i:02d}')
    json.dump(reqs, open(D + 'requests.json', 'w'))
    print('done', p.url, len(reqs), 'requests', flush=True)
