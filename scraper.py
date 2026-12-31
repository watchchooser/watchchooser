#!/usr/bin/env python3
"""Watch catalog scraper.

Pipeline: Microbrand Atlas brand list -> each brand's website -> Shopify
/products.json (most microbrands use Shopify) -> parse specs from the product
description -> download the main image -> watches.json (+ images/).

Usage:
  python scraper.py --brands wasson blessington ponctuel --out watches.json
  python scraper.py --all --limit 25
Non-Shopify sites are logged to skipped.txt for a per-brand adapter later.
"""
import argparse, hashlib, json, re, sys, time, pathlib, html, itertools, threading
import requests
from specs_ext import parse_extra, enrich_record, LIST_FIELDS, NAME_CALIBRE
import nonwatch, lang, traits
from bs4 import BeautifulSoup
from urllib.parse import urlparse

ATLAS = "https://microbrandatlas.com"
UA = {"User-Agent": "WatchPickerBot/0.1 (personal research; polite, 1 req/sec)"}
DELAY = 1.0        # seconds between requests to one store's own pages
IMG_DELAY = 0.15   # photos usually sit on a CDN, so they need far less spacing
IMG_WORKERS = 4    # photos fetched at once per watch
T0 = time.time()
MAX_PER_BRAND = 1500   # one store can't eat a whole shard (resellers list thousands of items)
DEADLINE = None        # epoch seconds; set by --max-minutes so a shard stops cleanly and saves
LIGHT = False          # --light: weekly pass that only refreshes price/stock of known watches and reads new ones
def out_of_time():
    return DEADLINE is not None and time.time() > DEADLINE
_LOG = threading.Lock()
def log(msg):
    """Progress line with elapsed time; safe to call from several worker threads."""
    with _LOG:
        e = int(time.time() - T0)
        print(f"[{e//60:02d}:{e%60:02d}] {msg}", flush=True)
NUM = r"(\d{1,2}(?:[.,]\d{1,2})?)\s*mm"

SESSION = requests.Session()
SESSION.headers.update({**UA, "Accept-Language": "en-US,en;q=0.9"})
SESSION.cookies.update({"localization": "US", "cart_currency": "USD"})  # Shopify market hints

US_REWRITES = [  # regional site paths -> US
    (r"^(https?://(?:www\.)?seikowatches\.com)/[a-z]{2,6}-en(?=/|$)", r"\1/us-en"),
    (r"^(https?://(?:www\.)?omegawatches\.com)/(?:en-[a-z]{2}|[a-z]{2}-[a-z]{2})(?=/|$)", r"\1/en-us"),
    (r"^(https?://(?:www\.)?breitling\.com)/[a-z]{2}-en(?=/|$)", r"\1/us-en"),
    (r"^(https?://(?:www\.)?meistersinger\.com)/de(?=/|$)", r"\1/en"),      # the English storefront; lang.py also looks for the English twin of any page
]
def us_url(u):
    for pat, rep in US_REWRITES: u = re.sub(pat, rep, u)
    return u

def parse_only(spec):
    """'Seiko, Grand Seiko' -> {'seiko', 'grand seiko'}; empty -> None (every brand)."""
    names = {x.strip().lower() for x in (spec or "").split(",") if x.strip()}
    return names or None

def only_missing(only, labels):
    """Names asked for with --only that no job carries (a typo must stop the run, not scrape nothing quietly)."""
    have = {(l or "").lower() for l in labels}
    return sorted(n for n in (only or ()) if n not in have)

def letters_matcher(spec):
    """Turn 'A', 'a-h' or 'A-C,M,X-Z' into a test on a brand's first character.

    Use # (or 0-9) for brands whose name starts with a digit, e.g. '1977'.
    """
    if not spec: return lambda s: True
    ok = set()
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part: continue
        m = re.fullmatch(r"([0-9A-Za-z#])\s*-\s*([0-9A-Za-z#])", part)
        if m:
            lo, hi = m.group(1).upper(), m.group(2).upper()
            if "#" in (lo, hi): ok.add("#"); continue
            if ord(lo) > ord(hi): lo, hi = hi, lo
            ok.update(chr(c) for c in range(ord(lo), ord(hi) + 1))
        elif re.fullmatch(r"[0-9A-Za-z#]", part):
            ok.add(part.upper())
        else:
            raise SystemExit(f"--letters: cannot read {part!r}. Use A, A-H, or A-C,M,X-Z "
                             "(# or 0-9 for brands whose name starts with a digit)")
    def match(s):
        c = (s or "").strip()[:1].upper()
        if not c: return False
        return c in ok if c.isalpha() else ("#" in ok or c in ok)
    return match

def store_currency(base):
    """The currency the store's product list is priced in for us. /cart.js follows the same market cookie as
    products.json (a Mexican store serving US visitors answers USD); /meta.json is only the store's home currency."""
    try:
        cur = get(f"{base}/cart.js").json().get("currency")
        if cur: return cur
    except Exception: pass
    try: return get(f"{base}/meta.json").json().get("currency")
    except (requests.RequestException, ValueError): return None

_HOSTS, _STORES, _HOST_LOCK = {}, set(), threading.Lock()

def _space_out(host, delay):
    """Hold off until this host has been left alone for `delay` seconds."""
    while True:
        with _HOST_LOCK:
            now = time.monotonic()
            last = _HOSTS.get(host)
            if last is None or now - last >= delay:   # never seen, or long enough ago
                _HOSTS[host] = now
                return
            wait = delay - (now - last)
        time.sleep(wait)

def get(url, delay=None, **kw):
    """One request. Each host is left alone for `delay` seconds between requests.

    Photos pass a shorter delay because they normally sit on a CDN. If they turn out
    to be served from the store's own machine, the store's full delay applies instead.
    """
    host = urlparse(url).netloc.lower()
    if delay is None:
        delay = DELAY
        with _HOST_LOCK: _STORES.add(host)       # a page request: this host runs the shop
    else:
        with _HOST_LOCK:
            if host in _STORES: delay = max(delay, DELAY)
    _space_out(host, delay)
    r = SESSION.get(url, timeout=20, **kw)
    r.raise_for_status()
    return r

def text_of(body_html):
    t = BeautifulSoup(body_html or "", "html.parser").get_text("\n")
    return html.unescape(re.sub(r"[ \t]+", " ", t))

BLURB_SKIP = re.compile(r"shipping|delivery|warranty|returns?\b|refund|pre-?order|sold out|discount|subscribe|newsletter|click |cookie|"
                        r"in stock|add to cart|\bsku\b|[$\u20ac\u00a3]\s?\d|whatsapp|\bemail\b|http", re.I)
BLURB_SPEC = re.compile(r"\d\s?(?:mm|atm|bar|g\b|hz|bph)", re.I)   # a line of measurements
def blurb(text, title="", sentences=4, limit=650):
    """The maker's own description in brief: its first 3-4 prose sentences, leaving out sentences with dimensions or other
    specs, prices, shipping or warranty text. None when the page has none. Nothing is written for the maker."""
    out = []
    for para in (text or "").split("\n"):
        para = re.sub(r"\s+", " ", para).strip()
        if len(para) < 40 or BLURB_SKIP.search(para) or re.match(r"[A-Za-z][\w ./-]{0,30}:\s*\d", para): continue
        if title and para.lower().strip(". ") == title.lower().strip(". "): continue
        for x in re.split(r"(?<=[.!?])\s+", para):
            if len(x.split()) < 6 or BLURB_SKIP.search(x) or BLURB_SPEC.search(x) or re.search(r"\b\d+(?:[.,]\d+)?\s?(?:millimet|mm|m)\b", x, re.I): continue
            if out and len(" ".join(out)) + len(x) > limit: break
            out.append(x)
            if len(out) == sentences: break
        if len(out) == sentences or (out and len(" ".join(out)) > limit): break
    txt = " ".join(out)
    return txt if len(txt.split()) >= 12 else None

def _num(pattern, text):
    m = re.search(pattern, text, re.I)
    return float(m.group(1).replace(",", ".")) if m else None

def _mm(t, labels, lo, hi, unitless=False, before=False, not_before=None, labels_only=False):
    """First value near one of `labels` that lies in [lo, hi] mm.
    The range check is what keeps thickness (5-20) from ever being read as
    case diameter (28-55), even when a site lists them under one 'Case size' label."""
    num = r"(\d{1,3}(?:[.,]\d{1,2})?)"
    for m in ([] if labels_only else re.finditer(labels, t, re.I)):
        n = re.search(num + r"\s*(mm)?", t[m.end(): m.end() + 40], re.I)
        if n and re.search(r"[A-Za-z]{4,}", re.sub(r"\([^)]*\)", "", t[m.end(): m.end() + n.start()])):
            continue  # another label sits between this label and the number
        if n and not_before and re.match(not_before, t[m.end() + n.end(): m.end() + n.end() + 24], re.I):
            continue  # e.g. "Case Size - 48mm lug to lug" is the lug-to-lug, not the diameter
        if n and re.search(r"\d\s*mm\b", t[t.rfind("\n", 0, m.start()) + 1: m.start()], re.I) and re.search(r"[\n,.;\u00b7|]", t[m.end(): m.end() + n.start()]):
            continue  # "40mm Diameter\n20mm Lug width", "42mm diameter, 22mm lugs": the label is this line's own, the next number is the next item's
        if n and (n.group(2) or unitless):
            v = float(n.group(1).replace(",", "."))
            if lo <= v <= hi: return v
    if before:  # only if no label-first match  # e.g. "52mm lug to lug"
        for m in re.finditer(num + r"[ \t]*mm[ \t]*(?:" + labels + ")", t, re.I):  # same line only
            v = float(m.group(1).replace(",", "."))
            if lo <= v <= hi: return v
    return None

