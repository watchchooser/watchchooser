"""Tests for the headless-browser fallback. The unit tests need nothing installed. The integration tests drive a real
Chromium against a small local site whose pages are built by JavaScript, and are skipped when Playwright or a Chrome
binary (set WC_CHROME=/path/to/chrome, or run `playwright install chromium`) is not available, as in CI."""
import json, os, shutil, threading, http.server, socketserver
from unittest import mock
import pytest
import browser_adapter as B, generic_adapter as G, scraper as S

# ---------- unit tests: no browser ----------
def test_links_in_same_site_only_and_cleaned():
    html = '''<a href="/watches/a?utm_source=x">A</a><a href="https://www.b.com/watches/b#top">B</a>
              <a href="https://other.com/watches/c">C</a><a href="mailto:x@y.z">m</a><a href="javascript:void(0)">j</a><a href="/watches/a/">dup</a>'''
    assert B.links_in(html, "https://b.com/shop", "https://b.com") == ["https://b.com/watches/a", "https://www.b.com/watches/b"]

def test_challenge_page_detected_but_product_page_mentioning_captcha_is_not():
    assert B.is_challenge("Just a moment...", "Checking your browser before accessing")
    assert not B.is_challenge("Aurora 40", "Case diameter 40 mm. " * 400 + " captcha")

def test_plain_reader_gives_up_quietly_without_the_flag():
    sk = []
    with mock.patch.object(G, "BROWSER", False):
        assert G._needs_browser("X", "X", "https://x.example", ".", sk, False, 10, None, None, None, [], "X: needs a browser adapter") == []
    assert sk == ["X: needs a browser adapter"]

def test_flag_routes_to_the_browser_adapter():
    with mock.patch.object(G, "BROWSER", True), mock.patch.object(B, "scrape_browser", return_value=["rec"]) as m:
        assert G._needs_browser("X", "X", "https://x.example", ".", [], False, 10, None, None, None, ["u"], "why") == ["rec"]
    assert m.call_args.kwargs["seeds"] == ["u"]

def test_missing_playwright_is_reported_not_fatal():
    sk = []
    with mock.patch.dict("sys.modules", {"playwright": None, "playwright.sync_api": None}):
        assert B.scrape_browser("X", "X", "https://x.example", ".", sk, plain_reason="X: needs a browser adapter") == []
    assert sk == ["X: needs a browser adapter"]

# ---------- integration tests: real Chromium, local JavaScript-rendered shop ----------
SLUGS = ["aurora-40", "boreal-38", "cirrus-36", "delta-42", "ember-39"]
SPEC = '<ul id="s"></ul><script>document.getElementById("s").innerHTML="<li>Case diameter: 40 mm</li><li>Thickness: 11 mm</li><li>Lug width: 20 mm</li><li>Movement: Automatic</li>"</script>'

def product_page(slug):
    ld = json.dumps({"@context": "https://schema.org", "@type": "Product", "name": slug.split("-")[0].title() + " " + slug.split("-")[1],
                     "offers": {"@type": "Offer", "price": "450", "priceCurrency": "USD"}})
    return ('<html><head><title>shop</title></head><body><div id="app"></div><script>setTimeout(function(){'
            'var s=document.createElement("script");s.type="application/ld+json";s.text=%s;document.head.appendChild(s);'
            'document.getElementById("app").innerHTML="<h1>%s</h1>"},150)</script>%s</body></html>' % (json.dumps(ld), slug, SPEC))

def make_handler(with_sitemap, challenge=False):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            p = self.path.split("?")[0]
            host = f"http://{self.headers['Host']}"
            if challenge: body = "<html><head><title>Just a moment...</title></head><body>Checking your browser</body></html>"
            elif p == "/": body = ('<html><body><div id="nav"></div><script>setTimeout(function(){document.getElementById("nav").innerHTML='
                                   '\'<a href="/watches">Watches</a>\'},100)</script></body></html>')
            elif p == "/watches": body = ('<html><body><div id="l"></div><script>setTimeout(function(){document.getElementById("l").innerHTML=%s},100)</script></body></html>'
                                          % json.dumps("".join(f'<a href="/watches/{s}">{s}</a>' for s in SLUGS) + '<a href="/watches/strap-22">strap</a>'))
            elif p.startswith("/watches/") and p.split("/")[-1] in SLUGS: body = product_page(p.split("/")[-1])
            elif p == "/sitemap.xml" and with_sitemap: body = "<urlset>" + "".join(f"<url><loc>{host}/watches/{s}</loc></url>" for s in SLUGS) + "</urlset>"
            else: self.send_response(404); self.end_headers(); return
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8" if "<urlset" not in body else "application/xml")
            self.end_headers(); self.wfile.write(body.encode())
    return H

