# Checks every answer on the bank page (k_browse.py writes the rows it shows to .temp/val_rows.json) and writes .temp/validate.json,
# {prompt key: {answer lowercased: [valid, display form]}}, which k_browse.py applies: an invalid answer leaves the page, and each kept
# answer takes its display form (capitalization). An answer is trusted when a krillion.io answer sheet lists it for the prompt, or when
# Puffer Party games accepted it for the prompt in 2 or more rounds; a letter rule ("starting with", "ending with", "containing" a quoted
# string) is checked in code; every other answer, and every all-lowercase answer to a prompt naming no word or letter, goes to a free model
# (llm_api.py: Groq, Cerebras, and Cloudflare in parallel) in batches of up to 60 a prompt. Verdicts are cached in
# .temp/validate_cache.jsonl, so a rerun asks only about new answers.
import json, re, glob, hashlib, subprocess, sys, os, threading, queue, time
from collections import defaultdict
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
key = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
rows = json.load(open(D + '.temp/val_rows.json'))
sheet = defaultdict(set)
for l in open(D + '../30_io/io_bank.jsonl'):
    v = json.loads(l)
    for t, a, sc in v['answers']: sheet[key(v['text'])].add(a.lower())
seen = defaultdict(lambda: defaultdict(set)); caps = {}
for f in glob.glob(D + '../30_io/party_answers_*.jsonl'):
    for l in open(f, errors='replace'):
        try: v = json.loads(l)
        except ValueError: continue
        if not v.get('category') or not v.get('answer') or v.get('tier') in (None, 'miss'): continue
        seen[key(v['category'])][v['answer'].lower()].add((v.get('room'), (v.get('ts') or '')[:13]))
for k in sheet:
    pass
for l in open(D + '../30_io/io_bank.jsonl'):
    for t, a, sc in json.loads(l)['answers']:
        if a != a.lower(): caps.setdefault(a.lower(), a)
QUOTE = re.compile(r'“(.+?)”|"(.+?)"|‘([^’]+?)’')
def letter_rule(q, a):
    m = QUOTE.search(q); ql = q.lower()
    if not m: return None
    x = next(g for g in m.groups() if g).lower(); w = a.lower()
    if 'start' in ql or 'begin' in ql: return w.startswith(x)
    if re.search(r'\bend', ql): return w.endswith(x)
    if 'contain' in ql: return x in w
    return None
WORDY = re.compile(r'\b(word|letter|verb|adjective|noun|adverb|interjection|exclamation|contraction|palindrome|anagram|rhym)', re.I)
cache = {}
for l in (open(D + '.temp/validate_cache.jsonl') if os.path.exists(D + '.temp/validate_cache.jsonl') else []):
    try: c = json.loads(l); cache[c['h']] = c
    except ValueError: pass
out, jobs = {}, []
for r in rows:
    q = r['q']; k = key(q); res = out.setdefault(k, {}); ask = []
    for t, a in [(x[0], x[1]) for x in r['a']]:
        lo = a.lower()
        if t == 6: continue
        rule = letter_rule(q, a)
        if rule is False: res[lo] = [False, a]; continue
        trusted = lo in sheet[k] or len(seen[k].get(lo, ())) >= 2 or rule is True
        disp = caps.get(lo, a) if a == lo else a
        res[lo] = [True, disp]
        if not trusted or (disp == lo and not WORDY.search(q) and not lo.isdigit()): ask.append(disp)
    for i in range(0, len(ask), 60):
        part = sorted(ask[i:i + 60]); h = hashlib.md5((k + '\n' + '\n'.join(part)).encode()).hexdigest()
        if h in cache: continue
        jobs.append((h, q, part))
print(len(rows), 'prompts;', sum(len(v) for v in out.values()), 'answers;', len(jobs), 'batches to ask', flush=True)
ROUTES = ['groq', 'cerebras', 'cloudflare']
qq = queue.Queue(); [qq.put(j) for j in jobs]; lock = threading.Lock(); C = open(D + '.temp/validate_cache.jsonl', 'a')
def ask(route):
    while True:
        try: h, q, part = qq.get_nowait()
        except queue.Empty: return
        p = (f'Trivia prompt: "{q}". For each candidate answer below, decide whether it is a correct, real answer to the prompt. '
             'Reply with JSON only: {"valid": [answers that are correct, each written with standard capitalization and spelling], '
             '"invalid": [answers that are wrong, as given]}. Candidates:\n' + '\n'.join(part))
        for k_ in range(3):
            try:
                o = subprocess.run([sys.executable, '/home/baspring/.claude/skills/efficiency/llm_api.py', route, p, '--max-tokens', '4000'],
                                   capture_output=True, text=True, timeout=180).stdout
                j = json.loads(o[o.index('{'):o.rindex('}') + 1]); break
            except Exception: j = None; time.sleep(20)
        if j is None: continue
        with lock:
            c = {'h': h, 'q': q, 'valid': j.get('valid', []), 'invalid': j.get('invalid', []), 'route': route}
            C.write(json.dumps(c, ensure_ascii=False) + '\n'); C.flush(); cache[h] = c
ts = [threading.Thread(target=ask, args=(r_,)) for r_ in ROUTES for _ in range(2)]
[t.start() for t in ts]; [t.join() for t in ts]
# apply the model's verdicts: an answer named invalid leaves; a valid one takes the model's spelling when it differs only in case
nbad = 0
for c in cache.values():
    res = out.get(key(c['q']))
    if res is None: continue
    for a in c['invalid']:
        if a.lower() in res: res[a.lower()][0] = False; nbad += 1
    for a in c['valid']:
        if a.lower() in res and res[a.lower()][0]: res[a.lower()][1] = a
t = D + '.temp/validate.json.t'; json.dump(out, open(t, 'w'), ensure_ascii=False); os.replace(t, D + '.temp/validate.json')
print('invalid', sum(1 for v in out.values() for x in v.values() if not x[0]), '(model', nbad, ')', flush=True)
