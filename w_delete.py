# Runs on the work laptop (chat Chrome, CDP 9360): deletes a Quizlet set through its page's Más menu.  Usage: w_delete.py SET_ID
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w_hold import hold, open_page
from playwright.sync_api import sync_playwright
set_id = sys.argv[1]
with sync_playwright() as pw:
    page = open_page(pw)
    confirm = page.get_by_role('dialog').get_by_role('button', name=re.compile('borrar esta|delete this', re.I))
    if set_id in page.url and confirm.count():
        print('dialog already open', flush=True); confirm.last.click(); time.sleep(8)
        r = page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded'); time.sleep(5)
        print('after delete: status', r.status if r else None, page.url, page.title()[:60], flush=True); raise SystemExit
    page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded'); time.sleep(8); hold(page)
    more = page.get_by_role('button', name=re.compile('^(Más|More)$'))
    for _ in range(12):
        if more.count():
            break
        hold(page); time.sleep(5)
    print('title', page.title()[:60], flush=True)
    more.first.click(); time.sleep(2)
    page.get_by_text(re.compile('^(Borrar|Eliminar|Delete)$')).first.click(); time.sleep(3)
    dlg = page.get_by_role('dialog').last
    print('dialog:', dlg.inner_text()[:600].replace('\n', ' | '), flush=True)
    print('dialog buttons:', [b.inner_text()[:40] for b in dlg.get_by_role('button').all()], 'inputs', dlg.locator('input').count(), flush=True)
    for cb in dlg.locator('input[type=checkbox]').all(): cb.check()
    dlg.get_by_role('button', name=re.compile('borrar|eliminar|delete', re.I)).last.click(); time.sleep(4)
    page.screenshot(path=os.path.dirname(os.path.abspath(__file__)) + f'/logs/delete_{set_id}.png')
    print('after click:', [d.inner_text()[:200].replace('\n', ' | ') for d in page.get_by_role('dialog').all()], flush=True)
    time.sleep(10)
    r = page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded'); time.sleep(5)
    print('after delete: status', r.status if r else None, page.url, page.title()[:60], flush=True)
