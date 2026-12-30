"""Offline tests: fixtures use spec text copied from real product pages."""
import scraper as S
from unittest import mock

WASSON = """<p>Built in the USA with Swiss movement.</p><p>Dimensions<br>Case Width: 42mm<br>Case Width Including Crown: 46mm
<br>Lug-to-Lug Case Length: 50mm<br>Case Thickness: 13.5mm<br>Lug Width (Bracelet End Piece Width): 22mm</p>
<p>Swiss (ETA) automatic movement. ETA 2824-2. 300m water resistance. Date window.</p>"""
BLESS = "MOVEMENT RONDA 515 LUG WIDTH 20MM CASE MATERIAL 316L Stainless Steel BEZEL Tungsten CASE DIAMETER 42mm quartz"
SEIKO = """Case Material
Stainless steel
Case Size
Thickness : 13.4 mm
Diameter : 45.0 mm
Lug-to-lug : 52.6 mm
Distance between lugs
20 mm
Movement Type
Automatic with manual winding
Functions
- Date display
Water Resistance
200m / 660ft diver's"""

def test_wasson():
    s = S.parse_specs(WASSON)
    assert (s["size"], s["l2l"], s["thick"], s["lug"]) == (42, 50, 13.5, 22)
    assert s["mov"] == "Automatic" and s["mov_model"].startswith("ETA 2824") and s["wr"] == 300 and "Date" in s["comps"]

def test_blessington():
    s = S.parse_specs(BLESS)
    assert s["size"] == 42 and s["lug"] == 20 and s["mat"] == "Stainless steel" and s["mov"] == "Quartz"

def test_seiko_style():
    s = S.parse_specs(SEIKO)
    assert (s["size"], s["l2l"], s["thick"], s["lug"], s["wr"]) == (45.0, 52.6, 13.4, 20, 200) and "Date" in s["comps"]

def test_unknown_stays_none():
    s = S.parse_specs("A lovely watch.")
    assert s["size"] is None and s["lug"] is None and s["mov"] is None and s["comps"] == []

def test_is_watch_filters_accessories():
    assert S.is_watch({"title": "Dominion Dive Watch", "body_html": WASSON})
    assert not S.is_watch({"title": "Leather Strap 22mm", "body_html": "", "tags": []})

def test_record_and_pagination():
    prod = {"title": "Dominion", "handle": "dominion", "body_html": WASSON, "tags": [], "images": [{"src": "http://x/a.jpg"}],
            "variants": [{"price": "1695.00", "available": True}]}
    pages = [{"products": [prod]}, {"products": []}]
    class R:
        def __init__(s, j): s.j = j
        def json(s): return s.j
    with mock.patch.object(S, "get", side_effect=[R(p) for p in pages]):
        got = list(S.shopify_products("https://wassonwatch.com"))
    assert len(got) == 1
    r = S.to_record("Wasson", "https://wassonwatch.com", got[0])
    assert r["price"] == 1695.0 and r["url"].endswith("/products/dominion") and r["available"] and r["size"] == 42

def test_atlas_website_parse():
    page = '<h1>Wasson</h1><a href="https://wassonwatch.com/">Website</a><a href="/x">Other</a>'
    class R: text = page
    with mock.patch.object(S, "get", return_value=R()):
        assert S.atlas_website("wasson") == ("Wasson", "https://wassonwatch.com")

def test_non_shopify_skipped():
    import requests
    skipped = []
    with mock.patch.object(S, "atlas_website", return_value=("Foo", "https://foo.com")), \
         mock.patch.object(S, "shopify_products", side_effect=requests.HTTPError("404")):
        assert S.scrape_brand("foo", "/tmp", skipped) == [] and "not Shopify" in skipped[0]

def test_thickness_never_becomes_size():
    # "Case size" label whose first number is the thickness (Seiko US layout)
    s = S.parse_specs("Case Size Thickness : 12.9 mm")
    assert s["size"] is None and s["thick"] == 12.9

def test_size_from_title_and_l2l_variants():
    s = S.parse_specs("Handsome diver. 49mm lug to lug. Thickness 11.5mm", title="Marlin 40mm Diver")
    assert (s["size"], s["l2l"], s["thick"]) == (40.0, 49.0, 11.5)
    assert S.parse_specs("L2L: 47.5mm Case Diameter: 38mm")["l2l"] == 47.5

def test_us_rewrites():
    assert S.us_url("https://www.seikowatches.com/nz-en/products/prospex/srpe99") == "https://www.seikowatches.com/us-en/products/prospex/srpe99"
    assert S.us_url("https://wassonwatch.com") == "https://wassonwatch.com"

def test_non_usd_store_flagged_not_verified():
    p = {"title": "Dominion 42mm", "handle": "d", "body_html": "", "variants": [{"price": "1.0"}]}
    assert S.to_record("W", "https://x.com", p, "EUR")["us_verified"] is False
    assert S.to_record("W", "https://x.com", p, "USD")["us_verified"] is True

def test_single_line_specs_dont_cross_labels():
    s = S.parse_specs("Case Width: 42mm Lug-to-Lug: 50mm Case Thickness: 13.5mm Lug Width: 22mm")
    assert (s["size"], s["l2l"], s["thick"], s["lug"]) == (42, 50, 13.5, 22)

# ---------- Abingdon Amelia: specs only on the rendered page, 3 color variants ----------
AMELIA_PAGE = """<html><body>
<nav><a>Watches by Size</a><ul><li>33mm - 35mm</li><li>40mm - 41.5mm</li></ul><a>Bands by Width</a><li>16mm</li><li>20mm</li></nav>
<h3>Amelia Watch</h3><div>Sale price $550.00</div><div>Color Cloud White</div>
<h4>OFTEN PURCHASED WITH</h4><p>Pink Alligator / 20mm Silver Buckle</p><p>BAND - 20mm Alligator</p>
<h4>Hear it from her</h4><p>Meet the Amelia, the original smart watch for female aviators. This GMT dual time zone piece features a date window.</p>
<h1>THE DETAILS</h1>
<h2>MOVEMENT</h2><p>Ronda 505.24H Swiss quartz<br>GMT<br>Date function<br>4 Hand</p>
<h2>DIAL and CRYSTAL</h2><p>Painted brass dial<br>Sapphire crystal</p>
<h2>CASE</h2><p>Case Size - 40mm<br>Case Size - 48mm lug to lug<br>Case Thickness - 12.50mm<br>Case Material - Stainless Steel case and crown<br>
Water Resistance - 330ft (10 ATM)</p>
<h2>Band</h2><p>20mm Genuine leather/stainless steel band<br>Diver's buckle (Steel)<br>Maximum inside circumference at first hole (Leather) = 9 inches</p>
<h3>Crew Members Also Love</h3><h5>Katherine Watch</h5><p>Case Size - 35mm</p><p>Case Thickness - 9mm</p><p>BAND - 16mm Lizard</p>
<script>var spec = "Case Size - 99mm"</script></body></html>"""
AMELIA_DESC = "<p>Meet the Amelia, the original smart watch for female aviators. This GMT dual time zone piece features a date window.</p>"

