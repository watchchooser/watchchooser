import json, gzip, re
from unittest import mock
import generic_adapter as G, scraper as S

PAGE = '''<html><head><meta property="og:type" content="product">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"WebSite","name":"x"},
{"@type":"Product","name":"Seamaster Diver 42mm","description":"Co-Axial automatic. 300m water resistance.",
 "image":["/img/sm.jpg"],"offers":{"@type":"Offer","price":"6,300.00","priceCurrency":"USD","availability":"https://schema.org/InStock"},
 "additionalProperty":[{"@type":"PropertyValue","name":"Lug width","value":"20 mm"}]}]}</script></head>
<body><h1>Seamaster</h1><ul><li>Case Size</li><li>Thickness : 13.5 mm</li><li>Diameter : 42.0 mm</li><li>Lug-to-lug : 49.6 mm</li></ul>
<script>var x="ignored 99mm"</script></body></html>'''
SITEMAP_INDEX = "<sitemapindex><sitemap><loc>https://b.com/blog-sitemap.xml</loc></sitemap><sitemap><loc>https://b.com/product-sitemap.xml</loc></sitemap></sitemapindex>"
PRODUCTS = "<urlset><url><loc>https://b.com/en-us/watches/seamaster</loc></url><url><loc>https://b.com/en-gb/watches/seamaster</loc></url><url><loc>https://b.com/en-us/blog/news</loc></url><url><loc>https://b.com/en-us/watches/strap-22</loc></url></urlset>"

def test_jsonld_graph_and_page_parse():
    d = G.product_from_page("https://b.com/en-us/watches/seamaster", PAGE)
    assert d["name"] == "Seamaster Diver 42mm" and d["price"] == 6300.0 and d["currency"] == "USD" and d["available"] is True
    assert d["image_url"] == "https://b.com/img/sm.jpg"
    s = S.parse_specs(d["text"], d["name"])
    assert (s["size"], s["thick"], s["l2l"], s["lug"], s["wr"]) == (42.0, 13.5, 49.6, 20.0, 300)
    assert "ignored 99mm" not in d["text"]

def test_non_product_page_returns_none():
    assert G.product_from_page("https://b.com/about", "<html><body>About us</body></html>") is None

def test_opengraph_fallback():
    h = '<meta property="og:type" content="product"><meta property="og:title" content="Field 38mm"><meta property="product:price:amount" content="450"><meta property="product:price:currency" content="USD">'
    d = G.product_from_page("https://b.com/p", h)
    assert d["name"] == "Field 38mm" and d["price"] == 450.0 and d["currency"] == "USD"

def test_product_url_filter_prefers_us_locale():
    urls = ["https://b.com/en-us/watches/a", "https://b.com/en-gb/watches/a", "https://b.com/en-us/blog/post", "https://b.com/en-us/watches/strap-1/", "https://b.com/en-us/watches/b.jpg"]
    got = G.product_urls(urls, "https://b.com/en-us")
    assert got == ["https://b.com/en-us/watches/a"]

def test_sitemap_index_followed_product_first():
    pages = {"https://b.com/robots.txt": "Sitemap: https://b.com/sitemap.xml\nUser-agent: *\nDisallow: /cart",
             "https://b.com/sitemap.xml": SITEMAP_INDEX, "https://b.com/product-sitemap.xml": PRODUCTS, "https://b.com/blog-sitemap.xml": "<urlset></urlset>"}
    class R:
        def __init__(s, u): s.text = pages[u]; s.content = s.text.encode()
    with mock.patch.object(S, "get", side_effect=lambda u, **k: R(u)):
        urls = G.sitemap_urls("https://b.com/en-us")
    assert "https://b.com/en-us/watches/seamaster" in urls and len(urls) == 4

def test_gzipped_sitemap():
    class R:
        content = gzip.compress(b"<urlset><url><loc>https://b.com/watches/x</loc></url></urlset>"); text = ""
    with mock.patch.object(S, "get", return_value=R()):
        assert G._loc(G._read_sitemap("https://b.com/s.xml.gz")) == ["https://b.com/watches/x"]

