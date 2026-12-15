"""Static, crawlable HTML for search engines (called by build_site.py).

The watch finder (index.html) is a JavaScript app that loads the whole catalogue. Search engines need real
pages with their own URLs, so this module pre-renders:

  /brands/                      A-Z brand index
  /brands/<brand>/              one page per brand
  /brands/<brand>/<model>/      one page per watch that passes the quality bar
  /browse/                      hub of curated landing pages
  /materials/... /movements/... curated landing pages from seo_landings.py (only when the data supports them)
  /404.html /robots.txt /sitemap.xml /sitemaps/*.xml /_headers (/_routes.json once the site is public)

Indexation rules (deliberate, so we never publish thousands of thin or duplicate pages):
  * a watch gets a page only if it is a watch (not a strap, box or service), has a picture, and has at
    least MIN_SCORE of the 10 key specs; exact duplicates (same brand + name + key specs) share one page
  * Cloudflare Pages (free plan) allows 20,000 files per site, so the most complete watches win if there
    are more candidates than room (FILE_LIMIT - HEADROOM)
  * a landing page is published only with >= MIN_WATCHES watches from >= MIN_BRANDS brands
  * brand pages with fewer than MIN_BRAND_WATCHES watch pages are noindex,follow
Watches without a page stay in the finder, which links to watch.html?id=... (noindex, blocked in robots.txt).
"""
import datetime, heapq, bisect, collections, html, json, os, pathlib, re, statistics, unicodedata
from urllib.parse import quote
from seo_landings import LANDINGS
import nonwatch
import site_pages
import guides
import stats

SITE = "https://watchchooser.com"
NAME = "Watch Chooser"
REDIRECT_LIMIT = 2000      # Cloudflare Pages: static redirects per deployment
STAY_SCORE = 4            # a watch that already has a published page keeps it down to this score (entry bar is MIN_SCORE)
LEDGER = "published_pages.json"   # {"live": {path: watch id}, "gone": [paths]}: every watch page ever published, so none can 404
SITE_LOCKED = True     # whole site behind the login: no _routes.json, so every request goes through functions/_middleware.js
FILE_LIMIT = 20000          # Cloudflare Pages free plan: max files per deployment
SHARD_SLOTS = 400          # files kept free for the on-request watch pages' data (see build_shards)
SHARD_BYTES = 180_000      # target size of one data shard: small enough to parse well inside the free plan's 10 ms CPU
HEADROOM = 300              # spare room for new static files without breaking deploys
MIN_SCORE = 6               # of KEY specs
MIN_WATCHES, MIN_BRANDS = 8, 3
MIN_BRAND_WATCHES = 3
INDEX_SCORE = len(("size", "thick", "lug", "l2l", "mat", "wr", "mov", "mov_model", "country", "price"))   # search engines only get watch pages with every key spec
INDEX_BRAND_WATCHES = 20    # ... and brand pages with this many watch pages; thinner pages stay usable but noindex, without ads
ADS_CLIENT = "ca-pub-7455278552185023"
ADS_META = f'<meta name="google-adsense-account" content="{ADS_CLIENT}">'
ADS_SCRIPT = ('<script>if(navigator.globalPrivacyControl||navigator.doNotTrack==="1"){(window.adsbygoogle=window.adsbygoogle||[]).requestNonPersonalizedAds=1}</script>'
              f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADS_CLIENT}" crossorigin="anonymous"></script>')
LIST_N = 48                 # watches shown on a landing page
KEY = ("size", "thick", "lug", "l2l", "mat", "wr", "mov", "mov_model", "country", "price")
SIG = ("size", "thick", "lug", "l2l", "mat", "wr", "mov", "mov_model", "comps", "dial_color", "crystal", "bezel")   # same watch if these match (strap/price may differ)
DIFF = ("dial_color", "size", "mat", "mov", "mov_model", "bezel", "comps", "thick", "wr", "lug", "l2l")           # what tells same-named watches apart

esc = lambda s: html.escape(str(s if s is not None else ""), quote=True)

# ------------------------------------------------------------------------------------------------ helpers

# Crawlers that take content for AI training, resale or bulk data and send no visitors back. robots.txt is honoured
# only by well-behaved bots; real enforcement is Cloudflare's bot settings (see the deployment guide).
BLOCKED_BOTS = [
    # AI training / dataset builders
    "GPTBot", "CCBot", "ClaudeBot", "anthropic-ai", "Google-Extended", "Applebot-Extended", "Bytespider", "Meta-ExternalAgent",
    "FacebookBot", "Amazonbot", "cohere-ai", "Diffbot", "ImagesiftBot", "Omgilibot", "Omgili", "PerplexityBot", "YouBot",
    "Timpibot", "VelenBot", "Webzio-Extended", "Kangaroo Bot", "AI2Bot", "Ai2Bot-Dolma",
    # SEO-tool and data-resale crawlers
    "AhrefsBot", "SemrushBot", "MJ12bot", "DotBot", "BLEXBot", "PetalBot", "DataForSeoBot", "SeekportBot", "serpstatbot",
    "BrightEdge Crawler", "Barkrowler", "ZoominfoBot",
]

INDEXNOW_KEY = "0ec386c99ed940c180466b099ea463f7"
ADS_TXT = "google.com, pub-7455278552185023, DIRECT, f08c47fec0942fa0\n"   # AdSense publisher id; /ads.txt

def robots_txt():
    """Search engines (Google, Bing, DuckDuckGo, Yahoo, Apple, Yandex, ...) and AI *search* bots fall under `*` and may
    crawl everything public; named training/scraper bots are refused entirely."""
    groups = "".join(f"User-agent: {b}\nDisallow: /\n\n" for b in BLOCKED_BOTS)
    return ("# https://watchchooser.com\n"
            "# Search engines are welcome. AI-training, bulk-data and SEO-tool crawlers are not.\n"
            "# The catalogue is a curated, hand-reviewed dataset; please do not copy it in bulk.\n\n"
            + groups +
            # AdSense's crawler reads every page an ad can appear on (including watch.html?id=...) to pick relevant ads
            "User-agent: Mediapartners-Google\nDisallow: /admin\nDisallow: /api/\n\n"
            "User-agent: *\nDisallow: /admin\nDisallow: /api/\nDisallow: /_wdata/\nDisallow: /_tpl/\nDisallow: /*?\nDisallow: /*.json$\n\n"
            f"Sitemap: {SITE}/sitemap.xml\n")

def slug(s, maxlen=80):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("+", " plus ")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if len(s) > maxlen:
        s = s[:maxlen].rsplit("-", 1)[0]
    return s

def has(w, k):
    v = w.get(k)
    return v not in (None, "", []) and k not in (w.get("na") or [])

def num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(f)) if f.is_integer() else f"{f:.2f}".rstrip("0").rstrip(".")

def load_fields(path="fields.js"):
    """Single source of truth for labels/units: parse the FIELDS table in fields.js."""
    src = pathlib.Path(path).read_text()
    rows = re.findall(r'\["([^"]+)", "([^"]+)", "([^"]+)", "([^"]+)"(?:, "([^"]*)")?\]', src.split("const FIELDS", 1)[1].split("];", 1)[0])
    return [dict(group=g, k=k, label=l, type=t, unit=u or None) for g, k, l, t, u in rows]

FIELDS = load_fields() if pathlib.Path("fields.js").exists() else []
OPTIONAL = {"case_width", "case_length"}   # shown only when the watch has a value (keep in step with fields.js)
BY_KEY = {f["k"]: f for f in FIELDS}

def price_str(w, p=None):
    """One amount; with no amount given, the watch's price, or "low – high" when its variants are priced differently."""
    if p is None:
        ps = [float(v["price"]) for v in (w.get("variants") or []) if v.get("price") and float(v["price"]) > 0]
        if ps and min(ps) != max(ps):
            cur = w.get("currency")
            foreign = bool(cur and cur != "USD")
            a = lambda n, pre: pre + (f"{n:,.0f}" if n.is_integer() else f"{n:,.2f}")
            out = a(min(ps), cur + " " if foreign else "$") + " – " + a(max(ps), "" if foreign else "$")
            if foreign and w.get("fx"):
                out += f" (${min(ps) * w['fx']:,.0f} – ${max(ps) * w['fx']:,.0f})"
            return out
        p = ps[0] if ps else w.get("price")
    if p in (None, ""):
        return ""
    cur = w.get("currency")
    foreign = bool(cur and cur != "USD")
    n = float(p)
    out = (cur + " " if foreign else "$") + (f"{n:,.0f}" if n.is_integer() else f"{n:,.2f}")
    if foreign and w.get("fx"):
        out += f" (${n * w['fx']:,.0f})"          # approximate USD, shown beside prices in other currencies
    return out

def sold_badge(w):
    return ' <span class="soldout">Sold out</span>' if w.get("sold_out") else ""

def since_note(w):
    d = w.get("sold_since") if w.get("sold_out") else None
    if not d: return ""
    approx = d.startswith("~")
    try: day = datetime.date.fromisoformat(d.lstrip("~")).strftime("%b %-d, %Y")
    except ValueError: return ""
    return f'<p class="note since">{"First seen sold out" if approx else "Sold out since"} {day}.</p>'

def fmt(w, k):
    """Python port of WC.fmt in fields.js (keep in step)."""
    f, v = BY_KEY.get(k, {}), w.get(k)
    if k == "price":
        return price_str(w)
    if f.get("type") == "bool":
        return "Yes" if v is True else "No" if v is False else str(v)
    if isinstance(v, list):
        return ", ".join(map(str, v))
    if k == "freq":
        return f"{int(v):,} bph ({num(v / 7200) if v % 7200 else int(v / 7200)} Hz)"
    if k == "battery":
        return f"{num(v)} year" + ("" if float(v) == 1 else "s")
    if f.get("unit") and f["unit"] != "$":
        return f"{num(v)} {f['unit']}"
    return num(v) if isinstance(v, (int, float)) else str(v)

