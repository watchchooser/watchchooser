"""For brands whose product feed works but produced no watches: why were their products dropped?

Reads each feed's first page (Shopify 250 products, WooCommerce 100), then replays the scraper's own filters one at a
time and counts what each removes, with sample product titles so a human can judge whether the filter was right.
Output: diagnosis_feeds.json. Polite: one request per second per site, robots.txt honoured.

Usage: python3 diagnose_feeds.py [--workers 8]
"""
import argparse, collections, itertools, json, pathlib, re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import scraper as S, generic_adapter as G, nonwatch

def analyse(d):
    site = d["site"]; base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    kind = "shopify" if "shopify" in d["verdict"] else "woocommerce"
    out = {"name": d["name"], "kind": kind, "site": site}
    try:
        if kind == "shopify":
            products = list(itertools.islice(S.shopify_products(base), 250))
            titles = [p.get("title") or "" for p in products]
            out["products"] = len(products)
            out["vendors"] = collections.Counter((p.get("vendor") or "") for p in products).most_common(4)
            out["aggregator"] = S.aggregator_vendors(products)
            out["product_types"] = collections.Counter((p.get("product_type") or "") for p in products).most_common(6)
            keep = [p for p in products if S.is_watch(p)]
            out["pass_is_watch"] = len(keep)
            out["dropped_by_is_watch"] = [t for p, t in zip(products, titles) if p not in keep][:6]
            recs = [S.to_record(d["name"], base, p, None, None, None) for p in keep[:60]]
        else:
            items = list(itertools.islice(G.wc_products(base), 100))
            out["products"] = len(items); out["vendors"] = []; out["aggregator"] = []
            out["product_types"] = []
            out["pass_is_watch"] = len(items); out["dropped_by_is_watch"] = []
            recs = []
            for it in items[:60]:
                rec = G._record(d["name"], it.get("url"), it, None); recs.append(rec)
            titles = [i.get("name") or "" for i in items]
        out["sample_titles"] = titles[:8]
        kept = []; why = collections.Counter(); drop_titles = []
        for r in recs:
            w = nonwatch.reason(r)
            if w: why["nonwatch:" + str(w)[:30]] += 1; drop_titles.append(r["name"]); continue
            kept.append(r)
        out["nonwatch_dropped"] = dict(why); out["nonwatch_dropped_titles"] = drop_titles[:6]
        out["with_size"] = sum(1 for r in kept if r.get("size")); out["with_thickness"] = sum(1 for r in kept if r.get("thick"))
        out["scraper_would_keep"] = sum(1 for r in kept if r.get("size") or r.get("thick")) if kind == "woocommerce" else len(kept)
        out["spec_fields_seen"] = collections.Counter(k for r in kept for k in ("size", "l2l", "thick", "lug", "mat", "mov", "wr") if r.get(k)).most_common()
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"[:160]
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=8); a = ap.parse_args()
    diag = json.loads(pathlib.Path("diagnosis.json").read_text())
    todo = [d for d in diag if d["verdict"].startswith("feed-available") and G.robots_ok(d["site"])]
    print(f"{len(todo)} feed brands", flush=True)
    def run(d):
        r = analyse(d); print(f"{r['name'][:30]:30s} products={r.get('products')} watch={r.get('pass_is_watch')} keep={r.get('scraper_would_keep')} {r.get('error','')}", flush=True); return r
    with ThreadPoolExecutor(a.workers) as ex: res = list(ex.map(run, todo))
    pathlib.Path("diagnosis_feeds.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
if __name__ == "__main__": main()
