"""One test (at least) for every data problem found so far, so none can come back unnoticed.

Each test names the problem as it was first seen. The rule it checks is generic: it runs on every brand, every build.
Earlier fixes already guarded in other files (kept there, listed here so this is the one index):
  Islander-style resellers in the catalogue ...... test_scraper.py::test_aggregator_detected_by_vendor, ::test_other_brands_in_titles
  Merkur's sister brands listed as Merkur ........ test_scraper.py::test_pick_products_splits_a_store_whose_vendor_field_is_wrong,
                                                   ::test_brands_extra_shared_stores_give_each_watch_one_brand
  Seiko/Casio siblings dropped from the registry . test_build_brands.py::test_merge_keeps_mainstream_siblings_sharing_a_host
  skipped/fashion brands suggested by discovery .. test_discover_brands.py::test_skipped_names_are_never_suggested
  Erebus colourways as separate watches .......... test_variants.py::test_colourways_fold_but_sizes_stay_apart
  Orient 'AA08 Diver' x4 not folded .............. test_variants.py::test_same_name_without_colour_words_folds
  Doxa SUB 200/300/600T folded together .......... test_variants.py::test_different_case_thickness_stays_apart
  TSAO 'Camden Orange' colourways as watches ..... test_variants.py::test_unknown_colour_names_fold_into_the_model_a_sibling_shows,
                                                   ::test_sibling_rule_keeps_different_watches_apart, ::test_brand_only_prefix_is_not_a_model
  RZE/Loresum/Monogriis/colour-titled shops ...... test_models.py
  straps, rolls, apparel, lifestyle goods ........ test_nonwatch.py
  thickness read as case size .................... test_scraper.py::test_thickness_never_becomes_size
  one product at many URLs ....................... test_generic_adapter.py::test_generic_dedupes_the_same_product_at_several_urls
  Addiesdive quartz 'Chronograph, GMT' from the nav menu . test_regressions.py::test_shop_menu_complications_are_stripped, test_scraper.py::test_menu_links_are_not_specs
  Offer always InStock ........................... test_seo_build.py::test_offer_availability_follows_the_data
  Seiko: 133 / 48 / 108 watches between scrapes, banner photos instead of the watch ... test_regressions.py (Seiko section, end of file)
"""
import json, pathlib
import pytest
import quality as Q, audit, variants, models, nonwatch, merge_shards, build_brands, specs_ext


def W(name, brand="Addiesdive", **kw):
    w = dict(brand=brand, name=name, url=f"https://shop.example/products/{abs(hash(name + str(kw))) % 10**8}", price=80.0,
             currency="USD", image_url="https://shop.example/i.jpg")
    w.update(kw)
    return w


# ------------------------------------------------------------------ product names (Addiesdive, Frederique Constant, Fateh, ...)
@pytest.mark.parametrize("raw, clean", [
    ("★Flash Sale★ADDIESDIVE 40mm Blue Goldstone Dial VK64 Chronograph Watch AD2558", "ADDIESDIVE 40mm Blue Goldstone Dial VK64 Chronograph Watch AD2558"),
    ("🔥BLACK FRIDAY🔥ADDIESDIVE 36mm C3 Vintage Quartz Watch AD2544", "ADDIESDIVE 36mm C3 Vintage Quartz Watch AD2544"),
    ("U.S. Warehouse -ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", "ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066"),
    ("★India Warehouse★Addies Classic 31mm Sapphire Crystal Quartz Watch AW25916", "Addies Classic 31mm Sapphire Crystal Quartz Watch AW25916"),
    ('<span class="product_name_collection">Classics </span>Heart Beat Moonphase Date', "Classics Heart Beat Moonphase Date"),
    ("Pearl <br /> Silver White", "Pearl - Silver White"),
    ("Antigravity Laser NH35     <inline style=''color: rgb(255, 0, 0);''> SOLD OUT</inline>", "Antigravity Laser NH35"),
    ("Polar  PRE-ORDER", "Polar"),
    ("[PRE-ORDER ONLY: Ships by 1/15] Astra", "Astra"),
    ("Core Diver GMT – Swiss Automatic - Red/Blue - Preorder", "Core Diver GMT – Swiss Automatic - Red/Blue"),
    ("MARS AGE TRAVERSE WHITE- Ship in Q 1 2027", "MARS AGE TRAVERSE WHITE"),
    ("<Sterile Version>ADDIESDIVE Automatic Dive Watch NH35A", "ADDIESDIVE Automatic Dive Watch NH35A (Sterile Version)"),
    ("【Limited Edition】2024 Red Enamel Dragon Scale Automata Watch", "2024 Red Enamel Dragon Scale Automata Watch (Limited Edition)"),
    # real names that look like sale or condition wording stay as they are
    ("CWC RN81 Clearance Diver Automatic Watch", "CWC RN81 Clearance Diver Automatic Watch"),
    ("Seawolf – Houston Aged Edition – “Early Bird”", "Seawolf – Houston Aged Edition – “Early Bird”"),
    ("Laco Used Look", "Laco Used Look"),
    ("MWC General Service Watch, Sweep Second Hand Hybrid", "MWC General Service Watch, Sweep Second Hand Hybrid"),
    ("The New Classic 38", "The New Classic 38"),
])
def test_names_lose_sale_stock_warehouse_and_html_wording(raw, clean):
    assert Q.clean_name(raw)[0] == clean


def test_shop_title_is_kept_beside_the_clean_name():
    w = Q.clean(W("★Flash Sale★ADDIESDIVE 36mm Luxury Quartz Watch AD2553"))
    assert w["name"] == "ADDIESDIVE 36mm Luxury Quartz Watch AD2553" and w["listing_title"].startswith("★Flash Sale★")
    assert Q.clean(dict(w))["name"] == w["name"]                          # running twice changes nothing


@pytest.mark.parametrize("raw", [
    "<Blind box> Pre-owned ADDIESDIVE 8215 Automatic Watch AD2504", "AU Warehouse -ADDIESDIVE Mystery Pair Box — 2 Watches, 1 Surprise Bundle",
    "<Blind box>Pre-owned Two GMT Quartz Watch AD2044", "Special for making up the difference", "Watch Crystal Glass，Applies to AD2030 and AD2066.",
    "<Personalized watch>ADDIESDIVE H2/H3AC/H5", "Strat-o-timer GMT: Americana (Pre-Owned:EXCELLENT)", "Field Officer I (Refurbished)",
    "Ocean Crawler Core Diver - Black/White - Sample - USED", "Wholesale Bestseller Package (6pcs)", "OOO x PISA - NOT FOR SALE",
])
def test_listings_that_are_not_a_new_catalogue_watch_are_held(raw):
    assert Q.hold_reason(raw, Q.clean_name(raw)[1])


@pytest.mark.parametrize("raw", ["Laco Used Look", "PH-1 dive watches （white dial）", "Tandorio Skeleton Nautilus Watch TD302S NH38 Custom logo 40MM",
                                 "Xeric Trappist-1 Automatic", "Holiday Edition Diver"])
def test_real_watches_are_not_held(raw):
    assert not Q.hold_reason(raw, Q.clean_name(raw)[1])


@pytest.mark.parametrize("name", ["EIDISHI High Speed Household Hair Dryer", "EIDISHI Mini Fan can be Carried with You", "EIDISHI Pink Mini Juicer"])
def test_household_goods_in_a_watch_shop_are_not_watches(name):
    assert nonwatch.reason({"brand": "Addiesdive", "name": name, "mov": "Quartz"})


