import json, types
import pytest, drip, quality_push as q

def W(**k): return {"id": "1", "name": "Diver", "brand": "B", "url": "https://a.com/p", "size": 40, "thick": None, "mat": "Titanium", "mov": "Quartz", "mov_model": "Miyota 2035", "currency": "USD", "price": 100, **k}
def R(**k): return {f: {"value": v, "evidence": f"{f} {v}"} for f, v in k.items()}

def test_differences_compare_and_fill_gaps():
    d = q.differences(W(), R(size="40 mm", thick="12 mm", mat="stainless steel", mov_model="2035", price="90", currency="EUR"))
    assert set(d) == {"thick", "mat"}                        # same size, calibre contained, foreign-currency price ignored

def test_decide_needs_two_matching_readings():
    mm = q.decide(W(), R(size="42 mm", thick="12", mat="Stainless steel"), R(size="40", thick="13", mat="Stainless steel"))
    assert "size" not in mm                                  # second reader agrees with what we store
    assert mm["thick"]["confirmed"] is False and mm["thick"]["other_reading"] == "13" and mm["mat"]["confirmed"]
    mm["mat"]["evidence"] = "brushed case"
    assert drip.auto_value(W(), "mat", mm["mat"]) is None     # evidence does not mention steel
    mm["mat"]["evidence"] = "316L stainless steel case"
    assert drip.auto_value(W(), "mat", mm["mat"]) == "Stainless steel"

def test_read_all_blind_two_readers_and_stops_at_the_limit():
    seen = []
    def ask(model, prompt):
        seen.append((model, prompt)); return {"0": R(thick="12 mm")}
    fetched = [(W(), "thin", "x" * 400, ""), (W(), "thin", "", "blocked 403")]
    rows, stop = q.read_all(fetched, ask=ask)
    assert not stop and [m for m, _ in seen] == ["haiku", "sonnet"] and "Miyota" not in seen[0][1]
    assert [r["checked"] for r in rows] == [0, 1] and rows[1]["mismatches"]["thick"]["confirmed"]
    def full(model, prompt): raise q.LimitReached("usage limit")
    rows, stop = q.read_all(fetched, ask=full)
    assert stop == "usage limit" and [r["checked"] for r in rows] == [0]     # unread pages are not marked as done

def test_claude_call_uses_the_plan_not_an_api_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    def run(cmd, **kw):
        assert "ANTHROPIC_API_KEY" not in kw["env"] and cmd[cmd.index("--tools") + 1] == ""
        return types.SimpleNamespace(stdout=json.dumps({"is_error": False, "result": 'ok {"pages": {"0": {}}}'}), stderr="", returncode=0)
    assert q.claude("haiku", "p", run=run) == {"0": {}}
    bad = lambda cmd, **kw: types.SimpleNamespace(stdout=json.dumps({"is_error": True, "result": "You've hit your usage limit"}), stderr="", returncode=1)
    with pytest.raises(q.LimitReached): q.claude("haiku", "p", run=bad)

def test_trim_keeps_specs():
    t = "Intro " * 200 + "filler " * 2000 + "Water resistance 200 m" + " tail" * 500
    assert len(q.trim(t)) <= 3500 and "200 m" in q.trim(t)


def test_listing_agreement():
    import quality_listings as L
    yes = {"verdict": "remove", "confidence": "high"}
    assert L.agree(yes, {"verdict": "remove", "confidence": "medium"}) == "removed"
    assert L.agree(yes, {"verdict": "publish", "confidence": "high"}) is None
    assert L.agree(yes, {"verdict": "remove", "confidence": "low"}) is None
    assert L.agree({"verdict": "unsure", "confidence": "high"}, {"verdict": "unsure", "confidence": "high"}) is None
    assert L.agree(None, yes) is None
    held = [{"reason": "r", "watch": {"id": "abc123", "name": "Strap", "brand": "B"}}]
    got = L.judge("sonnet", held, ask=lambda *a, **k: [{"i": 0, "verdict": "remove", "confidence": "high"}, {"i": 9}])
    assert list(got) == ["abc123"]


