import json, random
import drip

def W(i, h="a.com", **k): return {"id": str(i), "name": f"n{i}", "brand": "B", "url": f"https://{h}/p{i}", "size": 40, "thick": 10, "lug": 20, "mat": "Steel", "mov": "Auto", "wr": 100, **k}

def test_select_priority_first_one_per_host_cap_and_skips():
    ws = [W(1, "a.com"), W(2, "a.com"), W(3, "a.com"), W(4, "b.com"), W(5, "c.com"), W(6, "blocked.com"), W(7, "d.com", size=None, thick=None)]
    got = drip.select(ws, 10, 2, ["3", "6", "9"], {"5"}, {"blocked.com"}, random.Random(1))
    ids = [w["id"] for w, _ in got]
    assert ids[0] == "3" and "6" not in ids and "5" not in ids          # priority first; blocked site and already-read watch left out
    assert sum(1 for w, _ in got if w["url"].startswith("https://a.com")) == 2   # at most 2 per site
    assert dict((w["id"], t) for w, t in got)["3"] == "flagged" and dict((w["id"], t) for w, t in got)["7"] == "thin"
    assert len(drip.select(ws, 2, 2, [], set(), set(), random.Random(1))) == 2

def test_priority_ids_orders_high_scan_and_need_page_before_unsure():
    rows = [{"watch_id": "1", "kind": "scan", "payload": json.dumps({"confidence": "medium"})},
            {"watch_id": "2", "kind": "scan", "payload": json.dumps({"confidence": "high"})},
            {"watch_id": "3", "kind": "issue", "payload": json.dumps({"need_page": True})},
            {"watch_id": "4", "kind": "issue", "payload": json.dumps({"need_page": False})},
            {"watch_id": "5", "kind": "held", "payload": json.dumps({"verdict": "unsure"})}, {"watch_id": "2", "kind": "held", "payload": "{}"}]
    assert drip.priority_ids(rows) == ["2", "3", "1", "5"]

def fake_ask(mm):
    def ask(key, model, w, text): return {"fields": {k: {"verdict": "mismatch", "page_value": v, "evidence": "q"} for k, v in mm.items()}}, {"input_tokens": 1000, "output_tokens": 100}
    return ask

def test_check_host_flags_blocks_and_stops_on_block():
    m = drip.Money(1.0)
    rows, st = drip.check_host("a.com", [(W(1), "random"), (W(2), "random")], "k", m, fetch=lambda u: (200, "x" * 400), ask=fake_ask({"mat": "Bronze", "price": "9"}), gap=0)
    assert st is None and rows[0]["mismatches"]["mat"]["confirmed"] is True and rows[0]["mismatches"]["price"]["checked_by"] == "haiku+sonnet"
    rows, st = drip.check_host("a.com", [(W(1), "random"), (W(2), "random")], "k", m, fetch=lambda u: (429, ""), ask=fake_ask({}), gap=0)
    assert st == 429 and len(rows) == 1                                  # one block ends the site's turn

def test_sonnet_is_asked_only_for_size_and_price_and_must_agree():
    calls = []
    def ask(key, model, w, text):
        calls.append(model)
        return {"fields": ({"mat": {"verdict": "mismatch", "page_value": "Bronze", "evidence": "Bronze"}, "size": {"verdict": "mismatch", "page_value": "42 mm", "evidence": "42 mm"}} if model == drip.HAIKU else {"size": {"verdict": "mismatch"}})}, {"input_tokens": 1000, "output_tokens": 100}
    rows, _ = drip.check_host("a.com", [(W(1), "random")], "k", drip.Money(1.0), fetch=lambda u: (200, "x" * 400), ask=ask, gap=0)
    mm = rows[0]["mismatches"]
    assert calls == [drip.HAIKU, drip.SONNET] and mm["size"]["confirmed"] and mm["size"]["checked_by"] == "haiku+sonnet" and mm["mat"]["checked_by"] == "haiku"
    calls.clear()
    rows, _ = drip.check_host("a.com", [(W(1), "random")], "k", drip.Money(1.0), fetch=lambda u: (200, "x" * 400), ask=lambda *a: (ask(*a)[0] if a[1] == drip.HAIKU else {"fields": {}}, {}), gap=0)
    assert rows[0]["mismatches"]["size"]["confirmed"] is False              # Sonnet disagreed: not published

def test_auto_value_guards():
    w = W(1, name="Diver 40mm Blue")
    ok = lambda f, page, ev, **k: drip.auto_value(w, f, dict({"confirmed": True, "page": page, "evidence": ev, "stored": 38}, **k))
    assert ok("size", "40 mm", "Case: 40 mm") == 40.0
    assert ok("size", "42 mm", "Case: 42 mm") is None                       # title says 40mm: title size wins
    assert ok("size", "38/41 mm", "38/41 mm") is None and ok("size", "90 mm", "90 mm") is None   # two sizes / out of range
    assert ok("size", "40 mm", "something else") is None                    # evidence must contain the value
    assert ok("size", "40 mm", "40 mm", confirmed=False) is None
    assert ok("price", "500", "500") is None
    assert ok("mat", "Bronze", "Material: Bronze") is None and ok("mov_model", "VH31A", "caliber VH31A") == "VH31A"
    assert ok("comps", "Date", "Date") is None

def test_proposals_get_one_click_only_for_confirmed_non_price_fields():
    rows = [{"w": W(1, name="Plain"), "tier": "flagged", "checked": 1, "mismatches": {"mat": {"stored": "Steel", "page": "Bronze", "evidence": "Bronze", "confirmed": True}, "price": {"stored": 5, "page": "9", "evidence": "q", "confirmed": False}}},
            {"w": W(2), "tier": "random", "checked": 1, "mismatches": {}}]
    props = drip.proposals(rows, "2026-12-21")
    assert len(props) == 1 and props[0]["suggest"]["field"] == "mat" and not props[0].get("auto")

def test_auto_value_movement_vocabulary_and_jump_guard():
    w = W(1)
    f = lambda field, page, ev, stored: drip.auto_value(w, field, {"confirmed": True, "page": page, "evidence": ev, "stored": stored})
    assert f("mov", "remontage manuel", "remontage manuel", "Automatic") == "Manual"
    assert f("mov", "mecha-quartz automatic", "mecha-quartz automatic", "Automatic") is None
    assert f("mov", "Quartz", "Movement: quartz", "Automatic") == "Quartz"
    assert f("thick", "13.8 mm", "13.8 mm", 7.9) is None and f("thick", "8 mm", "8 mm", 6.0) == 8.0


def test_a_buckle_width_is_not_the_lug_width():
    import drip
    assert drip.buckle_only("Luminox signature buckle, 24mm") and drip.buckle_only("polished steel 316L clasp 20.00mm")
    for ok in ("Lug: 20 Buckle: 16", "Band 24mm Stainless Steel With Fold Over Buckle", "Entrecorne 22 mm Boucle Ardillon, 20 mm",
               "Bracelet: 20mm Clasp: 16mm", "WIDTH: 20 mm BUCKLE: Pin buckle", "22mm Cowhide leather Pin buckle"):
        assert not drip.buckle_only(ok), ok