def _amelia_product():
    base = "https://abingdonco.com/cdn/shop/files/"
    imgs = [{"id": 11, "src": base + "Cloud_White_Leather.jpg?v=1", "alt": "Cloud White", "variant_ids": [101]},
            {"id": 12, "src": base + "Cloud_White_Steel.jpg?v=2", "alt": "Cloud White steel", "variant_ids": []},
            {"id": 13, "src": base + "Runway_Black.jpg?v=3", "alt": "Runway Black", "variant_ids": [103]}]
    return {"title": "Amelia Watch", "handle": "amelia-watch", "body_html": AMELIA_DESC, "tags": [], "images": imgs,
            "options": [{"name": "Color", "values": ["Cloud White", "Cloud White Stainless Steel Band", "Runway Black"]}],
            "variants": [
                {"id": 101, "title": "Cloud White", "option1": "Cloud White", "price": "550.00", "available": True, "sku": "AM-CW", "image_id": None},
                {"id": 102, "title": "Cloud White Stainless Steel Band", "option1": "Cloud White Stainless Steel Band", "price": "580.00", "available": True, "sku": "AM-CWS", "image_id": 12},
                {"id": 103, "title": "Runway Black", "option1": "Runway Black", "price": "550.00", "available": False, "sku": "AM-RB", "image_id": None}]}

def test_spec_text_isolates_the_details_section():
    txt = S.spec_text(AMELIA_PAGE)
    assert "Case Thickness - 12.50mm" in txt and "Ronda 505.24H" in txt
    assert "35mm" not in txt and "99mm" not in txt and "Alligator" not in txt   # related items, nav, scripts left out

def test_amelia_details_parse_to_filterable_specs():
    s = S.parse_specs(S.spec_text(AMELIA_PAGE), "Amelia Watch")
    assert (s["size"], s["l2l"], s["thick"], s["lug"]) == (40.0, 48.0, 12.5, 20.0)
    assert s["mat"] == "Stainless steel" and s["mov"] == "Quartz" and s["mov_model"] == "Ronda 505.24H"
    assert s["wr"] == 100 and s["comps"] == ["Date", "GMT"]

def test_description_alone_has_no_dimensions():
    s = S.parse_specs(AMELIA_DESC, "Amelia Watch")
    assert s["size"] is None and s["thick"] is None          # this is why the feed alone missed them

def test_size_not_confused_with_lug_to_lug_line_order():
    s = S.parse_specs("Case Size - 48mm lug to lug\nCase Size - 40mm\nCase Thickness - 12.50mm")
    assert (s["size"], s["l2l"], s["thick"]) == (40.0, 48.0, 12.5)

def test_water_resistance_units():
    assert S.parse_specs("Water Resistance - 330ft")["wr"] == 100
    assert S.parse_specs("Water Resistance - 10 ATM")["wr"] == 100
    assert S.parse_specs("Water Resistance 200m / 660ft diver's")["wr"] == 200
    assert S.parse_specs("5 bar")["wr"] == 50

def test_variants_each_get_name_price_stock_and_image():
    rec = S.to_record("Abingdon Co.", "https://abingdonco.com", _amelia_product(), "USD", AMELIA_PAGE)
    v = rec["variants"]
    assert [x["name"] for x in v] == ["Cloud White", "Cloud White Stainless Steel Band", "Runway Black"]
    assert [x["price"] for x in v] == [550.0, 580.0, 550.0] and [x["available"] for x in v] == [True, True, False]
    assert "Cloud_White_Leather" in v[0]["image_url"]        # via the image's variant_ids
    assert "Cloud_White_Steel" in v[1]["image_url"]          # via the variant's image_id
    assert "Runway_Black" in v[2]["image_url"]
    assert all("width=900" in x["image_url"] for x in v)     # web-sized copies, not 2000px originals
    assert rec["price"] == 550.0 and rec["option_names"] == ["Color"] and rec["spec_source"] == "page"
    assert rec["size"] == 40.0 and rec["l2l"] == 48.0 and len(rec["images"]) == 3

def test_single_default_variant_is_not_listed_as_a_variant():
    p = {"title": "Plain 40mm", "handle": "p", "body_html": "", "images": [], "variants": [{"title": "Default Title", "price": "99.00", "available": True}]}
    rec = S.to_record("B", "https://b.com", p)
    assert rec["variants"] == [] and rec["price"] == 99.0

def test_sized_cdn_url():
    assert S.sized("https://x.com/cdn/shop/files/a.jpg?v=1") == "https://x.com/cdn/shop/files/a.jpg?v=1&width=900"
    assert S.sized("https://cdn.shopify.com/a.jpg") == "https://cdn.shopify.com/a.jpg?width=900"
    assert S.sized("https://other.com/a.jpg") == "https://other.com/a.jpg"

def test_scrape_site_fetches_page_for_specs_and_downloads_variant_images(tmp_path):
    prod = _amelia_product()
    class R:
        def __init__(s, j=None, text=""): s.j, s.text, s.content = j, text, b"\x89PNG-bytes"
        def json(s): return s.j
    def fake_get(url, **kw):
        if url.endswith("/meta.json"): return R({"currency": "USD"})
        if url.endswith("/products.json"): return R({"products": [prod] if kw.get("params", {}).get("page") == 1 else []})
        if url.endswith("/products/amelia-watch"): return R(text=AMELIA_PAGE)
        return R()                                           # image downloads
    sk = []
    with mock.patch.object(S, "get", side_effect=fake_get), mock.patch.object(S, "hotlinkable", return_value=False), \
         mock.patch.object(S, "save_thumb", side_effect=lambda u, d: "images/" + u.split("?")[0].split("/")[-1] + ".webp"):
        out = S.scrape_site("abingdon-co", "Abingdon Co.", "https://abingdonco.com", tmp_path, sk, images=True)
    assert len(out) == 1 and not sk
    r = out[0]
    assert (r["size"], r["l2l"], r["thick"], r["lug"], r["mat"], r["wr"]) == (40.0, 48.0, 12.5, 20.0, "Stainless steel", 100)
    assert len(r["variants"]) == 3 and all(v["image"] and v["image"].startswith("images/") for v in r["variants"])
    assert len({v["image"] for v in r["variants"]}) == 3      # three distinct variant pictures, each a saved thumbnail

