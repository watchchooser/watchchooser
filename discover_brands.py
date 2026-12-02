#!/usr/bin/env python3
"""Find watch brands that the registry doesn't have yet (anything Microbrand Atlas misses).

Reads seed pages (brand directories, "best microbrands" lists, forum threads) from
discovery_sources.txt, collects the outside websites they link to, drops sites already in
brands.json / brands_extra.json and obvious non-brand sites (social media, marketplaces,
magazines), then checks every site that is left:

  likely-brand  a Shopify store whose watches all come from one maker
  review        reachable, mentions watches, but isn't Shopify: open it and decide
  reseller      a Shopify store selling several makers' watches (never added: aggregator rule)
  not-watches   no watches found
  unreachable   didn't answer

Nothing is added automatically. Copy the rows you want into brands_extra.json; the next
registry rebuild (build-brands.yml) picks them up and the scrape follows.

  python discover_brands.py                          # seeds from discovery_sources.txt
  python discover_brands.py --source URL [--source URL ...]
Output: brand_candidates.csv (and a table in the GitHub job summary when run in Actions)
"""
import argparse, csv, json, os, pathlib, re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse, parse_qs, unquote
from urllib import robotparser
from bs4 import BeautifulSoup
import requests
import scraper as S

# Sites that link to brands but are never brands themselves.
NOT_BRANDS = re.compile(r"(^|\.)(" + "|".join(re.escape(d) for d in """
instagram.com facebook.com fb.com twitter.com x.com t.co youtube.com youtu.be tiktok.com pinterest.com linkedin.com
threads.net reddit.com redd.it discord.gg discord.com telegram.me whatsapp.com snapchat.com tumblr.com medium.com substack.com
linktr.ee bit.ly tinyurl.com ow.ly buff.ly lnk.to
amazon.com amazon.co.uk amazon.de amzn.to ebay.com ebay.co.uk ebay.de etsy.com aliexpress.com alibaba.com walmart.com
kickstarter.com indiegogo.com chrono24.com watchbox.com bezel.cloud jomashop.com crownandcaliber.com
google.com goo.gl apple.com wikipedia.org wikimedia.org wikidata.org archive.org
hodinkee.com fratellowatches.com monochrome-watches.com timeandtidewatches.com wornandwound.com watchuseek.com watchcrunch.com
teddybaldassarre.com gearpatrol.com hiconsumption.com fashionbeans.com insidehook.com manofmany.com esquire.com gq.com
forbes.com nytimes.com wsj.com businessinsider.com robbreport.com watchtime.com ablogtowatch.com thecalibratedwrist.com
watchpatrol.net twobrokewatchsnobs.com microbrandatlas.com
shopify.com myshopify.com wordpress.com squarespace.com wix.com cloudflare.com gstatic.com googleapis.com doubleclick.net
skimlinks.com redirectingat.com awin1.com shareasale.com prf.hn howl.me sovrn.com narrativ.com
""".split()) + r")$", re.I)

ORDER = ["likely-brand", "review", "reseller", "not-watches", "unreachable"]

def host(u):
    return urlparse(u).netloc.lower().split(":")[0].removeprefix("www.") if u else ""

def unwrap(href):
    """Affiliate links hide the real address in a query parameter (?url=, ?u=, ?murl=)."""
    q = parse_qs(urlparse(href).query)
    for k in ("url", "u", "murl", "dest", "destination", "target"):
        v = q.get(k)
        if v and unquote(v[0]).startswith("http"): return unquote(v[0])
    return href

def known_hosts(paths=("brands.json", "brands_extra.json")):
    hs = set()
    for p in paths:
        p = pathlib.Path(p)
        if not p.exists(): continue
        for r in json.loads(p.read_text()):
            for k in ("site", "website", "base"):
                if r.get(k): hs.add(host(r[k]))
    hs.discard("")
    return hs

def extract_links(html, page_url):
    """(outside links, same-site links) on one page. Outside links come back as {host: anchor text}."""
    soup = BeautifulSoup(html or "", "html.parser")
    own = host(page_url)
    outside, inside = {}, []
    for a in soup.find_all("a", href=True):
        href = unwrap(urljoin(page_url, a["href"].strip()))
        if not href.startswith("http"): continue
        h = host(href)
        if not h: continue
        if h == own or h.endswith("." + own):
            inside.append(href.split("#")[0]); continue
        if NOT_BRANDS.search(h): continue
        text = " ".join(a.get_text(" ", strip=True).split())[:80]
        if h not in outside or (text and not outside[h]): outside[h] = text
    return outside, inside

_robots = {}
def allowed(url):
    """Honour robots.txt on the seed sites we crawl (candidate stores get 2 requests each)."""
    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    if base not in _robots:
        rp = robotparser.RobotFileParser()
        try: rp.parse(S.get(f"{base}/robots.txt").text.splitlines())
        except Exception: rp = None          # no robots.txt (or it errored): allowed
        _robots[base] = rp
    rp = _robots[base]
    return rp is None or rp.can_fetch(S.SESSION.headers.get("User-Agent", "*"), url)

def read_sources(path):
    """Lines of `URL [follow=PATH-PART]`; `#` starts a comment."""
    out = []
    p = pathlib.Path(path)
    if not p.exists(): return out
    for line in p.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line: continue
        parts = line.split()
        follow = next((x.split("=", 1)[1] for x in parts[1:] if x.startswith("follow=")), None)
        out.append((parts[0], follow))
    return out

