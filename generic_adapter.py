"""Generic reader for non-Shopify watch sites.

Order of attack for each brand:
  1. WooCommerce Store API (/wp-json/wc/store/v1/products), clean JSON when present.
  2. Sitemap -> product URLs -> each page. A page counts as a product when it has
     schema.org Product data, OpenGraph product tags, OR (like Seiko's US site, which has
     neither) a specifications block with watch dimensions in it.
Specs are read from the page's own specification section, not the whole page, so related
products, menus and reviews can't leak numbers in. Variants (colors) come from JSON-LD
(hasVariant / multiple offers) or WooCommerce variations. Honors robots.txt, caps pages
per brand, and reports sites that need a real browser (JavaScript-rendered pages).
"""
import gzip, html as htmlmod, itertools, json, pathlib, re
from collections import Counter
import traits
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
import scraper as S
import nonwatch

PRODUCT_HINT = re.compile(r"/(products?|product-page|watch(?:es)?|timepieces?|collections?/[^/]+/[^/]+|shop|catalog)/", re.I)
NOT_PRODUCT = re.compile(r"/(blog|news|journal|stories|story|press|support|help|about|contact|store-?locator|boutiques?|retailers?|"
                         r"straps?|bracelets?|watch-?bands?|accessor|gift|care|warranty|cart|account|login|search|tag|category|"
                         r"special|lineup|brochure|manual|instruction|watchfinder|company|sustainability|knowledge|faq|wishlist)\b", re.I)
_robots = {}

def robots_ok(url):
    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    if base not in _robots:
        rp = RobotFileParser()
        try: rp.parse(S.get(f"{base}/robots.txt").text.splitlines())
        except Exception: rp = None  # no robots.txt: allowed
        _robots[base] = rp
    rp = _robots[base]
    return True if rp is None else rp.can_fetch(S.UA["User-Agent"], url)

def _loc(xml): return [htmlmod.unescape(x.strip()) for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml, re.S)]

def _read_sitemap(url):
    r = S.get(url)
    return gzip.decompress(r.content).decode("utf-8", "ignore") if url.endswith(".gz") else r.text

def sitemap_urls(site):
    """Collect page URLs from the site's sitemap(s); product-looking sitemaps first.
    Many sites (Seiko's US site among them) list no Sitemap in robots.txt, so /sitemap.xml is the fallback."""
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    roots = []
    try: roots = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", S.get(f"{base}/robots.txt").text)
    except Exception: pass
    # plenty of shops list no sitemap in robots.txt, and the plain /sitemap.xml is often not the one
    FALLBACKS = ["/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml", "/wp-sitemap.xml",
                 "/product-sitemap.xml", "/sitemap/sitemap.xml", "/sitemap1.xml"]
    todo = list(roots) + [base + p for p in FALLBACKS]
    seen, pages = set(), []
    while todo and len(seen) < 40:
        u = todo.pop(0)
        if u in seen: continue
        seen.add(u)
        try: xml = _read_sitemap(u)
        except Exception: continue
        locs = _loc(xml)
        if "<sitemapindex" in xml:
            todo = sorted(locs, key=lambda k: 0 if re.search(r"product|watch|shop", k, re.I) else 1) + todo
        else: pages += locs
    return pages

def crawl_for_products(site, cap=400):
    """No usable sitemap: walk the shop's own links one level down for product pages."""
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    def links(page_url):
        try: soup = BeautifulSoup(S.get(page_url).text, "html.parser")
        except Exception: return []
        out = []
        for a in soup.find_all("a", href=True):
            u = urljoin(page_url, a["href"]).split("#")[0].rstrip("/")
            if u.startswith(base) and u != base: out.append(u)
        return list(dict.fromkeys(out))
    first = links(site)
    found = list(first)
    shelves = [u for u in first if re.search(r"/(shop|store|collections?|products?|catalog|watches)(/|$)", u, re.I)][:12]
    for u in shelves:
        found += links(u)
        if len(found) > cap * 4: break
    return list(dict.fromkeys(found))[: cap * 4]

def _depth(u): return len([s for s in urlparse(u).path.split("/") if s])

_LANG = re.compile(r"^[a-z]{2}(?:[-_][a-z]{2})?$", re.I)
_LISTING_LEAF = re.compile(r"^(?:page-?\d+|\d+|all|new|sale|men|women|mens|womens|index|search)$", re.I)

def pattern_product_urls(urls, website):
    """Fallback for sites whose product URLs carry none of the usual words (/diver-300, /models/aqua-3, /w/sunrise).
    Product pages are the many 'slug-like' leaves that share one parent path; pick the biggest such families.
    Pages are still checked for product data when read, so a wrong guess costs a few requests, not bad data."""
    host = urlparse(website).netloc.lower()
    groups = {}
    for u in dict.fromkeys(urls):
        pu = urlparse(u)
        if pu.netloc.lower() != host or re.search(r"\.(jpg|jpeg|png|webp|gif|pdf|xml|css|js)$", pu.path, re.I): continue
        if NOT_PRODUCT.search(u): continue
        segs = [x for x in pu.path.split("/") if x]
        if segs and _LANG.match(segs[0]): segs = segs[1:]
        if not segs: continue
        leaf = segs[-1]
        if _LISTING_LEAF.match(leaf) or not re.search(r"[a-z]", leaf, re.I) or len(leaf) < 4: continue
        groups.setdefault("/".join(segs[:-1]), []).append(u)
    big = [(k, v) for k, v in groups.items() if len(v) >= 8]
    if not big:
        return []
    top = max(len(v) for _, v in big)
    out = [u for k, v in big if len(v) >= max(8, 0.3 * top) for u in v]
    return sorted(out, key=lambda u: 0 if "watch" in u.lower() else 1)