def test_woocommerce_store_api_mapping():
    items = [{"name": "Pilot 40", "permalink": "https://w.com/p/pilot", "prices": {"price": "89500", "currency_code": "USD", "currency_minor_unit": 2},
              "is_in_stock": True, "images": [{"src": "https://w.com/i.jpg"}], "short_description": "<p>Case diameter: 40mm</p>", "description": "",
              "attributes": [{"name": "Lug width", "terms": [{"name": "20mm"}]}]}]
    class R:
        def __init__(s, j): s.j = j
        def json(s): return s.j
    with mock.patch.object(S, "get", side_effect=[R(items), R([])]):
        got = list(G.wc_products("https://w.com"))
    assert got[0]["price"] == 895.0 and got[0]["currency"] == "USD"
    s = S.parse_specs(got[0]["text"], got[0]["name"])
    assert s["size"] == 40 and s["lug"] == 20

def test_scrape_generic_end_to_end_and_js_site_report():
    pages = {"https://b.com/robots.txt": "", "https://b.com/sitemap.xml": PRODUCTS,
             "https://b.com/en-us/watches/seamaster": PAGE, "https://b.com/en-us/watches/strap-22": PAGE.replace("Seamaster Diver 42mm", "Rubber Strap")}
    class R:
        def __init__(s, u): s.text = pages.get(u, "<html></html>"); s.content = s.text.encode()
        def json(s): raise ValueError
    sk = []
    with mock.patch.object(S, "get", side_effect=lambda u, **k: R(u)):
        out = G.scrape_generic("B", "BrandB", "https://b.com/en-us", "/tmp", sk, images=False)
    assert len(out) == 1 and out[0]["brand"] == "BrandB" and out[0]["size"] == 42 and out[0]["us_verified"] and out[0]["l2l"] == 49.6
    # a JavaScript-rendered site: sitemap lists pages but they carry no product data
    js_pages = {"https://j.com/robots.txt": "", "https://j.com/sitemap.xml": "<urlset>" + "".join(f"<url><loc>https://j.com/watches/w{i}</loc></url>" for i in range(12)) + "</urlset>"}
    class J:
        def __init__(s, u): s.text = js_pages.get(u, "<html><div id=root></div></html>"); s.content = s.text.encode()
        def json(s): raise ValueError
    sk = []
    with mock.patch.object(S, "get", side_effect=lambda u, **k: J(u)):
        assert G.scrape_generic("J", "JS", "https://j.com", "/tmp", sk, images=False) == [] and "JavaScript" in sk[0]

def test_robots_disallow_respected():
    G._robots.clear()
    class R: text = "User-agent: *\nDisallow: /private"
    with mock.patch.object(S, "get", return_value=R()):
        assert G.robots_ok("https://r.com/watches/a") and not G.robots_ok("https://r.com/private/x")

# ---------- real Seiko US page (captured in Chrome 2026-11-30): no JSON-LD, og:type "article" ----------
SEIKO_SPEC_LINES = ["Movement", "Caliber Number", "6R35", "Movement Type", "Automatic with manual winding", "Precision", "+25 to -15 seconds per day",
    "Power reserve", "Approx. 70 hours", "Jewels", "24", "Functions", "Stop second hand function", "Date display", "Case/Band", "Case Material",
    "Stainless steel", "Case Size", "Thickness : 13.4 mm", "Diameter : 45.0 mm", "Lug-to-lug : 52.6 mm", "Crystal", "Sapphire crystal",
    "Crystal Coating", "Anti-reflective coating on inner surface", "LumiBrite", "LumiBrite on hands, index(es) and bezel", "Clasp",
    "Three-fold clasp with secure lock , push button release with extender", "Distance between lugs", "20 mm", "Other Details",
    "Water Resistance", "200m / 660ft diver's", "Weight", "190.0 g", "Features", "Unidirectional rotating bezel", "Screw-down crown", "Screw case back"]
SEIKO_URL = "https://www.seikowatches.com/us-en/products/prospex/spb323j1"

def _seiko_html(model="SPB323"):
    body = [model, "Men's", "Prospex", "Sea", "USD 1,200.00", "Specifications"] + SEIKO_SPEC_LINES + \
           ["Download User's Manual", "Most Viewed", "SPB507J1 Prospex SPB507 USD 900.00 Mechanical", "Diameter : 38.0 mm", "Thickness : 11.0 mm"]
    return (f'<html><head><title>{model}J1 | Seiko Watch Corporation</title><meta property="og:type" content="article">'
            f'<meta property="og:title" content="{model}J1 | Seiko Watch Corporation"><meta property="og:image" content="/us-en/-/media/{model}J1.png">'
            f'</head><body><h1>{model}</h1>' + "".join(f"<p>{l}</p>" for l in body) + "</body></html>")

