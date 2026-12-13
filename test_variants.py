import variants as V


def W(name, size=34, url=None, **kw):
    return {"brand": "Erebus Watches", "name": name, "size": size, "mov": "Automatic", "url": url or "https://x/" + name.replace(" ", "-"),
            "id": name, "image_url": "https://img/" + name, "price": 400, **kw}


def test_split_name():
    assert V.split_name("ASCENT 34 Blue Mother of Pearl", "Erebus Watches") == ("ASCENT 34", "Blue Mother of Pearl")
    assert V.split_name("ASCENT 40 GMT White Gunmetal") == ("ASCENT 40 GMT", "White Gunmetal")
    assert V.split_name("Model X - Blue Dial") == ("Model X", "Blue Dial")
    assert V.split_name("Khaki Field 38mm (Black Dial)") == ("Khaki Field 38mm", "Black Dial")
    assert V.split_name("Prospex SPB177J1") == ("Prospex SPB177J1", "")       # nothing to peel: stays on its own
    assert V.split_name("Stainless Steel Lime Green")[0] == ""                # nothing left: not grouped


def test_colourways_fold_but_sizes_stay_apart():
    ws = [W("ASCENT 34 Blue Mother of Pearl", dial_mat="Mother-of-pearl"), W("ASCENT 34 Black Enamel", dial_mat="Mother-of-pearl"),
          W("ASCENT 34 Purple Helix", dial_mat="Mother-of-pearl"), W("ASCENT 40 Blue", size=40), W("ASCENT 40 Black", size=40),
          W("ASCENT 41 Black", size=41)]
    out, folded = V.group(ws)
    by = {w["name"]: w for w in out}
    assert set(by) == {"ASCENT 34", "ASCENT 40", "ASCENT 41 Black"} and folded == 3
    a = by["ASCENT 34"]
    names = [v["name"] for v in a["variants"]]
    assert sorted(names) == ["Black Enamel", "Blue Mother of Pearl", "Purple Helix"]
    assert set(a["aka"]) | {a["id"]} == {"ASCENT 34 Blue Mother of Pearl", "ASCENT 34 Black Enamel", "ASCENT 34 Purple Helix"}
    # the dial material comes from each colourway's own name; a page-wide value isn't copied onto a sibling
    view = {v["name"]: {**a, **v.get("x", {})} for v in a["variants"]}
    assert view["Blue Mother of Pearl"]["dial_mat"] == "Mother-of-pearl"
    assert view["Black Enamel"]["dial_mat"] == "Enamel"
    assert view["Purple Helix"]["dial_mat"] is None
    assert all(v["s"] and v["url"] for v in a["variants"])


def test_unsized_colourway_joins_the_only_size():
    out, _ = V.group([W("ORIGIN 40 Blue", size=40), W("ORIGIN 40 Black", size=None)])
    assert len(out) == 1 and len(out[0]["variants"]) == 2


def test_quartz_and_automatic_stay_apart():
    out, _ = V.group([W("Field Blue"), W("Field Black", mov="Quartz")])
    assert len(out) == 2


def test_same_name_without_colour_words_folds(monkeypatch):
    ws = [W("AA08 Diver", size=41.88, url=f"https://o/products/ra-aa08{i}", dial_color=[c]) for i, c in enumerate(["Black", "Blue", "Green"])]
    ws.append(W("AA08 Diver", size=None, url="https://o/products/ra-aa08x", mov=None))         # bare listing joins
    ws.append(W("Azure", url="https://o/products/ag18"))
    ws.append(W("Azure", url="https://o/products/ag19"))
    ws.append(W("Contemporary Semi-Skeleton", url="https://o/a")); ws.append(W("Contemporary Semi Skeleton", url="https://o/b"))
    out, _ = V.group(ws)
    by = {w["name"]: w for w in out}
    assert len(by["AA08 Diver"]["variants"]) == 4
    assert {v["name"] for v in by["AA08 Diver"]["variants"]} >= {"Black (RA-AA080)", "Blue (RA-AA081)"}
    assert len(by["Azure"]["variants"]) == 2 and len(out) == 3