def test_no_pages_flag_path_skips_page_fetch(tmp_path):
    prod = _amelia_product()
    class R:
        def __init__(s, j=None): s.j, s.text = j, ""
        def json(s): return s.j
    calls = []
    def fake_get(url, **kw):
        calls.append(url)
        if url.endswith("/meta.json"): return R({"currency": "USD"})
        return R({"products": [prod] if kw.get("params", {}).get("page") == 1 else []})
    with mock.patch.object(S, "get", side_effect=fake_get):
        out = S.scrape_site("a", "A", "https://abingdonco.com", tmp_path, [], images=False, fetch_pages=False)
    assert not any("/products/amelia-watch" in c for c in calls) and out[0]["size"] is None and out[0]["spec_source"] == "description"

# ---------- captured from the live page in Chrome (2026-11-30): exact lines and IDs ----------
LIVE_AMELIA_LINES = ["THE DETAILS", "MOVEMENT", "Ronda 505.24H Swiss quartz", "GMT", "Date function", "4 Hand",
    "DIAL and CRYSTAL", "Painted brass dial", "Bi-Directional flight computer inner bezel", "Super-Luminova index and hands", "Sapphire crystal",
    "CASE", "Case Size - 40mm", "Case Size - 48mm lug to lug", "Case Thickness - 12.50mm", "Case Material - Stainless Steel case and crown",
    "Screw down stainless steel case back", "Water Resistance - 330ft (10 ATM)", "2 Non-Screw locked double gasket crowns",
    "Band", "20mm Genuine leather/stainless steel band", "Diver's buckle (Steel)", "Maximum inside circumference at first hole (Leather) = 9 inches",
    "Maximum inside circumference with closed clasp (Steel) = 9.5 inches", "16 Removable links (Steel)", "Quick release spring bars"]

def test_live_amelia_page_specs():
    html = "<html><body>" + "".join(f"<p>{l}</p>" for l in LIVE_AMELIA_LINES) + "<h3>Crew Members Also Love</h3><p>Case Size - 35mm</p></body></html>"
    s = S.parse_specs(S.spec_text(html), "Amelia Watch")
    assert (s["size"], s["l2l"], s["thick"], s["lug"], s["mat"], s["mov"], s["wr"]) == (40.0, 48.0, 12.5, 20.0, "Stainless steel", "Quartz", 100)
    assert s["comps"] == ["Date", "GMT"] and s["mov_model"] == "Ronda 505.24H"

def test_live_amelia_variants_images_linked_only_via_image_variant_ids():
    # real feed: every variant has image_id null; each image lists the variant it belongs to
    p = {"title": "Amelia Watch", "handle": "amelia-watch", "body_html": "<p>Meet the Amelia.</p>",
         "options": [{"name": "Color"}],
         "images": [{"id": 45492143718621, "src": "https://abingdonco.com/cdn/shop/files/cloud_white.jpg?v=1", "variant_ids": [37137773723811]},
                    {"id": 45492192739549, "src": "https://abingdonco.com/cdn/shop/files/cloud_white_steel.jpg?v=2", "variant_ids": [37137773789347]},
                    {"id": 45513776595165, "src": "https://abingdonco.com/cdn/shop/files/runway_black.jpg?v=3", "variant_ids": [37137773756579]}],
         "variants": [{"id": 37137773723811, "title": "Cloud White", "option1": "Cloud White", "price": "550.00", "available": True, "image_id": None},
                      {"id": 37137773789347, "title": "Cloud White Stainless Steel Band", "option1": "Cloud White Stainless Steel Band", "price": "580.00", "available": True, "image_id": None},
                      {"id": 37137773756579, "title": "Runway Black", "option1": "Runway Black", "price": "550.00", "available": True, "image_id": None}]}
    v = S.to_record("Abingdon Co.", "https://abingdonco.com", p, "USD")["variants"]
    assert [x["name"] for x in v] == ["Cloud White", "Cloud White Stainless Steel Band", "Runway Black"]
    assert ["cloud_white.jpg" in v[0]["image_url"], "cloud_white_steel.jpg" in v[1]["image_url"], "runway_black.jpg" in v[2]["image_url"]] == [True] * 3

def test_automatic_with_manual_winding_is_automatic():
    assert S.parse_specs("Movement Type\nAutomatic with manual winding")["mov"] == "Automatic"
    assert S.parse_specs("Self-winding, hand-windable")["mov"] == "Automatic"
    assert S.parse_specs("Hand-wound movement")["mov"] == "Manual"
    assert S.parse_specs("Manual winding caliber")["mov"] == "Manual"
    assert S.parse_specs("Swiss quartz")["mov"] == "Quartz"

def test_caliber_label_becomes_movement_model():
    assert S.parse_specs("Caliber Number\n6R35")["mov_model"] == "6R35"
    assert S.parse_specs("Calibre: 8800")["mov_model"] == "8800"
    assert S.parse_specs("Caliber: automatic")["mov_model"] is None


def _fake_store(monkeypatch, n=6):
    prods = [{"title": f"Model {i} Automatic Watch 40mm", "handle": f"m{i}", "vendor": "X", "product_type": "Watch",
              "body_html": "<p>40mm case. 20mm lug width. Automatic.</p>", "variants": [{"id": i, "title": "Default Title", "price": "300.00", "available": True}],
              "images": []} for i in range(n)]
    class R:
        def __init__(s, d): s.d = d; s.text = ""
        def json(s): return s.d
    calls = []
    def fake_get(url, **kw):
        calls.append(url)
        if url.endswith("/meta.json"): return R({"currency": "USD"})
        if url.endswith("/products.json"):
            return R({"products": prods if kw.get("params", {}).get("page", 1) == 1 else []})
        return R({})
    monkeypatch.setattr(S, "get", fake_get)
    return calls


