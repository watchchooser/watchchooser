import os, re, scraper as S
def sq(t): return re.sub(r"\s+", " ", t)
for u in os.environ["URLS"].split():
    try:
        r = S.get(u); print("=====", u, r.status_code, sq(r.text)[:500])
    except Exception as e: print("=====", u, "ERR", e)
# a few real product pages: read data-nid and ask the price endpoint
pages = ["/en/watches/tradition/tradition-gmt-7067/7067ptnm5w6", "/en/watches/tradition/tradition-7038/7038bbn97v6d0",
         "/en/watches/tradition/tradition-tourbillon-7047/7047ptyy5zusl", "/en/watches/tradition/tradition-seconde-retrograde-7037/7037bbyb5v6"]
for p in pages:
    t = S.get("https://www.breguet.com" + p).text
    nids = re.findall(r'class="js-price variant-hero__price" data-nid="(\d+)"', t) or re.findall(r'data-nid="(\d+)"', t)[:2]
    for n in sorted(set(nids))[:3]:
        for pre in ("/en/api/pim/variant/", "/api/pim/variant/"):
            try:
                r = S.get("https://www.breguet.com" + pre + n + "/price"); print("  PRICE", p.split("/")[-1], n, pre, r.status_code, sq(r.text)[:300]); break
            except Exception as e: print("  PRICE", p.split("/")[-1], n, pre, "ERR", str(e)[:80])
