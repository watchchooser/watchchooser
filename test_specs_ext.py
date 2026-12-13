from specs_ext import parse_extra, enrich_record, calibre_for, derive_na
from scraper import parse_specs

SPEC = """Case diameter: 40mm
Lug to lug: 47mm
Thickness: 12.5mm
Weight: 145g (on bracelet)
Crystal: Double-domed sapphire with inner AR coating
Caseback: Screw-down, sapphire exhibition
Crown: Screw-down signed crown
Water resistance: 200m
Bezel: 120-click unidirectional ceramic insert
Dial: Blue sunburst, applied indices
Movement: Seiko NH35A automatic, hand winding and hacking
Power reserve: 41 hours
Frequency: 21,600 bph
Bracelet: 316L stainless steel with on-the-fly micro-adjust clasp"""

def test_parse_extra_full_block():
    s = parse_specs(SPEC, "Explorer 40 Blue")
    assert s["crystal"] == "Sapphire"
    assert s["crystal_shape"] == "Double-domed"
    assert s["caseback"] == "Exhibition" and s["caseback_screw"] is True
    assert s["screw_crown"] is True
    assert s["bezel"] == "Unidirectional rotating"
    assert s["dial_color"] == ["Blue"]
    assert "Applied indices" in s["markers"]
    assert s["weight"] == 145
    assert s["pr"] == 41 and s["freq"] == 21600 and s["hand_wind"] is True
    assert s["strap"] == ["Bracelet"] and s["micro_adj"] is True
    assert s["wr"] == 200 and s["size"] == 40

def test_solid_snap_back_and_push_crown():
    s = parse_extra("Solid stainless steel caseback, snap-on caseback. Push-pull crown. Mineral crystal. Leather strap.")
    assert s["caseback"] == "Solid" and s["caseback_screw"] is False and s["screw_crown"] is False
    assert s["crystal"] == "Mineral" and s["strap"] == ["Leather"]

def test_quartz_battery_and_na():
    rec = parse_specs("Japanese Miyota 2035 quartz movement. Battery life approx. 3 years. Hardlex crystal.")
    assert rec["battery"] == 3 and rec["crystal"] == "Hardlex (mineral)" and rec["mov"] == "Quartz"
    r = enrich_record({"name": "Field", **rec})
    assert {"pr", "hand_wind", "freq"} <= set(r["na"]) and "battery" not in r["na"]
    assert r["mov_maker"] == "Miyota (Citizen)"

def test_solar_beats_quartz():
    s = parse_specs("Eco-Drive solar quartz movement, 6 month power reserve")
    assert s["mov"] == "Solar"

def test_calibre_table():
    cal, spec = calibre_for("Sellita SW200-1")
    assert spec["freq"] == 28800 and spec["pr"] == 41
    assert calibre_for("Miyota 9039,")[1]["_date"] == "none"
    assert calibre_for("Movement Caliber Height") == (None, None)

def test_enrich_from_calibre_never_overwrites():
    r = enrich_record({"name": "Diver", "mov": "Automatic", "mov_model": "Miyota 9039", "pr": 50})
    assert r["pr"] == 50                      # confirmed value kept
    assert r["freq"] == 28800 and r["src"]["freq"] == "calibre:9039"
    assert r["date_fn"] == "No date" and r["na"] == ["battery"]

def test_enrich_respects_explicit_na():
    r = enrich_record({"name": "x", "mov_model": "NH35", "na": ["pr"]})
    assert "pr" not in r and "pr" in r["na"]

def test_mov_model_power_reserve_suffix():
    assert enrich_record({"name": "x", "mov": "Automatic", "mov_model": "Caliber X1, 70h"})["pr"] == 70

def test_dial_colour_from_variants():
    r = enrich_record({"name": "Field 38", "option_names": ["Dial Color"],
                       "variants": [{"name": "Cream", "options": ["Cream"]}, {"name": "Olive Green", "options": ["Olive Green"]}]})
    assert r["dial_color"] == ["Cream", "Green"]

def test_leather_only_micro_adjust_na():
    r = enrich_record({"name": "Dress watch on brown leather strap"})
    assert r["strap"] == ["Leather"] and "micro_adj" in r["na"]

def test_release_date_is_not_a_date_complication():
    assert "date_fn" not in parse_extra("Release date: March 2025. Ships by end of month.")

def test_derive_na_drops_entries_with_values():
    assert derive_na({"mov": "Quartz", "pr": 12}).get("na") == ["freq", "hacking", "hand_wind"]

def test_calibre_from_title_only_when_unambiguous():
    assert enrich_record({"name": "Field Watch NH35 Automatic"})["mov_model"] == "NH35"
    assert "mov_model" not in enrich_record({"name": "Sub Dive NH35/8215 Mechanical"})

def test_date_from_calibre_plus_page_mention():
    assert enrich_record({"name": "x", "mov_model": "6R35", "comps": ["Date"]})["date_fn"] == "Date"
    assert "date_fn" not in enrich_record({"name": "x", "mov_model": "6R35"})


def test_calibre_values_are_refreshed_and_sw200_versions_differ():
    r = enrich_record({"name": "A", "mov_model": "Sellita SW200-1", "pr": 38, "src": {"pr": "calibre:SW200-1"}})
    assert r["pr"] == 41 and r["jewels"] == 26
    assert enrich_record({"name": "B", "mov_model": "Sellita SW200-2"})["pr"] == 65
    assert enrich_record({"name": "C", "mov_model": "Sellita SW200"})["pr"] == 38
    assert enrich_record({"name": "D", "mov_model": "Sellita SW200-1", "pr": 38})["pr"] == 38      # the maker's own figure stays


def test_calibres_16_to_50():
    def cal(m): return calibre_for(m)[1] or {}
    assert cal("Ronda 515.24H")["_comps"] == ["GMT"]
    assert cal("Ronda 515")["battery"] == 3.8 and cal("Ronda 5152")["battery"] is None
    assert cal("VALJOUX7750")["jewels"] == 25 and cal("ETA2892-A2")["pr"] == 50
    assert cal("Sellita SW330-2")["pr"] == 56 and cal("Sellita SW330")["pr"] is None
    assert cal("Sellita SW510")["jewels"] == 27 and cal("2315")["mov_h"] == 4.15


def test_brand_page_beats_calibre_specs():
    r = enrich_record({"name": "A", "mov_model": "Miyota 9039", "comps": ["Date"], "pr": 40, "jewels": 25})
    assert r.get("date_fn") != "No date" and r["pr"] == 40 and r["jewels"] == 25


def test_brand_page_movement_details_are_read_and_kept():
    from specs_ext import parse_extra
    s = parse_extra("NH35 automatic, 24 jewels. Movement height: 5,3 mm. Lift angle: 52°. Accuracy -10 to +15 seconds per day")
    assert (s["jewels"], s["mov_h"], s["lift"], s["accuracy"]) == (24, 5.3, 52, "-10/+15 s/day")
    r = enrich_record(dict(s, name="A", mov_model="NH35"))
    assert (r["mov_h"], r["lift"], r["accuracy"]) == (5.3, 52, "-10/+15 s/day")
    assert parse_extra("Accuracy: +/- 20 sec/month. Jewels: 1")["accuracy"] == "±20 s/month"
    assert "jewels" not in parse_extra("12 jewel hour markers. Case height 12 mm, +5 seconds per day")
    assert "mov_h" not in parse_extra("Case height 12 mm")
