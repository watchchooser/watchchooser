import json
import discover_brands as D
import scraper as S


def test_extract_links_keeps_outside_brand_sites_only():
    html = """<a href="https://www.merkurstore.example/">Merkur</a>
              <a href="https://instagram.com/merkur">IG</a>
              <a href="https://go.redirectingat.com/?id=1&url=https%3A%2F%2Fbrandx.example%2Fshop">Brand X</a>
              <a href="/brands/abc">internal</a><a href="https://sub.mag.example/x">sub</a>"""
    outside, inside = D.extract_links(html, "https://mag.example/list")
    assert outside == {"merkurstore.example": "Merkur", "brandx.example": "Brand X"}
    assert "https://mag.example/brands/abc" in inside


def test_read_sources(tmp_path):
    p = tmp_path / "s.txt"
    p.write_text("# c\nhttps://a.example/list\n\nhttps://b.example/brands  follow=/brands/ max=50  # dir\n")
    a, b = D.read_sources(p)
    assert a["url"] == "https://a.example/list" and a["follow"] is None and a["pages"] == "20"
    assert b["url"] == "https://b.example/brands" and b["follow"] == "/brands/" and b["max"] == "50"


def test_one_level_under():
    assert D.one_level_under("https://w.example/discover/brands/zelos/", "/discover/brands/")
    assert not D.one_level_under("https://w.example/discover/brands/zelos/mako/", "/discover/brands/")
    assert not D.one_level_under("https://w.example/discover/brands/", "/discover/brands/")
    assert not D.one_level_under("https://w.example/brands/zelos/", "/discover/brands/")


def test_slug_brand():
    known = ["christopher-ward", "seiko"]
    assert D.slug_brand("https://wc.example/u/collection/christopher-ward-c63-12345", known) == "christopher-ward"
    assert D.slug_brand("https://wc.example/u/collection/seiko-seahorse-1413600", known) == "seiko"
    assert D.slug_brand("https://wc.example/u/collection/baltany-retro-diver-3-1459140", known) == "baltany"
    assert D.slug_brand("https://wc.example/u/collection/my-grail-77", known) is None


def test_harvest_names_follow_slugs_and_more(monkeypatch):
    pages = {
        "https://tt.example/brands/": '<a href="/brand/zelos/">Zelos</a><a href="/brand/newco/">NewCo</a><a href="/brand/x/y/">deep</a>',
        "https://wp.example/top/": '<a href="/discover/brands/zelos/">Zelos</a><a href="/discover/brands/zelos/mako/">Mako</a>',
        "https://wp.example/discover/brands/zelos/": '<a href="https://zeloswatches.com/">Zelos Website</a><a href="https://ebay.com/x">eBay</a>',
        "https://wc.example/collections": '<a href="/u/collection/baltany-a-1">a</a><a href="/u/collection/baltany-b-2">b</a><a href="/collections?page=2">more</a>',
        "https://wc.example/collections?page=2": '<a href="/v/collection/baltany-c-3">c</a><a href="/v/collection/seiko-skx-4">d</a>',
    }
    monkeypatch.setattr(D, "read", lambda u: pages.get(u, ""))
    srcs = [{**D.OPTS, "url": "https://tt.example/brands/", "names": "/brand/"},
            {**D.OPTS, "url": "https://wp.example/top/", "follow": "/discover/brands/"},
            {**D.OPTS, "url": "https://wc.example/collections", "slugnames": "/collection/", "more": "page=", "min": "3"}]
    sites, names = D.harvest(srcs, ["seiko"])
    assert set(sites) == {"zeloswatches.com"}
    assert set(names) == {"Zelos", "NewCo", "Baltany"}            # seiko seen once only, below min=3
    assert names["Baltany"]["count"] == 3


def test_check_name_accepts_only_a_matching_watch_site(monkeypatch):
    monkeypatch.setattr(D.socket, "getaddrinfo", lambda h, p: [] if h in ("baltanywatches.com", "baltany.com") else (_ for _ in ()).throw(OSError()))
    rows = {"baltanywatches.com": {"verdict": "not-watches", "name": "Parked", "website": "https://baltanywatches.com", "note": ""},
            "baltany.com": {"verdict": "likely-brand", "name": "Baltany Official", "website": "https://baltany.com", "note": ""}}
    monkeypatch.setattr(D, "check", lambda h, anchor="": dict(rows[h]))
    r = D.check_name("Baltany")
    assert r["verdict"] == "likely-brand" and r["website"] == "https://baltany.com" and "guessed" in r["note"]
    monkeypatch.setattr(D.socket, "getaddrinfo", lambda h, p: (_ for _ in ()).throw(OSError()))
    assert D.check_name("Nowhere Co")["verdict"] == "name-only"