def test_seiko_page_without_structured_data_is_read():
    d = G.product_from_page(SEIKO_URL, _seiko_html())
    assert d is not None and d["name"] == "SPB323J1" and d["price"] == 1200.0 and d["currency"] == "USD"
    assert d["image_url"] == "https://www.seikowatches.com/us-en/-/media/SPB323J1.png"
    r = G._record("Seiko", SEIKO_URL, d)
    assert (r["size"], r["l2l"], r["thick"], r["lug"], r["wr"]) == (45.0, 52.6, 13.4, 20.0, 200)   # not the 38.0 from "Most Viewed"
    assert r["mat"] == "Stainless steel" and r["mov"] == "Automatic" and r["mov_model"] == "6R35" and "Date" in r["comps"] and r["us_verified"]

def test_page_without_dimensions_is_not_a_product():
    assert G.product_from_page("https://www.seikowatches.com/us-en/products/prospex", "<html><title>Prospex | Seiko</title><body><p>Explore the collection</p></body></html>") is None

def test_seiko_style_urls_keep_leaf_product_pages_only():
    base = "https://www.seikowatches.com"
    prods = [f"{base}/us-en/products/prospex/spb{n}j1" for n in range(300, 312)]
    junk = [f"{base}/us-en/products/prospex", f"{base}/us-en/products/kingseiko", f"{base}/us-en/products/prospex/lineup",
            f"{base}/us-en/products/kingseiko/special/timeless_style/about_kingseiko", f"{base}/us-en/products/kingseiko/special/shohei_ohtani",
            f"{base}/nz-en/products/prospex/spb323j1", f"{base}/us-en/news/2026/launch"]
    assert sorted(G.product_urls(junk + prods, base + "/us-en")) == sorted(prods)

def test_text_price_formats():
    assert G._text_price(["Sale USD 1,200.00"]) == (1200.0, "USD")
    assert G._text_price(["€1.200,00"]) == (1200.0, "EUR")
    assert G._text_price(["$550"]) == (550.0, "USD")
    assert G._text_price(["£ 89.50"]) == (89.5, "GBP")
    assert G._text_price(["no price here"]) == (None, None)

def test_jsonld_has_variant_group():
    ld = {"@type": "ProductGroup", "name": "Pilot 40", "image": ["/a.jpg", "/b.jpg"], "hasVariant": [
          {"@type": "Product", "name": "Pilot 40 Black", "color": "Black", "sku": "P-B", "image": "/black.jpg", "offers": {"price": "450", "priceCurrency": "USD", "availability": "https://schema.org/InStock"}},
          {"@type": "Product", "name": "Pilot 40 Green", "color": "Green", "sku": "P-G", "image": "/green.jpg", "offers": {"price": "475", "priceCurrency": "USD", "availability": "https://schema.org/OutOfStock"}}]}
    html = f'<script type="application/ld+json">{json.dumps(ld)}</script><body><p>Specifications</p><p>Case Size - 40mm</p><p>Case Thickness - 11mm</p></body>'
    d = G.product_from_page("https://w.com/p/pilot", html)
    v = d["variants"]
    assert [x["name"] for x in v] == ["Pilot 40 Black", "Pilot 40 Green"] and [x["price"] for x in v] == [450.0, 475.0]
    assert [x["available"] for x in v] == [True, False] and v[0]["image_url"] == "https://w.com/black.jpg" and v[1]["options"] == ["Green"]
    assert d["images"] == ["https://w.com/a.jpg", "https://w.com/b.jpg"]

def test_jsonld_multiple_named_offers_become_variants():
    ld = {"@type": "Product", "name": "Field 38", "offers": [{"name": "Olive", "price": "300", "priceCurrency": "USD"}, {"name": "Sand", "price": "310", "priceCurrency": "USD"}]}
    assert [v["name"] for v in G.jsonld_variants(ld, "https://w.com/p")] == ["Olive", "Sand"]
    assert G.jsonld_variants({"@type": "Product", "offers": {"price": "1"}}, "https://w.com/p") == []     # one offer is not a variant list