def src_note(w, k):
    s = (w.get("src") or {}).get(k)
    if not s:
        return ""
    label = ("From the published spec of calibre " + s[8:]) if s.startswith("calibre:") else "Corrected by the community" if s == "community" else "Source: " + s
    mark = "c" if s.startswith("calibre:") else "✓" if s == "community" else "†"
    if re.match(r"^https?://", s):
        return f'<sup class="srcm" title="{esc(label)}"><a href="{esc(s)}" target="_blank" rel="noopener nofollow" style="color:inherit;text-decoration:none">{mark}</a></sup>'
    return f'<sup class="srcm" title="{esc(label)}">{mark}</sup>'

def cell(w, k):
    if k in (w.get("na") or []):
        return '<span class="st-na" title="Not applicable to this watch">N/A</span>'
    if not has(w, k):
        return '<span class="st-unk" title="Not published by the maker, or not found yet">Unknown</span>'
    return esc(fmt(w, k)) + src_note(w, k)

def score(w):
    return sum(1 for k in KEY if has(w, k))

def img_of(w, v=None):
    v = v or {}
    local = v.get("image") or w.get("image")
    if local:
        return "/" + local.lstrip("/")
    return v.get("image_url") or w.get("image_url") or ""

def abs_url(u):
    return u if not u or u.startswith("http") else SITE + u

def is_accessory(w):
    """Not a watch (strap, roll, box, part, service, merchandise): see nonwatch.py."""
    return not w.get("_approved") and bool(nonwatch.reason(w))   # _approved: the admin added it by hand

BRAND_SUFFIX = re.compile(r"\s+(watch(es)?(\s+(co\.?|company|ltd\.?))?|timepieces)$", re.I)

def brand_short(b):
    """'Matthew Mercury Watches' -> 'Matthew Mercury' (reads better in titles: 'Matthew Mercury watches')."""
    s = BRAND_SUFFIX.sub("", (b or "").strip())
    return s if len(s) >= 2 else (b or "").strip()

def model_name(w):
    """The product name without a leading brand name ('Ocean Crawler Core Diver' -> 'Core Diver')."""
    n = re.sub(r"\s+", " ", (w.get("name") or "").strip())
    for b in sorted({(w.get("brand") or "").strip(), brand_short(w.get("brand")), (w.get("brand") or " ").split()[0]}, key=len, reverse=True):
        if b and n.lower().startswith(b.lower() + " ") and len(n) > len(b) + 2:
            return n[len(b):].strip(" -–:")
    return n

_FLUFF = re.compile(r"\s+(?:men'?s?|women'?s?|ladies|unisex|mechanical|automatic\s+watch(?:es)?|watch(?:es)?|sapphire|sunburst|ceramic\s+bezel)\b.*$", re.I)

def card_name(w, limit=38):
    """The model, without the brand and the maker's keyword list: 'Proxima PX1747 39mm Men Mechanical Watches C3 BGW9 ...'
    -> 'PX1747 39mm'. Used where many watches are listed (brand pages); the watch's own page keeps the full name."""
    n = model_name(w)
    n = re.sub(r"\s+(?:watch(?:es)?)$", "", n, flags=re.I)
    cut = _FLUFF.sub("", n).strip(" -–:,")
    if len(cut) >= 3: n = cut
    if len(n) > limit:
        n = n[:limit].rsplit(" ", 1)[0].rstrip(" -–:,(") + "…"
    return n

def display_name(w):
    """'Brand Model', without repeating the brand when the maker's product name already starts with it."""
    b, n = brand_short(w.get("brand")), (w.get("name") or "").strip()
    first = b.split()[0].lower() if b else ""
    return n if first and n.lower().startswith(first) else f"{b} {n}".strip()

# ------------------------------------------------------------------------------------------------ planning
def load_ledger(path):
    """The pages published by earlier builds. Missing or unreadable file = nothing published yet."""
    try:
        d = json.loads(pathlib.Path(path).read_text())
        return {"live": dict(d.get("live") or {}), "gone": list(d.get("gone") or [])}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"live": {}, "gone": []}

def gone_redirects(ledger, live, brand_pages, redirects):
    """Pages that were published before and no longer exist get a 301 to their brand page (or /brands/ when the
    brand has none), now and in every later build, so an address that search engines have seen never answers 404.
    Returns the list of gone paths to remember."""
    gone = {p for p in ledger["gone"]} | {p for p in ledger["live"] if p not in live}
    gone = sorted(p for p in gone if p not in live)           # a page that came back is live again
    for path in gone:
        if path in redirects: continue
        parts = path.strip("/").split("/")
        brand = f"/{parts[0]}/{parts[1]}/" if len(parts) >= 3 and parts[0] == "brands" else None
        redirects[path] = brand if brand in brand_pages else "/brands/"
    return gone

def plan(watches, reserved_files, stay=()):
    """Choose which watches get a static page and give each a URL. Sets w['p'] (path) on every watch that
    has (or shares) a page, so the finder can link straight to it."""
    TITLES.clear()
    stay = set(stay)      # ids that already have a published page: they keep it down to STAY_SCORE, so scrape noise never kills a URL
    cands = [w for w in watches if w.get("brand") and w.get("name") and img_of(w) and not is_accessory(w)
             and (score(w) >= MIN_SCORE or (score(w) >= STAY_SCORE and w.get("id") in stay))]
    # exact duplicates: same brand + name + key specs -> one page
    groups = collections.defaultdict(list)
    for w in cands:
        groups[(w["brand"].strip().lower(), model_name(w).lower())].append(w)
    primaries, dupes = [], []
    for g in groups.values():
        g.sort(key=lambda w: (-score(w), w["id"]))
        seen = {}
        for w in g:
            sig = tuple(json.dumps(w.get(k), sort_keys=True) for k in SIG)
            if sig in seen:
                dupes.append((w, seen[sig]))
            else:
                seen[sig] = w
                primaries.append(w)
    # the best-scoring watches get a static file; the rest get the same kind of page, built on request by
    # functions/brands/[[path]].js from data shards (Cloudflare Pages allows 20,000 files on the free plan)
    budget = FILE_LIMIT - HEADROOM - reserved_files - SHARD_SLOTS
    primaries.sort(key=lambda w: (-score(w), w["id"]))
    pages, dyn = primaries[:budget], primaries[budget:]
    keep = {w["id"] for w in primaries}
    # brand slugs (stable: sorted by name, later clash gets -2)
    bslug, used = {}, set()
    for b in sorted({w["brand"] for w in watches if w.get("brand")}):
        s = slug(b) or "brand"
        base, i = s, 2
        while s in used:
            s, i = f"{base}-{i}", i + 1
        used.add(s); bslug[b] = s
    # model slugs: clean name; an id suffix only where two pages of one brand would collide
    by_slug = collections.defaultdict(list)
    for w in pages + dyn:
        by_slug[(bslug[w["brand"]], slug(model_name(w)) or w["id"][:6])].append(w)
    merged = set()
    for (b, s), ws in by_slug.items():
        ws.sort(key=lambda w: (-score(w), w["id"]))
        differ = [k for k in DIFF if len({json.dumps(w.get(k), sort_keys=True) for w in ws}) > 1][:4]
        label = lambda w: ", ".join(fmt(w, k) for k in differ if has(w, k))
        first_with = {}
        for w in ws:                                  # same name and no visible difference -> one page
            first_with.setdefault(label(w), w)
        keepers = sorted(first_with.values(), key=lambda w: w["id"])
        for i, w in enumerate(keepers):
            w["p"] = f"/brands/{b}/{s if i == 0 else s + '-' + w['id'][:6]}/"
            if len(keepers) > 1:
                w["_twin"] = label(w) or w["id"][:6]
        for w in ws:
            if first_with[label(w)] is not w:
                w["p"] = first_with[label(w)]["p"]; merged.add(w["id"])
    pages = [w for w in pages if w["id"] not in merged]
    dyn = [w for w in dyn if w["id"] not in merged]
    for w, primary in dupes:
        if primary["id"] in keep:
            w["p"] = primary["p"]
    return dict(pages=pages, dyn=dyn, bslug=bslug, dupes=len(dupes) + len(merged), candidates=len(cands))

# ------------------------------------------------------------------------------------------------ page shell
NAV = ('<header class="top"><a class="logo" href="/" aria-label="Watch Chooser home"><b>W</b>atch<b>C</b>hooser</a><nav aria-label="Site"><a href="/advanced.html">Advanced</a><a href="/browse/">Collections</a><a href="/brands/">Brands</a><a href="/guides/">Guides</a><a href="/blog/">News</a><a href="/compare.html">Compare</a></nav></header>'
       + '<form class="topsearch" action="/" method="get" role="search"><input type="search" name="q" placeholder="Search watches: brand, model, colour, dial…" aria-label="Search all watches" autocomplete="off" enterkeyhint="search"><button type="submit">Search</button></form>')
FOOT = ('<footer class="site"><p>Specs come from each maker\'s own product pages, the movement makers\' published specifications and open reference data, '
        'with sources marked on every watch. <i>Unknown</i> means a spec hasn\'t been published or found yet. Always confirm details on the maker\'s site before buying.</p>'
        + site_pages.FOOTER_LINKS + '</footer>')

# Where the Feedback page's email goes. Kept out of the HTML as one string (the page assembles it in the browser)
# so address-harvesting bots that read raw HTML don't pick it up.
FEEDBACK_EMAIL = ("feedback", "watchchooser.com")   # forwarded to the owner's inbox by Cloudflare Email Routing
FEEDBACK_TOPICS = ["General feedback", "A brand or watch is missing", "Something's wrong on a page", "Idea for a feature",
                   "I run a watch brand", "Something else"]

