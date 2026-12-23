"""Held listings judged twice on the owner's Claude plan; where both readings agree the decision is applied (listing_reviews).

The first reading is the earlier /admin/ai card (or Haiku now if there is none); the second is Sonnet, which does not see it.
Agreement with neither side unsure or low confidence -> "published" or "removed". Anything else stays for the admin.
Every automatic decision has a reason starting "[auto]" and can be undone (delete the row). Run after build_site.py.
"""
import argparse, json, pathlib, sys
import d1_rest, ai_review, quality_push as q

SYSTEM = ai_review.HELD_SYS.replace("Reply with JSON only: [", 'Reply with JSON only: {"items": [').rstrip() + "}"

def rows_for(held):
    return [{"i": i, "brand": h["watch"].get("brand"), "name": h["watch"].get("name"), "held_because": h.get("reason"),
             "currency": h["watch"].get("currency"), "url": (h["watch"].get("url") or "")[:120], "known": ai_review.compact(h["watch"])}
            for i, h in enumerate(held)]

def judge(model, held, ask=q.claude):
    res = ask(model, "Items:\n" + json.dumps(rows_for(held), ensure_ascii=False), system=SYSTEM, key="items")
    return {held[r["i"]]["watch"]["id"]: r for r in res or [] if isinstance(r, dict) and isinstance(r.get("i"), int) and 0 <= r["i"] < len(held)}

def agree(a, b):
    """-> 'published' / 'removed' when both readings say so firmly, else None."""
    if not a or not b or a.get("verdict") != b.get("verdict") or "low" in (a.get("confidence"), b.get("confidence")): return None
    return {"publish": "published", "remove": "removed"}.get(a["verdict"])

def apply(pairs):
    """pairs: [(held item, decision)]. An existing decision (the admin's) is never overwritten."""
    for h, d in pairs:
        w = h["watch"]
        d1_rest.query("INSERT OR IGNORE INTO listing_reviews (watch_id, decision, record, brand, name, reason, decided_at) VALUES (?,?,?,?,?,?,datetime('now'))",
                      [w["id"], d, json.dumps(w) if d == "published" else None, w.get("brand"), w.get("name"), "[auto] " + (h.get("reason") or "")])
    ids = [h["watch"]["id"] for h, _ in pairs]
    if ids:      # one statement per batch: one per listing scanned the whole table each time and used up D1's daily reads (22 Dec)
        d1_rest.query(f"UPDATE ai_proposals SET status='accepted' WHERE watch_id IN ({','.join('?' * len(ids))}) AND kind='held'", ids)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000); ap.add_argument("--size", type=int, default=40)
    ap.add_argument("--dist", default="dist"); a = ap.parse_args(argv)
    d1_rest.query("CREATE INDEX IF NOT EXISTS ai_proposals_watch ON ai_proposals (watch_id)")
    held = json.loads((pathlib.Path(a.dist) / "admin" / "review.json").read_text())
    decided = {r["watch_id"] for r in d1_rest.query("SELECT watch_id FROM listing_reviews")}
    seen = {r["watch_id"] for r in d1_rest.query("SELECT DISTINCT watch_id FROM push_listing_seen")} if d1_rest.query(
        "SELECT name FROM sqlite_master WHERE name='push_listing_seen'") else set()
    d1_rest.query("CREATE TABLE IF NOT EXISTS push_listing_seen (watch_id TEXT PRIMARY KEY, outcome TEXT)")
    first = {r["watch_id"]: json.loads(r["payload"]) for r in d1_rest.query("SELECT watch_id, payload FROM ai_proposals WHERE kind='held'")}
    todo = [h for h in held if h["watch"].get("id") and h["watch"]["id"] not in decided | seen][:a.n]
    n = done = 0; stop = ""
    if q.room() < 30: todo = []
    for batch in q.batches(todo, a.size):
        try:
            missing = [h for h in batch if h["watch"]["id"] not in first]
            one = {**first, **(judge("haiku", missing) if missing else {})}
            two = judge("sonnet", batch)
        except q.LimitReached as e: stop = str(e); break
        except Exception as e: print("batch failed:", str(e)[:150]); continue
        got = [(h, agree(one.get(h["watch"]["id"]), two.get(h["watch"]["id"]))) for h in batch if h["watch"]["id"] in two]
        got = [(h, None if d == "published" and (h.get("reason") or "").startswith("Price ") else d) for h, d in got]   # a bad price would go live with it
        apply([(h, d) for h, d in got if d])
        for h, d in got: d1_rest.query("INSERT OR IGNORE INTO push_listing_seen (watch_id, outcome) VALUES (?,?)", [h["watch"]["id"], d or "admin"])
        n += len(got); done += sum(1 for _, d in got if d)
    print(f"{len(held)} held; judged {n}, decided {done}; {stop or 'finished'}")
    q.log_usage("listings", n)

if __name__ == "__main__":
    main()