def test_window_spent():
    a = "2026-12-22 15:20:00"
    rows = [("2026-12-22 14:33:00", 900), ("2026-12-22 16:00:00", 500), ("2026-12-22 18:00:00", 400)]
    assert q.window_spent(rows, "2026-12-22 19:00:00", a) == 900          # before the reset doesn't count
    assert q.window_spent(rows, "2026-12-22 21:00:00", a) == 0            # window over
    assert q.window_spent(rows + [("2026-12-22 21:30:00", 100)], "2026-12-22 22:00:00", a) == 100


def test_weekly_budget_caps_the_push():
    spent = [("2026-12-23 %02d:00:00" % h, 1200) for h in (1, 7, 13, 19)] + [("2026-12-24 02:00:00", 1200), ("2026-12-24 08:00:00", 1600)]
    assert q.room_at(spent, "2026-12-24 14:00:00") == 1200                  # no weekly cap before the extra reset (owner, 24 Dec): the window still paces
    assert q.room_at(spent, "2026-12-25 14:00:00") == 2000                  # after the reset: a new share (26 Dec: a bigger window until the reset)
    assert q.room_at(spent, "2026-12-28 14:00:00") == 1800 and q.room_at(spent, "2027-01-04 14:00:00") == q.WINDOW_CENTS        # afterwards only the window applies


def test_wording_the_publish_rules_accept():
    import drip, settle_cards
    assert drip.material_of("316L stainless steel", "Case: 316L stainless steel") == "Stainless steel"
    assert drip.material_of("CUSN8 Solid Bronze", "Case Material: CUSN8 Solid Bronze") == "Bronze"
    for page, ev in (("316L stainless steel (Cerakote ceramic coating)", "stainless steel case"), ("18K Gold-Plated Case", "stainless steel is only the band"),
                     ("Stainless steel", "Caseback: stainless steel"), ("Titanium and carbon", "titanium")):
        assert drip.material_of(page, ev) is None, page
    assert drip.movement_of("automatic, hand-winding", "automatic, hand-winding, hacking") == "Automatic"
    assert drip.movement_of("manual winding", "à remontage manuel") == "Manual"
    assert drip.movement_of("mecha-quartz automatic", "quartz") is None
    assert drip.metres_of("200 meters (20 atmospheres)") == 200 and drip.metres_of("10 Bar=100 Meters") == 100
    assert drip.metres_of("3000 M / 9900 FT") == 3000 and drip.metres_of("100m or 200m") is None
    m = {"confirmed": True, "checked_by": "haiku+sonnet", "stored": None, "page": "200m", "evidence": "Water Resistance : 200m"}
    fixes, close = settle_cards.settle([("a1", {"name": "X", "mismatches": {"wr": m, "price": {"page": "1"}}})], set())
    assert fixes == [("a1", "wr", 200.0, None)] and close == ["a1"]
    assert settle_cards.settle([("a1", {"mismatches": {"wr": m}})], {("a1", "wr")})[0] == []


def test_third_reading_publishes_only_on_agreement():
    import quality_cards as c
    m = lambda stored, page, other=None, f="": dict({"stored": stored, "page": page, "evidence": f"Water resistance {page}", "confirmed": False, "checked_by": "haiku+sonnet"}, **({"other_reading": other} if other else {}))
    p = {"name": "X", "mismatches": {"wr": m(50, "100", "200")}}
    third = lambda v: {"wr": {"value": v, "evidence": f"Water resistance {v} m"}}
    fixes, new, close = c.judge("a", p, third("100"), set())
    assert fixes == [("a", "wr", 100.0, 50)] and close and new["third_read"]
    fixes, new, close = c.judge("a", p, third("200"), set())                 # agrees with the second reader
    assert fixes == [("a", "wr", 200.0, 50)] and close
    fixes, new, close = c.judge("a", p, third("50"), set())                  # agrees with what we store
    assert fixes == [] and new["mismatches"] == {} and close
    fixes, new, close = c.judge("a", p, third("300"), set())                 # a third answer: stays for the admin
    assert fixes == [] and not close and not new["mismatches"]["wr"]["confirmed"]
    assert c.judge("a", p, third("100"), {("a", "wr")})[0] == []             # never over an existing fix


