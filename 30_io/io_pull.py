# Pulls krillion.io's free answer sheets: today's daily (prompts and reveal), and each pack's games (Unlimited classic, geography,
# lexicon, movies, sports) from game 1 until the first locked (402) or missing game. Raw answers go to io/raw/<kind>/<game>.json;
# io/io_bank.jsonl gets one line a prompt: {id, site, kind, game, text, answers: [[tier, answer, score]]}, rebuilt from every raw file.
import json, os, time, glob, sys
from curl_cffi import requests
D = '/home/baspring/projects/independent/krillion/30_io/'
S = requests.Session(impersonate='chrome'); S.headers.update({'referer': 'https://krillion.io/'})
TIER = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0}
def get(u):
    for k in range(4):
        r = S.get('https://krillion.io' + u, timeout=30)
        if r.status_code == 429: time.sleep(10 * (k + 1)); continue
        return r
    return r
def save(kind, game, obj):
    os.makedirs(D + f'raw/{kind}', exist_ok=True); json.dump(obj, open(D + f'raw/{kind}/{game}.json', 'w'), ensure_ascii=False)
# today's daily: the reveal is public on its own day only, and archive days are locked
t = get('/api/today').json(); r = get(f"/api/reveal?date={t['date']}")
if r.status_code == 200: save('daily', t['date'], {'today': t, 'reveal': r.json()}); print('daily', t['date'], 'day', t['dayNumber'])
else: print('daily reveal', r.status_code, r.text[:100])
for kind, base in [('unlimited', '/api/unlimited'), ('geography', '/api/packs/geography'), ('lexicon', '/api/packs/lexicon'),
                   ('movies', '/api/packs/movies'), ('sports', '/api/packs/sports')]:
    n = 0
    for g in range(1, 400):
        if os.path.exists(D + f'raw/{kind}/{g}.json'): n += 1; continue
        r = get(f'{base}/{g}/reveal')
        if r.status_code != 200: print(kind, 'stops at game', g, r.status_code, r.text[:60]); break
        save(kind, g, r.json()); n += 1; time.sleep(1)
    print(kind, n, 'games held')
out = open(D + 'io_bank.jsonl.t', 'w'); np = na = 0
for f in sorted(glob.glob(D + 'raw/*/*.json')):
    kind, game = f.split('/')[-2], f.split('/')[-1][:-5]; d = json.load(open(f))
    rounds = d['reveal']['prompts'] if kind == 'daily' else d['rounds']
    for i, rd in enumerate(rounds):
        a = [[TIER.get(x['tier'], -1), x['answer'], x.get('score')] for x in rd.get('answers', [])]
        out.write(json.dumps({'id': f'io:{kind}:{game}:{rd.get("id") or rd.get("round") or i}', 'site': 'krillion.io', 'kind': kind, 'game': game,
                              'text': rd['text'], 'answers': a}, ensure_ascii=False) + '\n'); np += 1; na += len(a)
out.close(); os.replace(D + 'io_bank.jsonl.t', D + 'io_bank.jsonl'); print('io_bank', np, 'prompts', na, 'answers')
