import generic_adapter as G, scraper as S
for line in open("probe_urls.txt"):
    b, u = line.rstrip("\n").split("\t")
    try:
        r = S.get(u); p = G.product_from_page(u, r.text)
        print(f"## {b} | {u[-50:]} | {None if not p else (p['price'], p['currency'], p['available'])}")
    except Exception as e: print(f"## {b} | ERR {str(e)[:60]}")
