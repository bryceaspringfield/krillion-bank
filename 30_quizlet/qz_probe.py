import sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w_hold import hold, open_page
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    page = open_page(pw); time.sleep(6); hold(page)
    print('latest:', page.url, page.title()[:60], 'signed in' if page.get_by_text('Tu biblioteca').count() else 'NOT signed in', flush=True)
    page.goto('https://quizlet.com/create-set', wait_until='domcontentloaded')
    for _ in range(8):
        if page.get_by_placeholder('Introduce un título', exact=False).count():
            break
        time.sleep(1)
    hold(page)
    print('create:', page.url, 'fields', page.locator('[contenteditable=true]').count(), 'title box', page.get_by_placeholder('Introduce un título', exact=False).count(), flush=True)
    page.screenshot(path='qz_probe.png')