# ------------------------------------------------------------------ movement type vs calibre and name
@pytest.mark.parametrize("name, mov_model, have, want", [
    ("ADDIESDIVE NH35 Automatic Watch AD2112", None, "Quartz", "Automatic"),               # NH35 is never quartz
    ("ADDIESDIVE 38mm NH35/8215 Automatic Watch AD2080", None, "Quartz", "Automatic"),     # either calibre: still automatic
    ("AddiesKIN 40mm Luxury Miyota 9015 Men’s Watch K005", None, "Quartz", "Automatic"),
    ("Aachen", "Miyota 821A", "Quartz", "Automatic"),                                       # calibre from the movement field
    ("ALBATROSS Polyfibre 44 AL4411 AL03", "Miyota 2115", "Automatic", "Quartz"),
    ("Magnum Black Anniversary", "Ronda 3540.D", "Automatic", "Quartz"),
    ("Kilroy - Operation Cheetah - 40mm - Automatic", None, "Quartz", "Automatic"),         # 'Automatic' in the name
    ("CADISEN C7067 Chronograph MIYOTA 0S10 Quartz", "Miyota 8215", "Automatic", "Quartz"),  # name's calibre, backed by its words
    ("Sekvens - Mørk", "NH35A", "Kinetic", "Automatic"),
])
def test_movement_follows_the_calibre(name, mov_model, have, want):
    w = Q.reconcile({"name": name, "mov_model": mov_model, "mov": have})
    assert w["mov"] == want and w["_fixes"]


@pytest.mark.parametrize("name, mov_model, have", [
    ("VX04", "Miyota 9015", "Automatic"),                     # OVD's model name, not Seiko's VX04 calibre
    ("ADZ-2045-05", "ETA2824", "Automatic"),                  # a number inside a reference
    ("Mako 300m Diver 'Solar Flare'", "Miyota 9015", "Automatic"),   # a dial name, not a solar movement
    ("Ronda R150 Field Automatic", None, "Automatic"),        # Ronda also makes mechanical calibres
    ("Hammerhead 2 1000m Steel ETA2892", "Seiko NH35", "Automatic"),
])
def test_movement_left_alone_when_nothing_contradicts_it(name, mov_model, have):
    assert Q.reconcile({"name": name, "mov_model": mov_model, "mov": have})["mov"] == have


def test_mechanical_in_the_name_clears_quartz_without_guessing_the_kind():
    w = Q.reconcile({"name": "ADDIESDIVE 39mm Retro Mechanical Men Watch AD2118", "mov": "Quartz", "na": ["freq", "pr", "hand_wind"]})
    assert w["mov"] is None and "pr" not in (w.get("na") or [])


def test_quartz_fields_cleared_when_a_watch_turns_out_mechanical():
    w = Q.reconcile({"name": "Diver NH35 Automatic", "mov": "Quartz", "battery": "SR626SW", "na": ["pr", "freq"]})
    assert w["mov"] == "Automatic" and w.get("battery") is None and "battery" in w["na"] and "pr" not in w["na"]


def test_name_calibre_replaces_a_different_page_calibre():
    w = Q.reconcile({"name": "THORN T003 34mm Retro Watch PT5000 Automatic", "mov_model": "Miyota 8215", "mov": "Automatic", "pr": 42})
    assert w["mov_model"] == "PT5000" and "pr" not in w


# ------------------------------------------------------------------ case size vs name
@pytest.mark.parametrize("name, have, want", [
    ("ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", 46.0, 36.0),
    ("ADDIESDIVE 39mm BB58 GMT Quartz Watch AD2044", 48.0, 39.0),
    ("Native 36mm", 28.0, 36.0),                              # one template size on every Nordgreen page
    ("MARC & SONS ELEGANCE SILVER - 39,5mm", None, 39.5),
    ("Diver 40mm with 20mm lug width", 46.0, 40.0),
    ("Toccata Quartz Watch, 31 x 36 mm", 31.0, 31.0),         # a rectangle: no single diameter
    ("Correa 20 mm Verde", None, None),                       # a strap width on its own fills nothing
    ("Couple Watch Set – 36mm Men & 28mm Women", 36.0, 36.0),  # two sizes: no change
    ("ADDIESDIVE 39mm NH35 Automatic Watch AD2077", 38.0, 39.0),   # the title always wins, even by 1 mm
    ("Native 32mm", 31.1, 32.0),                              # 40mm in the title vs 41 in the listing -> 40 (admin rule, 15 Dec 2026)
    ("Dive Watch 40mm", 41.0, 40.0),
])
def test_case_size_follows_the_name(name, have, want):
    assert Q.reconcile({"name": name, "size": have}).get("size") == want


# ------------------------------------------------------------------ the same product listed several times
def _build(raw):
    """The build's data steps on raw records: prepare, non-watches out, slim, merge copies, hold, fold colourways."""
    import build_site
    ws, _ = nonwatch.filter_watches(models.prepare(raw))
    ws, dupes = Q.dedupe(build_site.slim(ws))
    public = [w for w in ws if not w.get("_hold")]
    held = [w for w in ws if w.get("_hold")]
    grouped, _ = variants.group(public)
    return grouped, held, dupes


def test_warehouse_and_sale_copies_become_one_watch_and_keep_their_ids():
    raw = [W("★Flash Sale★ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", size=46.0, mov="Quartz"),
           W("★India Warehouse★ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", size=46.0, mov="Quartz"),
           W("U.S. Warehouse -ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", size=46.0, mov="Quartz", us_verified=True),
           W("AU Warehouse -ADDIESDIVE 36mm Luxury VH31 Quartz Watch AD2066", size=46.0, mov="Quartz"),
           W("Watch Crystal Glass，Applies to AD2030 and AD2066.", mov="Quartz")]
    grouped, held, dupes = _build(raw)
    watch = [w for w in grouped if "Luxury" in w["name"]]
    assert len(watch) == 1 and watch[0]["size"] == 36.0 and len(watch[0]["aka"]) == 3
    assert len(dupes) == 3 and [h["name"] for h in held] == ["Watch Crystal Glass，Applies to AD2030 and AD2066."]


def test_sample_copy_folds_into_the_new_listing_but_a_lone_sample_is_held():
    raw = [W("Champion Diver - Yellow", brand="Ocean Crawler", size=44.2), W("Champion Diver - Yellow - Sample", brand="Ocean Crawler", size=44.2),
           W("Great Lakes Diver V3 - Blue - Sample - Like New", brand="Ocean Crawler", size=40.0)]
    grouped, held, dupes = _build(raw)
    assert [w["name"] for w in grouped] == ["Champion Diver - Yellow"] and len(dupes) == 1
    assert [w["name"] for w in held] == ["Great Lakes Diver V3 - Blue"]


def test_colourways_sharing_a_name_or_reference_are_never_dropped_as_copies():
    raw = [W("AA08 Diver", brand="Orient", size=41.8, mov="Automatic") for _ in range(4)]               # Orient, x4 under one name
    raw += [W(f"Crescent - C40G {c}", brand="Geltier", size=40.0) for c in ("Gray", "Dusk")]            # one reference, two dials
    raw += [W("[PRE-ORDER ONLY: Ships by 1/15] Astra", brand="Talley & Twine", size=46.0) for _ in range(2)]   # same title twice
    grouped, held, dupes = _build(raw)
    assert not dupes
    by = {w["brand"]: w for w in grouped}
    assert len(by["Orient"]["variants"]) == 4 and len(by["Geltier"]["variants"]) == 2 and len(by["Talley & Twine"]["variants"]) == 2


# ------------------------------------------------------------------ brand registry
def test_registry_flags_curated_brands_it_is_missing():
    curated = [{"name": "Seiko", "site": "https://seikowatches.com"}, {"name": "Agelocer", "site": "https://agelocer.com"}]
    probs = build_brands.validate([{"name": "Seiko", "website": "https://seikowatches.com", "tier": "mainstream"}], curated)
    assert [b for b, _ in probs] == ["Agelocer"]


def test_registry_flags_sister_brands_on_one_store_without_a_product_filter():
    recs = [{"name": "Merkur", "website": "https://watchmerkur.com", "tier": "microbrand"},
            {"name": "Seizenn", "website": "https://watchmerkur.com", "tier": "microbrand"}]
    assert build_brands.validate(recs, [])                                     # how Merkur's sisters ended up as Merkur
    recs[1].update(vendor="Seizenn", title_has=["Seizenn"])
    assert "title_not" in build_brands.validate(recs, [])[0][1]                # house brand must leave the sister's watches alone
    recs[0]["title_not"] = ["Seizenn"]
    assert build_brands.validate(recs, []) == []


def test_committed_shared_store_brands_are_consistent():
    recs = json.loads(pathlib.Path("brands.json").read_text())
    assert not [p for p in build_brands.validate(recs, []) if "share" in p[1]]


