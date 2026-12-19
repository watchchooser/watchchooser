import re, json, scraper as S
def sq(t): return re.sub(r"\s+", " ", t)
money = re.compile(r'(?:€|CHF|\$|USD|EUR|£|GBP)\s?\d[\d,. \']{2,9}|\d[\d,. \']{2,9}\s?(?:€|CHF|USD|EUR|£|GBP)')
for line in open("probe_urls.txt"):
    b, u = line.rstrip("\n").split("\t")
    try: r = S.get(u)
    except Exception as e: print(f"## {b} | {u[:80]} | ERR {str(e)[:60]}"); continue
    t = r.text; sig = []
    try:
        import generic_adapter as G; p=G.product_from_page(u,t); pp=(p or {}).get('price'),(p or {}).get('currency')
    except Exception as e: pp='EXC '+str(e)[:50]
    sig.append('PFP='+str(pp))
    ld = re.findall(r'(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>', t)
    if any('"offers"' in x for x in ld): sig.append("ldoffers")
    if re.search(r'(?i)(product:price:amount|itemprop="price")', t): sig.append("metaprice")
    if re.search(r'data-(?:product-)?price\s*=', t): sig.append("dataprice")
    if re.search(r'\\?"price\\?":\s*\\?"?\{?\\?"?(?:amount|\d)', t): sig.append("jsonprice")
    if re.search(r'__NEXT_DATA__|__next_f', t): sig.append("next")
    if re.search(r'(?i)on request|auf anfrage|sur demande|price upon|contact us for|preis auf|request.{0,12}price', t): sig.append("onrequest")
    if re.search(r'--[.,]-|\bXX[.,]XX\b|0[.,]00\s?(?:€|\$)', t): sig.append("placeholder")
    m = money.findall(re.sub(r'(?is)<(script|style)[^>]*>.*?</\1>', ' ', t))[:3]
    print(f"## {b} | {u[:90]} | {r.status_code} {len(t)//1000}k | {','.join(sig) or '-'} | static-money={m}")
