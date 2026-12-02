"""Find out WHY brands produced no watches in the last scrape.

For every registry brand with no watch in the catalogue (or the brands named with --brands) it records, politely
(robots.txt honoured, one request per second per site, a handful of requests per brand):
  - home page: status, redirects, server, bot-challenge markers, whether it looks like a JavaScript shell
  - robots.txt: is crawling disallowed?
  - machine-readable feeds: Shopify products.json, WooCommerce Store API, Squarespace ?format=json
  - sitemap: how many URLs, how many look like product pages, and what a few of those pages contain
    (JSON-LD Product, parsable specs, JavaScript shell)
and gives each brand one verdict. Output: diagnosis.json  (+ a summary table on stdout).

Usage: python3 diagnose.py [--brands "A,B"] [--workers 12] [--limit N] [--out diagnosis.json]
"""
import argparse, collections, json, re, sys, pathlib
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import scraper as S
import generic_adapter as G

# Loose words ("captcha", "akamai", "access denied") also appear in the scripts of perfectly normal pages, so on a
# page that loaded (status 200) only a *challenge page* counts: short, and carrying a strong marker.
CHALLENGE = re.compile(r"just a moment|cf-chl|cf-mitigated|attention required|px-captcha|perimeterx|datadome|"
                       r"akamai|access denied|errors\.edgesuite|incapsula|imperva|captcha|bot detection|"
                       r"pardon our interruption|request unsuccessful", re.I)
STRONG_CHALLENGE = re.compile(r"just a moment|cf-chl-|attention required|px-captcha|datadome|pardon our interruption|"
                              r"errors\.edgesuite|request unsuccessful|checking your browser", re.I)

def is_challenge(code, body, hdr):
    if hdr.get("cf-mitigated"): return True
    if code in (401, 403, 429, 503): return bool(CHALLENGE.search(body[:20000])) or code in (403, 429)
    if code == 200: return len(body) < 30000 and bool(STRONG_CHALLENGE.search(body[:30000])) and js_shell(body)
    return False

def fetch(url, **kw):
    """(status, text, headers) without raising; None status when the request itself failed."""
    try:
        S._space_out(urlparse(url).netloc.lower(), S.DELAY)
        r = S.SESSION.get(url, timeout=20, **kw)
        return r.status_code, r.text[:400000], r.headers
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"[:200], {}

def js_shell(html):
    """A page whose visible text is tiny next to its scripts: content is built in the browser."""
    soup = S.BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript"]): t.decompose()
    text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
    return len(text) < 400

def diagnose(b):
    site = b.get("website") or b.get("site") or ""
    d = {"name": b["name"], "site": site, "platform": b.get("platform"), "registry_scrape": b.get("scrape")}
    if not site: d["verdict"] = "no-website"; return d
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    code, body, hdr = fetch(site)
    d["home_status"] = code
    if code is None: d["verdict"] = "unreachable"; d["error"] = body; return d
    d["server"] = (hdr.get("server") or hdr.get("x-powered-by") or "")[:40]
    d["challenge"] = is_challenge(code, body, hdr)
    d["home_js_shell"] = js_shell(body) if code == 200 else None
    if d["challenge"] or code in (401, 403, 429, 503):
        d["verdict"] = "blocked-by-bot-protection" if (d["challenge"] or code in (403, 429)) else f"http-{code}"
        return d
    if code >= 400: d["verdict"] = f"http-{code}"; return d
    # robots.txt
    rcode, rbody, _ = fetch(f"{base}/robots.txt")
    d["robots_disallow_all"] = bool(rcode == 200 and re.search(r"(?is)user-agent:\s*\*\s*(?:[^\n]*\n)*?\s*disallow:\s*/\s*(?:\n|$)", rbody))
    if d["robots_disallow_all"]: d["verdict"] = "robots-disallows-us"; return d
    # feeds
    feeds = {}
    for key, url in (("shopify", f"{base}/products.json?limit=1"), ("woocommerce", f"{base}/wp-json/wc/store/v1/products?per_page=1"),
                     ("squarespace", f"{site.rstrip('/')}/shop?format=json")):
        c, t, _ = fetch(url)
        ok = c == 200 and ((key == "shopify" and '"products"' in t[:200]) or (key == "woocommerce" and t.lstrip().startswith("[") and t.strip() != "[]")
                           or (key == "squarespace" and '"items"' in t[:3000]))
        feeds[key] = bool(ok)
        if key == "shopify" and ok:
            try: d["shopify_products_first_page"] = len(json.loads(t_full(url)).get("products", []))
            except Exception: pass
    d["feeds"] = [k for k, v in feeds.items() if v]
    # sitemap and product pages
    try: urls = G.sitemap_urls(site)
    except Exception: urls = []
    d["sitemap_urls"] = len(urls)
    cands = G.product_urls(urls, site) if urls else []
    d["product_like_urls"] = len(cands)
    if not cands:
        try: cands = G.product_urls(G.crawl_for_products(site), site)
        except Exception: cands = []
        d["crawl_product_urls"] = len(cands)
    samples = []
    for u in cands[:3]:
        if not G.robots_ok(u): continue
        c, t, _ = fetch(u)
        if c != 200: samples.append({"url": u, "status": c}); continue
        prod = None
        try: prod = G.product_from_page(u, t)
        except Exception: pass
        specs = S.parse_specs(prod["text"], prod["name"]) if prod else {}
        samples.append({"url": u, "status": c, "jsonld_product": bool(G.jsonld_products(t)), "parsed": bool(prod),
                        "has_size_or_thickness": bool(specs.get("size") or specs.get("thick")),
                        "spec_fields": sorted(k for k, v in specs.items() if v not in (None, "", [])) [:8],
                        "js_shell": js_shell(t)})
    d["samples"] = samples
    # verdict
    if d["feeds"]: d["verdict"] = "feed-available:" + ",".join(d["feeds"])
    elif not cands: d["verdict"] = "no-product-urls-found" + ("(js-shell-home)" if d.get("home_js_shell") else "")
    elif not any(s.get("parsed") for s in samples): d["verdict"] = "product-pages-not-parsable" + ("(js-shell)" if any(s.get("js_shell") for s in samples) else "")
    elif not any(s.get("has_size_or_thickness") for s in samples): d["verdict"] = "parsable-but-no-size-or-thickness"
    else: d["verdict"] = "looks-scrapable-now"
    return d

def t_full(url):
    return S.SESSION.get(url, timeout=20).text

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brands", default=""); ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit", type=int); ap.add_argument("--out", default="diagnosis.json")
    a = ap.parse_args()
    from build_site import load_watches
    have = {w["brand"] for w in load_watches()}
    reg = json.loads(pathlib.Path("brands.json").read_text())
    if a.brands: want = {x.strip().lower() for x in a.brands.split(",")}; todo = [b for b in reg if b["name"].lower() in want]
    else: todo = [b for b in reg if b["name"] not in have]
    if a.limit: todo = todo[: a.limit]
    print(f"diagnosing {len(todo)} brands", flush=True)
    out = []
    def run(b):
        try: r = diagnose(b)
        except Exception as e: r = {"name": b["name"], "verdict": "diagnose-error", "error": f"{type(e).__name__}: {e}"[:200]}
        print(f"{r['verdict']:45s} {b['name']}", flush=True)
        return r
    with ThreadPoolExecutor(a.workers) as ex: out = list(ex.map(run, todo))
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("\nSUMMARY")
    for v, n in collections.Counter(re.sub(r"\(.*", "", r["verdict"]) for r in out).most_common(): print(f"{n:5d}  {v}")

if __name__ == "__main__":
    main()
