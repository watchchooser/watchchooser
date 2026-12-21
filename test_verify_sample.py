import json, verify_sample as v

def test_pick_is_half_random_and_a_quarter_targeted():
    ws = [{"url": f"u{i}", "name": "n", "brand": "b", "price": 1, "size": 40, "mov": "Quartz", "wr": 50} for i in range(30)]
    ws += [{"url": f"t{i}", "name": "n", "brand": "b", "price": None, "size": None, "mov": None, "wr": None} for i in range(30)]
    s = v.pick(ws, 10)
    assert sum(1 for _, k in s if k == "random") == 5 and sum(1 for _, k in s if k == "targeted") == 2
    assert all(w["url"].startswith("t") for w, k in s if k == "targeted")

def test_stored_skips_empty():
    assert v.stored({"price": 5, "size": None, "comps": []}) == {"price": 5}

def test_page_text_drops_menus(monkeypatch):
    class R:
        text = "<html><nav>Chronograph Watch</nav><body><p>" + "Case 40 mm. " * 40 + "</p></body></html>"
        def raise_for_status(self): pass
    monkeypatch.setattr(v.requests, "get", lambda *a, **k: R())
    t = v.page_text("http://x")
    assert "Chronograph" not in t and "40 mm" in t

def test_sample_has_a_residual_complications_part():
    ws = [{"url": f"u{i}", "name": "Plain Diver", "brand": "b", "price": 1, "size": 40, "mov": "Quartz", "wr": 50, "comps": ["Chronograph"]} for i in range(20)]
    ws += [{"url": f"c{i}", "name": "Speedtimer Chronograph", "brand": "b", "price": 1, "size": 40, "mov": "Quartz", "wr": 50, "comps": ["Chronograph"]} for i in range(20)]
    kinds = {k for _, k in v.pick(ws, 8)}
    assert "residual_comps" in kinds
    assert all("Plain" in w["name"] for w, k in v.pick(ws, 8) if k == "residual_comps")     # supported ones are not 'residual'
