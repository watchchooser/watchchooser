"""One-off probe (not part of the site build): print what Citizen's regional sites look like so the reader can be written."""
import re
from playwright.sync_api import sync_playwright
SITES = ["https://www.citizen.com.hk/html/en/", "https://www.citizenwatch-global.com/", "https://www.citizenwatch.co.uk/", "https://www.citizenwatch.eu/"]
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36")
    for u in SITES:
        pg = ctx.new_page()
        try:
            r = pg.goto(u, wait_until="domcontentloaded", timeout=40000); pg.wait_for_timeout(4000)
            links = pg.eval_on_selector_all("a[href]", "e=>[...new Set(e.map(a=>a.href))]")
            prod = [l for l in links if re.search(r"/(product|products|watch|watches|collection|model|series|item|detail)", l, re.I)]
            print("SITE", u, r.status if r else None, "title:", pg.title(), "links:", len(links), "productlike:", len(prod))
            for l in prod[:25]: print("   ", l)
            if prod:
                q = ctx.new_page(); q.goto(prod[-1], wait_until="domcontentloaded", timeout=40000); q.wait_for_timeout(4000)
                print("SAMPLE PAGE", prod[-1], "| title:", q.title()); print(re.sub(r"\n+", " | ", q.inner_text("body"))[:1800]); q.close()
        except Exception as e: print("ERR", u, str(e)[:200])
        pg.close()
    b.close()
