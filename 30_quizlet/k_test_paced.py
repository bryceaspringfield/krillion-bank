import glob, json, os, random, sys, time
sys.path.insert(0, os.path.expanduser('~/.claude/skills/efficiency'))
import backoff
from curl_cffi import requests
D = '/home/baspring/projects/independent/krillion/30_quizlet/'
NEW = ["Kirk's Dik-Dik", "Ys"]
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
API = 'https://playdaily.org/api/krillion/'
bank, deep = {}, set()
for f in sorted(glob.glob(D + 'bank*.jsonl')):
    for l in open(f):
        r = json.loads(l); bank[r['id']] = r['text']
        if f.endswith('bank5.jsonl'): deep.add(r['id'])
done = set()
for f in [D + 'assfish.jsonl', D + 'assfish2.jsonl']:
    try:
        for l in open(f):
            v = json.loads(l)
            got = {x['answer'] for x in v.get('results', []) if 'tier' in x}
            if all(a in got for a in NEW): done.add(v['id'])
    except FileNotFoundError: pass
todo = set(bank) - done
print(len(todo), 'prompts to test of', len(bank), flush=True)
s = requests.Session(impersonate='chrome')
sent, t0 = 0, time.time()
def post(url, body):
    global sent
    while True:
        backoff.paced('playdaily_krillion')
        try: r = s.post(url, json=body, headers=H, timeout=30)
        except Exception: backoff.wait('playdaily_krillion'); continue
        sent += 1
        if r.status_code == 429:
            ra = float(r.headers.get('retry-after', 2))
            p = backoff.fail('playdaily_krillion', lo=ra)
            time.sleep(max(p, ra)); continue
        backoff.ok('playdaily_krillion')
        backoff.result('playdaily_krillion', r.status_code == 200)
        return r
out = open(D + 'assfish2.jsonl', 'a')
while todo:
    d_left = len(todo & deep); c_left = len(todo - deep)
    endless = random.random() < d_left / (d_left + c_left)
    if endless:
        r = post(API + 'deal', {'mode': 'endless', 'depth': random.randint(60000, 260000), 'recent': []})
        d = r.json(); ps = [(d['prompt'], d['ticket'])] if d.get('prompt') else []
    else:
        r = post(API + 'deal', {'mode': 'classic', 'recent': []})
        d = r.json(); ps = [(p, d['tickets'][p['id']]) for p in d.get('prompts', [])]
    for p, tk in ps:
        if p['id'] not in todo: continue
        res = []
        for a in NEW:
            r = post(API + 'answer', {'promptId': p['id'], 'ticket': tk, 'answer': a})
            if r.status_code == 200: res.append({'answer': a, **r.json()})
        ok = len(res) == len(NEW)
        out.write(json.dumps({'id': p['id'], 'text': p['text'], 'all': ok, 'results': res}, ensure_ascii=False) + '\n'); out.flush()
        if ok: todo.discard(p['id'])
        hits = [x['answer'] + ' ' + x.get('tier', '') for x in res if x.get('accepted')]
        print(f"{len(bank) - len(todo)}/{len(bank)} gap {backoff.gap('playdaily_krillion'):.2f}s {sent / (time.time() - t0):.2f} req/s | {p['text']} | {hits}", flush=True)
print('done', flush=True)
