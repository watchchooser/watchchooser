import json, verify_daily as d

def ws(n): return [{"id": f"w{i}", "brand": "B", "name": f"N{i}", "url": f"u{i}", "price": 1, "size": 40, "mov": "Quartz", "wr": 50} for i in range(n)]

def test_a_day_checks_n_watches_and_keeps_only_mismatches():
    def ask(key, model, w, text):
        bad = w["id"].endswith("3")
        return {"fields": {"size": {"verdict": "mismatch" if bad else "match", "page_value": "43.5", "evidence": "43.5 mm"}}}, {"input_tokens": 1000, "output_tokens": 100}
    rows, cost = d.run(ws(100), 8, "2026-12-21", "k", ask=ask, fetch=lambda u: "x" * 400, sleep=0)
    assert len(rows) == 8 and all(r["checked"] for r in rows)
    assert abs(cost - 8 * (1000 * 0.10 + 100 * 0.50) / 1e6) < 1e-9
    assert all((r["mismatches"] != {}) == r["w"]["id"].endswith("3") for r in rows)

def test_the_same_day_picks_the_same_watches_and_skip_list_is_respected():
    a = [w["id"] for w, _ in d.vs.pick(ws(100), 8, seed=d.seed_for("2026-12-21"))]
    assert a == [w["id"] for w, _ in d.vs.pick(ws(100), 8, seed=d.seed_for("2026-12-21"))]
    rows, _ = d.run(ws(100), 8, "2026-12-21", "k", ask=lambda *x: ({"fields": {}}, {}), fetch=lambda u: "x" * 400, sleep=0, skip_ids=set(a))
    assert not {r["w"]["id"] for r in rows} & set(a)

def test_an_unreadable_page_is_recorded_as_unchecked():
    rows, _ = d.run(ws(5), 2, "2026-12-21", "k", ask=lambda *x: ({}, {}), fetch=lambda u: "", sleep=0)
    assert [r["checked"] for r in rows] == [0, 0]