def test_woocommerce_variations_fetched_with_price_and_image():
    items = [{"name": "Diver 42", "permalink": "https://w.com/p/diver", "prices": {"price": "89500", "currency_code": "USD", "currency_minor_unit": 2},
              "is_in_stock": True, "images": [{"src": "https://w.com/main.jpg"}], "short_description": "<p>Case diameter: 42mm</p>", "description": "", "attributes": [],
              "variations": [{"id": 7, "attributes": [{"name": "Color", "value": "Blue"}]}, {"id": 8, "attributes": [{"name": "Color", "value": "Black"}]}]}]
    var = {7: {"prices": {"price": "89500", "currency_minor_unit": 2}, "is_in_stock": True, "images": [{"src": "https://w.com/blue.jpg"}], "sku": "D-BL"},
           8: {"prices": {"price": "92500", "currency_minor_unit": 2}, "is_in_stock": False, "images": [{"src": "https://w.com/black.jpg"}], "sku": "D-BK"}}
    class R:
        def __init__(s, j): s.j = j
        def json(s): return s.j
    def fake(url, **kw):
        if url.endswith("/products/7"): return R(var[7])
        if url.endswith("/products/8"): return R(var[8])
        return R(items if kw.get("params", {}).get("page") == 1 else [])
    with mock.patch.object(S, "get", side_effect=fake):
        got = list(G.wc_products("https://w.com"))
    v = got[0]["variants"]
    assert [x["name"] for x in v] == ["Blue", "Black"] and [x["price"] for x in v] == [895.0, 925.0]
    assert [x["available"] for x in v] == [True, False] and v[1]["image_url"] == "https://w.com/black.jpg" and v[0]["sku"] == "D-BL"

def test_shopify_with_blocked_products_json_falls_back_to_generic_reader():
    import requests
    sk = []
    with mock.patch.object(S, "store_currency", return_value="USD"), mock.patch.object(S, "shopify_products", side_effect=requests.HTTPError("403")), \
         mock.patch.object(G, "scrape_generic", return_value=[{"brand": "X"}]) as sg:
        assert S.scrape_site("x", "X", "https://x.com", "/tmp", sk, generic=True) == [{"brand": "X"}] and sg.called
        assert S.scrape_site("x", "X", "https://x.com", "/tmp", sk, generic=False) == [] and "try --generic" in sk[-1]

def test_scrape_generic_end_to_end_on_seiko_style_site(tmp_path):
    base = "https://www.seikowatches.com"
    prods = [f"{base}/us-en/products/prospex/spb{n}j1" for n in range(300, 312)]
    sitemap = "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in prods + [f"{base}/us-en/products/prospex"]) + "</urlset>"
    pages = {f"{base}/robots.txt": "", f"{base}/sitemap.xml": sitemap}
    class R:
        def __init__(s, u):
            m = re.search(r"/(spb\d+)j1$", u)
            s.text = pages.get(u) or (_seiko_html(m.group(1).upper()) if m else "<html></html>")
            s.content = s.text.encode()
    sk = []
    with mock.patch.object(S, "get", side_effect=lambda u, **k: R(u)):
        out = G.scrape_generic("seiko", "Seiko", base + "/us-en", tmp_path, sk, images=False, max_pages=50)
    assert len(out) == 12 and not sk and all(r["size"] == 45.0 and r["l2l"] == 52.6 and r["brand"] == "Seiko" for r in out)
    assert len({r["name"] for r in out}) == 12          # twelve distinct models, nothing collapsed


def test_generic_end_to_end_dedupes_one_product_served_at_many_urls(tmp_path):
    """A real sitemap often lists the same product under several paths."""
    base = "https://www.seikowatches.com"
    prods = [f"{base}/us-en/products/prospex/spb{n}j1" for n in range(300, 312)]
    sitemap = "<urlset>" + "".join(f"<url><loc>{u}</loc></url>" for u in prods) + "</urlset>"
    pages = {f"{base}/robots.txt": "", f"{base}/sitemap.xml": sitemap}
    class R:
        def __init__(s, u): s.text = pages.get(u, _seiko_html()); s.content = s.text.encode()
    sk = []
    with mock.patch.object(S, "get", side_effect=lambda u, **k: R(u)):
        out = G.scrape_generic("seiko", "Seiko", base + "/us-en", tmp_path, sk, images=False, max_pages=50)
    assert len(out) == 1 and out[0]["name"] == "SPB323J1"


OG_NO_PRICE = """<html><head><meta property="og:type" content="product">
<meta property="og:title" content="Vanguard Diver 40mm"></head><body>
<h1>Vanguard Diver 40mm</h1><p>$640.00</p>
<h3>Specifications</h3><p>Diameter: 40 mm</p><p>Lug-to-lug: 48 mm</p>
<p>Case: titanium</p><p>Movement: automatic</p></body></html>"""


