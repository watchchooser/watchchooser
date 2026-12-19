import re, scraper as S
def sq(t): return re.sub(r"\s+", " ", t)
for p in ["/en/watches/tradition/tradition-gmt-7067/7067ptnm5w6", "/en/watches/tradition/tradition-7038/7038bbn97v6d0"]:
    t = S.get("https://www.breguet.com" + p).text
    print("=====", p)
    for m in re.finditer(r'class="js-price variant-hero__price" data-nid="(\d+)"', t):
        print("  NID", m.group(1), "CTX", sq(t[max(0, m.start()-700): m.start()])[-520:])
    print("  ALLNID", [(m.group(1), m.start()) for m in re.finditer(r'data-nid="(\d+)"', t)])
    print("  CURRENT", [sq(t[m.start()-200:m.end()+80]) for m in re.finditer(r'data-variant-is-current-param="true"', t)][:3])
    print("  SKU", re.findall(r'"sku": "([^"]+)"', t)[:3], "CANON", re.findall(r'rel="canonical" href="([^"]+)"', t))
