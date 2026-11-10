# How much of the game's prompts and accepted answers our logs hold, from how often play still shows new ones (2026-11-09).
# Unit for prompts: one showing of a category in a room (consecutive rows of one file with the same room and category); unit for
# answers: one accepted answer (pass) event. Estimates: Good-Turing sample coverage 1 - f1/n (the share of showings, or answers given,
# whose prompt or answer we have already seen), Chao1 richness S + f1^2 / (2 f2) (distinct ones in existence), and the share of
# showings in the last 6 hours that were new.
import glob, json, re, collections, sys, datetime as dt
def k(t): return re.sub(r'[^a-z0-9]', '', (t or '').lower())
pc = collections.Counter(); ac = collections.Counter(); first_p = {}; first_a = {}; shows = []; passes = []
for f in glob.glob('/home/baspring/projects/independent/krillion/30_io/party_answers_L*.jsonl'):
    last = None
    for line in open(f, errors='replace'):
        try: d = json.loads(line)
        except ValueError: continue
        c, ts = k(d.get('category')), d.get('ts', '')
        if not c: continue
        sk = (d.get('room'), c)
        if sk != last: pc[c] += 1; shows.append((ts, c)); last = sk
        a = k(d.get('answer'))
        if a: ac[(c, a)] += 1; passes.append((ts, (c, a)))
def est(cnt):
    n = sum(cnt.values()); S = len(cnt); f1 = sum(1 for v in cnt.values() if v == 1); f2 = sum(1 for v in cnt.values() if v == 2)
    chao = S + (f1 * f1 / (2 * f2) if f2 else f1 * (f1 - 1) / 2)
    return n, S, f1, f2, 1 - f1 / n, S / chao, chao
def recent(ev, hours=6):
    ev.sort(); seen = set(); cut = (dt.datetime.now() - dt.timedelta(hours=hours)).strftime('%Y-%m-%dT%H:%M:%S'); new = tot = 0
    for ts, x in ev:
        if ts >= cut: tot += 1; new += x not in seen
        seen.add(x)
    return new, tot, ev[0][0] if ev else ''
for name, cnt, ev in (('prompts', pc, shows), ('answers', ac, passes)):
    n, S, f1, f2, gt, share, chao = est(cnt); nw, tot, t0 = recent(ev)
    print(f'{name}: {n} {"showings" if name == "prompts" else "accepted answers"} since {t0[:16]}, {S} distinct, seen once {f1}, twice {f2}')
    print(f'  Good-Turing coverage {gt:.1%} | Chao1 estimate {chao:,.0f} distinct, so {share:.1%} collected | new in the last 6 h: {nw} of {tot} ({nw / max(1, tot):.1%})')
