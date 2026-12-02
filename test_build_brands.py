import json, build_brands as B, scraper as S
from unittest import mock

INDEX_SEPARATE = '''<ul><li><a href="https://microbrandatlas.com/brand/wasson"><span>Wasson</span><span>United States</span></a></li>
<li><a href="/brand/albany-watches"><span>Albany Watches</span><span>South Africa</span><span>Dormant</span></a></li></ul>'''
INDEX_GLUED = '''<a href="/brand/albany-watches">Albany WatchesSouth AfricaDormant</a><a href="/brand/rotate-north">Rotate NorthNorthern Ireland</a>
<a href="/brand/ponctuel">PonctuelBelgium</a><a href="/brand/ash-s-watches">Ash's WatchesUnited States</a>'''

def test_index_separate_elements():
    d = B.parse_index(INDEX_SEPARATE)
    assert d["wasson"] == {"name": "Wasson", "country": "United States", "status": ""}
    assert d["albany-watches"] == {"name": "Albany Watches", "country": "South Africa", "status": "Dormant"}

def test_index_glued_text():
    d = B.parse_index(INDEX_GLUED)
    assert d["albany-watches"] == {"name": "Albany Watches", "country": "South Africa", "status": "Dormant"}
    assert d["rotate-north"]["country"] == "Northern Ireland" and d["rotate-north"]["name"] == "Rotate North"
    assert d["ponctuel"]["name"] == "Ponctuel" and d["ash-s-watches"]["country"] == "United States"

def test_platform_detection():
    assert B.detect_platform('<script src="https://cdn.shopify.com/s/x.js">') == "shopify"
    assert B.detect_platform('<link href="/wp-content/plugins/woocommerce/a.css">') == "woocommerce"
    assert B.detect_platform("<html>plain handmade site</html>") == "custom"

def test_merge_dedupes_by_host_mainstream_wins():
    micro = [{"slug": "ward", "name": "Christopher Ward", "tier": "microbrand", "site": "https://www.christopherward.com"}]
    main = [{"name": "Christopher Ward", "tier": "mainstream", "site": "https://christopherward.com"}]
    out = B.merge(micro, main)
    assert len(out) == 1 and out[0]["tier"] == "mainstream"

class R:
    def __init__(s, url, text): s.url, s.text = url, text

def test_probe_shopify_us_rewrite_and_currency():
    rec = {"site": "https://www.seikowatches.com/nz-en", "name": "x", "tier": "mainstream"}
    with mock.patch.object(S, "get", return_value=R("https://www.seikowatches.com/us-en", "cdn.shopify.com")), \
         mock.patch.object(S, "store_currency", return_value="USD"):
        r = B.probe(rec)
    assert r["website"].endswith("/us-en") and r["scrape"] == "shopify" and r["us_store"] is True

def test_probe_unreachable_and_no_website():
    with mock.patch.object(S, "get", side_effect=OSError("boom")):
        assert B.probe({"site": "https://dead.example"})["scrape"] == "unreachable"
    assert B.probe({"site": None})["scrape"] == "no-website"

def test_non_shopify_needs_adapter():
    with mock.patch.object(S, "get", return_value=R("https://rolex.com/en-us", "<html>custom</html>")):
        assert B.probe({"site": "https://rolex.com/en-us"})["scrape"] == "needs-adapter"

def test_mainstream_seed_is_well_formed():
    seeds = json.load(open("brands_mainstream.json"))
    assert len(seeds) >= 60 and all(s["site"].startswith("https://") and s["tier"] == "mainstream" for s in seeds)
    assert len({B.host(s["site"]) for s in seeds}) >= len(seeds) - 3  # no accidental duplicates (Casio/G-Shock share a host)

def test_merge_keeps_mainstream_siblings_sharing_a_host():
    main = [{"name": "Seiko", "tier": "mainstream", "site": "https://www.seikowatches.com/us-en"},
            {"name": "Grand Seiko", "tier": "mainstream", "site": "https://www.grand-seiko.com/us-en"},
            {"name": "Credor", "tier": "mainstream", "site": "https://www.seikowatches.com/us-en/products/credor"}]
    out = B.merge([], main)
    assert {r["name"] for r in out} == {"Seiko", "Grand Seiko", "Credor"}

def test_mainstream_seed_has_country():
    seeds = json.load(open("brands_mainstream.json"))
    assert all(s.get("country") for s in seeds), [s["name"] for s in seeds if not s.get("country")]


def test_merge_adds_hand_listed_brands_and_replaces_atlas_duplicates():
    micro = [{"slug": "merkur-old", "name": "Merkur", "tier": "microbrand", "site": "https://old-merkur.example"},
             {"slug": "dup", "name": "Something", "tier": "microbrand", "site": "https://watchmerkur.com"},
             {"slug": "keep", "name": "Keeper", "tier": "microbrand", "site": "https://keeper.example"}]
    extra = [{"name": "Merkur", "site": "https://watchmerkur.com", "vendor": "Merkur"},
             {"name": "Seizenn", "site": "https://watchmerkur.com", "vendor": "Seizenn"}]
    out = {r["name"]: r for r in B.merge(micro, [], extra)}
    assert set(out) == {"Merkur", "Seizenn", "Keeper"}            # same-name and same-host Atlas rows replaced
    assert out["Merkur"]["tier"] == "microbrand" and out["Merkur"]["source"] == "manual"
    assert out["Merkur"]["vendor"] == "Merkur"


def test_mainstream_wins_over_extra_with_same_name():
    out = B.merge([], [{"name": "Seiko", "tier": "mainstream", "site": "https://seiko.example"}],
                  [{"name": "Seiko", "site": "https://other.example"}])
    assert len(out) == 1 and out[0]["tier"] == "mainstream"


def test_brands_extra_file_is_valid():
    extra = json.load(open("brands_extra.json"))
    assert all(r.get("name") and r.get("site", "").startswith("http") for r in extra)
    assert len({r["name"] for r in extra}) == len(extra)