_N = r"(\d{2}(?:[.,]\d{1,2})?)"
def _dims(t):
    """Case dimensions given together: 'Diameter/thickness 42.00mm/11.70mm', 'Case size: 43 × 50.5 × 15.5 mm (W × H × T)',
    'Dimensioni della cassa 40 x 47 x 13 mm', 'Case size - 39*46.5MM', 'Size: 38,5 x 43 mm'."""
    f = lambda x: float(x.replace(",", "."))
    m = re.search(r"diameter\s*/\s*(?:thickness|height)\W{0,6}" + _N + r"\s*mm\s*/\s*(\d{1,2}(?:[.,]\d{1,2})?)\s*mm", t, re.I)
    if m and 20 <= f(m.group(1)) <= 55 and 4 <= f(m.group(2)) <= 20: return {"size": f(m.group(1)), "thick": f(m.group(2))}
    lab = r"(?:case\s*)?(?:size|dimensions?|dimensioni(?: della cassa)?|maße|abmessungen|measurements?)"
    x = r"\s*[x×*]\s*"
    m = re.search(lab + r"[^\d]{0,12}" + _N + x + _N + r"(?:" + x + r"(\d{1,2}(?:[.,]\d{1,2})?))?\s*mm", t, re.I)
    if not m: return {}
    a, b = f(m.group(1)), f(m.group(2)); c = f(m.group(3)) if m.group(3) else None
    out = {}
    if 20 <= a <= 55: out["size"] = a
    if 30 <= b <= 65 and b >= a: out["l2l"] = b
    if c is not None and 4 <= c <= 20: out["thick"] = c
    return out

_RECT_SIGN = re.compile(r"[\u00d8\u2300\u2205]\s*" + _N + r"\s*[x\u00d7*]\s*" + _N + r"(?!\s*[x\u00d7*]\s*\d)\s*mm", re.I)
_RECT_LAB = re.compile(r"(?:case\s*)?(?:size|dimensions?|dimensioni(?: della cassa)?|ma\u00dfe|abmessungen|measurements?)[^\d]{0,12}"
                       + _N + r"\s*[x\u00d7*]\s*" + _N + r"(?!\s*[x\u00d7*]\s*\d)\s*mm", re.I)
ROUND_SHAPES = (None, "", "Round")

def width_length(t, shape=None):
    """Case width and length of a non-round watch whose maker gives two dimensions ('\u2205 34.2 x 35mm', 'Case size: 31 x 36 mm').
    A diameter sign followed by two numbers is always a rectangle-ish case; a bare 'Case size: A x B' is read this way only
    when the watch is known not to be round, because on round watches it means diameter x lug-to-lug.
    Returns (width, length) with width <= length, or None."""
    f = lambda x: float(x.replace(",", "."))
    m = _RECT_SIGN.search(t)
    lab = shape not in ROUND_SHAPES and _RECT_LAB.search(t)
    m = m or lab or (_RECT_LAB.search(t) if shape in ROUND_SHAPES else None)
    if not m: return None
    a, b = sorted((f(m.group(1)), f(m.group(2))))
    if m is not lab and m.re is _RECT_LAB and a / b >= 0.75: return None     # round watch: 'A x B' is diameter x lug-to-lug (41 x 36 is Xeric's)
    return (a, b) if 15 <= a <= 60 and b <= 70 and b - a >= 0.2 else None

def free_size(text):
    """Last resort for a description with no spec labels: one case size stated in prose ('these trendy 40mm mecha-quartz',
    'an elegant 36 mm octagonal watch'). Used only when exactly one plausible value is mentioned, ignoring strap, lug,
    tourbillon and box sizes."""
    t = text_of(text) if "<" in (text or "") else (text or "")
    vals = set()
    for m in re.finditer(r"(\d{2}(?:[.,]\d)?)\s?mm\b", t, re.I):
        after, before = t[m.end(): m.end() + 30].lower(), t[max(0, m.start() - 30): m.start()].lower()
        if re.search(r"^\W{0,3}(?:wide\s+)?(?:strap|band|bracelet|lug|nato|rubber|leather|tourbillon|box|buckle|clasp)|^\s*(?:tall|long|high)", after): continue
        if re.search(r"(?:strap|band|bracelet|lugs?|tourbillon|box|buckle|width of|crown)\W{0,3}(?:\w+\W{1,3})?$", before): continue
        v = float(m.group(1).replace(",", "."))
        if 26 <= v <= 55: vals.add(v)
    return vals.pop() if len(vals) == 1 else None

_THICK_OPT = re.compile(r"([A-Za-z][A-Za-z0-9 .\-/+]{2,40}?)\s*[:\u2013-]\s*(\d{1,2}(?:[.,]\d{1,2})?)\s*mm", re.I)

def thick_by_movement(t):
    """Thickness given once per movement: 'THICKNESS Sellita SW210-4b: 12.47mm La Joux-Perret G101M: 12.57mm Vaucher VMF 3002: 12.77mm'
    -> [('Sellita SW210-4b', 12.47), ...]. Needs two or more; read up to the next label (lug-to-lug, lug width, ...)."""
    m = re.search(r"thickness\W{0,3}", t, re.I)
    if not m: return None
    seg = re.split(r"lug[- ]to[- ]lug|lug\s*width|case\s*size|diameter|water|movement\b|crystal", t[m.end(): m.end() + 400], 1, flags=re.I)[0]
    opts = [(re.sub(r"\s+", " ", n).strip(" -:"), float(v.replace(",", "."))) for n, v in _THICK_OPT.findall(seg) if 4 <= float(v.replace(",", ".")) <= 28]
    return opts if len(opts) >= 2 and len({n for n, _ in opts}) == len(opts) else None

