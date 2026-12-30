"""Publishes checked values and closes their cards. Safe to run twice; a visitor's approved correction is never touched. Prints counts only."""
import json, os, sys, time, urllib.request
U = "https://api.cloudflare.com/client/v4/accounts/523d5d017f1fe10a6e9a9b043dd37e4d/d1/database/f4c1c850-184a-48c8-a1eb-7c2f5b8101bf/query"
tot = {"changes": 0, "rows_read": 0, "rows_written": 0}
def q(sql, *params):
    body = json.dumps({"sql": sql, "params": list(params)}).encode()
    for go in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(U, body, {"Authorization": "Bearer " + os.environ["T"], "Content-Type": "application/json", "User-Agent": "watchchooser-publish"}), timeout=60)); break
        except Exception as e:
            print("retry", type(e).__name__, getattr(e, "code", "")); time.sleep(3 * (go + 1))
            if go == 3: raise
    r = d["result"][0]
    for k in tot: tot[k] += r["meta"].get(k) or 0
    return r["meta"].get("changes") or 0
P = json.load(open(sys.argv[1])); parts = lambda a, n: [a[i:i + n] for i in range(0, len(a), n)]
UP = "ON CONFLICT(watch_id, field) DO UPDATE SET state = excluded.state, value = excluded.value, base_value = COALESCE(overrides.base_value, excluded.base_value), updated_at = excluded.updated_at WHERE overrides.submission_id IS NULL"
fix = [[i, f, json.dumps(v, ensure_ascii=False), json.dumps(c, ensure_ascii=False)] for i, f, v, c, *_ in P["fix"]]
print("values", sum(q("INSERT INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) SELECT value->>0, value->>1, 'value', value->>2, NULL, NULL, datetime('now'), value->>3 FROM json_each(?) WHERE true " + UP, json.dumps(p)) for p in parts(fix, 200)), "of", len(fix))
print("blanked", sum(q("INSERT INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) SELECT value->>0, value->>1, 'unknown', NULL, NULL, NULL, datetime('now'), value->>2 FROM json_each(?) WHERE true " + UP, json.dumps([[i, f, json.dumps(c)] for i, f, c in p])) for p in parts(P["blank"], 200)), "of", len(P["blank"]))
print("hidden", sum(q("INSERT OR IGNORE INTO listing_reviews (watch_id, decision, record, brand, name, reason, decided_at) SELECT value->>0, 'removed', NULL, value->>1, value->>2, value->>3, datetime('now') FROM json_each(?)", json.dumps(p)) for p in parts(P.get("hide", []), 200)), "of", len(P.get("hide", [])))
print("cards closed", sum(q("UPDATE ai_proposals SET status = 'accepted', decided_at = datetime('now') WHERE status = 'new' AND id IN (SELECT value FROM json_each(?))", json.dumps(p)) for p in parts(P["close"], 500)), "of", len(P["close"])); print(tot)