def feedback_page():
    user, domain = FEEDBACK_EMAIL
    opts = "".join(f"<option>{esc(t)}</option>" for t in FEEDBACK_TOPICS)
    body = ('<main class="list-page feedback"><h1>Feedback</h1>'
            '<p class="lede">Questions, ideas, a brand we\'re missing, something that looks wrong? Send it straight to our inbox. '
            'We read everything.</p>'
            '<p class="note">Found a wrong spec on a watch? The quickest fix is the <b>Suggest a correction</b> button on that watch\'s page, '
            'which lets you attach a source.</p>'
            '<form id="fb" class="fbform" novalidate>'
            f'<label for="fb-topic">Topic</label><select id="fb-topic" name="topic">{opts}</select>'
            '<label for="fb-msg">Message</label><textarea id="fb-msg" name="message" rows="7" maxlength="1500" required '
            'placeholder="What would you like to tell us?"></textarea>'
            '<label for="fb-page">Page this is about <span class="note">(optional)</span></label>'
            '<input id="fb-page" name="page" type="url" placeholder="https://watchchooser.com/...">'
            '<button type="submit">Write the email</button>'
            '<p class="note">This opens your own email app with the message filled in; nothing is sent until you press send there.</p>'
            '</form>'
            '<p>Prefer to write directly? Email <a id="fb-addr" href="#">'
            f'<noscript>{esc(user)} [at] {esc(domain)}</noscript></a>'
            ' <button type="button" id="fb-copy" class="linkbtn" hidden>Copy address</button></p>'
            '</main>')
    script = ('<script>(()=>{const a=' + json.dumps(user) + '+"@"+' + json.dumps(domain) + ';'
              'const l=document.getElementById("fb-addr");l.textContent=a;l.href="mailto:"+a;'
              'const c=document.getElementById("fb-copy");if(navigator.clipboard){c.hidden=false;c.onclick=()=>navigator.clipboard.writeText(a).then(()=>{c.textContent="Copied"})}'
              'const pg=document.getElementById("fb-page");try{const r=new URL(document.referrer);if(r.origin===location.origin&&r.pathname!==location.pathname)pg.value=r.href}catch(e){}'
              'document.getElementById("fb").addEventListener("submit",e=>{e.preventDefault();const m=document.getElementById("fb-msg");'
              'if(!m.value.trim()){m.focus();m.setAttribute("aria-invalid","true");return}m.removeAttribute("aria-invalid");'
              'const t=document.getElementById("fb-topic").value;const b=m.value.trim()+(pg.value.trim()?"\\n\\nPage: "+pg.value.trim():"");'
              'location.href="mailto:"+a+"?subject="+encodeURIComponent("Watch Chooser: "+t)+"&body="+encodeURIComponent(b)})})()</script>')
    return page("/feedback/", "Feedback and Contact", "Send feedback, questions, missing brands or ideas to the Watch Chooser team.",
                body + script, [("Home", "/"), ("Feedback", "/feedback/")])

TITLE_MAX = 60
TITLES = {}   # shortened watch titles already used (path by title), so shortening never makes two pages share one

def short_name(name, limit):
    """Shorten a retailer product name to at most `limit` characters for a page title: full-width brackets made plain, whole
    ' | ' segments kept while they fit, otherwise cut at a word boundary with dangling separators and open brackets removed."""
    limit = max(limit, 1)
    s = re.sub(r"\s+", " ", (name or "").replace("\uff08", "(").replace("\uff09", ")")).strip()
    if len(s) <= limit:
        return s
    parts = [x.strip() for x in s.split(" | ") if x.strip()]
    if len(parts) > 1 and len(parts[0]) <= limit:
        out = parts[0]
        for x in parts[1:]:
            if len(out) + 3 + len(x) > limit:
                break
            out += " | " + x
        return out
    cut = s[:limit]
    if s[limit:limit + 1] not in ("", " "):
        cut = cut.rsplit(" ", 1)[0] if " " in cut else cut
    cut = cut.rstrip(" |-\u2013\u2014,:;/&+")
    if cut.count("(") > cut.count(")"):
        cut = cut[:cut.rfind("(")].rstrip(" |-\u2013\u2014,:;/&+")
    return cut

def title_tag(t):
    full = f"{t} | {NAME}"
    return full if len(full) <= 62 else t

def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"

def crumbs_html(crumbs):
    items = "".join(f'<li><a href="{esc(u)}">{esc(n)}</a></li>' if i < len(crumbs) - 1 else f'<li aria-current="page">{esc(n)}</li>' for i, (n, u) in enumerate(crumbs))
    return f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{items}</ol></nav>'

def crumbs_ld(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": abs_url(u)} for i, (n, u) in enumerate(crumbs)]}

def page(path, title, desc, body, crumbs=None, jsonld=(), noindex=False, og_image=None, og_type="website", scripts="", ads=False):
    canon = SITE + path
    head = [f"<title>{esc(title_tag(title))}</title>", f'<meta name="description" content="{esc(desc)}">', f'<link rel="canonical" href="{esc(canon)}">']
    if noindex:
        head.append('<meta name="robots" content="noindex,follow">')
    head += [f'<meta property="og:site_name" content="{NAME}">', f'<meta property="og:type" content="{og_type}">', f'<meta property="og:title" content="{esc(title)}">',
             f'<meta property="og:description" content="{esc(desc)}">', f'<meta property="og:url" content="{esc(canon)}">',
             f'<meta name="twitter:card" content="{"summary_large_image" if og_image else "summary"}">']
    if og_image:
        head.append(f'<meta property="og:image" content="{esc(abs_url(og_image))}">')
    head.append(ADS_META)
    if ads and not noindex:                             # ads only on pages with enough of their own content
        head.append(ADS_SCRIPT)
    lds = list(jsonld) + ([crumbs_ld(crumbs)] if crumbs else [])
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + "\n".join(head) + '\n<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">\n<link rel="stylesheet" href="/site.css">\n<link rel="stylesheet" href="/theme.css">\n' + "".join(ld(x) for x in lds) + scripts + '<script src="/analytics.js" defer></script><script src="/monetize.js" defer></script>' + "</head><body>\n" + NAV
            + (crumbs_html(crumbs) if crumbs else "") + "\n" + body + "\n" + FOOT + "\n</body></html>\n")

def blog_templates(dist):
    """Page shells for the watch news section. functions/blog/[[path]].js fills the __WC_*__ tokens from the database
    (title, description, address, text), so posts appear, change or disappear the moment the admin acts."""
    d = dist / "_tpl"
    d.mkdir(exist_ok=True)
    news = ("Watch News", "/blog/")
    (d / "blog-index.html").write_text(page("/blog/__WC_SUB__", "__WC_TITLE__", "__WC_DESC__", "__WC_BODY_HTML__",
                                            [("Home", "/"), news], scripts="__WC_HEAD_HTML__", ads=True))
    (d / "blog-post.html").write_text(page("/blog/__WC_SUB__", "__WC_TITLE__", "__WC_DESC__", "__WC_BODY_HTML__",
                                           [("Home", "/"), news, ("__WC_TITLE__", "/blog/__WC_SUB__")], og_type="article", scripts="__WC_HEAD_HTML__", ads=True))

def write(dist, path, text):
    out = dist / path.strip("/") / "index.html" if path.endswith("/") else dist / path.lstrip("/")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)

# ------------------------------------------------------------------------------------------------ shared bits
def card(w, eager=False, short=False):
    specs = [(BY_KEY[k]["label"], fmt(w, k)) for k in ("size", "thick", "l2l", "mov") if has(w, k)]
    pic = img_of(w)
    img = (f'<img src="{esc(pic)}" alt="{esc(display_name(w))}" width="220" height="160" decoding="async"{" fetchpriority=\"high\"" if eager else " loading=\"lazy\""}>' if pic else "")
    return (f'<article class="card"><a class="pic" href="{esc(w["p"])}" tabindex="-1" aria-hidden="true">{img}</a><div class="bd"><div class="br"><a href="/brands/{slug(w["brand"])}/">{esc(w["brand"])}</a></div>'
            f'<a class="nm" href="{esc(w["p"])}" title="{esc(w["name"])}">{esc(card_name(w) if short else w["name"])}</a>'
            + (f'<div class="price">{esc(price_str(w))}{sold_badge(w)}</div>' if has(w, "price") or w.get("sold_out") else "") + '<dl class="sp">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in specs)
            + "</dl></div></article>")

