import time
import sys
sys.path.insert(0, '/home/baspring/.claude/skills/efficiency')
import chrome_tuned
from playwright.sync_api import sync_playwright
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
with sync_playwright() as pw:
    b = chrome_tuned.launch(pw, headless=True)
    p = b.new_page(); reqs = []; p.on('request', lambda r: reqs.append(r.url) if 'krillion' in r.url or 'challenges.cloudflare' in r.url else None)
    p.goto('https://krillion.io/unlimited/classic', wait_until='domcontentloaded')
    try: p.wait_for_selector('button:has-text("BEGIN"), button:has-text("DIVE"), button:has-text("START"), button:has-text("PLAY"), a:has-text("BEGIN"), a:has-text("DIVE"), a:has-text("START"), a:has-text("PLAY")', timeout=5000)
    except Exception: pass
    print('begin', p.evaluate(CLICK, 'BEGIN|DIVE|START|PLAY'))
    try: p.wait_for_function("() => document.body.innerText.includes('PROMPT')", timeout=10000)
    except Exception: pass
    t = p.evaluate('() => document.body.innerText'); i = t.find('PROMPT')
    print(repr(t[:600] if i < 0 else t[i:i + 500]))
    print('turnstile', any('challenges.cloudflare' in u for u in reqs), sorted({u.split('?')[0] for u in reqs if '/api' in u or 'party.' in u})[:15])
