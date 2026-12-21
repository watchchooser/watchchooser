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
    rows, st = drip.check_host("a.com", [(W(1), "random"), (W(2), "random")], "k", m, fetch=lambda u: (200, "x" * 400), ask=fake_ask({"mat": "Bronze", "price": "9"}), gap=0, qc_rate=0)
    assert st is None and rows[0]["mismatches"]["mat"]["confirmed"] is True and rows[0]["mismatches"]["price"]["confirmed"] is False
    rows, st = drip.check_host("a.com", [(W(1), "random"), (W(2), "random")], "k", m, fetch=lambda u: (429, ""), ask=fake_ask({}), gap=0)
    assert st == 429 and len(rows) == 1                                  # one block ends the site's turn

def test_quality_sample_overrules_and_cost_cap_stops():
    m = drip.Money(1.0)
    def ask(key, model, w, text):
        return {"fields": ({"mat": {"verdict": "mismatch", "page_value": "Bronze", "evidence": "q"}} if model == drip.HAIKU else {})}, {"input_tokens": 1000, "output_tokens": 100}
    rows, _ = drip.check_host("a.com", [(W(1), "random")], "k", m, fetch=lambda u: (200, "x" * 400), ask=ask, gap=0, qc_rate=1)
    assert rows[0]["mismatches"]["mat"]["confirmed"] is False and rows[0]["qc"] == {"flagged": 1, "agreed": 0}
    m2 = drip.Money(0.0); rows, _ = drip.check_host("a.com", [(W(1), "random")], "k", m2, fetch=lambda u: (200, "x" * 400), ask=fake_ask({}), gap=0)
    assert rows == []

def test_proposals_get_one_click_only_for_confirmed_non_price_fields():
    rows = [{"w": W(1), "tier": "flagged", "checked": 1, "qc": None, "mismatches": {"mat": {"stored": "Steel", "page": "Bronze", "evidence": "q", "confirmed": True}, "price": {"stored": 5, "page": "9", "evidence": "q", "confirmed": False}}},
            {"w": W(2), "tier": "random", "checked": 1, "qc": None, "mismatches": {}}]
    props = drip.proposals(rows, "2026-12-21")
    assert len(props) == 1 and props[0]["suggest"]["field"] == "mat" and props[0]["suggest"]["value"] == "Bronze"
