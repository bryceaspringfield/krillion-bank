# Rate probe: deals and answer scoring at rising concurrency, no pauses; prints requests a second, status codes, and latency per level.
import collections, statistics, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from curl_cffi import requests
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
API = 'https://playdaily.org/api/krillion/'
tl = threading.local()
def sess():
    if not hasattr(tl, 's'): tl.s = requests.Session(impersonate='chrome')
    return tl.s
def deal():
    t = time.time(); r = sess().post(API + 'deal', json={'mode': 'classic', 'recent': []}, headers=H, timeout=30)
    return r.status_code, time.time() - t, (r.json() if r.status_code == 200 else None)
d = deal()[2]; pid = d['prompts'][0]['id']; tk = d['tickets'][pid]
def answer():
    t = time.time(); r = sess().post(API + 'answer', json={'promptId': pid, 'ticket': tk, 'answer': 'zqxjv'}, headers=H, timeout=30)
    return r.status_code, time.time() - t, None
for name, fn in (('deal', deal), ('answer', answer)):
    for c in map(int, sys.argv[1:]):
        res = []; stop = time.time() + 20
        def loop():
            while time.time() < stop:
                try: res.append(fn()[:2])
                except Exception as e: res.append((type(e).__name__, 0))
        with ThreadPoolExecutor(c) as ex:
            for _ in range(c): ex.submit(loop)
        codes = collections.Counter(r[0] for r in res); lat = [r[1] for r in res if r[0] == 200]
        print(f'{name} conc {c}: {len(res)/20:.1f}/s codes {dict(codes)} median latency {statistics.median(lat) if lat else 0:.2f}s', flush=True)
        if any(k != 200 for k in codes): break
        time.sleep(5)