_NUMBERED = re.compile(r"/(?!(?:19|20)\d\d/)\d+/[^/]+/?$")          # /finesse/327/pharo-finesse (Shopware); not /2024/05/a-news-story
_DATED = re.compile(r"/(?:19|20)\d\d/\d{1,2}/")

def product_urls(urls, website):
    cands = [u for u in dict.fromkeys(urls) if PRODUCT_HINT.search(u) and not NOT_PRODUCT.search(u) and not re.search(r"\.(jpg|png|webp|pdf)$", u, re.I)]
    prefix = urlparse(website).path.rstrip("/")           # keep the US locale, e.g. /en-us
    if prefix:
        local = [u for u in cands if urlparse(u).path.lower().startswith(prefix.lower())]
        cands = local or cands
    # Product pages are the many leaves at one dominant URL depth; collection and editorial
    # pages sit at other depths (Seiko: /us-en/products/prospex/spb323j1 vs /us-en/products/prospex).
    counts = Counter(_depth(u) for u in cands)
    if counts and max(counts.values()) >= 8:
        keep = {d for d, n in counts.items() if n >= 0.25 * max(counts.values())}
        cands = [u for u in cands if _depth(u) in keep]
    if len(cands) < 4:                                    # none of the usual words: look for the biggest family of slugs
        host = urlparse(website).netloc.lower()
        numbered = [u for u in dict.fromkeys(urls) if _NUMBERED.search(u) and not _DATED.search(u)
                    and not NOT_PRODUCT.search(u) and urlparse(u).netloc.lower() == host]
        extra = pattern_product_urls(urls, website)
        if len(numbered) >= 4: extra = list(dict.fromkeys(numbered + extra))   # the numbered pages are the products, so they are read first
        if len(extra) > len(cands): cands = extra
    return sorted(cands, key=lambda u: 0 if "watch" in u.lower() else 1)

def jsonld_products(html):
    out = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try: data = json.loads(m.group(1).strip())
        except ValueError: continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list): stack += d
            elif isinstance(d, dict):
                if "@graph" in d: stack.append(d["@graph"])
                t = d.get("@type"); t = t if isinstance(t, list) else [t]
                if "Product" in t or "ProductGroup" in t: out.append(d)
    return out

def _price(offers):
    offers = offers if isinstance(offers, list) else [offers or {}]
    for o in offers:
        if not isinstance(o, dict): continue
        for k in ("price", "lowPrice"):
            v = o.get(k)
            if v not in (None, ""):
                try: return float(str(v).replace(",", "")), o.get("priceCurrency"), str(o.get("availability", ""))
                except ValueError: pass
        if o.get("offers"): return _price(o["offers"])
    return None, None, ""

def _image(img):
    img = img[0] if isinstance(img, list) and img else img
    if isinstance(img, dict):
        return img.get("url") or img.get("contentUrl") or img.get("@id")   # schema.org ImageObject uses either
    return img

def _images(img, url):
    imgs = img if isinstance(img, list) else [img]
    urls = [_image(i) if isinstance(i, dict) else i for i in imgs]
    return [urljoin(url, u) for u in dict.fromkeys(u for u in urls if u)][:S.MAX_GALLERY]

def _avail(a):
    a = str(a or "")
    return True if "InStock" in a else False if "OutOfStock" in a else None

def _meta(soup, prop):
    t = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
    return t.get("content") if t else None

def jsonld_variants(d, url):
    """Color/size variants from schema.org: ProductGroup.hasVariant, or several named Offers."""
    out = []
    for k in d.get("hasVariant") or []:
        if not isinstance(k, dict): continue
        price, _, avail = _price(k.get("offers")); img = _image(k.get("image")); col = k.get("color")
        out.append({"name": k.get("name") or col or k.get("sku"), "options": [col] if col else [], "sku": k.get("sku"),
                    "price": price, "available": _avail(avail), "image_url": urljoin(url, img) if img else None})
    if not out:
        offers = d.get("offers")
        if isinstance(offers, dict) and isinstance(offers.get("offers"), list): offers = offers["offers"]
        if isinstance(offers, list) and len(offers) > 1:
            for o in offers:
                if not isinstance(o, dict): continue
                price, _, avail = _price(o); img = _image(o.get("image"))
                out.append({"name": o.get("name") or o.get("sku"), "options": [], "sku": o.get("sku"), "price": price,
                            "available": _avail(avail), "image_url": urljoin(url, img) if img else None})
    return out if len(out) > 1 and all(v["name"] for v in out) else []