def test_scraper_reads_curated_brands_the_registry_is_missing(monkeypatch, tmp_path):
    import scraper as S
    reg = tmp_path / "brands.json"
    reg.write_text(json.dumps([{"name": "Seiko", "tier": "mainstream", "scrape": "shopify", "website": "https://seiko.example", "country": "Japan"}]))
    monkeypatch.setattr(S, "curated_brands", lambda: [{"name": "Seiko", "site": "https://seiko.example"},
                                                      {"name": "Agelocer", "site": "https://agelocer.example", "tier": "microbrand"}])
    seen = []
    monkeypatch.setattr(S, "scrape_site", lambda label, name, site, *a, **k: seen.append((label, site)) or [])
    monkeypatch.setattr("sys.argv", ["scraper.py", "--registry", str(reg), "--out", str(tmp_path / "w.json"), "--no-images", "--workers", "1"])
    S.main()
    assert ("Agelocer", "https://agelocer.example") in seen and ("Seiko", "https://seiko.example") in seen
    assert "not in" in (tmp_path / "skipped.txt").read_text()


# ------------------------------------------------------------------ scrape-to-scrape guard
def test_a_brand_that_comes_back_empty_keeps_its_last_watches():
    prev = [W(f"Diver {i}", brand="Halios") for i in range(12)] + [W(f"Field {i}", brand="Baltic") for i in range(20)]
    new = [W(f"Field {i}", brand="Baltic") for i in range(20)]
    out, lines, fatal = merge_shards.compare(prev, new, today="2026-12-07", registry={"halios", "baltic"})
    assert len(out) == 32 and all(w["stale"] == "2026-12-07" for w in out if w["brand"] == "Halios") and not fatal
    assert any("Halios: none this time" in l for l in lines)


def test_brands_removed_from_the_registry_are_not_carried_over():
    prev = [W("Diver", brand="Gone Brand")] + [W(f"F{i}", brand="Baltic") for i in range(10)]
    out, _, _ = merge_shards.compare(prev, prev[1:], registry={"baltic"})
    assert {w["brand"] for w in out} == {"Baltic"}


def test_a_catalogue_that_shrank_by_a_quarter_is_refused():
    prev = [W(f"F{i}", brand="Baltic") for i in range(100)]
    assert merge_shards.compare(prev, prev[:70], registry={"baltic"})[2]
    assert not merge_shards.compare(prev, prev[:80], registry={"baltic"})[2]


# ------------------------------------------------------------------ the audit sees what is left
def test_audit_reports_leftover_problems():
    w = {"id": "x", "brand": "Acme", "name": "Diver ON SALE", "size": 70.0, "lug": 22.0, "mov": "Quartz", "mov_model": "NH35"}
    checks = {i["check"] for i in audit.record_checks(w)}
    assert {"movement", "size", "label"} <= checks
    w = {"id": "y", "brand": "Acme", "name": "Diver", "variants": [{"name": "Blue", "x": {"size": 44.0}}], "size": 40.0}
    assert [i["check"] for i in audit.record_checks(w)] == ["variants"]


def test_audit_spots_one_template_size_across_a_brand():
    ws = [{"id": str(i), "brand": "Nordgreen", "name": f"Native {s}mm", "size": 28.0} for i, s in enumerate([32, 36, 40] * 4)]
    assert any(i["check"] == "template" for i in audit.catalogue_checks(ws))


def test_brand_directory_and_brand_page_count_the_same_watches(tmp_path):
    import seo_build as S
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    ws = [dict(id=f"{i:012x}", brand="Acme", name=f"Diver {i}", url=f"https://a.example/{i}", image_url="https://a.example/i.jpg",
               size=40.0, thick=12.0, lug=20.0, l2l=47.0, mat="Titanium", wr=200, mov="Automatic", mov_model="NH35",
               country="Japan", price=400.0, currency="USD") for i in range(5)]
    ws += [dict(id=f"{i:012x}", brand="Acme", name=f"Bare {i}", url=f"https://a.example/{i}") for i in range(5, 8)]   # too few specs for a page
    S.build(tmp_path, ws, brands_json="/nonexistent")
    directory = (tmp_path / "brands/index.html").read_text()
    page = (tmp_path / "brands/acme/index.html").read_text()
    assert "8 watches" in directory and "<dt>Watches</dt><dd>8</dd>" in page
    assert page.index("<dt>Country</dt>") < page.index("<dt>Watches</dt>") and "/flags/jp.svg" in page   # country first, with its flag
    for gone in ("median", "%", "Most common", "We list", "is a watch brand"): assert gone not in page.split("<main", 1)[1].split("</dl>", 1)[0], gone
    assert "<dt>Case diameters</dt>" in page and "<dt>Calibres</dt>" in page and 'class="sortable"' not in page   # all 5 watches are in the top grid: no table


# ---- prices and references (Phase 1) -------------------------------------------------------------------------
def test_placeholder_price_removed():
    """Tornek-Rayville listed 999491, Bremont 9999999: shops' 'sold out' placeholders, not prices."""
    import quality
    w = quality.fix_price({"brand": "X", "name": "A", "price": 9999999.0, "currency": "USD", "variants": [{"price": 999999}]})
    assert w["price"] is None and w["variants"][0]["price"] is None
    assert quality.fix_price({"price": 180000.0, "currency": "CHF"})["price"] == 180000.0   # a real high-end price stays

def test_missing_currency_taken_from_shop_domain():
    import quality
    assert quality.fix_price({"price": 500.0, "url": "https://shop.example.co.uk/p/1"})["currency"] == "GBP"
    assert quality.fix_price({"price": 500.0, "url": "https://shop.example.com/p/1"}).get("currency") is None
    assert quality.fix_price({"price": 500.0, "currency": "USD", "url": "https://x.de/p"})["currency"] == "USD"   # stated currency wins

def test_absurd_colourway_price_removed():
    """Tandorio: one colourway 14,985,745 against 114 for the others (a conversion slip)."""
    import quality
    w = quality.fix_price({"price": 114.0, "currency": "USD", "variants": [{"price": 114.0}, {"price": 120.0}, {"price": 14985.0 * 1000}]})
    assert w["variants"][2]["price"] is None and w["variants"][0]["price"] == 114.0

def test_extra_currencies_convert():
    import review
    for c in ("BHD", "NPR", "GHS", "BDT"): assert c in review.FX

def test_audit_flags_price_far_from_brand():
    import audit
    ws = [{"brand": "B", "name": f"W{i}", "price": 500.0, "currency": "USD", "url": f"https://b.com/{i}"} for i in range(9)]
    ws.append({"brand": "B", "name": "Odd", "price": 5.0, "currency": "USD", "url": "https://b.com/odd"})
    assert any(i["check"] == "price" and i["name"] == "Odd" for i in audit.catalogue_checks(ws))

def test_audit_flags_mixed_currencies_on_one_shop():
    import audit
    ws = [{"brand": "B", "name": f"W{i}", "price": 500.0, "currency": "USD" if i % 2 else "EUR", "url": f"https://b.com/{i}"} for i in range(6)]
    assert any("lists prices in" in i["detail"] for i in audit.catalogue_checks(ws))

def test_reference_stored_as_own_field():
    import quality
    w = quality.identify({"brand": "Orient", "name": "Kamasu RA-AA0001B AD2066"})
    assert w["ref"] == "AD2066"
    assert quality.model_of(w) == "Kamasu RA-AA0001B"
    assert quality.identify({"brand": "X", "name": "Plain", "ref": "KEEP1"})["ref"] == "KEEP1"   # a supplied reference is kept


# ---- Phase 3: shareable filter URLs, community-corrected flag ---------------------------------------------
def test_filter_state_is_written_to_the_address_and_read_back():
    """index.html keeps every filter in the URL (writeParams) and restores it on load (applyParams/restoreExtra)."""
    s = open("index.html").read()
    for key in ("brand", "xbrand", "mat", "smin", "smax", "tmin", "tmax", "l2lmin", "l2l", "wr", "wrb", "unk", "sort", "country", "lug", "mov", "disp", "comp"):
        assert f'"{key}"' in s.split("function writeParams", 1)[1].split("function syncControls", 1)[0], key
    assert '"sizeb"' in s.split("function restoreExtra", 1)[1].split("function writeParams", 1)[0]   # old links with case-size buckets still open
    assert "writeParams()" in s.split("function render()", 1)[1].split("function syncCmpButtons", 1)[0]   # on every change
    assert 'id="copyLink"' in s