def test_sample_mode_limits_watches_and_logs_progress(monkeypatch, capsys):
    calls = _fake_store(monkeypatch, n=260)
    recs = S.scrape_site("fake", "Fake", "https://fake.example", __import__("pathlib").Path("/tmp"), [], images=False, fetch_pages=False, limit=2)
    out = capsys.readouterr().out
    assert len(recs) == 2
    assert "2 to scrape (sample of 2)" in out and "watch 2/2" in out and out.startswith("[")
    assert sum(u.endswith("/products.json") for u in calls) == 1     # only page 1 fetched


def test_full_mode_scrapes_everything(monkeypatch):
    _fake_store(monkeypatch)
    recs = S.scrape_site("fake", "Fake", "https://fake.example", __import__("pathlib").Path("/tmp"), [], images=False, fetch_pages=False)
    assert len(recs) == 6


def test_letters_matcher():
    m = S.letters_matcher("A")
    assert m("Abingdon Co") and m("abingdon-co") and not m("Baltic")
    m = S.letters_matcher("a-h")
    assert all(map(m, ["Abingdon", "Baltic", "halios", "Farer"]))
    assert not any(map(m, ["Islander", "Zelos", "1977"]))
    m = S.letters_matcher("A-C,M,X-Z")
    assert all(map(m, ["Aragon", "Brew", "Ciga", "Monta", "Xeric", "Zelos"]))
    assert not any(map(m, ["Dan Henry", "Nodus", "Wasson"]))
    assert S.letters_matcher("#")("1977") and not S.letters_matcher("#")("Nodus")
    assert S.letters_matcher("0-9")("22 Studio")
    assert S.letters_matcher("H-A")("Farer")          # reversed range still works
    assert S.letters_matcher(None)("anything") and S.letters_matcher("")("anything")
    assert not S.letters_matcher("A")("") and not S.letters_matcher("A")(None)


def test_letters_rejects_junk():
    import pytest
    with pytest.raises(SystemExit): S.letters_matcher("A--H")
    with pytest.raises(SystemExit): S.letters_matcher("abc")


def test_photos_on_the_store_host_keep_the_full_delay(monkeypatch):
    """A CDN photo may go fast; one served by the shop itself must not."""
    waits = []
    monkeypatch.setattr(S, "_space_out", lambda host, delay: waits.append((host, delay)))
    monkeypatch.setattr(S.SESSION, "get", lambda u, **k: mock.Mock(status_code=200, raise_for_status=lambda: None))
    monkeypatch.setattr(S, "DELAY", 1.0)
    S.get("https://shop.example/products/x")                      # marks shop.example as a store
    S.get("https://cdn.shopify.com/a.jpg", delay=0.15)            # someone else's CDN: quick
    S.get("https://shop.example/img/a.jpg", delay=0.15)           # the shop's own box: full delay
    assert waits == [("shop.example", 1.0), ("cdn.shopify.com", 0.15), ("shop.example", 1.0)]


def test_space_out_keeps_requests_to_one_host_apart():
    import time as _t
    S._HOSTS.clear()
    t0 = _t.monotonic()
    S._space_out("h.example", 0.25)           # first ever request: must not wait at all
    assert _t.monotonic() - t0 < 0.1, "the first request to a host should go straight through"
    S._space_out("h.example", 0.25)           # second: waits out the gap
    assert 0.2 <= _t.monotonic() - t0 < 0.9
    t1 = _t.monotonic()
    S._space_out("other.example", 0.25)       # a different host does not wait on the first
    assert _t.monotonic() - t1 < 0.1


def test_space_out_does_not_spin_on_a_fresh_host():
    """The gap was once computed against a default derived from `now`, which left a
    rounding crumb above zero and span forever instead of returning."""
    import time as _t
    for delay in (0.0, 0.15, 1.0, 0.3333333333):
        S._HOSTS.clear()
        t0 = _t.monotonic()
        S._space_out("fresh.example", delay)
        assert _t.monotonic() - t0 < 0.1, f"spun on a fresh host with delay={delay}"


# ---- nulls in a Shopify feed ----

def test_a_product_with_no_description_does_not_crash():
    """Shopify sends null, not "", for an empty field. `"<" in None` used to raise."""
    assert S.parse_specs(None)["size"] is None
    assert S.parse_specs(None, None)["size"] is None
    assert S.parse_specs("<p>Case size: 40mm</p>", None)["size"] == 40.0


def test_is_watch_survives_null_fields():
    assert S.is_watch({"title": "Diver 40mm Automatic", "tags": None, "body_html": None, "product_type": None})
    assert S.is_watch({"title": None, "tags": ["watch"], "body_html": None}) is True
    assert S.is_watch({"title": None, "tags": None, "body_html": None, "product_type": None}) is False


def test_to_record_survives_null_fields():
    p = {"title": None, "handle": "x", "body_html": None, "variants": [], "images": [], "options": []}
    r = S.to_record("B", "https://b.example", p)
    assert r["name"] == "" and r["url"] == "https://b.example/products/x" and r["price"] is None


def test_scrape_site_keeps_going_past_a_null_description(monkeypatch, tmp_path):
    good = {"title": "Ranger 40mm Automatic", "handle": "a", "body_html": "<p>Case size: 40mm. Lug width: 20mm.</p>",
            "variants": [{"id": 1, "title": "Default Title", "price": "300.00", "available": True}], "images": [], "options": []}
    null = {"title": "Scout 38mm Automatic", "handle": "b", "body_html": None, "tags": None,
            "variants": [{"id": 2, "title": "Default Title", "price": "250.00", "available": True}], "images": [], "options": []}
    class R:
        def __init__(s, d): s._d = d; s.text = "<html></html>"
        def json(s): return s._d
    def fake(url, **kw):
        if url.endswith("meta.json"): return R({"currency": "USD"})
        if url.endswith("products.json"):
            return R({"products": [good, null] if kw.get("params", {}).get("page", 1) == 1 else []})
        return R({})
    monkeypatch.setattr(S, "get", fake)
    sk = []
    out = S.scrape_site("b", "B", "https://b.example", tmp_path, sk, images=False)
    assert [w["name"] for w in out] == ["Ranger 40mm Automatic", "Scout 38mm Automatic"]
    assert not sk

