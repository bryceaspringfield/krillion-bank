# Deals Krillion Classic games over the site's own API and saves each prompt's answer list (JSON lines).
# Usage: k_collect.py N_GAMES OUT.jsonl   (each game: one deal, then each prompt's answers once the site releases them)
import json, sys, time, urllib.parse
from curl_cffi import requests

n, out = int(sys.argv[1]), sys.argv[2]
s = requests.Session(impersonate='chrome')
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
seen = set()
try:
    for l in open(out):
        seen.add(json.loads(l)['id'])
except FileNotFoundError:
    pass
recent = list(seen)[-50:]
for g in range(n):
    r = s.post('https://playdaily.org/api/krillion/deal', json={'mode': 'classic', 'recent': recent}, headers=H, timeout=20)
    if r.status_code != 200:
        print('deal', r.status_code, r.text[:200], flush=True); time.sleep(60); continue
    d = r.json()
    for p in d['prompts']:
        if p['id'] in seen:
            continue
        u = f"https://playdaily.org/api/krillion/answers?prompt={p['id']}&ticket={urllib.parse.quote(d['tickets'][p['id']])}"
        for _ in range(6):
            a = s.get(u, headers=H, timeout=20)
            if a.status_code == 425:
                time.sleep(min(70, a.json().get('wait', 5000) / 1000 + 0.5)); continue
            break
        if a.status_code != 200:
            print('answers', p['text'], a.status_code, a.text[:150], flush=True); continue
        rec = {**p, 'answers': a.json().get('answers'), 'got': time.strftime('%Y-%m-%d %H:%M')}
        with open(out, 'a') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        seen.add(p['id']); recent = (recent + [p['id']])[-50:]
        print(g, p['text'], len(rec['answers'] or []), flush=True)
