#!/usr/bin/env python3
"""Build the brand registry: every Microbrand Atlas brand + the mainstream list
+ hand-added brands the Atlas misses (brands_extra.json).

For each brand it finds the website, switches it to the US storefront where it
can, checks the site is reachable, and detects the platform (Shopify, Woo, ...)
and storefront currency. scraper.py then reads the result.

  python build_brands.py                 # full run (~20-30 min, resumable)
  python build_brands.py --limit 30      # quick trial
Outputs: brands.json, brands.csv   (cache: atlas_cache.json, so reruns are fast)
"""
import argparse, csv, json, pathlib, sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import scraper as S

STATUSES = ("Dormant", "Defunct")
COUNTRIES = sorted(["Albania","Argentina","Australia","Austria","Bahrain","Belgium","Botswana","Brazil","Bulgaria","Canada","Chile","China",
 "Colombia","Croatia","Cyprus","Czech Republic","Denmark","Egypt","Estonia","Finland","France","Georgia","Germany","Ghana","Greece","Hong Kong",
 "Hungary","Iceland","India","Indonesia","Ireland","Isle of Man","Israel","Italy","Japan","Kenya","Kuwait","Latvia","Lebanon","Lithuania",
 "Luxembourg","Macau","Malaysia","Malta","Mexico","Monaco","Morocco","Nepal","Netherlands","New Zealand","Nigeria","Northern Ireland","Norway",
 "Pakistan","Peru","Philippines","Poland","Portugal","Qatar","Romania","Russia","Saudi Arabia","Serbia","Singapore","Slovakia","Slovenia",
 "South Africa","South Korea","Spain","Sri Lanka","Sweden","Switzerland","Taiwan","Thailand","Turkey","Ukraine","United Arab Emirates",
 "United Kingdom","United States","Vietnam"], key=len, reverse=True)

PLATFORMS = [("shopify", ("cdn.shopify.com", "myshopify.com", "Shopify.theme")),
             ("woocommerce", ("woocommerce",)), ("squarespace", ("squarespace.com", "static1.squarespace")),
             ("bigcommerce", ("bigcommerce.com",)), ("wix", ("wixstatic.com", "parastorage.com")),
             ("magento", ("Magento", "mage/cookies")), ("prestashop", ("prestashop",)), ("wordpress", ("wp-content",))]

def detect_platform(html):
    for name, sigs in PLATFORMS:
        if any(s.lower() in html.lower() for s in sigs): return name
    return "custom"

def parse_index(html):
    """Atlas A-Z page -> {slug: {name, country, status}}."""
    out = {}
    for a in BeautifulSoup(html, "html.parser").select('a[href*="/brand/"]'):
        slug = a["href"].split("/brand/")[1].strip("/").split("?")[0]
        parts = list(a.stripped_strings)
        if not slug or not parts: continue
        status = next((p for p in parts if p in STATUSES), "")
        parts = [p for p in parts if p not in STATUSES]
        name, country = parts[0], (parts[1] if len(parts) > 1 else "")
        for s in STATUSES:  # glued text: "Albany WatchesSouth AfricaDormant"
            if name.endswith(s): name, status = name[:-len(s)], s
        if not country:
            for c in COUNTRIES:
                if name.endswith(c) and len(name) > len(c): name, country = name[:-len(c)], c; break
        out[slug] = {"name": name.strip(), "country": country, "status": status}
    return out

def crawl_atlas(cache_path, limit=None):
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    index = parse_index(S.get(f"{S.ATLAS}/brands").text)
    print(f"Atlas lists {len(index)} brands")
    for n, (slug, meta) in enumerate(list(index.items())[:limit], 1):
        if cache.get(slug, {}).get("site"): continue
        try: _, site = S.atlas_website(slug)
        except Exception as e: site = None; meta = {**meta, "error": repr(e)}
        cache[slug] = {**meta, "site": site}
        if n % 25 == 0: cache_path.write_text(json.dumps(cache)); print(f"  {n} brand pages read", flush=True)
    cache_path.write_text(json.dumps(cache))
    return {s: {**index[s], **cache[s]} for s in list(index)[:limit] if s in cache}

BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}

