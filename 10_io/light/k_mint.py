# Mints krillion.io Puffer Party guests for the light client (k_light.py): for each of COUNT new guests, a fresh Chrome context opens
# krillion.io/party, asks /api/party/token, and when the site asks for its Cloudflare check (403 party-verification) renders the
# check with the site's key, clicks it, and posts the result. The guest's cookies go to io/light/guests/<guestId>.json; a guest's
# verification lasts about 12 hours (the token's h field). Usage: k_mint.py COUNT
import json, os, sys, time
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.expanduser('~/.claude/skills/efficiency'))
import backoff
H = '/home/baspring/projects/independent/krillion/io/light/'
os.makedirs(H + 'guests', exist_ok=True)
COUNT = int(sys.argv[1]) if len(sys.argv) > 1 else 1
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
ASK = '''async () => { const r = await fetch('/api/party/token', {cache: 'no-store', credentials: 'same-origin'}); return {status: r.status, data: await r.json().catch(() => null)}; }'''
RENDER = '''async (siteKey) => { await new Promise((ok, no) => { if (window.turnstile) return ok(); const s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'; s.onload = ok; s.onerror = no; document.head.append(s); });
  const d = document.createElement('div'); d.id = 'mintbox'; d.style.cssText = 'position:fixed;top:20px;left:20px;z-index:99999'; document.body.append(d);
  window.__mint = null; window.turnstile.render('#mintbox', {sitekey: siteKey, callback: t => { window.__mint = t; }}); return true; }'''
POST = '''async (tok) => { const r = await fetch('/api/party/token', {method: 'POST', cache: 'no-store', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({captchaToken: tok})}); return {status: r.status, data: await r.json().catch(() => null)}; }'''
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=False, args=['--disable-blink-features=AutomationControlled'])
    made = 0
    for k in range(COUNT * 3):
        if made >= COUNT: break
        backoff.paced('krill_light_mint', 5)
        ctx = b.new_context(viewport={'width': 1200, 'height': 900}); p = ctx.new_page()
        try:
            p.goto('https://krillion.io/party', wait_until='domcontentloaded')
            try: p.wait_for_load_state('load', timeout=3000)
            except Exception: pass
            r = p.evaluate(ASK)
            if r['status'] == 403 and (r['data'] or {}).get('siteKey'):
                p.evaluate(RENDER, r['data']['siteKey'])
                for _ in range(60):
                    p.wait_for_timeout(1000)
                    for f in p.frames:
                        if 'challenges.cloudflare.com' in f.url:
                            try: f.locator('input[type=checkbox], label, body').first.click(timeout=1500)
                            except Exception: pass
                    tok = p.evaluate('() => window.__mint')
                    if tok: break
                if not tok: log('no check token'); ctx.close(); backoff.result('krill_light_mint', False, refused=True); continue
                r = p.evaluate(POST, tok)
            if r['status'] == 200 and (r['data'] or {}).get('token'):
                g = json.loads(__import__('base64').urlsafe_b64decode(r['data']['token'].split('.')[1] + '==')).get('g')
                json.dump({'guest': g, 'cookies': ctx.cookies(), 'token': r['data'], 'ua': p.evaluate('navigator.userAgent'), 'made': time.time()}, open(H + f'guests/{g}.json', 'w'))
                made += 1; log('guest', g[:12], 'token until', r['data'].get('exp')); backoff.result('krill_light_mint', True)
            else: log('token refused', r['status'], str(r['data'])[:120]); backoff.result('krill_light_mint', False, refused=True)
        except Exception as e: log('mint failed', str(e)[:120]); backoff.result('krill_light_mint', False, refused=True)
        ctx.close()
    b.close()
log('made', made, 'guests')