def test_to_record_carries_country():
    p = {"title": "Field Watch", "handle": "field-watch", "images": [], "variants": [{"price": "100"}], "options": []}
    rec = S.to_record("Acme", "https://acme.example", p, "USD", None, country="United States")
    assert rec["country"] == "United States"


def prod(title, vendor):
    return {"title": title + " Watch", "vendor": vendor, "tags": [], "product_type": "Watch", "body_html": ""}

def test_aggregator_detected_by_vendor():
    shop = [prod(f"Dive {i}", v) for v in ("Seiko", "Orient", "Citizen", "Bertucci", "Islander") for i in range(4)]
    assert {"seiko", "orient", "citizen"} <= set(S.aggregator_vendors(shop))

def test_single_brand_store_is_not_aggregator():
    own = [prod(f"Model {i}", "Wasson") for i in range(30)] + [prod("Collab", "Other Brand")]
    assert S.aggregator_vendors(own) == []


def test_other_brands_in_titles():
    names = ["Seiko 5 Sports", "Seiko Presage", "Orient Bambino", "Orient Kamasu", "Citizen Promaster", "Citizen Eco-Drive",
             "Timex Marlin", "Timex Weekender", "Bulova Lunar", "Bulova Precisionist"]
    assert len(S.other_brands_in(names, "Some Reseller")) >= 4
    assert S.other_brands_in(["Seiko Mod Alpha", "Seiko Mod Beta"], "Seiko Mod Co") == []


def _resp(status=200, ctype="image/jpeg", **h):
    return mock.Mock(status_code=status, headers={"content-type": ctype, **h}, close=mock.Mock())

def test_hotlinkable_per_host_and_blocked_cases():
    S._HOTLINK.clear()
    with mock.patch.object(S, "SESSION") as ses, mock.patch.object(S, "_space_out"):
        ses.get.return_value = _resp()
        assert S.hotlinkable("https://cdn.ok.com/a.jpg") is True
        ses.get.return_value = _resp(403)
        assert S.hotlinkable("https://cdn.blocked.com/a.jpg") is False
        ses.get.return_value = _resp(**{"cross-origin-resource-policy": "same-origin"})
        assert S.hotlinkable("https://cdn.corp.com/a.jpg") is False
        assert S.hotlinkable("http://plain.com/a.jpg") is False          # http can't load on an https page
        n = ses.get.call_count
        assert S.hotlinkable("https://cdn.ok.com/b.jpg") is True         # cached per host
        assert ses.get.call_count == n

def test_blocked_hosts_get_thumbnails_and_open_hosts_keep_links(tmp_path):
    from io import BytesIO
    from PIL import Image
    buf = BytesIO(); Image.new("RGB", (2000, 1500), "red").save(buf, "JPEG")
    S._HOTLINK.clear(); S._HOTLINK.update({"open.com": True, "closed.com": False})
    rec = {"image_url": "https://closed.com/a.jpg", "variants": [{"image_url": "https://open.com/b.jpg"}], "images": [{"url": "https://closed.com/g.jpg"}]}
    with mock.patch.object(S, "get", return_value=mock.Mock(content=buf.getvalue())):
        S.download_images(rec, tmp_path)
    assert rec["image"].startswith("images/") and rec["image"].endswith(".webp")
    assert rec["variants"][0]["image"] is None                           # linked directly
    assert rec["images"][0]["local"] is None                             # gallery is not downloaded
    thumb = Image.open(tmp_path / rec["image"].split("/")[1]); assert max(thumb.size) == 400


def test_build_site_slims_and_limits(tmp_path, monkeypatch):
    import build_site, json
    monkeypatch.chdir(tmp_path)
    (tmp_path / "images").mkdir(); (tmp_path / "images" / "a.webp").write_bytes(b"x")
    (tmp_path / "index.html").write_text("<html>")
    (tmp_path / "watches.json").write_text(json.dumps([{"name": "A", "images": [{"url": "g"}], "spec_source": "page",
                                                       "variants": [{"name": "v", "sku": "S1", "price": 1}]}]))
    monkeypatch.setattr(build_site.review, "reason", lambda w: None)   # bare test records would be held for review
    build_site.main("dist")
    w = json.loads((tmp_path / "dist" / "watches.json").read_text())
    assert w == [{"name": "A", "variants": [{"name": "v", "price": 1}], "display": "Analog", "id": build_site.watch_id("A"), "kind": "Wristwatch"}]
    assert (tmp_path / "dist" / "images" / "a.webp").exists() and not (tmp_path / "dist" / "scraper.py").exists()
    # big data is split into parts that index.html loads through watches.json
    (tmp_path / "watches.json").write_text(json.dumps([{"name": "W%d" % i, "pad": "x" * 50} for i in range(40)]))
    monkeypatch.setattr(build_site, "LIMIT", 500)
    build_site.main("dist2")
    idx = json.loads((tmp_path / "dist2" / "watches.json").read_text())
    assert len(idx["parts"]) >= 2
    got = [w for p in idx["parts"] for w in json.loads((tmp_path / "dist2" / p).read_text())]
    assert [w["name"] for w in got] == ["W%d" % i for i in range(40)]


def test_collection_names_as_vendor_are_not_a_reseller():
    shop = [prod(f"Model {i}", v) for v in ("Reef Diver", "Fleuss Automatic", "40 mm") for i in range(6)]
    assert S.aggregator_vendors(shop, own="Acme") == []

def test_own_name_vendor_is_ignored():
    shop = [prod(f"Model {i}", "Seiko") for i in range(6)] + [prod(f"Other {i}", "Orient") for i in range(3)]
    assert S.aggregator_vendors(shop, own="Seiko") == []

def test_model_named_watch_is_a_candidate_but_strap_is_not():
    assert S.is_watch_candidate({"title": "Caribe - Sunrise Orange", "product_type": "", "tags": []})
    assert not S.is_watch_candidate({"title": "Leather Strap 22mm", "product_type": "Straps", "tags": []})
    assert not S.is_watch_candidate({"title": "Gift Card", "product_type": "", "tags": []})

def test_watch_evidence():
    assert S.has_watch_evidence({"size": "40mm"})
    assert not S.has_watch_evidence({"size": None, "thick": None})


