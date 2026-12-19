import os, re, json, scraper as S
def sq(t): return re.sub(r"\s+", " ", t)
js = S.get("https://www.breguet.com/themes/custom/breguet/dist/app.js?v=1.48").text
for m in list(re.finditer(r'key:"getVariantPrice"', js))[:1]:
    print("  DEF", sq(js[m.start(): m.start()+1400]))
for m in list(re.finditer(r'"/price', js))[:3]:
    print("  PRICEURL", sq(js[max(0, m.start()-500): m.start()+400]))
for u in os.environ["URLS"].split():
    try:
        r = S.get(u); print("=====", u, r.status_code, sq(r.text)[:600])
    except Exception as e: print("=====", u, "ERR", e)