_ISO = "PLN SEK NOK DKK CAD AUD NZD SGD PHP CZK HKD CNY THB INR KRW TWD AED ILS TRY BRL MXN ZAR HUF RON".split()
CUR = {"USD": "USD", "US$": "USD", "$": "USD", "EUR": "EUR", "Euro": "EUR", "€": "EUR", "GBP": "GBP", "£": "GBP", "CHF": "CHF", "JPY": "JPY", "¥": "JPY", "円": "JPY",
       "zł": "PLN", "CA$": "CAD", "AU$": "AUD", "NZ$": "NZD", "HK$": "HKD", "S$": "SGD", **{c: c for c in _ISO}}
def _cur(sym): return CUR.get((sym or "").rstrip("."))

_JUNK_LINE = re.compile(r"shipping|free\b|over \$|\boff\b|save\b|deposit|engrav|strap|bracelet|gift|insurance|warranty|subscribe|newsletter|\bfrom\b|\bab\b", re.I)
_FROM_PRICE = re.compile(r"^\W*(?:(?:preis|price|prix|precio)\s+(?:ab|from|à partir de|desde)|ab|from|à partir de|desde|base price|price(?:\s+(?:excl|incl)\w*(?:\s+\w+)?)?\s*:)(?=\W|$)", re.I)   # "Preis ab 1.150,00 €" is the price, not a promotion
_CUR_RE = r"(\b(?:USD|EUR|Euro|GBP|CHF|JPY|" + "|".join(_ISO) + r")\b\.?|US\$|CA\$|AU\$|NZ\$|HK\$|S\$|€|£|¥|zł|円|\$)"
_AMT_RE = r"(\d{1,3}(?:[,.\s\u00a0\u202f']\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"

def _num(txt):
    """'6,550.00' / '6.550,00' / '1 890' / "37'800" -> float, or None."""
    t = re.sub(r"[\s\u00a0\u202f']", "", txt)
    m = re.search(r"[.,](\d{1,2})$", t)
    if m: t = re.sub(r"[.,]", "", t[:m.start()]) + "." + m.group(1)
    else: t = re.sub(r"[.,]", "", t)
    try: return float(t)
    except ValueError: return None

def text_price_all(lines):
    """Price printed on the page, currency before ("$37,800", "CHF 520") or after ("6,550.00 USD", "6,900 CHF")
    the amount: the first plausible one on a line that is not about shipping, engraving or straps."""
    for i, l in enumerate(lines):      # prices after "You may like" / "Compatible accessories" belong to other products
        if re.fullmatch(r"(?i)(you may (also )?like|related (products|watches)|compatible accessories|similar (products|watches)|recommended.{0,20}|you might.{0,20})", l):
            lines = lines[:i]; break
    lines = [f"{a} {b}" if re.fullmatch(_CUR_RE, a) and re.match(r"\d", b) else a for a, b in zip(lines, lines[1:] + [""])]   # "CHF" and "520" on two lines
    lines = [f"{a} {b}" if re.fullmatch(r"(?i)(price|preis|prix|precio)\W*", a) and re.search(r"\d", b) and len(b) < 80 else a for a, b in zip(lines, lines[1:] + [""])]   # "Preis" and "1.150,00 €" on two lines
    for l in lines:
        if len(l) > 160 or (_JUNK_LINE.search(l) and not _FROM_PRICE.match(l)): continue
        for first in (True, False):
            m = re.search(_CUR_RE + r"\s*" + _AMT_RE if first else _AMT_RE + r"(?:[.,]\s?[-–—]+)?\s*" + _CUR_RE, l)
            if not m: continue
            cur, amt = (m.group(1), m.group(2)) if first else (m.group(2), m.group(1))
            if first and cur == "$":                                  # "$ 1,200 CAD": the code after the amount names the dollar
                suf = re.match(r"\s*([A-Z]{3})\b", l[m.end():])
                if suf and suf.group(1) in CUR: cur = suf.group(1)
            v = _num(amt)
            if v and v >= 20 and _cur(cur): return v, _cur(cur)
    return None, None

def meta_price(html):
    """schema.org / Open Graph price tags (head or microdata): (amount, currency)."""
    amt = None
    for pat in (r'product:price:amount"[^>]*content="([\d.,]+)"', r'content="([\d.,]+)"[^>]*product:price:amount',
                r'itemprop="price"[^>]*content="([\d.,]+)"', r'content="([\d.,]+)"[^>]*itemprop="price"'):
        m = re.search(pat, html or "")
        if m and (_num(m.group(1)) or 0) >= 20: amt = _num(m.group(1)); break
    if not amt: return None, None
    m = re.search(r'(?:product:price:currency|itemprop="priceCurrency")"?[^>]*content="([A-Z]{3})"', html) or re.search(r'content="([A-Z]{3})"[^>]*itemprop="priceCurrency"', html)
    return amt, m.group(1) if m else None

def datalayer_price(html):
    """Google-analytics 'view_item' blocks, which carry the page's own product price."""
    m = re.search(r'"event"\s*:\s*"view_item"|view_item["\']?\s*,', html or "")
    if not m: return None, None
    seg = html[max(0, m.start() - 1500): m.end() + 1500]
    pm = re.search(r'"price"\s*:\s*"?([\d.]+)"?', seg)
    cm = re.search(r'"currency(?:Code)?"\s*:\s*"([A-Z]{3})"', seg)
    v = float(pm.group(1)) if pm else 0
    return (v, cm.group(1) if cm else None) if v >= 20 else (None, None)

