import re, scraper as S
for line in open("probe_urls.txt"):
    b, u = line.rstrip("\n").split("\t")
    try: t = S.get(u).text
    except Exception as e: print(f"## {b} ERR {str(e)[:50]}"); continue
    print(f"## {b} {u[-70:]} {len(t)//1000}k")
    if b == "Baltic":
        f = t.replace('\\"', '"'); h = u.rstrip("/").rsplit("/",1)[-1]; i = f.find('"handle":"%s"' % h)
        print("   BALTIC", i, re.sub(r"\s+"," ", f[i:i+2500]))
        continue
    n = 0
    for l in S.page_lines(t):
        if re.search(r"[€£$¥]|\bUSD\b|\bEUR\b|\bCHF\b|\bJPY\b|\bGBP\b|円|税込|(?i:price|preis|prix|request|anfrage|sold)", l) and len(l) < 140:
            print("   >", l[:130]); n += 1
            if n >= 6: break
