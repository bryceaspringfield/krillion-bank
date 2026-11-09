# Second exploration of krillion.io's Puffer Party: reads How to play, clicks Quick Play (unrated), and records the page text every 3 s
# and every websocket frame for 4 minutes, answering nothing, to learn a round's flow and what the game reveals.
import time, json
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/40_multi/kio_explore/'
CLICK = '''re => { const b = [...document.querySelectorAll('button, a')].find(b => b.offsetParent && new RegExp(re, 'i').test(b.innerText.trim())); if (b) b.click(); return b ? b.innerText.trim().slice(0, 60) : null; }'''
frames = []
def ws(w):
    frames.append(['open', w.url[:200], time.time()])
    w.on('framereceived', lambda f: frames.append(['in', (f if isinstance(f, str) else str(f))[:3000], time.time()]))
    w.on('framesent', lambda f: frames.append(['out', (f if isinstance(f, str) else str(f))[:1000], time.time()]))
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path='/home/baspring/opt/chrome/opt/google/chrome/chrome', headless=True)
    p = b.new_page(viewport={'width': 1400, 'height': 1000}); p.on('websocket', ws)
    p.goto('https://krillion.io/party', wait_until='domcontentloaded'); time.sleep(5)
    p.evaluate(CLICK, '^HOW TO PLAY$'); time.sleep(2); open(D + '4_howto.txt', 'w').write(p.evaluate('() => document.body.innerText'))
    p.keyboard.press('Escape'); time.sleep(1)
    print('inputs', p.evaluate("() => [...document.querySelectorAll('input')].filter(i => i.offsetParent).map(i => [i.type, i.placeholder, i.maxLength, i.value])"), flush=True)
    print('name', p.evaluate('''n => { const i = [...document.querySelectorAll('input')].find(i => i.offsetParent && (i.type === 'text' || !i.type)); if (!i) return null;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, n); i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); return i.value; }''', 'krill bot'), flush=True)
    time.sleep(1)
    print('quick', p.evaluate(CLICK, '^QUICK PLAY'), flush=True); time.sleep(2)
    print('play', p.evaluate(CLICK, '^PLAY NOW$'), flush=True)
    last = ''
    for i in range(80):
        time.sleep(3); t = p.evaluate('() => document.body.innerText')
        if t != last: open(D + f'5_t{i:02d}.txt', 'w').write(t); last = t
        if i in (5, 20, 40): p.screenshot(path=D + f'5_t{i:02d}.png')
    json.dump(frames, open(D + 'frames.json', 'w'))
    print('done', p.url, len(frames), 'frames', flush=True)