def _site(monkeypatch, products=None, home="<title>Brand Co | Watches</title>"):
    class R:
        def __init__(s, d=None, text="", url=""): s.d, s.text, s.url = d, text, url
        def json(s):
            if s.d is None: raise ValueError("not json")
            return s.d
    def fake_get(url, **kw):
        if url.endswith("/products.json"): return R(products)
        return R(text=home, url=url)
    monkeypatch.setattr(S, "get", fake_get)


def _p(vendor, i, title="Automatic Watch 40mm"):
    return {"title": f"{title} {i}", "vendor": vendor, "product_type": "Watch", "body_html": ""}


def test_check_single_vendor_store_is_likely_brand(monkeypatch):
    _site(monkeypatch, {"products": [_p("Brand Co", i) for i in range(5)]})
    r = D.check("brand.example")
    assert r["verdict"] == "likely-brand" and r["watches"] == 5 and r["name"] == "Brand Co" and r["vendor"] == "Brand Co"


def test_check_multi_vendor_store_is_reseller(monkeypatch):
    _site(monkeypatch, {"products": [_p(v, i) for v in ("Seiko", "Orient", "Citizen") for i in range(3)]})
    assert D.check("shop.example")["verdict"] == "reseller"


def test_check_no_watches(monkeypatch):
    _site(monkeypatch, {"products": [_p("X", i, title="Leather Strap") for i in range(3)]})
    assert D.check("straps.example")["verdict"] == "not-watches"


def test_check_non_shopify_goes_to_review(monkeypatch):
    _site(monkeypatch, None, home="<title>Atelier</title><p>Our automatic watches have sapphire crystal and a Swiss movement.</p>")
    r = D.check("atelier.example")
    assert r["verdict"] == "review" and "not Shopify" in r["note"]


def test_known_hosts_reads_registry(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "brands.json").write_text(json.dumps([{"site": "https://www.a.example/us", "website": "https://a.example", "base": None}]))
    (tmp_path / "brands_extra.json").write_text(json.dumps([{"site": "https://watchmerkur.com"}]))
    assert D.known_hosts() == {"a.example", "watchmerkur.com"}


def test_sitemap_locs_are_links():
    xml = '<?xml version="1.0"?><urlset xmlns="x"><url><loc>https://wp.example/discover/brands/zelos/</loc></url><url><loc>https://other.example/a</loc></url></urlset>'
    assert D.own_links(xml, "https://wp.example/brands-sitemap.xml") == [("https://wp.example/discover/brands/zelos/", "")]


def test_check_survives_non_shopify_json(monkeypatch):
    class R:
        def __init__(s, d=None, text="", url=""): s.d, s.text, s.url = d, text, url
        def json(s): return s.d
    monkeypatch.setattr(S, "get", lambda url, **kw: R(["not", "shopify"]) if url.endswith("/products.json") else R(text="<title>Odd</title> automatic watches movement sapphire", url=url))
    assert D.check("odd.example")["verdict"] == "review"
    assert D.safe(lambda k: 1 / 0, "boom.example")["verdict"] == "unreachable"


def test_skipped_names_are_never_suggested(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "skip_brands.txt").write_text("# c\nPagani Design\nFossil\n")
    s = D.skipped_names()
    assert D.is_skipped("Pagani Design Official Store", s) and D.is_skipped("FOSSIL", s)
    assert not D.is_skipped("Farer", s) and not D.is_skipped("Fossilized Co", s)
    assert not D.is_skipped("Winnerl", {D.words("Winner")}) and D.is_skipped("WINNER Watches", {D.words("Winner")})
    assert D.is_skipped("PaganiDesign", s)


def test_brands_we_already_have_are_not_suggested_again():
    keys = {D.brand_key(n) for n in ("Farer", "Swan and Edgar Watches", "Massena LAB", "Weiss Watch Company", "RZE Watches")}
    hosts = {"usd.farer.com", "rzewatches.com"}
    for name, site in (("Farer", "https://farer.com"), ("Swan & Edgar", "https://swanedgarwatches.com"),
                       ("Massena LAB", "https://massenalab.com"), ("Weisswatches", "https://www.weisswatches.com"),
                       ("Redirected", "https://www.rzewatches.com")):
        assert D.in_registry({"name": name, "website": site}, hosts, keys), name
    assert not D.in_registry({"name": "Herbelin", "website": "https://herbelin.com"}, hosts, keys)
    assert not D.in_registry({"name": "Singer", "website": "https://singer.com"}, hosts, {D.brand_key("MeisterSinger")})