def listing(ws, short=False, first=12):
    """A grid of watches the visitor can sort and page through (listing.js). The first few cards are plain HTML for search
    engines and for visitors without scripts; the script swaps in a random order of every watch."""
    def usd(w):
        if not has(w, "price") or w.get("_price_bad"): return None
        p = float(w["price"]) * ((w.get("fx") or 1) if (w.get("currency") or "USD") != "USD" else 1)
        return round(p) if p >= 20 else None
    rows = [[w["p"], w["name"], w["brand"], slug(w["brand"]), img_of(w) or "", price_str(w) if has(w, "price") else "", usd(w), 1 if w.get("sold_out") else 0,
             w["size"] if has(w, "size") else None, w["thick"] if has(w, "thick") else None,
             fmt(w, "size") if has(w, "size") else "", fmt(w, "thick") if has(w, "thick") else "", fmt(w, "l2l") if has(w, "l2l") else "",
             fmt(w, "mov") if has(w, "mov") else "", score(w), card_name(w)] for w in ws]
    data = json.dumps(rows, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return (f'<div class="grid" id="wc-grid"{" data-short" if short else ""}>' + "".join(card(w, i < 4, short) for i, w in enumerate(ws[:first])) + "</div>"
            + f'<script type="application/json" id="wc-data">{data}</script>')

def a_list(items):
    return '<ul class="links">' + "".join(f'<li><a href="{esc(u)}">{esc(t)}</a>{f" <span>{esc(c)}</span>" if c else ""}</li>' for t, u, c in items) + "</ul>"

def median(xs):
    return statistics.median(xs) if xs else None

def summary_stats(ws):
    s = dict(n=len(ws), brands=len({w["brand"] for w in ws}))
    for k in ("size", "thick", "l2l", "pr", "wr"):
        xs = sorted(float(w[k]) for w in ws if has(w, k) and isinstance(w[k], (int, float)) and w[k] > 0)
        s[k] = (xs[0], median(xs), xs[-1], len(xs)) if xs else None
    usd = sorted(float(w["price"]) for w in ws if has(w, "price") and (w.get("currency") or "USD") == "USD" and w["price"] > 0 and not w.get("_price_bad"))
    s["usd"] = (usd[0], median(usd), usd[-1], len(usd)) if usd else None
    for k in ("mov", "mat", "country", "mov_model"):
        c = collections.Counter(w[k] for w in ws if has(w, k))
        s[k] = c.most_common(4)
        s[k + "_n"] = len(c)                          # how many different values, for "+3 more"
    return s

COUNTRY_CODE = {"Albania": "al", "Australia": "au", "Austria": "at", "Bahrain": "bh", "Belgium": "be", "Botswana": "bw", "Brazil": "br", "Bulgaria": "bg", "Canada": "ca",
    "Chile": "cl", "China": "cn", "Croatia": "hr", "Czech Republic": "cz", "Denmark": "dk", "Egypt": "eg", "Estonia": "ee", "Finland": "fi", "France": "fr", "Georgia": "ge",
    "Germany": "de", "Ghana": "gh", "Greece": "gr", "Hong Kong": "hk", "Hungary": "hu", "India": "in", "Indonesia": "id", "Ireland": "ie", "Isle of Man": "im", "Italy": "it",
    "Japan": "jp", "Kuwait": "kw", "Lebanon": "lb", "Malaysia": "my", "Mexico": "mx", "Nepal": "np", "Netherlands": "nl", "New Zealand": "nz", "Nigeria": "ng",
    "Northern Ireland": "gb-nir", "Norway": "no", "Philippines": "ph", "Poland": "pl", "Portugal": "pt", "Qatar": "qa", "Singapore": "sg", "Slovenia": "si", "South Africa": "za",
    "South Korea": "kr", "Spain": "es", "Sweden": "se", "Switzerland": "ch", "Taiwan": "tw", "Thailand": "th", "Turkey": "tr", "Ukraine": "ua", "United Arab Emirates": "ae",
    "United Kingdom": "gb", "United States": "us", "Vietnam": "vn"}

def flag_html(country):
    """The country's flag as a small image from /flags (flag emoji don't draw on Windows), with the emoji as its alt text."""
    c = COUNTRY_CODE.get(country)
    if not c: return ""
    emoji = "".join(chr(0x1F1E6 + ord(x) - 97) for x in c) if len(c) == 2 else ""
    return f'<img class="flag" src="/flags/{c}.svg" width="24" height="18" alt="{esc(emoji)}" loading="lazy"> '

def glance(s, country=None):
    """The overview box. Labels are plural because each row covers a range or a set of values; no medians or percentages."""
    rows = []
    if country: rows.append(("Country", flag_html(country) + esc(country)))
    rows.append(("Watches", esc(f"{s['n']:,}" + (f" from {s['brands']:,} brands" if s["brands"] > 1 else ""))))
    def rng(lo, hi, unit): return f"{num(lo)}–{num(hi)} {unit}" if lo != hi else f"{num(lo)} {unit}"
    if s["size"]: rows.append(("Case diameters", esc(rng(s["size"][0], s["size"][2], "mm"))))
    if s["thick"]: rows.append(("Thicknesses", esc(rng(s["thick"][0], s["thick"][2], "mm"))))
    if s["l2l"]: rows.append(("Lug-to-lug lengths", esc(rng(s["l2l"][0], s["l2l"][2], "mm"))))
    if s["usd"]:
        lo, _, hi, _ = s["usd"]; rows.append(("List prices (USD)", esc(f"${lo:,.0f}–${hi:,.0f}" if round(lo) != round(hi) else f"${lo:,.0f}")))
    def some(k, show=4):
        top = [m for m, _ in s[k][:show]]; more = s.get(k + "_n", len(top)) - len(top)
        return esc(", ".join(top)) + (f' <span class="more">+{more} more</span>' if more > 0 else "")
    if s["mov"]: rows.append(("Movements", some("mov")))
    if s["mat"]: rows.append(("Case materials", some("mat")))
    if s["pr"] and s["pr"][3] >= 5: rows.append(("Power reserves", esc(rng(s["pr"][0], s["pr"][2], "h"))))
    if s["mov_model"]: rows.append(("Calibres", some("mov_model", 3)))
    return '<dl class="glance">' + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in rows) + "</dl>"

def diverse(ws, n):
    """Most complete first, but spread across brands so one big catalogue can't fill the page."""
    ws = sorted(ws, key=lambda w: (-score(w), w["id"]))
    out, per, cap = [], collections.Counter(), 2
    while len(out) < n and len(out) < len(ws):
        for w in ws:
            if len(out) >= n: break
            if w in out or per[w["brand"]] >= cap: continue
            out.append(w); per[w["brand"]] += 1
        cap += 2
    return out

# ------------------------------------------------------------------------------------------------ watch pages
def mov_phrase(m):
    return {"Automatic": "an automatic", "Manual": "a manual-wind", "Quartz": "a quartz", "Solar": "a solar-powered quartz",
            "Meca-quartz": "a meca-quartz"}.get(m, "a")

def describe(w):
    """One factual paragraph assembled only from the watch's own data."""
    core, parts = display_name(w), []
    s = f"The {core} is {mov_phrase(w.get('mov')) if has(w, 'mov') else 'a'} watch from {w['brand']}"
    s += f", a brand based in {w['country']}." if has(w, "country") else "."
    parts.append(s)
    if has(w, "ref"): parts[-1] += f" Its reference is {w['ref']}."
    case = []
    if has(w, "size"): case.append(f"a {num(w['size'])} mm" + (f" {w['mat'].lower()}" if has(w, "mat") else "") + " case")
    elif has(w, "mat"): case.append(f"a {w['mat'].lower()} case")
    if case:
        bits = []
        if has(w, "thick"): bits.append(f"{num(w['thick'])} mm thick")
        if has(w, "l2l"): bits.append(f"{num(w['l2l'])} mm from lug to lug")
        s = "It has " + case[0] + (" that is " + " and ".join(bits) if bits else "")
        if has(w, "lug"): s += f", with {num(w['lug'])} mm lugs"
        if has(w, "wr"): s += f", and is water resistant to {num(w['wr'])} m"
        parts.append(s + ".")
    if has(w, "mov_model"):
        s = "It uses the " + (f"{w['mov_maker']} " if has(w, "mov_maker") and w["mov_maker"].lower() not in w["mov_model"].lower() else "") + f"{w['mov_model']} calibre"
        if has(w, "pr"): s += f" with a {num(w['pr'])}-hour power reserve"
        parts.append(s + ".")
    if w.get("comps"):
        parts.append("Complications: " + ", ".join(w["comps"]).lower() + ".")
    if w.get("aka") is not None and len(w.get("variants") or []) > 1:   # colourways folded into one watch (variants.py)
        names = [v.get("name") for v in w["variants"] if v.get("name")]
        parts.append(f"It comes in {len(names)} colourways: " + ", ".join(names[:12]) + (" and more" if len(names) > 12 else "") + ".")
    return " ".join(parts)

class Insights:
    """Data comparisons such as 'thinner than 82% of automatic watches we track'."""
    def __init__(self, watches):
        self.thick = collections.defaultdict(list); self.price = collections.defaultdict(list)
        for w in watches:
            if has(w, "mov") and has(w, "thick") and w["thick"] > 0: self.thick[w["mov"]].append(float(w["thick"]))
            if has(w, "mov") and has(w, "price") and (w.get("currency") or "USD") == "USD" and w["price"] > 0 and not w.get("_price_bad"): self.price[w["mov"]].append(float(w["price"]))
        self.all = {k: sorted(float(w[k]) for w in watches if has(w, k) and w[k] > 0) for k in ("size", "l2l", "wr", "thick")}
        self.brand = collections.defaultdict(lambda: collections.defaultdict(list))
        for w in watches:
            for k in ("size", "thick", "l2l"):
                if has(w, k) and w[k] > 0: self.brand[w["brand"]][k].append(float(w[k]))
            if has(w, "price") and (w.get("currency") or "USD") == "USD" and w["price"] > 0 and not w.get("_price_bad"): self.brand[w["brand"]]["price"].append(float(w["price"]))
        for d in (self.thick, self.price):
            for v in d.values(): v.sort()
        for b in self.brand.values():
            for v in b.values(): v.sort()

    @staticmethod
    def _pct(xs, x):
        """(percent of the list below x, percent above x)"""
        return 100 * bisect.bisect_left(xs, x) / len(xs), 100 * (len(xs) - bisect.bisect_right(xs, x)) / len(xs)
    def lines(self, w):
        out, m = [], w.get("mov")
        label = {"Manual": "manual-wind"}.get(m, (m or "").lower())
        xs = self.thick.get(m, [])
        if has(w, "thick") and len(xs) >= 200:
            below = bisect.bisect_left(xs, float(w["thick"])); above = len(xs) - bisect.bisect_right(xs, float(w["thick"]))
            if above >= below: out.append(f"Thinner than {round(100 * above / len(xs))}% of the {len(xs):,} {label} watches with a published thickness that we track.")
            else: out.append(f"Thicker than {round(100 * below / len(xs))}% of the {len(xs):,} {label} watches with a published thickness that we track.")
        ps = self.price.get(m, [])
        if has(w, "price") and (w.get("currency") or "USD") == "USD" and not w.get("_price_bad") and len(ps) >= 200:
            below = bisect.bisect_left(ps, float(w["price"]))
            out.append(f"Priced higher than {round(100 * below / len(ps))}% of the {len(ps):,} {label} watches with a US dollar list price.")
        # Catalogue-wide ranks for the other dimensions
        for k, word, unit, lo, hi in (("size", "diameter", "mm", "Smaller", "Larger"), ("l2l", "lug-to-lug", "mm", "Shorter", "Longer"), ("wr", "water resistance", "m", "Less", "More")):
            xs = self.all.get(k, [])
            if has(w, k) and len(xs) >= 200:
                b, a = self._pct(xs, float(w[k]))
                if max(a, b) >= 60:
                    out.append(f"{hi if b >= a else lo} {word} than {min(99, round(max(a, b)))}% of the {len(xs):,} watches that publish it." if k != "wr" else
                               f"{'Better' if b >= a else 'Lower'} water resistance than {round(max(a, b))}% of the {len(xs):,} watches that publish it.")
        # Against the rest of its own brand
        bd = self.brand.get(w["brand"], {})
        for k, word, hi, lo in (("size", "diameter", "Larger", "Smaller"), ("thick", "thickness", "Thicker", "Thinner"), ("price", "price", "", "")):
            xs = bd.get(k, [])
            if has(w, k) and len(xs) >= 6 and (k != "price" or ((w.get("currency") or "USD") == "USD" and not w.get("_price_bad"))):
                b, a = self._pct(xs, float(w[k]))
                if max(a, b) >= 70:
                    out.append(f"{hi if b >= a else lo}{'' if k == 'thick' else ' ' + word} than {round(max(a, b))}% of {w['brand']}'s {len(xs):,} watches that publish it." if k != "price" else
                               f"{'More expensive' if b >= a else 'Cheaper'} than {round(max(a, b))}% of {w['brand']}'s {len(xs):,} priced watches.")
        # How it wears
        if has(w, "size") and has(w, "l2l") and w["size"] > 0:
            r = float(w["l2l"]) / float(w["size"])
            if r >= 1.28: out.append(f"Wears larger than its {num(w['size'])} mm diameter: the {num(w['l2l'])} mm lug-to-lug is {round(100 * (r - 1))}% longer than the case is wide.")
            elif r <= 1.12: out.append(f"Wears smaller than its {num(w['size'])} mm diameter: the {num(w['l2l'])} mm lug-to-lug is only {round(100 * (r - 1))}% longer than the case is wide.")
        return out

