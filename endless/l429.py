import json, time
from curl_cffi import requests
H={'referer':'https://playdaily.org/krillion','origin':'https://playdaily.org'}
s=requests.Session(impersonate='chrome')
d=s.post('https://playdaily.org/api/krillion/deal',json={'mode':'classic','recent':[]},headers=H,timeout=20)
print('deal', d.status_code)
d=d.json(); p=d['prompts'][0]['id']
r=s.post('https://playdaily.org/api/krillion/answer',json={'promptId':p,'ticket':d['tickets'][p],'answer':'zzqq'},headers=H,timeout=20)
print('fresh ticket', r.status_code, r.text[:200], {k: v for k, v in r.headers.items() if k.lower() in ('retry-after', 'x-ratelimit-limit', 'x-ratelimit-remaining', 'x-ratelimit-reset', 'server', 'x-vercel-id', 'cf-ray')})