def test_og_product_without_price_meta_falls_back_to_page_text():
    d = G.product_from_page("https://x.example/p/1", OG_NO_PRICE)
    assert d["name"] == "Vanguard Diver 40mm"
    assert d["price"] == 640.0 and d["currency"] == "USD"


def test_generic_dedupes_the_same_product_at_several_urls(monkeypatch, tmp_path):
    urls = [f"https://x.example/shop/w{i}" for i in range(4)]
    monkeypatch.setattr(G, "robots_ok", lambda u: True)
    monkeypatch.setattr(G, "wc_products", lambda base: (_ for _ in ()).throw(ValueError()))
    monkeypatch.setattr(G, "sitemap_urls", lambda site: urls)
    monkeypatch.setattr(G, "product_urls", lambda u, site: urls)
    monkeypatch.setattr(G.S, "get", lambda u, **kw: type("R", (), {"text": OG_NO_PRICE})())
    skipped = []
    recs = G.scrape_generic("x", "X", "https://x.example", tmp_path, skipped, images=False)
    assert len(recs) == 1, [r["name"] for r in recs]
    assert recs[0]["price"] == 640.0


def test_avail_handles_a_missing_value():
    assert G._avail(None) is None and G._avail("") is None
    assert G._avail("https://schema.org/InStock") is True
    assert G._avail(["https://schema.org/OutOfStock"]) is False


def test_sitemap_falls_back_through_the_usual_paths():
    """robots.txt names no sitemap and /sitemap.xml is missing, but /sitemap_index.xml is there."""
    pages = {"https://x.example/robots.txt": "User-agent: *",
             "https://x.example/sitemap_index.xml": "<urlset><url><loc>https://x.example/p/1</loc></url></urlset>"}
    def fake(u, **k):
        if u not in pages: raise ValueError("404")
        return mock.Mock(text=pages[u], content=pages[u].encode())
    with mock.patch.object(S, "get", side_effect=fake):
        assert G.sitemap_urls("https://x.example") == ["https://x.example/p/1"]


def test_crawl_for_products_follows_the_shops_own_links():
    home = '<a href="/collections/all">Shop</a><a href="/about">About</a>'
    shelf = '<a href="/products/diver-40">Diver</a><a href="/products/field-38">Field</a>'
    pages = {"https://x.example": home, "https://x.example/collections/all": shelf}
    with mock.patch.object(S, "get", side_effect=lambda u, **k: mock.Mock(text=pages.get(u.rstrip("/"), ""))):
        found = G.crawl_for_products("https://x.example")
    assert "https://x.example/products/diver-40" in found and "https://x.example/products/field-38" in found


# ---- shops the registry could not label ----

SQSP = {"items": [
    {"title": "Harbour Diver 40mm", "fullUrl": "/shop/p/harbour-diver", "excerpt": "<p>A dive watch.</p>",
     "body": "<p>Case size: 40 mm. Lug to lug: 47 mm. Lug width: 20 mm. Movement: automatic.</p>",
     "assetUrl": "https://images.sqsp.example/a.jpg",
     "items": [{"assetUrl": "https://images.sqsp.example/a.jpg"}, {"assetUrl": "https://images.sqsp.example/b.jpg"}],
     "structuredContent": {"variants": [
         {"sku": "HD-BLK", "priceMoney": {"value": "720.00", "currency": "USD"}, "attributes": {"Color": "Black"}, "qtyInStock": 3},
         {"sku": "HD-BLU", "priceMoney": {"value": "740.00", "currency": "USD"}, "attributes": {"Color": "Blue"}, "qtyInStock": 0}]}},
    {"title": "About us", "fullUrl": "/about", "structuredContent": {}}]}


def test_squarespace_products_reads_the_json_view():
    with mock.patch.object(S, "get", side_effect=lambda u, **k: mock.Mock(json=lambda: SQSP) if "format=json" in u else (_ for _ in ()).throw(ValueError())):
        got = G.squarespace_products("https://x.example")
    assert len(got) == 1, [u for u, _ in got]
    url, d = got[0]
    assert url == "https://x.example/shop/p/harbour-diver"
    assert d["name"] == "Harbour Diver 40mm" and d["price"] == 720.0 and d["currency"] == "USD"
    assert [v["name"] for v in d["variants"]] == ["Black", "Blue"]
    assert [v["available"] for v in d["variants"]] == [True, False]
    assert d["image_url"] == "https://images.sqsp.example/a.jpg" and len(d["images"]) == 2


