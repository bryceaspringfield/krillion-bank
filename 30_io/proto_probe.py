# Records how krillion.io's Puffer Party page talks to the game server, for the light client: every request to party.krillion.io and
# krillion.io/api (method, URL, headers, body, reply), every websocket and its frames sent and received, from page load through joining a
# public room by code, one answer typed on the bot's turn, and leaving. Writes io/proto/net.jsonl.
import json, os, re, sys, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, '/home/baspring/projects/independent/krillion/30_io'); from io_common import H, CLICK, launch, tick
O = H + '30_io/proto/'; os.makedirs(O, exist_ok=True); LOG = open(O + 'net.jsonl', 'w')
def rec(**k): k['t'] = round(time.time(), 2); LOG.write(json.dumps(k, ensure_ascii=False)[:30000] + '\n'); LOG.flush()
with sync_playwright() as pw:
    ctx, p = launch(pw, 'profile_proto')
    def req(r):
        if 'party.krillion.io' in r.url or '/api/' in r.url:
            rec(kind='req', method=r.method, url=r.url, headers={k: v for k, v in r.headers.items() if k.lower() not in ('cookie',)}, body=r.post_data)
    def resp(r):
        if 'party.krillion.io' in r.url or '/api/' in r.url:
            try: b = r.text()
            except Exception: b = None
            rec(kind='resp', status=r.status, url=r.url, body=b, headers=dict(r.headers))
    p.on('request', req); p.on('response', resp)
    def ws(w):
        rec(kind='ws', url=w.url)
        w.on('framesent', lambda f: rec(kind='sent', url=w.url, body=f if isinstance(f, str) else repr(f)[:2000]))
        w.on('framereceived', lambda f: rec(kind='recv', url=w.url, body=f if isinstance(f, str) else repr(f)[:2000]))
    p.on('websocket', ws)
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(6)
    p.locator('input[placeholder="what the ring calls you"]').fill('probe')
    rooms = p.evaluate('''async () => { const r = await fetch('https://party.krillion.io/rooms'); return (await r.json()).rooms; }''')
    pick = next(x for x in sorted(rooms, key=lambda x: -x['players']) if x['players'] < x['maxPlayers'] and x['phase'] == 'lobby')
    print('joining', pick, flush=True)
    for x in p.locator('input:visible').all():
        rec(kind='note', body='input ' + str(x.get_attribute('placeholder')) + ' maxlength ' + str(x.get_attribute('maxlength')))
    code_box = [x for x in p.locator('input:visible').all() if (x.get_attribute('maxlength') or '') in ('4', '6') or 'code' in (x.get_attribute('placeholder') or '').lower() or (x.get_attribute('aria-label') or '').lower().find('code') >= 0]
    code_box[0].fill(pick['code']); print('click', p.evaluate(CLICK, '^JOIN$'), flush=True)
    json.dump(ctx.cookies(), open(O + 'cookies.json', 'w'))
    end = time.time() + 300; typed = 0; clicked = 0
    BTN = '''() => [...document.querySelectorAll('button, a, [role=button]')].filter(b => b.getClientRects().length).map(b => b.innerText.trim().replace(/\\s+/g, ' ').slice(0, 40)).filter(Boolean)'''
    while time.time() < end:
        tick(p); p.wait_for_timeout(1000)
        if clicked < 6 and int(time.time()) % 10 == 0:
            bs = p.evaluate(BTN); rec(kind='note', body='buttons ' + ' | '.join(bs[:25]))
            hit = p.evaluate(CLICK, "^(READY|I'M READY|IM READY|PLAY|PLAY NEXT|JOIN NEXT|JOIN GAME|NEXT GAME|COUNT ME IN|READY UP)")
            if hit: clicked += 1; rec(kind='note', body='clicked ' + hit)
        box = [x for x in p.locator('input:visible:enabled, textarea:visible:enabled').all() if not re.search('say something|ring calls|code', (x.get_attribute('placeholder') or '').lower()) and (x.get_attribute('maxlength') or '') != '4']
        # the guest token: does a plain GET renew it once the captcha is done?
        if int(time.time()) % 60 == 0: rec(kind='note', body='token GET ' + str(p.evaluate("async () => { const r = await fetch('/api/party/token'); return r.status + ' ' + (await r.text()).slice(0, 160); }")))
        if False:
            try: box[0].fill('assfish'); box[0].press('Enter'); typed += 1; rec(kind='note', body='typed assfish'); p.wait_for_timeout(2000)
            except Exception: pass
    print('leave', p.evaluate(CLICK, '^LEAVE'), flush=True); p.wait_for_timeout(4000); ctx.close()
