"""Open page cards in /admin/ai whose values the publish rules now accept: publish them, without reading anything again.

Same rules as a new reading (drip.auto_value: both readers agree, guards pass), never over an existing fix, price never.
A card with nothing left but price is closed. Costs no model usage; safe to run any time.
"""
import json
import d1_rest, drip

LIMIT = 4000     # fixes a run: D1's free plan counts every row written

def settle(cards, held):
    """cards: [(watch_id, payload dict)], held: {(watch_id, field)} already fixed. -> ([(id, field, value, stored)], [ids to close])."""
    fixes, close = [], []
    for wid, p, *_ in cards:
        mm = p.get("mismatches") or {}
        w = {"name": p.get("name"), "brand": p.get("brand")}
        new = []
        for f, m in mm.items():
            if (wid, f) in held: continue
            v = drip.auto_value(w, f, m)
            if v is not None: new.append((wid, f, v, m.get("stored")))
        fixes += new
        done = {f for _, f, _, _ in new} | {f for i, f in held if i == wid}
        if not [f for f in mm if f not in done and f != "price"]: close.append(wid)
    return fixes, close

def open_cards():
    """[(watch_id, payload, rowid)] of the page cards waiting in /admin/ai. rowid makes each later update one-row cheap."""
    out = []
    for r in d1_rest.query("SELECT rowid AS rid, watch_id, payload FROM ai_proposals WHERE kind='page' AND status='new'"):
        try: out.append((r["watch_id"], json.loads(r["payload"]), r["rid"]))
        except ValueError: pass                       # a payload cut off when saved: leave it for the admin
    return out

def main():
    cards = open_cards()
    held = {(x["watch_id"], x["field"]) for x in d1_rest.query("SELECT watch_id, field FROM overrides")}
    fixes, close = settle(cards, held)
    if len(fixes) > LIMIT:
        fixes = fixes[:LIMIT]; kept = {x[0] for x in fixes}; close = [i for i in close if i in kept]
    for wid, f, v, stored in fixes:
        d1_rest.query("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
                      "VALUES (?,?,'value',?,NULL,NULL,datetime('now'),?)", [wid, f, json.dumps(v), json.dumps(stored)])
    rid = {wid: r for wid, _, r in cards}
    for i in range(0, len(close), 80):
        part = [rid[w] for w in close[i:i + 80]]
        d1_rest.query(f"UPDATE ai_proposals SET status='accepted' WHERE rowid IN ({','.join('?' * len(part))})", part)
    print(f"cards: {len(cards)} open, {len(fixes)} fixes published, {len(close)} cards closed")

if __name__ == "__main__":
    main()