def parse_specs(raw, title=""):
    title = title or ""
    """Pull the filterable specs out of free text. Unknown stays None."""
    raw = raw or ""                       # Shopify sends null, not "", for an empty field
    t = text_of(raw) if "<" in raw else raw
    t = lang.to_english(t)                # a page in another language: its spec labels read as English (lang.py)
    s = {}
    t_raw = t                             # before the diameter sign is turned into a word: width_length() needs the sign
    t = re.sub(r"[\u00d8\u2300]\s*(?=\d)", "Diameter ", t)          # "Ø42mm", "⌀ 42 mm"
    dims = _dims(t)
    # a number that belongs to the NEXT label ("40 mm diameter. 20 mm lug width. 47 mm lug-to-lug") is not this label's value
    NB = r"\s*(?:lug[- ]?to[- ]?lug|l2l|lug\s*width|strap\b|band\b|height|thick(?:ness)?)(?!\s*[:=\-\u2013]?\s*\d)"
    s["size"] = _mm(t, r"(?<!\()(?<!opening )(?<!dial )(?<!glass )(?<!crystal )(?<!tourbillon )(?<!balance )diameter|case\s*width|case\s*size", 28, 55, not_before=NB) \
        or dims.get("size") \
        or _mm(t, r"(?<!\()(?<!opening )(?<!dial )(?<!glass )(?<!crystal )(?<!tourbillon )(?<!balance )diameter", 20, 55, not_before=NB) \
        or _mm(t, r"case\s*[:\-\u2013\u2014]|case\s*measures", 20, 55) \
        or _mm(t, r"\bsize(?:\s*approx(?:imately|\.)?)?(?=\s*[:\-\u2013]|\s+approx|\s+\d)|(?<!strap )(?<!band )(?<!lug )(?<!bracelet )\bwidth\s*:", 28, 55, not_before=NB) \
        or _mm(title, r"(?!)", 28, 55, before=False) \
        or next((float(x) for x in re.findall(r"(\d{2}(?:\.\d)?)\s*mm", title) if 28 <= float(x) <= 55), None) \
        or _mm(t, r"case|diameter", 28, 55, before=True)
    s["l2l"] = _mm(t, r"lug[- ]?to[- ]?lug|\bl2l\b|lug\s*length|case\s*length|length over lugs|length between lugs|length 6 ?[-–] ?12\b", 35, 65, before=True) or dims.get("l2l")
    opts = thick_by_movement(t)
    if opts: s["thick"], s["thick_by_mov"] = min(v for _, v in opts), "; ".join(f"{n} {v:g} mm" for n, v in opts)
    else: s["thick"] = _mm(t, r"thickness|case\s*height|\bheight\b|\bthick\b", 5, 20, before=True) or dims.get("thick")
    s["lug"] = _mm(t, r"lug\s*width|distance between lugs|strap\s*(?:size|width)|lug\s*size", 12, 30, unitless=True, before=True) \
        or _mm(t, r"lugs\b(?![\s-]*to)", 12, 30, before=True, labels_only=True)
    if s["lug"] is None:  # "20mm Genuine leather/stainless steel band", "Band width: 20mm"
        for pat in (r"(\d{2}(?:\.\d)?)\s*mm[^\n]{0,40}?\b(?:band|strap|bracelet)\b",
                    r"\b(?:band|strap|bracelet)\b[^\n]{0,25}?(\d{2}(?:\.\d)?)\s*mm"):
            mm_ = next((float(x) for x in re.findall(pat, t, re.I) if 12 <= float(x) <= 30), None)
            if mm_: s["lug"] = mm_; break
    m = re.search(r"(?:case\s*)?material\W{0,3}([A-Za-z0-9 ,/\-]{3,40})", t, re.I)
    mat = m.group(1).strip() if m else None
    for k, v in (("titanium", "Titanium"), ("bronze", "Bronze"), ("ceramic", "Ceramic"),
                 ("316l", "Stainless steel"), ("stainless", "Stainless steel"),
                 ("brass", "Brass"), ("carbon", "Carbon")):
        if re.search(k, (mat or "") + " " + t[:3000], re.I) and (mat is None or k in mat.lower() or not mat):
            s["mat"] = v; break
    else:
        s["mat"] = None
    mv = re.search(r"(ETA\s*\d{4}\S*|Sellita\s*SW\s*\d+\S*|Miyota\s*\d{4}\S*|Seiko\s*(?:NH|VH|PC)\d+\S*|"
                   r"Soprod\s*\S+|Ronda\s*\d+\S*|Sunon\w*|Dandong\w*|Hangzhou\w*|Peacock\w*|[A-Z][a-z]+ Caliber [\w.\-]+)", t, re.I)
    s["mov_model"] = mv.group(1).strip(" ,;") if mv else None
    if not s["mov_model"]:
        cm = re.search(r"calib(?:er|re)(?:\s*(?:number|no\.?))?\W{0,3}([A-Z0-9][A-Za-z0-9.\-]{2,11})", t, re.I)
        if cm and re.search(r"\d", cm.group(1)): s["mov_model"] = cm.group(1)
    if not s["mov_model"]:                # "the dependable Swiss SW200-1 automatic movement": one distinctive calibre named in the prose
        hits = {m.group(0).upper().replace(" ", "") for m in re.finditer(NAME_CALIBRE, t, re.I)}
        if len(hits) == 1: s["mov_model"] = hits.pop()
    # "Automatic watches" / "Quartz watches" in the plural is a link to the shop's collection, not this watch's movement:
    # a German shop's menu gave 270 of its 274 listings (wallets and sunglasses too) an automatic movement (29 Dec)
    low = re.sub(r"\b(?:automatic|quartz)[- ]?(?:watches|uhren)\b|\bautomatikuhren\b", " ", t.lower())
    # "Automatic with manual winding" (Seiko 6R35, Miyota 9015...) is an automatic that can also be hand-wound, so test automatic first
    s["mov"] = ("Quartz" if "quartz" in low else "Automatic" if re.search(r"automatic|self[- ]?winding", low)
                else "Manual" if re.search(r"hand[- ]?wound|hand[- ]?winding|manual[- ]?wind", low) else None)
    s["wr"] = None
    m = re.search(r"(\d{1,3})\s*(?:atm(?:ospheres?)?|bar)\b", t, re.I)       # "10 ATM" = 100 m ("30 atmospheres" too)
    if m and int(m.group(1)) > 0: s["wr"] = int(m.group(1)) * 10
    else:
        m = re.search(r"(\d{2,4})\s*(?:m|meters|metres)\b\s*(?:water|wr|resist)|water[- ]?(?:resist\w*|proof)\W{0,4}(?:(?:up\s+|down\s+)?to|of|at|rated\s+(?:to|at))?\W{0,3}(\d{2,4})\s*(?:m\b|meters|metres)|(\d{2,4})[- ]?(?:m|meter|metre)s?\s+of\s+water", t, re.I)
        if m: s["wr"] = int(next(g for g in m.groups() if g))
        else:
            m = re.search(r"water[- ]?resist\w*\W{0,4}(\d{3,4})\s*(?:ft|feet)|(\d{3,4})\s*(?:ft|feet)\b", t, re.I)
            if m: s["wr"] = round(int(next(g for g in m.groups() if g)) * 0.3048 / 10) * 10
    comps = []
    if says_date(low): comps.append("Date")
    for name, pat in (("Day", r"\bday[/ -]date\b|\bday display"), ("GMT", r"\bgmt\b|dual[- ]time"),
                      ("Chronograph", r"chronograph"), ("Moonphase", r"moon ?phase"),
                      ("Power reserve", r"power reserve indicator"), ("Alarm", r"\balarm\b")):
        if re.search(pat, low): comps.append(name)
    s["comps"] = comps
    extra = parse_extra(t, title, s)
    if extra.get("mov") and s.get("mov") in (None, "Quartz", "Automatic"):
        s["mov"] = extra["mov"]                     # Solar / Meca-quartz / Spring Drive / Kinetic are finer than "Quartz"
    extra.pop("mov", None)
    s["comps"] = sorted(set(comps) | set(extra.pop("comps_extra", [])))
    if s.get("mov_model") and extra.get("mov_maker") == "In-house": extra.pop("mov_maker")   # calibre table knows better
    s.update(extra)
    wl = width_length(t_raw, s.get("shape"))
    if wl:
        s["case_width"], s["case_length"] = wl
        if s.get("size") is None: s["size"] = wl[0]       # filters and cards keep working: the width stands in for the diameter
    return s

_FEEDS = {}   # base -> full product list, so a store shared by several brands (or a reseller) is read once per run

def store_products(base):
    """Every product of a Shopify store, read once per run and shared by all brands and resellers using it."""
    if base not in _FEEDS: _FEEDS[base] = list(shopify_products(base))
    return _FEEDS[base]

def shopify_products(base, collection=None):
    """Yield all products from a Shopify store (paginated); with `collection` (a collection handle), only that collection's."""
    page = 1
    feed = f"{base}/collections/{collection}/products.json" if collection else f"{base}/products.json"
    while True:
        r = get(feed, params={"limit": 250, "page": page})
        items = r.json().get("products", [])
        if not items: return
        yield from items
        page += 1

# "date" that belongs to the shop, not the watch: delivery and purchase dates, warranty terms, sort menus, "to date", "no date".
# The bare word gave some 3,300 watches of 60 brands a date they don't have (30 Dec).
_NOT_DATE_BEFORE = re.compile(r"(?:\b(?:no|non|without(?: a)?|sans|ohne|up to|to|save the|due|expiry|expiration|end|start|birth|release|launch|delivery|shipping|"
                              r"shipment|dispatch|order|purchase|arrival|event|anniversary|production|manufacturing|serial|return|each|memorable|special|meaningful|"
                              r"important|from the|within \d+ days of the|estimated|original purchase)[\s-]+|sort by[^|.]{0,80}|price, (?:low to high|high to low)[^|.]{0,40})$")
_NOT_DATE_AFTER = re.compile(r"\s*(?:of (?:the )?(?:purchase|delivery|birth|issue|shipment|shipping|receipt|receiving|package|order|invoice|manufacture|production|release|sale|dispatch)"
                             r"|d['’]achat|,? ?\(?(?:new|old) to (?:new|old)|night\b|and signature|less\b)")

def says_date(low):
    """True when lower-case page text says the watch shows the date."""
    return any(not _NOT_DATE_BEFORE.search(low[max(0, m.start() - 110):m.start()]) and not _NOT_DATE_AFTER.match(low, m.end())
               for m in re.finditer(r"\bdate\b", low))

WATCH_WORDS = re.compile(r"watch|automatic|quartz|diver|chrono|field|gmt|dress|pilot", re.I)
SKIP_WORDS = re.compile(r"strap|bracelet|band|buckle|gift|tool|sticker|poster|e-?gift|sizing|warranty|insurance", re.I)

_NAME_NOISE = {"watches", "watch", "co", "company", "timepieces", "timepiece", "official", "store", "ltd", "llc", "inc", "the", "and"}
_KNOWN_BRANDS = None

def _bn(s):
    """A brand name reduced to its distinctive letters: 'The Bermuda Watch Company Store' -> 'bermuda'."""
    return "".join(w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in _NAME_NOISE)

def known_brand_names():
    """Normalised names of every brand in the registry plus the well-known big brands."""
    global _KNOWN_BRANDS
    if _KNOWN_BRANDS is None:
        names = set(_bn(b) for b in BIG_BRANDS)
        reg = pathlib.Path(__file__).with_name("brands.json")
        try: names |= {_bn(r.get("name")) for r in json.loads(reg.read_text())}
        except (OSError, ValueError): pass
        _KNOWN_BRANDS = {n for n in names if len(n) >= 4}
    return _KNOWN_BRANDS

def aggregator_vendors(products, own="", min_each=2, min_brands=2):
    """Shopify tags every product with a `vendor`. Many brand shops fill that field with collection or model names
    ('Reef Diver', '40 mm', 'Fleuss Automatic'), so a count of distinct vendors says nothing. A shop is a reseller when
    at least `min_brands` of its vendors are *other watch brands we know* and each has `min_each`+ watches there.
    Returns those vendors (empty list = a normal brand)."""
    from collections import Counter
    c = Counter((p.get("vendor") or "").strip() for p in products if is_watch_candidate(p))
    mine = _bn(own)
    others = []
    for v, n in c.most_common():
        vn = _bn(v)
        if n < min_each or len(vn) < 4: continue
        if mine and (vn == mine or vn in mine or mine in vn): continue      # the store's own name
        if vn in known_brand_names(): others.append(v.lower())
    return others if len(others) >= min_brands else []

