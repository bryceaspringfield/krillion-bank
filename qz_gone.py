# Opens each set ID given (press-and-hold check passed) and prints its status and title, to confirm a deleted set is gone.
import sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from w_hold import hold, open_page
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    page = open_page(pw); time.sleep(5); hold(page)
    for sid in sys.argv[1:]:
        r = page.goto('https://quizlet.com/' + sid, wait_until='domcontentloaded'); time.sleep(6); hold(page); time.sleep(3)
        print(sid, r.status if r else None, page.url, page.title()[:80], flush=True)