def similar(w, brand_pages, bucket):
    """Six close watches from the same brand and six from other brands (one per brand).
    heapq picks the few nearest instead of sorting every candidate for each of ~18k pages; ties break on id,
    so the result is exactly what sorting would give."""
    key = lambda x: (x.get("mov") != w.get("mov"), x.get("mat") != w.get("mat"), abs((x.get("size") or 0) - (w.get("size") or 0)), x["id"])
    same = heapq.nsmallest(6, (x for x in brand_pages.get(w["brand"], []) if x is not w), key=key)
    other, seen = [], {w["brand"]}
    if has(w, "size"):
        pool = []
        for d in (0, -1, 1):
            pool += bucket.get((w.get("mov"), w.get("mat"), round(w["size"]) + d), [])[:400]
        size, thick = w["size"], (w.get("thick") or 99)
        wp = w["price"] if has(w, "price") and w["price"] else None
        def dist(x):
            d = abs(x["size"] - size) + 0.5 * abs((x.get("thick") or 99) - thick) / 2
            if wp is not None and has(x, "price") and x["price"]:
                d += abs(x["price"] - wp) / max(x["price"], wp)
            return (d, x["id"])
        heap = [(dist(x), i, x) for i, x in enumerate(pool)]
        heapq.heapify(heap)
        while heap and len(other) < 6:
            _, _, x = heapq.heappop(heap)
            if x["brand"] in seen: continue
            other.append(x); seen.add(x["brand"])
    return same, other

def offers_html(w):
    """Prices at the brand's authorised resellers (scraper.reseller_offers), shown under the maker link."""
    rows = [o for o in (w.get("offers") or []) if o.get("url") and o.get("price")]
    if not rows: return ""
    return ('<ul class="offers"><li class="oh">Also sold at</li>' + "".join(
        f'<li><a href="{esc(o["url"])}" target="_blank" rel="noopener">{esc(o["store"])}</a> '
        f'{"from " if o.get("from") else ""}{esc(price_str({"currency": o.get("currency")}, o["price"]))}</li>' for o in rows) + "</ul>")

def sold_word(v):
    return ' · <span class="so">Sold out</span>' if v.get("available") is False else ""

def vprice(w, v):
    """" · $950" after a variant's name, when the variants are priced differently."""
    ps = {x.get("price") for x in w.get("variants") or [] if x.get("price")}
    return f" · {price_str(w, v['price'])}" if len(ps) > 1 and v.get("price") else ""

