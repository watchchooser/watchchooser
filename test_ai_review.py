import json
import ai_review as r

def fake(replies):
    """call_fn that answers by stage from a function and records the stages used"""
    seen = []
    def f(*a):
        model, system, user, stage = (r.CHEAP, *a) if len(a) == 3 else a
        seen.append((stage, model)); return json.dumps(replies(stage, model, user))
    f.seen = seen; return f

def test_parse_json_takes_the_array_out_of_chatty_replies():
    assert r.parse_json('Sure! [{"i": 1}] hope that helps') == [{"i": 1}]
    assert r.parse_json("no json here") is None

def test_budget_counts_every_call_and_stops():
    b = r.Budget(0.001); b.add(r.STRONG, {"input_tokens": 1000, "output_tokens": 0}, "x")
    assert b.over() and abs(b.spent - 0.002) < 1e-9

def test_held_verdicts_are_matched_back_to_their_listing_and_only_high_confidence_becomes_a_decision():
    held = [{"reason": "Not a watch: strap", "watch": {"id": "a", "brand": "B", "name": "Leather strap"}},
            {"reason": "No specs and no price", "watch": {"id": "b", "brand": "B", "name": "Diver 40"}},
            {"reason": "No specs and no price", "watch": {"id": "c", "brand": "B", "name": "Odd"}}]
    out = {0: ("remove", "high"), 1: ("publish", "medium"), 2: ("unsure", "low")}
    props = r.stage_held(held, fake(lambda st, m, u: [{"i": i, "verdict": v, "confidence": c, "why": "x"} for i, (v, c) in out.items()]))
    assert [p["id"] for p in props] == ["a", "b", "c"]
    assert r.decisions_file(props) == {"published": [], "removed": ["a"]}

def test_a_reply_that_is_not_json_just_gives_no_verdicts():
    props = r.stage_held([{"reason": "x", "watch": {"id": "a", "name": "n"}}], lambda s, u, st: "I cannot help")
    assert props == []

def test_scan_flags_come_back_with_the_watch_that_owns_them():
    ws = [{"id": "1", "brand": "B", "name": "Ok", "size": 40}, {"id": "2", "brand": "B", "name": "Odd", "size": 25.6}]
    props = r.stage_scan(ws, fake(lambda st, m, u: [{"i": 1, "problem": "size too small", "field": "size", "confidence": "high"}]))
    assert [(p["id"], p["field"]) for p in props] == [("2", "size")]

def test_page_check_asks_the_strong_model_only_when_the_cheap_one_finds_a_mismatch():
    ws = [{"id": "1", "brand": "B", "name": "A", "url": "u1", "size": 25.6}, {"id": "2", "brand": "B", "name": "C", "url": "u2", "size": 40}]
    def replies(st, m, u):
        bad = "25.6" in u
        return {"fields": {"size": {"verdict": "mismatch" if bad else "match", "page_value": "43.5 mm", "evidence": "43.5 mm"}}}
    f = fake(replies)
    props = r.stage_pages([(w, "scan") for w in ws], lambda m, s, u, st: f(m, s, u, st), lambda url: "x" * 400)
    assert sum(1 for stg, m in f.seen if m == r.STRONG) == 1
    bad = next(p for p in props if p["id"] == "1")
    assert bad["mismatches"]["size"]["confirmed"] is True and not next(p for p in props if p["id"] == "2")["mismatches"]

def test_summary_reports_cost_and_what_needs_the_user():
    b = r.Budget(3); b.add(r.CHEAP, {"input_tokens": 1_000_000, "output_tokens": 0}, "held")
    props = [{"kind": "held", "id": "a", "verdict": "remove", "confidence": "high", "held_because": "Not a watch: strap"}]
    t = r.summarise(props, b, ["held"])
    assert "$0.10" in t and "settled with high confidence" in t and "Not a watch" in t

def test_each_proposal_gets_the_one_action_behind_its_accept_button():
    props = [{"kind": "held", "id": "a", "verdict": "remove", "confidence": "high"},
             {"kind": "held", "id": "b", "verdict": "publish", "confidence": "low"},
             {"kind": "page", "id": "c", "url": "https://x/y", "mismatches": {"size": {"stored": 25.6, "page": "43.5 mm", "confirmed": True},
                                                                              "price": {"stored": 1, "page": "$9", "confirmed": True}}},
             {"kind": "page", "id": "d", "url": "u", "mismatches": {"size": {"stored": 30, "page": "40 mm", "confirmed": False}}},
             {"kind": "issue", "id": "e", "check": "label", "verdict": "real", "fix": {"field": "mat", "value": "Steel"}},
             {"kind": "issue", "id": "f", "check": "size", "verdict": "false_alarm", "confidence": "high", "brand": "B", "name": "N", "detail": "d"}]
    s = {p["id"]: p.get("suggest") for p in r.add_suggestions(props)}
    assert s["a"] == {"type": "listing", "decision": "removed"} and s["b"] is None
    assert s["c"]["field"] == "size" and s["c"]["value"] == "43.5"          # price is never a one-click fix
    assert s["d"] is None                                                   # not confirmed by both models
    assert s["e"]["type"] == "override" and s["f"]["type"] == "ignore"

