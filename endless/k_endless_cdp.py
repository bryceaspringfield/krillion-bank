# Plays Krillion Endless in a new window of the Mint's chat Chrome (port 9360), driven over its debugging port, which takes clicks and
# typing without keyboard focus. Opens the window in the background and gives focus back to the window active before.
# For each prompt it types the best answer from answers.json, the next one when the game refuses an answer, and moves on after each result.
# Stops when the dive ends. Log: ~/krillion/endless_log.tsv.  Usage: ~/saas_venv/bin/python k_endless_cdp.py
import json, os, re, subprocess, time
from playwright.sync_api import sync_playwright
H = os.path.expanduser('~/krillion/')
A = json.load(open(H + 'answers.json'))
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
LOG = open(H + 'endless_log.tsv', 'a')
def log(*a):
    s = '\t'.join([time.strftime('%H:%M:%S')] + [str(x) for x in a]); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
active = lambda: subprocess.run(['bash', '-c', "xprop -root _NET_ACTIVE_WINDOW | awk '{print $NF}'"], capture_output=True, text=True).stdout.strip()
STATE = '''() => {
  const vis = e => e && e.offsetParent !== null;
  const btn = re => [...document.querySelectorAll('button')].find(b => vis(b) && re.test(b.innerText.trim()));
  const inp = document.querySelector('input[aria-label="Your answer"]');
  const texts = [...document.querySelectorAll('h1,h2,h3,p,div,span')].filter(e => e.children.length === 0 && vis(e)).map(e => e.innerText.trim()).filter(t => t.length > 6 && t.length < 200);
  const st = [...document.querySelectorAll('[role=status]')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' | ');
  return {inp: !!(inp && vis(inp) && !inp.disabled), val: inp ? inp.value : null, next: !!btn(/^NEXT/), results: !!btn(/^VIEW RESULTS/),
          begin: !!btn(/BEGIN DESCENT/), texts, st, depth: (document.body.innerText.match(/DEPTH\\s+([\\d,.]+\\s?k?m)/) || [])[1] || ''};
}'''
CLICK = '''re => { const b = [...document.querySelectorAll('button')].find(b => b.offsetParent && new RegExp(re).test(b.innerText.trim())); if (b) b.click(); return !!b; }'''
# sets the answer through React's value setter and an input event, then clicks DIVE; a background window never passes Playwright's
# stability wait, since it pauses animation frames
TYPE = '''a => { const i = document.querySelector('input[aria-label="Your answer"]'); if (!i) return false;
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, a); i.dispatchEvent(new Event('input', {bubbles: true}));
  return true; }'''
with sync_playwright() as pw:
    before = active()
    br = pw.chromium.connect_over_cdp('http://localhost:9360')
    ctx = br.contexts[0]
    find = lambda: next((p for c in br.contexts for p in c.pages if 'playdaily.org/krillion' in p.url), None)
    if not find():
        s = br.new_browser_cdp_session()
        s.send('Target.createTarget', {'url': 'https://playdaily.org/krillion', 'newWindow': True, 'background': True})
    for _ in range(120):
        if active() != before: subprocess.run(['xdotool', 'windowactivate', before])  # give focus back at once
        page = find()
        if page: break
        time.sleep(0.25)
    page.wait_for_load_state('domcontentloaded'); time.sleep(2)
    log('window open; focus kept' if active() == before else 'window open; focus moved')
    page.evaluate(CLICK, '^ENDLESS$'); time.sleep(0.3); page.evaluate(CLICK, 'BEGIN DESCENT')
    log('dive started')
    n, last, i = 0, None, 0
    while True:
        S = page.evaluate(STATE)
        if S['results'] or (S['begin'] and n):
            log('dive over', S['depth'], S['st'][:200])
            if S['results']: page.evaluate(CLICK, '^VIEW RESULTS')
            break
        if S['next'] and not S['inp']:
            log('result', S['depth'], S['st'][:200]); page.evaluate(CLICK, '^NEXT'); time.sleep(0.3); continue
        if not S['inp']: time.sleep(0.15); continue
        pr = next((t for t in S['texts'] if key(t) in A), None)
        if pr is None:
            if last != 'unknown': log('unknown prompt', [t for t in S['texts'] if t.lower().startswith('name')][:2]); last = 'unknown'
            time.sleep(0.3); continue
        k = key(pr)
        if k != last: n += 1; last = k; i = 0
        ans = A[k]['a']
        if i >= len(ans): time.sleep(0.3); continue
        a, t = ans[i]; i += 1
        log(n, pr, f'try {i}', a, f'tier {t}')
        page.evaluate(TYPE, a); time.sleep(0.05); page.evaluate(CLICK, '^DIVE$')
        for _ in range(60):  # up to 9 s for the game to judge
            time.sleep(0.15); S2 = page.evaluate(STATE)
            if S2['next'] or S2['results'] or (S2['inp'] and S2['val'] == '') or (S2['st'] != S['st'] and 'efus' in S2['st']): break
    log('end; focus kept' if active() == before else 'end; focus moved')