def test_pattern_product_urls_finds_unlabelled_product_family():
    import generic_adapter as G
    urls = [f"https://acme.example/en/{n}" for n in ("about", "contact")] + [f"https://acme.example/en/diver-{i}" for i in range(12)] \
        + ["https://acme.example/en/page-2", "https://acme.example/blog/hello-world"]
    got = G.product_urls(urls, "https://acme.example/en")
    assert len(got) == 12 and all("diver-" in u for u in got)

def test_pattern_product_urls_ignores_small_sites():
    import generic_adapter as G
    assert G.product_urls(["https://a.example/one-page", "https://a.example/two-page"], "https://a.example") == []


def test_address_variants():
    import generic_adapter as G
    v = G.address_variants("https://www.bellross.com/us")
    assert v[0] == "https://www.bellross.com/us" and "https://www.bellross.com" in v and "https://bellross.com" in v
    assert G.address_variants("alohawatch.com")[1].startswith("https://alohawatch.com")


def test_vendor_filter_keeps_only_that_brand_on_a_shared_store(monkeypatch):
    prods = [{"title": f"{v} Model {i} Automatic Watch 40mm", "handle": f"{v}{i}", "vendor": v, "product_type": "Watch",
              "body_html": "<p>40mm case. 20mm lug width. Automatic.</p>",
              "variants": [{"id": i, "title": "Default Title", "price": "120.00", "available": True}], "images": []}
             for v in ("MERKUR", "SEIZENN", "PIERRE PAULIN", "Other") for i in range(4)]
    class R:
        def __init__(s, d): s.d = d; s.text = ""
        def json(s): return s.d
    def fake_get(url, **kw):
        if url.endswith("/meta.json"): return R({"currency": "USD"})
        if url.endswith("/products.json"): return R({"products": prods if kw.get("params", {}).get("page", 1) == 1 else []})
        return R({})
    monkeypatch.setattr(S, "get", fake_get)
    # without a filter the store sells several known brands (Seizenn, Pierre Paulin are in brands_extra.json): skipped as a reseller
    sk = []
    assert S.scrape_site("m", "Merkur", "https://watchmerkur.example", __import__("pathlib").Path("/tmp"), sk, images=False, fetch_pages=False) == []
    assert "reseller" in sk[-1]
    recs = S.scrape_site("m", "Merkur", "https://watchmerkur.example", __import__("pathlib").Path("/tmp"), [], images=False, fetch_pages=False, vendor="Merkur")
    assert len(recs) == 4 and all(r["brand"] == "Merkur" for r in recs)
    sk = []
    assert S.scrape_site("m", "Nope", "https://watchmerkur.example", __import__("pathlib").Path("/tmp"), sk, images=False, fetch_pages=False, vendor="Nope") == []
    assert "no products with vendor/title matching" in sk[-1]


def test_pick_products_splits_a_store_whose_vendor_field_is_wrong():
    # watchmerkur.com tags its sister brands' watches with the house vendor, so titles decide
    prods = [{"title": t, "vendor": v} for t, v in [
        ("Merkur Field Watch", "MERKUR"), ("MERKUR Jump Hour", "merkur"), ("Seizenn W10 A", "merkur"),
        ("42mm PIERRE PAULIN Jumping Hour Watch", "MERKUR"), ("Sugess Chronograph Watch", "Sugess"), ("Crossline", "Sugess")]]
    sis = ["Seizenn", "Pierre Paulin", "Sugess"]
    names = lambda pick: [p["title"] for p in S.pick_products(prods, pick)]
    assert names(S.pick_of({"vendor": "Merkur", "title_not": sis})) == ["Merkur Field Watch", "MERKUR Jump Hour"]
    assert names(S.pick_of({"vendor": "Seizenn", "title_has": "Seizenn"})) == ["Seizenn W10 A"]
    assert names(S.pick_of({"vendor": "Pierre Paulin", "title_has": ["Pierre Paulin"]})) == ["42mm PIERRE PAULIN Jumping Hour Watch"]
    assert names(S.pick_of({"vendor": "Sugess", "title_has": ["Sugess"]})) == ["Sugess Chronograph Watch", "Crossline"]
    assert S.pick_of({"name": "Plain"}) is None and S.pick_products(prods, None) == prods
    assert names("Sugess") == ["Sugess Chronograph Watch", "Crossline"]      # a bare vendor string still works


def test_brands_extra_shared_stores_give_each_watch_one_brand():
    import json
    extra = json.load(open("brands_extra.json"))
    cases = {"https://watchmerkur.com": ["Merkur Salmon Watch", "MERKUR Jump Hour", "Seizenn California Blue", "Pierre Paulin Panda White"],
             "https://www.sugessofficial.com": ["Sugess S481.P", "Seestern S435-2.SKS"]}
    for site, titles in cases.items():
        rows = [r for r in extra if r["site"] == site]
        for t in titles:
            owners = [r["name"] for r in rows if S.pick_products([{"title": t, "vendor": "Sugess" if "sugess" in site else "MERKUR"}], S.pick_of(r))]
            assert len(owners) == 1, (site, t, owners)


def test_model_ref():
    assert S.model_ref("Seestern S435-2.SKS") == "S435-2"
    assert S.model_ref("Seestern S435-2 Professional Diver Green Dial") == "S435-2"
    assert S.model_ref("Sugess S481.P") == "S481"
    assert S.model_ref("Sugess S481 Purple Crystalline Glaze Enamel Dial Automatic (Seagull ST2130 movement)") == "S481"
    assert S.model_ref("42mm Field Watch NH35A") is None


