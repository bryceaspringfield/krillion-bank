# Builds krillion_bank.html: every collected Krillion prompt with every answer the game lists, by tier, Bryce's own answers and the
# tiers the game gave them, and the test answers' results (assfish.jsonl). Usage: k_browse.py [OUT]
import glob, json, sys, time
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
out = sys.argv[1] if len(sys.argv) > 1 else D + 'krillion_bank.html'
bank = {}; seen = {}
GAMESP = set()  # answers as a game spelled them (lowercased), for the spelling review below
SHEET = set()   # spellings on a game's own answer lists (the banks and krillion.io's sheets), as written: the game's wording, which
# leads over anything a player typed in multiplayer (2026-11-23: Romé, Tokyo!, Bunny!!, Ja-pan)
for f in sorted(glob.glob(D + 'bank*.jsonl')):
    for l in open(f):
        r = json.loads(l); seen[r['id']] = seen.get(r['id'], 0) + 1
        bank[r['id']] = {'q': r['text'], 'cat': r.get('cat', ''), 'a': [[t, a] for t, a in (r['answers'] or [])]}
        GAMESP.update(a.lower() for t, a in (r['answers'] or [])); SHEET.update(a.strip() for t, a in (r['answers'] or []))
data = {x['q']: x for x in json.load(open(D + 'krillion_data.json'))}
test = {}
try:
    for f in ['assfish.jsonl', 'assfish2.jsonl']:  # the first three test answers, then Kirk's Dik-Dik and Ys
        for l in open(D + f):
            v = json.loads(l)
            if v.get('all'):
                old = [t for t in test.get(v['id'], []) if t[0] not in {x['answer'] for x in v['results']}]
                test[v['id']] = old + [[x['answer'], x.get('tier', ''), x.get('points', 0), x.get('sent')] for x in v['results']]
except FileNotFoundError:
    pass
rows = []
for i, b in bank.items():
    d = data.get(b['q'], {})
    rows.append({'q': b['q'], 'cat': b['cat'], 'n': seen.get(i, 1), 'a': b['a'], 'mine': d.get('mine', []), 'mt': d.get('tier', []), 'test': test.get(i, [])})
# Every answer we know is scored joins its prompt's tier rows: test answers (refused ones under Not accepted, tier 6), sweep hits,
# your own answers, and multiplayer reveals (multi/answers.jsonl, multi/ours.jsonl); a multiplayer prompt worded apart from every
# bank prompt gets a row of its own.
import os, re
TI = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0, 'miss': 6,
      'ONE IN A KRILLION': 5, 'DEEP CUT': 4, 'RARE': 3, 'SCHOOLER': 2, 'TOO CLEVER': 1, 'PLANKTON': 0}
key = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
byid = dict(zip(bank, rows)); bykey = {key(r['q']): r for r in rows}
sys.path.insert(0, D); from k_match import Matcher
MATCH = Matcher([r['q'] for r in rows])
for r in rows: r['alt'] = []
# each card's answers indexed by lower case, built once and kept current on append: a rebuild per answer took the build past 30 minutes
# on cards of 41,279 answers (2026-11-12)
IDX = {}
def idx(r, f):
    k_ = (id(r['a' if f == 'a' else 'io']), f)
    if k_ not in IDX: IDX[k_] = {a[1].lower(): a for a in r[f]}
    return IDX[k_]
def add(r, ans, t):
    if ans.lower() == "kirk's hairy assfish": ans = "Kirk's Hairy Assfish"  # one spelling of the test answer on the page
    have = idx(r, 'a')
    a = have.get(ans.lower())
    if a is None: r['a'].append([t, ans]); have[ans.lower()] = r['a'][-1]
    elif a[0] == 6 and t != 6: a[0] = t
# an answer the game autocorrected also counts as typed: the typed form joins the tier of the game's spelling. Test results saved
# before 2026-11-07 kept only the game's spelling; their typed form is the test answer spelled the same in letters and digits.
import difflib
TESTS = ["Kirk's Hairy Assfish", "Kirk's assfish", "assfish", "Kirk's Dik-Dik", "Ys"]
_N = json.load(open(D + 'names_test.json')); TESTS += _N['names']
def typed(ans, sent=None, guess=True):
    if sent or not guess: return sent
    return next((t_ for t_ in TESTS if key(t_) == key(ans)), None) or next((t_ for t_ in TESTS if difflib.SequenceMatcher(None, t_.lower(), ans.lower()).ratio() >= 0.85), None)
def add_typed(r, ans, sent, t, guess=True):
    x = typed(ans, sent, guess)
    if t != 6 and x and x.lower() != ans.lower(): add(r, x, t)
for r in rows:
    for x in r['test']:
        if x[1] in TI: add(r, x[0], TI[x[1]]); add_typed(r, x[0], x[3] if len(x) > 3 else None, TI[x[1]])
    for m, t in zip(r['mine'], r['mt']):
        if t in TI: add(r, m, TI[t])
for f in glob.glob(D + 'sweep/hits_*.tsv'):
    for l in open(f):
        p = l.rstrip('\n').split('\t')
        if len(p) == 4 and p[2] in TI and p[0] in byid: add(byid[p[0]], p[1], TI[p[2]])
mp = 0
for f in ['../40_multi/answers.jsonl', '../40_multi/ours.jsonl']:
    for l in (open(D + f) if os.path.exists(D + f) else []):
        v = json.loads(l)
        if v.get('tier') not in TI: continue
        r = bykey.get(key(v['prompt']))
        if r is None:
            k2, sc = MATCH.best(v['prompt'])
            if k2: r = bykey[k2]; r['alt'] += [v['prompt']] if v['prompt'] not in r['alt'] else []; bykey[key(v['prompt'])] = r
        if r is None:
            r = {'q': v['prompt'], 'cat': v.get('category') or '', 'n': 0, 'a': [], 'mine': [], 'mt': [], 'test': [], 'alt': []}
            rows.append(r); bykey[key(v['prompt'])] = r
        if f.endswith('ours.jsonl'):
            r['test'] = [x for x in r['test'] if x[0].lower() != v['answer'].lower()] + [[v['answer'], v['tier'], v.get('points', 0)]]
        add(r, v['answer'], TI[v['tier']]); mp += 1; GAMESP.add(v['answer'].lower())
        if f.endswith('ours.jsonl'): add_typed(r, v['answer'], v.get('sent'), TI[v['tier']])
        if f.endswith('answers.jsonl') and v.get('rank') == 1: r['n'] += 1
