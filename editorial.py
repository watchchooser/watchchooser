"""Fill gaps in the catalogue from editorial reviews (Fratello, Monochrome, Time+Tide, ...).

For each source, the post sitemaps are read and every article whose URL names both a brand we list and one
of that brand's reference numbers is fetched. The article's spec box is parsed with the same parser as the
maker pages. Only attributes that are still *unknown* are filled; a maker-published value or an N/A is never
replaced. Each filled value records the article URL in src[field], so the site can show where it came from.

robots.txt is honoured and each site gets at most one request every 2 seconds.

Output: enrichment.json  {watch_url: {field: value, ..., "_src": article_url}}   (build_site.py applies it)

Usage:  python3 editorial.py [--sources fratello,monochrome] [--max-articles 400] [--brands "Seiko,Tudor"]
"""
import argparse, json, pathlib, re, time
from urllib.parse import urlparse
# scraper / generic_adapter need requests + bs4; they're imported where used so that build_site.py
# (which only calls apply()) runs on a bare Python in the deploy job.

SOURCES = {   # name -> (sitemap index, regex a post-sitemap URL must match)
    "fratello":   ("https://www.fratellowatches.com/sitemap_index.xml", r"post-sitemap"),
    "monochrome": ("https://monochrome-watches.com/sitemap_index.xml", r"post-sitemap"),
    "timeandtide": ("https://timeandtidewatches.com/sitemap_index.xml", r"post-sitemap"),
}
FILLABLE = ("size", "l2l", "thick", "lug", "weight", "shape", "mat", "caseback", "caseback_screw", "screw_crown", "wr",
            "bezel", "crystal", "crystal_shape", "dial_mat", "markers", "mov", "mov_model", "mov_maker", "freq", "pr",
            "hand_wind", "battery", "strap", "micro_adj")      # dial colour is left out: a review often shows several
DELAY = 2.0
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

def refs_in(name):
    """Reference-number-like tokens in a product name: letters and digits, at least 5 long, e.g. SPB177J1, M79030N."""
    return {t.lower() for t in re.findall(r"\b(?=[A-Z0-9.\-]*\d)(?=[A-Z0-9.\-]*[A-Z])[A-Z0-9][A-Z0-9.\-]{4,}\b", name or "", re.I)
            if not re.fullmatch(r"\d+mm|\d+m|\d+atm", t, re.I)}

def post_urls(index, pattern):
    import scraper as S
    from generic_adapter import _loc, _read_sitemap
    xml = _read_sitemap(index)
    out = []
    for sm in [u for u in _loc(xml) if re.search(pattern, u)]:
        try: out += _loc(_read_sitemap(sm))
        except Exception as e: S.log(f"  sitemap {sm}: {e}")
    return out

def match(watches, urls):
    """(watch, article_url) pairs where the article slug contains the brand and one of the watch's references."""
    by_brand = {}
    for w in watches:
        refs = refs_in(w.get("name"))
        if refs: by_brand.setdefault(slug(w.get("brand")), []).append((w, refs))
    pairs = []
    for u in urls:
        path = urlparse(u).path.lower()
        for b, items in by_brand.items():
            if len(b) < 3 or b not in path: continue
            for w, refs in items:
                if any(re.search(r"(?<![a-z0-9])" + re.escape(r.replace(".", "-")) + r"(?![a-z0-9])", path) for r in refs):
                    pairs.append((w, u))
    return pairs

def specs_from_article(html):
    import scraper as S
    return S.parse_specs(S.spec_text(html))

def unknown(w, k):
    return w.get(k) in (None, "", []) and k not in (w.get("na") or [])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=",".join(SOURCES))
    ap.add_argument("--max-articles", type=int, default=400, help="per source, per run")
    ap.add_argument("--brands", default="", help="comma-separated brand names to limit the run")
    ap.add_argument("--out", default="enrichment.json")
    a = ap.parse_args()
    import scraper as S
    from generic_adapter import robots_ok
    S.DELAY = DELAY
    from build_site import load_watches
    watches = load_watches()
    if a.brands:
        keep = {slug(b) for b in a.brands.split(",")}
        watches = [w for w in watches if slug(w.get("brand")) in keep]
    out_path = pathlib.Path(a.out)
    out = json.loads(out_path.read_text()) if out_path.exists() else {}
    for name in a.sources.split(","):
        index, pat = SOURCES[name]
        if not robots_ok(index):
            S.log(f"{name}: robots.txt disallows us, skipped"); continue
        try: urls = post_urls(index, pat)
        except Exception as e: S.log(f"{name}: could not read sitemaps ({e})"); continue
        pairs = match(watches, urls)
        S.log(f"{name}: {len(urls)} articles, {len(pairs)} match a listed reference")
        done = 0
        for w, u in pairs:
            if done >= a.max_articles: break
            if not robots_ok(u): continue
            prev = out.get(w["url"], {})
            if prev.get("_src") == u: continue                      # already read this article for this watch
            try: html = S.get(u).text
            except Exception as e: S.log(f"  {u}: {e}"); continue
            done += 1
            sp = specs_from_article(html)
            fill = {k: sp[k] for k in FILLABLE if sp.get(k) not in (None, "", []) and unknown(w, k) and k not in prev}
            if fill:
                out[w["url"]] = {**prev, **fill, "_src": u}
                S.log(f"  {w['brand']} {w['name']}: {', '.join(fill)} from {u}")
        out_path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    S.log(f"enrichment.json: {len(out)} watches have editorial values")

ENRICHMENT_FILES = ("enrichment.json", "enrichment_tpp.json", "enrichment_dials.json")   # earlier file wins on a clash

def apply(watches, paths=ENRICHMENT_FILES):
    """Fill unknown attributes from the enrichment files (used by build_site.py). Entries without _src are ignored."""
    if isinstance(paths, (str, pathlib.Path)): paths = (paths,)
    for path in paths:
        p = pathlib.Path(path)
        if not p.exists(): continue
        data = json.loads(p.read_text())
        for w in watches:
            e = data.get(w.get("url"))
            if not e or not e.get("_src"): continue
            for k, v in e.items():
                if k.startswith("_") or not unknown(w, k): continue
                w[k] = v
                w.setdefault("src", {})[k] = e["_src"]
    return watches

if __name__ == "__main__":
    main()
