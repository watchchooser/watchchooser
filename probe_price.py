import os, re, sys, scraper as S
def sq(t): return re.sub(r"\s+", " ", t)
for u in os.environ["URLS"].split():
    try: r = S.get(u)
    except Exception as e: print("=====", u, "ERR", e); continue
    t = r.text; print("=====", u, r.status_code, len(t))
    if "breguet" in u:
        js = S.get("https://www.breguet.com/themes/custom/breguet/dist/app.js?v=1.48").text
        m = re.search(r'formatted_price', js)
        print("  BEFORE", sq(js[max(0, m.start()-1600): m.start()+60]))
        print("  URLS", sorted(set(re.findall(r'["\'](/(?:en/)?(?:api|ajax|variant|watch|price)[\w/.{}$?=&-]*)["\']', js)))[:40])
    else:
        print("  PRICEKEYS", len(re.findall(r'\\?"price\\?":', t)), len(re.findall(r'compareAt', t)))
        for m in list(re.finditer(r'\\?"(?:price|priceV2|compareAtPrice)\\?":', t))[:3]:
            print("  PK", sq(t[max(0, m.start()-200): m.end()+200]))
        for m in list(re.finditer(r'(?i)(storefront\w*\\?"?:?\\?"?[\w-]{0,40}|[\w.-]*myshopify[\w.-]*|graphql\.json|accessToken[^,]{0,60}|checkoutDomain[^,]{0,60})', t))[:10]:
            print("  SHOP", m.group(0)[:140])
        chunks = re.findall(r'src="(/_next/static/[^"]+\.js)"', t)
        print("  CHUNKS", len(chunks))
        for c in chunks[:80]:
            try: js = S.get("https://baltic-watches.com" + c).text
            except Exception: continue
            for m in list(re.finditer(r'(?i)(graphql\.json|api/\d{4}-\d{2}|storefront-access-token|X-Shopify-Storefront|/api/[a-z-]*(?:price|product|variant)[\w/-]*)', js))[:3]:
                print("  CHUNKHIT", c, sq(js[max(0, m.start()-200): m.end()+250]))
