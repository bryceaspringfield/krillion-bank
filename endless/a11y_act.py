# Test: press a button by its accessibility action (no focus, no mouse), then list the entry and buttons a second later.
import pyatspi, sys, time
d = pyatspi.Registry.getDesktop(0)
ff = next(d.getChildAtIndex(i) for i in range(d.childCount) if d.getChildAtIndex(i).name == 'Firefox')
fr = next(ff.getChildAtIndex(j) for j in range(ff.childCount) if 'Endless' in (ff.getChildAtIndex(j).name or ''))
def find(n, pred, out, d=0):
    if d > 40: return
    try:
        if pred(n): out.append(n)
        for i in range(n.childCount): find(n.getChildAtIndex(i), pred, out, d + 1)
    except Exception: pass
b = []; find(fr, lambda n: n.getRoleName() == 'push button' and sys.argv[1] in (n.name or ''), b)
a = b[0].queryAction(); print('actions', [a.getName(i) for i in range(a.nActions)]); print('do', a.doAction(0))
time.sleep(2)
o = []; find(fr, lambda n: n.getRoleName() in ('entry', 'push button', 'heading'), o)
for n in o: print(n.getRoleName(), '|', (n.name or '')[:80])