def watch_page(w, bslug, brand_pages, bucket, insights, published):
    core = display_name(w)
    twin = f" ({w['_twin']})" if w.get("_twin") else ""
    facts = ", ".join(x for x in [f"{num(w['size'])}mm" if has(w, "size") else "", w.get("mat") if has(w, "mat") else "", w.get("mov") if has(w, "mov") else ""] if x)
    if twin:
        title = f"{core}{twin} Specs"
    elif facts and len(core) + len(facts) <= 52:
        title = f"{core} ({facts}) Specs"
    elif len(core) <= 46:
        title = f"{core}: Specs & Dimensions"
    else:
        title = f"{core} Specs"
    if len(title) > TITLE_MAX:   # retailer names can be very long; keep the title within what search results show
        t2 = twin if TITLE_MAX - 6 - len(twin) >= 24 else ""   # the twin tag only goes in the title when there is room for it
        title = f"{short_name(core, TITLE_MAX - 6 - len(t2))}{t2} Specs"
        if TITLES.setdefault(title, w["p"]) != w["p"]:       # shortening made it identical to another watch's title: keep this one's full wording
            title = f"{core}{twin} Specs"
    d = [f"{num(w['size'])} mm" + (f" {w['mat'].lower()}" if has(w, "mat") else "") + " case" if has(w, "size") else ""]
    d += [f"{num(w['thick'])} mm thick" if has(w, "thick") else "", f"{num(w['l2l'])} mm lug-to-lug" if has(w, "l2l") else "",
          f"{num(w['lug'])} mm lugs" if has(w, "lug") else "", (w["mov"].lower() + (f" {w['mov_model']}" if has(w, "mov_model") else "") + " movement") if has(w, "mov") else "",
          f"{num(w['wr'])} m water resistance" if has(w, "wr") else ""]
    desc = f"{core}{twin} specs: " + ", ".join(x for x in d if x) + "."
    if has(w, "price"): desc += f" List price {price_str(w)}."
    if len(desc) < 140: desc += " Compare with similar watches."
    desc = desc if len(desc) <= 160 else desc[:157].rsplit(" ", 1)[0] + "…"
    bpath = f"/brands/{bslug[w['brand']]}/"
    crumbs = [("Home", "/"), ("Brands", "/brands/"), (w["brand"], bpath), (w["name"], w["p"])]
    variants = w.get("variants") or []
    vlist = variants or [dict(name=w["name"], image=w.get("image"), image_url=w.get("image_url"), price=w.get("price"))]
    main_img = img_of(w, vlist[0])
    sw = ""
    if len(variants) > 1:
        label = (w.get("option_names") or ["Variants"])[0]
        sw = (f'<div class="vc">{len(variants)} variants' + (" · " + esc(" / ".join(w["option_names"])) if w.get("option_names") else "") + "</div>"
              f'<div class="vs" role="group" aria-label="{esc(label)}">' + "".join(
                  f'<button type="button" class="sw{" on" if j == 0 else ""}" data-v="{j}" aria-pressed="{"true" if j == 0 else "false"}" title="{esc(v.get("name"))}" aria-label="{esc(v.get("name"))}">'
                  + (f'<img src="{esc(img_of(w, v))}" alt="{esc(v.get("name") or core)}" loading="lazy" width="44" height="44">' if img_of(w, v) else esc(v.get("name"))) + "</button>" for j, v in enumerate(variants[:80]))
              + "</div>" + f'<div class="vn" id="vn">{esc(variants[0].get("name"))}{esc(vprice(w, variants[0]))}{sold_word(variants[0])}</div>')
    key = "".join(f'<dt>{esc(BY_KEY[k]["label"])}</dt><dd data-k="{k}">{cell(w, k)}</dd>' for k in ("country", "size", "case_width", "case_length", "l2l", "thick", "lug", "mat", "mov", "wr") if k in BY_KEY and (k not in OPTIONAL or has(w, k)))
    tags = "".join(f'<span>{esc(c)}</span>' for c in (w.get("comps") or []))
    groups = list(dict.fromkeys(f["group"] for f in FIELDS))
    def table(g):
        rows = "".join(f'<tr><th scope="row">{esc(f["label"])}</th><td data-k="{f["k"]}">{cell(w, f["k"])}</td><td class="e"><button type="button" class="ed" data-k="{f["k"]}" hidden aria-label="Suggest a correction to {esc(f["label"])}" title="Suggest a correction">✎</button></td></tr>' for f in FIELDS if f["group"] == g and (has(w, f["k"]) or f["k"] not in ("jewels", "mov_h", "lift", "accuracy", "case_width", "case_length")))
        return f"<h3>{esc(g)}</h3><table>{rows}</table>"
    same, other = similar(w, brand_pages, bucket)
    ins = insights.lines(w)
    # The picture is a link to the maker's site; on a watch with variants it is also a carousel (buttons are revealed by watch-page.js)
    pic = (f'<img id="mainImg" src="{esc(main_img)}" alt="{esc(core)}" width="420" height="320" fetchpriority="high">' if main_img else "")
    car_html = (f'<div class="bigpic car" id="car"><a class="carlink" id="carLink" href="{esc(vlist[0].get("url") or w["url"])}" target="_blank" rel="noopener" aria-label="View {esc(core)} on {esc(w["brand"])}\'s site">{pic}</a>'
                + ('<button type="button" class="carbtn prev" aria-label="Previous variant" hidden>‹</button><button type="button" class="carbtn next" aria-label="Next variant" hidden>›</button><div class="cardots" hidden></div>' if len(variants) > 1 else "")
                + "</div>")
    body = (f'<main class="watch"><header class="wh"><div class="br"><a href="/brands/{slug(w["brand"])}/">{esc(w["brand"])}</a></div><h1>{esc(w["name"])}{esc(twin)}</h1></header>'
            f'<div class="wgrid"><div>' + car_html + ""
            + sw + f'<div class="price" id="price">{esc(price_str(w))}{sold_badge(w)}</div>{since_note(w)}</div>'
            f'<div><dl class="keyspec">{key}</dl>' + (f'<div class="tg">{tags}</div>' if tags else "")
            + '<div class="acts"><button type="button" class="cmpb" id="cmpBtn" aria-pressed="false" hidden>+ Add to compare</button><button type="button" id="fixBtn" hidden>Suggest a correction</button></div>'
            f'<a class="maker" id="makerLink" href="{esc(w["url"])}" target="_blank" rel="noopener">View on {esc(w["brand"])}\'s site →</a>' + offers_html(w) + "</div></div>"
            + (f'<section class="about"><h2>How It Compares</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in ins) + "</ul></section>" if ins else "")
            +
            f'<section class="specs" aria-labelledby="fs"><h2 id="fs">Full Specifications</h2><div class="cols"><div>' + "".join(table(g) for g in groups[:3]) + "</div><div>" + "".join(table(g) for g in groups[3:]) + "</div></div>"
            '<p class="legend"><span class="st-unk">Unknown</span> = not published by the maker, or not found yet · <span class="st-na">N/A</span> = doesn\'t apply to this watch · '
            '<sup class="srcm">c</sup> from the movement calibre\'s published spec · <sup class="srcm">✓</sup> community-corrected · <sup class="srcm">†</sup> from a review or reference site</p></section>'
            + '<div data-wcm-ad="watch"></div>'
            + (f'<section><h2>More From {esc(w["brand"])}</h2><div class="grid">' + "".join(card(x) for x in same) + f'</div><p><a href="{esc(bpath)}">All {esc(w["brand"])} watches →</a></p></section>' if same else "")
            + (f'<section><h2>Similar Watches from Other Brands</h2><div class="grid">' + "".join(card(x) for x in other) + "</div></section>" if other else "")
            + "</main>")
    keep = ["id", "aka", "brand", "name", "url", "image", "image_url", "currency", "variants", "option_names", "na", "src", "us_verified", "offers", "fx", "sold_out", "sold_since"] + [f["k"] for f in FIELDS]
    data = {k: w[k] for k in keep if k in w}
    body += '\n<script type="application/json" id="wdata">' + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"
    props = [{"@type": "PropertyValue", "name": BY_KEY[k]["label"], "value": fmt(w, k)} for k in ("size", "case_width", "case_length", "thick", "l2l", "lug", "mat", "wr", "mov", "mov_model", "pr", "crystal", "country") if k in BY_KEY and has(w, k)]
    prod = {"@context": "https://schema.org", "@type": "Product", "name": core, "url": SITE + w["p"],
            "brand": {"@type": "Brand", "name": w["brand"]}, "category": "Watch", "additionalProperty": props}
    if has(w, "ref"): prod["mpn"] = w["ref"]                       # the reference people search for
    if main_img: prod["image"] = abs_url(main_img)
    if has(w, "price") and float(w["price"]) > 0 and not w.get("_price_bad"):
        offer = {"@type": "Offer", "price": num(w["price"]), "priceCurrency": w.get("currency") or "USD", "url": w["url"]}
        if w.get("available") is True: offer["availability"] = "https://schema.org/InStock"
        elif w.get("available") is False: offer["availability"] = "https://schema.org/OutOfStock"
        prod["offers"] = offer
    thin = score(w) < INDEX_SCORE
    return page(w["p"], title, desc, body, crumbs, [prod], og_image=main_img, og_type="product", noindex=thin, ads=True,
                scripts='<script src="/fields.js" defer></script><script src="/watch-page.js" defer></script>')

# ------------------------------------------------------------------------------------------------ brand pages
def related_brands(b, info, indexable, n=6):
    """Other brands worth a link from this brand's page: same country first, then the same usual movement; the brands with
    the most watches within each group, so every indexable brand page links to others and is linked from several."""
    c0, m0, _ = info[b]
    cand = [x for x in indexable if x != b]
    key = lambda x: (info[x][0] != c0 or not c0, info[x][1] != m0, -info[x][2], x.lower())
    return [(x, f"/brands/{slug(x)}/") for x in sorted(cand, key=key)[:n]]

SORT_JS = """<script>
document.addEventListener("click",function(e){var b=e.target.closest("table.sortable th button");if(!b)return;
 var th=b.parentNode,t=th.closest("table"),i=[].indexOf.call(th.parentNode.children,th),num=th.dataset.type==="num";
 var dir=th.getAttribute("aria-sort")==="ascending"?"descending":"ascending";
 [].forEach.call(t.querySelectorAll("th"),function(x){x.removeAttribute("aria-sort")});th.setAttribute("aria-sort",dir);
 var tb=t.tBodies[0],rows=[].slice.call(tb.rows);
 var key=function(r){var c=r.cells[i],v=c.getAttribute("data-v");if(v===null)v=c.textContent.trim();return num?(v===""?null:parseFloat(v)):v.toLowerCase()};
 rows.sort(function(a,b){var x=key(a),y=key(b);if(x===null||x!==x)return y===null||y!==y?0:1;if(y===null||y!==y)return-1;   // unknowns last, either way
  var c=num?x-y:x.localeCompare(y,undefined,{numeric:true});return dir==="ascending"?c:-c});
 rows.forEach(function(r){tb.appendChild(r)})});
</script>"""

def site_label(url):
    return re.sub(r"^www\.", "", re.sub(r"^https?://", "", (url or "").strip()).split("/")[0])

def catalogue_norms(ws):
    """Catalogue-wide figures each brand is compared with."""
    st = summary_stats(ws)
    mech = sum(1 for w in ws if w.get("mov") in ("Automatic", "Manual")); known = sum(1 for w in ws if has(w, "mov"))
    return dict(st, mech=mech / known if known else 0)

def brand_intro(b, ws, s, norms):
    """Plain sentences about this brand's range, each worked out from its own listings."""
    if not norms or len(ws) < 3: return ""
    name, out = brand_short(b), []
    country = s["country"][0][0] if s["country"] else None
    out.append(f"We track {len(ws):,} {name} watches" + (f". The brand is based in {country}" if country else "") + ".")
    def against(x, y, more, less, tol):
        return "about the same as" if abs(x - y) <= tol else more if x > y else less
    if s["size"] and s["size"][3] >= 3 and norms["size"]:
        lo, mid, hi, n = s["size"]
        out.append(f"Across the {n:,} with a published diameter, the middle size is {num(mid)} mm (range {num(lo)} to {num(hi)} mm), "
                   f"{against(mid, norms['size'][1], 'larger than', 'smaller than', 0.5)} the {num(norms['size'][1])} mm middle of our whole catalogue.")
    if s["thick"] and s["thick"][3] >= 3 and norms["thick"]:
        mid = s["thick"][1]
        out.append(f"The middle thickness is {num(mid)} mm, {against(mid, norms['thick'][1], 'thicker than', 'slimmer than', 0.4)} the catalogue figure of {num(norms['thick'][1])} mm.")
    p2 = []
    known = [w for w in ws if has(w, "mov")]
    if len(known) >= 3:
        kinds = collections.Counter(w["mov"] for w in known).most_common(3)
        p2.append("Of the watches with a known movement type, " + ", ".join(f"{c:,} {'are' if c != 1 else 'is'} {m.lower()}" for m, c in kinds) + ".")
    spell = collections.defaultdict(collections.Counter)   # the same calibre written in different cases counts once
    for w in ws:
        if has(w, "mov_model"): spell[str(w["mov_model"]).lower()][str(w["mov_model"])] += 1
    cals = [(c.most_common(1)[0][0], sum(c.values())) for c in sorted(spell.values(), key=lambda c: -sum(c.values()))[:3]]
    if cals: p2.append("The calibres seen most often are " + ", ".join(f"{m} ({c:,})" for m, c in cals) + ".")
    if s["usd"] and s["usd"][3] >= 3 and norms["usd"]:
        lo, mid, hi, n = s["usd"]
        p2.append(f"US dollar list prices run from ${lo:,.0f} to ${hi:,.0f}, with a middle price of ${mid:,.0f} "
                  f"(catalogue: ${norms['usd'][1]:,.0f}).")
    wr = [w for w in ws if has(w, "wr")]
    if len(wr) >= 3:
        k = sum(1 for w in wr if float(w["wr"]) >= 100)
        p2.append(f"{k:,} of {len(wr):,} with a published water rating reach 100 m or more.")
    return "".join(f'<p class="intro">{esc(" ".join(x))}</p>' for x in (out, p2) if x)

def brand_page(b, path, ws_pages, ws_all, site, related=(), norms=None):
    s = summary_stats(ws_all)
    country = s["country"][0][0] if s["country"] else None
    top = diverse(ws_pages, 12)
    rest = sorted([w for w in ws_pages if w not in top], key=lambda w: w["name"].lower())
    table = ""
    if rest:
        def th(label, typ): return f'<th data-type="{typ}"><button type="button">{label}</button></th>'
        usd = lambda w: f"{float(w['price']) * (w.get('fx') or 1):.2f}" if has(w, "price") else ""
        table = ('<h2>All ' + esc(b) + ' Watches</h2><table class="list sortable"><thead><tr>' + th("Watch", "text") + th("Diameter", "num") + th("Thickness", "num") + th("Movement", "text") + th("Price", "num")
                 + '</tr></thead><tbody>'
                 + "".join(f'<tr><td data-v="{esc(w["name"])}"><a href="{esc(w["p"])}" title="{esc(w["name"])}">{esc(card_name(w, 60))}</a></td>'
                           f'<td data-v="{w["size"] if has(w, "size") else ""}">{esc(fmt(w, "size")) if has(w, "size") else "–"}</td>'
                           f'<td data-v="{w["thick"] if has(w, "thick") else ""}">{esc(fmt(w, "thick")) if has(w, "thick") else "–"}</td>'
                           f'<td data-v="{esc(w.get("mov") or "")}">{esc(w.get("mov") or "–")}</td><td data-v="{usd(w)}">{esc(price_str(w)) or "–"}</td></tr>' for w in rest)
                 + "</tbody></table>" + SORT_JS)
    more = len(ws_all) - len(ws_pages)
    bs = brand_short(b)
    link = f' <a class="bsite" href="{esc(site)}" target="_blank" rel="noopener" title="{esc(b)} official website">{esc(site_label(site))} ↗</a>' if site else ""
    body = (f'<main class="list-page"><h1>{esc(bs)}{link}</h1>{brand_intro(b, ws_all, s, norms)}{glance(s, country)}'
            + f'<p class="note">Are you {esc(b)}? Fix a spec, change an image or get in touch: <a href="/for-brands/">information for brands</a>.</p>'
            + f'{listing(top + [w for w in ws_pages if w not in top], True)}<script src="/listing.js" defer></script>{table}'
            + (f'<section><h2>Related Brands</h2><p class="pills">' + "".join(f'<a href="{esc(u)}">{esc(brand_short(n))}</a>' for n, u in related) + "</p></section>" if related else "")
            + (f'<p class="note">{more:,} more {esc(b)} listing{"s" if more != 1 else ""} with fewer published specs can be filtered in the <a href="/">watch finder</a>.</p>' if more > 0 else "")
            + '<div data-wcm-ad="list"></div></main>')
    title = f"{bs} Watches: Specs, Sizes & Prices"
    desc = f"Compare {len(ws_all):,} {bs} watches by case size, thickness, lug-to-lug, movement and price." + (f" {b} is based in {country}." if country else "")
    crumbs = [("Home", "/"), ("Brands", "/brands/"), (b, path)]
    coll = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{bs} watches", "url": SITE + path, "about": {"@type": "Brand", "name": b},
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(ws_pages), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + w["p"]} for i, w in enumerate(top)]}}
    return page(path, title, desc[:160], body, crumbs, [coll], noindex=len(ws_pages) < INDEX_BRAND_WATCHES, ads=True, og_image=img_of(top[0]) if top else None)

