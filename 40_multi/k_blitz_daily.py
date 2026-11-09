# Saves Krillocity's daily race prompts (playdaily.org/api/krillion/blitz/daily: 7 slots a day, served for today and yesterday) to
# multi/blitz_daily.jsonl, one line a day and slot: {day, slot, id, text, cat}. Each slot is asked with the previous slot's ticket, as
# the page asks it. Run hourly by k_refresh.sbatch; a day and slot already saved is skipped.
import json, os, time, datetime, requests
OUT = '/home/baspring/projects/independent/krillion/40_multi/blitz_daily.jsonl'
API = 'https://playdaily.org/api/krillion/blitz/daily'
H = {'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36',
     'origin': 'https://playdaily.org', 'referer': 'https://playdaily.org/krillocity', 'content-type': 'application/json'}
have = set()
if os.path.exists(OUT):
    for l in open(OUT):
        v = json.loads(l); have.add((v['day'], v['slot']))
utc = datetime.datetime.now(datetime.timezone.utc).date()
new = 0
with open(OUT, 'a') as f:
    for day in [str(utc - datetime.timedelta(days=1)), str(utc)]:
        if all((day, k) in have for k in range(7)): continue
        after = None
        for slot in range(7):
            body = {'day': day, 'slot': slot, 'at': int(time.time() * 1000)}
            if after: body['after'] = after
            try: r = requests.post(API, json=body, headers=H, timeout=30); d = r.json()
            except Exception as e: print('daily', day, slot, 'error', str(e)[:80]); break
            if d.get('day') != day or not d.get('prompt'): print('daily', day, slot, 'answered', str(d)[:120]); break
            after = d.get('ticket')
            if (day, slot) not in have:
                p = d['prompt']; f.write(json.dumps({'day': day, 'slot': slot, 'id': p['id'], 'text': p['text'], 'cat': p.get('cat', '')}, ensure_ascii=False) + '\n'); new += 1
            time.sleep(36)  # the server refuses a slot asked before the previous slot's 30-second round ends (error chain)
print('blitz daily', new, 'new day-slots')
