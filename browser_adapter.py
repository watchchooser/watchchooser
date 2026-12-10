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
NAV_TIMEOUT_MS = 25000        # one page load
SETTLE_MS = 6000              # extra wait for network activity to die down after the page has loaded
MAX_PAGES = 120               # product pages rendered per brand
SHELF_PAGES = 8               # shop/collection pages opened to find product links
BRAND_SECONDS = 600           # time budget per brand
CHALLENGE = re.compile(r"just a moment|verify (?:that )?you are (?:a )?human|checking your browser|attention required|"
                       r"are you a robot|captcha|access denied|request blocked", re.I)
SHELF = re.compile(r"/(shop|store|collections?|products?|catalog(?:ue)?|watches|timepieces?|models?|all-watches|our-watches)(?:/|$|\?)", re.I)


class Challenge(Exception):
    """The site answered with a bot check or CAPTCHA page."""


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


class Session:
    """One headless Chromium for one brand. Create and use it in the same thread (Playwright's sync API requires that)."""

    def __init__(self):
        self.pw = self.browser = self.ctx = None
        self.pages = 0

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

    def render(self, url, scrolls=4):
        """The page's HTML after JavaScript has run. Raises Challenge on a bot check."""
        S._space_out(urlparse(url).netloc.lower(), S.DELAY)
        page = self.ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
            try: page.wait_for_load_state("networkidle", timeout=SETTLE_MS)
            except Exception: pass                                   # chatty pages never go idle; what has loaded is enough
            for _ in range(scrolls):                                 # lazy lists and infinite scroll
                page.mouse.wheel(0, 2500); page.wait_for_timeout(500)
            html = page.content()
            body = page.inner_text("body") if page.query_selector("body") else ""
            if is_challenge(page.title(), body): raise Challenge(url)
            self.pages += 1
            return html
        finally:
            page.close()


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
    return G.product_urls(list(dict.fromkeys(found)), website)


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
                    try: d = G.product_from_page(u, sess.render(u))
                    except Challenge: raise
                    except Exception: d = None
                    if d: found.append((u, d)); misses = 0
                    else:
                        misses += 1
                        if not found and misses >= 8:
                            skipped.append(f"{label}: rendered pages still carry no product data (needs a site-specific adapter)"); return []
        except Challenge:
            skipped.append(f"{label}: blocked by a bot check or CAPTCHA; left alone on purpose"); return []
        except Exception as e:
            skipped.append(f"{label}: browser failed ({e!r:.120})"); return []
    return G.finish_generic(label, name, found, False, outdir, skipped, images, limit, known, country)