def baltic_price(url, html):
    """Baltic (Next.js + Shopify): the shown price is client-side, but the page's own variants (title, stock,
    selectedOptions, then price) sit in the flight data. Strap and accessory references have the price before
    their options, so this pattern leaves them out. (lowest price, in stock) or (None, None)."""
    flat = (html or "").replace('\\"', '"')
    own = re.findall(r'"availableForSale":(true|false),"currentlyNotInStock":(true|false),"selectedOptions":\[[^\]]*\],"price":\{"amount":"([\d.]+)","currencyCode":"EUR"', flat)
    own = [(float(p), a == "true" and n == "false") for a, n, p in own if float(p) >= 20]
    if not own: return None, None
    return min(p for p, _ in own), any(ok for _, ok in own)

def breguet_price(url, html):
    """Breguet draws its price from /api/pim/variant/<id>/price. The page's own variant is the one marked
    current. "Price on request" (no price in the reply) stays unknown."""
    if "breguet.com" not in url: return None, None
    m = re.search(r'data-variant-id="(\d+)"[^>]*data-variant-is-current-param="true"', html) or \
        re.search(r'data-variant-is-current-param="true"[^>]*data-variant-id="(\d+)"', html)
    if not m: return None, None
    d = None
    for _ in range(3):
        try: d = S.get(f"https://www.breguet.com/api/pim/variant/{m.group(1)}/price").json(); break
        except Exception: d = None
    if not d or not d.get("visibility") or not d.get("price"): return None, None
    try: return float(d["price"]), d.get("currency")
    except (TypeError, ValueError): return None, None

def _text_price(lines):
    """First price printed on the page ("USD 1,200.00", "$550", "€1.200,00"), as (amount, currency)."""
    for l in lines[:150]:
        m = re.search(r"(USD|US\$|EUR|GBP|CHF|€|£|\$)\s*(\d{1,3}(?:[,.]\d{3})*(?:[.,]\d{2})?)", l)
        if not m: continue
        num = m.group(2)
        num = num.replace(",", "") if re.search(r",\d{3}|\.\d{2}$", num) else num.replace(".", "").replace(",", ".")
        suffix = re.match(r"\s*([A-Z]{3})\b", l[m.end():])
        try: return float(num), (CUR[suffix.group(1)] if suffix and suffix.group(1) in CUR else CUR[m.group(1)])
        except ValueError: continue
    return None, None

_NOT_PRODUCT_IMG = re.compile(r"logo|icon|sprite|avatar|favicon|placeholder|pixel|spinner|loading|badge|payment|flag|\.svg|\.gif|data:image", re.I)

def _fallback_image(soup, name=""):
    """A product photo when the structured data has none. Order: the tags every shop sets for social sharing,
    then schema.org microdata, then the first sizeable-looking <img> whose alt names the product."""
    for prop in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        v = _meta(soup, prop)
        if v and v.strip() and not _NOT_PRODUCT_IMG.search(v): return v.strip()
    t = soup.find("link", attrs={"rel": "image_src"})
    if t and t.get("href"): return t["href"]
    t = soup.find(attrs={"itemprop": "image"})
    if t:
        v = t.get("content") or t.get("src") or t.get("href")
        if v and not _NOT_PRODUCT_IMG.search(v): return v
    key = re.sub(r"\W+", " ", name or "").strip().lower()
    for im in soup.find_all("img"):
        src = im.get("src") or im.get("data-src") or im.get("data-lazy-src") or (im.get("srcset") or "").split(" ")[0]
        if not src or _NOT_PRODUCT_IMG.search(src): continue
        alt = re.sub(r"\W+", " ", im.get("alt") or "").strip().lower()
        if key and alt and (alt in key or key in alt): return src
    return None

def _page_name(soup):
    t = _meta(soup, "og:title") or (soup.title.get_text() if soup.title else None) or (soup.h1.get_text() if soup.h1 else None)
    return re.split(r"\s+[|–—]\s+|\s+-\s+", t.strip())[0].strip() if t and t.strip() else None

_MODEL_CODE = re.compile(r"^(?=[a-z0-9]*\d)(?=[a-z0-9]*[a-z])[a-z0-9]{4,}$", re.I)       # letters and digits: sje089j1
_PHOTO_EXT = re.compile(r"\.(?:png|jpe?g|webp)(?:[?#]|$)", re.I)

def _model_photo(url, soup, current):
    """Seiko's og:image is a collection banner (KV_horizontal_0827.jpg); the watch's own photo sits in the page and is
    named after the model code in the page address (.../kingseiko/sje089j1 -> .../SJE089J1.png). When the page address
    ends in such a code and the current photo isn't named after it, an image on the page that is wins. Otherwise
    the current photo is kept."""
    leaf = re.sub(r"\.(?:html?|php|aspx?)$", "", ([x for x in urlparse(url).path.split("/") if x] or [""])[-1], flags=re.I).lower()
    if not _MODEL_CODE.match(leaf): return current
    def stem(u): return re.sub(r"\.[a-z0-9]{3,4}$", "", urlparse(u or "").path.rsplit("/", 1)[-1].lower())
    if current and leaf in stem(current): return current
    for tag, attrs in (("img", ("src", "data-src", "data-lazy-src")), ("a", ("href",)), ("source", ("srcset",))):
        for el in soup.find_all(tag):
            for a in attrs:
                u = (el.get(a) or "").strip().split(" ")[0]
                if u and _PHOTO_EXT.search(u) and not _NOT_PRODUCT_IMG.search(u) and stem(u) == leaf: return u
    return current

