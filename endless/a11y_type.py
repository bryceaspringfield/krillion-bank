# Test: write into the answer box by the accessibility insertText call, report the DIVE button's state, press it, and print the result.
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
for _ in range(60):
    e = []; find(fr, lambda n: n.getRoleName() == 'entry' and 'Search' not in (n.name or ''), e)
    if e: break
    time.sleep(0.5)
e = e[0]; print('entry', e.name, [s for s in e.getState().getStates()][:20])
def dive():
    b = []; find(fr, lambda n: n.getRoleName() == 'push button' and 'DIVE' in (n.name or '').upper() and 'End' not in (n.name or ''), b); return b
b = dive(); print('dive before', [(x.name, x.getState().contains(pyatspi.STATE_ENABLED), x.getState().contains(pyatspi.STATE_SENSITIVE)) for x in b])
import subprocess
et = e.queryEditableText(); t = e.queryText()
for how in ['insert', 'set', 'xsend']:
    if how == 'insert': et.insertText(0, sys.argv[1], len(sys.argv[1]))
    if how == 'set': et.setTextContents(sys.argv[1])
    if how == 'xsend':
        W = subprocess.run(['bash', '-c', "wmctrl -l | grep 'Krillion Unlimited' | head -1 | cut -d' ' -f1"], capture_output=True, text=True).stdout.strip()
        subprocess.run(['xdotool', 'type', '--window', W, '--delay', '5', sys.argv[1]])
    time.sleep(0.4); v = t.getText(0, -1); print(how, 'box now', repr(v))
    if v: break
b = dive(); print('dive after', [(x.name, x.getState().contains(pyatspi.STATE_ENABLED), x.getState().contains(pyatspi.STATE_SENSITIVE)) for x in b])
if b: print('press', b[0].queryAction().doAction(0))
time.sleep(3)
o = []; find(fr, lambda n: n.getRoleName() in ('paragraph', 'push button') , o)
print([ (n.name or n.queryText().getText(0, 80)) for n in o][:40])