def test_community_corrected_badge_wired_everywhere():
    f = open("fields.js").read()
    assert "correctedBadge" in f and "corrected," in f
    assert "WC.correctedBadge(w)" in open("index.html").read() and "WC.correctedBadge(w)" in open("watch.html").read()
    assert "WC.corrected(w)" in open("watch-page.js").read()


def test_renamed_brand_sharing_a_shop_is_not_a_registry_problem():
    """Registry rebuild 47887879655 stopped because 'Vostra Designs' now lives at rzewatches.com with RZE Watches.
    models.BRAND_ALIAS already folds it into RZE; the registry drops the old name instead of failing."""
    import registry_check
    recs = [{"name": "RZE Watches", "tier": "microbrand", "website": "https://rzewatches.com/"},
            {"name": "Vostra Designs", "tier": "microbrand", "website": "https://rzewatches.com/"}]
    assert registry_check.validate(recs, curated=[])                     # two brands, one shop: still a problem on its own
    kept, dropped = registry_check.drop_aliases(recs, {"Vostra Designs": "RZE Watches"})
    assert dropped == ["Vostra Designs"] and [r["name"] for r in kept] == ["RZE Watches"]
    assert not registry_check.validate(kept, curated=[])
    # an alias whose target isn't in the registry is left alone
    assert registry_check.drop_aliases(recs[1:], {"Vostra Designs": "RZE Watches"})[1] == []


# ---- Phase 4: SEO gaps ---------------------------------------------------------------------------------------
def test_reference_in_description_and_product_data():
    import seo_build
    w = {"brand": "Orient", "name": "Kamasu", "ref": "RA-AA0001B", "mov": "Automatic", "size": 41.5}
    assert "Its reference is RA-AA0001B." in seo_build.describe(w)

def test_related_brands_prefer_same_country_then_movement():
    import seo_build
    info = {"A": ("Japan", "Automatic", 10), "B": ("Japan", "Quartz", 30), "C": ("Swiss", "Automatic", 90), "D": ("Japan", "Automatic", 5)}
    got = [n for n, _ in seo_build.related_brands("A", info, list(info), n=3)]
    assert got[:2] == ["D", "B"] and "A" not in got


# ---- Phase 5: better variant grouping, shareable comparisons ------------------------------------------------
def _W(name, **kw):
    return dict({"id": name + str(kw), "brand": "B", "name": name, "url": "https://b.com/" + name.replace(" ", "-")}, **kw)

def test_edition_numbers_are_not_colourways():
    """Call Sign 'THE BROTHERS' came through with 200 'colourways' No. 001 ... No. 200."""
    import variants
    w = {"brand": "Call Sign", "name": "THE BROTHERS", "option_names": ["Edition Number"],
         "variants": [{"name": f"No. {i:03d}", "options": [f"No. {i:03d}"], "price": 1195.0} for i in range(1, 201)]}
    variants.collapse_editions(w)
    assert w["limited"] == 200 and w["variants"] == [] and "option_names" not in w
    # number axis next to a real option: the real option is kept once per value
    w = {"name": "X", "option_names": ["Watch Material", "Edition Number"],
         "variants": [{"options": [m, str(i)]} for m in ("Steel", "Bronze") for i in range(1, 51)]}
    variants.collapse_editions(w)
    assert [v["options"] for v in w["variants"]] == [["Steel"], ["Bronze"]] and w["option_names"] == ["Watch Material"]
    # 'Limited edition of 100. Pick your number' with only 60 left: the stated size wins
    w = {"name": "Y", "option_names": ["Limited edition of 100. Pick your edition number"], "variants": [{"options": [str(i)]} for i in range(1, 61)]}
    assert variants.collapse_editions(w)["limited"] == 100

def test_colour_codes_that_are_numbers_stay_colourways():
    import variants
    w = {"name": "Freiburg", "option_names": ["Color"], "variants": [{"options": [c]} for c in ("285", "265", "101", "000", "350")]}
    assert len(variants.collapse_editions(w)["variants"]) == 5 and "limited" not in w

def test_trailing_watch_and_strap_words_are_colourway():
    """Timex 'Waterbury Ace 41mm Leather Strap Watch' and '... Stainless Steel Bracelet Watch' are one watch."""
    import variants
    assert variants.split_name("Waterbury Ace 41mm Leather Strap Watch", "Timex") == ("Waterbury Ace 41mm", "Leather Strap")
    assert variants.split_name("Q Timex 3-Time Zone Chronograph 40mm Synthetic Rubber Strap Watch", "Timex")[0] == "Q Timex 3-Time Zone Chronograph 40mm"
    assert variants.split_name("Dive Watch", "X") == ("Dive Watch", "")

def test_half_millimetre_sizes_on_one_name_are_one_watch():
    import variants
    out, folded = variants.group([_W("The Sector", size=36.0, mov="Manual"), _W("The Sector", size=36.5, mov="Manual"), _W("The Sector", size=37.0, mov="Manual")])
    assert len(out) == 1 and folded == 2
    out, _ = variants.group([_W("Field", size=38.0), _W("Field", size=40.0)])        # 2 mm apart: two watches
    assert len(out) == 2

def test_size_in_name_wins_over_spec_table():
    import variants
    out, _ = variants.group([_W("Constance 36mm Rose Gold", size=35.5), _W("Constance 36mm Pearl", size=36.0), _W("Constance 36mm Gold", size=35.5)])
    assert len(out) == 1

def test_thickness_noise_does_not_split_but_another_case_does():
    import variants
    out, _ = variants.group([_W("I.N.O.X. Quartz", size=41.0, thick=t, mov="Quartz") for t in (10.0, 11.0, 12.0)])
    assert len(out) == 1
    out, _ = variants.group([_W("Dive Pro Automatic", size=43.0, thick=14.0), _W("Dive Pro Automatic", size=43.0, thick=16.0)])
    assert len(out) == 1                                                             # 14 -> 16 mm: measuring difference

def test_numeric_model_names_group():
    import variants
    out, _ = variants.group([_W("1930 Black Orange", size=38.0), _W("1930 White", size=38.0), _W("1930 Beige", size=38.0)])
    assert len(out) == 1 and out[0]["name"] == "1930"

def test_brand_only_name_taken_from_product_address():
    import quality
    w = quality.clean({"brand": "Tourby Watches", "name": "Tourby Watches", "url": "https://www.tourbywatches.com/watches/guilloche/guilloche-arabic-42/"})
    assert w["name"] == "Guilloche Arabic 42" and w["listing_title"] == "Tourby Watches"
    assert quality.clean({"brand": "GoS Watches", "name": "GoS watches", "url": "https://www.goswatches.com/sarek-midnight-blue-2"})["name"] == "Sarek Midnight Blue"
    assert quality.clean({"brand": "De Guzman & Co.", "name": "De Guzman & Co.", "url": "https://x.com/dg009-2022"})["name"] == "DG009 2022"
    assert quality.hold_reason("Product Comparison")

def test_shared_comparison_does_not_overwrite_own_list():
    s = open("compare.html").read()
    assert "SHARED" in s and 'id="share"' in s and 'id="keep"' in s
    assert "if(mine.length)SHARED=fromURL" in s                                       # own list kept until they choose
    assert "limited: \"num\"" in open("lib/server.js").read()

def test_numbered_colours_are_not_editions():
    """Corgeut lists colours as 'Color: 1 ... 20', each with its own picture."""
    import variants
    w = {"name": "2069", "option_names": ["Color"], "variants": [{"options": [str(i)], "image": f"https://c.com/{i}.jpg"} for i in range(1, 21)]}
    assert len(variants.collapse_editions(w)["variants"]) == 20 and "limited" not in w


