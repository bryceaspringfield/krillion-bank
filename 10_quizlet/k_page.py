# Builds krillion_picker.html: every Krillion prompt with its known One in a Krillion answers, where the reader picks one answer
# a prompt and downloads the prompts with the picked answers for Quizlet's import box.
import json, sys, time
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
out = sys.argv[1] if len(sys.argv) > 1 else D + 'krillion_picker.html'
data = json.load(open(D + 'krillion_data.json'))
built = time.strftime('%a %b %-d, %Y, %-I:%M %p ET')
n_seen = sum(x['seen'] for x in data)
html = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Krillion answer picker</title>
<style>
body{font:15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #d9dde4;padding:10px 16px;z-index:2}
h1{font-size:18px;margin:0 0 4px}
.note{font-size:13px;color:#555;margin:0 0 8px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.bar input[type=search]{flex:1;min-width:200px;padding:6px 8px;border:1px solid #bbb;border-radius:6px}
select,button{padding:6px 10px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer;font:inherit}
button.main{background:#2b59c3;color:#fff;border-color:#2b59c3}
#stats{font-size:13px;color:#444}
main{padding:10px 16px;max-width:1100px}
.p{background:#fff;border:1px solid #d9dde4;border-radius:8px;padding:8px 12px;margin:0 0 8px}
.p.picked{border-left:4px solid #2b59c3}
.q{font-weight:600;margin-bottom:6px}
.q small{font-weight:400;color:#777;margin-left:6px}
.opts{display:flex;flex-wrap:wrap;gap:6px}
.o{border:1px solid #c5cad3;border-radius:14px;padding:3px 10px;background:#fafbfc;cursor:pointer;font-size:14px}
.o:hover{background:#eef2fb}
.o.sel{background:#2b59c3;color:#fff;border-color:#2b59c3}
.o.mine{border-color:#c77d00}
.o .t{font-size:11px;margin-left:5px;opacity:.8}
.o.deep{border-style:dashed}
.custom{margin-top:6px;font-size:13px}
.custom input{padding:3px 6px;border:1px solid #bbb;border-radius:5px;width:260px}
.lbl{font-size:12px;color:#777;margin:4px 0 2px}
</style></head><body>
<header>
<h1>Krillion answer picker</h1>
<p class="note">Built __BUILT__. __N__ prompts: __SEEN__ dealt in Krillion Unlimited Classic (playdaily.org), the rest yours only.
Each prompt lists the game's One in a Krillion answers (at most 10 a prompt, a sample the game shows after a round; it accepts others too).
Your own answers have an orange border with the tier the game gave them. Pick one answer a prompt; your picks stay in this browser.
"Download for Quizlet" saves prompt TAB answer, one card a line: paste the file's text into Quizlet's Import box (Tab between term and definition, New line between cards).</p>
<div class="bar">
<input type="search" id="s" placeholder="Search prompts and answers">
<select id="f"><option value="all">All prompts</option><option value="picked">Picked</option><option value="unpicked">Not picked</option><option value="mine">Prompts I answered</option><option value="dealt">Dealt in the game</option></select>
<select id="c"><option value="">Every category</option></select>
<label style="font-size:13px"><input type="checkbox" id="fill" checked> Export unpicked prompts with their first listed answer</label>
<button class="main" id="dl">Download for Quizlet</button>
<button id="csv">Download CSV</button>
<button id="copy">Copy for Quizlet</button>
<button id="load">Load a downloaded file</button><input type="file" id="file" accept=".txt,.csv,.tsv" hidden>
<span id="stats"></span>
</div>
</header>
<main id="list"></main><div style="padding:0 16px 16px"><button id="more">Show more</button></div>
<script>
const DATA = __DATA__;
const KEY = 'krillion:picks:v1';
let picks = {};
try { picks = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { picks = {}; }
// a prompt you answered starts on your newest answer
for (const d of DATA) if (!(d.q in picks) && d.mine.length) picks[d.q] = d.mine[0];
const save = () => localStorage.setItem(KEY, JSON.stringify(picks));
save();
const TIER = {krillion: 'One in a Krillion', deepcut: 'Deep Cut', rare: 'Rare', schooler: 'Schooler', clever: 'Too Clever', plankton: 'Plankton'};
const cats = [...new Set(DATA.map(d => d.cat).filter(Boolean))].sort();
for (const c of cats) { const o = document.createElement('option'); o.value = c; o.textContent = c; document.getElementById('c').appendChild(o); }
const options = d => {
  const seen = new Set(), out = [];
  d.mine.forEach((a, i) => { if (!seen.has(a.toLowerCase())) { seen.add(a.toLowerCase()); out.push({a, mine: true, t: d.tier[i] || ''}); } });
  for (const a of d.k) if (!seen.has(a.toLowerCase())) { seen.add(a.toLowerCase()); out.push({a}); }
  if (!d.k.length) for (const a of d.deep) if (!seen.has(a.toLowerCase())) { seen.add(a.toLowerCase()); out.push({a, deep: true}); }
  return out;
};
const answerOf = d => picks[d.q] || (document.getElementById('fill').checked ? (options(d)[0] || {}).a : undefined);
let LIMIT = 60, LAST = 0;
const KEYS = new Map();  // prompt -> lowercased prompt and answers, built once
const keyOf = d => { if (!KEYS.has(d.q)) KEYS.set(d.q, (d.q + '\n' + options(d).map(o => o.a).join('\n')).toLowerCase()); return KEYS.get(d.q); };
function card(d) {
  const div = document.createElement('div'); div.className = 'p' + (picks[d.q] ? ' picked' : '');
  const opts = options(d);
  const q = document.createElement('div'); q.className = 'q'; q.textContent = d.q;
  const sm = document.createElement('small'); sm.textContent = d.cat || ''; q.appendChild(sm); div.appendChild(q);
  if (!d.k.length && d.deep.length) { const l = document.createElement('div'); l.className = 'lbl'; l.textContent = 'The game lists no One in a Krillion answer here; dashed answers are the rarest tier it lists.'; div.appendChild(l); }
  const box = document.createElement('div'); box.className = 'opts';
  const inList = opts.some(o => o.a === picks[d.q]);
  for (const o of opts) {
    const b = document.createElement('span'); b.className = 'o' + (o.mine ? ' mine' : '') + (o.deep ? ' deep' : '') + (picks[d.q] === o.a ? ' sel' : '');
    b.textContent = o.a;
    if (o.mine) { const t = document.createElement('span'); t.className = 't'; t.textContent = o.t ? '(yours, ' + (TIER[o.t] || o.t) + ')' : '(yours)'; b.appendChild(t); }
    b.onclick = () => { if (picks[d.q] === o.a) delete picks[d.q]; else picks[d.q] = o.a; save(); redraw(div, d); };
    box.appendChild(b);
  }
  div.appendChild(box);
  const cu = document.createElement('div'); cu.className = 'custom';
  const inp = document.createElement('input'); inp.placeholder = 'Or type your own answer'; inp.value = picks[d.q] && !inList ? picks[d.q] : '';
  inp.onchange = () => { const v = inp.value.trim(); if (v) picks[d.q] = v; else if (!inList) delete picks[d.q]; save(); redraw(div, d); };
  cu.appendChild(inp); div.appendChild(cu);
  return div;
}
// a pick redraws its own card only
function redraw(div, d) { div.replaceWith(card(d)); stats(); }
function stats() {
  let np = 0; for (const d of DATA) if (picks[d.q]) np++;
  document.getElementById('stats').textContent = `${LAST} match${LAST > LIMIT ? `, first ${LIMIT} drawn` : ''}; ${np} of ${DATA.length} picked`;
  document.getElementById('more').style.display = LAST > LIMIT ? '' : 'none';
}
function render() {
  const s = document.getElementById('s').value.trim().toLowerCase(), f = document.getElementById('f').value, c = document.getElementById('c').value;
  const frag = document.createDocumentFragment(); let shown = 0;
  for (const d of DATA) {
    if (c && d.cat !== c) continue;
    if (f === 'picked' && !picks[d.q]) continue;
    if (f === 'unpicked' && picks[d.q]) continue;
    if (f === 'mine' && !d.mine.length) continue;
    if (f === 'dealt' && !d.seen) continue;
    if (s && !keyOf(d).includes(s)) continue;
    if (++shown <= LIMIT) frag.appendChild(card(d));
  }
  const L = document.getElementById('list'); L.replaceChildren(frag); LAST = shown; stats();
}
const rows = () => DATA.map(d => [d.q, answerOf(d)]).filter(r => r[1]);
const clean = x => x.replace(/[\t\r\n]+/g, ' ');
const tsv = () => rows().map(r => clean(r[0]) + '\t' + clean(r[1])).join('\n') + '\n';
const csvq = x => /[",\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x;
const csv = () => 'prompt,answer\n' + rows().map(r => csvq(r[0]) + ',' + csvq(r[1])).join('\n') + '\n';
const download = (name, text) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], {type: 'text/plain;charset=utf-8'})); a.download = name; a.click(); };
document.getElementById('dl').onclick = () => download('krillion_quizlet.txt', tsv());
document.getElementById('csv').onclick = () => download('krillion_answers.csv', csv());
document.getElementById('copy').onclick = () => navigator.clipboard.writeText(tsv()).then(() => alert(rows().length + ' cards copied'));
document.getElementById('load').onclick = () => document.getElementById('file').click();
document.getElementById('file').onchange = e => {
  const f = e.target.files[0]; if (!f) return;
  f.text().then(t => {
    const byQ = new Map(DATA.map(d => [d.q.toLowerCase(), d.q])); let n = 0;
    for (const line of t.split(/\r?\n/)) {
      let q, a;
      if (line.includes('\t')) [q, a] = line.split('\t');
      else { const m = line.match(/^("(?:[^"]|"")*"|[^,]*),(.*)$/); if (!m) continue; q = m[1].replace(/^"|"$/g, '').replace(/""/g, '"'); a = m[2].replace(/^"|"$/g, '').replace(/""/g, '"'); }
      const k = byQ.get((q || '').trim().toLowerCase()); if (k && a && a.trim()) { picks[k] = a.trim(); n++; }
    }
    save(); render(); alert(n + ' picks loaded');
  });
};
let timer;
// the search waits for a pause in typing; the menus redraw at once
document.getElementById('s').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { LIMIT = 60; render(); }, 250); });
for (const id of ['f', 'c']) document.getElementById(id).addEventListener('input', () => { LIMIT = 60; render(); });
document.getElementById('more').onclick = () => { LIMIT += 200; render(); };
render();
</script></body></html>
'''
html = (html.replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('</', '<\\/'))
        .replace('__BUILT__', built).replace('__N__', f'{len(data):,}').replace('__SEEN__', f'{n_seen:,}'))
open(out, 'w').write(html)
print(out, len(data), 'prompts', n_seen, 'dealt')
