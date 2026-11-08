# Checks whether krillion.io's solo Unlimited Classic mode asks for a bot check (Turnstile) before a dive; answers nothing.
import time
from playwright.sync_api import sync_playwright
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    p = b.new_page(); reqs = []; p.on('request', lambda r: reqs.append(r.url) if 'krillion' in r.url or 'challenges.cloudflare' in r.url else None)
    p.goto('https://krillion.io/unlimited/classic', wait_until='domcontentloaded'); time.sleep(5)
    print('begin', p.evaluate(CLICK, 'BEGIN|DIVE|START|PLAY')); time.sleep(10)
    t = p.evaluate('() => document.body.innerText'); i = t.find('PROMPT')
    print(repr(t[:600] if i < 0 else t[i:i + 500]))
    print('turnstile', any('challenges.cloudflare' in u for u in reqs), sorted({u.split('?')[0] for u in reqs if '/api' in u or 'party.' in u})[:15])
