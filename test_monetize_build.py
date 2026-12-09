import json, pathlib
import monetize_build as mb

def test_strip_help_removes_notes_everywhere():
    cfg = mb.strip_help({"_help": "x", "a": {"_help": "y", "b": [{"_c": 1, "d": 2}]}})
    assert cfg == {"a": {"b": [{"d": 2}]}}

def test_ads_txt_only_with_a_publisher_id():
    assert mb.ads_txt({"ads": {"provider": "adsense", "client": ""}}) is None
    assert mb.ads_txt({"ads": {"provider": "adsense", "client": "pub-123"}}) is None
    assert mb.ads_txt({"ads": {"provider": "adsense", "client": "ca-pub-123"}}) == "google.com, pub-123, DIRECT, f08c47fec0942fa0\n"

def test_check_flags_unknown_brands_and_chrono24():
    cfg = {"featured": {"brands": [{"brand": "Nope"}, {"brand": "Seiko"}]},
           "affiliate": {"brands": {"Typo Watch Co": {}}, "retailers": [{"name": "Chrono24", "search": "https://www.chrono24.com/search?q={q}"}]}}
    msgs = mb.check(cfg, {"Seiko"})
    assert any("Nope" in m for m in msgs) and any("Typo Watch Co" in m for m in msgs) and any("Chrono24" in m for m in msgs)
    assert not any("Seiko" in m for m in msgs)

def test_shipped_config_shows_no_ads_yet():
    cfg = mb.load(pathlib.Path(__file__).with_name("monetize.json"))
    # the publisher id is set (it writes ads.txt) but no ad unit is created yet, so no ad shows
    assert mb.ads_txt(cfg) == "google.com, pub-7455278552185023, DIRECT, f08c47fec0942fa0\n"
    assert not any(cfg["ads"]["slots"].values())
    assert not any(r.get("enabled") for r in cfg["affiliate"]["retailers"])
    assert all(b["until"] < "2026" for b in cfg["featured"]["brands"])
    assert not any("chrono24" in json.dumps(r).lower() for r in cfg["affiliate"]["retailers"])

def test_build_writes_runtime_pages_and_ads_txt(tmp_path):
    conf = tmp_path / "m.json"
    conf.write_text(json.dumps({"_help": "x", "contact_email": "a@b.co", "ads": {"provider": "adsense", "client": "ca-pub-9", "slots": {}},
                                "featured": {"pricing": [{"name": "Featured brand", "price": "$1", "what": "stuff"}], "brands": []}}))
    mb.build(tmp_path, [{"brand": "Seiko"}, {"brand": "Orient"}], config=conf)
    js = (tmp_path / "monetize.js").read_text()
    assert js.startswith("window.WCM_CONFIG={") and "_help" not in js.split(";\n", 1)[0] and "window.WCM = {" in js
    assert (tmp_path / "ads.txt").read_text().startswith("google.com, pub-9,")
    adv = (tmp_path / "advertise" / "index.html").read_text()
    assert "Featured brand" in adv and '["a", "b.co"' in adv.replace("&quot;", '"') and "2 brands" in adv and 'data-wcm-ad' not in adv
    assert "adssettings.google.com" in (tmp_path / "privacy" / "index.html").read_text()
