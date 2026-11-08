# Lists Firefox's accessible text nodes on the Krillion tab (AT-SPI), to read the prompt without OCR.
import pyatspi, sys, time
d = pyatspi.Registry.getDesktop(0)
apps = [d.getChildAtIndex(i) for i in range(d.childCount)]
print('apps:', [a.name for a in apps if a])
ff = [a for a in apps if a and 'irefox' in (a.name or '')]
out = []
def walk(n, depth=0):
    if n is None or depth > 60 or len(out) > 3000: return
    try:
        role = n.getRoleName(); name = n.name or ''
        txt = ''
        try:
            t = n.queryText(); txt = t.getText(0, min(t.characterCount, 200))
        except Exception: pass
        if name or txt: out.append(f'{depth} {role} | {name[:80]} | {txt[:120]}')
        for i in range(n.childCount): walk(n.getChildAtIndex(i), depth + 1)
    except Exception as e: out.append('err ' + str(e))
t0 = time.time()
for a in ff:
    for i in range(a.childCount):
        f = a.getChildAtIndex(i)
        if 'Endless' in (f.name or ''): walk(f)
print(len(out), 'nodes', round(time.time() - t0, 1), 's')
for l in out:
    if '| ' in l and 'section |  | ' not in l: print(l[:220])
