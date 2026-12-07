import time, json
import sys
sys.path.insert(0, '/home/baspring/.claude/skills/efficiency')
import chrome_tuned
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/20_playdaily/explore/'
import os; os.makedirs(D, exist_ok=True)
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
def snap(p, name):
    p.screenshot(path=D + name + '.png')
    open(D + name + '.txt', 'w').write(p.evaluate('() => document.body.innerText'))
    open(D + name + '.buttons.json', 'w').write(json.dumps(p.evaluate("() => [...document.querySelectorAll('button, a')].filter(b => b.offsetParent).map(b => b.innerText.trim().slice(0, 60))")))
with sync_playwright() as pw:
    b = chrome_tuned.launch(pw, headless=True)
    p = b.new_page(viewport={'width': 1400, 'height': 1000})
    p.goto('https://playdaily.org/krillion', wait_until='domcontentloaded'); time.sleep(4); snap(p, '0_home')
    print('click', p.evaluate(CLICK, '^PLAY MULTIPLAYER')); time.sleep(5); snap(p, '1_lobby')
    print('url', p.url)
    print('join', p.evaluate(CLICK, '^OPEN WATER\\n')); time.sleep(6); snap(p, '2_room')
    for i in range(36):
        time.sleep(5); snap(p, f'3_t{i:02d}')
    print('done', p.url)