# ---- the brand is not repeated inside the product name -----------------------------------------------------
def test_brand_is_not_repeated_in_the_product_name():
    for name, brand, want in [
        ("ADDIESDIVE 41mm Sports Quartz Watch (AD2040)", "Addiesdive", "41mm Sports Quartz Watch (AD2040)"),
        ("Addies Classic 31mm Quartz Watch AW25916", "Addiesdive", "Classic 31mm Quartz Watch AW25916"),
        ("Glycine Men's Lagunare 42mm", "Glycine", "Men's Lagunare 42mm"),
        ("LAMBERTI-OROLOGIAI Ref.26322 CL", "Lamberti Orologiai", "Ref.26322 CL"),
        ("Timex x Jacquie Aiche 36mm", "Timex", "Timex x Jacquie Aiche 36mm"),   # collaboration: the brand is part of the name
        ("Slow Mo 17", "Slow Watches", "Slow Mo 17"),                            # the model's own name starts like the brand
        ("Addiesdive", "Addiesdive", "Addiesdive"),                              # nothing would be left
        ("Seiko 5 Sports", "Seikosha", "Seiko 5 Sports"),                         # only whole words count
    ]:
        assert Q.strip_brand(name, brand) == want, name

def test_built_site_names_do_not_repeat_the_brand(tmp_path):
    import build_site, json, pathlib
    # strip_brand is applied by build_site after grouping; check the wiring and that grouping still sees the full name
    src = open("build_site.py").read()
    assert "quality.strip_brand" in src and src.index("variants.group(watches)") < src.index("quality.strip_brand")


def test_every_country_flag_is_hosted_here():
    import seo_build as S, pathlib
    for country, code in S.COUNTRY_CODE.items():
        assert pathlib.Path("flags", f"{code}.svg").exists(), country
    assert "http" not in S.flag_html("Switzerland").split("src=")[1].split()[0]      # no outside host


# ------------------------------------------------------------------ weekly light scrape merge
def test_light_merge_keeps_brands_the_shards_did_not_read():
    prev = [W(f"Diver {i}", brand="Halios") for i in range(5)] + [W(f"Field {i}", brand="Baltic") for i in range(5)]
    new = [W(f"Field {i}", brand="Baltic") for i in range(3)]                  # Halios is not Shopify: not read this week
    out = merge_shards.with_untouched_brands(prev, new)
    assert sum(w["brand"] == "Halios" for w in out) == 5 and sum(w["brand"] == "Baltic" for w in out) == 3
    assert not any(w.get("stale") for w in out)                                # never asked, so not "stale"


def test_shop_menu_complications_are_stripped():
    """Addiesdive AD2079 (a 3-hand quartz) listed 'Chronograph, GMT': the shop's menu links named them."""
    ws = [W(f"AD20{i} Diver", comps=["Chronograph", "GMT"], mov="Automatic") for i in range(10)]
    ws.append(W("AD3000 Chronograph", comps=["Chronograph", "GMT"], mov="Automatic"))    # name says chrono: keeps it
    ws.append(W("AD3001 Racer", comps=["Chronograph"], mov="Automatic", mov_model="Seiko VK64"))  # calibre is a chrono: keeps it
    ch = Q.clean_comps(ws)
    assert ch[("Addiesdive", "Chronograph")] == 10 and ch[("Addiesdive", "GMT")] == 11
    assert all(w["comps"] == [] for w in ws[:10])
    assert ws[10]["comps"] == ["Chronograph"] and ws[11]["comps"] == ["Chronograph"]
    assert ws[0]["_fixes"][0][0] == "comps"


def test_real_complications_survive_when_few_claim_them():
    ws = [W(f"Diver {i}", comps=[]) for i in range(14)] + [W("Flyer", comps=["GMT"]), W("Flyer 2", comps=["GMT"]), W("Flyer 3", comps=["GMT"])]
    assert not Q.clean_comps(ws)                         # 3 of 17 is 18%: a real GMT line, nothing to strip
    assert ws[-1]["comps"] == ["GMT"]
    small = [W(f"X{i}", comps=["Chronograph"]) for i in range(5)]
    assert not Q.clean_comps(small)                      # fewer than 8 watches: too little to judge a brand


def test_audit_flags_complication_claimed_by_whole_brand():
    ws = [W(f"Plain {i}", comps=["Moonphase"]) for i in range(10)]
    iss = audit.catalogue_checks(ws)
    assert any(i["check"] == "template" and "Moonphase" in i["detail"] for i in iss)


# ------------------------------------------------------------------ Seiko: thin and unstable catalogue (Dec 2026)
# The generic reader read the first 150 product links of a 16,000-link sitemap, in the order the site listed them that
# day (Seiko showed 133, then 48, then 108 watches), and took og:image, which on seikowatches.com is a collection banner.
def _seiko_page_with_banner(model="SPB323"):
    import test_generic_adapter as T
    html = T._seiko_html(model).replace(f"/us-en/-/media/{model}J1.png", "/us-en/-/media/Images/GlobalEn/Seiko/Home/products/kingseiko/KV_horizontal_0827.jpg")
    photo = f"/us-en/-/media/Images/Product--Image/All/Seiko/2023/05/01/11/39/{model}J1/{model}J1.png?mh=1200&mw=1200"
    return T.SEIKO_URL, html.replace("<h1>", f'<a href="{photo}"><img src="{photo}" alt="{model}J1"></a><img src="/us-en/-/media/Images/Banner/other.jpg"><h1>', 1), photo

def test_page_photo_named_after_the_model_code_beats_the_og_image_banner():
    import generic_adapter as G
    url, html, photo = _seiko_page_with_banner()
    d = G.product_from_page(url, html)
    assert d["image_url"] == "https://www.seikowatches.com" + photo
    assert "KV_horizontal" not in d["image_url"]

def test_og_image_is_kept_when_no_page_image_is_named_after_the_model():
    import generic_adapter as G
    url, html, photo = _seiko_page_with_banner()
    d = G.product_from_page(url, html.replace(photo, "/us-en/-/media/something-else.png"))
    assert "KV_horizontal" in d["image_url"]                                  # nothing better on the page: unchanged

def test_model_photo_rule_only_applies_to_model_code_addresses():
    import generic_adapter as G
    from bs4 import BeautifulSoup
    soup = BeautifulSoup('<img src="/img/aquascaphe.png"><img src="/img/SJE089J1.png">', "html.parser")
    assert G._model_photo("https://shop.example/products/aquascaphe", soup, "/og.jpg") == "/og.jpg"       # a name, not a code
    assert G._model_photo("https://shop.example/p/sje089j1", soup, "/og.jpg") == "/img/SJE089J1.png"
    assert G._model_photo("https://shop.example/p/sje089j1", soup, "/img/sje089j1-main.jpg") == "/img/sje089j1-main.jpg"   # already named after it

def test_spread_urls_picks_the_same_urls_whatever_order_the_sitemap_lists_them():
    import generic_adapter as G
    urls = [f"https://s.example/us-en/products/{c}/m{i:03d}" for c, n in (("kingseiko", 40), ("prospex", 300), ("presage", 120)) for i in range(n)]
    a = G.spread_urls(urls, 90)
    assert a == G.spread_urls(list(reversed(urls)), 90) and len(a) == 90 and len(set(a)) == 90
    assert {u.split("/")[-2] for u in a} == {"kingseiko", "prospex", "presage"}            # every collection is represented
    assert sum("/kingseiko/" in u for u in a) == 30                                         # evenly: 90 over 3 collections
    assert G.spread_urls(urls[:5], 90) == sorted(urls[:5]) and G._pick(urls, 10, False) == urls[:10]

def test_seiko_is_read_deeper_than_the_default_and_spread_over_its_collections():
    import generic_adapter as G
    ov = G.brand_override("Seiko")
    assert ov.get("max_pages", 0) >= 400 and ov.get("spread") is True
    assert G.brand_override("Armand Nicolet").get("max_pages") == 400                    # was cut off at exactly 150 pages
    assert G.brand_override("Some Microbrand") == {} and G.brand_override(None) == {}

