# The paced answer test, run under the site's rate limit (429 with Retry-After since 2026-11-03 23:50 ET).
# Prompts: the first 100 distinct classic prompts the game deals (a random sample by the game's own dealing), fixed in paced/sample.json.
# Answers: the 500 answers not yet swept (sweep/done_*.txt) which the most prompts list in the bank, ranked by that count.
# Every answer is scored on every sample prompt, one request at a time; the gap starts at 5 s and adapts: Retry-After (or 2 s) and a
# gap 1.5 times longer after a 429, 0.9 times after 50 clean answers, never under 1 s. Results, misses included: paced/results.tsv
# (prompt id, answer, tier, points), resumed on restart.  Usage: k_paced.py [N_PROMPTS] [N_ANSWERS]
import glob, json, os, re, sys, time
from curl_cffi import requests
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
P = D + 'paced/'; os.makedirs(P, exist_ok=True)
NP = int(sys.argv[1]) if len(sys.argv) > 1 else 100
NA = int(sys.argv[2]) if len(sys.argv) > 2 else 500
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
API = 'https://playdaily.org/api/krillion/'
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
s = requests.Session(impersonate='chrome')
gap, clean = 5.0, 0
def call(method, url, **kw):
    # one request at the current gap; waits out a 429 and slows down
    global gap, clean
    while True:
        time.sleep(gap)
        try:
            r = s.request(method, url, headers=H, timeout=30, **kw)
        except Exception as e:
            print('network error', e, flush=True); time.sleep(30); continue
        if r.status_code == 429:
            ra = float(r.headers.get('retry-after') or 2)
            gap = min(120, gap * 1.5); clean = 0
            print(f'429, waiting {ra:.0f} s, gap now {gap:.1f} s', flush=True); time.sleep(ra); continue
        clean += 1
        if clean >= 50: gap = max(1.0, gap * 0.9); clean = 0
        return r

def deal():
    r = call('POST', API + 'deal', json={'mode': 'classic', 'recent': []})
    d = r.json(); return {p['id']: (p['text'], d['tickets'][p['id']]) for p in d['prompts']}

SF = P + 'sample.json'
if os.path.exists(SF):
    sample = json.load(open(SF))
else:
    sample = {}
    while len(sample) < NP:
        for pid, (text, t) in deal().items():
            if len(sample) < NP: sample.setdefault(pid, {'text': text, 'ticket': t})
    json.dump(sample, open(SF, 'w'), ensure_ascii=False)
print(len(sample), 'sample prompts', flush=True)

# answers: listed for the most prompts in the classic bank, skipping those the full sweep finished
listed, spell = {}, {}
for f in ['bank.jsonl', 'bank2.jsonl', 'bank3.jsonl', 'bank4.jsonl']:
    for l in open(D + f):
        r = json.loads(l)
        for t, a in r['answers'] or []:
            k = key(a)
            if k: listed.setdefault(k, set()).add(r['id']); spell.setdefault(k, a)
swept = set()
for f in glob.glob(D + 'sweep/done_*.txt'):
    swept |= {key(x) for x in open(f).read().split('\n') if x}
ranked = sorted((k for k in listed if k not in swept), key=lambda k: (-len(listed[k]), k))[:NA]
answers = [spell[k] for k in ranked]
json.dump(answers, open(P + 'answers.json', 'w'), ensure_ascii=False)
print(len(answers), 'answers; most listed:', answers[:5], len(listed[ranked[0]]), 'prompts', flush=True)

RF = P + 'results.tsv'
done = set()
if os.path.exists(RF):
    for l in open(RF):
        x = l.rstrip('\n').split('\t'); done.add((x[0], x[1]))
out = open(RF, 'a'); n = len(done); total = len(sample) * len(answers); t0 = time.time(); n0 = n
for a in answers:
    for pid, v in sample.items():
        if (pid, a) in done: continue
        while True:
            r = call('POST', API + 'answer', json={'promptId': pid, 'ticket': v['ticket'], 'answer': a})
            if r.status_code == 200: break
            print('ticket refused', r.status_code, r.text[:80], 'dealing until the prompt returns', flush=True)
            while True:
                d = deal()
                if pid in d: v['ticket'] = d[pid][1]; json.dump(sample, open(SF, 'w'), ensure_ascii=False); break
        j = r.json()
        out.write(f"{pid}\t{a}\t{j.get('tier', '')}\t{j.get('points', 0)}\n"); out.flush(); n += 1
        if n % 100 == 0:
            rate = (n - n0) / (time.time() - t0)
            print(f'{n}/{total} scored, gap {gap:.1f} s, {rate:.2f} a second, ETA {(total - n) / rate / 3600:.1f} h', flush=True)
print('done', n, flush=True)
