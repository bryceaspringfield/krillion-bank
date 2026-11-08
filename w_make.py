# Runs on the work laptop (chat Chrome, CDP 9360): creates a Quizlet set from DECK (term TAB definition, one card a line).
# The create page saves the first CHUNK cards; each further chunk goes in through the edit page's Import box.
# Usage: w_make.py DECK META.json   (META: {"title": ..., "description": ...}); prints the new set URL
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w_hold import hold, open_page
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
cards = open(sys.argv[1], encoding='utf-8').read().rstrip('\n').split('\n')
meta = json.load(open(sys.argv[2], encoding='utf-8'))
CHUNK = 300
JS_CLICK = """(name) => { const b = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === name && b.getBoundingClientRect().width > 0
  ); if (!b) return null; b.scrollIntoView({block: 'center'}); const q = b.getBoundingClientRect();
  return [q.left + q.width / 2, q.top + q.height / 2]; }"""

with sync_playwright() as pw:
    page = open_page(pw)

    def clear():
        hold(page)
        for name in ('Continuar estudiando', 'Continue studying'):
            b = page.get_by_role('button', name=name)
            if b.count() and b.first.is_visible():
                b.first.click(); time.sleep(2)
        c = page.get_by_role('button', name=re.compile('^(Cerrar cuadro|Close)$'))
        if c.count() and c.first.is_visible():
            c.first.click(); time.sleep(1)

    def click(name):
        r = page.evaluate(JS_CLICK, name)
        if r is None:
            raise SystemExit(f'no {name} button')
        page.mouse.click(*r)

    def import_cards(chunk):
        page.get_by_role('button', name=re.compile('^(Importar|Import)$')).first.click(); time.sleep(3)
        page.locator('textarea[placeholder^="Palabra 1"], textarea[placeholder^="Word 1"]').fill('\n'.join(chunk))
        page.locator('input[name=cardSeparatorOption][value=tab]').check(force=True)
        page.locator('input[name=delimiterOption][value=newline]').check(force=True)
        time.sleep(4)
        prev = re.findall(r'(?:Vista previa|Preview) (\d+) (?:fichas|cards)', page.inner_text('body'))
        if prev != [str(len(chunk))]:
            page.screenshot(path=os.path.join(HERE, 'w_make_preview.png')); raise SystemExit(f'preview {prev}, expected {len(chunk)}')
        page.get_by_role('button', name=re.compile('^(Importar|Import)$')).last.click()
        time.sleep(10); clear()

    def make():
        page.goto('https://quizlet.com/create-set', wait_until='domcontentloaded'); time.sleep(8); clear()
        # an unsaved draft from an earlier try comes back on the create page: delete it first
        if page.locator('[contenteditable=true]').count() > 4:
            page.get_by_role('button', name='Eliminar', exact=True).first.click(); time.sleep(2)
            dlg = page.get_by_role('dialog').last
            dlg.get_by_role('button', name=re.compile('Eliminar|Borrar|Delete')).last.click(); time.sleep(6)
            page.goto('https://quizlet.com/create-set', wait_until='domcontentloaded'); time.sleep(8); clear()
            print('draft deleted; fields now', page.locator('[contenteditable=true]').count(), flush=True)
        ti = page.get_by_placeholder('Introduce un título', exact=False).first
        ti.click(); page.keyboard.press('Control+A'); page.keyboard.press('Backspace'); time.sleep(1)
        page.keyboard.type(meta['title'], delay=40); time.sleep(1); page.keyboard.press('Tab'); time.sleep(2)
        page.get_by_placeholder('Añade una descripción…').fill(meta['description'])
        import_cards(cards[:CHUNK])
        click('Crear')
        for _ in range(40):
            time.sleep(3); clear()
            if 'create-set' not in page.url and 'autosaved' not in page.url:
                break
        m = re.search(r'quizlet\.com/(\d+)', page.url)
        if not m:
            page.screenshot(path=os.path.join(HERE, 'w_make_create.png')); raise SystemExit(f'not created: {page.url}')
        print('created', m.group(1), 'with', min(CHUNK, len(cards)), 'cards', flush=True)
        return m.group(1)

    # w_make.py DECK META.json SET_ID START adds cards from START on to an existing set
    set_id, start = (sys.argv[3], int(sys.argv[4])) if len(sys.argv) > 4 else (make(), CHUNK)
    for i in range(start, len(cards), CHUNK):
        page.goto(f'https://quizlet.com/{set_id}/edit', wait_until='domcontentloaded'); time.sleep(8); clear()
        import_cards(cards[i:i + CHUNK])
        click('Listo'); time.sleep(10); clear()
        print('added', min(i + CHUNK, len(cards)), flush=True)
    print('URL', f'https://quizlet.com/{set_id}', flush=True)