BIG_BRANDS = ("seiko citizen orient casio timex bulova hamilton tissot invicta stuhrling victorinox fossil luminox swatch rolex omega "
              "tudor zodiac armitron g-shock gshock traser marathon glycine certina longines oris sinn junghans nomos stowa "
              "squale lorus pulsar vostok seagull sea-gull baltic laco archimede balticus ball maurice lacroix bertucci "
              "graf zeppelin hirsch strapcode damasko").split()

def other_brands_in(names, label, min_names=2):
    """Well-known brands that appear in product titles, other than the store's own name (for sites with no vendor field)."""
    own = re.sub(r"\W+", " ", label.lower())
    hits = {}
    for n in names:
        low = " " + re.sub(r"[^\w-]+", " ", (n or "").lower()) + " "
        for b in BIG_BRANDS:
            if f" {b} " in low and b not in own: hits[b] = hits.get(b, 0) + 1
    return [b for b, c in hits.items() if c >= min_names]

# a shop's own category tags that say outright the product is something else
_GOODS_TAGS = {"geldb\u00f6rsen", "geldb\u00f6rse", "sonnenbrillen", "sonnenbrille", "brillen", "sunglasses", "wallets", "apparel"}

def _goods_by_tag(p):
    tags = p.get("tags") or []
    tags = tags if isinstance(tags, list) else str(tags).split(",")
    cats = {str(x).strip().lower() for x in tags} | {(p.get("product_type") or "").strip().lower()}
    return bool(cats & _GOODS_TAGS) and not re.search(r"watch|uhr", p.get("title") or "", re.I)

def is_watch(p):
    name = p.get("title") or ""
    tags = p.get("tags") or ""
    if _goods_by_tag(p): return False
    tags = " ".join(tags) if isinstance(tags, list) else str(tags)
    if SKIP_WORDS.search(name) and not re.search(r"watch", name, re.I): return False
    return bool(WATCH_WORDS.search(name + " " + tags + " " + (p.get("product_type") or "")) or parse_specs(p.get("body_html"))["size"])

_SKIP_B = re.compile(r"\b(?:straps?|bracelets?|bands?|buckles?|gift|tools?|stickers?|posters?|e-?gift|sizing|warranty|insurance)\b", re.I)
_TYPE_NOT_WATCH = re.compile(r"strap|band|bracelet|gift|accessor|part|service|merch|apparel|clothing|jewel|sticker|poster", re.I)

def is_watch_candidate(p):
    """A product that may be a watch even though neither its name nor its tags say so (many brands name watches by model:
    'Caribe - Sunrise Orange', 'Digitrend OSII'). Accessories, parts and merchandise are ruled out by name and type;
    the caller must still see watch evidence (case size, thickness, movement, water resistance) before keeping it."""
    name = (p.get("title") or "").strip()
    if not name or _goods_by_tag(p): return False
    if _SKIP_B.search(name) and not re.search(r"watch", name, re.I): return False
    ptype = p.get("product_type") or ""
    if _TYPE_NOT_WATCH.search(ptype) and not WATCH_WORDS.search(ptype): return False
    return nonwatch.reason({"name": name, "price": None, "brand": ""}) is None

def has_watch_evidence(rec):
    return any(rec.get(k) for k in ("size", "thick", "l2l", "mov", "wr"))

SPEC_HEAD = re.compile(r"^(?:the\s+)?(?:details|specifications?|specs|technical\s+(?:details|specs|specifications|data)|tech\s*specs|"
                       r"watch\s+details|product\s+details|features)\s*:?$", re.I)
SPEC_STOP = re.compile(r"often purchased with|you may also like|crew members also love|also love|customers also|related products|"
                       r"customer reviews|product reviews|frequently asked|recently viewed|complete the look|most viewed|download user", re.I)
MAX_GALLERY = 6    # photos per watch beyond the variant shots; --gallery changes it

def page_lines(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "template"]): tag.decompose()
    lines = (re.sub(r"\s+", " ", l).strip() for l in soup.get_text("\n").split("\n"))
    return [l for l in lines if l]

_UNESC = [("\\u003c", "<"), ("\\u003e", ">"), ("\\u0026", "&"), ('\\"', '"'), ("\\/", "/"), ("\\r", " "), ("\\n", " "), ("\\t", " ")]
_PAIR_LABEL = re.compile(r"diam|size|width|thick|height|lug|length|water|resist|case|material|movement|calib|crystal|glass|power|weight|strap|band|"
                         r"durchm|höhe|gehäuse|diamètre|épaisseur|diametro|spessore|diámetro|grosor|dimension|maße|abmessung", re.I)
def _clean(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip(" :")

_WIX_LABEL = re.compile(r"(?:case\s*size|case\s*diameter|diameter|thickness|height|lug[- ]to[- ]lug|lug\s*width|strap\s*width|band\s*width|case\s*width)\s*:?", re.I)

def spec_pairs(page):
    """Label/value pairs the page states outright, as 'Label: value' lines: table rows (also ones held inside JSON
    for variant pickers), label/value elements (Shopify metafields), and Wix rich-text blocks. A bare number under a
    millimetre label gets its unit: 'Case Size (mm) | 50.0' -> 'Case Size: 50.0 mm', 'Diameter | 35' -> 'Diameter: 35 mm'."""
    h = page or ""
    for a, b in _UNESC: h = h.replace(a, b)
    h = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), h)
    h = re.sub(r"(?is)<(script|style)\b[^>]*>(?=\s*[^{\[\s])", "", h)   # keep JSON payloads, drop code
    pairs = []
    for m in re.finditer(r"(?is)<tr\b[^>]*>\s*<t[hd]\b[^>]*>(.{1,200}?)</t[hd]>\s*<td\b[^>]*>(.{1,300}?)</td>", h):
        pairs.append((_clean(m.group(1)), _clean(m.group(2))))
    for m in re.finditer(r'(?is)class="[^"]*(?:label|name|title|key)[^"]*"[^>]*>([^<]{2,50})</\w+>\s*<\w+[^>]*class="[^"]*value[^"]*"[^>]*>(.{1,200}?)</', h):
        pairs.append((_clean(m.group(1)), _clean(m.group(2))))
    for m in re.finditer(r"(?is)<dt\b[^>]*>(.{1,120}?)</dt>\s*<dd\b[^>]*>(.{1,300}?)</dd>", h):
        pairs.append((_clean(m.group(1)), _clean(m.group(2))))
    wix = [html.unescape(x) for x in re.findall(r'"textData":\{"text":"([^"]{1,300})"', h)]   # Wix: label and value are separate text nodes
    out, seen = [], set()
    for lab, val in pairs:
        if not lab or not val or len(lab) > 60 or not _PAIR_LABEL.search(lab): continue
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{1,2})?", val) and re.search(r"\(mm\)|\bmm\b|diam|thick|height|width|size|lug|durchm|höhe|diamètre|épaisseur", lab, re.I):
            val += " mm"
        lab = re.sub(r"\s*\((?:mm|in mm)\)", "", lab, flags=re.I)
        line = f"{lab}: {val}"
        if line.lower() not in seen: seen.add(line.lower()); out.append(line)
    if wix:
        got, prev = {}, ""
        for w in wix:
            mm = re.fullmatch(r"\s*(\d{2}(?:[.,]\d{1,2})?)\s*mm\s*", w)
            if not mm: out.append(w) if len(w) < 200 else None; prev = w; continue
            v = float(mm.group(1).replace(",", "."))
            if _WIX_LABEL.fullmatch(prev.strip()):          # "LUG WIDTH" / "20mm": the label is the node before (5280 Antero: lug width 20 was read as the thickness)
                out.append(f"{prev.strip()}: {w.strip()}")
                if re.search(r"diam|case\s*size", prev, re.I): got["size"] = 1
                if re.search(r"thick", prev, re.I): got["thick"] = 1
            elif "size" not in got and 20 <= v <= 55: got["size"] = 1; out.append(f"Diameter: {w.strip()}")
            elif "size" in got and "thick" not in got and 5 <= v <= 20: got["thick"] = 1; out.append(f"Thickness: {w.strip()}")
            else: out.append(w)
    return "\n".join(out)

def _without_navigation(page):
    """The page without its menus and footer, whose collection links ("Automatik", "Chronograph") read as specs."""
    soup = BeautifulSoup(page or "", "html.parser")
    for tag in soup(["nav", "footer"]): tag.decompose()
    for tag in soup(["header"]):
        if not tag.decomposed and len(tag.find_all("a")) >= 5: tag.decompose()
    # a block that is nearly all links is a menu or a "popular searches" list wherever it sits
    for tag in soup(["ul", "ol", "div", "section", "p"]):
        if tag.decomposed: continue
        links = tag.find_all("a")
        if len(links) < 4: continue
        text = len(tag.get_text(" ", strip=True))
        if text and sum(len(a.get_text(" ", strip=True)) for a in links) >= 0.7 * text: tag.decompose()
    return str(soup)

def spec_text(html):
    """The specs block of a rendered product page ("THE DETAILS", "Specifications", ...).
    Shopify's products.json only carries the marketing description; many themes render the
    real specs in a separate section, so they have to come from the page itself."""
    pairs = spec_pairs(html)
    body = _spec_block(_without_navigation(html))
    return (pairs + "\n" + body) if pairs else body

