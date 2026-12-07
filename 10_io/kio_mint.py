import json, os, sys, time, glob
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.expanduser('~/.claude/skills/efficiency'))
import backoff
WAIT = float(os.environ.get('WAIT') or (90 if os.environ.get('SLURM_CPUS_ON_NODE', '2') == '1' else 35))
SPOOL = os.environ.get('SPOOL', '/tmp/kr_guests'); BUF = int(os.environ.get('BUF', '4'))
END = time.time() + float(os.environ.get('HOURS', '2.8')) * 3600; PROXY = os.environ.get('PROXY')
os.makedirs(SPOOL, exist_ok=True)
def log(*a): print(time.strftime('%H:%M:%S'), 'mint', *a, flush=True)
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=False,
                           args=['--disable-blink-features=AutomationControlled'] + ([f'--proxy-server={PROXY}'] if PROXY else []))
    made = 0
    while time.time() < END:
        if len(glob.glob(SPOOL + '/guest_*.json')) >= BUF: time.sleep(1); continue
        backoff.paced('krill_mint_guest', 8); ctx = b.new_context(viewport={'width': 1200, 'height': 900}); p = ctx.new_page(); got = None
        try:
            p.goto('https://krillion.io/party', wait_until='domcontentloaded'); t0 = time.time()
            try: p.wait_for_load_state('load', timeout=2500)
            except Exception: pass
            p.evaluate("""async () => {
              const r = await fetch('/api/party/token', {signal: AbortSignal.timeout(20000)}); if (r.ok) return 'already'; const d = await r.json(); window.__kr_site = d.siteKey;
              if (!window.turnstile) await Promise.race([new Promise((_, no) => setTimeout(() => no(new Error('turnstile script 20 s')), 20000)), new Promise(res => { const s = document.createElement('script'); s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js'; s.onload = res; document.head.appendChild(s); })]);
              const div = document.createElement('div'); div.id = 'kr_ts'; document.body.prepend(div);
              window.turnstile.render(div, {sitekey: d.siteKey, action: 'puffer_join', cData: d.guestId, callback: async tok => {
                const q = await fetch('/api/party/token', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({captchaToken: tok})});
                window.__kr_done = q.status; }});
              return 'rendered ' + d.siteKey; }""")
            while time.time() - t0 < WAIT and not got:
                for f in p.frames:
                    if 'challenges.cloudflare.com' in f.url:
                        try: f.locator('input[type=checkbox], label, body').first.click(timeout=1500)
                        except Exception: pass
                p.wait_for_timeout(1500)
                c = {x['name']: x['value'] for x in ctx.cookies() if x['name'].startswith('krillion-party-')}
                if 'krillion-party-verified' in c and 'krillion-party-guest' in c: got = c
            if got:
                t = f'{SPOOL}/.g{time.time_ns()}'; json.dump(got, open(t, 'w')); os.replace(t, f'{SPOOL}/guest_{time.time_ns()}.json'); made += 1; backoff.result('krill_mint_guest', True)
                log('guest', made, 'in', round(time.time() - t0, 1), 's')
            else: log(f'no verified cookie in {WAIT:.0f} s'); backoff.result('krill_mint_guest', False, refused=True)
        except Exception as e: log('error', str(e)[:100]); backoff.result('krill_mint_guest', False, refused=True)
        finally: ctx.close()
    b.close()