def test_squarespace_end_to_end_keeps_specs_and_variants(tmp_path):
    with mock.patch.object(S, "get", side_effect=lambda u, **k: mock.Mock(json=lambda: SQSP) if "format=json" in u else (_ for _ in ()).throw(ValueError())):
        out = G.scrape_generic("x", "X", "https://x.example", tmp_path, [], images=False)
    assert len(out) == 1
    w = out[0]
    assert w["size"] == 40.0 and w["l2l"] == 47.0 and w["lug"] == 20.0 and w["mov"] == "Automatic"
    assert len(w["variants"]) == 2 and w["price"] == 720.0


def test_a_shopify_shop_the_registry_called_custom_is_still_read(tmp_path):
    """Some Shopify themes never mention Shopify, so the probe labels them custom."""
    prods = [{"title": "Ranger 38mm Automatic", "handle": "ranger", "vendor": "X", "product_type": "Watch",
              "body_html": "<p>Case size: 38 mm. Lug width: 20 mm. Automatic.</p>",
              "variants": [{"id": 1, "title": "Default Title", "price": "395.00", "available": True}],
              "images": [{"id": 9, "src": "https://cdn.example/a.jpg", "variant_ids": [1]}], "options": []}]
    def fake(u, **k):
        if u.endswith("/products.json"):
            return mock.Mock(json=lambda: {"products": prods if k.get("params", {}).get("page", 1) == 1 else []})
        raise ValueError("404")
    with mock.patch.object(S, "get", side_effect=fake):
        out = G.scrape_generic("x", "X", "https://x.example", tmp_path, [], images=False)
    assert len(out) == 1 and out[0]["name"] == "Ranger 38mm Automatic"
    assert out[0]["size"] == 38.0 and out[0]["price"] == 395.0


def test_wix_style_product_urls_are_recognised():
    urls = ["https://x.example/product-page/diver-40", "https://x.example/product-page/field-38",
            "https://x.example/about", "https://x.example/blog/a-post"]
    assert G.product_urls(urls, "https://x.example") == [
        "https://x.example/product-page/diver-40", "https://x.example/product-page/field-38"]

def test_record_carries_country():
    d = {"name": "Field Watch", "price": 100.0, "currency": "USD", "available": True, "image_url": None,
         "images": [], "variants": [], "text": "diameter 40mm"}
    rec = G._record("Acme", "https://acme.example/p/1", d, country="Switzerland")
    assert rec["country"] == "Switzerland"


# ---- product photo when the structured data has none (Humbert-Droz: JSON-LD Product without image, og:image present) ----
def test_image_falls_back_to_og_image_when_jsonld_has_none():
    import generic_adapter as G
    html = ('<html><head><meta property="og:type" content="product"><meta property="og:image" content="https://x.example/media/a.jpg">'
            '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Product","name":"HD Dobby","offers":{"price":"234","priceCurrency":"EUR"}}</script>'
            '</head><body><h1>HD Dobby</h1><p>Case diameter 48 mm. Thickness 14 mm.</p></body></html>')
    d = G.product_from_page("https://x.example/p/dobby", html)
    assert d and d["image_url"] == "https://x.example/media/a.jpg" and d["images"] == ["https://x.example/media/a.jpg"]

def test_image_object_content_url_and_logo_is_not_a_photo():
    import generic_adapter as G
    assert G._image({"@type": "ImageObject", "contentUrl": "https://x.example/c.jpg"}) == "https://x.example/c.jpg"
    html = ('<html><head><meta property="og:image" content="https://x.example/assets/site-logo.png">'
            '<script type="application/ld+json">{"@type":"Product","name":"Dive 40","offers":{"price":"100"}}</script></head>'
            '<body><img src="/img/dive40.jpg" alt="Dive 40"><p>Diameter 40mm</p></body></html>')
    d = G.product_from_page("https://x.example/p/dive", html)
    assert d["image_url"] == "https://x.example/img/dive40.jpg"