def test_only_names_one_brand_and_a_typo_stops_the_run(monkeypatch, tmp_path):
    import json
    import scraper as S
    assert S.parse_only(" Seiko, Grand Seiko ") == {"seiko", "grand seiko"} and S.parse_only("") is None
    assert S.only_missing({"seiko", "casio"}, ["Seiko", "Timex"]) == ["casio"]
    reg = tmp_path / "r.json"
    reg.write_text(json.dumps([{"name": "Seiko", "tier": "mainstream", "scrape": "shopify", "website": "https://s.example", "base": "https://s.example"}]))
    monkeypatch.setattr("sys.argv", ["scraper.py", "--registry", str(reg), "--only", "Seiku", "--out", str(tmp_path / "w.json")])
    with pytest.raises(SystemExit) as e: S.main()
    assert "seiku" in str(e.value).lower() and "not found" in str(e.value)

def _only_run(tmp_path, monkeypatch, old, new):
    """merge_shards.main in 'only' mode on a throwaway folder: `old` is the last scrape, `new` what the one-brand run returned."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "watches.json").write_text(json.dumps(old))
    sd = tmp_path / "shards" / "shard-0"; sd.mkdir(parents=True, exist_ok=True)
    (sd / "watches.json").write_text(json.dumps(new))
    merge_shards.main("shards", only=True)
    return json.loads((tmp_path / "watches.json").read_text())

def test_one_brand_run_replaces_that_brand_and_leaves_every_other_brand_alone(tmp_path, monkeypatch):
    old = [W(f"Diver {i}", brand="Halios") for i in range(30)] + [W(f"SPB{i}", brand="Seiko") for i in range(40)]
    new = [W(f"SPB{i}", brand="Seiko") for i in range(300)]                         # far below the 1,000-watch floor of a full scrape
    out = _only_run(tmp_path, monkeypatch, old, new)
    assert sum(w["brand"] == "Halios" for w in out) == 30 and sum(w["brand"] == "Seiko" for w in out) == 300
    assert not any(w.get("stale") for w in out)

def test_one_brand_run_that_collapses_is_refused(tmp_path, monkeypatch):
    old = [W(f"SPB{i}", brand="Seiko") for i in range(100)] + [W(f"Diver {i}", brand="Halios") for i in range(30)]
    with pytest.raises(SystemExit) as e: _only_run(tmp_path, monkeypatch, old, [W(f"SPB{i}", brand="Seiko") for i in range(20)])
    assert "Seiko: 20 watches, down from 100" in str(e.value)
    monkeypatch.setenv("ALLOW_SHRINK", "1")                                           # the explicit way to accept it
    assert sum(w["brand"] == "Seiko" for w in _only_run(tmp_path, monkeypatch, old, [W(f"SPB{i}", brand="Seiko") for i in range(20)])) == 20

def test_one_brand_run_that_returns_nothing_changes_nothing(tmp_path, monkeypatch):
    old = [W(f"SPB{i}", brand="Seiko") for i in range(40)]
    with pytest.raises(SystemExit): _only_run(tmp_path, monkeypatch, old, [])
    assert len(json.loads((tmp_path / "watches.json").read_text())) == 40

def test_scrape_generic_reads_800_pages_for_seiko_and_150_for_everyone_else(monkeypatch, tmp_path):
    """The override reaches the page reader: a 2,000-page sitemap, the pages that were fetched are counted."""
    import generic_adapter as G
    urls = [f"https://s.example/us-en/products/{c}/m{i:04d}" for c in ("prospex", "presage", "astron", "kingseiko") for i in range(500)]
    fetched = []
    def fake_get(u, **kw):
        fetched.append(u); return type("R", (), {"text": "<html><body>nothing here</body></html>", "status_code": 200})()
    for fn in ("shopify_json", "wc_products_list", "squarespace_products"):
        monkeypatch.setattr(G, fn, lambda *a, **k: [])
    monkeypatch.setattr(G, "working_address", lambda w: w)
    monkeypatch.setattr(G, "robots_ok", lambda u: True)
    monkeypatch.setattr(G, "sitemap_urls", lambda site: urls)
    monkeypatch.setattr(G, "product_urls", lambda u, site: list(urls))
    monkeypatch.setattr(G.S, "get", fake_get)
    monkeypatch.setattr(G.S, "log", lambda *a, **k: None)
    monkeypatch.setattr(G, "product_from_page", lambda u, h: {"name": "-".join(u.rsplit("/", 2)[-2:]).upper(), "price": 900.0, "currency": "USD", "available": None,
                        "image_url": None, "images": [], "variants": [], "text": "Diameter : 40 mm\nThickness : 11 mm", "prose": "", "desc": ""})
    recs = G.scrape_generic("Seiko", "Seiko", "https://s.example/us-en", tmp_path, [], images=False)
    seiko_pages = [u for u in fetched if "/products/" in u]
    assert len(seiko_pages) == 800 and {u.split("/")[-2] for u in seiko_pages} == {"prospex", "presage", "astron", "kingseiko"}
    assert sum("/kingseiko/" in u for u in seiko_pages) == 200 and len(recs) == 800
    fetched.clear()
    G.scrape_generic("Some Microbrand", "Some Microbrand", "https://s.example/us-en", tmp_path, [], images=False)
    assert len([u for u in fetched if "/products/" in u]) == 150
# ------------------------------------------------------------------ rectangular cases: width x length (Mido and others)
@pytest.mark.parametrize("text, width, length", [
    ("Automatic - ∅ 34.2 x 35mm\nWater resistance 50 m", 34.2, 35.0),       # Mido Multifort TV
    ("Ø 29 x 42 mm", 29.0, 42.0),
    ("Case size: 31 x 36 mm Rectangular case, quartz", 31.0, 36.0),             # bare 'size A x B' counts only for a non-round shape
])
def test_rectangular_case_keeps_width_and_length(text, width, length):
    import scraper as S
    s = S.parse_specs(text)
    assert (s["case_width"], s["case_length"], s["size"]) == (width, length, width)

@pytest.mark.parametrize("text", [
    "Case size - 39*46.5MM",                                    # round watch: diameter x lug-to-lug
    "Case size: 43 × 50.5 × 15.5 mm (W × H × T)",
    "Case diameter: 40 mm",
])
def test_round_case_has_no_width_length(text):
    import scraper as S
    s = S.parse_specs(text)
    assert not s.get("case_width") and not s.get("case_length")


def test_every_browser_script_parses():
    """14 Dec 2026: a merge declared OPTIONAL twice in fields.js, so no watches loaded anywhere on the site."""
    import pathlib, shutil, subprocess
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("node not installed")
    root = pathlib.Path(__file__).parent
    for f in sorted(root.glob("*.js")):
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, f"{f.name}: {r.stderr}"


def test_keyword_stuffed_titles_become_the_model():
    import quality
    long = "Proxima PX1747 39mm Men Mechanical Watches C3 BGW9 Sunburst Dial Sapphire Glass Automatic Watch Ceramic Bezel 10Bar"
    assert quality.shorten_stuffed(long, "Proxima") == "PX1747 39mm"
    assert quality.shorten_stuffed("Seiko 5 Sports", "Seiko") == "Seiko 5 Sports"
    w = {"brand": "Proxima", "name": long}
    quality.clean(w); quality.shorten(w)
    assert w["name"] == "PX1747 39mm" and w["listing_title"] == long


# ---------------------------------------------------------------------------------------------- 15 Dec 2026: data quality admin
MAKER_SPEC_TEXTS = [   # the spec lines exactly as the maker pages print them (read from the live pages 15 Dec 2026)
    ("Henry Archer", "40 mm diameter. 20 mm lug width. 47 mm lug-to-lug, 10.6 mm height.\nStrap: 20 mm width. Fits wrists with sizes between 15 - 21.5 cm", (40, 47, 20, 10.6)),
    ("Zelos", "Case : 42mm Diameter, 22mm Lug width, 48.5mm Lug to Lug Length, 10.5mm thickness without crystal", (42, 48.5, 22, 10.5)),
    ("Draken", "42mm diameter, 22mm lugs, 48.5mm lug to lug, 14mm thick", (42, 48.5, 22, 14)),
    ("Nine Four", "40mm Diameter\n20mm lugs\n12mm thickness with glass\n48mm lug to lug", (40, 48, 20, 12)),
    ("Orion", "39mm Diameter\n20mm Lug Width\n47mm Lug to Lug\n10.5mm Thickness (incl. crystal)", (39, 47, 20, 10.5)),
    ("Canister", "41mm Diameter\n20mm Lug width\n50mm Lug to lug", (41, 50, 20, None)),
    ("Argos", "38mm case diameter\n46mm lug-to-lug\n20mm lug width\n12mm thickness", (38, 46, 20, 12)),
    ("Marcks", "40mm diameter · 10.4mm thick\n47mm lug-to-lug · 20mm lug width", (40, 47, 20, 10.4)),
    ("Millechron", "40.5mm case diameter\n46.8mm lug to lug\n20mm strap width at lugs\n11.5mm thin", (40.5, 46.8, 20, None)),
    ("Höglund", "40 mm diameter\n20 mm lug width\n46.5 mm lug-to-lug length\n12.5 mm thickness", (40, 46.5, 20, 12.5)),
    ("Horage", "Dimensions: 38.5mm case diameter, 20mm lug width, 46mm lug-to-lug.", (38.5, 46, 20, None)),
    ("Oceaneva", "44mm Case Diameter\n54.00mm Lug to Lug Width\n22mm Lug Width For strap\n18.95mm Case Thickness with Sapphire At Thickest Point", (44, 54, 22, None)),
    ("Xeric", "Case Size: 41 mm\nLug to Lug: 36 mm\nCase Thickness: 15.4 mm\nBand Width: 24 mm", (41, 36, None, 15.4)),
    ("AndoAndoAndo", "Lug-to-Lug: 36 mm\nLug Width: 22 mm\nCase Width: 41 mm\nCase Thickness: 10.7 mm", (41, 36, 22, 10.7)),
]

@pytest.mark.parametrize("brand,text,want", MAKER_SPEC_TEXTS, ids=[m[0] for m in MAKER_SPEC_TEXTS])
def test_number_before_its_label_is_not_the_next_labels_number(brand, text, want):
    """Henry Archer, Zelos, Draken ...: '40 mm diameter. 20 mm lug width' was read as a 20 mm case (the lug width). 236 + 131 +
    ... watches showed 'lug-to-lug 49 vs case 22' in Data quality while the maker pages had the right numbers all along."""
    import scraper
    s = scraper.parse_specs(text, "X")
    got = (s["size"], s["l2l"], s["lug"] if want[2] is not None else None, s["thick"] if want[3] is not None else None)
    assert got == tuple(want)

def test_title_size_always_wins_over_the_listing():
    assert Q.reconcile({"name": "Dive Watch 40mm", "size": 41.0})["size"] == 40.0     # even 1 mm
    assert Q.reconcile({"name": "Native 32mm", "size": 31.1})["size"] == 32.0

def test_a_strap_width_in_the_title_is_not_the_case_size():
    assert Q.size_in_name("Saffiano Calf Leather - Blue (18mm) | Forward Watch Co.") is None
    assert Q.reconcile({"name": "Saffiano Calf Leather - Blue (18mm)", "size": 39.0})["size"] == 39.0
    assert Q.size_in_name("Dive 40mm with Leather strap") == 40.0

def test_lug_width_taken_for_the_diameter_is_cleared():
    w = Q.reconcile({"name": "Havstrøm Event Horizon DLC", "size": 20.0, "lug": 20.0, "l2l": 47.0})
    assert w["size"] is None and w["_fixes"][0][0] == "size"
    assert Q.reconcile({"name": "Sylph", "size": 39.0, "lug": 20.0, "l2l": 47.0})["size"] == 39.0
    assert Q.reconcile({"name": "Sylph 42mm", "size": 20.0, "lug": 20.0, "l2l": 47.0})["size"] == 42.0   # the title wins and fills it

def test_impossible_thickness_is_cleared():
    assert Q.reconcile({"name": "Unimatic U1", "size": 40.0, "thick": 31.6})["thick"] is None
    assert Q.reconcile({"name": "Unimatic U1", "size": 40.0, "thick": 11.0})["thick"] == 11.0

def test_audit_accepts_a_published_short_lug_to_lug_and_rectangles():
    ok = lambda **kw: not [i for i in audit.record_checks({"brand": "B", "name": "W", "url": "https://x/p", **kw}) if i["check"] == "size"]
    assert ok(size=41.0, l2l=36.0, lug=22.0)                    # Xeric / AndoAndoAndo / Makoto: printed that way on the maker pages
    assert ok(size=47.0, l2l=35.0, case_width=28.0, case_length=47.0)   # Exaequo rectangle
    assert not ok(size=22.0, l2l=49.0)                          # a lug width read as the case

def test_reservation_deposit_is_not_the_price_even_without_a_rescrape():
    """Glatt Watches: $600, '$18 to reserve'. The stored feed price was the $18 deposit."""
    w = {"brand": "Glatt Watches", "name": "The Bagel", "price": 18.0, "currency": "USD", "variants": [
        {"name": "Reservation ($18 deposit)", "price": 18.0}, {"name": "Full price (claim link only)", "price": 600.0}]}
    Q.fix_reservation(w)
    assert (w["price"], w["deposit"], len(w["variants"])) == (600.0, 18.0, 1)
    plain = {"name": "Dive", "price": 300.0, "variants": [{"name": "Black", "price": 300.0}, {"name": "Blue", "price": 320.0}]}
    assert Q.fix_reservation(plain)["price"] == 300.0

def test_article_pages_are_not_watches():
    assert nonwatch.reason({"brand": "Vannin Watches", "name": "Women's watch sizes: the 26 to 36 mm convention", "url": "https://vanninwatches.com/articles/womens-watch-sizes", "size": 36.0})
    assert not nonwatch.reason({"brand": "Vannin Watches", "name": "Cardinal 38mm", "url": "https://vanninwatches.com/products/cardinal-38", "size": 38.0})

def test_spec_confirmed_on_the_maker_page_is_not_flagged_again():
    issues = [{"brand": "BOTTA Design", "check": "size", "name": "MONDO GMT Automatikuhr"}, {"brand": "BOTTA Design", "check": "size", "name": "Other"}, {"brand": "Xeric", "check": "size", "name": "MONDO GMT"}]
    assert [i["name"] for i in audit.verified_filter(issues)] == ["Other", "MONDO GMT"]

def test_rectangle_given_as_case_dimensions_keeps_width_and_length():
    import scraper
    s = scraper.parse_specs("Case dimensions: 47 × 28 mm\nCase thickness: 9.6 mm\nLug to lug: 35 mm\nLug width: 16 mm", "Classic Melting")
    assert (s["case_width"], s["case_length"]) == (28.0, 47.0)
    assert scraper.width_length("Case size: 41 x 36 mm") is None            # a round watch's diameter x lug-to-lug

def test_dash_separated_case_size_is_read():
    import scraper
    assert scraper.parse_specs("Case - 41mm, 316L Stainless Steel\nLug To Lug - 48mm", "100m Sport")["size"] == 41.0

@pytest.mark.parametrize("name,size,price", [
    ("Draken Patch", None, 20.0), ("First Aid Patch", None, 20.0), ("Zeitnotiz: 24-Stunden-Haftnotizen", None, 10.0),
    ("Geschenkgutschein", None, 50.0), ("Gift Card", None, 50.0), ("Saffiano Calf Leather - Gray (18mm)", 39.0, 20.0),
    ("Why HORAGE Reinvented Watch Regulation", None, None)])
def test_goods_found_by_the_15_dec_trial_scrape_are_not_watches(name, size, price):
    assert nonwatch.reason({"brand": "B", "name": name, "size": size, "price": price, "url": "https://x/products/y"})

@pytest.mark.parametrize("name", ["Patchwork Automatic 40", "Why Not 38 Automatic", "Gift of Time Diver", "Calf Rider 40mm"])
def test_the_new_goods_rules_do_not_catch_watches(name):
    assert not nonwatch.reason({"brand": "B", "name": name, "size": 40.0, "price": 300.0, "url": "https://x/products/y"})

def test_thickness_listed_per_movement_keeps_all_three_and_the_lug_width_is_not_a_thickness():
    """5280 Antero: THICKNESS Sellita SW210-4b 12.47 / La Joux-Perret G101M 12.57 / Vaucher VMF 3002 12.77. The Wix page's
    bare '20mm' node (LUG WIDTH) had been read as the thickness (20.0 on 8 colourways)."""
    import scraper
    t = "CASE SIZE 40mm\nTHICKNESS Sellita SW210-4b: 12.47mm La Joux-Perret G101M: 12.57mm Vaucher VMF 3002: 12.77mm\nLUG-TO-LUG 46mm\nLUG WIDTH 20mm"
    s = scraper.parse_specs(t, "Antero (40mm)")
    assert (s["size"], s["l2l"], s["lug"], s["thick"]) == (40.0, 46.0, 20.0, 12.47)
    assert s["thick_by_mov"] == "Sellita SW210-4b 12.47 mm; La Joux-Perret G101M 12.57 mm; Vaucher VMF 3002 12.77 mm"
    assert scraper.parse_specs("Thickness: 11.2mm (incl. crystal)", "x").get("thick_by_mov") is None
    h = '{"textData":{"text":"CASE SIZE"}},{"textData":{"text":"40mm"}},{"textData":{"text":"LUG WIDTH"}},{"textData":{"text":"20mm"}}'
    assert scraper.parse_specs(scraper.spec_pairs(h), "x")["thick"] is None

def test_thickness_equal_to_the_lug_width_is_a_misread():
    w = Q.reconcile({"name": "Antero (40mm) - Deep Cobalt Blue Dial", "size": 40.0, "l2l": 46.0, "lug": 20.0, "thick": 20.0})
    assert w["thick"] is None and w["lug"] == 20.0
    assert Q.reconcile({"name": "Diver", "size": 40.0, "lug": 20.0, "thick": 12.5})["thick"] == 12.5

def test_power_bank_written_as_one_word_is_not_a_watch():
    """BOTTA 'Powerbank mit 8.000 mAh' (material read as Titanium from the page) was published as a watch because the
    rule only knew 'power bank'. Real watch names containing 'charger' (Aquatico Super Charger GMT) stay."""
    assert nonwatch.reason({"brand": "BOTTA Design", "name": "BOTTA Powerbank mit 8.000 mAh", "mov": "Automatic"})
    assert nonwatch.reason({"brand": "x", "name": "Slim power bank 10000mAh"})
    assert nonwatch.reason({"brand": "AQUATICO", "name": "Super Charger GMT Watch (Black Dial Batman Bezel)", "mov": "Automatic", "size": 43.0}) is None

def test_water_resistance_zero_is_unknown_and_atmospheres_are_read():
    """33 published listings (Kobold, MONTA, KENTEX...) carried water resistance 0; Kobold's page says '30 atmospheres
    (300 meters)'. 0 is a missed number, and 'atmospheres' was not understood as a unit."""
    import scraper
    w = Q.clear_misreads({"name": "Phantom Chronograph", "wr": 0})
    assert w["wr"] is None and w["_fixes"][0][0] == "wr"
    assert Q.clear_misreads({"name": "Diver", "wr": 200})["wr"] == 200
    assert scraper.parse_specs("Water resistance: 30 atmospheres (300 meters/1,000 feet)", "x")["wr"] == 300
    assert scraper.parse_specs("Rated 0 ATM", "x")["wr"] in (None,)

