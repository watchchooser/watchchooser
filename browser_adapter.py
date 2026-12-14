"""Headless-browser reader for sites whose watch pages only exist after JavaScript runs.

It is a fallback, not a replacement: generic_adapter.scrape_generic() tries the cheap readers first (Shopify feed,
WooCommerce API, Squarespace JSON, sitemap + plain pages). Only when those find nothing, and scraper.py was started
with --browser, does a brand come here. The browser:
  1. opens the home page and the shop/collection pages the site links to, scrolls them so lazy lists load,
     and collects every link from the *rendered* page (menus built by JavaScript are invisible to the plain reader);
  2. picks the product-looking links with the same rules as the plain reader (generic_adapter.product_urls);
  3. opens each product page, waits for it to settle, and hands the rendered HTML to the same parser
     (generic_adapter.product_from_page), so specs, JSON-LD, prices and variants are read exactly as elsewhere;
  4. hands the (url, data) pairs to generic_adapter.finish_generic(), which applies the usual watch checks.

Rules it keeps:
  * same politeness as the rest of the scraper: honours robots.txt and S.DELAY between pages on one host, and
    identifies itself with the scraper's own User-Agent (it does not pretend to be a person's browser);
  * a bot check or CAPTCHA ("Just a moment...", "verify you are human") is reported and left alone, never bypassed;
  * images, fonts and media are not downloaded by the browser (photos are saved later by the normal image code);
  * at most SLOTS browsers run at once per process, one page budget and one time budget per brand.

Playwright is imported only here, so the rest of the scraper and the test suite run without it.
"""
import os, re, threading, time
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import scraper as S
import generic_adapter as G

SLOTS = threading.BoundedSemaphore(int(os.environ.get("WC_BROWSER_SLOTS", "3")))   # browsers open at once in this process
SLOW_NAV_MS = 60000           # the one retry for a page that did not answer in time
NAV_TIMEOUT_MS = 25000        # one page load
SETTLE_MS = 6000              # extra wait for network activity to die down after the page has loaded
MAX_PAGES = 120               # product pages rendered per brand
SHELF_PAGES = 8               # shop/collection pages opened to find product links
MISS_LIMIT = 20               # give up on a brand after this many pages in a row with no product data
BRAND_SECONDS = 600           # time budget per brand
CHALLENGE = re.compile(r"just a moment|verify (?:that )?you are (?:a )?human|checking your browser|attention required|"
                       r"are you a robot|captcha|access denied|request blocked", re.I)
SHELF = re.compile(r"/(shop|store|collections?|products?|catalog(?:ue)?|watches|timepieces?|models?|all-watches|our-watches)(?:/|$|\?)", re.I)


class Challenge(Exception):
    """The site refused to serve the page to a robot: a bot check or CAPTCHA page, or HTTP 401/403/429. Never bypassed."""

BLOCK_STATUS = (401, 403, 429)
OPENERS = re.compile(r"\b(technical|tech\.?)?\s*(specification|specs?|details?|characteristics|features|dimensions|case|movement|caliber|calibre|information)\b", re.I)
NOT_OPENERS = re.compile(r"add to|buy|cart|bag|basket|checkout|subscribe|newsletter|cookie|accept|reject|login|log in|sign|share|wishlist|favou?rite|compare|find a|store|boutique|contact|book", re.I)


def _same_host(a, b):
    h = lambda u: urlparse(u).netloc.lower().removeprefix("www.")
    return h(a) == h(b)


def links_in(html, page_url, website):
    """Unique same-site links on a rendered page, fragments and tracking queries removed."""
    out = []
    for a in BeautifulSoup(html or "", "html.parser").find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("mailto:", "tel:", "javascript:")): continue
        u = urljoin(page_url, href).split("#")[0]
        pu = urlparse(u)
        if not _same_host(u, website): continue
        u = pu._replace(query="").geturl().rstrip("/") or u      # ?utm_..., ?variant=... point at the same page
        out.append(u)
    return list(dict.fromkeys(out))


def is_challenge(title, body_text):
    """A bot-check page is short and says so; a long product page that merely mentions a captcha is not one."""
    return len(body_text or "") < 2500 and bool(CHALLENGE.search(f"{title or ''} {body_text or ''}"))


def goto(page, url):
    """Open a page. A slow site (Omega, Rado: the first request hangs for 25 s from a data centre) gets one more, longer try
    that only waits for the first response and then lets the page finish loading in its own time."""
    try:
        return page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
    except Exception as e:
        if "Timeout" not in type(e).__name__ and "Timeout" not in str(e)[:60]: raise
    resp = page.goto(url, wait_until="commit", timeout=SLOW_NAV_MS)
    try: page.wait_for_load_state("domcontentloaded", timeout=20000)
    except Exception: pass
    return resp


