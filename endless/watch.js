() => { if (window.__krw2) return 'present'; window.__krw2 = 1; window.__kr2 = {}; let q = '';
  const T = ['ONE IN A KRILLION', 'DEEP CUT', 'RARE', 'SCHOOLER', 'TOO CLEVER', 'PLANKTON', 'NO CATCH'];
  const scan = () => { const t = document.body.innerText.split('\n').map(x => x.trim()).filter(x => x);
    const a = t.indexOf('▼ rarer answers sink deeper ▼'); if (a > 0) q = t[a - 1];
    const i = t.findIndex(x => /^Everyone.s answers$/.test(x) || x === 'No catch this time.' || /^You said /.test(x)); if (i < 0 || !q) return;
    const m = window.__kr2[q] || (window.__kr2[q] = {});
    for (let j = i + 2; j + 1 < t.length && t[j] !== 'EMOTES'; j++)
      if (T.includes(t[j].toUpperCase()) && /^(\+\d+|0)$/.test(t[j + 1]) && /^\d+$/.test(t[j - 3] || '')) {
        const ans = t[j - 1]; if (ans === '...' || ans === '…' || !ans) continue; m[t[j - 3]] = [ans, t[j].toUpperCase(), t[j + 1]]; } };
  new MutationObserver(scan).observe(document.body, {childList: true, subtree: true, characterData: true}); scan(); return 'installed'; }