def test_different_case_thickness_stays_apart():
    out, _ = V.group([W("Professional", size=42, thick=10.9), W("Professional", size=42, thick=11.2), W("Professional", size=42, thick=14.2)])
    assert sorted(len(w.get("variants") or [1]) for w in out) == [1, 2]


def T(name, size=39, **kw):
    return {"brand": "TSAO Baltimore", "name": name, "size": size, "thick": 12.75, "mov": "Automatic", "mov_model": "Miyota 9075",
            "comps": ["GMT", "Date"], "url": "https://x/" + name.replace(" ", "-"), "id": name, "image_url": "https://img/" + name, "price": 900, **kw}


def test_unknown_colour_names_fold_into_the_model_a_sibling_shows():
    # "Camden Orange", "Raven Purple", "Polar White": only the last word is a known colour, so the model name keeps the
    # first word. A sibling listing with the plain model name shows where the model ends (TSAO Baltimore, Dec 2026).
    ws = [T("Steel Torsk GMT 39 - Purple Meteorite", price=950), T("Steel Torsk GMT 39 - Camden Orange"),
          T("Steel Torsk GMT 39 Pastel Series - Arctic Blue"), T("Steel Torsk GMT 39 Pastel Series - Cotton Candy Pink"),
          T("Steel Torsk GMT 39 Pastel Series - Olive Green"),
          T("Steel Torsk-Diver Pro Midnight Blue", size=43, mov_model=None, comps=[]), T("Steel Torsk-Diver Pro Polar White", size=43, mov_model=None, comps=[])]
    out, folded = V.group(ws)
    by = {w["name"]: w for w in out}
    assert set(by) == {"Steel Torsk GMT 39", "Steel Torsk-Diver Pro"}, set(by)
    assert sorted(v["name"] for v in by["Steel Torsk GMT 39"]["variants"]) == [
        "Camden Orange", "Pastel Series Arctic Blue", "Pastel Series Cotton Candy Pink", "Pastel Series Olive Green", "Purple Meteorite"]
    assert sorted(v["name"] for v in by["Steel Torsk-Diver Pro"]["variants"]) == ["Midnight Blue", "Polar White"]


def test_sibling_rule_keeps_different_watches_apart():
    # a GMT, another calibre, another size or a model word ("Sport") is never moved into the colour name
    ws = [T("Field 38 Black", comps=[]), T("Field 38 GMT Black"), T("Field 38 GMT Blue"),
          T("Killy Black", comps=[]), T("Killy Sport Black", comps=[]),
          T("Diver - Blue", mov_model="Miyota 9015", comps=[]), T("Diver - Polar Night", mov_model="NH35", comps=[])]
    out, _ = V.group(ws)
    names = {w["name"] for w in out}
    assert "Field 38 GMT" in names and "Field 38" not in {w["name"] for w in out if len(w.get("variants") or []) > 2}
    assert any(n.startswith("Killy Sport") for n in names)
    assert any("Polar Night" in n for n in names)                   # NH35 vs Miyota 9015: two watches


def test_brand_only_prefix_is_not_a_model():
    ws = [dict(T("Zegarek Tsao Baltimore - Grande Finale - Blue"), brand="Tsao Baltimore"),
          dict(T("Zegarek Tsao Baltimore - Morning Star - Red"), brand="Tsao Baltimore")]
    out, _ = V.group(ws)
    assert len(out) == 2


def test_engraving_choices_are_not_colourways():
    import variants
    w = {"brand": "Filippo Loreti", "name": "NHRA 75 Red & Blue Chronograph Limited Edition", "option_names": ["Caseback Engraving"],
         "variants": [{"name": f"Moment {i}", "options": [f"Moment {i}"], "price": 299.0, "available": i == 7} for i in range(75)]}
    variants.collapse_engravings(w)
    assert w["variants"] == [] and w["engraving_choices"] == 75
    w2 = {"option_names": ["Colour", "Engraving"], "variants": [{"options": [c, e], "available": False} for c in ("Red", "Blue") for e in ("A", "B", "C")]}
    variants.collapse_engravings(w2)
    assert [v["options"] for v in w2["variants"]] == [["Red"], ["Blue"]]