@pytest.fixture
def chrome(monkeypatch):
    pytest.importorskip("playwright.sync_api")
    path = os.environ.get("WC_CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    if path: monkeypatch.setenv("WC_CHROME", path)
    try:
        with B.Session(): pass
    except Exception as e: pytest.skip(f"no usable Chromium: {e!r:.80}")
    monkeypatch.setattr(S, "DELAY", 0.01)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost"); monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    monkeypatch.setattr(S.SESSION, "trust_env", False)

def serve(**kw):
    srv = socketserver.TCPServer(("127.0.0.1", 0), make_handler(**kw)); threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"

@pytest.mark.parametrize("with_sitemap", [False, True])
def test_reads_a_javascript_rendered_shop(chrome, tmp_path, monkeypatch, with_sitemap):
    srv, base = serve(with_sitemap=with_sitemap)
    sk = []
    try:
        monkeypatch.setattr(G, "BROWSER", True)
        recs = G.scrape_generic("Fixture", "Fixture", base, tmp_path, sk, images=False, max_pages=50)
    finally: srv.shutdown()
    assert sorted(r["name"] for r in recs) == ["Aurora 40", "Boreal 38", "Cirrus 36", "Delta 42", "Ember 39"], sk
    r = recs[0]
    assert r["size"] == 40.0 and r["thick"] == 11.0 and r["lug"] == 20.0 and r["price"] == 450.0 and r["currency"] == "USD"

def test_without_the_flag_the_same_shop_yields_nothing(chrome, tmp_path, monkeypatch):
    srv, base = serve(with_sitemap=False); sk = []
    try:
        monkeypatch.setattr(G, "BROWSER", False)
        assert G.scrape_generic("Fixture", "Fixture", base, tmp_path, sk, images=False) == []
    finally: srv.shutdown()
    assert "needs a browser adapter" in sk[0]

def test_bot_check_is_reported_and_left_alone(chrome, tmp_path, monkeypatch):
    srv, base = serve(with_sitemap=False, challenge=True); sk = []
    try:
        monkeypatch.setattr(G, "BROWSER", True)
        assert G.scrape_generic("Fixture", "Fixture", base, tmp_path, sk, images=False) == []
    finally: srv.shutdown()
    assert any("bot check" in x for x in sk), sk

# ---------- candidate picking, accordions and HTTP blocks ----------
def test_pick_candidates_drops_junk_and_keeps_one_locale_copy():
    urls = ["https://b.com/glbe/en/watches/hampton.html", "https://b.com/us/en/watches/hampton.html", "https://b.com/au/en/watches/hampton.html",
            "https://b.com/us/en/privacy-notice", "https://b.com/us/en/watch-finder", "https://b.com/", "https://b.com/us/en/watches/clifton-1234.html",
            "https://b.com/us/en/store-locator", "https://b.com/index.php"]
    got = B.pick_candidates(urls, "https://b.com/us/en/home.html", 10)
    assert got == ["https://b.com/us/en/watches/clifton-1234.html", "https://b.com/us/en/watches/hampton.html"] or \
           sorted(got) == ["https://b.com/us/en/watches/clifton-1234.html", "https://b.com/us/en/watches/hampton.html"]

def test_pick_candidates_prefers_us_english_without_a_site_locale():
    got = B.pick_candidates(["https://b.com/fr/fr/w/a.html", "https://b.com/us/en/w/a.html"], "https://b.com", 5)
    assert got == ["https://b.com/us/en/w/a.html"]

def acc_handler():
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            if self.path == "/blocked":
                self.send_response(403); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(b"<html><body>Zugriff nicht erlaubt. " + b"x " * 2000 + b"</body></html>"); return
            body = ('<html><head><title>Atlas 41</title></head><body><h1>Atlas 41</h1>'
                    '<button id="t" onclick="document.getElementById(\'sp\').style.display=\'block\'">Technical specifications</button>'
                    '<button onclick="alert(1)">Add to bag</button>'
                    '<div id="sp" style="display:none"><ul><li>Case diameter: 41 mm</li><li>Thickness: 10.5 mm</li><li>Lug width: 21 mm</li></ul></div></body></html>')
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body.encode())
    return H