def test_second_reads_fill_only_agreed_blanks():
    import quality_gaps as g, quality_issues as qi
    w = {"id": "a", "url": "https://x.example/1", "name": "Diver", "brand": "X", "wr": None, "size": 40, "thick": None}
    r = lambda v: {"wr": {"value": v, "evidence": f"Water resistance {v} m"}, "size": {"value": "44", "evidence": "44 mm"}}
    assert g.filled(w, r("200"), r("200"), set()) == [("a", "wr", 200.0)]         # size is not blank: left alone
    assert g.filled(w, r("200"), r("100"), set()) == []
    assert "wr" not in g.blanks(w, {("a", "wr")})
    picks = g.choose([w, dict(w, id="b")], {"a"}, set(), set(), {}, 10)
    assert [x[0]["id"] for x in picks] == ["a"]                                   # only pages already read
    assert g.choose([w], {"a"}, set(), set(), {"x.example": g.HOST_DAY}, 10) == []   # the site's daily visits are used
    ask = lambda *a, **k: [{"i": 0, "verdict": "false_alarm", "confidence": "high"}, {"i": 1, "verdict": "real", "confidence": "high"}]
    assert qi.agreed([(5, {}), (6, {})], ask=ask) == [5]


def test_audit_of_published_corrections():
    import quality_audit as au
    assert au.flags({"name": "SkyMan Black S683M-04", "wr": 100}) == set()                     # a model number is not a depth rating
    assert au.flags({"name": "Diver 200m 40mm", "wr": 100, "size": 44}) == {"wr", "size"}
    assert au.flags({"name": "Agumbe", "size": 44, "l2l": 31}) == {"l2l", "size"}
    assert au.verdict("wr", 200, {"wr": {"value": "200"}}, {}) == ("right", "200")
    assert au.verdict("wr", 200, {"wr": {"value": "100"}}, {"wr": {"value": "100 m"}}) == ("wrong", "100")
    assert au.verdict("wr", 200, {"wr": {"value": "100"}}, {"wr": {"value": "50"}})[0] == "unclear"
    assert au.verdict("wr", 200, {}, {})[0] == "not_found"
    ws = [{"id": "a", "url": "u", "name": "x"}, {"id": "b", "url": "u", "name": "y"}, {"id": "c", "url": "u", "name": "Diver 200m"}]
    fx = [("a", "wr", 100, None), ("b", "wr", 100, 50), ("c", "wr", 100, None)]
    assert [w["id"] for w, _ in au.queue(ws, fx, set())] == ["c", "b", "a"]                     # flagged, changed, filled
    assert au.queue(ws, fx, {("c", "wr"), ("b", "wr"), ("a", "wr")}) == []
    w = {"id": "a", "name": "x", "brand": "y"}
    ask = lambda model, *a, **k: {"0": {"wr": {"value": "100"}}} if model == "sonnet" else {"0": {"wr": {"value": "200"}}}
    assert au.audit_batch([(w, "t", {"wr": (200, None)})], ask=ask)[0][2] == "right"


def test_movement_spellings_are_one_movement():
    import quality_push as q
    assert q.same("mov_model", "SW200-1", "Sellita 200-1") and q.same("mov_model", "Sellita SW 200-1", "SW200-1")
    assert q.same("mov_model", "Miyota 2115", "Miyota Citizen 2115")
    assert not q.same("mov_model", "SW200-1", "SW300-1")


def test_opus_picks_only_unsettled_unread_cards():
    import quality_opus as o
    open_ = {"url": "https://a.example/1", "mismatches": {"wr": {"stored": "50", "page": "100", "confirmed": False}}}
    agreed = {"url": "https://a.example/2", "mismatches": {"wr": {"stored": "50", "page": "100", "confirmed": True}}}
    cards = [("a", open_, 1), ("b", agreed, 2), ("c", dict(open_, opus_read=True), 3), ("d", dict(open_, third_read=True), 4)]
    assert [w["id"] for w, _ in o.pick(cards, set(), 10, 100)] == ["a", "d"]


