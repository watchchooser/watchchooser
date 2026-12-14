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
import argparse, csv, json, os, pathlib, re, socket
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

ORDER = ["likely-brand", "review", "name-only", "reseller", "not-watches", "unreachable"]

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

OPTS = {"follow": None, "names": None, "slugnames": None, "more": None, "pages": "20", "max": "300", "min": "2"}

def read_sources(path):
    """Seed pages, one per line: `URL [option=value ...]`; `#` starts a comment. Options:
      follow=PATH     open the page's own links one level under PATH (e.g. /discover/brands/x/) and collect the
                      outside sites *those* pages link to (directories whose entries are their own pages)
      names=PATH      the anchor text of the page's own links one level under PATH are brand names
                      (directories that never link out, e.g. Time+Tide's /brand/x/)
      slugnames=PATH  brand names are the first word of the last path part of links containing PATH
                      (WatchCrunch collections: /user/collection/baltany-retro-diver-3-1459140)
      more=TEXT       also read the page's own links containing TEXT as further list pages ("Load more", page=2...)
      pages=N         at most N such pages (default 20)
      max=N           at most N followed entry pages (default 300)
      min=N           slugnames: keep a name only when N+ links use it (default 2)
    Returns [{"url": ..., option: value, ...}]."""
    out = []
    p = pathlib.Path(path)
    if not p.exists(): return out
    for line in p.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line: continue
        parts = line.split()
        opts = dict(OPTS)
        for x in parts[1:]:
            if "=" in x:
                k, v = x.split("=", 1)
                if k in OPTS: opts[k] = v
        out.append({"url": parts[0], **opts})
    return out

def one_level_under(url, prefix):
    """/discover/brands/zelos/ is one level under /discover/brands/; /discover/brands/zelos/model/ is not."""
    path = urlparse(url).path
    if not path.startswith(prefix): return False
    rest = path[len(prefix):].strip("/")
    return bool(rest) and "/" not in rest

def own_links(html, page_url):
    """[(absolute url, anchor text)] for links that stay on the page's own site. A sitemap's <loc> entries count as links."""
    own, out = host(page_url), []
    if "<urlset" in (html or "")[:2000] or "<sitemapindex" in (html or "")[:2000]:
        for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", html):
            if host(u) == own or host(u).endswith("." + own): out.append((u.strip(), ""))
        return out
    soup = BeautifulSoup(html or "", "html.parser")
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"].strip()).split("#")[0]
        h = host(href)
        if href.startswith("http") and (h == own or h.endswith("." + own)):
            out.append((href, " ".join(a.get_text(" ", strip=True).split())[:80]))
    return out

SLUG_STOP = set("my the a new vintage watch watches collection grail dive diver field dress pilot chrono chronograph auto automatic".split())

def slug_brand(url, known_slugs):
    """'.../collection/christopher-ward-c63-12345' -> 'christopher-ward' when that is a known brand, else the first word."""
    last = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    last = re.sub(r"-\d+$", "", last.lower())
    for ks in known_slugs:
        if last == ks or last.startswith(ks + "-"): return ks
    first = last.split("-", 1)[0]
    return first if len(first) >= 3 and not first.isdigit() and first not in SLUG_STOP else None

def name_key(name):
    return re.sub(r"[^a-z0-9]+", "", (name or "").lower())

def registry_names(paths=("brands.json", "brands_extra.json")):
    return [r.get("name") for p in paths if pathlib.Path(p).exists() for r in json.loads(pathlib.Path(p).read_text()) if r.get("name")]

def known_names(paths=("brands.json", "brands_extra.json")):
    ns = set()
    for p in paths:
        p = pathlib.Path(p)
        if p.exists():
            ns |= {name_key(r.get("name")) for r in json.loads(p.read_text()) if r.get("name")}
    ns.discard("")
    return ns

def brand_key(name):
    """'Swan and Edgar Watches', 'Swan & Edgar' and 'swanedgar' are one brand."""
    w = [x for x in words(name) if x != "and"]
    while len(w) > 1 and w[-1] in ("watch", "watches", "company", "co", "official"): w.pop()
    return re.sub(r"(watches|watch|watchcompany)$", "", "".join(w)) or "".join(w)

def in_registry(row, hosts, keys):
    """True when a checked site is a brand we already have. Checked after the visit, because a link may redirect to a
    known site, and a brand often has a second address (massenalab.com / massena-lab.com, usd.farer.com)."""
    h = host(row.get("website"))
    if h and any(h == k or h.endswith("." + k) or k.endswith("." + h) for k in hosts): return True
    labels = h.split(".")
    stem = labels[-2] if len(labels) > 1 else ""
    return any(len(k) >= 3 and k in keys for k in (brand_key(row.get("name")), brand_key(stem)))

