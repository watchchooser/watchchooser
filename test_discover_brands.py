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
    p.write_text("# c\nhttps://a.example/list\n\nhttps://b.example/brands  follow=/brands/  # dir\n")
    assert D.read_sources(p) == [("https://a.example/list", None), ("https://b.example/brands", "/brands/")]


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