def test_chrome_title_in_jsonld_is_replaced_by_the_page_heading():
    html = ('<html><head><meta property="og:title" content=" PROXIMA&amp;ORIGINAL PR173 Watch "/>'
            '<meta property="og:description" content="Movement: automatic Diameter: 28.6mm Thickness: 8.9 mm"/></head><body>'
            '<h1><a href="/">Proxima</a><span> PROXIMA&amp;ORIGINAL PR173 Watch </span></h1>'
            '<script type="application/ld+json">{"@type":"Product","name":"Product Comparison","image":"","offers":{"price":"1500","priceCurrency":"USD"}}</script>'
            '</body></html>')
    d = G.product_from_page("https://www.proximawatches.com/index.php?route=product/product&product_id=598", html)
    assert d["name"] == "PROXIMA&ORIGINAL PR173 Watch" and d["price"] == 1500


def test_opencart_listing_ids(monkeypatch):
    pages = {"https://x.com/": 'route=common/home <a href="index.php?route=product/category&amp;path=243">',
             "https://x.com/index.php?route=product/catalog&limit=100": "none",
             "https://x.com/index.php?route=product/category&path=243&limit=100":
                 'a route=product/product&amp;path=243&amp;product_id=5 b route=product/product&product_id=7 page=2',
             "https://x.com/index.php?route=product/category&path=243&limit=100&page=2": "route=product/product&product_id=9"}
    class R:
        def __init__(s, t): s.text = t
    monkeypatch.setattr(G.S, "get", lambda u, **k: R(pages.get(u, "")))
    got = G.opencart_urls("https://x.com")
    assert [u.rsplit("=", 1)[1] for u in got] == ["5", "7", "9"]


def test_price_helpers_cover_suffix_meta_and_datalayer():
    assert G.text_price_all(["Menu", "6,550.00 USD"]) == (6550.0, "USD")
    assert G.text_price_all(["Price", "6,900 CHF"]) == (6900.0, "CHF")
    assert G.text_price_all(["Free shipping over $100", "Engraving $79", "$37,800"]) == (37800.0, "USD")
    assert G.meta_price('<meta property="product:price:amount" content="370.00" /><meta property="product:price:currency" content="CHF" />') == (370.0, "CHF")
    assert G.datalayer_price('{"event":"view_item","ecommerce":{"items":[{"item_brand":"Certina","price":"520.00","quantity":1}]}}') == (520.0, None)


def test_baltic_price_reads_the_pages_own_variants_not_straps():
    page = ('\\"variants\\":{\\"nodes\\":[{\\"id\\":\\"1\\",\\"title\\":\\"Beads of rice\\",\\"availableForSale\\":true,\\"currentlyNotInStock\\":false,'
            '\\"selectedOptions\\":[{\\"name\\":\\"Strap\\",\\"value\\":\\"Beads of rice\\"}],\\"price\\":{\\"amount\\":\\"1700.0\\",\\"currencyCode\\":\\"EUR\\"}},'
            '{\\"id\\":\\"2\\",\\"image\\":{},\\"price\\":{\\"amount\\":\\"45.0\\",\\"currencyCode\\":\\"EUR\\"},\\"selectedOptions\\":[{\\"name\\":\\"Buckle\\"}]}]}')
    assert G.baltic_price("https://baltic-watches.com/en/products/x", page) == (1700.0, True)
    assert G.baltic_price("https://baltic-watches.com/en/products/x", "nothing") == (None, None)


def test_text_price_ignores_accessories_after_related_heading():
    assert G.text_price_all(["Watch", "Compatible accessories", "Straps", "CHF", "175.00"]) == (None, None)
    assert G.text_price_all(["Watch", "CHF", "895.00", "You may like", "CHF", "795.00"]) == (895.0, "CHF")


def test_prices_in_other_currencies_and_from_prices_are_read():
    """Haiku found these printed prices on 30 brands whose watches we publish without one (20 Dec 2026)."""
    import generic_adapter as g
    for line, want in [("630,00€ ohne MwSt. / 529,41€ zzgl. Versand", (630.0, "EUR")), ("179,- EUR", (179.0, "EUR")),
                       ("PHP 15,888.00 (SRP: PHP 18,888.00)", (15888.0, "PHP")), ("Preis ab 1.150,00 €", (1150.0, "EUR")),
                       ("9490 PLN", (9490.0, "PLN")), ("CHF. 790.–", (790.0, "CHF")), ("31,950 SEK", (31950.0, "SEK")),
                       ("$ 1,200 CAD", (1200.0, "CAD")), ("Base price from 8,641 EUR excl. VAT", (8641.0, "EUR"))]:
        assert g.text_price_all([line]) == want, line
    assert g._text_price(["$ 1,200 CAD"]) == (1200.0, "CAD")
    assert g.text_price_all(["Free shipping from $200", "Gift card from $50", "Audio 3000 mm"]) == (None, None)


