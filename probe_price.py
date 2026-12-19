import re, scraper as S
t = S.get("https://baltic-watches.com/en/products/scalegraph-champagne").text
f = t.replace('\\"', '"')
for m in list(re.finditer(r'"price":\{"amount":"[\d.]+"', f))[:40]:
    print("BP", m.start(), re.sub(r"\s+"," ", f[max(0,m.start()-230):m.end()+160]))
print("DP", [m.start() for m in re.finditer('detailedProducts', f)][:5], [m.start() for m in re.finditer('"handle":"scalegraph-champagne"', f)])
t = S.get("https://frederiqueconstant.com/ja/watches/collection/women/women_classics/fc-303hlbn3b6/").text
L = S.page_lines(t)
for i,l in enumerate(L):
    if l == "CHF": print("FC", i, L[max(0,i-3):i+3])
for m in list(re.finditer(r'(?i)"price"\s*:|product:price|"sku"', t))[:6]: print("FCJ", re.sub(r"\s+"," ", t[max(0,m.start()-100):m.end()+120]))