def harvest(sources, max_follow=300):
    """{host: {"anchor": text, "found_on": [seed urls]}} for every outside site the seeds link to."""
    found = defaultdict(lambda: {"anchor": "", "found_on": []})
    for seed, follow in sources:
        pages = [seed]
        try:
            if not allowed(seed): S.log(f"robots.txt disallows {seed}, skipping"); continue
            html = S.get(seed).text
        except Exception as e:
            S.log(f"could not read {seed}: {e!r}"[:200]); continue
        outside, inside = extract_links(html, seed)
        if follow:   # a directory whose entries are its own pages (e.g. /brands/xyz): open those once
            sub = sorted({u for u in inside if follow in urlparse(u).path and u.rstrip("/") != seed.rstrip("/")})[:max_follow]
            S.log(f"{seed}: following {len(sub)} '{follow}' page(s)")
            for u in sub:
                try:
                    if not allowed(u): continue
                    o, _ = extract_links(S.get(u).text, u)
                    for h, t in o.items(): outside.setdefault(h, t)
                except Exception: pass
        S.log(f"{seed}: {len(outside)} outside site(s) linked")
        for h, text in outside.items():
            f = found[h]
            if text and not f["anchor"]: f["anchor"] = text
            if seed not in f["found_on"]: f["found_on"].append(seed)
    return dict(found)

def site_name(html):
    soup = BeautifulSoup(html or "", "html.parser")
    og = soup.find("meta", property="og:site_name")
    if og and og.get("content"): return og["content"].strip()
    t = soup.title.get_text(strip=True) if soup.title else ""
    return re.split(r"\s+[|–—-]\s+", t)[0].strip() if t else ""

def check(h, anchor=""):
    """Visit one candidate site and classify it. Returns a row dict."""
    base = f"https://{h}"
    row = {"verdict": "unreachable", "name": anchor, "website": base, "platform": "", "watches": 0, "vendor": "", "note": ""}
    try:
        home = S.get(base, allow_redirects=True)
        base = f"{urlparse(home.url).scheme}://{urlparse(home.url).netloc}"
        row["website"] = base
        row["name"] = site_name(home.text) or anchor
        import build_brands
        row["platform"] = build_brands.detect_platform(home.text)
    except Exception as e:
        row["note"] = repr(e)[:100]; return row
    try:
        items = S.get(f"{base}/products.json", params={"limit": 250}).json().get("products") or []
    except (requests.RequestException, ValueError):
        items = None
    if items is None:       # not a Shopify feed: decide by the home page
        text = BeautifulSoup(home.text, "html.parser").get_text(" ", strip=True)[:20000]
        hits = len(re.findall(r"\bwatch(es)?\b|automatic|chronograph|diver|movement|sapphire", text, re.I))
        row["verdict"] = "review" if hits >= 3 else "not-watches"
        row["note"] = f"not Shopify; {hits} watch word(s) on the home page"
        return row
    row["platform"] = "shopify"
    watches = [p for p in items if S.is_watch(p)]
    row["watches"] = len(watches)
    vendors = Counter((p.get("vendor") or "").strip() for p in watches if (p.get("vendor") or "").strip())
    if vendors: row["vendor"] = vendors.most_common(1)[0][0]
    if not watches:
        row["verdict"] = "not-watches"
    elif S.aggregator_vendors(items, own=row["name"] or h):
        row["verdict"] = "reseller"
        row["note"] = "sells " + ", ".join(v for v, _ in vendors.most_common(6))
    else:
        row["verdict"] = "likely-brand"
        if len(vendors) > 1:
            row["note"] = "several vendors (sister brands?): " + ", ".join(f"{v} ({n})" for v, n in vendors.most_common(4))
    return row

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources-file", default="discovery_sources.txt")
    ap.add_argument("--source", action="append", default=[], help="extra seed page (repeatable)")
    ap.add_argument("--out", default="brand_candidates.csv")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    sources = read_sources(a.sources_file) + [(u, None) for u in a.source]
    if not sources: raise SystemExit(f"No seed pages: add URLs to {a.sources_file} or pass --source URL")
    known = known_hosts()
    S.log(f"{len(sources)} seed page(s); {len(known)} websites already in the registry")
    found = harvest(sources)
    new = {h: v for h, v in found.items() if h not in known and not any(h.endswith("." + k) for k in known)}
    S.log(f"{len(found)} outside sites linked, {len(new)} not in the registry yet; checking them")
    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(lambda h: {**check(h, new[h]["anchor"]),
                                      "found_on": len(new[h]["found_on"]), "first_seen_on": new[h]["found_on"][0]}, new))
    rows.sort(key=lambda r: (ORDER.index(r["verdict"]), -r["found_on"], -r["watches"], r["name"].lower()))
    cols = ["verdict", "name", "website", "platform", "watches", "vendor", "found_on", "first_seen_on", "note"]
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    c = Counter(r["verdict"] for r in rows)
    S.log("Done: " + ", ".join(f"{c[v]} {v}" for v in ORDER) + f". Saved {a.out}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        good = [r for r in rows if r["verdict"] in ("likely-brand", "review")]
        with open(summary, "a") as f:
            f.write(f"## Brand discovery\n{len(found)} sites linked from {len(sources)} seed pages; {len(new)} new to the registry.\n\n"
                    + " · ".join(f"**{c[v]}** {v}" for v in ORDER) + "\n\n| verdict | name | website | watches | vendor | seen on |\n|---|---|---|---|---|---|\n"
                    + "".join(f"| {r['verdict']} | {r['name']} | {r['website']} | {r['watches']} | {r['vendor']} | {r['found_on']} |\n" for r in good[:300]))

if __name__ == "__main__":
    main()