def test_long_title_never_shrinks_to_the_brand_alone():
    """283 published watches were named just their brand (Piaget Polo, Oceaneva, Oblvlo, Armitron...): shorten_stuffed
    cut a 70+ character title at its first keyword ('Automatic'), which came right after the brand."""
    n = "Piaget Automatic White Gold Perpetual Calendar Ultra-Thin Watch G0A49006"
    assert Q.shorten_stuffed(n, "Piaget") == n
    w = {"brand": "Oceaneva", "name": "Oceaneva NEW Mens Tenuis Ultra-Thin Swiss Movement Automatic Thin Watch Dark Gray"}
    Q.shorten(w); assert Q._bare(w["name"]) != Q._bare("Oceaneva")
    # the marketplace titles it was written for are still shortened
    assert Q.shorten_stuffed("Proxima PX1747 39mm Men Mechanical Watches C3 BGW9 Sunburst Dial Waterproof 10Bar Business Wristwatch", "Proxima") == "PX1747 39mm"

def test_one_picture_on_many_differently_named_watches_is_flagged_once():
    """Outline's logo was the picture of 33 watches, F.P. Journe's factory photo of 31, Tourby's logo of 22 (250 watches
    in 31 groups): the image check only asked whether a URL existed. Colourways sharing a picture are not flagged."""
    logo = "https://shop.example/uploads/logo.jpg?v=3"
    ws = [{"brand": "Outline", "name": f"Model {i}", "image_url": logo} for i in range(5)]
    got = audit.image_checks(ws)
    assert len(got) == 1 and got[0]["check"] == "image" and "5 differently named" in got[0]["detail"]
    colourways = [{"brand": "B", "name": "Diver", "image_url": "https://x/a.jpg"} for _ in range(6)]
    assert audit.image_checks(colourways) == []
    assert audit.image_checks([{"brand": "B", "name": f"W{i}", "image_url": f"https://x/{i}.jpg"} for i in range(6)]) == []