def test_the_ai_page_is_wired_into_the_admin():
    import pathlib
    assert '<script src="/admin/nav.js"></script>' in pathlib.Path("admin-ai.html").read_text()
    assert "/admin/ai" in pathlib.Path("admin-nav.js").read_text() and "admin-ai.html" in pathlib.Path("build_site.py").read_text()
    assert "onRequestPost" in pathlib.Path("functions/api/admin/overrides.js").read_text()

def test_the_flag_page_is_wired_into_the_admin():
    import pathlib
    assert '<script src="/admin/nav.js"></script>' in pathlib.Path("admin-flags.html").read_text(encoding="utf-8")
    build = pathlib.Path("build_site.py").read_text(encoding="utf-8")
    assert "/admin/flags" in pathlib.Path("admin-nav.js").read_text(encoding="utf-8") and "admin-flags.html" in build and '"flag.js"' in build
    assert "wc-admin" in pathlib.Path("analytics.js").read_text(encoding="utf-8")

def test_noprice_stage_checks_one_watch_per_brand_that_has_no_price_at_all():
    ws = [{"id": "1", "brand": "A", "name": "a1", "url": "u1"}, {"id": "2", "brand": "A", "name": "a2", "url": "u2", "price": None},
          {"id": "3", "brand": "B", "name": "b1", "url": "u3", "price": 100}, {"id": "4", "brand": "C", "name": "c1", "url": "u4"}]
    seen = []
    def f(model, system, user, stage): seen.append(stage); return json.dumps({"price_shown": "yes", "price_text": "$5", "why": "x"})
    props = r.stage_noprice(ws, f, lambda u: "x" * 400)
    assert sorted(p["brand"] for p in props) == ["A", "C"] and len(seen) == 2          # B has a price somewhere, so it is not checked
    assert "scraper fault" in r.summarise(props, r.Budget(3), ["noprice"])

def test_overrides_are_flagged_when_the_scrape_catches_up_or_changes():
    ws = [{"id": "a", "brand": "B", "name": "A", "size": 43.5}, {"id": "b", "brand": "B", "name": "B", "size": 41.0}, {"id": "c", "brand": "B", "name": "C", "size": 25.6}]
    ov = {"a": {"size": {"state": "value", "value": 43.5, "base": 25.6}},        # scrape now reads 43.5: redundant
          "b": {"size": {"state": "value", "value": 43.5, "base": 25.6}},        # scrape reads 41.0, neither: changed
          "c": {"size": {"state": "value", "value": 43.5, "base": 25.6}}}        # still the old value: fine
    got = {p["id"]: p["status"] for p in r.stage_overrides(ws, ov)}
    assert got == {"a": "redundant", "b": "changed"}

def test_delivery_without_a_token_is_skipped_not_failed(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_D1_TOKEN", raising=False)
    assert "not set" in r.deliver_to_d1([{"kind": "held", "id": "a"}], "2026-12-21")

def test_second_opinion_that_disagrees_removes_the_one_click_fix():
    w = {"id": "1", "brand": "B", "name": "A", "url": "u1", "size": 25.6}
    def f(m, s, u, st): return json.dumps({"fields": {"size": {"verdict": "mismatch", "page_value": "43.5 mm", "evidence": "43.5 mm"}}})
    other = lambda s, u: json.dumps({"fields": {"size": {"verdict": "match", "page_value": "25.6", "evidence": "x"}}})
    props = r.add_suggestions(r.stage_pages([(w, "scan")], f, lambda url: "x" * 400, second=other))
    assert props[0]["mismatches"]["size"]["second_opinion"] == "disagree" and "suggest" not in props[0]
    agree = lambda s, u: f(0, s, u, 0)
    props = r.add_suggestions(r.stage_pages([(w, "scan")], f, lambda url: "x" * 400, second=agree))
    assert props[0]["mismatches"]["size"]["second_opinion"] == "agree" and props[0]["suggest"]["value"] == "43.5"

def test_openai_cost_is_counted_with_its_own_prices():
    b = r.Budget(3); b.add("gpt-6.1-terra", {"input_tokens": 1_000_000, "output_tokens": 0}, "x"); assert abs(b.spent - 1.0) < 1e-9