_CHROME_TITLE = re.compile(r"^\s*(?:product\s+comparison|compare(?:\s+products)?|wish\s?list|shopping\s+cart|checkout|search|home|all\s+products|my\s+account)\s*$", re.I)

def real_name(name, soup):
    """A theme's JSON-LD sometimes carries a page-chrome title ("Product Comparison" on every OpenCart product page of
    one theme). The page's own heading names the product."""
    if name and not _CHROME_TITLE.match(name): return name
    og = _meta(soup, "og:title")
    if og and not _CHROME_TITLE.match(htmlmod.unescape(og)): return htmlmod.unescape(og).strip()
    h = soup.find("h1")
    sp = h.find_all("span") if h else []
    t = (sp[-1] if sp else h).get_text(" ", strip=True) if h else None
    return t if t and not _CHROME_TITLE.match(t) else None

def opencart_urls(site, cap=600):
    """OpenCart shops (index.php?route=product/product&product_id=N) have no usable sitemap: read the category listings,
    100 to a page, and keep the product pages."""
    base = f"{urlparse(site).scheme}://{urlparse(site).netloc}"
    try: home = S.get(base + "/").text
    except Exception: return []
    if "route=product/" not in home and "route=common/home" not in home: return []
    ids = {}
    def take(html):
        for pid in re.findall(r"route=product/product(?:&amp;|&)(?:path=[\d_]+(?:&amp;|&))?product_id=(\d+)", html): ids.setdefault(pid, None)
    cats = sorted(set(re.findall(r"route=product/category(?:&amp;|&)path=([\d_]+)", home)))[:25]
    pages = [f"{base}/index.php?route=product/catalog&limit=100"] + [f"{base}/index.php?route=product/category&path={c}&limit=100" for c in cats]
    for p in pages:
        n = 1
        while n <= 12:
            try: h = S.get(p + (f"&page={n}" if n > 1 else "")).text
            except Exception: break
            before = len(ids); take(h)
            if len(ids) == before or f"page={n + 1}" not in h: break
            n += 1
    return [f"{base}/index.php?route=product/product&product_id={i}" for i in list(ids)[:cap]]

def shopware_page(soup):
    """Shopware shops name the kind of page in the body's class: "detail" is a product, "listing" a category. Their categories
    call themselves og:type "product" too, so Limes' menu pages (Diver, Klassik, Pilot...) were listed as watches (30 Dec 2026)."""
    m = re.search(r"\bis--ctl-([a-z]+)", " ".join((soup.body.get("class") if soup.body else None) or []))
    return m.group(1) if m else None

def product_from_page(url, html):
    """Return a spec-bearing dict for a product page, or None if it isn't one."""
    soup = BeautifulSoup(html, "html.parser")
    shopware = shopware_page(soup)
    if shopware and shopware != "detail": return None
    own = soup.select_one(".product--description") if shopware else None
    # the product's own description: the rest of the page is menus and a slider of other products, whose specs are not this watch's
    if own and len(own.get_text(" ", strip=True)) >= 60: specs_html = f"<html><body>{own}</body></html>"
    else: specs_html = html
    prods = jsonld_products(html)
    variants, gallery = [], []
    if prods:
        d = prods[0]; name = d.get("name"); desc = d.get("description") or ""
        name = real_name(name, soup)
        price, cur, avail = _price(d.get("offers")); image = _image(d.get("image"))
        props = "\n".join(f"{p.get('name')}: {p.get('value')}" for p in (d.get("additionalProperty") or []) if isinstance(p, dict))
        variants, gallery = jsonld_variants(d, url), _images(d.get("image"), url)
    elif "product" in (_meta(soup, "og:type") or "").lower():
        name, desc, props, image = _meta(soup, "og:title"), _meta(soup, "og:description") or "", "", _meta(soup, "og:image")
        try: price = float(_meta(soup, "product:price:amount") or "")
        except ValueError: price = None
        cur, avail = _meta(soup, "product:price:currency"), ""
    else:
        # No structured data at all (Seiko: og:type "article", no JSON-LD). It's a product page
        # if its specification block holds watch dimensions.
        sp = S.parse_specs(S.spec_text(html))
        if not (sp["size"] or sp["thick"] or sp["l2l"]): return None
        name, desc, props, image, avail = _page_name(soup), "", "", _meta(soup, "og:image"), ""
        price, cur = _text_price(S.page_lines(html))
    if not name: return None
    if not image:                         # JSON-LD without a photo (Humbert-Droz), or no usable branch: og:image and friends
        image = _fallback_image(soup, name)
    image = _model_photo(url, soup, image)        # a banner in og:image, the watch's own photo named after its model code in the page
    if price is not None and 0 < price < 20: price = None
    if not price:                         # no structured price (or 0): look further, most reliable source first
        if "baltic-watches.com" in url:
            bp, bav = baltic_price(url, html)
            if bp: price, cur = bp, "EUR"; avail = "InStock" if bav else "OutOfStock" if bav is False else avail
        elif "breguet.com" in url:
            price, cur = breguet_price(url, html)
        if not price: price, cur2 = meta_price(html); cur = cur or cur2
        if not price: price, cur2 = datalayer_price(html); cur = cur or cur2
        if not price:
            lines = S.page_lines(html)
            price, cur2 = _text_price(lines[:150])
            if not price: price, cur2 = text_price_all(lines)
            cur = cur or cur2
        price = price or None
    en = S.english_of(url, html) if robots_ok(url) else None        # a page in another language: read its English twin first
    text = "\n".join([htmlmod.unescape(name), desc, props, S.spec_text(en) if en else "", S.spec_text(specs_html)])[:30000]
    text = htmlmod.unescape(re.sub(r"[ \t]+", " ", text))
    image = urljoin(url, image) if image else None
    if traits.says_notify_me(html) and len(variants) <= 1:      # "Notify me" on the page: out of stock
        avail = "OutOfStock"
        for v in variants: v["available"] = False
    meta = re.search(r'<meta[^>]+(?:name|property)="(?:og:)?description"[^>]+content="([^"]{10,600})"', html or "", re.I)
    prose = "\n".join([htmlmod.unescape(name), desc, htmlmod.unescape(meta.group(1)) if meta else ""])   # the product's own words, no menus
    return {"name": htmlmod.unescape(name).strip(), "price": price, "currency": cur, "available": _avail(avail),
            "image_url": image, "images": gallery or ([image] if image else []), "variants": variants, "text": text, "prose": prose, "desc": desc}