def _spec_block(html):
    lines = page_lines(html)
    def block(i, n=80):
        out = []
        for l in lines[i + 1: i + 1 + n]:
            if len(l) < 70 and SPEC_STOP.search(l) and len(out) >= 3: break
            out.append(l)
        return out
    score = lambda b: sum(bool(re.search(r"\d\s*mm|lug|diameter|movement", l, re.I)) for l in b)
    blocks = [block(i) for i, l in enumerate(lines) if SPEC_HEAD.match(l)]
    best = max(blocks, key=score, default=None)
    if best and score(best):
        return "\n".join(best)
    out = []                                    # no spec heading: everything before related items / reviews
    for l in _without_menus(lines):
        if len(l) < 70 and SPEC_STOP.search(l) and len(out) > 20: break
        out.append(l)
    return "\n".join(out)

MENU_WORD = re.compile(r"\b(?:watch(?:es)?|collections?|shop|new|all|sale|brands?|about|contact|home|stor(?:y|ies)|blog|men|women|mens|womens|"
                       r"straps?|accessories|gift|cart|log ?in|account|search|menu|news|journal|support|faq|shipping|returns)\b", re.I)

def _without_menus(lines, run=4, short=36):
    """Drop navigation menus: runs of `run`+ short label lines (no digits, no 'label: value') such as
    'Chronograph Watch / GMT Watch / Dive Watch / Collections'. Read as specs, a shop's menu gave every
    watch in the shop the complications its menu links name."""
    def label(l): return len(l) <= short and not re.search(r"\d|[:=]", l) and len(l.split()) <= 5
    def menu(b): return sum(bool(MENU_WORD.search(l)) for l in b) * 2 >= len(b)    # spec lists ("Sapphire crystal") stay
    out, i = [], 0
    while i < len(lines):
        j = i
        while j < len(lines) and label(lines[j]): j += 1
        if j - i >= run and menu(lines[i:j]): i = j            # a menu: skip the whole run
        elif j > i: out.extend(lines[i:j]); i = j
        else: out.append(lines[i]); i += 1
    return out

def merge_specs(primary, fallback):
    out = {}
    for k in set(primary) | set(fallback):
        a, b = primary.get(k), fallback.get(k)
        out[k] = sorted(set(a or []) | set(b or [])) if k in LIST_FIELDS else (a if a not in (None, "", []) else b)
    return out

def sized(url, width=900):
    """Ask Shopify's CDN for a web-sized copy instead of the 2000px original."""
    if not url or not isinstance(url, str) or "cdn.shopify.com" not in url and "/cdn/shop/" not in url: return url
    return re.sub(r"([?&])width=\d+&?", r"\1", url).rstrip("?&") + ("&" if "?" in url else "?") + f"width={width}"

def shopify_variants(p):
    """One entry per variant (e.g. each color) with its price, stock and its own picture."""
    imgs = {i.get("id"): i for i in p.get("images", []) if i.get("id") is not None}
    by_variant = {}
    for i in p.get("images", []):
        for vid in i.get("variant_ids") or []: by_variant.setdefault(vid, i.get("src"))
    out = []
    for v in p.get("variants", []):
        opts = [v.get(f"option{k}") for k in (1, 2, 3) if v.get(f"option{k}")]
        src = ((imgs.get(v.get("image_id")) or {}).get("src") or (v.get("featured_image") or {}).get("src")
               or by_variant.get(v.get("id")))
        price = float(v["price"]) if v.get("price") else None
        out.append({"name": v.get("title") or " / ".join(opts), "options": opts, "sku": v.get("sku") or None,
                    "price": price, "available": v.get("available"), "image_url": sized(src)})
    if len(out) == 1 and out[0]["name"] in ("Default Title", ""): return []
    return out

LANG_VERSION = 2     # bump when parsing improves: records with no size and no thickness are re-read once (2: table rows, dimension strings, Wix, tags, prose)
PARSER_VERSION = 3   # bump when parse_specs/spec_text change, so the next scrape re-reads every product page

def load_previous(path="watches.json"):
    """{url: record} from the last published scrape (watches.json may be a {"parts": [...]} manifest)."""
    try:
        raw = json.loads(pathlib.Path(path).read_text())
        if isinstance(raw, dict) and "parts" in raw:
            raw = [w for part in raw["parts"] for w in json.loads((pathlib.Path(path).parent / part).read_text())]
        return {w["url"]: w for w in raw if isinstance(w, dict) and w.get("url")}
    except (OSError, ValueError):
        return {}

def unchanged(old, p):
    """The store says this product hasn't changed since the record was made (same Shopify updated_at,
    same parser), so its page and photos needn't be fetched again."""
    if old and old.get("lang_v") != LANG_VERSION and old.get("size") is None and old.get("thick") is None:
        return False                                  # nothing was read from this page: it may be in a language lang.py now handles
    return bool(old and p.get("updated_at") and old.get("updated_at") == p.get("updated_at")
                and old.get("parser") == PARSER_VERSION)

def refresh(old, p, outdir, currency=None):
    """Reuse a record, taking price and stock fresh from the product list (they can change without much else)."""
    rec = dict(old)
    if currency: rec["currency"], rec["us_verified"] = currency, currency == "USD"
    prices = [float(v["price"]) for v in p.get("variants", []) if v.get("price")]
    if prices: rec["price"] = min(prices)
    rec["available"] = any(v.get("available") for v in p.get("variants", []))
    if rec.get("variants") and len(rec["variants"]) == len(p.get("variants", [])):
        rec["variants"] = [dict(v, price=float(s["price"]) if s.get("price") else v.get("price"), available=s.get("available"))
                           for v, s in zip(rec["variants"], p["variants"])]
    img = rec.get("image")
    if img and not (pathlib.Path(outdir).parent / img).exists() and not (pathlib.Path(outdir) / pathlib.Path(img).name).exists():
        return None                                  # its thumbnail is gone: scrape it properly
    return rec

_AMT = r"(\d{1,3}(?:[,.\s]\d{3})+|\d+)(?:\.\d{1,2})?"
def price_from_text(text):
    """(amount, currency) quoted in a page's text when the shop feed says 0 ('EUR 9,950 / USD $11,700'). USD wins."""
    for pat, cur in ((r"USD\s*\$?\s*" + _AMT, "USD"), (r"US\$\s*" + _AMT, "USD"), (r"€\s*" + _AMT, "EUR"), (r"£\s*" + _AMT, "GBP")):
        m = re.search(pat, text or "")
        if m:
            v = float(re.sub(r"[,.\s]", "", m.group(1)))
            if v >= 20: return v, cur
    return None

def english_of(url, html):
    """The English version of a product page that is in another language, as html, or None (see lang.english_page)."""
    try: found = lang.english_page(url, html, lambda u: get(u).text)
    except Exception: found = None
    return found[0] if found else None

def reserve_price(text, deposit):
    """The watch's full price on a page that reads "$600 $18 to reserve" (the feed only knows the $18)."""
    for m in re.finditer(r"\$\s?([\d,]+(?:\.\d\d)?)\W{1,6}\$\s?([\d,]+(?:\.\d\d)?) to reserve", text, re.I):
        full, dep = (float(x.replace(",", "")) for x in m.groups())
        if dep == deposit and full > dep * 3: return full
    return None

def to_record(brand, base, p, currency=None, page_html=None, country=None, page_html_en=None):
    title = p.get("title") or ""
    tags = p.get("tags") or []
    tags = tags.split(",") if isinstance(tags, str) else tags
    tag_text = "\n".join(t.strip() for t in tags if ":" in t)        # spec tags: "Width: 37mm", "Movement: quartz"
    body = parse_specs((p.get("body_html") or "") + ("\n" + tag_text if tag_text else ""), title)
    specs, source = body, "description"
    if page_html:
        specs, source = merge_specs(parse_specs(spec_text(page_html), title), body), "page"
        if page_html_en:                                # the same page in English: its values win, the native page fills gaps
            specs = merge_specs(parse_specs(spec_text(page_html_en), title), specs)
    # a description that says the watch comes with a battery, and never "automat...", outweighs "Automatic" found
    # elsewhere on the page (recommended products, filter labels)
    own = title + " " + text_of(p.get("body_html") or "")
    if specs.get("mov") == "Automatic" and re.search(r"\bbatter(?:y|ie)\b", own, re.I) and not re.search(r"automat|self[- ]?winding", own, re.I):
        specs["mov"] = None
    if specs.get("size") is None:                       # nothing labelled: one size stated in the description or the page summary
        meta = re.search(r'<meta[^>]+(?:name|property)="(?:og:)?description"[^>]+content="([^"]{10,600})"', page_html or "", re.I)
        specs["size"] = free_size(title) or free_size((p.get("body_html") or "") + "\n" + (html.unescape(meta.group(1)) if meta else ""))
    variants = shopify_variants(p)
    prices = [float(v["price"]) for v in p.get("variants", []) if v.get("price")]
    price = min(prices) if prices else None
    if not price:                                       # feed says 0: the page may still print the real price
        quoted = price_from_text(text_of(page_html) if page_html else text_of(p.get("body_html")))
        if quoted: price, currency = quoted
    if page_html and price and re.search(r"to reserve", page_html, re.I):      # the store sells a reservation deposit
        full = reserve_price(" ".join(page_lines(page_html)), price)
        if full:
            for v in variants: v["price"] = full
            price = full
    if page_html and specs.get("size") is None:                                 # "40.0 × 46.0mm lug-to-lug"
        m = re.search(r"\b([234]\d(?:\.\d)?)\s*(?:mm)?\s*[x×]\s*[345]\d(?:\.\d)?\s*mm\s+lug[- ]to[- ]lug", " ".join(page_lines(page_html)), re.I)
        if m: specs["size"] = float(m[1])
    gallery = [{"url": sized(i.get("src")), "alt": i.get("alt")} for i in p.get("images", []) if i.get("src")][:MAX_GALLERY]
    primary = next((v["image_url"] for v in variants if v["image_url"]), None) or (gallery[0]["url"] if gallery else None)
    rec = {"brand": brand, "name": title.strip(), "url": f"{base}/products/{p['handle']}",
            "price": price, "available": any(v.get("available") for v in p.get("variants", [])),
            "currency": currency, "us_verified": currency == "USD",
            "image_url": primary, "images": gallery, "variants": variants,
            "option_names": [o.get("name") for o in p.get("options", []) if o.get("name")],
            "spec_source": source, "country": country, "updated_at": p.get("updated_at"), "parser": PARSER_VERSION, "lang_v": LANG_VERSION,
            "product_type": (p.get("product_type") or "").strip() or None, **specs}
    if len(variants) <= 1 and traits.says_notify_me(page_html):      # "Notify me" on the page: out of stock
        rec["available"] = False
        for v in rec["variants"]: v["available"] = False
    g = traits.gender_in(title, rec["product_type"], " | ".join(t.strip() for t in tags))
    if g: rec["gender"] = g
    b = blurb(text_of(p.get("body_html")), title)
    if b: rec["blurb"] = b                              # the maker's description in brief; the watch page shows it only when there is one
    return enrich_record(rec)