def test_reseller_offers(monkeypatch):
    res = [{"title": "Sugess S481 Purple Enamel Dial Automatic", "handle": "s481-purple", "vendor": "Sugess", "variants": [{"price": "259.00"}]},
           {"title": "Sugess S481 Red Enamel Dial Automatic", "handle": "s481-red", "vendor": "Sugess", "variants": [{"price": "249.00"}]},
           {"title": "Seestern S435-2 Diver Green Dial Bracelet", "handle": "s435-b", "vendor": "Sugess", "variants": [{"price": "269.00"}]},
           {"title": "Seestern S435-2 Diver Green Dial Rubber", "handle": "s435-r", "vendor": "Sugess", "variants": [{"price": "249.00"}]},
           {"title": "Sugess S999 Moonphase", "handle": "s999", "vendor": "Sugess", "variants": [{"price": "0.00"}]}]
    monkeypatch.setattr(S, "shopify_products", lambda base: iter(res))
    S._FEEDS.clear()
    monkeypatch.setattr(S, "store_currency", lambda base: "USD")
    recs = [{"name": "Sugess S481.P", "dial_color": ["Purple"]}, {"name": "Sugess S481.X"}, {"name": "Sugess S777.A"}, {"name": "Sugess S999"}]
    pick = {"vendor": "Sugess", "title_not": ["Seestern"]}
    assert S.reseller_offers(recs, {"name": "sugesswatch.com", "site": "https://www.sugesswatch.com"}, pick, []) == 2
    assert recs[0]["offers"] == [{"store": "sugesswatch.com", "url": "https://www.sugesswatch.com/products/s481-purple", "price": 259.0, "currency": "USD", "from": False}]
    assert recs[1]["offers"][0]["from"] is True and recs[1]["offers"][0]["price"] == 249.0 and "search?q=S481" in recs[1]["offers"][0]["url"]
    assert "offers" not in recs[2] and "offers" not in recs[3]       # no match / zero price
    sea = [{"name": "Seestern S435-2.SKS"}]
    S.reseller_offers(sea, {"site": "https://www.sugesswatch.com"}, {"vendor": "Seestern", "title_has": ["Seestern"]}, [])
    assert sea[0]["offers"][0]["store"] == "sugesswatch.com" and sea[0]["offers"][0]["from"] and sea[0]["offers"][0]["price"] == 249.0
    S.reseller_offers(recs, {"name": "sugesswatch.com", "site": "https://www.sugesswatch.com"}, pick, [])
    assert len(recs[0]["offers"]) == 1                                 # re-running replaces, never duplicates


def test_unchanged_products_are_reused_without_requests(monkeypatch, tmp_path):
    prods = [{"title": "Field Watch 40mm Automatic", "handle": "fw", "vendor": "B", "product_type": "Watch", "updated_at": "2026-12-01T00:00:00Z",
              "body_html": "<p>40mm case. 20mm lug width. Automatic.</p>",
              "variants": [{"id": 1, "title": "Default Title", "price": "150.00", "available": False}], "images": []}]
    calls = []
    class R:
        def __init__(s, d): s.d = d; s.text = ""
        def json(s): return s.d
    def fake_get(url, **kw):
        calls.append(url)
        if url.endswith("/meta.json"): return R({"currency": "USD"})
        if url.endswith("/products.json"): return R({"products": prods if kw.get("params", {}).get("page", 1) == 1 else []})
        return R({})
    monkeypatch.setattr(S, "get", fake_get)
    prev = {"https://b.example/products/fw": {"brand": "B", "name": "Field Watch", "url": "https://b.example/products/fw", "price": 120.0,
            "available": True, "updated_at": "2026-12-01T00:00:00Z", "parser": S.PARSER_VERSION, "size": 40, "image": None}}
    recs = S.scrape_site("b", "B", "https://b.example", tmp_path / "images", [], images=False, previous=prev)
    assert len(recs) == 1 and recs[0]["size"] == 40 and recs[0]["price"] == 150.0 and recs[0]["available"] is False
    assert not any("/products/fw" in c for c in calls)            # no product page request
    prev["https://b.example/products/fw"]["updated_at"] = "older"
    S._FEEDS.clear()
    recs = S.scrape_site("b", "B", "https://b.example", tmp_path / "images", [], images=False, previous=prev)
    assert recs[0]["updated_at"] == "2026-12-01T00:00:00Z" and recs[0]["parser"] == S.PARSER_VERSION


def test_load_previous_reads_manifest(tmp_path):
    import json
    (tmp_path / "watches-0.json").write_text(json.dumps([{"url": "u1"}, {"url": "u2"}]))
    (tmp_path / "watches.json").write_text(json.dumps({"parts": ["watches-0.json"]}))
    assert set(S.load_previous(tmp_path / "watches.json")) == {"u1", "u2"}
    assert S.load_previous(tmp_path / "missing.json") == {}


def test_price_from_page_text():
    assert S.price_from_text("Price €9,950 / USD $11,700 inquire") == (11700.0, "USD")
    assert S.price_from_text("only €9,950") == (9950.0, "EUR")
    assert S.price_from_text("0.00 EUR") is None


# ------------------------------------------------------------------ weekly light pass
def _light_store(monkeypatch, products, fetched):
    class R:
        def __init__(s, d=None, text="<html></html>"): s._d, s.text, s.content = d, text, b""
        def json(s): return s._d
    def fake(url, **kw):
        if url.endswith("meta.json"): return R({"currency": "USD"})
        if url.endswith("products.json"): return R({"products": products if kw.get("params", {}).get("page", 1) == 1 else []})
        fetched.append(url); return R()
    monkeypatch.setattr(S, "get", fake)
    monkeypatch.setattr(S, "_FEEDS", {})

def _lp(handle, title, price, available, updated):
    return {"title": title, "handle": handle, "updated_at": updated, "body_html": "<p>Case size: 40mm. Lug width: 20mm.</p>",
            "variants": [{"id": hash(handle) % 10**6, "title": "Default Title", "price": price, "available": available}],
            "images": [], "options": []}

def test_light_pass_refreshes_known_watches_without_page_fetches_and_reads_new_ones(monkeypatch, tmp_path):
    base = "https://b.example"
    old = S.to_record("B", base, _lp("ranger", "Ranger 40mm Automatic", "300.00", True, "2026-11-01T00:00:00Z"))
    previous = {old["url"]: old}
    feed = [_lp("ranger", "Ranger 40mm Automatic", "350.00", False, "2026-12-08T00:00:00Z"),   # edited since: price up, sold out
            _lp("scout", "Scout 38mm Automatic", "250.00", True, "2026-12-08T00:00:00Z")]       # not seen before
    fetched = []
    _light_store(monkeypatch, feed, fetched)
    monkeypatch.setattr(S, "LIGHT", True)
    out = S.scrape_site("b", "B", base, tmp_path, [], images=False, previous=previous)
    by = {w["name"]: w for w in out}
    assert by["Ranger 40mm Automatic"]["price"] == 350.0 and by["Ranger 40mm Automatic"]["available"] is False
    assert by["Ranger 40mm Automatic"]["updated_at"] == "2026-11-01T00:00:00Z"        # left old, so the monthly pass re-reads it
    assert by["Scout 38mm Automatic"]["price"] == 250.0
    assert any("scout" in u for u in fetched) and not any("ranger" in u for u in fetched)   # only the new watch costs a page fetch