class Session:
    """One headless Chromium for one brand. Create and use it in the same thread (Playwright's sync API requires that)."""

    def __init__(self):
        self.pw = self.browser = self.ctx = None
        self.pages = 0
        self.opened = 0

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self.pw = sync_playwright().start()
        kw = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage"]}
        if os.environ.get("WC_CHROME"): kw["executable_path"] = os.environ["WC_CHROME"]     # local testing with an installed Chrome
        self.browser = self.pw.chromium.launch(**kw)
        self.ctx = self.browser.new_context(user_agent=S.UA["User-Agent"], locale="en-US", viewport={"width": 1366, "height": 900},
                                            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"})
        self.ctx.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font") else r.continue_())
        return self

    def __exit__(self, *exc):
        for closer in (lambda: self.ctx.close(), lambda: self.browser.close(), lambda: self.pw.stop()):
            try: closer()
            except Exception: pass

    def render(self, url, scrolls=4, expand=False):
        """The page's HTML after JavaScript has run. Raises Challenge when the site blocks robots.
        expand=True also opens collapsed specification sections (tabs, accordions, "Technical details" buttons)."""
        S._space_out(urlparse(url).netloc.lower(), S.DELAY)
        page = self.ctx.new_page()
        try:
            resp = goto(page, url)
            if resp is not None and resp.status in BLOCK_STATUS: raise Challenge(f"HTTP {resp.status} {url}")
            try: page.wait_for_load_state("networkidle", timeout=SETTLE_MS)
            except Exception: pass                                   # chatty pages never go idle; what has loaded is enough
            for _ in range(scrolls):                                 # lazy lists and infinite scroll
                page.mouse.wheel(0, 2500); page.wait_for_timeout(500)
            if expand: self.opened = expand_specs(page)
            html = page.content()
            body = page.inner_text("body") if page.query_selector("body") else ""
            if is_challenge(page.title(), body): raise Challenge(url)
            self.pages += 1
            return html
        finally:
            page.close()


_DIA = [re.compile(r"[\u2205\u00d8\u2300]\s*(\d{2}(?:[.,]\d)?)\s*(?:x\s*\d{1,2}(?:[.,]\d)?\s*)?mm", re.I),                 # "Automatic - ∅ 34.2 x 35mm"
        re.compile(r"(\d{2}(?:[.,]\d)?)\s*mm\s*(?:case\s*)?diameter", re.I)]                                                      # "41 mm diameter/ 11 mm thickness"
_THK = re.compile(r"(\d{1,2}(?:[.,]\d)?)\s*mm\s*(?:thick(?:ness)?|height)", re.I)
GENERIC_NAME = re.compile(r"^(?:time ?pieces?|watch(?:es)?|collections?|models?|shop|store|products?|our watches)$", re.I)


def fallback_dims(lines):
    """Case diameter (and thickness) written in ways the spec parser does not read, as sets of millimetre values."""
    sizes, thick = set(), set()
    for l in lines:
        for pat in _DIA:
            for m in pat.finditer(l):
                v = float(m.group(1).replace(",", "."))
                if 20 <= v <= 60: sizes.add(v)
        for m in _THK.finditer(l):
            v = float(m.group(1).replace(",", "."))
            if 2 <= v <= 25: thick.add(v)
    return sizes, thick


def product_from_rendered(url, html, brand=""):
    """generic_adapter.product_from_page(), plus a fallback for pages that state their case diameter in prose or with a
    diameter sign. The fallback only accepts a page that gives exactly one diameter, so listings of many watches are not
    mistaken for one product."""
    d = G.product_from_page(url, html)
    if d: return d
    if JUNK.search(urlparse(url).path or "/"): return None
    lines = S.page_lines(html)
    sizes, thick = fallback_dims(lines)
    if len(sizes) != 1: return None
    soup = BeautifulSoup(html, "html.parser")
    name = (soup.h1.get_text(" ", strip=True) if soup.h1 else "") or G._page_name(soup) or ""
    if not name: return None
    if GENERIC_NAME.match(name.strip()) and brand: name = f"{brand} {name.strip()}"
    price, cur = G._text_price(lines)
    image = G._meta(soup, "og:image")
    text = "\n".join([name, S.spec_text(html), f"Case diameter: {next(iter(sizes))} mm"] + ([f"Thickness: {next(iter(thick))} mm"] if len(thick) == 1 else []))
    return {"name": name, "price": price, "currency": cur, "available": None, "image_url": urljoin(url, image) if image else None,
            "images": [urljoin(url, image)] if image else [], "variants": [], "text": text, "prose": name}


def expand_specs(page, limit=8):
    """Click collapsed specification controls so their text is in the DOM. Only short, spec-looking labels are clicked;
    anything that smells like buying, sharing, cookies or accounts is skipped. Returns how many were opened."""
    n = 0
    try: els = page.query_selector_all("summary, button, [role=tab], [aria-expanded=false], [data-toggle], [data-bs-toggle]")
    except Exception: return 0
    for el in els:
        if n >= limit: break
        try:
            txt = (el.inner_text() or "").strip()
            if not txt or len(txt) > 40 or not OPENERS.search(txt) or NOT_OPENERS.search(txt) or not el.is_visible(): continue
            el.click(timeout=800); n += 1; page.wait_for_timeout(250)
        except Exception: continue
    return n


_LOCALE = re.compile(r"^/(?:[a-z]{2,4}(?:[-_][a-z]{2})?)(?:/[a-z]{2}(?:[-_][a-z]{2})?)?(?=/)", re.I)
JUNK = re.compile(r"(?:^|/)(?:content|home|index(?:\.\w+)?|privacy[\w-]*|cookie[\w-]*|terms[\w-]*|legal[\w-]*|imprint|impressum|contact[\w-]*|"
                  r"store-?locator|points?-of-sale|watch-?finder|finder|compare|wishlist|login|register[\w-]*|cart|checkout|news[\w-]*|press[\w-]*|"
                  r"stor(?:y|ies)|magazine|journal|craftsmanship|maison|about[\w-]*|careers?|boutiques?|services?|warranty|care|gift[\w-]*|"
                  r"gutschein[\w-]*|lieferung|videos?|media|dealers?|accessories|straps?|ambassadors?)(?:/|\.html?|$)", re.I)


def pick_candidates(urls, website, cap):
    """Product-page candidates from the links found: drop obvious non-product pages, keep one language/region copy of each
    page (the site's own, else US/English), and put product-looking pages (deeper URLs, model references) first."""
    own = _LOCALE.match(urlparse(website).path or "/")
    own = own.group(0).lower() if own else ""
    groups = {}
    for u in dict.fromkeys(urls):
        p = urlparse(u).path or "/"
        if p in ("", "/") or JUNK.search(p): continue
        m = _LOCALE.match(p)
        rest = p[m.end():] if m else p
        groups.setdefault(rest.lower(), []).append((u, (m.group(0).lower() if m else "")))
    out = []
    for rest, opts in groups.items():
        best = next((u for u, loc in opts if own and loc == own), None) or next((u for u, loc in opts if re.search(r"(^|/)(us|en)(?=/|$)", loc)), None) or opts[0][0]
        out.append(best)
    def score(u):
        p = urlparse(u).path
        return (-bool(re.search(r"/(product|products|model|models|watch|watches|p)/|\d{3,}|[a-z]\d{3,}", p, re.I)), -len([x for x in p.split("/") if x]))
    return sorted(out, key=score)[:cap]


def discover(sess, website, seeds, deadline):
    """Product-page candidates: the seeds the plain reader already had, plus links found on the rendered site."""
    found = list(seeds or [])
    home = sess.render(website)
    links = links_in(home, website, website)
    found += links
    shelves = [u for u in links if SHELF.search(u)][:SHELF_PAGES]
    for u in shelves:
        if time.time() > deadline or S.out_of_time(): break
        if not G.robots_ok(u): continue
        try: found += links_in(sess.render(u, scrolls=8), u, website)
        except Challenge: raise
        except Exception: continue
    allurls = list(dict.fromkeys(found))
    cands = pick_candidates(G.product_urls(allurls, website) or allurls, website, 400)
    return cands or [u for u in shelves if not JUNK.search(urlparse(u).path or "/")][:4]      # small brands: the collection page is the product page


def scrape_browser(label, name, website, outdir, skipped, images=True, max_pages=150, limit=None, known=None, country=None,
                   seeds=None, plain_reason=""):
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        skipped.append(plain_reason or f"{label}: needs a browser adapter"); S.log(f"{label}: Playwright is not installed, browser step skipped"); return []
    website = G.working_address(website)
    with SLOTS:                                                      # the wait for a free browser does not count against the brand
        deadline = time.time() + BRAND_SECONDS
        found = []
        try:
            with Session() as sess:
                cands = discover(sess, website, seeds, deadline)[: min(max_pages, MAX_PAGES)]
                if not cands:
                    skipped.append(f"{label}: even the rendered site shows no product links (needs a site-specific adapter)"); return []
                S.log(f"{label}: browser found {len(cands)} candidate product pages")
                misses = 0
                for n, u in enumerate(cands, 1):
                    if limit and len(found) >= limit * 3: break
                    if time.time() > deadline: skipped.append(f"{label}: NOTE browser stopped at page {n - 1}/{len(cands)} (time budget)"); break
                    if S.out_of_time() or not G.robots_ok(u): continue
                    if n % 5 == 1: S.log(f"{label}: browser reading page {n}/{len(cands)}, {len(found)} products so far")
                    try: d = product_from_rendered(u, sess.render(u, expand=True), label)
                    except Challenge: raise
                    except Exception: d = None
                    if d and re.search(r"home ?page|official web ?site", d["name"], re.I): d = None      # a home page that mentions case sizes is not a product
                    if d: found.append((u, d)); misses = 0
                    else:
                        misses += 1
                        if not found and misses >= MISS_LIMIT:
                            skipped.append(f"{label}: rendered pages still carry no product data (needs a site-specific adapter)"); return []
        except Challenge as e:
            skipped.append(f"{label}: blocked by the site (bot check, CAPTCHA or HTTP 403/429): {e}; left alone on purpose"); return []
        except Exception as e:
            skipped.append(f"{label}: browser failed ({e!r:.120})"); return []
    return G.finish_generic(label, name, found, False, outdir, skipped, images, limit, known, country)
