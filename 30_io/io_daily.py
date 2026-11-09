# Plays krillion.io's daily dive once a day in its own profile (io/profile_daily), typing each prompt's One in a Krillion answer from the
# day's answer sheet (io/raw/daily/<date>.json, pulled first by io_pull.py), and records the day in io/daily_played.tsv.
import json, os, time, subprocess
from playwright.sync_api import sync_playwright
from io_common import H, CLICK, launch, tick, key
t = json.loads(subprocess.run(['curl', '-s', 'https://krillion.io/api/today'], capture_output=True, text=True).stdout)
done = H + '30_io/daily_played.tsv'
if os.path.exists(done) and any(l.startswith(t['date']) for l in open(done)): print('already played', t['date']); raise SystemExit
f = H + f"30_io/raw/daily/{t['date']}.json"
if not os.path.exists(f): subprocess.run(['/home/baspring/.conda/envs/followup/bin/python', H + '30_io/io_pull.py'])
day = json.load(open(f))
BEST = {key(p['text']): [a['answer'] for a in p['answers'] if a['tier'] == 'krillion'] + [a['answer'] for a in p['answers'] if a['tier'] == 'deepcut'][:5] for p in day['reveal']['prompts']}
INP = '''() => [...document.querySelectorAll('input, textarea')].filter(i => i.getClientRects().length && !i.disabled && !/say something/i.test(i.placeholder || '')).length'''
with sync_playwright() as pw:
    ctx, p = launch(pw, 'profile_daily')
    p.goto('https://krillion.io/', wait_until='domcontentloaded'); time.sleep(5); tick(p)
    print('begin', p.evaluate(CLICK, 'BEGIN DESCENT'), flush=True); time.sleep(3)
    typed, score = {}, None
    for k in range(400):
        txt = p.evaluate('() => document.body.innerText')
        q = next((x for x in txt.split('\n') if key(x) in BEST), None)
        if q and p.evaluate(INP):
            n = typed.get(key(q), 0)
            if n < len(BEST[key(q)]) and n < 3:
                a = BEST[key(q)][n]; inp = p.locator('input:visible, textarea:visible').first
                inp.fill(a); inp.press('Enter'); typed[key(q)] = n + 1; print('typed', q, '|', a, flush=True); time.sleep(2.5); continue
        else:
            for b in ['^NEXT', '^CONTINUE', '^DIVE ', 'DESCEND', '^▼']:
                if p.evaluate(CLICK, b): break
        if len(typed) == 7 and not q and k > 20: break
        time.sleep(0.7)
    time.sleep(4); end = p.evaluate('() => document.body.innerText'); open(H + '30_io/daily_end.txt', 'w').write(end)
    p.screenshot(path=H + '30_io/daily_end.png'); print(end[:600], flush=True)
    open(done, 'a').write(f"{t['date']}\t{len(typed)} prompts typed\n"); ctx.close()