def rejected_hosts(path="discovery_skip.txt"):
    """Sites already looked at and found not to be a watch brand: never suggested again."""
    p = pathlib.Path(path)
    if not p.exists(): return set()
    return {x.split("#")[0].strip().lower() for x in p.read_text().splitlines()} - {""}

def words(name):
    return tuple(re.findall(r"[a-z0-9]+", (name or "").lower()))

def skipped_names(path="skip_brands.txt"):
    """Brands the owner left out on purpose (skip_brands.txt): never suggested again."""
    p = pathlib.Path(path)
    if not p.exists(): return set()
    return {words(x) for x in p.read_text().splitlines() if x.strip() and not x.strip().startswith("#")} - {()}

def is_skipped(name, skips):
    """'Pagani Design Official Store' is Pagani Design; 'Winnerl' is not Winner (whole words only)."""
    w = words(name)
    return bool(w) and any(w[:len(s)] == s or "".join(w) == "".join(s) for s in skips)

def read(url):
    if not allowed(url): S.log(f"robots.txt disallows {url}, skipping"); return None
    return S.get(url).text

def harvest(sources, known_slugs=()):
    """Returns (sites, names):
    sites = {host: {"anchor": text, "found_on": [seed urls]}} for every outside site the seeds (and followed pages) link to;
    names = {name: {"found_on": [seed urls], "count": n}} for brand names read from directories that don't link out."""
    found = defaultdict(lambda: {"anchor": "", "found_on": []})
    names = defaultdict(lambda: {"found_on": [], "count": 0})
    for src in sources:
        seed = src["url"]
        try:
            html = read(seed)
            if html is None: continue
        except Exception as e:
            S.log(f"could not read {seed}: {e!r}"[:200]); continue
        pages = [(seed, html)]
        if src.get("more"):   # list pages after the first ("Load more", ?page=2)
            seen = {seed}
            queue = [u for u, _ in own_links(html, seed) if src["more"] in u]
            while queue and len(pages) <= int(src["pages"]):
                u = queue.pop(0)
                if u in seen: continue
                seen.add(u)
                try:
                    h2 = read(u)
                    if h2 is None: continue
                    pages.append((u, h2))
                    queue += [x for x, _ in own_links(h2, u) if src["more"] in x and x not in seen]
                except Exception: pass
            S.log(f"{seed}: read {len(pages)} list page(s)")
        outside, entries, slugs = {}, {}, Counter()
        for u, h in pages:
            o, _ = extract_links(h, u)
            for k, v in o.items(): outside.setdefault(k, v)
            for href, text in own_links(h, u):
                if src.get("follow") and one_level_under(href, src["follow"]): entries.setdefault(href.rstrip("/") + "/", text)
                if src.get("names") and one_level_under(href, src["names"]) and text and len(text) <= 40:
                    names[text]["count"] += 1
                    if seed not in names[text]["found_on"]: names[text]["found_on"].append(seed)
                if src.get("slugnames") and src["slugnames"] in urlparse(href).path:
                    b = slug_brand(href, known_slugs)
                    if b: slugs[b] += 1
        for b, n in slugs.items():
            if n >= int(src["min"]):
                nm = b.replace("-", " ").title()
                names[nm]["count"] += n
                if seed not in names[nm]["found_on"]: names[nm]["found_on"].append(seed)
        if entries:
            sub = sorted(entries)[:int(src["max"])]
            S.log(f"{seed}: following {len(sub)} entry page(s) under {src['follow']}")
            for u in sub:
                try:
                    h = read(u)
                    if h is None: continue
                    o, _ = extract_links(h, u)
                    for k, v in o.items(): outside.setdefault(k, v or entries[u])
                except Exception: pass
        S.log(f"{seed}: {len(outside)} outside site(s) linked" + (f", {len([n for n in names if seed in names[n]['found_on']])} brand name(s) read" if src.get("names") or src.get("slugnames") else ""))
        for h, text in outside.items():
            f = found[h]
            if text and not f["anchor"]: f["anchor"] = text
            if seed not in f["found_on"]: f["found_on"].append(seed)
    return dict(found), dict(names)

def guess_hosts(name):
    """Websites a brand called `name` most often uses."""
    k = name_key(name)
    h = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    out = [f"{k}watches.com", f"{k}.com", f"{k}watch.com", f"{k}.watch"]
    if h != k: out += [f"{h}-watches.com"]
    return list(dict.fromkeys(out))