SITE_ORIGIN = "https://watchchooser.com/"   # what a visitor's browser sends as Referer when it loads a photo
THUMB_PX = 400                               # thumbnails fit inside a 400x400 box
_HOTLINK, _HOTLINK_LOCK = {}, threading.Lock()
# these answer a hotlinked photo with a normal-looking "no hotlinking" picture, so the check below can't tell
HOTLINK_BLOCKED = {"alexander-shorokhoff.com"}

def hotlinkable(url):
    """Can a visitor's browser on our site show this photo straight from the brand's server?
    Tested once per host, sending our Referer. Blocked hosts (hotlink protection, http-only,
    same-origin policy) get a thumbnail saved in the repo instead."""
    u = urlparse(url)
    if u.scheme != "https": return False                      # an https page won't show http photos
    if u.netloc.lower().removeprefix("www.") in HOTLINK_BLOCKED: return False
    host = u.netloc.lower()
    with _HOTLINK_LOCK:
        if host in _HOTLINK: return _HOTLINK[host]
    ok = False
    try:
        _space_out(host, IMG_DELAY)
        r = SESSION.get(url, timeout=20, headers={"Referer": SITE_ORIGIN}, stream=True)
        ctype = r.headers.get("content-type", "").lower()
        policy = r.headers.get("cross-origin-resource-policy", "").lower()
        ok = r.status_code == 200 and ctype.startswith("image/") and policy not in ("same-origin", "same-site")
        r.close()
    except requests.RequestException:
        ok = False
    with _HOTLINK_LOCK: _HOTLINK[host] = ok
    return ok

def save_thumb(url, outdir):
    """Download a photo, shrink it to a small WebP and save it under images/."""
    from io import BytesIO
    from PIL import Image
    fn = hashlib.sha1(url.encode()).hexdigest()[:12] + ".webp"
    path = pathlib.Path(outdir) / fn
    if not path.exists():
        u = urlparse(url)
        own = {"headers": {"Referer": f"{u.scheme}://{u.netloc}/"}} if u.netloc.lower().removeprefix("www.") in HOTLINK_BLOCKED else {}
        im = Image.open(BytesIO(get(url, delay=IMG_DELAY, **own).content)); im.load()
        im.thumbnail((THUMB_PX, THUMB_PX))
        im.convert("RGBA" if "A" in im.getbands() else "RGB").save(path, "WEBP", quality=70, method=6)
    return f"images/{fn}"

def download_images(rec, outdir):
    """Photos that can't be linked to from our site are saved as small thumbnails.
    Only the main photo and each variant's photo are shown on the site, so the gallery is left as links."""
    from concurrent.futures import ThreadPoolExecutor
    urls = [rec.get("image_url")] + [v.get("image_url") for v in rec.get("variants", [])]
    urls = list(dict.fromkeys(u for u in urls if u))      # unique, order kept
    def grab(u):
        if hotlinkable(u): return None                    # the site loads it from the brand directly
        try: return save_thumb(u, outdir)
        except Exception: return None                     # bad download or unreadable image: fall back to the link
    if len(urls) > 1:
        with ThreadPoolExecutor(min(IMG_WORKERS, len(urls))) as ex:
            cache = dict(zip(urls, ex.map(grab, urls)))
    else:
        cache = {u: grab(u) for u in urls}
    rec["image"] = cache.get(rec.get("image_url"))
    for v in rec.get("variants", []): v["image"] = cache.get(v.get("image_url"))
    for im in rec.get("images", []): im["local"] = None
    return rec

# ---- Microbrand Atlas ----
def atlas_brand_slugs():
    soup = BeautifulSoup(get(f"{ATLAS}/brands").text, "html.parser")
    return sorted({a["href"].split("/brand/")[1].strip("/") for a in soup.select('a[href*="/brand/"]')})

def atlas_website(slug):
    """Return (brand name, official website) from an Atlas brand page."""
    soup = BeautifulSoup(get(f"{ATLAS}/brand/{slug}").text, "html.parser")
    name = (soup.find("h1") or soup.title).get_text(strip=True)
    a = next((a for a in soup.find_all("a", href=True) if a.get_text(strip=True) == "Website"), None)
    if a is None:  # fall back to the first external, non-social link
        skip = ("microbrandatlas.com", "instagram.com", "facebook.com", "twitter.com", "x.com", "youtube.com",
                "tiktok.com", "linkedin.com", "pinterest.com", "googleapis.com", "mailto:")
        a = next((a for a in soup.find_all("a", href=True)
                  if a["href"].startswith("http") and not any(s in a["href"] for s in skip)), None)
    return name, (a["href"].rstrip("/") if a else None)

from registry_check import curated_brands   # noqa: E402  (hand-listed brands the registry may not have yet)

def pick_of(r):
    """The product filter for a brand that shares one store with sister brands (brands_extra.json fields
    `vendor`, `title_has`, `title_not`), or None for a normal one-brand store."""
    f = {k: r.get(k) for k in ("vendor", "title_has", "title_not", "also_at", "collection") if r.get(k)}
    for k in ("title_has", "title_not"):
        if isinstance(f.get(k), str): f[k] = [f[k]]
    return f or None

def pick_products(products, pick):
    """Keep a store's products that belong to one of its brands. A product is kept when its Shopify vendor matches
    `vendor` OR its title contains any `title_has` text; then any product whose title contains a `title_not` text is
    dropped. Matching ignores case. Some stores label every product with the house brand's vendor (watchmerkur.com
    tags Seizenn and Pierre Paulin watches "MERKUR"), so titles are the reliable signal there."""
    if not pick: return products
    if isinstance(pick, str): pick = {"vendor": pick}
    want = (pick.get("vendor") or "").strip().lower()
    has = [s.lower() for s in pick.get("title_has") or []]
    nots = [s.lower() for s in pick.get("title_not") or []]
    out = []
    for p in products:
        title = (p.get("title") or "").lower()
        if want or has:
            if not ((want and (p.get("vendor") or "").strip().lower() == want) or any(s in title for s in has)): continue
        if any(s in title for s in nots): continue
        out.append(p)
    return out

MODEL_REF = re.compile(r"(?<![\w-])([A-Z]{1,3}\d{2,5}(?:-\d{1,2})?)(?=[\s.,_/()]|$)", re.I)

def model_ref(title):
    """The model reference in a product title ('Seestern S435-2.SKS' -> 'S435-2', 'Sugess S481 Purple' -> 'S481'),
    used to find the same watch at an authorised reseller. None when the title has no reference-like token."""
    m = MODEL_REF.search(title or "")
    return m.group(1).upper() if m else None

def reseller_offers(recs, store, pick, skipped, label=""):
    """Add the prices an authorised reseller (brands_extra.json `also_at`) charges for this brand's watches, as
    rec["offers"] = [{"store", "url", "price", "currency", "from"}]. Watches are matched by model reference; when the
    reseller lists several products for one reference (colours, straps), the dial colour narrows them, else the
    lowest price is shown as "from" with a link to the reseller's search for that reference. Never adds watches."""
    site = store.get("site") if isinstance(store, dict) else store
    sname = (store.get("name") if isinstance(store, dict) else None) or urlparse(site).netloc.removeprefix("www.")
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    try:
        products = pick_products(store_products(base), {k: v for k, v in (pick or {}).items() if k != "also_at"})
    except (requests.RequestException, ValueError) as e:
        skipped.append(f"{label}: NOTE reseller {sname} not read ({e!r:.80})"); return 0
    currency = store_currency(base) or "USD"
    by_ref = {}
    for p in products:
        r = model_ref(p.get("title"))
        if r: by_ref.setdefault(r, []).append(p)
    n = 0
    for rec in recs:
        cands = by_ref.get(model_ref(rec.get("name")) or "")
        if not cands: continue
        colours = [c.lower() for c in (rec.get("dial_color") or []) if isinstance(c, str)]
        narrowed = [p for p in cands if any(c in (p.get("title") or "").lower() for c in colours)]
        if narrowed: cands = narrowed
        priced = [(float(v["price"]), p) for p in cands for v in p.get("variants", []) if v.get("price")]
        priced = [x for x in priced if x[0] > 0]
        if not priced: continue
        price, p = min(priced, key=lambda x: x[0])
        one = len(cands) == 1
        url = f"{base}/products/{p['handle']}" if one else f"{base}/search?q={model_ref(rec['name'])}"
        rec["offers"] = [o for o in rec.get("offers", []) if o.get("store") != sname] + [
            {"store": sname, "url": url, "price": price, "currency": currency, "from": not one}]
        n += 1
    log(f"{label}: {n} of {len(recs)} watches also priced at {sname}")
    return n

