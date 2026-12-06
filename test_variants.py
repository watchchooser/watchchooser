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
