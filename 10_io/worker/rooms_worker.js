// The live page's room list (2026-11-09): party.krillion.io/rooms answers CORS for krillion.io only, so the page on github.io reads it
// through this Worker. GET /rooms walks every page of the public list (50 rooms a page) and answers one JSON array, cached 3 s for
// every viewer; no other path or method is served, so the Worker is no open relay.
const SITE = 'https://bryceaspringfield.github.io';
const HDR = { origin: 'https://krillion.io', referer: 'https://krillion.io/party', 'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/155.0.0.0 Safari/537.36' };
const cors = { 'access-control-allow-origin': SITE, 'access-control-allow-methods': 'GET', 'vary': 'origin' };
export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    if (req.method !== 'GET' || u.pathname !== '/rooms') return new Response('not found', { status: 404, headers: cors });
    const key = new Request('https://cache.local/rooms'); const cache = caches.default;
    let hit = await cache.match(key);
    if (hit) { const r = new Response(hit.body, hit); for (const [k, v] of Object.entries(cors)) r.headers.set(k, v); return r; }
    const rooms = []; let cur = null, pages = 0;
    while (pages < 45) {
      const r = await fetch('https://party.krillion.io/rooms' + (cur ? '?cursor=' + encodeURIComponent(cur) : ''), { headers: HDR });
      if (!r.ok) break;
      const d = await r.json(); pages++;
      rooms.push(...(d.rooms || [])); cur = d.nextCursor || d.cursor;
      if (!cur || !(d.rooms || []).length) break;
    }
    const body = JSON.stringify({ t: Date.now(), pages, rooms });
    const res = new Response(body, { headers: { 'content-type': 'application/json', 'cache-control': 'max-age=3', ...cors } });
    ctx.waitUntil(cache.put(key, new Response(body, { headers: { 'content-type': 'application/json', 'cache-control': 'max-age=3' } })));
    return res;
  }
};
