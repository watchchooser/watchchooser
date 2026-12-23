import re, json, sys
import browser_adapter as B
from bs4 import BeautifulSoup
with B.Session() as s:
    home = s.render("https://www.citizenwatch.com/", scrolls=1)
    soup = BeautifulSoup(home, "html.parser")
    links = sorted({a["href"] for a in soup.find_all("a", href=True)})
    print("HOME links", len(links)); [print("  L", l) for l in links if "watch" in l.lower() or "collection" in l.lower() or "men" in l.lower()][:0]
    cats = [l for l in links if re.search(r"/(mens|womens|men|women|collections?|eco-drive|watches)", l, re.I)][:12]
    print("CATS", cats)
    prods = []
    for c in cats[:6]:
        u = c if c.startswith("http") else "https://www.citizenwatch.com" + c
        try: h = s.render(u, scrolls=4)
        except Exception as e: print("ERR", u, type(e).__name__); continue
        ps = sorted({a["href"] for a in BeautifulSoup(h, "html.parser").find_all("a", href=True) if re.search(r"[A-Z]{2}\d{4}-\d{2}[A-Z]|\.html", a["href"])})
        print("CAT", u, len(ps), ps[:4]); prods += ps
        if len(prods) > 8: break
    seen = 0
    for p in dict.fromkeys(prods):
        if not re.search(r"[A-Z]{2}\d{4}", p, re.I): continue
        u = p if p.startswith("http") else "https://www.citizenwatch.com" + p
        try: h = s.render(u, scrolls=1)
        except Exception as e: print("ERR", u, type(e).__name__); continue
        t = BeautifulSoup(h, "html.parser")
        ld = [x.string for x in t.find_all("script", type="application/ld+json") if x.string and "offers" in x.string]
        txt = t.get_text("\n", strip=True)
        pr = re.findall(r"\$\s?[\d,]+(?:\.\d\d)?", txt)[:5]
        print("PROD", u, "| h1:", (t.find("h1").get_text(" ", strip=True) if t.find("h1") else None), "| prices:", pr, "| ldoffers:", (ld[0][:300] if ld else None))
        seen += 1
        if seen >= 5: break
