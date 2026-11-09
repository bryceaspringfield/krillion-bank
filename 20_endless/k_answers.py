# Writes endless/answers.json: for each bank prompt (key: lowercase letters and digits only), the answers to try, best tier first.
# Order: answers the scoring endpoint confirmed (sweep hits, test answers, Bryce's verdicts) by tier, then the game's listed answers by tier.
import glob, json, re
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
TIER = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0}
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
bank, cand = {}, {}
def add(pid, a, t, conf):
    c = cand.setdefault(pid, {}); k = key(a)
    if k and (k not in c or (t, conf) > c[k][:2]): c[k] = (t, conf, a)
for f in sorted(glob.glob(D + 'bank*.jsonl')):
    for l in open(f):
        r = json.loads(l); bank[r['id']] = r['text']
        for t, a in r['answers'] or []: add(r['id'], a, t, 0)
for l in [x for f in ['assfish.jsonl', 'assfish2.jsonl'] if __import__('os').path.exists(D + f) for x in open(D + f)]:
    v = json.loads(l)
    for x in v.get('results', []):
        if x.get('tier') in TIER: add(v['id'], x['answer'], TIER[x['tier']], 1)
for f in glob.glob(D + 'sweep/hits_*.tsv'):
    for l in open(f):
        p = l.rstrip('\n').split('\t')
        if len(p) == 4 and p[2] in TIER: add(p[0], p[1], TIER[p[2]], 1)
# multiplayer reveals (cluster rooms, our own answers, and the Mint game's copy): every answer another player scored joins the bank
# prompt of the same wording, else a prompt of its own
MT = {'ONE IN A KRILLION': 5, 'DEEP CUT': 4, 'RARE': 3, 'SCHOOLER': 2, 'TOO CLEVER': 1, 'PLANKTON': 0}
bykey = {key(q): pid for pid, q in bank.items()}
import sys; sys.path.insert(0, D); from k_match import Matcher
MATCH = Matcher(list(bank.values())); alias = {}
for f in ['../40_multi/answers.jsonl', '../40_multi/ours.jsonl', '../40_multi/mint_reveals.jsonl']:
    for l in (open(D + f) if __import__('os').path.exists(D + f) else []):
        v = json.loads(l); t = MT.get(v.get('tier'))
        if t is None: continue
        pid = bykey.get(key(v['prompt']))
        if pid is None:
            k2, sc = MATCH.best(v['prompt'])
            if k2: pid = bykey[k2]; bykey[key(v['prompt'])] = pid; alias[key(v['prompt'])] = (pid, v['prompt'])
        if pid is None: pid = 'mp:' + key(v['prompt']); bank[pid] = v['prompt']; bykey[key(v['prompt'])] = pid
        add(pid, v['answer'], t, 1)
out = {}
for pid, q in bank.items():
    c = sorted(cand.get(pid, {}).values(), key=lambda x: (-x[0], -x[1]))
    out[key(q)] = {'q': q, 'a': [[a, t] for t, conf, a in c[:25]]}
for k, (pid, q) in alias.items():
    if k not in out: out[k] = dict(out[key(bank[pid])], q=q)
json.dump(out, open(D + '../20_endless/answers.json', 'w'), ensure_ascii=False)
print(len(out), 'prompts;', sum(1 for v in out.values() if v['a'] and v['a'][0][1] == 5), 'with a One in a Krillion answer first')
