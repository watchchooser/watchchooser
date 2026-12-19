import re, scraper as S
for line in open("probe_urls.txt"):
    b, u = line.rstrip("\n").split("\t")
    try: t = S.get(u).text
    except Exception as e: print(f"## {b} ERR {str(e)[:50]}"); continue
    print(f"## {b} {u[:100]} {len(t)//1000}k")
    n=0
    for m in re.finditer(r'(?i)(\\?"price\\?"\s*:|data-price|itemprop="price"|product:price|price-?amount|on request|auf anfrage|sur demande|pre-?order|sold out|ausverkauft|notify)', t):
        s=t[max(0,m.start()-60):m.end()+110].replace("\n"," ")
        print("   >", re.sub(r"\s+"," ",s)[:210]); n+=1
        if n>=4: break