def wc_variants(base, p):
    """Variable WooCommerce products: one request per variation (capped) for its price, stock and photo."""
    out = []
    for v in (p.get("variations") or [])[:12]:
        attrs = [a.get("value") for a in v.get("attributes", []) if a.get("value")]
        price = avail = img = sku = None
        try:
            d = S.get(f"{base}/wp-json/wc/store/v1/products/{v['id']}").json()
            pr = d.get("prices") or {}
            if pr.get("price"): price = int(pr["price"]) / 10 ** int(pr.get("currency_minor_unit", 2))
            avail, img, sku = d.get("is_in_stock"), (d.get("images") or [{}])[0].get("src"), d.get("sku") or None
        except Exception: pass
        out.append({"name": " / ".join(attrs) or f"Option {v.get('id')}", "options": attrs, "sku": sku, "price": price,
                    "available": avail, "image_url": img})
    return out if len(out) > 1 else []

def wc_products_list(base):
    return [(d["url"], d) for d in wc_products(base) if d.get("url")]

def wc_products(base):
    """WooCommerce Store API; yields dicts shaped like product_from_page output."""
    page = 1
    while page <= 20:
        r = S.get(f"{base}/wp-json/wc/store/v1/products", params={"per_page": 100, "page": page})
        items = r.json()
        if not isinstance(items, list) or not items: return
        for p in items:
            pr = p.get("prices") or {}
            minor = int(pr.get("currency_minor_unit", 2))
            price = int(pr["price"]) / 10 ** minor if pr.get("price") else None
            attrs = "\n".join(f"{a.get('name')}: {', '.join(t.get('name', '') for t in a.get('terms', []))}" for a in p.get("attributes", []))
            imgs = [i.get("src") for i in p.get("images", []) if i.get("src")]
            yield {"name": htmlmod.unescape(p.get("name", "")), "url": p.get("permalink"), "price": price, "currency": pr.get("currency_code"),
                   "available": p.get("is_in_stock"), "image_url": imgs[0] if imgs else None, "images": imgs[:S.MAX_GALLERY],
                   "variants": wc_variants(base, p),
                   "text": "\n".join([p.get("name", ""), BeautifulSoup(p.get("short_description", "") + p.get("description", ""), "html.parser").get_text("\n"), attrs]),
                   "desc": p.get("short_description", "") + p.get("description", "")}
        page += 1

def _record(brand, url, d, country=None):
    specs = S.parse_specs(d["text"], d["name"])
    if specs.get("size") is None and d.get("prose"): specs["size"] = S.free_size(d["prose"])
    variants = d.get("variants") or []
    primary = d.get("image_url") or next((v["image_url"] for v in variants if v.get("image_url")), None)
    return S.enrich_record({"brand": brand, "name": d["name"], "url": url, "price": d["price"], "available": d["available"],
            "currency": d["currency"], "us_verified": d["currency"] == "USD", "image_url": primary,
            "images": [{"url": u, "alt": None} for u in (d.get("images") or [])][:S.MAX_GALLERY], "variants": variants,
            "option_names": [], "spec_source": "page", "source": "generic", "country": country, **specs,
            **({"blurb": b} if (b := S.blurb(S.text_of(d.get("desc")), d["name"])) else {})})

class Reseller(Exception):
    """The store sells other watch brands: not a brand's own shop."""

