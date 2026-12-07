import random, os, glob, json, re, sys, threading, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests

W, out, vout = int(sys.argv[1]), sys.argv[2], sys.argv[3]
SN, SMAX = int(os.environ.get('STOP_N', 100)), int(os.environ.get('STOP_MAX', 2))
D = '/home/baspring/projects/independent/krillion/30_quizlet/'
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
API = 'https://playdaily.org/api/krillion/'
lock = threading.Lock()
seen, scored = set(), set()
for f in glob.glob(D + 'bank*.jsonl'):
    for l in open(f):
        seen.add(json.loads(l)['id'])
TEST = ["Kirk's Hairy Assfish", "Kirk's assfish", "assfish", "Kirk's Dik-Dik", "Ys"]
_N = json.load(open('/home/baspring/projects/independent/krillion/30_quizlet/names_test.json')); TEST = TEST + _N['names']
tested = set()
try:
    for l in open(D + 'assfish.jsonl'):
        v = json.loads(l); tested.add(v['id']) if v.get('all') else None
except FileNotFoundError:
    pass
try:
    for l in open(vout):
        v = json.loads(l); scored.add((v['id'], v['mine'].lower()))
except FileNotFoundError:
    pass

def seeds():
    m = {}
    for f in sorted(glob.glob(D + 'seeds*.txt')):
        for part in re.split(r'\.\s+(?=(?:Name|A) )', open(f).read().strip().rstrip('.')):
            q, a = part.split('; ', 1)
            q = q.replace('(wording may not be exact)', '').strip()
            m.setdefault(q.lower(), set()).add(a.strip())
    for o, n in json.load(open(D + 'krillion_renames.json')).items():
        m.setdefault(n.lower(), set()).update(m.get(o.lower(), set()))
    return m

MODE = os.environ.get('MODE', 'classic')
DEPTH = tuple(int(x) for x in os.environ.get('DEPTH', '90000,260000').split(','))
history = []
stop = threading.Event()

tl = threading.local()
def sess():
    if not hasattr(tl, 's'):
        tl.s = requests.Session(impersonate='chrome')
    return tl.s

def answers(s, p, ticket):
    s = sess()
    u = f"{API}answers?prompt={p['id']}&ticket={urllib.parse.quote(ticket)}"
    for _ in range(8):
        a = s.get(u, headers=H, timeout=30)
        if a.status_code == 425:
            time.sleep(min(70, a.json().get('wait', 5000) / 1000 + 0.5)); continue
        return a.json().get('answers') if a.status_code == 200 else None

def score(s, p, ticket, mine):
    s = sess()
    for ans in mine:
        if (p['id'], ans.lower()) in scored:
            continue
        r = s.post(API + 'answer', json={'promptId': p['id'], 'ticket': ticket, 'answer': ans}, headers=H, timeout=30)
        if r.status_code != 200:
            continue
        v = {'id': p['id'], 'text': p['text'], 'mine': ans, **r.json()}
        with lock:
            scored.add((p['id'], ans.lower()))
            with open(vout, 'a') as f:
                f.write(json.dumps(v, ensure_ascii=False) + '\n')
        time.sleep(1)

def test(p, ticket):
    s = sess(); res = []
    for ans in TEST:
        for _ in range(3):
            try:
                r = s.post(API + 'answer', json={'promptId': p['id'], 'ticket': ticket, 'answer': ans}, headers=H, timeout=30)
                if r.status_code == 200:
                    res.append({**r.json(), 'sent': ans}); break
            except Exception:
                pass
            time.sleep(5)
        time.sleep(0.2)
    with lock:
        ok = len(res) == len(TEST)
        if not ok:
            tested.discard(p['id'])
        with open(D + 'assfish.jsonl', 'a') as f:
            f.write(json.dumps({'id': p['id'], 'text': p['text'], 'all': ok, 'results': res}, ensure_ascii=False) + '\n')

def fetch(s, p, ticket, k):
    try:
        a = answers(s, p, ticket)
    except Exception as e:
        a = None
    if a is None:
        with lock: seen.discard(p['id'])
        print(k, 'no answers', p['text'], flush=True); return
    with lock, open(out, 'a') as f:
        f.write(json.dumps({**p, 'answers': a, 'got': time.strftime('%Y-%m-%d %H:%M')}, ensure_ascii=False) + '\n')

pool = ThreadPoolExecutor(int(os.environ.get('POOL', 128)))

def worker(k):
    s = requests.Session(impersonate='chrome')
    while not stop.is_set():
        try:
            if MODE == 'endless':
                r = s.post(API + 'deal', json={'mode': 'endless', 'depth': random.randint(*DEPTH), 'recent': []}, headers=H, timeout=30)
            else:
                r = s.post(API + 'deal', json={'mode': 'classic', 'recent': []}, headers=H, timeout=30)
        except Exception as e:
            print(k, 'deal error', e, flush=True); time.sleep(30); continue
        if r.status_code != 200:
            print(k, 'deal', r.status_code, r.text[:150], flush=True); time.sleep(60); continue
        d = r.json(); mine = seeds()
        if MODE == 'endless':
            d = {'prompts': [d['prompt']] if d.get('prompt') else [], 'tickets': {d['prompt']['id']: d['ticket']} if d.get('prompt') else {}}
        with lock:
            new = [p for p in d['prompts'] if p['id'] not in seen]
            seen.update(p['id'] for p in new)
        for p in new:
            pool.submit(fetch, s, p, d['tickets'][p['id']], k)
        for p in d['prompts']:
            if p['id'] not in tested:
                with lock: tested.add(p['id'])
                pool.submit(test, p, d['tickets'][p['id']])
            if p['text'].lower() in mine:
                pool.submit(score, s, p, d['tickets'][p['id']], sorted(mine[p['text'].lower()]))
        with lock:
            history.append((time.strftime('%H:%M:%S'), len(new)))
            n = len(history); tot = len(seen)
            left = len(seen - tested)
            print(k, 'deal', n, 'new', len(new), 'bank', tot, 'untested', left, flush=True)
            if n >= 3 and all(c == 0 for _, c in history[-3:]):
                print('note: 3 deals in a row with no new prompt, bank', tot, flush=True)
            if n >= SN and sum(c for _, c in history[-SN:]) <= SMAX and left == 0:
                print(f'STOP: the last {SN} deals brought', sum(c for _, c in history[-SN:]), 'new prompts, bank', tot, flush=True); stop.set()
        time.sleep(float(os.environ.get('PAUSE', 0)))

ts = [threading.Thread(target=worker, args=(k,)) for k in range(W)]
for t in ts:
    t.start(); time.sleep(3)
for t in ts:
    t.join()
pool.shutdown(wait=True)
