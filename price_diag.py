"""Why does a brand's page show a price that we publish without? One look at 2 priceless watches per brand (20 Dec 2026).

For each brand in price_diag_request.json: loads the PUBLISHED catalogue, takes up to two watches with no price, downloads
the product page with the scraper's own polite fetcher, and reports which of the price readers (JSON-LD offers, meta tags,
dataLayer, the two text readers, the full product_from_page) finds a price, plus a few short price-looking lines and
page-shape hints (JavaScript shell, embedded JSON with a price). Report only; nothing is changed. Output: price_diag_report.md
"""
import collections, json, re, sys
import scraper as S, generic_adapter as G, verify_sample as vs, review

PRICEY = re.compile(r"(?:[€£$¥]|\b(?:USD|EUR|GBP|CHF|JPY|CAD|AUD|PLN|SEK|SGD|PHP)\b)\s?\d|\d\s?(?:[€£$¥]|\b(?:USD|EUR|GBP|CHF|JPY|CAD|AUD|PLN|SEK|SGD|PHP)\b)|price|preis|prix", re.I)

def look(w):
    url = w["url"]
    try: r = S.get(url); html = r.text; status = r.status_code
    except Exception as e: return {"url": url, "error": str(e)[:80]}
    lines = S.page_lines(html)
    out = {"url": url, "status": status, "bytes": len(html), "lines": len(lines)}
    prods = G.jsonld_products(html)
    out["jsonld"] = bool(prods); out["jsonld_price"] = G._price(prods[0].get("offers"))[:2] if prods else None
    out["meta"] = G.meta_price(html); out["datalayer"] = G.datalayer_price(html)
    out["text_old"] = G._text_price(lines[:150]); out["text_all"] = G.text_price_all(lines)
    try:
        p = G.product_from_page(url, html); out["adapter"] = (p.get("price"), p.get("currency")) if p else "not a product page"
    except Exception as e: out["adapter"] = "error " + str(e)[:60]
    out["json_price_in_html"] = len(re.findall(r'"price"\s*:\s*"?[\d.,]+', html))
    out["shell"] = len(lines) < 25 or bool(re.search(r"__NEXT_DATA__|window\.__NUXT__|id=\"root\"|id=\"__next\"", html)) and len(lines) < 80
    out["snips"] = [l[:100] for l in lines if PRICEY.search(l) and len(l) < 160][:5]
    return out

def main():
    req = json.load(open("price_diag_request.json")); brands = set(req["brands"])
    by = collections.defaultdict(list)
    for w in vs.load():
        if w.get("brand") in brands and w.get("url") and review.price(w) is None: by[w["brand"]].append(w)
    rep = ["# Price diagnosis", "", "| brand | priceless | status | JSON-LD | meta | dataLayer | text-old | text-all | adapter | json price | JS shell |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    notes = []
    for b in sorted(brands):
        ws = by.get(b, [])
        if not ws: rep.append(f"| {b} | 0 | not in published catalogue without a price |||||||||"); continue
        for w in ws[:2]:
            o = look(w)
            if "error" in o: rep.append(f"| {b} | {len(ws)} | error {o['error']} |||||||||"); continue
            f = lambda v: "-" if not v or v == (None, None) else str(v)[:28]
            rep.append(f"| {b} | {len(ws)} | {o['status']} | {f(o['jsonld_price'])} | {f(o['meta'])} | {f(o['datalayer'])} | {f(o['text_old'])} | {f(o['text_all'])} | {f(o['adapter'])} | {o['json_price_in_html']} | {'yes' if o['shell'] else 'no'} |")
            notes.append(f"- **{b}** {w['url'].split('/')[-1][:50]} ({o['bytes']//1000} kB, {o['lines']} lines): " + " / ".join(o["snips"]))
    rep += ["", "Price-looking lines per page (first 5):", ""] + notes
    open("price_diag_report.md", "w").write("\n".join(rep) + "\n"); print("\n".join(rep[:60]))

if __name__ == "__main__": main()
