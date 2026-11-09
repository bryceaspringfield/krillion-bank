# Prints the visible button texts of the Krillion tab in the chat Chrome and saves a screenshot to ~/krillion/peek.png.
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    br = pw.chromium.connect_over_cdp('http://localhost:9360')
    p = next(p for c in br.contexts for p in c.pages if 'playdaily.org/krillion' in p.url)
    print(p.url, p.evaluate("() => [...document.querySelectorAll('button')].filter(b => b.offsetParent).map(b => b.innerText.trim().slice(0, 30))"))
    p.screenshot(path='/home/user/krillion/peek.png')
