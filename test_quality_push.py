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
    assert q.room_at(spent, "2026-12-24 14:00:00") == 0                     # the 7,600-cent share is used: stop even in a fresh window
    assert q.room_at(spent, "2026-12-25 14:00:00") == 1400                  # after the reset: a new share
    assert q.room_at(spent, "2026-12-28 14:00:00") == q.WINDOW_CENTS        # afterwards only the window applies