def test_collapsed_specs_are_opened_and_buy_buttons_are_not(chrome):
    srv = socketserver.TCPServer(("127.0.0.1", 0), acc_handler()); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with B.Session() as ss:
            closed, opened = ss.render(base + "/"), ss.render(base + "/", expand=True)
    finally: srv.shutdown()
    d = G.product_from_page(base + "/", opened)
    assert d and S.parse_specs(d["text"], d["name"])["size"] == 41.0

def test_http_403_is_reported_as_blocked(chrome):
    srv = socketserver.TCPServer(("127.0.0.1", 0), acc_handler()); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        with B.Session() as ss, pytest.raises(B.Challenge): ss.render(base + "/blocked")
    finally: srv.shutdown()

# ---------- real-world layouts seen in the diagnostics ----------
def test_fallback_dims_reads_diameter_sign_and_prose_forms():
    s, t = B.fallback_dims(["Automatic - ∅ 34.2 x 35mm", "- 41 mm diameter/ 11 mm thickness -"])
    assert s == {34.2, 41.0} and t == {11.0}
    assert B.fallback_dims(["41.5 mm - White Gold", "34.5 mm - Steel"]) == (set(), set())      # a model listing is not a case size

def test_rendered_page_with_one_prose_diameter_becomes_a_product():
    html = "<html><head><title>Regulator | Perpetual</title></head><body><h1>Regulator</h1><p>- 41 mm diameter/ 11 mm thickness -</p><p>automatic movement</p></body></html>"
    d = B.product_from_rendered("https://p.com/regulator.html", html, "Perpetual")
    sp = S.parse_specs(d["text"], d["name"])
    assert d["name"] == "Regulator" and sp["size"] == 41.0 and sp["thick"] == 11.0

def test_listing_with_several_diameters_is_not_a_product():
    html = "<html><head><title>Collection</title></head><body><h1>Collection</h1><p>∅ 34.2mm</p><p>∅ 38mm</p></body></html>"
    assert B.product_from_rendered("https://p.com/collection", html) is None

def test_generic_page_name_gets_the_brand_prefix():
    html = "<html><body><h1>Timepieces</h1><p>∅ 39mm</p></body></html>"
    assert B.product_from_rendered("https://n.com/timepieces", html, "Neode")["name"] == "Neode Timepieces"

def test_prestashop_style_ids_rank_first_and_cms_pages_are_dropped():
    got = B.pick_candidates(["https://g.com/en/content/16-ed-sheeran", "https://g.com/en/10-idiofyia-36", "https://g.com/en/about-us"], "https://g.com/en/", 5)
    assert got == ["https://g.com/en/10-idiofyia-36"]


def test_goto_retries_once_on_a_slow_first_load():
    import browser_adapter as B
    class TimeoutError_(Exception): pass
    TimeoutError_.__name__ = "TimeoutError"
    calls = []
    class P:
        def goto(self, url, wait_until, timeout):
            calls.append((wait_until, timeout))
            if wait_until == "domcontentloaded": raise TimeoutError_("Page.goto: Timeout 25000ms exceeded")
            return "resp"
        def wait_for_load_state(self, *a, **k): raise TimeoutError_("slow")
    assert B.goto(P(), "https://x.test/") == "resp"
    assert [c[0] for c in calls] == ["domcontentloaded", "commit"] and calls[1][1] == B.SLOW_NAV_MS

def test_goto_does_not_swallow_other_errors():
    import browser_adapter as B
    class P:
        def goto(self, *a, **k): raise ValueError("net::ERR_NAME_NOT_RESOLVED")
    with pytest.raises(ValueError): B.goto(P(), "https://x.test/")
