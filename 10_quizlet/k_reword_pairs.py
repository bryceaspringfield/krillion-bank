# Lists every multiplayer wording beside its matched bank prompt, and counts the word substitutions between them (after the shared lead
# phrase), to learn the game's rewording rules.
import json, glob, collections, sys, re, difflib
D = '/home/baspring/projects/independent/krillion/10_quizlet/'; sys.path.insert(0, D)
from k_match import Matcher, key
bank = [json.loads(l)['text'] for f in sorted(glob.glob(D + 'bank*.jsonl')) for l in open(f)]
M = Matcher(bank); BQ = {key(q): q for q in bank}
mp = sorted({json.loads(l)['prompt'] for f in ['../40_multi/answers.jsonl', '../40_multi/mint_reveals.jsonl', '../40_multi/ours.jsonl'] for l in open(D + f)})
subs, leads = collections.Counter(), collections.Counter()
for q in mp:
    k, sc = M.best(q, 0.5)
    b = BQ.get(k, '')
    print(f'{sc:.2f}\t{q}\t{b}')
    if not b or sc == 1.0: continue
    A, B = q.rstrip('?').split(), b.split()
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [w.lower() for w in A], [w.lower() for w in B]).get_opcodes():
        if op != 'equal': (leads if i1 == 0 else subs)[(' '.join(A[i1:i2]), ' '.join(B[j1:j2]))] += 1
print('== leads'); [print(n, a, '|', b) for (a, b), n in leads.most_common(40)]
print('== substitutions'); [print(n, a, '|', b) for (a, b), n in subs.most_common(80)]