def shopify_json(base, own=""):
    """Some Shopify shops have a theme that never mentions Shopify, so the registry calls them
    custom. Their /products.json is still there."""
    out = []
    products = list(itertools.islice(S.shopify_products(base), 1000))
    resold = S.aggregator_vendors(products, own=own)
    if resold: raise Reseller(resold)
    for p in products:
        if not (S.is_watch(p) or S.is_watch_candidate(p)): continue
        rec = S.to_record("", base, p)
        out.append((rec["url"], {"name": rec["name"], "price": rec["price"], "currency": None,
                                 "available": rec["available"], "image_url": rec["image_url"],
                                 "images": [i["url"] for i in rec["images"]], "variants": rec["variants"],
                                 "text": "\n".join([rec["name"], S.text_of(p.get("body_html"))]), "desc": p.get("body_html")}))
    return out

def squarespace_products(website):
    """Squarespace serves any page as JSON when you add ?format=json."""
    sep = "&" if "?" in website else "?"
    shelves = [website] + [f"{website.rstrip('/')}/{p}" for p in ("shop", "store", "watches")]
    out, seen = [], set()
    for shelf in shelves:
        try: data = S.get(f"{shelf}{sep}format=json").json()
        except Exception: continue
        for it in data.get("items") or []:
            sc = it.get("structuredContent") or {}
            if not sc.get("variants"): continue                      # not a product
            url = urljoin(website, it.get("fullUrl") or "")
            if not url or url in seen: continue
            seen.add(url)
            vs, prices = [], []
            for v in sc["variants"]:
                money = (v.get("priceMoney") or {})
                try: pr = float(money.get("value"))
                except (TypeError, ValueError): pr = None
                if pr is not None: prices.append(pr)
                opts = [str(x) for x in (v.get("attributes") or {}).values() if x]
                vs.append({"name": " / ".join(opts) or v.get("sku"), "options": opts, "sku": v.get("sku"),
                           "price": pr, "available": (v.get("qtyInStock") or 0) > 0 if v.get("unlimited") is not True else True,
                           "image_url": None})
            imgs = [i.get("assetUrl") for i in (it.get("items") or []) if i.get("assetUrl")] or \
                   ([it["assetUrl"]] if it.get("assetUrl") else [])
            body = BeautifulSoup((it.get("body") or "") + (it.get("excerpt") or ""), "html.parser").get_text("\n")
            out.append((url, {"name": htmlmod.unescape(it.get("title") or ""), "price": min(prices) if prices else None,
                              "currency": ((sc["variants"][0].get("priceMoney") or {}).get("currency")),
                              "available": any(v["available"] for v in vs) if vs else None,
                              "image_url": imgs[0] if imgs else None, "images": imgs[:S.MAX_GALLERY],
                              "variants": vs if len(vs) > 1 else [],
                              "text": "\n".join([it.get("title") or "", body])}))
        if out: break
    return out

def address_variants(website):
    """The registry address first, then the same site with the locale path dropped, with/without www, and over http."""
    pu = urlparse(website if "//" in website else "https://" + website)
    host = pu.netloc
    alt = host[4:] if host.startswith("www.") else "www." + host
    out = [website, f"{pu.scheme}://{host}"]
    out += [f"https://{alt}", f"https://{host}", f"http://{host}", f"http://{alt}"]
    return list(dict.fromkeys(u.rstrip("/") or u for u in out))

def working_address(website):
    """Return the first address variant that answers with a normal page, or the original when none does.
    Fixes registry entries with a wrong locale path, a missing/extra www or an http-only site."""
    for u in address_variants(website):
        try:
            r = S.SESSION.get(u, timeout=15, allow_redirects=True)
            if r.status_code < 400: return r.url if urlparse(r.url).netloc else u
        except Exception: continue
    return website

_OVERRIDES = {}

def brand_override(name):
    """Settings for one brand from scrape_overrides.json (keys are lower-case brand names): "max_pages" raises the number
    of product pages read for a brand with a big sitemap, "spread" picks them evenly across the brand's collections."""
    if not _OVERRIDES:
        try: _OVERRIDES.update({k.lower(): v for k, v in json.loads(pathlib.Path(__file__).with_name("scrape_overrides.json").read_text()).items()})
        except (OSError, ValueError, AttributeError): _OVERRIDES["_"] = {}
    return _OVERRIDES.get((name or "").lower()) or {}

def spread_urls(urls, cap):
    """At most `cap` urls, the same ones on every run: grouped by parent path (a collection), each group in alphabetical
    order, taken in turn so every collection is represented. The sitemap's own order changes from day to day."""
    groups = {}
    for u in sorted(set(urls)): groups.setdefault(u.rsplit("/", 1)[0], []).append(u)
    out, rows = [], [groups[k] for k in sorted(groups)]
    for i in range(max((len(g) for g in rows), default=0)):
        for g in rows:
            if i < len(g): out.append(g[i])
            if len(out) >= cap: return out
    return out

def _pick(cands, max_pages, spread):
    return spread_urls(cands, max_pages) if spread else cands[:max_pages]

BROWSER = False   # set by scraper.py --browser: sites the plain reader cannot read go to the headless browser

