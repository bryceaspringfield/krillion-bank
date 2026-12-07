import difflib, glob, json, re
D = '/home/baspring/projects/independent/krillion/30_quizlet/'
seeds, loose = {}, set()
for f in sorted(glob.glob(D + 'seeds*.txt')):
    for part in re.split(r'\.\s+(?=(?:Name|A) )', open(f).read().strip().rstrip('.')):
        q, a = part.split('; ', 1)
        q = q.strip()
        if '(wording may not be exact)' in q:
            q = q.replace('(wording may not be exact)', '').strip(); loose.add(q)
        seeds[q] = [a.strip()] + [x for x in seeds.get(q, []) if x.lower() != a.strip().lower()]
bank, meta = {}, {}
def top_below5(ans):
    t = max((a[0] for a in ans if a[0] < 5), default=None)
    return [a[1] for a in ans if a[0] == t]
for f in sorted(glob.glob(D + 'bank*.jsonl')):
    for l in open(f):
        r = json.loads(l)
        bank[r['text']] = [a[1] for a in (r['answers'] or []) if a[0] == 5]
        meta[r['text']] = {'id': r['id'], 'cat': r.get('cat', ''), 'deep': top_below5(r['answers'] or [])}
verdict = {}
for f in glob.glob(D + 'verdicts*.jsonl'):
    for l in open(f):
        v = json.loads(l); verdict[(v['id'], v['mine'].lower())] = v['tier'] if v.get('accepted') else 'not accepted'
norm = lambda t: re.sub(r'^name (any |an? |one |any one )?', '', t.lower()).replace('one ', '').strip(' .')
renames = {}
for q in list(seeds):
    if q in bank:
        continue
    exact = [b for b in bank if norm(b) == norm(q)]
    near = [b for b in bank if q in loose and re.findall(r'\d+', b) == re.findall(r'\d+', q)
            and difflib.SequenceMatcher(None, norm(q), norm(b)).ratio() >= 0.8]
    best = (exact or sorted(near, key=lambda b: -difflib.SequenceMatcher(None, norm(q), norm(b)).ratio()) or [None])[0]
    if best and best not in seeds:
        renames[q] = best
        seeds[best] = seeds.pop(q)
json.dump(renames, open(D + 'krillion_renames.json', 'w'), ensure_ascii=False, indent=1)
cards = []
for q in [q for q in seeds if q in bank] + sorted(set(bank) - set(seeds)):
    mine = seeds.get(q, [])
    rare = bank.get(q, []) or meta.get(q, {}).get('deep', [])
    ans = mine + [a for a in rare if a.lower() not in {m.lower() for m in mine}]
    if ans:
        cards.append(f"{q}\t{'; '.join(ans)}")
data = []
for q in [q for q in seeds if q in bank] + sorted(set(bank) - set(seeds)):
    m = meta.get(q, {})
    data.append({'q': q, 'cat': m.get('cat', ''), 'seen': q in bank, 'mine': seeds.get(q, []),
                 'tier': [verdict.get((m.get('id'), a.lower()), '') for a in seeds.get(q, [])],
                 'k': bank.get(q, []), 'deep': m.get('deep', [])})
json.dump(data, open(D + 'krillion_data.json', 'w'), ensure_ascii=False)
open(D + 'krillion_deck.txt', 'w').write('\n'.join(cards) + '\n')
print(len(renames), 'seed prompts renamed to the game wording;', len(cards), 'cards;', len(seeds), 'seeds,', len(set(seeds) & set(bank)), 'seed prompts seen in the game,', len(bank), 'prompts collected')
open(D + 'krillion_mine.txt', 'w').write(''.join(f"{x['q']}\t{x['mine'][0]}\n" for x in data if x['mine']))