# ------------------------------------------------------------------------------------------------ landing pages
def views(w):
    """The watch as each of its colourways (variants.py), or just the watch."""
    vs = w.get("variants") or []
    if w.get("aka") is None or not any(v.get("x") for v in vs): return [w]
    return [{**w, **(v.get("x") or {})} for v in vs]

def as_matched(l, w):
    """For a landing card: the watch shown in the first colourway that fits the landing, linking straight to it."""
    vs = views(w)
    for i, v in enumerate(vs):
        try: ok = l["f"](v)
        except Exception: ok = False
        if ok:
            if i == 0: return w
            var = w["variants"][i]
            return {**v, "p": w["p"] + "?v=" + var["s"], "image": var.get("image") or w.get("image"), "image_url": var.get("image_url") or w.get("image_url"),
                    "price": var.get("price", w.get("price"))}
    return w

def fits(l, w):
    try: return any(l["f"](v) for v in views(w))
    except Exception: return False

def landing_page(l, matched_all, matched_pages, published, by_path):
    s = summary_stats(matched_all)
    n = len(matched_all)
    show = diverse(matched_pages, 12)
    # Collection pages are linked only from /browse/: no intro text, no links to other collections
    crumbs = [("Home", "/"), ("Collections", "/browse/"), (l["h1"], l["path"])]
    body = (f'<main class="list-page"><h1>{esc(l["h1"])}</h1>'
            + f'<h2>At a Glance</h2>{glance(s)}'
            + f'<h2>{esc(l["h1"])} to Compare</h2><p class="note">All {len(matched_pages):,} of {n:,} matches with their own page, from {len({w["brand"] for w in matched_pages})} brands. '
              f'Use the <a href="/">watch finder</a> to filter all {n:,} by more than 25 specs.</p>'
            + listing([as_matched(l, w) for w in matched_pages]) + '<script src="/listing.js" defer></script>'
            + "".join(f"<p>{esc(x)}</p>" for x in l.get("tips") or []) + "</main>")
    title = l["title"]
    coll = {"@context": "https://schema.org", "@type": "CollectionPage", "name": l["h1"], "url": SITE + l["path"], "description": l["desc"].replace("{n}", f"{n:,}"),
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(show), "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + w["p"]} for i, w in enumerate(show)]}}
    return page(l["path"], title, l["desc"].replace("{n}", f"{n:,}")[:160], body, crumbs, [coll], ads=True, og_image=img_of(show[0]) if show else None)

# ------------------------------------------------------------------------------------------------ main entry
def browse_block(published, top_brands):
    # collection pages are linked only from /browse/ (and the site menu), so the home page lists brands only
    out = ['<section class="browse" aria-labelledby="browse-h"><h2 id="browse-h">Popular Brands</h2>']
    out.append('<p class="bchips-static"><p class="bchips-static">' + " · ".join(f'<a href="{esc(u)}">{esc(b)}</a>' for b, u in top_brands)
               + ' · <a href="/brands/"><b>All brands →</b></a> · <a href="/browse/"><b>All collections →</b></a></p></section>')
    return "".join(out)

def flag_prices(watches):
    """A US price far below the brand's typical price is usually a strap or a part, not the watch:
    keep it on the watch page, but leave it out of price collections, price statistics and schema."""
    by = collections.defaultdict(list)
    for w in watches:
        if has(w, "price") and (w.get("currency") or "USD") == "USD" and w["price"] > 0: by[w.get("brand")].append(float(w["price"]))
    med = {b: statistics.median(v) for b, v in by.items() if len(v) >= 5}
    n = 0
    for w in watches:
        m = med.get(w.get("brand"))
        if m and has(w, "price") and (w.get("currency") or "USD") == "USD" and float(w["price"]) < 0.2 * m:
            w["_price_bad"] = True; n += 1
    return n

def fnv1a(s):
    """32-bit FNV-1a over the string's UTF-16 code units: the same number functions/brands/[[path]].js computes."""
    h = 0x811C9DC5
    for ch in s.encode("utf-16-le").decode("utf-16-le"):
        for unit in ([ord(ch)] if ord(ch) < 0x10000 else [0xD800 + ((ord(ch) - 0x10000) >> 10), 0xDC00 + ((ord(ch) - 0x10000) & 0x3FF)]):
            h = ((h ^ unit) * 0x01000193) & 0xFFFFFFFF
    return h

def build_shards(dist, html_by_path, moved=None):
    """Watch pages that don't fit in the file limit: their finished HTML, grouped into _wdata/<k>.txt by a hash of
    the page path, plus _wdata/meta.json with the shard count. functions/brands/[[path]].js serves them.
    Shard layout: one line of JSON {path: [start, length]} (UTF-16 offsets into the rest), then the pages back to back.
    The function parses only that small index and slices the text, which keeps it well inside the free plan's 10 ms CPU.
    `moved` {old path: new url}: old addresses that don't fit in _redirects. Their index entry is the new url (a string),
    and the function answers it with a 301."""
    out = dist / "_wdata"
    out.mkdir(exist_ok=True)
    total = sum(len(h.encode()) for h in html_by_path.values())
    n = max(1, min(SHARD_SLOTS - 1, -(-total // SHARD_BYTES)))
    shards = [dict() for _ in range(n)]
    for path, html in html_by_path.items():
        shards[fnv1a(path) % n][path] = html
    moves = [dict() for _ in range(n)]
    for path, to in (moved or {}).items():
        if path not in html_by_path: moves[fnv1a(path) % n][path] = to
    u16 = lambda s: len(s.encode("utf-16-le")) // 2
    for k, s in enumerate(shards):
        index, pos = {}, 0
        for path, html in s.items():
            index[path] = [pos, u16(html)]; pos += u16(html)
        index.update(moves[k])
        (out / f"{k}.txt").write_text(json.dumps(index, separators=(",", ":")) + "\n" + "".join(s.values()))
    (out / "meta.json").write_text(json.dumps({"n": n, "pages": len(html_by_path), "moved": sum(len(m) for m in moves)}))
    return n

def build(dist, watches, brands_json="brands.json", ledger_path=None):
    dist = pathlib.Path(dist)
    ledger = load_ledger(ledger_path) if ledger_path else {"live": {}, "gone": []}
    pre = sum(1 for p in dist.rglob("*") if p.is_file())
    nbrands = len({w["brand"] for w in watches if w.get("brand")})
    reserved = pre + nbrands + len(LANDINGS) + 20      # brand pages, landings, hubs, sitemaps, robots, 404, css/js
    info = plan(watches, reserved, stay=set(ledger["live"].values()))
    static_pages, dyn, bslug = info["pages"], info["dyn"], info["bslug"]
    pages = static_pages + dyn                          # every watch page, whether a file or built on request
    sites, tiers = {}, {}
    if pathlib.Path(brands_json).exists():
        for b in json.loads(pathlib.Path(brands_json).read_text()):
            sites[b.get("name")] = b.get("website") or b.get("site")
            tiers[b.get("name")] = b.get("tier")
    for w in watches:
        if tiers.get(w.get("brand")): w["_tier"] = tiers[w["brand"]]
    price_flags = flag_prices(watches)
    brand_pages = collections.defaultdict(list)
    for w in pages: brand_pages[w["brand"]].append(w)
    brand_all = collections.defaultdict(list)
    for w in watches:
        if w.get("brand") and not is_accessory(w): brand_all[w["brand"]].append(w)
    # landings: publish only those the data supports
    published, by_path = [], {}
    real = [w for w in watches if w.get("brand") and not is_accessory(w)]
    matches = {}
    for l in LANDINGS:
        mp = [w for w in pages if fits(l, w)]
        if len(mp) >= MIN_WATCHES and len({w["brand"] for w in mp}) >= MIN_BRANDS:
            published.append(l); by_path[l["path"]] = l
            matches[l["path"]] = ([w for w in real if fits(l, w)], mp)
    for l in published:                                 # a child whose parent wasn't published hangs off /browse/
        if l.get("parent") and l["parent"] not in by_path: l["parent"] = None
    # colourways that used to have pages of their own now live on their watch's page: send old links there
    live = {w["p"] for w in pages}
    redirects = {}
    for w in watches:
        if not w.get("p"): continue
        if w.get("listing_title"):                      # names tidied by quality.py: the old address still works
            old = f"/brands/{bslug[w['brand']]}/{slug(model_name({'brand': w['brand'], 'name': w['listing_title']})) or 'x'}/"
            if old != w["p"] and old not in live and old not in redirects: redirects[old] = w["p"]
        for name, s in w.get("_orig") or []:
            old = f"/brands/{bslug[w['brand']]}/{slug(model_name({'brand': w['brand'], 'name': name})) or 'x'}/"
            if old != w["p"] and old not in live and old not in redirects:
                redirects[old] = f"{w['p']}?v={s}"
    brand_paths = {f"/brands/{bslug[b]}/" for b in brand_pages}
    gone = gone_redirects(ledger, live, brand_paths, redirects)
    if ledger_path:
        pathlib.Path(ledger_path).write_text(json.dumps({"live": {w["p"]: w["id"] for w in pages}, "gone": gone}, sort_keys=True, separators=(",", ":")))
    rules = ["/origin/* / 301"]                         # country pages were removed; the finder's Country filter replaces them
    (dist / "_redirects").write_text("".join(r + "\n" for r in rules)
                                     + "".join(f"{a} {b} 301\n" for a, b in sorted(redirects.items())[:REDIRECT_LIMIT - len(rules)]))
    overflow = dict(sorted(redirects.items())[REDIRECT_LIMIT - len(rules):])   # the rest are answered by the /brands/ function
    # watch pages
    bucket = collections.defaultdict(list)
    for w in sorted(pages, key=lambda w: (-score(w), w["id"])):
        if has(w, "size"): bucket[(w.get("mov"), w.get("mat"), round(w["size"]))].append(w)
    insights = Insights(real)
    for w in static_pages:
        write(dist, w["p"], watch_page(w, bslug, brand_pages, bucket, insights, published))
    shards = build_shards(dist, {w["p"]: watch_page(w, bslug, brand_pages, bucket, insights, published) for w in dyn}, overflow)
    # brand pages + index
    indexable_brands = []
    binfo = {}
    for b, ws in brand_pages.items():
        st = summary_stats(brand_all[b])
        binfo[b] = (st["country"][0][0] if st["country"] else None, st["mov"][0][0] if st["mov"] else None, len(ws))
    indexable = [b for b, ws in brand_pages.items() if len(ws) >= INDEX_BRAND_WATCHES]
    norms = catalogue_norms(real)
    for b, ws in brand_pages.items():
        path = f"/brands/{bslug[b]}/"
        write(dist, path, brand_page(b, path, ws, brand_all[b], sites.get(b), related_brands(b, binfo, indexable) if len(indexable) > 1 else (), norms))
        if len(ws) >= INDEX_BRAND_WATCHES: indexable_brands.append(path)
    letters = collections.OrderedDict()
    for b in sorted(brand_pages, key=lambda b: slug(b)):
        letters.setdefault((slug(b)[:1] or "#").upper() if slug(b)[:1].isalpha() else "#", []).append(b)
    body = ('<main class="list-page"><h1>Watch Brands A–Z</h1><p class="lede">' + f"{len(brand_pages):,} brands, from household names to independent microbrands. "
            "Each brand page lists its watches with case size, thickness, movement and price.</p>"
            + '<p class="az">' + " ".join(f'<a href="#l-{esc(k)}">{esc(k)}</a>' for k in letters) + "</p>"
            + "".join(f'<h2 id="l-{esc(k)}">{esc(k)}</h2>' + a_list([(b, f"/brands/{bslug[b]}/", f"{len(brand_all[b])} watch{'es' if len(brand_all[b]) != 1 else ''}") for b in bs]) for k, bs in letters.items())
            + "</main>")
    write(dist, "/brands/", page("/brands/", "Watch Brands A–Z: Microbrands & Major Makers", f"Browse {len(brand_pages):,} watch brands and compare their watches by size, thickness, movement and price.",
                                 body, [("Home", "/"), ("Brands", "/brands/")], ads=True))
    for l in published:
        write(dist, l["path"], landing_page(l, *matches[l["path"]], published, by_path))
    # browse hub
    groups = collections.OrderedDict()
    for l in published:                               # every collection is listed here: this is the only page that links to them
        groups.setdefault(l["group"], []).append(l)
    def ordered(ls):                                  # each top-level collection followed by its narrower ones
        kids = collections.defaultdict(list)
        for l in ls: kids[l.get("parent")].append(l)
        out = []
        def walk(p):
            for l in kids.get(p, []): out.append(l); walk(l["path"])
        walk(None)
        return out + [l for l in ls if l not in out]
    body = ('<main class="list-page"><h1>Curated Watch Collections</h1>'
            '<p class="lede">Watches grouped by case material, movement and calibre, complications, size, thickness, lug-to-lug, lug width, water resistance, price and brand type. '
            'To combine filters freely, use the <a href="/">watch finder</a>.</p>'
            + "".join(f"<h2>{esc(g)}</h2>" + a_list([(l["h1"], l["path"], f"{len(matches[l['path']][0]):,}") for l in ordered(ls)]) for g, ls in groups.items()) + "</main>")
    write(dist, "/browse/", page("/browse/", "Browse Watches by Material, Movement, Size & Price", "Curated watch collections by case material, movement, complication, case size, thickness, water resistance, price and brand origin.",
                                 body, [("Home", "/"), ("Collections", "/browse/")], ads=True))
    # homepage: static browse links so crawlers can reach everything without running the app
    top = sorted(brand_pages, key=lambda b: -len(brand_pages[b]))[:30]
    idx = dist / "index.html"
    if idx.exists():
        t = idx.read_text()
        t = t.replace("<!--SEO:BROWSE-->", "")          # owner removed the Popular Brands list from the home page (13 Dec 2026)
        idx.write_text(t)
    write(dist, "/feedback/", feedback_page())
    write(dist, "/stats/", page("/stats/", "Watch Statistics: Prices, Materials, Sizes and Movements", "The most and least expensive watches, case materials, movements, sizes, countries and more across every watch on Watch Chooser.",
                                stats.body(real), [("Home", "/"), ("Statistics", "/stats/")], ads=True))
    for path, title, desc, body in guides.build(real):
        crumbs = [("Home", "/"), ("Guides", "/guides/")] + ([(title, path)] if path != "/guides/" else [])
        write(dist, path, page(path, title, desc, body, crumbs, og_type="article" if path != "/guides/" else "website", ads=True))
    for make in site_pages.ALL:                       # about, contact, for brands, terms, privacy, disclosure
        path, title, desc, body = make()
        write(dist, path, page(path, title, desc, body, [("Home", "/"), (title, path)]))
    # 404
    (dist / "404.html").write_text(page("/404.html", "Page Not Found", "That page doesn't exist.", '<main class="list-page"><h1>Page Not Found</h1><p class="lede">That page doesn\'t exist, or the watch is no longer listed.</p>'
                                        '<p><a href="/">Open the watch finder</a> · <a href="/browse/">Collections</a> · <a href="/brands/">All brands</a></p></main>', noindex=True))
    # sitemaps
    sm = dist / "sitemaps"; sm.mkdir(exist_ok=True)
    urlset = lambda urls: '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{esc(SITE + u)}</loc></url>\n" for u in urls) + "</urlset>\n"
    (sm / "pages.xml").write_text(urlset(["/", "/browse/", "/brands/", "/stats/", "/feedback/"] + guides.PATHS + site_pages.PATHS + [l["path"] for l in published] + sorted(indexable_brands)))
    wurls = sorted(w["p"] for w in pages if score(w) >= INDEX_SCORE)
    names = []
    for i in range(0, len(wurls), 40000):
        names.append(f"watches-{i // 40000 + 1}.xml"); (sm / names[-1]).write_text(urlset(wurls[i:i + 40000]))
    (dist / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"<sitemap><loc>{SITE}/sitemaps/{n}</loc></sitemap>\n" for n in ["pages.xml"] + names)
                                      + f"<sitemap><loc>{SITE}/blog/sitemap.xml</loc></sitemap>\n</sitemapindex>\n")
    (dist / "robots.txt").write_text(robots_txt())
    (dist / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)           # IndexNow: proves we own the site (OpenSEO submits changed URLs)
    (dist / "ads.txt").write_text(ADS_TXT)                            # AdSense: authorises Google to sell ads on the site (publisher id from the AdSense account)
    blog_templates(dist)
    (dist / "_headers").write_text("/admin*\n  X-Robots-Tag: noindex\n/_wdata/*\n  X-Robots-Tag: noindex\n/_tpl/*\n  X-Robots-Tag: noindex\n/api/*\n  X-Robots-Tag: noindex\n/watch*\n  X-Robots-Tag: noindex\n/compare*\n  X-Robots-Tag: noindex\n"
                                   "/site.css\n  Cache-Control: public, max-age=86400\n/theme.css\n  Cache-Control: public, max-age=300\n/fields.js\n  Cache-Control: public, max-age=300\n/watch-page.js\n  Cache-Control: public, max-age=300\n/analytics.js\n  Cache-Control: public, max-age=300\n")
    if os.environ.get("SITE_PUBLIC") == "1" and not SITE_LOCKED:
        # once the preview login is gone, only admin + API (and on-request watch pages) need the Functions middleware; static pages are served
        # directly (faster, and they no longer count against the free plan's daily Functions requests)
        (dist / "_routes.json").write_text(json.dumps({"version": 1, "include": ["/admin", "/admin.html", "/admin/*", "/api/*", "/brands/*", "/blog", "/blog/*"], "exclude": []}))
    files = sum(1 for p in dist.rglob("*") if p.is_file())
    report = dict(price_outliers=price_flags, watch_pages=len(pages), static_watch_pages=len(static_pages), on_request_watch_pages=len(dyn), data_shards=shards,
                  candidates=info["candidates"], duplicates_merged=info["dupes"], brand_pages=len(brand_pages),
                  indexable_brand_pages=len(indexable_brands), indexable_watch_pages=len(wurls), landings_published=len(published), landings_skipped=len(LANDINGS) - len(published), files=files)
    print("SEO build:", json.dumps(report))
    if files > FILE_LIMIT:
        raise SystemExit(f"dist/ has {files} files; Cloudflare Pages allows {FILE_LIMIT}")
    return report