def scrape_site(label, name, site, outdir, skipped, images=True, fetch_pages=True, generic=False, max_pages=150, limit=None, known=None, country=None, vendor=None, previous=None):
    """Scrape one brand's Shopify storefront. `site` is its (US) website.
    `vendor`: for a store shared by sister brands, which products are this brand's: a vendor name, or a
    pick_of() dict ({"vendor", "title_has", "title_not"}); see pick_products()."""
    if not site: skipped.append(f"{label}: no website listed"); return []
    site = us_url(site)
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    if urlparse(base).netloc.endswith("squale.ch"):      # custom shop: its own reader
        import squale
        return squale.scrape(label, name, site, outdir, skipped, images, limit, country)
    if urlparse(base).netloc.endswith("fpjourne.com"):   # no shop: collection cards and watch pages, its own reader
        import fpjourne
        return fpjourne.scrape(label, name, site, outdir, skipped, images, limit, country)
    if urlparse(base).netloc.endswith("mdm-uhren.ch"):   # WordPress with spec lines in the REST API: its own reader
        import mdm
        return mdm.scrape(label, name, site, outdir, skipped, images, limit, country)
    collection = vendor.get("collection") if isinstance(vendor, dict) else None   # a shop that sells watches only in one collection
    if collection:
        vendor = {k: v for k, v in vendor.items() if k != "collection"} or None
    currency = store_currency(base)
    if currency and currency != "USD":
        skipped.append(f"{label}: NOTE kept, but prices are in {currency}, not USD (no US storefront served)")
    log(f"{label}: reading product list ({base})")
    try:
        if base in _FEEDS and not limit and not collection:
            products = list(_FEEDS[base])
        else:
            gen = shopify_products(base, collection)
            first = next(gen, None)          # fetch page 1 now so a non-Shopify site fails here
            allp = itertools.chain([first] if first else [], gen)
            products = list(itertools.islice(allp, 250 if limit else None))   # sample mode: page 1 only
            if not limit and not collection: _FEEDS[base] = list(products)
    except (requests.RequestException, ValueError):
        if generic:                      # products.json missing or blocked: read the product pages instead
            import generic_adapter
            log(f"{label}: not a Shopify feed, reading product pages instead")
            return generic_adapter.scrape_generic(label, name, site, outdir, skipped, images, max_pages, limit, country=country)
        skipped.append(f"{label}: {base} is not Shopify (needs custom adapter, try --generic)"); return []
    if vendor:
        products = pick_products(products, vendor)
        if not products:
            skipped.append(f"{label}: no products with vendor/title matching {vendor!r} on {base} (check vendor / title_has in brands_extra.json)"); return []
    resold = aggregator_vendors(products, own=name or label)
    if resold:
        skipped.append(f"{label}: reseller/aggregator, skipped on purpose (sells {len(resold)}+ other brands: {', '.join(resold[:6])})")
        log(f"{label}: sells other brands' watches ({', '.join(resold[:4])}...), skipping")
        return []
    strict = [p for p in products if is_watch(p)]
    strict_ids = {id(p) for p in strict}
    extras = [p for p in products if id(p) not in strict_ids and is_watch_candidate(p)]   # model-named watches; need evidence below
    extra_ids = {id(p) for p in extras}
    watches = strict + extras
    if limit: watches = watches[:limit]
    if len(watches) > MAX_PER_BRAND:
        skipped.append(f"{label}: NOTE kept only the first {MAX_PER_BRAND} of {len(watches)} products (per-brand cap)")
        watches = watches[:MAX_PER_BRAND]
    log(f"{label}: {len(products)} products listed, {len(watches)} to scrape" + (f" (sample of {limit})" if limit else ""))
    out, reused, not_watches, same = [], 0, 0, 0
    for i, p in enumerate(watches, 1):
        url = f"{base}/products/{p['handle']}"
        old = (known or {}).get(url)
        if old is not None:                      # --resume: already in the output file, leave it alone
            out.append(old); reused += 1; continue
        prev = (previous or {}).get(url)
        if unchanged(prev, p) or (LIGHT and prev is not None):   # same as last scrape (--light: any known watch): no page or photo requests
            rec = refresh(prev, p, outdir, currency)
            if rec is not None and rec.get("brand") == name:
                out.append(rec); same += 1; continue
        if out_of_time():
            skipped.append(f"{label}: NOTE stopped at {i-1}/{len(watches)} watches (time budget reached)"); break
        log(f"{label}: watch {i}/{len(watches)}: {p.get('title','?')[:50]}")
        html = None
        quick = parse_specs(p.get("body_html"), p.get("title"))
        if fetch_pages and any(quick[k] is None for k in ("size", "l2l", "thick", "lug", "mat", "mov")):
            try: html = get(f"{base}/products/{p['handle']}").text    # specs often live only on the rendered page
            except requests.RequestException: html = None
        html_en = english_of(f"{base}/products/{p['handle']}", html) if html else None
        rec = to_record(name, base, p, currency, html, country, html_en)
        why = nonwatch.reason(rec)
        if why:                                   # a strap, part or T-shirt: kept so the admin can review it
            not_watches += 1
        elif id(p) in extra_ids and not has_watch_evidence(rec):          # nothing says it is a watch
            continue
        if images: download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
    if reused: log(f"{label}: reused {reused} watch(es) already in the output file")
    if same: log(f"{label}: {same} watch(es) unchanged since the last scrape, reused without fetching their pages")
    if not_watches: skipped.append(f"{label}: NOTE {not_watches} product(s) look like straps, parts or accessories (held for admin review)")
    return out

def scrape_brand(slug, outdir, skipped, images=True, fetch_pages=True, generic=False, max_pages=150, limit=None, known=None, country=None):
    log(f"{slug}: looking up website on Atlas")
    name, site = atlas_website(slug)
    return scrape_site(slug, name, site, outdir, skipped, images, fetch_pages, generic, max_pages, limit, known, country)

