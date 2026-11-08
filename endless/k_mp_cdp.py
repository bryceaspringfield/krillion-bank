# Plays the multiplayer room already open in the Mint's chat Chrome (port 9360) over its debugging port, without focus: on each prompt it
# types the best answer from answers.json, matched exactly or, for a reworded prompt, by the closest bank prompt, and the next one each
# time the game says an answer was not accepted. Log: ~/krillion/mp_log.tsv.  Usage: ~/saas_venv/bin/python k_mp_cdp.py
import json, os, re, subprocess, time, difflib
from playwright.sync_api import sync_playwright
H = os.path.expanduser('~/krillion/')
A = json.load(open(H + 'answers.json'))
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
STOP = set('name a an the of one any example something thing that you can which is in to for with your by on what s whats'.split())
words = lambda x: frozenset(w for w in re.findall(r'[a-z0-9]+', x.lower()) if w not in STOP)
W = {k: words(v['q']) for k, v in A.items()}
LOG = open(H + 'mp_log.tsv', 'a')
def log(*a):
    s = '\t'.join([time.strftime('%H:%M:%S')] + [str(x) for x in a]); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
active = lambda: subprocess.run(['bash', '-c', "xprop -root _NET_ACTIVE_WINDOW | awk '{print $NF}'"], capture_output=True, text=True).stdout.strip()

import sys; sys.path.insert(0, H); from k_match import Matcher
M = Matcher([v['q'] for v in A.values()])
def answers_for(q):
    k, sc = M.best(q, 0.6)
    if k and k in A and A[k]['a']: return [a for a, t in A[k]['a']], A[k]['q'], round(sc, 2)
    k, sc = M.best(q, 0.0)
    return ([a for a, t in A[k]['a']], A[k]['q'], round(sc, 2)) if k and k in A else ([], '', 0)

STATE = '''() => {
  const inp = document.querySelector('input[aria-label="Your answer"]');
  const t = document.body.innerText.split('\\n').map(x => x.trim());
  const i = t.findIndex(x => /^PROMPT \\d+ OF \\d+$/.test(x)); const j = t.indexOf('▼ rarer answers sink deeper ▼');
  const nb = i >= 0 && j > i ? t.slice(i, j).filter(x => x) : [];
  return {inp: !!(inp && inp.offsetParent && !inp.disabled), val: inp ? inp.value : null, prompt: nb.length ? nb[nb.length - 1] : '',
          head: i >= 0 ? t[i] : '', others: (() => { const t = document.body.innerText.split('\\n').map(x => x.trim()); let n = 0;
    for (let i = 0; i < t.length; i++) if (t[i] === 'ANSWERED' && t[i - 1] !== '(you)') n++; return n; })(), st: [...document.querySelectorAll('[role=status]')].map(e => e.innerText.replace(/\\s+/g, ' ').trim()).join(' | ')};
}'''
# each reveal's rows (rank, player, answer, tier, points); player names are dropped when written
# a MutationObserver in the page records each reveal the moment it renders (it shows only briefly) into window.__kr2, keyed by prompt,
# keeping the longest list; the bot drains it with DRAIN
WATCH = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'watch.js')).read()
DRAIN = '''() => { const k = window.__kr2 || {}; const out = {}; const now = Date.now();
  for (const q in k) out[q] = k[q]; window.__kr2 = {}; return out; }'''
RV = open(H + 'mp_reveals.jsonl', 'a')
CLICK = '''re => { const b = [...document.querySelectorAll('button')].find(b => b.offsetParent && new RegExp(re).test(b.innerText.trim())); if (b) b.click(); return !!b; }'''
TYPE = '''a => { const i = document.querySelector('input[aria-label="Your answer"]'); if (!i || i.disabled) return false;
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, a); i.dispatchEvent(new Event('input', {bubbles: true}));
  return true; }'''
with sync_playwright() as pw:
    before = active()
    br = pw.chromium.connect_over_cdp('http://localhost:9360')
    pages = [p for c in br.contexts for p in c.pages if 'playdaily.org/krillion' in p.url]
    page = next((p for p in pages if 'PROMPT' in p.evaluate('() => document.body.innerText') or 'LEAVE' in p.evaluate('() => document.body.innerText')), pages[0] if pages else None)
    if page is None: log('no Krillion tab in the chat Chrome'); raise SystemExit
    log('attached', page.url, 'focus kept' if active() == before else 'focus moved')
    amt = os.path.getmtime(H + 'answers.json')
    t0 = 0.0; cur, todo, sent, idle, hold, lastd = None, [], set(), 0, {}, 0.0
    while True:
        S = page.evaluate(STATE)
        if os.path.getmtime(H + 'answers.json') > amt:
            try: A = json.load(open(H + 'answers.json')); M = Matcher([v['q'] for v in A.values()]); amt = os.path.getmtime(H + 'answers.json'); log('answers reloaded', len(A))
            except Exception: pass
        if time.time() - lastd > 20:
            if page.evaluate(WATCH) == 'installed': log('watcher installed')
            D = page.evaluate(DRAIN); lastd = time.time()
            for q, m in D.items(): hold.setdefault(q, {}).update(m)
            for q in [q for q in hold if q != (cur or ('', ''))[1]]:
                for ans, t, p in [hold[q][k] for k in sorted(hold[q], key=int)]:
                    if t != 'NO CATCH': RV.write(json.dumps({'ts': time.strftime('%Y-%m-%dT%H:%M:%S'), 'room': 'mint', 'prompt': q, 'answer': ans, 'tier': t, 'points': p}) + '\n')
                RV.flush(); log('reveal', q, len(hold[q]), 'rows'); del hold[q]
        if S['prompt'] and (S['head'], S['prompt']) != cur:
            cur = (S['head'], S['prompt']); sent = set(); t0 = time.time()
            todo, match, sc = answers_for(S['prompt'])
            log(S['head'], S['prompt'], 'match', sc, match, 'answers', len(todo))
        if S['prompt'] and S['inp'] and todo and (S['others'] >= 1 or time.time() - t0 > 10):  # wait for another player's answer or 10 s
            a = todo.pop(0); page.evaluate(TYPE, a); time.sleep(0.05); page.evaluate(CLICK, '^DIVE$'); sent.add(a)
            for _ in range(20):
                time.sleep(0.15); S2 = page.evaluate(STATE)
                if not S2['inp'] or f'"{a}" was not accepted' in S2['st']: break
            log('sent', a, 'accepted' if not S2['inp'] else ('refused' if 'not accepted' in S2['st'] else 'pending'), S2['st'][:100])
            if not S2['inp']: todo = []
            continue
        time.sleep(0.3)
