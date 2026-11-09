# Opens both pages headless, types a search letter by letter, and prints page errors and the time to the redraw.
import sys, time
from playwright.sync_api import sync_playwright
D = '/home/baspring/projects/independent/krillion/10_quizlet/'
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for f in ['krillion_picker.html', 'krillion_bank.html']:
        pg = b.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        t = time.time(); pg.goto('file://' + D + f); load = time.time() - t
        n0 = pg.locator('.p').count()
        t = time.time(); pg.type('#s', 'pizza', delay=40); pg.wait_for_timeout(400); typ = time.time() - t
        n1 = pg.locator('.p').count(); st = pg.inner_text('#stats')
        if f == 'krillion_picker.html' and n1:
            pg.locator('.p .o').first.click(); pg.wait_for_timeout(100)
            st += ' | after click: ' + pg.inner_text('#stats')
        print(f, f'load {load:.1f}s cards {n0}; typing 5 letters {typ:.1f}s (0.6s is the typing itself) cards {n1}; {st}; errors {errs}')
    b.close()