# Krillocity's daily prompts (multi/k_blitz_daily.py) by prompt id; Duel and Krillocity race prompts and scored answers (multi/k_modes.py)
# by wording, each shown prompt one sighting
def row_for(q, cat=''):
    r = bykey.get(key(q))
    if r is None:
        k2, sc = MATCH.best(q)
        if k2: r = bykey[k2]; r['alt'] += [q] if q not in r['alt'] else []; bykey[key(q)] = r
    if r is None:
        r = {'q': q, 'cat': cat, 'n': 0, 'a': [], 'mine': [], 'mt': [], 'test': [], 'alt': []}; rows.append(r); bykey[key(q)] = r
    return r
BT = {'krillion': 5, 'deepcut': 4, 'rare': 3, 'schooler': 2, 'tooclever': 1, 'plankton': 0, 'miss': 6}
for l in (open(D + '../40_multi/blitz_daily.jsonl') if os.path.exists(D + '../40_multi/blitz_daily.jsonl') else []):
    v = json.loads(l); r = byid.get(v['id']) or row_for(v['text'], v.get('cat', '')); r['n'] += 1
for l in (open(D + '../40_multi/modes_prompts.jsonl') if os.path.exists(D + '../40_multi/modes_prompts.jsonl') else []):
    v = json.loads(l)
    if v.get('prompt'): row_for(v['prompt'], v.get('category') or '')['n'] += 1
for l in (open(D + '../40_multi/modes_answers.jsonl') if os.path.exists(D + '../40_multi/modes_answers.jsonl') else []):
    v = json.loads(l)
    if v.get('prompt') and v.get('answer') and v.get('tier') in BT: rr = row_for(v['prompt']); add(rr, v['answer'], BT[v['tier']]); add_typed(rr, v['answer'], v.get('sent'), BT[v['tier']], False)
# krillion.io's answer sheets (io/io_pull.py) and Puffer Party answers (io/io_party.py) join the card of the same prompt (row_for); an
# answer only krillion.io accepts is marked io, since that site judges answers apart from playdaily.org
def add_io(r, ans, t):
    have = idx(r, 'a')
    a = have.get(ans.lower())
    if a is None: r['a'].append([t, ans, 'io']); have[ans.lower()] = r['a'][-1]
    elif a[0] == 6 and t != 6: a[0] = t
    # krillion.io's own answers and tiers, kept apart for the krillion.io-only bank (IO_ONLY)
    r.setdefault('io', []); io = idx(r, 'io'); b = io.get(ans.lower())
    if b is None: r['io'].append([t, ans]); io[ans.lower()] = r['io'][-1]
    elif b[0] == 6 and t != 6: b[0] = t
IOK = {'daily': 'Daily dive', 'unlimited': 'Unlimited', 'geography': 'Geography pack', 'lexicon': 'Lexicon pack', 'movies': 'Movies pack', 'sports': 'Sports pack'}
nio = 0
for l in (open(D + '../30_io/io_bank.jsonl') if os.path.exists(D + '../30_io/io_bank.jsonl') else []):
    v = json.loads(l)
    r = row_for(v['text'], 'krillion.io · ' + IOK.get(v['kind'], v['kind'])); r['n'] += 1; nio += 1
    r.setdefault('ioq', v['text']); r['io_n'] = r.get('io_n', 0) + 1
    for t, x, sc in v['answers']:
        if t >= 0: add_io(r, x, t); GAMESP.add(x.lower()); SHEET.add(x.strip())
# Puffer Party answers on krillion.io (io/io_party.py): each joins the krillion.io card of the same prompt, else a Puffer Party card;
# refused answers go under Not accepted
npy = 0
# only the multiplayer answers io_common.party_good() keeps (accepted in 2+ rooms, or filed by the category's event since 2026-11-09
# 19:00 ET, and not filed at a category change), in their most common spelling; a refused answer only when filed by event
sys.path.insert(0, D + '../30_io'); from io_common import party_good, key as io_key
PG = party_good()
for l in (x for f in glob.glob(D + '../30_io/party_answers_*.jsonl') for x in open(f, errors='replace')):  # streamed: 4.5 GB on 2026-11-12
    try: v = json.loads(l)
    except ValueError: continue
    if not v.get('category') or v.get('tier') not in TI or not v.get('answer'): continue
    if v['tier'] == 'miss':
        if v.get('filed') != 'seq': continue
    else:
        g = PG.get((io_key(v['category']), v['answer'].lower()))
        if not g: continue
        v['answer'] = g[1]
    r = row_for(v['category'], 'krillion.io · Puffer Party'); r.setdefault('ioq', v['category'])
    add_io(r, v['answer'], TI[v['tier']]); npy += 1; GAMESP.add(v['answer'].lower())
    if v.get('ours'): add_typed(r, v['answer'], v.get('sent'), TI[v['tier']], False)
    # our bots' typed text (often misspelled on purpose, e.g. zmbia for Zambia) is no answer of its own: the game's spelling is listed (2026-11-10)
    rk = (v.get('room'), v['category'], v.get('ts', '')[:13]); r.setdefault('rounds', set()).add(rk)
