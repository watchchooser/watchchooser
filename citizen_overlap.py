import json, pathlib, citizen, browser_adapter as B
from bs4 import BeautifulSoup
from urllib.parse import urljoin
US = citizen.US
with B.Session() as s:
    home = s.render(US + "/", scrolls=1)
    cats = sorted({urljoin(US, a["href"]) for a in BeautifulSoup(home, "html.parser").find_all("a", href=True) if "/us/en/collection/" in a["href"]})
    us = {}
    for c in cats:
        try: h = s.render(c, scrolls=15)
        except Exception as e: print("ERR", c, type(e).__name__); continue
        n = citizen.us_refs(h); print("USCAT", c.rsplit("/", 1)[1], len(n)); [us.setdefault(r, c) for r in n]
    eu = {}
    for st in citizen.START:
        try: h = s.render(st, scrolls=15)
        except Exception as e: print("ERR", st, type(e).__name__); continue
        n = citizen.product_links(h, st); print("EUCAT", st.rsplit("/", 2)[1], len(n))
        for u in n: eu.setdefault(u.rstrip("/").rsplit("/", 1)[1].upper(), u)
    both = sorted(set(us) & set(eu))
    print("OVERLAP us", len(us), "eu", len(eu), "both", len(both), "us_only", len(set(us) - set(eu)), "eu_only", len(set(eu) - set(us)))
    print("BOTH", both[:40]); print("USONLY", sorted(set(us) - set(eu))[:40]); print("EUONLY", sorted(set(eu) - set(us))[:40])
    # same model, different suffix? compare the part before the dash
    stem = lambda r: r.split("-")[0]
    print("STEM_BOTH", len({stem(r) for r in us} & {stem(r) for r in eu}))
