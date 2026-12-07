# Tests the light client's two assumptions with one minted guest (io/light/guests/*.json): (1) a plain HTTPS client refreshes the
# guest's token from its cookies alone, and (2) one guest can sit in two rooms at once, each with its own player key and WebSocket.
import asyncio, glob, json, secrets, time
import aiohttp
from curl_cffi import requests as creq
H = '/home/baspring/projects/independent/krillion/io/light/'
g = json.load(open(sorted(glob.glob(H + 'guests/*.json'))[-1]))
S = creq.Session(impersonate='chrome')
for c in g['cookies']: S.cookies.set(c['name'], c['value'], domain=c['domain'])
r = S.get('https://krillion.io/api/party/token', headers={'referer': 'https://krillion.io/party'})
print('refresh', r.status_code, r.text[:160])
tok = r.json().get('token')
rooms = []; cur = None
for _ in range(12):
    d = S.get('https://party.krillion.io/rooms' + (f'?cursor={cur}' if cur else ''), headers={'origin': 'https://krillion.io'}).json()
    rooms += d.get('rooms', []); cur = d.get('nextCursor')
    if not cur: break
open_ = sorted([x for x in rooms if x['phase'] == 'lobby' and x['players'] < x['maxPlayers'] and x['maxPlayers'] >= 6], key=lambda x: -x['players'])[:2]
print('rooms', len(rooms), 'picked', [(x['code'], x['players'], x['maxPlayers']) for x in open_])
async def sit(code):
    key = secrets.token_hex(16)
    r = S.post(f'https://party.krillion.io/rooms/{code}/join', json={'name': 'average', 'character': 'krill', 'playerKey': key, 'seen': [], 'guestToken': tok},
               headers={'origin': 'https://krillion.io', 'referer': 'https://krillion.io/'})
    print(code, 'join', r.status_code, r.text[:160])
    if r.status_code != 200: return
    n = 0
    async with aiohttp.ClientSession(headers={'Origin': 'https://krillion.io', 'User-Agent': g['ua']}) as s:
        async with s.ws_connect(f'wss://party.krillion.io/rooms/{code}/ws?key={key}&token={tok}') as ws:
            t0 = time.time()
            while time.time() - t0 < 45:
                try: m = await ws.receive(timeout=15)
                except asyncio.TimeoutError: await ws.send_str(json.dumps({'t': 'ping'})); continue
                if m.type != aiohttp.WSMsgType.TEXT: print(code, 'ws', m.type); break
                n += 1; d = json.loads(m.data)
                if n <= 2: print(code, 'msg', d.get('t'), list((d.get('room') or d.get('patch') or {}).keys())[:12])
            await ws.send_str(json.dumps({'t': 'act', 'cid': 'x1', 'action': {'type': 'leave'}}))
    print(code, 'messages in 45 s:', n)
async def main(): await asyncio.gather(*[sit(x['code']) for x in open_])
asyncio.run(main())
