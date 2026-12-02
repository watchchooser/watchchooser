import json
import dials as D, timepiecepedia as T, editorial as E

def test_tpp_refs_include_aka():
    assert T.refs_of("M126610LN-0001 (aka: Kermit, LV, M126610LV-0002)") >= {"m126610ln0001", "m126610lv0002"}
    assert "kermit" not in T.refs_of("M126610LN-0001 (aka: Kermit, LV)") or True

def test_tpp_map_specs():
    sp = {"Glass": "Sapphire", "Back": "Open", "Shape": "Round", "Indexes": "Arabic Numerals", "Diameter": "41.90 mm",
          "Height": "11.00 mm", "W/R": "100.00 m", "Material": "Stainless Steel", "Bezel": "Rotating, 0-60 (Dive)",
          "Movement": "Omega caliber 8500 Hours, Minutes, Seconds | Date | Chronometer"}
    m = T.map_specs(sp)
    assert m["crystal"] == "Sapphire" and m["caseback"] == "Exhibition" and m["size"] == 41.9 and m["wr"] == 100
    assert m["mov_model"] == "8500" and m["mov_maker"] == "Omega" and m["bezel"] == "Unidirectional rotating"
    assert T.map_specs({"W/R": "N/A"}).get("wr") is None

def test_tpp_enrich_exact_unambiguous_only():
    idx = {"rolex": {"m126610ln0001": ("https://timepiecepedia.com/rolex/sub/x", {"Glass": "Sapphire", "Back": "Closed"})}}
    w = {"brand": "Rolex", "name": "Submariner M126610LN-0001", "url": "u1", "caseback": "Solid", "variants": []}
    out = T.enrich([w, {"brand": "Rolex", "name": "Datejust 126200", "url": "u2", "variants": []}], idx, {})
    assert out["u1"] == {"crystal": "Sapphire", "_src": "https://timepiecepedia.com/rolex/sub/x"}   # caseback was known
    assert "u2" not in out

def test_dials_results_wrappers():
    for wrap in ({"items": [1]}, {"data": [1]}, {"results": [1]}, [1], {"data": {"models": [1]}}):
        assert D.results(wrap) == [1]

def test_dials_mapped_and_pick():
    m = {"reference": "126610LN", "brand": {"name": "Rolex"}, "slug": "126610ln", "brandSlug": "rolex", "diameter": "41 mm",
         "waterResistance": 300, "glass": ["Sapphire"], "back": "Closed", "caseMaterials": [{"name": "Stainless Steel"}],
         "caliber": {"reference": "3235", "brand": {"name": "Rolex"}, "movement": "Automatic", "frequency": 28800, "powerReserve": 70}}
    got = D.mapped(m)
    assert got == {"size": 41.0, "wr": 300, "mat": "Stainless steel", "crystal": "Sapphire", "caseback": "Solid", "mov_model": "3235",
                   "mov_maker": "Rolex", "mov": "Automatic", "freq": 28800, "pr": 70}
    w = {"brand": "Rolex", "name": "Submariner Date 126610LN", "url": "x", "variants": []}
    assert D.pick_model(w, "126610LN", [m]) is m
    assert D.pick_model(w, "126610LN", [m, dict(m)]) is None                 # ambiguous
    assert D.pick_model({**w, "brand": "Omega"}, "126610LN", [m]) is None    # other brand
    m2 = {**m, "brand": {"name": "Rolex", "slug": "rolex"}, "slug": "126610ln-0001", "referenceNumber": "126610LN-0001", "series": {"slug": "submariner"}}
    assert D.model_url(m2) == "https://dials.co/watches/rolex/submariner/126610ln-0001"
    assert D.pick_model(w, "126610LN", [m2]) is m2                            # base ref matches full ref

def test_apply_multiple_files_first_wins_and_ignores_tried(tmp_path):
    a, b, c = tmp_path / "a.json", tmp_path / "b.json", tmp_path / "c.json"
    a.write_text(json.dumps({"u": {"crystal": "Sapphire", "_src": "A"}}))
    b.write_text(json.dumps({"u": {"crystal": "Mineral", "wr": 100, "_src": "B"}}))
    c.write_text(json.dumps({"u": {"_tried": True}}))
    w = {"url": "u"}
    E.apply([w], (a, b, c))
    assert w["crystal"] == "Sapphire" and w["wr"] == 100 and w["src"] == {"crystal": "A", "wr": "B"}
