import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w_hold import hold, open_page
from playwright.sync_api import sync_playwright
set_id = sys.argv[1]
with sync_playwright() as pw:
    page = open_page(pw)
    confirm = page.get_by_role('dialog').get_by_role('button', name=re.compile('borrar esta|delete this', re.I))
    if set_id in page.url and confirm.count():
        print('dialog already open', flush=True); confirm.last.click()
        for _ in range(8):
            if not page.get_by_role('dialog').count():
                break
            time.sleep(1)
        r = page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded'); time.sleep(5)
        print('after delete: status', r.status if r else None, page.url, page.title()[:60], flush=True); raise SystemExit
    page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded')
    more = page.get_by_role('button', name=re.compile('^(Más|More)$'))
    for _ in range(8):
        if more.count():
            break
        time.sleep(1)
    hold(page)
    for _ in range(12):
        if more.count():
            break
        hold(page); time.sleep(5)
    print('title', page.title()[:60], flush=True)
    more.first.click()
    dele = page.get_by_text(re.compile('^(Borrar|Eliminar|Delete)$'))
    for _ in range(2):
        if dele.count():
            break
        time.sleep(1)
    dele.first.click()
    for _ in range(3):
        if page.get_by_role('dialog').count():
            break
        time.sleep(1)
    dlg = page.get_by_role('dialog').last
    print('dialog:', dlg.inner_text()[:600].replace('\n', ' | '), flush=True)
    print('dialog buttons:', [b.inner_text()[:40] for b in dlg.get_by_role('button').all()], 'inputs', dlg.locator('input').count(), flush=True)
    for cb in dlg.locator('input[type=checkbox]').all(): cb.check()
    dlg.get_by_role('button', name=re.compile('borrar|eliminar|delete', re.I)).last.click()
    for _ in range(4):
        if not page.get_by_role('dialog').count():
            break
        time.sleep(1)
    page.screenshot(path=os.path.dirname(os.path.abspath(__file__)) + f'/logs/delete_{set_id}.png')
    print('after click:', [d.inner_text()[:200].replace('\n', ' | ') for d in page.get_by_role('dialog').all()], flush=True)
    time.sleep(10)
    r = page.goto(f'https://quizlet.com/{set_id}', wait_until='domcontentloaded'); time.sleep(5)
    print('after delete: status', r.status if r else None, page.url, page.title()[:60], flush=True)