def test_price_label_on_its_own_line_and_price_excl_tax_with_deposit():
    import generic_adapter as g
    assert g.text_price_all(["Price excl tax: 6498 SGD (40% deposit)"]) == (6498.0, "SGD")
    assert g.text_price_all(["Preis", "1.150,00 €"]) == (1150.0, "EUR")
    assert g.text_price_all(["Price:", "2,075.00 Euro (NET excluded VAT)"]) == (2075.0, "EUR")
    assert g.text_price_all(["20% deposit 500 USD"]) == (None, None)


LIMES_MENU = '''<html><head><meta property="og:type" content="product"><meta property="og:title" content="Diver"></head>
<body class="is--ctl-listing is--act-index"><div>Endurance GMT, diameter 41,5mm, Swiss automatic movement SW 200-1</div></body></html>'''
LIMES_WATCH = '''<html><head><meta property="og:type" content="product"><meta property="og:title" content="Pharo Finesse H . S . LS">
<meta property="og:image" content="https://www.limes.example/media/pharo.jpg"></head><body class="is--ctl-detail is--act-index">
<div class="gr-advanced-menu"><span>Full Calendar Chronograph</span><span>Endurance GMT</span></div>
<meta itemprop="price" content="1298.00"><meta itemprop="priceCurrency" content="EUR">
<div class="product--description"><p>Technical details</p><table><tr><td>Movement</td><td>Swiss hand wound movement ETA 6498-1</td></tr>
<tr><td>Watch case</td><td>stainless steel case, diameter 41,5mm, thickness 10mm, flat sapphire crystal, mineral crystal display back, waterresistant 5 ATM</td></tr>
<tr><td>Dial</td><td>Silvered with Clou-de-Paris</td></tr>
<tr><td>Band</td><td>Black leather, width 20mm</td></tr></table></div>
<div class="product-slider"><a>Moonphase Chronograph GMT 30 ATM diameter 44,5mm</a></div></body></html>'''

def test_a_shopware_menu_page_is_not_a_watch():
    assert G.product_from_page("https://www.limes.example/diver/", LIMES_MENU) is None

def test_a_shopware_watch_page_is_read_from_its_own_description():
    d = G.product_from_page("https://www.limes.example/klassik/finesse/327/pharo-finesse-h.-s.-ls", LIMES_WATCH)
    assert d["name"] == "Pharo Finesse H . S . LS" and d["price"] == 1298 and d["currency"] == "EUR"
    sp = G.S.parse_specs(d["text"])
    assert (sp["size"], sp["thick"], sp["wr"]) == (41.5, 10, 50)
    assert not {"Chronograph", "GMT", "Moonphase"} & set(sp.get("comps") or [])
    assert sp["dial_color"] == ["Silver"] and sp["caseback"] == "Exhibition"

def test_specs_as_limes_words_them():
    sp = G.S.parse_specs("Watch case\nstainless steel brushed, diameter 41,5mm, with crown 46mm, length 6-12: 50mm, thickness 12,5mm, solid screw down case back\nDial\nBlack with large luminous indices")
    assert (sp["size"], sp["l2l"], sp["thick"], sp["caseback"], sp["dial_color"]) == (41.5, 50, 12.5, "Solid", ["Black"])

def test_numbered_product_addresses_are_found():
    b = "https://www.limes.example"
    watches = [f"{b}/klassik/finesse/{n}/pharo-{n}" for n in (326, 327, 332, 333)] + [b + "/collection/291/aviator-ls"]
    menus = [f"{b}/{x}/" for x in ("klassik", "diver", "pilot", "collection", "ickler", "endurance", "neptun", "leviathan")]
    straps = [f"{b}/watch-bands/{n}/leather-strap-{n}" for n in range(130, 138)]
    got = G.product_urls(menus + straps + watches, b)
    assert not set(straps) & set(got)
    assert set(watches) <= set(got) and set(got[:5]) == set(watches)

def test_dated_news_addresses_are_not_products():
    b = "https://w.example"
    assert not G.product_urls([f"{b}/2024/0{n}/a-story-{n}" for n in range(1, 8)], b)
