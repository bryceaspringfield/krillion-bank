import asyncio, hashlib, glob, json, os, random, re, sys, time
sys.path.insert(0, os.path.expanduser('~/.claude/skills/efficiency'))
import backoff
from curl_cffi.requests import AsyncSession
I, N, CONC = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
MAXA = int(sys.argv[4]) if len(sys.argv) > 4 else 0
D = '/home/baspring/projects/independent/krillion/30_quizlet/'
os.makedirs(D + 'sweep', exist_ok=True)
H = {'referer': 'https://playdaily.org/krillion', 'origin': 'https://playdaily.org'}
API = 'https://playdaily.org/api/krillion/'
prompts, answers = {}, {}
for f in [D + b for b in os.environ.get('SWEEP_BANKS', 'bank.jsonl,bank2.jsonl,bank3.jsonl,bank4.jsonl').split(',')]:
    for l in open(f):
        r = json.loads(l); prompts[r['id']] = r['text']
        for t, a in r['answers'] or []:
            answers.setdefault(re.sub(r'[^a-z0-9]', '', a.lower()), a)
keys = sorted(k for k in answers if k)
random.Random(I).shuffle(keys)
done = set()
for f in glob.glob(D + 'sweep/done_*.txt'):
    done |= set(open(f).read().split('\n'))
todo = [answers[k] for k in keys if answers[k] not in done]
if MAXA > 0:
    todo = todo[:MAXA]
pids = sorted(prompts)
tickets = {}

async def deal(s):
    r = await s.post(API + 'deal', json={'mode': 'classic', 'recent': []}, headers=H, timeout=30)
    d = r.json()
    for p in d['prompts']:
        tickets[p['id']] = d['tickets'][p['id']]

TF = D + 'sweep/tickets.json'
async def fill_tickets(s):
    if os.path.exists(TF) and time.time() - os.path.getmtime(TF) < 6 * 3600:
        tickets.update(json.load(open(TF)))
    while len(set(pids) - set(tickets)) > 0:
        await asyncio.gather(*[deal(s) for _ in range(min(CONC, 64))])
    if not os.path.exists(TF) or time.time() - os.path.getmtime(TF) >= 6 * 3600:
        json.dump(tickets, open(TF + f'.{os.getpid()}', 'w')); os.replace(TF + f'.{os.getpid()}', TF)

CL = D + 'sweep/claims/'
os.makedirs(CL, exist_ok=True)
def claim(ans):
    f = CL + hashlib.md5(ans.encode()).hexdigest()
    try:
        os.close(os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError:
        try:
            if time.time() - os.path.getmtime(f) > 1800:
                os.utime(f); return True
        except FileNotFoundError: pass
        return False

stats = {'req': 0, 'err': 0, 'hit': 0}
LASTOK = [time.time()]

async def watchdog():
    while True:
        await asyncio.sleep(10)
        if time.time() - LASTOK[0] > 120:
            print('stalled 120 s, exiting for a restart', flush=True); os._exit(3)
async def score(s, sem, pid, ans, hits):
    async with sem:
        for attempt in range(6):
            try:
                r = await asyncio.wait_for(s.post(API + 'answer', json={'promptId': pid, 'ticket': tickets[pid], 'answer': ans}, headers=H, timeout=30), 40)
                LASTOK[0] = time.time()
                stats['req'] += 1
                if r.status_code == 200:
                    backoff.ok('playdaily_krillion_answer')
                    v = r.json()
                    if v.get('accepted'):
                        hits.append(f"{pid}\t{ans}\t{v.get('tier')}\t{v.get('points')}\n")
                    return
                stats['err'] += 1
                if r.status_code in (400, 401, 403, 410):
                    tickets.pop(pid, None)
                    while pid not in tickets:
                        await deal(s)
                else:
                    p = backoff.fail('playdaily_krillion_answer'); await asyncio.sleep(p)
            except Exception:
                stats['err'] += 1; p = backoff.fail('playdaily_krillion_answer'); await asyncio.sleep(p)

async def main():
    t0 = time.time()
    async with AsyncSession(impersonate='chrome', max_clients=CONC) as s:
        await fill_tickets(s)
        if MAXA < 0:
            return
        print(f'shard {I}/{N}: {len(todo)} answers x {len(pids)} prompts, tickets for {len(tickets)}', flush=True)
        sem = asyncio.Semaphore(CONC)
        hf, dfh = open(D + f'sweep/hits_{I}.tsv', 'a'), open(D + f'sweep/done_{I}.txt', 'a')
        q = list(enumerate(todo, 1))[::-1]
        async def one():
            while q:
                n, ans = q.pop(); hits = []
                if not claim(ans): continue
                await asyncio.gather(*[score(s, sem, pid, ans, hits) for pid in pids])
                hf.write(''.join(hits)); hf.flush(); dfh.write(ans + '\n'); dfh.flush()
                stats['hit'] += len(hits); stats['n'] = stats.get('n', 0) + 1; k = stats['n']
                if k % 20 == 0 or k == len(todo):
                    el = time.time() - t0
                    print(f'{k}/{len(todo)} answers, {stats["req"]/el:.0f} req/s, errors {stats["err"]}, hits {stats["hit"]}, '
                          f'ETA {(len(todo) - k) * el / k / 3600:.1f} h', flush=True)
        LASTOK[0] = time.time(); asyncio.ensure_future(watchdog())
        await asyncio.gather(*[one() for _ in range(4)])

asyncio.run(main())
