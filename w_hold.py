# PerimeterX's press-and-hold check on Quizlet: holds the button until the page moves on.
import time
def hold(page):
    shown = lambda: page.locator('#px-captcha').count() > 0 and (page.get_by_text('Press & Hold').count() + page.get_by_text('Mantén presionado').count()
                                                             + page.get_by_text('Mantenga pulsado').count()) > 0
    if not shown():
        return False
    el = page.locator('#px-captcha')
    el.wait_for(timeout=15000); time.sleep(2)
    bb = el.bounding_box()
    x, y = bb['x'] + bb['width'] / 2, bb['y'] + bb['height'] / 2
    page.mouse.move(x - 40, y + 10, steps=8); page.mouse.move(x, y, steps=8)
    page.mouse.down()
    for _ in range(30):
        time.sleep(1)
        if not shown():
            break
    time.sleep(1.5)
    page.mouse.up()
    time.sleep(6)
    print('press-and-hold check', 'passed' if not shown() else 'still shown', flush=True)
    return True


def open_page(pw):
    """The Quizlet tab: on the cluster (QZ_STATE names the saved cookies) real Chrome on the job's virtual display, else the laptop's chat Chrome."""
    import json, os, subprocess, tempfile, time as t
    st = os.environ.get('QZ_STATE')
    if st:
        s = json.load(open(st)); port = 9500 + os.getpid() % 400
        prof = tempfile.mkdtemp(prefix='qz_', dir='/tmp')
        subprocess.Popen([os.path.expanduser('~/opt/chrome/opt/google/chrome/chrome'), f'--remote-debugging-port={port}', f'--user-data-dir={prof}',
                          '--no-first-run', '--no-default-browser-check', '--lang=es-ES', '--window-size=1400,1000', 'about:blank'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                b = pw.chromium.connect_over_cdp(f'http://localhost:{port}', timeout=10000); break
            except Exception:
                t.sleep(1)
        ctx = b.contexts[0]
        ctx.add_cookies([c for c in s['cookies'] if not c['name'].startswith('_px')])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto('https://quizlet.com/latest', wait_until='domcontentloaded')
    else:
        ctx = pw.chromium.connect_over_cdp('http://localhost:9360', timeout=300000).contexts[0]
        page = next(p for p in ctx.pages if 'quizlet.com' in p.url)
    page.set_default_timeout(300000); page.set_default_navigation_timeout(300000)
    return page
