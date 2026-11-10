# Matches a reworded prompt (multiplayer rewords prompts with synonyms) to the closest bank prompt: word overlap after dropping
# filler words, plus character similarity of the letters-and-digits key. best(q) returns (bank key, score) or (None, 0).
import re, difflib
STOP = set('name a an the of one any example something thing that you can which is in to for with your by on what s whats give type kind famous well known'.split())
key = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
# the game's rewording rules, learned from multiplayer wordings beside their bank prompts (k_reword_pairs.py): a lead phrase replaces
# "Name a", and a few synonyms replace words; canon() undoes both, so a reworded prompt and its bank prompt share one canonical key
LEADS = [r"^what'?s (?:one|an?) example of (?:an?|one) ", r"^what'?s (?:an?|one) ", r"^what'?s ",
         r"^name (?:any one|one|any) example of (?:an?|one) ", r"^name an? example of (?:an?|one) ", r"^name (?:any one|any|one) kind of ",
         r"^name (?:any one|any|one|an?) ", r"^name "]
SYN = [(r'\bmovies?\b', 'film'), (r'\bfilms\b', 'film'), (r'\btelevision\b', 'tv'), (r'\bthat has\b', 'with'), (r'\bthat have\b', 'with'),
       (r'\blocated in\b', 'in'), (r'\bone thing\b', 'something'), (r'\bkind of\b', 'type of'), (r'\bsort of\b', 'type of'),
       (r'\b(?:begins|begin|beginning|starts|starting) with\b', 'start with'), (r"\byou'd\b", 'you would'), (r"\bisn't\b", 'is not'),
       (r"\bdoesn't\b", 'does not'), (r"\baren't\b", 'are not'), (r"\bdon't\b", 'do not'), (r"\bcan't\b", 'cannot'), (r'\bmight\b', 'may')]
def canon(q):
    x = q.lower().strip().rstrip('?.!').replace('’', "'")
    x = re.sub(r"^what'?s one thing ", 'name something ', x); x = re.sub(r'^name (?:any one|any|one) (?:kind|sort) of ', 'name a type of ', x)
    for p in LEADS:
        y = re.sub(p, '', x)
        if y != x: x = y; break
    if x.startswith('something') or x.startswith('thing'): x = re.sub(r'^thing', 'something', x)
    for p, r in SYN: x = re.sub(p, r, x)
    x = re.sub(r'(?<!with )\b(an?|the|one|any)\b', ' ', x)  # the letter of a letter prompt (starting with A) stays
    return ' '.join(re.sub(r'(?<=[a-z]{3})s\b', '', w) for w in re.findall(r'[a-z0-9]+', x))
# the letter or number a prompt names (starts with M, 5 letters, top 10): two prompts naming different ones never match, since a fuzzy
# score of "starts with B" against "starts with M" passes 0.7 and filed Brazil and Sweden under M (2026-11-09)
tag = lambda x: tuple(sorted(re.findall(r"\b(?:starts?|starting|begins?|beginning|ends?|ending|with the letter|letter) (?:with )?(?:the letter )?([a-z])\b(?!\s+[a-z])", x.lower().replace('’', "'").rstrip('?.!')) + re.findall(r'\d+', x)))
words = lambda x: frozenset(w for w in re.findall(r'[a-z0-9]+', x.lower()) if w not in STOP)
class Matcher:
    def __init__(self, prompts):
        self.W = {key(q): words(q) for q in prompts}
        self.C = {canon(q): key(q) for q in prompts}
        self.T = {key(q): tag(q) for q in prompts}
        self.idx = {}
        for k, w in self.W.items():
            for x in w: self.idx.setdefault(x, set()).add(k)
    def best(self, q, floor=0.7):
        k, qw = key(q), words(q)
        if k in self.W: return k, 1.0
        if canon(q) in self.C: return self.C[canon(q)], 0.99
        cands = set().union(*[self.idx.get(x, set()) for x in qw]) if qw else set()
        T = getattr(self, 'T', None); t = tag(q)  # a Matcher pickled before 2026-11-09 has no T
        if T is not None: cands = {kk for kk in cands if T[kk] == t}
        sc = lambda kk: 0.6 * len(qw & self.W[kk]) / max(1, len(qw | self.W[kk])) + 0.4 * difflib.SequenceMatcher(None, k, kk).ratio()
        b = max(cands, key=sc, default=None)
        return (b, sc(b)) if b and sc(b) >= floor else (None, 0)