def _needs_browser(label, name, website, outdir, skipped, images, max_pages, limit, known, country, seeds, why):
    """The plain reader found nothing. With --browser, try the headless browser; otherwise record why and stop."""
    if not BROWSER:
        skipped.append(why); return []
    import browser_adapter
    S.log(f"{label}: plain reader found nothing, trying the headless browser")
    return browser_adapter.scrape_browser(label, name, website, outdir, skipped, images, max_pages, limit, known, country, seeds=seeds, plain_reason=why)

def finish_generic(label, name, found, from_feed, outdir, skipped, images, limit, known, country):
    """Turn the (url, page-data) pairs found by any reader (feed, plain pages or the headless browser) into saved records."""
    resold = S.other_brands_in([d["name"] for _, d in found], label)
    if len(resold) >= 4:
        skipped.append(f"{label}: reseller/aggregator, skipped on purpose (titles mention other brands: {', '.join(sorted(resold)[:6])})")
        S.log(f"{label}: sells other brands' watches ({', '.join(sorted(resold)[:4])}...), skipping")
        return []
    out, seen = [], set()
    for u, d in found:
        if limit and len(out) >= limit: break
        if len(out) >= S.MAX_PER_BRAND or S.out_of_time(): break
        if S.SKIP_WORDS.search(d["name"]) and not re.search("watch", d["name"], re.I): continue
        rec = _record(name, u, d, country)
        flagged = bool(nonwatch.reason(rec))                       # strap, part, merchandise: kept for admin review
        # A shop's own product feed lists what it sells, so a watch is kept even when it publishes no case size
        # (its size stays "Unknown"). A page found by crawling needs evidence that it is a watch.
        if not flagged and not from_feed and not S.has_watch_evidence(rec): continue
        if not flagged and from_feed and not (S.has_watch_evidence(rec) or S.is_watch({"title": d["name"]}) or S.is_watch_candidate({"title": d["name"]})): continue
        key = (re.sub(r"\W+", "", rec["name"]).lower(), rec["size"], rec["thick"])
        if key in seen: continue                                   # same product at another URL
        seen.add(key)
        if (known or {}).get(u) is not None:                       # --resume: already saved
            out.append(known[u]); continue
        S.log(f"{label}: saving {d['name'][:50]}")
        if images: S.download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
    if not out: skipped.append(f"{label}: products found but no watch specs parsed")
    return out

def scrape_generic(label, name, website, outdir, skipped, images=True, max_pages=150, limit=None, known=None, country=None):
    ov = brand_override(name or label)
    max_pages, spread = max(max_pages, int(ov.get("max_pages") or 0)), bool(ov.get("spread"))
    website = working_address(website)
    base = f"{urlparse(website).scheme}://{urlparse(website).netloc}"
    found, from_feed = [], False
    for step, fn in (("Shopify feed", lambda: shopify_json(base, own=name or label)),
                     ("WooCommerce API", lambda: wc_products_list(base)),
                     ("Squarespace JSON", lambda: squarespace_products(website))):
        try: found = fn()
        except Reseller as e:
            skipped.append(f"{label}: reseller/aggregator, skipped on purpose (sells other brands: {', '.join(list(e.args[0])[:6])})")
            S.log(f"{label}: sells other brands' watches, skipping"); return []
        except Exception: found = []
        if found:
            from_feed = True
            S.log(f"{label}: read {len(found)} products from its {step}")
            break
    if limit: found = found[: limit * 4]
    if not found:  # 2. sitemap + product pages
        cands = _pick(opencart_urls(website), max_pages, spread)
        cands = cands or _pick(product_urls(sitemap_urls(website), website), max_pages, spread)
        if not cands:                      # 3. no usable sitemap: follow the shop's own links
            S.log(f"{label}: no usable sitemap, following the site's own links instead")
            cands = _pick(product_urls(crawl_for_products(website), website), max_pages, spread)
        if not cands:
            return _needs_browser(label, name, website, outdir, skipped, images, max_pages, limit, known, country, [],
                                  f"{label}: no product pages found in its sitemap or its links (needs a browser adapter)")
        misses = 0
        S.log(f"{label}: {len(cands)} candidate product pages")
        for n, u in enumerate(cands, 1):
            if limit and len(found) >= limit * 3: break      # sample mode: enough candidates
            if not robots_ok(u): continue
            if n % 5 == 1: S.log(f"{label}: reading page {n}/{len(cands)}, {len(found)} products so far")
            try: d = product_from_page(u, S.get(u).text)
            except Exception: d = None
            if d: found.append((u, d)); misses = 0
            else:
                misses += 1
                if not found and misses >= 8:
                    return _needs_browser(label, name, website, outdir, skipped, images, max_pages, limit, known, country, cands,
                                          f"{label}: pages carry no product data (JavaScript-rendered, needs a browser adapter)")
    sk = []
    out = finish_generic(label, name, found, from_feed, outdir, sk, images, limit, known, country)
    if out or from_feed or not BROWSER:
        skipped.extend(sk); return out
    # Pages were found but yielded no watches: their specs may only appear after JavaScript runs. Try the browser,
    # and keep the plain reader's verdict only if the browser has nothing either.
    seeds = [u for u, _ in found]
    got = _needs_browser(label, name, website, outdir, skipped, images, max_pages, limit, known, country, seeds, sk[0] if sk else f"{label}: no watches")
    if not got and not any(x.startswith(label + ":") for x in skipped): skipped.extend(sk)
    return got
