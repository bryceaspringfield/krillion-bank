# Opens playdaily.org/krillion, lists its buttons, and clicks into each mode whose button names Blitz, Duel, race, or krillocity; saves
# each step's text, screenshot, and every /api/krillion request and response and websocket frame to multi/explore_modes/.
import json, os, re, sys, time
from playwright.sync_api import sync_playwright
O = '/home/baspring/projects/independent/krillion/40_multi/explore_modes/'
LOG = open(O + 'net.jsonl', 'w')
def rec(kind, url, body): LOG.write(json.dumps({'t': time.strftime('%H:%M:%S'), 'kind': kind, 'url': url, 'body': (body or '')[:20000]}) + '\n'); LOG.flush()
BTN = '''() => [...document.querySelectorAll('button, a, [role=button]')].filter(b => b.getClientRects().length).map(b => b.innerText.trim().replace(/\\s+/g, ' ').slice(0, 60)).filter(Boolean)'''
CLICK = '''re => { const b = [...document.querySelectorAll('button, a, [role=button]')].find(b => b.getClientRects().length && !b.disabled && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    def run(name, steps):
        ctx = b.new_context(viewport={'width': 1400, 'height': 1000}); p = ctx.new_page()
        p.on('request', lambda r: '/api/krillion' in r.url and rec('req', r.url, r.post_data))
        def resp(r):
            if '/api/krillion' in r.url:
                try: rec('resp', r.url, r.text())
                except Exception: pass
        p.on('response', resp)
        p.on('websocket', lambda ws: (rec('ws', ws.url, ''), ws.on('framereceived', lambda f: rec('frame', ws.url, f if isinstance(f, str) else f.decode('utf-8', 'replace')))))
        p.goto('https://playdaily.org/krillion', wait_until='domcontentloaded'); p.wait_for_timeout(5000)
        for i, st in enumerate(steps):
            if st: print(name, i, 'click', st, '->', p.evaluate(CLICK, st), flush=True)
            p.wait_for_timeout(6000)
            open(O + f'{name}_{i}.txt', 'w').write(p.evaluate('() => document.body.innerText')); p.screenshot(path=O + f'{name}_{i}.png')
            print(name, i, 'buttons', p.evaluate(BTN), flush=True)
        for k in range(int(os.environ.get('WATCH', 12))):  # watch the mode run: click a start or ready button if one shows, and type a few answers into a live input
            p.evaluate(CLICK, '^(START|READY|GO|FIND|QUEUE|RACE|JOIN|NEXT|CONTINUE)')
            for w in ['apple', 'dog', 'red', 'paris', 'john']:
                try:
                    i = p.locator('input:visible:enabled').first
                    if i.count(): i.fill(w); i.press('Enter'); p.wait_for_timeout(400)
                except Exception: pass
            p.wait_for_timeout(5000)
            if k % 4 == 0: open(O + f'{name}_w{k}.txt', 'w').write(p.evaluate('() => document.body.innerText')); p.screenshot(path=O + f'{name}_w{k}.png')
        open(O + f'{name}_end.txt', 'w').write(p.evaluate('() => document.body.innerText')); p.screenshot(path=O + f'{name}_end.png'); ctx.close()

    run('race', [None, 'PLAY KRILLOCITY', 'PLAY MULTIPLAYER', '^JOIN'])
    run('duel', [None, '1 VS 1', 'FIND A MATCH'])
    b.close()