def probe(rec):
    """Reachability, platform, currency. Mutates and returns rec."""
    rec["website"] = S.us_url(rec["site"]) if rec.get("site") else None
    if not rec["website"]:
        rec.update(reachable=False, platform=None, scrape="no-website"); return rec
    try:
        try: r = S.get(rec["website"], allow_redirects=True)
        except Exception:
            # Plenty of large sites turn away an unfamiliar User-Agent. Try once as a browser
            # would; robots.txt is still honoured when the scraper later reads the site.
            r = S.get(rec["website"], allow_redirects=True, headers={**BROWSER_UA})
        u = urlparse(r.url)
        rec.update(reachable=True, website=S.us_url(r.url), base=f"{u.scheme}://{u.netloc}", platform=detect_platform(r.text))
        if rec["platform"] == "shopify":
            rec["currency"] = S.store_currency(rec["base"])
    except Exception as e:
        rec.update(reachable=False, platform=None, error=repr(e)[:120])
    rec["scrape"] = "shopify" if rec.get("platform") == "shopify" else ("needs-adapter" if rec.get("reachable") else "unreachable")
    rec["us_store"] = (rec.get("currency") == "USD") if rec.get("currency") else None
    return rec

from registry_check import host, validate, drop_aliases     # noqa: F401  (validate: build_brands.validate)
from models import BRAND_ALIAS

def merge(micro, mainstream, extra=()):
    """One record per website host for microbrands (Atlas can list duplicates); every
    mainstream brand is kept even when it shares a host with a sibling (Seiko/Credor,
    Casio/G-Shock), since those are deliberately distinct catalogs on the same domain.

    `extra` holds hand-added brands the Atlas doesn't list (brands_extra.json). Like the
    mainstream list they are curated, so they replace an Atlas record with the same website
    or the same name, and several may share one store (told apart by their Shopify `vendor`)."""
    curated = list(extra) + list(mainstream)
    cur_hosts = {host(r["site"]) for r in curated if r.get("site")}
    cur_names = {r["name"].strip().lower() for r in curated}
    by = {}
    for r in micro:
        h = host(r["site"])
        if h in cur_hosts or r["name"].strip().lower() in cur_names: continue   # a curated record replaces it
        by[h or r["slug"]] = r
    for r in extra: by[r["name"]] = {"tier": "microbrand", "source": "manual", **r}
    for r in mainstream: by[r["name"]] = r
    return list(by.values())

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int); ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="brands.json"); ap.add_argument("--mainstream", default="brands_mainstream.json")
    ap.add_argument("--extra", default="brands_extra.json", help="hand-added brands the Atlas does not list")
    ap.add_argument("--allow-drop", action="store_true", help="accept a registry more than 10%% smaller than the last one")
    a = ap.parse_args()
    root = pathlib.Path(a.out).resolve().parent
    atlas = crawl_atlas(root / "atlas_cache.json", a.limit)
    micro = [{"slug": s, "tier": "microbrand", **m} for s, m in atlas.items() if m.get("status") != "Defunct"]
    main_ = json.loads(pathlib.Path(a.mainstream).read_text())
    xp = pathlib.Path(a.extra)
    extra = [r for r in json.loads(xp.read_text()) if not r.get("name", "").startswith("_")] if xp.exists() else []
    if extra: print(f"Adding {len(extra)} hand-listed brand(s) from {xp.name}")
    recs = merge(micro, main_, extra)
    print(f"Probing {len(recs)} websites ({a.workers} at a time)...")
    with ThreadPoolExecutor(a.workers) as ex: recs = list(ex.map(probe, recs))
    recs.sort(key=lambda r: (r["tier"], r["name"].lower()))
    recs, folded = drop_aliases(recs, BRAND_ALIAS)
    if folded: print(f"Folded into the brand they became (models.BRAND_ALIAS): {', '.join(folded)}")
    problems = validate(recs)
    for b, d in problems: print(f"REGISTRY PROBLEM: {b}: {d}")
    old = pathlib.Path(a.out)
    before = len(json.loads(old.read_text())) if old.exists() else 0
    if before and not a.limit and len(recs) < 0.9 * before and not a.allow_drop:
        problems.append(("(all)", f"{len(recs)} brands, down from {before}"))
        print(f"REGISTRY PROBLEM: {len(recs)} brands, down from {before}; the Atlas crawl probably failed (--allow-drop to accept)")
    if problems:
        sys.exit(f"{len(problems)} registry problem(s); brands.json was NOT replaced")
    pathlib.Path(a.out).write_text(json.dumps(recs, indent=1, ensure_ascii=False))
    cols = ["name", "tier", "country", "status", "group", "website", "platform", "currency", "us_store", "reachable", "scrape"]
    with open(root / "brands.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore"); w.writeheader(); w.writerows(recs)
    from collections import Counter
    print("By scrape status:", dict(Counter(r["scrape"] for r in recs)))
    print("By platform:", dict(Counter(r.get("platform") for r in recs)))
    print(f"Saved {len(recs)} brands to {a.out} and brands.csv")

if __name__ == "__main__":
    main()