def safe(fn, key, *args):
    """One odd website must not stop the whole run."""
    try: return fn(key, *args)
    except Exception as e:
        return {"verdict": "unreachable", "name": key if fn is check_name else (args[0] if args else ""), "website": "" if fn is check_name else f"https://{key}",
                "platform": "", "watches": 0, "vendor": "", "note": f"check failed: {e!r}"[:100]}

def check_name(name):
    """Try the usual website addresses for a brand known only by name. A guess counts only when it is a watch site
    whose own name matches the brand; otherwise the row is 'name-only' for you to look up."""
    k = name_key(name)
    for h in guess_hosts(name):
        try: socket.getaddrinfo(h, 443)
        except OSError: continue          # no such domain: skip without a request
        r = check(h, name)
        if r["verdict"] in ("likely-brand", "review") and (k in name_key(r["name"]) or name_key(r["name"]) in k or k in name_key(h)):
            r["note"] = (f"website guessed from the name ({h}); " + r["note"]).strip("; ")
            return r
    return {"verdict": "name-only", "name": name, "website": "", "platform": "", "watches": 0, "vendor": "",
            "note": "listed in a directory, no website found: look it up"}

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
        data = S.get(f"{base}/products.json", params={"limit": 250}).json()
        items = (data.get("products") or []) if isinstance(data, dict) else None   # some sites answer with other JSON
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
    sources = read_sources(a.sources_file) + [{"url": u, **OPTS} for u in a.source]
    if not sources: raise SystemExit(f"No seed pages: add URLs to {a.sources_file} or pass --source URL")
    known, knames = known_hosts(), known_names()
    known_slugs = sorted({re.sub(r"[^a-z0-9]+", "-", r.get("name", "").lower()).strip("-") for p in ("brands.json", "brands_extra.json")
                          if pathlib.Path(p).exists() for r in json.loads(pathlib.Path(p).read_text())} - {""}, key=len, reverse=True)
    S.log(f"{len(sources)} seed page(s); {len(known)} websites and {len(knames)} brand names already in the registry")
    found, names = harvest(sources, known_slugs)
    new = {h: v for h, v in found.items() if h not in known and not any(h.endswith("." + k) for k in known)}
    skips = skipped_names()
    new_names = {n: v for n, v in names.items() if name_key(n) not in knames and not is_skipped(n, skips)}
    S.log(f"{len(found)} outside sites linked, {len(new)} not in the registry yet; {len(names)} names read, {len(new_names)} new. Checking them")
    with ThreadPoolExecutor(a.workers) as ex:
        rows = list(ex.map(lambda h: {**safe(check, h, new[h]["anchor"]),
                                      "found_on": len(new[h]["found_on"]), "first_seen_on": new[h]["found_on"][0]}, new))
        seen_hosts = {host(r["website"]) for r in rows if r.get("website")}
        rows += [r for r in ex.map(lambda n: {**safe(check_name, n), "found_on": len(new_names[n]["found_on"]), "first_seen_on": new_names[n]["found_on"][0]}, new_names)
                 if not r.get("website") or (host(r["website"]) not in seen_hosts and host(r["website"]) not in known)]
    keys = {brand_key(n) for n in registry_names()} - {""}
    rejected = rejected_hosts()
    rows = [r for r in rows if not is_skipped(r.get("name"), skips) and not in_registry(r, known, keys)
            and host(r.get("website")) not in rejected]
    rows.sort(key=lambda r: (ORDER.index(r["verdict"]), -r["found_on"], -r["watches"], r["name"].lower()))
    cols = ["verdict", "name", "website", "platform", "watches", "vendor", "found_on", "first_seen_on", "note"]
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    c = Counter(r["verdict"] for r in rows)
    S.log("Done: " + ", ".join(f"{c[v]} {v}" for v in ORDER) + f". Saved {a.out}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        good = [r for r in rows if r["verdict"] in ("likely-brand", "review", "name-only")]
        with open(summary, "a") as f:
            f.write(f"## Brand discovery\n{len(found)} sites linked and {len(names)} brand names read from {len(sources)} seed pages; {len(new)} sites and {len(new_names)} names new to the registry.\n\n"
                    + " · ".join(f"**{c[v]}** {v}" for v in ORDER) + "\n\n| verdict | name | website | watches | vendor | seen on |\n|---|---|---|---|---|---|\n"
                    + "".join(f"| {r['verdict']} | {r['name']} | {r['website']} | {r['watches']} | {r['vendor']} | {r['found_on']} |\n" for r in good[:300]))

if __name__ == "__main__":
    main()