def test_new_case_materials_need_their_strict_wording():
    import drip
    ok = {("Sterling Silver", "Case: Sterling Silver"): "Silver", ("18K ethical rose gold", "Metal 18K ethical rose gold"): "Gold",
          ("Aluminium", "Case material: aluminium"): "Aluminium", ("Bamboo wood", "Case: bamboo wood"): "Wood",
          ("Bio-based resin", "Case: bio-based resin"): "Resin"}
    for (page, ev), want in ok.items(): assert drip.material_of(page, ev) == want, page
    for page, ev in (("Rose Gold", "Case: Rose Gold"), ("Silver", "Case colour: silver"), ("Stainless steel, rose gold tone", "steel rose gold tone case"),
                     ("Acrylic", "Acrylic crystal"), ("Wood", "Wood dial"), ("18K gold plated", "18K gold plated case"), ("Aluminium", "Aluminium bezel")):
        assert drip.material_of(page, ev) is None, page


def test_looser_movement_thickness_and_unit_rules():
    import drip
    f = lambda field, page, ev, stored=None, **k: drip.auto_value({"name": "X"}, field, dict({"confirmed": True, "page": page, "evidence": ev, "stored": stored}, **k))
    assert f("mov_model", "Miyota 9132", "Calibre name: Miyota cal. 9132") == "Miyota 9132"
    assert f("mov_model", "Miyota 9132", "Calibre 9132") is None and f("mov_model", "ARF22", "18th in-house movement") is None
    assert f("thick", "11.3", "11.3mm thickness (9.05mm excluding crystals)", 9.05) == 11.3
    assert f("thick", "12.3", "Height: 12.3mm excl. crystal (16mm incl crystal)") is None
    assert f("thick", "11", "Approximately 28x28x11mm (excluding lugs and crown)") == 11.0
    assert f("thick", "10.7", "10.7mm case thickness + 1.45mm dome crystal") is None
    assert f("thick", "12", "Watchcase Thickness: 1.2cm approx.") == 12.0
    assert f("wr", "201", "WATER RESISTANCE 660 ft") == 200.0 and f("wr", "201", "WATER RESISTANCE 660 ft", 200) is None
    assert f("wr", "15", "Water resistance 1.5 BAR", 50) == 15.0
    assert f("l2l", "48.00", "lug to lug 48 .00 mm") == 48.0


def test_big_change_needs_opus_to_agree():
    import quality_opus as o
    m = {"confirmed": True, "page": "46.00", "evidence": "Size 46.00 mm", "stored": 25.6}
    p = {"name": "Carlos", "url": "https://a.example/1", "mismatches": {"size": m}, "opus_read": True}
    assert [w["id"] for w, _ in o.pick([("a", p, 1)], set(), 10, 100)] == ["a"]
    fixes, out = o.check_jumps("a", p, {"size": {"value": "46"}}, set())
    assert fixes == [("a", "size", 46.0, 25.6)]
    fixes, out = o.check_jumps("a", p, {"size": {"value": "25.6"}}, set())
    assert not fixes and not o.pick([("a", out, 1)], set(), 10, 100)


def test_number_conflicts_publish_only_sane_agreed_values():
    import quality_conflicts as k
    card = lambda f, stored, page: {"url": "https://a.example/1", "mismatches": {f: {"stored": stored, "page": page, "confirmed": True}}}
    run = lambda f, stored, page, read, **w: k.decide("a", card(f, stored, page), {f: {"value": read}}, set(), dict({"name": "X"}, **w))
    assert run("size", 30, "38mm x 38mm", "38")[0] == [("a", "size", 38.0, 30)]
    assert run("size", 38, "36x42mm", "36")[0] == []                       # rectangular case: stays on the card
    assert run("thick", 13, "40", "40", size=40)[0] == []                  # a typo on the page
    fixes, out, close = run("wr", 2010, "2000", "2010")
    assert not fixes and close and not out["mismatches"]                   # ours confirmed
    assert k.pick([("a", card("wr", 50, "100"), 1), ("b", card("wr", None, "100"), 2)], set(), 10, 100)[0][0]["id"] == "a"