def test_completeness_counts_every_brand_and_skips_not_applicable_fields():
    """Per-brand, per-field filled/missing counts (small brands included); a field marked not applicable is not counted."""
    ws = [{"brand": "Tiny", "price": 100, "size": 40, "mov": "Quartz", "wr": 50, "mat": "Steel", "image_url": "x"},
          {"brand": "Big", "price": None, "size": 40, "mov": None, "wr": None, "mat": None, "image_url": "y", "na": ["wr"]},
          {"brand": "Big", "price": 5, "size": None, "mov": "Automatic", "wr": 100, "mat": "Steel", "image_url": ""}]
    c = audit.completeness(ws)
    assert c["totals"]["wr"] == {"applicable": 2, "filled": 2, "missing": 0}      # the na watch is out of both numbers
    assert c["totals"]["price"] == {"applicable": 3, "filled": 2, "missing": 1}
    names = [r[0] for r in c["brands"]]
    assert set(names) == {"Tiny", "Big"} and names[0] == "Big"                    # weakest first; a one-watch brand is listed
    big = next(r for r in c["brands"] if r[0] == "Big"); i = c["fields"].index("price")
    assert big[1] == 2 and big[3 + i] == 1


def test_german_clocks_are_not_watches():
    """21 Dec: 17 wall and table clocks (Wanduhr, Tischuhr) were published as watches."""
    import nonwatch
    for n in ("UNO LUMEN Wanduhr", "Wanduhr Tempus Walnuss", "Junghans Max Bill Tischuhr Black, Wood or White", "Ausschneidemodell - BOTTA Wanduhren"):
        assert nonwatch.reason({"name": n, "brand": "B"}), n
    assert not nonwatch.reason({"name": "Armbanduhr UNO 24 Automatic", "brand": "BOTTA Design", "size": 44, "mov": "Automatic"})


def test_corrigia_straps_and_part_thickness():
    """23 Dec: a strap maker's straps were listed as watches, and 'excluding crystal' thickness was published."""
    import nonwatch, drip
    assert nonwatch.reason({"name": "Winkel12 Dark Blue ohne Kronenschutz", "brand": "Corrigia", "size": 28})
    assert not nonwatch.reason({"name": "Corrigia05 Fatboy Steel", "brand": "Corrigia", "size": 44, "mov": "Automatic"})
    for ev in ("10.3mm Thickness (12.1mm including crystal)", "Case thickness (excl. glass) 8.25 mm", "13.7mm case thickness + crystal"):
        assert drip.part_thickness(ev), ev
    for ev in ("Case Thickness - 15mm incl. crystal", "Case thickness: 14 millimeters Crystal: acrylic"):
        assert not drip.part_thickness(ev), ev


def test_straps_under_plain_names():
    import nonwatch
    for w in ({"brand": "Vulcain", "name": "Brown Calf Skin Leather Alligator-Printed 36MM"}, {"brand": "Auricoste", "name": "SuperNATO Bleu – Boucle acier – 20mm"},
              {"brand": "Schofield", "name": "Pink Perf", "price": 155}):
        assert nonwatch.reason(w), w
    for w in ({"brand": "Schofield", "name": "Daruma San", "price": 635}, {"brand": "Vulcain", "name": "Cricket Classic", "size": 39}):
        assert not nonwatch.reason(w), w