def test_without_light_an_edited_product_is_read_again(monkeypatch, tmp_path):
    base = "https://b.example"
    old = S.to_record("B", base, _lp("ranger", "Ranger 40mm Automatic", "300.00", True, "2026-11-01T00:00:00Z"))
    fetched = []
    _light_store(monkeypatch, [_lp("ranger", "Ranger 40mm Automatic", "350.00", True, "2026-12-08T00:00:00Z")], fetched)
    monkeypatch.setattr(S, "LIGHT", False)
    S.scrape_site("b", "B", base, tmp_path, [], images=False, previous={old["url"]: old})
    assert any("ranger" in u for u in fetched)                                          # the contrast that proves the test above

def test_light_needs_a_previous_scrape_and_refuses_full(monkeypatch, tmp_path):
    import pytest
    monkeypatch.setattr("sys.argv", ["scraper.py", "--light", "--registry", str(tmp_path / "r.json"), "--out", str(tmp_path / "w.json")])
    with pytest.raises(SystemExit) as e: S.main()
    assert "earlier scrape" in str(e.value)
    monkeypatch.setattr("sys.argv", ["scraper.py", "--light", "--full", "--out", str(tmp_path / "w.json")])
    with pytest.raises(SystemExit) as e: S.main()
    assert e.value.code == 2
    monkeypatch.setattr(S, "LIGHT", False)


def test_menu_links_are_not_specs():
    """A shop menu ('Chronograph Watch', 'GMT Watch') sat in the no-heading fallback and became every watch's complications."""
    html = ("<html><body><nav><a>Home</a><a>Shop All</a><a>Chronograph Watch</a><a>GMT Watch</a><a>Dive Watch</a><a>Collections</a></nav>"
            "<h1>AD2080 Diver</h1><p>Case size: 42 mm</p><p>Automatic</p><p>Sapphire crystal</p><p>Screw down crown</p><p>Exhibition caseback</p></body></html>")
    s = S.parse_specs(S.spec_text(html), "AD2080 Diver")
    assert s["comps"] == [] and s["size"] == 42
    assert "Sapphire crystal" in S.spec_text(html)        # a run of short spec lines is not a menu


def test_a_real_chronograph_line_still_reads():
    html = "<html><body><h1>Racer</h1><p>Case size: 40 mm</p><p>Quartz chronograph with date</p></body></html>"
    assert "Chronograph" in S.parse_specs(S.spec_text(html), "Racer")["comps"]


def test_blurb_is_the_makers_prose_or_nothing():
    body = ("<p>Archive: SOND is a quartz field watch drawn from Swedish military archives. It is made to be worn daily and repaired easily by any watchmaker.</p>"
            "<p>Case size: 38 mm</p><p>Free shipping on orders over $100, delivered in 3-5 days with a two year warranty.</p>")
    b = S.blurb(S.text_of(body), "Archive: SOND-Green")
    assert "Swedish military archives" in b
    assert "shipping" not in b and "Case size" not in b and len(b) <= 301
    assert S.blurb(S.text_of("<p>Case size: 38 mm</p><p>Movement: Quartz</p><p>Free shipping on all orders over $100 worldwide.</p>")) is None
    assert S.blurb("") is None and S.blurb(None) is None


def test_blurb_is_three_or_four_sentences_without_dimensions():
    body = ("<p>The Alpha is a field watch drawn from old Swedish military archives and made to be worn daily. "
            "It has a 38 mm case and a 20 mm lug width for easy strap changes. "
            "Its dial is printed in layers, which gives the numerals depth you notice when the light moves across it. "
            "The strap is a soft woven fabric that dries quickly after a swim or a shower. "
            "Every watch is assembled by hand in a small workshop and checked before it ships to you. "
            "A sixth sentence that must not appear because only four are kept here.</p>")
    b = S.blurb(S.text_of(body))
    assert b.count(". ") == 3 and "38 mm" not in b and "sixth" not in b and "layers" in b and len(b) <= 650

# ---- quality-gate work (10 Dec 2026): facts that sit in prose, and product photos behind structured data ----
def test_prose_water_resistance_and_named_calibre():
    t = ("The 42mm stainless steel case pairs with a rotating bezel and the dependable Swiss SW200-1 automatic movement. "
         "Water-resistant to 200 meters, it keeps going.")
    s = S.parse_specs(t, "Glycine Lagunare 42mm Automatic")
    assert s["wr"] == 200 and s["mov_model"] == "SW200-1"
    assert S.parse_specs("Waterproof up to 100 metres.")["wr"] == 100
    assert S.parse_specs("It resists 50 meters of water pressure.")["wr"] == 50
    assert S.parse_specs("Water resistance: 5 ATM")["wr"] == 50                      # unchanged: units still win
    assert S.parse_specs("Choose the NH35 or the SW200-1 movement")["mov_model"] is None   # two calibres named: don't guess


def test_a_brand_can_be_read_from_one_collection(monkeypatch):
    import scraper
    seen = []
    class R:
        def __init__(self, items): self.items = items
        def json(self): return {"products": self.items}
    def fake(url, params=None, **kw):
        seen.append(url); return R([{"title": "x"}] if params["page"] == 1 else [])
    monkeypatch.setattr(scraper, "get", fake)
    assert len(list(scraper.shopify_products("https://shop.example", "novelty-wrist-watches"))) == 1
    assert seen[0] == "https://shop.example/collections/novelty-wrist-watches/products.json"
    assert scraper.pick_of({"collection": "novelty-wrist-watches"}) == {"collection": "novelty-wrist-watches"}


def test_date_is_the_watchs_own():
    from scraper import says_date
    for t in ("date window at 3 o'clock", "date: 6 o'clock window", "hours, minutes, seconds, date", "automatic with date", "quick-set date"): assert says_date(t), t
    for t in ("within 14 days of the date of delivery", "24 months from the date of purchase", "release date", "miyota 9039 no-date movement", "stay up to date on the latest",
              "sort by featured best selling date, new to old", "the most accomplished to date.", "à compter de la date d’achat", "an anniversary date or a name", "calibration (no date) top line"):
        assert not says_date(t), t
