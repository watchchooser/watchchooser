import json, verify_sample as v

def test_pick_is_half_random_half_targeted():
    ws = [{"url": f"u{i}", "name": "n", "brand": "b", "price": 1, "size": 40, "mov": "Quartz", "wr": 50} for i in range(30)]
    ws += [{"url": f"t{i}", "name": "n", "brand": "b", "price": None, "size": None, "mov": None, "wr": None} for i in range(30)]
    s = v.pick(ws, 10)
    assert len(s) == 10 and sum(1 for _, k in s if k == "random") == 5 and sum(1 for _, k in s if k == "targeted") == 5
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