# the game masks profanity in the browser, and the listener read masked answers until 2026-11-06 ("Moby ****"): each masked answer
# takes the one answer of its prompt, else of every prompt, which fits its mask (a run of n asterisks stands for n characters);
# a masked answer with no such answer is dropped, since it names no answer
def unmask_rows():
    pat = lambda a: re.compile(re.sub(r'(\\\*)+', lambda m: '\\S{%d}' % (len(m.group(0)) // 2), re.escape(a)), re.I)
    every = {}
    for r in rows:
        for e in r['a']:
            t, x = e[0], e[1]
            if '*' not in x: every.setdefault(x.lower(), x)
    fixed = dropped = 0
    for r in rows:
        if not any('*' in e[1] for e in r['a']): continue
        own = {e[1].lower(): e[1] for e in r['a'] if '*' not in e[1]}; keep = []
        for e in r['a']:
            t, x = e[0], e[1]
            if '*' not in x: keep.append(e); continue
            p = pat(x); c = {k for k in own if p.fullmatch(k)} or {k for k in every if p.fullmatch(k)}
            if len(c) == 1:
                k = c.pop(); fixed += 1
                if k not in own: own[k] = every[k]; keep.append([t, every[k]])
            else: dropped += 1
        r['a'] = keep
    return fixed, dropped
IDX.clear()  # the indexes end here: unmask_rows() and later steps replace the answer lists
nfix, ndrop = unmask_rows()
# Puffer Party rounds: one a room, category, and hour
for r in rows:
    if 'rounds' in r: k_ = len(r.pop('rounds')); r['n'] += k_; r['io_n'] = r.get('io_n', 0) + k_
# the bank holds krillion.io's data alone (IO_ONLY, 2026-11-07): playdaily.org's prompts, wordings, and tiers differ from krillion.io's (of
# the 627 answers both sites list on their 16 shared prompts, 400 share a tier); IO_ONLY=0 restores both sites
IO_ONLY = os.environ.get('IO_ONLY', '1') == '1'
allrows = list(rows)  # every playdaily.org prompt still names categories for the krillion.io prompts with none
if IO_ONLY:
    rows = [r for r in rows if r.get('io') or r.get('io_n')]
    for r in rows: r.update(q=r.get('ioq', r['q']), a=r.get('io', []), n=r.get('io_n', 0), alt=[], mine=[], mt=[], test=[])
# the answer validator (k_validate.py) reads the rows shown here and writes verdicts; an invalid answer leaves, a kept one takes its
# display form (capitalization)
os.makedirs(D + '.temp', exist_ok=True)
# refused answers (tier 6) are not kept: an answer accepted anywhere has already taken its tier in add()
nmiss = sum(1 for r in rows for x in r['a'] if x[0] == 6)
for r in rows: r['a'] = [x for x in r['a'] if x[0] != 6]
print('refused answers dropped', nmiss)
# the temporary file is this process's own: the private and public builds run at once, and a shared name left one with no file to rename
VT = D + '.temp/val_rows.json.t%d' % os.getpid()
with open(VT, 'w') as fh: json.dump([{'q': r['q'], 'a': [[x[0], x[1]] for x in r['a']]} for r in rows], fh, ensure_ascii=False)
os.replace(VT, D + '.temp/val_rows.json')
VAL = json.load(open(D + '.temp/validate.json')) if os.path.exists(D + '.temp/validate.json') else {}
nbadv = 0
for r in rows:
    v_ = VAL.get(key(r['q']), {}); keep = []
    for x in r['a']:
        d_ = v_.get(x[1].lower())
        if d_ and not d_[0] and x[0] != 6: nbadv += 1; continue
        if d_: x = [x[0], d_[1]] + list(x[2:])
        keep.append(x)
    r['a'] = keep
print('validator dropped', nbadv, 'answers')
# one spelling an answer (2026-11-10): answers equal once accents, case, punctuation, and spaces are dropped ("Sao Tome And Principe",
# "São Tomé and Príncipe") merge into one, at the best tier any spelling earned, spelled the same on every card: the spelling with the
# most accented letters, then the most punctuation, then the fewest capitalized small words (and, of, the), then the most frequent
import unicodedata, collections
fold = lambda t: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().casefold())
SMALL = {'and', 'of', 'the', 'a', 'an', 'in', 'on', 'at', 'to', 'for', 'de', 'la', 'le', 'du', 'des', 'y', 'e'}
seen_sp = collections.defaultdict(collections.Counter)
for r in rows:
    for x in r['a'] + r.get('io', []): seen_sp[fold(x[1])][x[1].strip()] += 1
    for x in r['test']: seen_sp[fold(x[0])][x[0].strip()] += 1
def sp_score(s, n):
    w = s.split()
    return (s[:1].isupper() or not s[:1].isalpha(), sum(1 for c in s if ord(c) > 127 and c.isalpha()), sum(1 for c in s if not c.isalnum() and c != ' '),
            -sum(1 for x in w[1:] if x.lower() in SMALL and x[:1].isupper()), n, -len(s))
# Which spelling leads (2026-11-23). A spelling on a game's own answer list (SHEET) leads over every typed one. Among typed spellings,
# one with accents or punctuation leads only when it is common, at least a fifth as frequent as the answer's most frequent spelling:
# a rarer one is a stray (Ja-pan and Tokyo! beat Japan and Tokyo on punctuation alone, Romé beat Rome on its accent). A typed
# spelling's closing exclamation and question marks are dropped (Bunny!!).
def sp_pick(c_):
    sheet = {s: n for s, n in c_.items() if s in SHEET}
    if sheet: return max(sheet.items(), key=lambda kv: sp_score(*kv))[0]
    top = max(c_.values()); odd = lambda s: any((not ch.isalnum() and ch != ' ') or ord(ch) > 127 for ch in s)
    ok = {s: n for s, n in c_.items() if not odd(s) or n * 5 >= top} or c_
    best = max(ok.items(), key=lambda kv: sp_score(*kv))[0]
    return best.rstrip('!?').rstrip() or best
CANON = {k_: sp_pick(c_) for k_, c_ in seen_sp.items() if k_}
nmerge = 0
def merge(lst, ti, ai):  # ti, ai: the entry's tier and answer positions; a merged entry keeps io only when every spelling had it
    global nmerge
    out = {}
    for x in lst:
        k_ = fold(x[ai]) or x[ai].lower(); x = list(x); x[ai] = CANON.get(k_, x[ai])
        if k_ not in out: out[k_] = x; continue
        nmerge += 1; y = out[k_]
        rk = lambda v: TI.get(v, 6) if isinstance(v, str) else v
        if rk(x[ti]) != 6 and (rk(y[ti]) == 6 or rk(x[ti]) > rk(y[ti])): y[ti] = x[ti]
        if len(y) > 2 and ai == 1 and (len(x) <= 2 or x[2] != 'io'): del y[2:]
    return list(out.values())
for r in rows:
    r['a'] = merge(r['a'], 0, 1)
    if 'io' in r: r['io'] = merge(r['io'], 0, 1)
    r['test'] = merge(r['test'], 1, 0)
print('spellings merged', nmerge)
# misspellings (2026-11-10: 16,357 near pairs on the cards, e.g. switerland, choclate, german shepard): an answer no game spelled so, or
# an all-lowercase one, merges into the closest answer on the same card a game spelled, at a folded similarity of 0.88 or more, both 5
# or more letters with the same digits, at the better tier; candidates share the first letter and lie within 2 letters in length
GKEY = {fold(x) for x in GAMESP}
nmisp = 0
def fix_misspellings(lst, ti, ai):
    global nmisp
    G = {}
    for x in lst:
        k_ = fold(x[ai])
        if len(k_) >= 5 and x[ai].lower() in GAMESP: G.setdefault(k_[0], []).append(x)
    drop = set()
    for i, x in enumerate(lst):
        k_ = fold(x[ai])
        if len(k_) < 5: continue
        dg = re.sub(r'[^0-9]', '', k_)
        if x[ai].lower() in GAMESP and not (x[ai].islower() and not k_.isdigit()): continue
        best, br = None, 0.88
        for y in G.get(k_[0], []):
            if y is x: continue
            k2 = fold(y[ai])
            if k2 == k_ or abs(len(k2) - len(k_)) > 2 or re.sub(r'[^0-9]', '', k2) != dg: continue
            if x[ai].lower() in GAMESP and not any(c.isupper() for c in y[ai]): continue
            r_ = difflib.SequenceMatcher(None, k_, k2).ratio()
            if r_ >= br: best, br = y, r_
        if best is not None:
            rk = lambda v: TI.get(v, 6) if isinstance(v, str) else v
            if rk(x[ti]) != 6 and (rk(best[ti]) == 6 or rk(x[ti]) > rk(best[ti])): best[ti] = x[ti]
            drop.add(i); nmisp += 1
    return [x for i, x in enumerate(lst) if i not in drop]
for r in rows:
    r['a'] = fix_misspellings(r['a'], 0, 1)
    if 'io' in r: r['io'] = fix_misspellings(r['io'], 0, 1)
print('misspellings merged into the game spelling', nmisp)
# standard categories: the game's own (playdaily.org's slugs and multiplayer's labels) mapped to 16; a prompt with none (krillion.io's
# sheets and Puffer Party, a new multiplayer wording) takes the category of its closest playdaily.org prompt, else General knowledge
STD = {'Animals & nature': 'animals, nature, plants-fungi, earth, ANIMALS',
       'Food & drink': 'food-drink, cuisine, FOOD & DRINK',
       'Places': 'countries, cities, landmarks, places, geography-places, geography-features, PLACES, LANDMARKS, COUNTRIES, THE WORLD',
       'History & leaders': 'history, leaders, warfare, pioneers, LEADERS',
       'Famous people': 'celebrities, people',
       'Film & TV': 'movies, screen, television, film-tv, characters, FILM & TV, CHARACTERS, MOVIES',
       'Music': 'music, musicians, songs, MUSIC',
       'Books, myth & art': 'literature, books-myth, fiction, art-design, FICTION, ART & DESIGN',
       'Sports': 'sport, athletes, leagues, sport-games, SPORT & GAMES, ATHLETES, SPORT',
       'Games': 'games-play, gaming, GAMING',
       'Science & health': 'science, technology, body-health, body-medicine, SCIENCE',
       'Things & brands': 'brands-products, objects, clothing-style, clothing-materials, transport, TRANSPORT, OBJECTS, STYLE',
       'Everyday life & work': 'everyday-life, everyday, jobs-society, work-culture, EVERYDAY',
       'Words & letters': 'wordplay, words-letters, language-words',
       'Lateral thinking': 'abstract-lateral, LATERAL',
       'General knowledge': 'world-knowledge'}
RAW = {w.strip(): k_ for k_, v_ in STD.items() for w in v_.split(',')}
IOSTD = {'Lexicon pack': 'Words & letters', 'Movies pack': 'Film & TV', 'Geography pack': 'Places', 'Sports pack': 'Sports'}
for r in rows:
    r['src'] = 'krillion.io' if r['cat'].startswith('krillion.io') else ''
    r['cat'] = IOSTD.get(r['cat'].split(' · ')[-1]) if r['src'] else RAW.get(r['cat'].strip())
stdc = lambda c: c if c in STD else RAW.get((c or '').strip())  # a card's standard category, whether mapped yet or not
known = [r for r in allrows if not (r['cat'] or '').startswith('krillion.io') and stdc(r['cat'])]
CM = Matcher([r['q'] for r in known]); kc = {key(r['q']): stdc(r['cat']) for r in known}
for r in rows:
    if not r['cat']:
        k2, sc = CM.best(r['q'], 0.5); r['cat'] = kc[k2] if k2 else 'General knowledge'
rows.sort(key=lambda r: (-r['n'], r['q'].lower()))
if IO_ONLY:
    for r in rows: r['src'] = ''  # every card is krillion.io's
for r in rows:
    for x in r['test']:
        if x[0].lower() == "kirk's hairy assfish": x[0] = "Kirk's Hairy Assfish"
PUBLIC = os.environ.get('PUBLIC') == '1'  # the public site: personal answers stay in their tier rows, unmarked
if PUBLIC:
    for r in rows: r['mine'], r['mt'] = [], []
built = time.strftime('%a, %b %-d, %Y, %-I:%M %p ET')
html = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Krillion question bank</title>
<style>
html{overflow-anchor:none}body{font:15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #d9dde4;padding:10px 16px;z-index:2}
h1{font-size:18px;margin:0 0 4px}.note{font-size:13px;color:#555;margin:0 0 8px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.bar input[type=search]{flex:1;min-width:220px;padding:6px 8px;border:1px solid #bbb;border-radius:6px}
select,button{padding:6px 10px;border:1px solid #bbb;border-radius:6px;background:#fff;font:inherit;cursor:pointer}
#stats{font-size:13px;color:#444}
main{padding:10px 16px;max-width:1150px}
.p{background:#fff;border:1px solid #d9dde4;border-radius:8px;padding:8px 44px 8px 12px;margin:0 0 8px;position:relative}.seen{position:absolute;top:8px;right:12px;font-size:13px;font-weight:600;color:#555}.tg{display:flex;gap:4px;flex-wrap:wrap}.tg button{padding:4px 8px;font-size:13px;color:#10161f;border-width:2px}.tg button.off{background:#fff!important;color:#999;border-color:#ccc!important}
.q{font-weight:600}.q small{font-weight:400;color:#777;margin-left:6px}
.row{display:flex;gap:8px;margin-top:4px;align-items:flex-start}
.tl{flex:0 0 132px;font-size:12px;font-weight:600;padding-top:3px}
.ch{display:flex;flex-wrap:wrap;gap:4px}
.c{border-radius:12px;padding:1px 8px;font-size:13px;border:1px solid transparent}
.t5 .c{background:#ffd166}.t4 .c{background:#ff5252}.t3 .c{background:#ff9f43}
.t6 .c{background:#e2e2e2;color:#555}.t6 .tl{border-color:#bbb}.t2 .c{background:#5ad07a}.t1 .c{background:#4de3ff}.t0 .c{background:#5b87f5}
.c{color:#10161f}
.tl{border-left:6px solid;padding-left:6px}
.t5 .tl{border-color:#ffd166}.t4 .tl{border-color:#ff5252}.t3 .tl{border-color:#ff9f43}.t2 .tl{border-color:#5ad07a}.t1 .tl{border-color:#4de3ff}.t0 .tl{border-color:#5b87f5}
.c.hit{box-shadow:inset 0 0 0 2px #10161f;font-weight:600}.c{cursor:pointer}.c.io{border:1px dashed #10161f}.c.pref{box-shadow:inset 0 0 0 3px #10161f;font-weight:700}#dl{position:absolute;top:10px;right:16px;width:36px;height:36px;border-radius:50%;padding:0;border:none;background:#4255ff;color:#fff;font:700 20px/36px system-ui,sans-serif;text-align:center}#dl:disabled{opacity:.35}
.ch{position:relative;overflow:hidden;flex:1 1 0;min-width:0}.row{flex-wrap:wrap}.row .xp{flex:0 0 auto;margin:0}.xp{font:inherit;font-size:12px;border:1px solid #bbb;background:#fff;border-radius:10px;padding:1px 8px;cursor:pointer;margin:2px}.aw{text-decoration:underline dotted #999;text-underline-offset:3px;cursor:help}.alt{font-size:12px;color:#555;font-weight:400;margin-top:2px}.mine,.test{font-size:13px;margin-top:6px;color:#333}.mine b,.test b{font-weight:600}
mark{background:#ffe680;padding:0}
.pg{display:flex;flex-wrap:wrap;gap:4px;align-items:center;padding:8px 16px;max-width:1150px}.pg button{min-width:34px;padding:4px 8px}.pg button.cur{background:#1d2330;color:#fff;border-color:#1d2330;cursor:default}.pg button:disabled{opacity:.4;cursor:default}

/* 2026-11-23 restyle: one palette a theme (dark follows the game's own navy), set on <html data-theme>; tier colors are the game's */
:root{--bg:#f3f5f9;--panel:#fff;--panel2:#f7f8fb;--line:#dde3ec;--ink:#162033;--muted:#5d6b82;--accent:#3d5afe;--mark:#ffe680;--shadow:0 1px 2px rgba(16,24,40,.05),0 6px 18px rgba(16,24,40,.06)}
html[data-theme=dark]{--bg:#050a14;--panel:#0d1728;--panel2:#101d33;--line:#1b3050;--ink:#e8eefb;--muted:#93a7c9;--accent:#7aa2ff;--mark:#8a6d00;--shadow:0 1px 2px rgba(0,0,0,.5);color-scheme:dark}
body{background:var(--bg);color:var(--ink);font:15px/1.45 Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{background:color-mix(in srgb,var(--panel) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line);padding:12px max(16px,calc((100vw - 1150px)/2)) 12px}
h1{font-size:20px;font-weight:750;letter-spacing:-.01em;margin:0 96px 2px 0}.note{color:var(--muted);margin:0 96px 10px 0}
.bar{gap:8px 10px}.bar input[type=search]{padding:9px 14px;border:1px solid var(--line);border-radius:999px;background:var(--panel2);color:var(--ink);font:inherit;outline:none}
.bar input[type=search]:focus,select:focus{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent)}
select,button{border:1px solid var(--line);border-radius:999px;background:var(--panel);color:var(--ink);padding:7px 12px}
select{padding:8px 12px}button:hover:not(:disabled){border-color:var(--accent)}
#stats{color:var(--muted)}
main,.pg{margin:0 auto;max-width:1150px;box-sizing:border-box}main{padding:6px 16px 10px}
.p{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px 64px 14px 16px;margin:0 0 12px;box-shadow:var(--shadow)}
.q{font-size:16px;font-weight:650;letter-spacing:-.005em}.q small{color:var(--muted);font-size:12px;border:1px solid var(--line);border-radius:999px;padding:1px 8px;margin-left:8px;white-space:nowrap}
.seen{top:14px;right:16px;color:var(--muted);font-weight:600;font-variant-numeric:tabular-nums}
.row{gap:10px;margin-top:8px}.tl{flex:0 0 138px;font-size:12px;font-weight:650;border-left-width:4px;border-radius:2px;padding:3px 0 3px 8px;color:var(--ink)}
.ch{gap:5px}.c{border-radius:999px;padding:2px 10px;font-size:13px;font-weight:500;transition:transform .08s,filter .08s}.c:hover{filter:brightness(1.07);transform:translateY(-1px)}
.t6 .c{background:var(--panel2);color:var(--muted);border-color:var(--line)}.t6 .tl{border-color:var(--line)}
.tg{gap:6px}.tg button{padding:5px 11px;font-weight:600;border-width:2px}.tg button.off{background:var(--panel)!important;color:var(--muted);border-color:var(--line)!important}
.xp{border:1px solid var(--line);background:var(--panel);color:var(--muted);border-radius:999px;padding:2px 10px}.xp:hover{color:var(--ink)}
.aw{text-decoration-color:var(--muted)}.alt{color:var(--muted)}.mine,.test{color:var(--ink)}.lbl{color:var(--muted)}
mark{background:var(--mark);color:inherit;border-radius:3px}
.pg{padding:10px 16px;gap:5px}.pg button{min-width:36px;padding:5px 10px;border-radius:10px}.pg button.cur{background:var(--accent);color:#fff;border-color:var(--accent)}
#dl{top:12px;right:max(16px,calc((100vw - 1150px)/2));background:var(--accent);box-shadow:var(--shadow)}
#th{position:absolute;top:12px;right:calc(max(16px,calc((100vw - 1150px)/2)) + 44px);width:36px;height:36px;border-radius:50%;padding:0;font-size:17px;line-height:1;display:grid;place-items:center}
html[data-theme=dark] .c.hit{box-shadow:inset 0 0 0 2px #fff}html[data-theme=dark] .c.pref{box-shadow:inset 0 0 0 3px #fff}html[data-theme=dark] .c.io{border-color:#fff}
@media (max-width:640px){.p{padding:12px 14px}.seen{position:static;display:block;margin-top:2px}.tl{flex-basis:100%}.q small{display:inline-block;margin:4px 0 0}h1,.note{margin-right:92px}}
</style>
<script>
// the theme before the first paint: the choice kept in this browser, else the system's setting
(function () { var t = null; try { t = localStorage.getItem('krillion_theme'); } catch (e) {}
  document.documentElement.dataset.theme = t === 'dark' || t === 'light' ? t : (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'); })();
</script>
</head><body>
<header><button id="th" aria-label="Switch between light and dark" title="Switch between light and dark"></button><button id="dl" aria-label="Download Quizlet flashcards">Q</button><h1>Krillion question bank</h1>
<p class="note">Updated __BUILT__.</p>
<div class="bar"><input type="search" id="s" placeholder="Search prompts and answers">
<select id="c"><option value="">Every category</option></select>
<span class="tg" id="tg"></span>
<span id="stats"></span></div></header>
<nav class="pg" id="pgtop"></nav><main id="list"></main><nav class="pg" id="pgbot"></nav>
<script>
const DATA = __DATA__;
// a prompt's share of every prompt dealt, in tenths of a percent; a share under 0.1% prints <0.1%
const TOTN = DATA.reduce((s_, x) => s_ + x.n, 0);
const pctn = n => { const p = 100 * n / Math.max(1, TOTN); return p > 0 && p < 0.05 ? '<0.1%' : p.toFixed(1) + '%'; };
const TN = ['Plankton', 'Too Clever', 'Schooler', 'Rare', 'Deep Cut', 'One in a Krillion', 'Not accepted'];
const TID = {'ONE IN A KRILLION': 'One in a Krillion', 'DEEP CUT': 'Deep Cut', 'RARE': 'Rare', 'SCHOOLER': 'Schooler', 'TOO CLEVER': 'Too Clever', 'PLANKTON': 'Plankton', krillion: 'One in a Krillion', deepcut: 'Deep Cut', rare: 'Rare', schooler: 'Schooler', tooclever: 'Too Clever', plankton: 'Plankton', miss: 'not accepted'};
const cats = [...new Set(DATA.map(d => d.cat).filter(Boolean))].sort();
// tier toggles, each shown or hidden, kept in this browser's local storage
const TC = ['#5b87f5', '#4de3ff', '#5ad07a', '#ff9f43', '#ff5252', '#ffd166']; const SK = 'krillion_tiers_v1';
let SHOW = new Set([0, 1, 2, 3, 4, 5]); try { const v = JSON.parse(localStorage.getItem(SK)); if (Array.isArray(v)) SHOW = new Set(v); } catch (e) {}
const TGL = document.getElementById('tg');
for (const t of [5, 4, 3, 2, 1, 0]) { const b = document.createElement('button'); b.textContent = TN[t]; b.dataset.t = t; b.title = 'Show or hide this tier';
  b.style.background = TC[t]; b.style.borderColor = TC[t]; b.className = SHOW.has(t) ? '' : 'off'; TGL.appendChild(b); }
TGL.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const t = +b.dataset.t;
  if (SHOW.has(t)) SHOW.delete(t); else SHOW.add(t); b.className = SHOW.has(t) ? '' : 'off';
  try { localStorage.setItem(SK, JSON.stringify([...SHOW])); } catch (e) {} render(); });
for (const c of cats) { const o = document.createElement('option'); o.value = c; o.textContent = c; document.getElementById('c').appendChild(o); }
const PER = 60; let page = 1;
// preferred answers, kept in this browser's local storage: prompt and category to the answers clicked
const PK = 'krillion_pref_v1'; let PREF = {}; try { PREF = JSON.parse(localStorage.getItem(PK) || '{}'); } catch (e) {}
const pkey = d => d.q + '|' + d.cat, prefOf = d => new Set(PREF[pkey(d)] || []);
function togglePref(d, a) { const k = pkey(d), p = PREF[k] || [], i = p.indexOf(a); if (i < 0) p.push(a); else p.splice(i, 1);
  if (p.length) PREF[k] = p; else delete PREF[k]; try { localStorage.setItem(PK, JSON.stringify(PREF)); } catch (e) {} }
const KEY = new Map();  // prompt -> lowercased search text, built once
const keyOf = d => { if (!KEY.has(d)) KEY.set(d, [d.q, ...(d.alt || []), ...d.a.map(a => a[1]), ...d.mine, ...d.test.map(t => t[0])].join('\n').toLowerCase()); return KEY.get(d); };
const esc = x => x.replace(/[&<>"]/g, m => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[m]));
const hl = (x, s) => { const e = esc(x); if (!s) return e; const i = x.toLowerCase().indexOf(s); return i < 0 ? e : esc(x.slice(0, i)) + '<mark>' + esc(x.slice(i, i + s.length)) + '</mark>' + esc(x.slice(i + s.length)); };
function match(d, s, c) {
  if (c && d.cat !== c) return false;
  if (!s || keyOf(d).includes(s)) return true;
  const qw = QW(s); if (qw.length < 2) return false; const k = keyOf(d);
  return qw.filter(w => !k.includes(w)).length <= (qw.length >= 4 ? 1 : 0);
}
// a reworded search matches when its words other than filler words all appear (one may be missing in a search of 4 or more)
const STOPW = new Set('name a an the of one any example something thing that you can which is in to for with your by on what s whats give type kind famous well known has have located'.split(' '));
let QWs = '', QWv = []; const QW = s => { if (s !== QWs) { QWs = s; QWv = s.split(/[^a-z0-9]+/).filter(w => w && !STOPW.has(w)).map(w => ({movie: 'film', movies: 'film', television: 'tv'})[w] || w).map(w => w.replace(/s$/, '')); } return QWv; };
function render() {
  const s = document.getElementById('s').value.trim().toLowerCase(), c = document.getElementById('c').value;
  const hits = DATA.filter(d => match(d, s, c));
  // prompt wordings first (exact, then by share of the search's words in the prompt or its other wordings), answer matches after
  if (s) { const qw = QW(s); const rank = d => { const p = [d.q, ...(d.alt || [])].join('\n').toLowerCase();
      if (p.includes(s)) return 3; const n = qw.filter(w => p.includes(w)).length; return qw.length ? 2 * n / qw.length - (p.length / 1e4) : 0; };
    const R = new Map(hits.map(d => [d, rank(d)])); hits.sort((a, b) => R.get(b) - R.get(a) || b.n - a.n); } const L = document.getElementById('list');
  const mineSet = d => new Set(d.mine.map(m => m.toLowerCase()));
  const np = Math.max(1, Math.ceil(hits.length / PER)); page = Math.min(page, np); const shown = hits.slice((page - 1) * PER, page * PER);
  L.innerHTML = shown.map(d => {
    const ms = mineSet(d), ps = prefOf(d); const tiers = [5, 4, 3, 2, 1, 0, 6].filter(t => t === 6 || SHOW.has(t));
    let h = `<div class="p" data-i="${DATA.indexOf(d)}"><div class="q"><span${d.alt && d.alt.length ? ` class="aw" title="${esc('Also worded: ' + d.alt.join('; '))}"` : ''}>${hl(d.q, s)}</span><small>${esc(d.cat)}${d.src ? ' · ' + d.src : ''}</small><span class="seen" title="Times we saw this prompt dealt, and its share of every prompt dealt">${d.n.toLocaleString()} (${pctn(d.n)})</span></div>`;
    for (const t of tiers) { const a = d.a.filter(x => x[0] === t); if (!a.length) continue;
      // refused answers stay in the page source as a comment
      if (t === 6) { h += `<!-- Not accepted (${a.length}): ${a.map(x => x[1]).join('; ').replace(/--/g, '- -').replace(/>/g, '&gt;')} -->`; continue; }
      // preferred answers first, then search matches; a closed tier shows 2 lines of answers (at most CAP drawn) and See more
      const xk = d.q + '|' + d.cat + '|' + t; let b = [...a.filter(x => ps.has(x[1])), ...a.filter(x => !ps.has(x[1]))], more = 0;
      const open = EXP.has(xk); if (s) b = [...b.filter(x => ps.has(x[1])), ...b.filter(x => !ps.has(x[1]) && x[1].toLowerCase().includes(s)), ...b.filter(x => !ps.has(x[1]) && !x[1].toLowerCase().includes(s))];
      if (!open) b = b.slice(0, CAP);
      h += `<div class="row t${t}"><div class="tl">${TN[t]} (${a.length})</div><div class="ch${open ? '' : ' shut'}">${b.map(x => `<span class="c${ms.has(x[1].toLowerCase()) ? ' hit' : ''}${ps.has(x[1]) ? ' pref' : ''}${x[2] === 'io' ? ' io' : ''}" data-a="${esc(x[1])}"${x[2] === 'io' ? ' title="Accepted on krillion.io"' : ''}>${hl(x[1], s)}</span>`).join('')}</div><button class="xp" data-k="${esc(xk)}" hidden>${open ? 'See less' : 'See more'}</button></div>`; }
    return h + '</div>';
  }).join('');
  document.getElementById('stats').textContent = `${shown.length} of ${hits.length} prompts`;
  fold();
  const npref = DATA.filter(d => prefOf(d).size).length; document.getElementById('dl').title = npref ? `Download Quizlet flashcards: ${npref} prompt${npref === 1 ? "" : "s"} with a preferred answer (a tab between prompt and answers)` : 'Click an answer to mark it preferred, then download its Quizlet flashcards here'; document.getElementById('dl').disabled = !npref;
  // numbered pages, at most 10 around the current one, with Previous and Next, above and below the list
  const lo = Math.max(1, Math.min(page - 4, np - 9)), hi = Math.min(np, lo + 9);
  let g = `<button data-p="${page - 1}"${page === 1 ? ' disabled' : ''}>‹ Previous</button>`;
  if (lo > 1) g += `<button data-p="1">1</button>${lo > 2 ? '<span>…</span>' : ''}`;
  for (let i = lo; i <= hi; i++) g += `<button data-p="${i}"${i === page ? ' class="cur"' : ''}>${i}</button>`;
  if (hi < np) g += `${hi < np - 1 ? '<span>…</span>' : ''}<button data-p="${np}">${np}</button>`;
  g += `<button data-p="${page + 1}"${page === np ? ' disabled' : ''}>Next ›</button>`;
  for (const id of ['pgtop', 'pgbot']) { const n = document.getElementById(id); n.innerHTML = np > 1 ? g : ''; }
}
for (const id of ['pgtop', 'pgbot']) document.getElementById(id).addEventListener('click', e => {
  const b = e.target.closest('button[data-p]'); if (!b || b.disabled || b.classList.contains('cur')) return;
  page = +b.dataset.p; render(); window.scrollTo(0, 0); });
const CAP = 80, EXP = new Set();
// a closed tier keeps its first 2 lines of answers; its button shows when a third line exists (See more) or the tier is open (See less)
function fold() { for (const c of document.querySelectorAll('#list .ch')) { const btn = c.nextElementSibling;
  if (!c.classList.contains('shut')) { c.style.maxHeight = ''; btn.hidden = false; continue; }
  c.style.maxHeight = ''; const tops = [...new Set([...c.children].map(x => x.offsetTop))].sort((x, y) => x - y);
  if (tops.length > 2) { c.style.maxHeight = (tops[2] - tops[0] - 4) + 'px'; btn.hidden = false; } else btn.hidden = true; } }
window.addEventListener('resize', () => { clearTimeout(window.__fr); window.__fr = setTimeout(fold, 150); });
// a redraw keeps the clicked tier row (See more, See less) or card (a preferred answer) at the same height on screen
function keep(get, el, f) { const y = el.getBoundingClientRect().top; f(); const n = get(); if (n) window.scrollBy(0, n.getBoundingClientRect().top - y); }
document.getElementById('list').addEventListener('click', e => { const b = e.target.closest('.xp');
  if (b) { const k = b.dataset.k, row = () => { const x = document.querySelector(`.xp[data-k="${CSS.escape(k)}"]`); return x && x.closest('.row'); };
    keep(row, b.closest('.row'), () => { if (EXP.has(k)) EXP.delete(k); else EXP.add(k); render(); }); return; }
  const c = e.target.closest('.c'); if (!c) return; const p = c.closest('.p'), i = p.dataset.i;
  keep(() => document.querySelector(`.p[data-i="${i}"]`), p, () => { togglePref(DATA[+i], c.dataset.a); render(); }); });
// the flashcard file: one line a prompt with a preferred answer, the prompt, a tab, and its preferred answers by tier, best first;
// Quizlet's import reads it with "Tab" between term and definition and "New line" between cards
document.getElementById('dl').onclick = () => {
  const cl = x => x.replace(/[\t\r\n]+/g, ' ').trim();
  const lines = DATA.filter(d => prefOf(d).size).sort((x, y) => x.q.localeCompare(y.q)).map(d => { const p = prefOf(d);
    const a = [...d.a].sort((x, y) => (x[0] === 6) - (y[0] === 6) || y[0] - x[0]).map(x => x[1]).filter((x, i, A) => p.has(x) && A.indexOf(x) === i);
    return cl(d.q) + '\t' + a.map(cl).join('; '); });
  const u = URL.createObjectURL(new Blob([lines.join('\n') + '\n'], {type: 'text/csv;charset=utf-8'}));
  const l = document.createElement('a'); l.href = u; l.download = 'krillion_flashcards.csv'; document.body.appendChild(l); l.click(); l.remove(); URL.revokeObjectURL(u); };
let timer;
// the search waits for a pause in typing; the menus redraw at once
document.getElementById('s').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { page = 1; render(); }, 250); });
for (const id of ['c']) document.getElementById(id).addEventListener('input', () => { page = 1; render(); });
render();

// the light and dark toggle: follows the system's setting until the first click, then keeps the choice in this browser
(function () { const R = document.documentElement, B = document.getElementById('th'), M = matchMedia('(prefers-color-scheme: dark)');
  const show = () => { B.textContent = R.dataset.theme === 'dark' ? '☀' : '☾'; }; show();
  B.onclick = () => { R.dataset.theme = R.dataset.theme === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('krillion_theme', R.dataset.theme); } catch (e) {} show(); };
  M.addEventListener('change', e => { let k = null; try { k = localStorage.getItem('krillion_theme'); } catch (x) {} if (!k) { R.dataset.theme = e.matches ? 'dark' : 'light'; show(); } }); })();
</script></body></html>
'''
if PUBLIC:
    pass
html = (html.replace('__DATA__', json.dumps(rows, ensure_ascii=False).replace('</', '<\\/'))
        .replace('__BUILT__', built).replace('__N__', f'{len(rows):,}'))
open(out, 'w').write(html)
print(out, len(rows), 'prompts,', nfix, 'masked answers recovered,', ndrop, 'dropped,', nio, 'from krillion.io answer sheets,', npy, 'Puffer Party answers,', mp, 'multiplayer answers,', sum(1 for r in rows if r['test']), 'with test answers scored')