def main():
    global MAX_GALLERY, DELAY, IMG_DELAY, MAX_PER_BRAND, DEADLINE, LIGHT
    from concurrent.futures import ThreadPoolExecutor
    ap = argparse.ArgumentParser()
    ap.add_argument("--brands", nargs="*", default=[], help="Atlas slugs, e.g. wasson blessington")
    ap.add_argument("--all", action="store_true", help="every brand in the Atlas A-Z index")
    ap.add_argument("--registry", help="brands.json made by build_brands.py")
    ap.add_argument("--tier", choices=["microbrand", "mainstream", "all"], default="all")
    ap.add_argument("--us-only", action="store_true", help="registry mode: skip stores whose currency isn't USD")
    ap.add_argument("--workers", type=int, default=8, help="brands scraped at the same time (default 8). Each store is still held to --delay, so this only adds more stores at once, never more pressure on one")
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--no-pages", action="store_true", help="skip fetching each product page (faster, but specs kept in page sections are missed)")
    ap.add_argument("--generic", action="store_true", help="also read non-Shopify sites (and Shopify stores that block products.json) via sitemap + product pages")
    ap.add_argument("--browser", action="store_true", help="with --generic: sites the plain reader cannot read (JavaScript-rendered pages) are retried in a headless browser (needs Playwright + Chromium; see browser_adapter.py)")
    ap.add_argument("--max-pages", type=int, default=150, help="generic mode: product pages per brand")
    ap.add_argument("--letters", metavar="SPEC", help="only brands whose name starts with these letters: A, or A-H, or A-C,M,X-Z (# for names starting with a digit)")
    ap.add_argument("--only", metavar="NAMES", help="registry mode: only these brands, comma separated (e.g. 'Seiko'). A name that is not in the registry stops the run. Merge the result with 'merge_shards.py --only' so every other brand keeps its last records")
    ap.add_argument("--limit", type=int, help="scrape only the first N brands")
    ap.add_argument("--shard", metavar="I/N", help="process only job i of n (0-indexed), e.g. 2/8 for the 3rd of 8 even slices; "
                                                     "for splitting one run across several machines/runners")
    ap.add_argument("--per-brand", type=int, metavar="N", help="sample mode: scrape only N watches from each brand")
    ap.add_argument("--gallery", type=int, metavar="N", default=MAX_GALLERY, help=f"extra photos saved per watch (default {MAX_GALLERY}); 0 keeps just the main and variant shots")
    ap.add_argument("--delay", type=float, default=DELAY, metavar="SEC", help=f"seconds between requests to one store (default {DELAY}); lower is faster but ruder")
    ap.add_argument("--img-delay", type=float, default=IMG_DELAY, metavar="SEC", help=f"the same, for photo downloads (default {IMG_DELAY})")
    ap.add_argument("--resume", action="store_true", help="keep the watches already in --out and only fetch the new ones")
    ap.add_argument("--skip", nargs="*", default=[], help="brand names to leave out (also read from skip_brands.txt, one per line)")
    ap.add_argument("--max-per-brand", type=int, default=MAX_PER_BRAND, help=f"cap watches taken from one brand (default {MAX_PER_BRAND})")
    ap.add_argument("--max-minutes", type=float, help="stop starting new work after this many minutes, then save what was collected")
    ap.add_argument("--out", default="watches.json")
    ap.add_argument("--full", action="store_true", help="re-read every product page and photo, even for products unchanged since the last scrape")
    ap.add_argument("--light", action="store_true", help="weekly pass: Shopify stores only, known watches just get fresh price and stock from the product list, only watches not seen before are read in full. Needs a previous scrape; merge it with 'merge_shards.py --light'")
    a = ap.parse_args()
    MAX_GALLERY, DELAY, IMG_DELAY = max(0, a.gallery), a.delay, a.img_delay
    MAX_PER_BRAND = a.max_per_brand
    if a.light:
        if a.full: ap.error("--light and --full cannot be combined")
        LIGHT, a.generic = True, False                  # the sitemap crawl of non-Shopify sites is left to the monthly scrape
    if a.browser:
        import generic_adapter
        generic_adapter.BROWSER = a.generic = True          # the browser is the generic reader's last resort
    if a.max_minutes: DEADLINE = time.time() + a.max_minutes * 60
    skip_file = pathlib.Path(__file__).with_name("skip_brands.txt")
    skip = {x.strip().lower() for x in a.skip + (skip_file.read_text().splitlines() if skip_file.exists() else [])
            if x.strip() and not x.strip().startswith("#")}
    previous = {} if a.full else load_previous(a.out)
    if a.light and not previous:
        sys.exit("--light needs the watches of an earlier scrape (watches.json); run the full 'Scrape watches' first")
    if previous: log(f"Last scrape: {len(previous)} watches; products the store hasn't changed since are reused (--full to re-read all)"
                     + ("; light pass: every known watch is reused with fresh price and stock" if a.light else ""))
    known = {}
    if a.resume:
        try: known = {w["url"]: w for w in json.loads(pathlib.Path(a.out).read_text()) if w.get("url")}
        except (OSError, ValueError): known = {}
        log(f"Resuming: {len(known)} watch(es) already in {a.out} will be kept as they are")
    root = pathlib.Path(a.out).resolve().parent; (root / "images").mkdir(parents=True, exist_ok=True)
    skipped, jobs = [], []
    in_range = letters_matcher(a.letters)
    only = parse_only(a.only)
    if a.registry:
        hand = {(c.get("name") or "").lower(): c for c in curated_brands()}   # a hand-listed brand's product filter wins over a stale registry
        for r in json.loads(pathlib.Path(a.registry).read_text()):
            c = hand.get((r.get("name") or "").lower())
            if c: r = {**r, **{k: c[k] for k in ("vendor", "title_has", "title_not", "also_at", "collection") if c.get(k)}}
            if a.tier != "all" and r["tier"] != a.tier: continue
            if not in_range(r.get("name")): continue
            if only and (r.get("name") or "").lower() not in only: continue
            if (r.get("name") or "").lower() in skip: skipped.append(f"{r['name']}: NOTE skipped on purpose (skip list)"); continue
            if r.get("status") in ("Defunct",): continue
            if r.get("scrape") in ("needs-adapter", "unreachable") and a.generic and r.get("website"):
                # "unreachable" only means the probe failed once; the site may well answer now
                jobs.append((r["name"], r["name"], r["website"], "generic", r.get("country"), pick_of(r))); continue
            if r.get("scrape") != "shopify":
                if not a.light: skipped.append(f"{r['name']}: {r.get('scrape') or 'unknown'} ({r.get('platform')}) needs a custom adapter (try --generic)")
                continue
            if a.us_only and r.get("currency") not in (None, "USD"): continue
            jobs.append((r["name"], r["name"], r.get("base") or r["website"], "shopify", r.get("country"), pick_of(r)))
        # brands added to brands_extra.json / brands_mainstream.json since the registry was last rebuilt are scraped
        # anyway (Agelocer and Mondaine waited days for a rebuild). The registry rebuild still adds their details.
        have = {(r.get("name") or "").lower() for r in json.loads(pathlib.Path(a.registry).read_text())}
        for r in curated_brands():
            n = r["name"]
            if n.lower() in have or n.lower() in skip or not r.get("site") or not in_range(n): continue
            if only and n.lower() not in only: continue
            if a.tier != "all" and r.get("tier", "microbrand") != a.tier: continue
            skipped.append(f"{n}: NOTE not in {a.registry} yet (run 'Rebuild brand registry'); scraped from {r['site']}")
            jobs.append((n, n, r["site"], "auto", r.get("country"), pick_of(r)))
    else:
        slugs = [s for s in (atlas_brand_slugs() if a.all else a.brands) if in_range(s)]
        jobs = [(s, None, None, "shopify", None, None) for s in slugs]
    if only:
        gone = only_missing(only, [j[0] for j in jobs])
        if gone: sys.exit(f"--only: not found in the registry (or on the skip list): {', '.join(gone)}")
    if a.shard:
        i, n = (int(x) for x in a.shard.split("/"))
        jobs = [j for idx, j in enumerate(jobs) if idx % n == i]
    if a.limit: jobs = jobs[:a.limit]
    total, done, started, lock = len(jobs), [0], [0], threading.Lock()
    if not total:
        print("No brands to scrape" + (f" with --letters {a.letters}" if a.letters else "") + f"; {a.out} was NOT overwritten.")
        return
    log(f"Starting: {total} brand(s), {a.workers} at a time, {DELAY}s between requests"
        + (f", shard {a.shard}" if a.shard else "")
        + (f", names starting {a.letters.upper()}" if a.letters else "")
        + (f", sampling {a.per_brand} watch(es) per brand" if a.per_brand else ""))
    def run(j):
        label, name, site, kind, country, vendor = j; sk = []
        if out_of_time():
            sk.append(f"{label}: not started (time budget reached)"); return label, [], sk
        with lock: started[0] += 1; nth = started[0]
        log(f"[brand {nth}/{total}] {label}: starting")
        try:
            if kind == "generic" and not any(h in (site or "") for h in ("squale.ch", "mdm-uhren.ch", "fpjourne.com")):     # these have their own readers in scrape_site
                import generic_adapter
                recs = generic_adapter.scrape_generic(label, name, site, root / "images", sk, not a.no_images, a.max_pages, a.per_brand, known, country=country)
            elif kind == "auto":                                 # platform not detected yet: Shopify first, then the generic reader
                recs = scrape_site(label, name, site, root / "images", sk, not a.no_images, not a.no_pages, a.generic, a.max_pages, a.per_brand, known, country, vendor, previous)
                if not recs and a.generic:
                    import generic_adapter
                    recs = generic_adapter.scrape_generic(label, name, site, root / "images", sk, not a.no_images, a.max_pages, a.per_brand, known, country=country)
            else: recs = (scrape_site(label, name, site, root / "images", sk, not a.no_images, not a.no_pages, a.generic, a.max_pages, a.per_brand, known, country, vendor, previous) if site
                          else scrape_brand(label, root / "images", sk, not a.no_images, not a.no_pages, a.generic, a.max_pages, a.per_brand, known, country))
        except Exception as e: sk.append(f"{label}: {e!r}"); recs = []
        for store in ((vendor or {}).get("also_at") or []) if recs and isinstance(vendor, dict) else []:
            try: reseller_offers(recs, store, vendor, sk, label)
            except Exception as e: sk.append(f"{label}: NOTE reseller prices failed ({e!r:.80})")
        with lock: done[0] += 1; n = done[0]
        log(f"[{n}/{total} brands done] {label}: {len(recs)} watches" + ("" if recs else "  <-- none, see the SKIPPED lines at the end"))
        return label, recs, sk
    data, summary = [], []
    partial = pathlib.Path(str(a.out) + ".partial")
    try:
        with ThreadPoolExecutor(a.workers) as ex:
            for label, recs, sk in ex.map(run, jobs):
                data += recs; skipped += sk; summary.append((label, len(recs)))
                if recs: partial.write_text(json.dumps(data, ensure_ascii=False))   # progress is kept if you press Ctrl+C
    except KeyboardInterrupt:
        log("Stopped by you (Ctrl+C). Saving what was collected so far.")
    notes = [x for x in skipped if ": NOTE " in x]
    fails = [x for x in skipped if ": NOTE " not in x]
    (root / "skipped.txt").write_text(
        f"{len(fails)} brand(s) produced nothing\n" + "=" * 46 + "\n" + "\n".join(sorted(fails)) +
        f"\n\n{len(notes)} note(s) — these brands WERE scraped\n" + "=" * 46 + "\n" + "\n".join(sorted(notes)) + "\n")
    log("---- Summary ----")
    for label, n in summary: print(f"  {n:4d}  {label}")
    if fails and len(fails) <= 25:
        for line in sorted(fails): print("FAILED", line)
    elif fails: print(f"{len(fails)} brands produced nothing, and {len(notes)} notes: see skipped.txt")
    if not data:
        print("No watches scraped, so", a.out, "was NOT overwritten.")
        return
    pathlib.Path(a.out).write_text(json.dumps(data, indent=1, ensure_ascii=False))
    partial.unlink(missing_ok=True)
    log(f"Saved {len(data)} watches from {sum(1 for _, n in summary if n)} brands to {a.out}; "
        f"{len(fails)} brands produced nothing, {len(notes)} notes (see skipped.txt)")

if __name__ == "__main__":
    main()
