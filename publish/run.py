"""Adds the approved corrections, never over an existing one; hides non-watches; closes solved cards. Safe to run twice."""
import json, os, time, urllib.request
U = "https://api.cloudflare.com/client/v4/accounts/523d5d017f1fe10a6e9a9b043dd37e4d/d1/database/f4c1c850-184a-48c8-a1eb-7c2f5b8101bf/query"
tot = {"changes": 0, "rows_read": 0, "rows_written": 0}
def q(sql, *params):
    req = urllib.request.Request(U, json.dumps({"sql": sql, "params": list(params)}).encode(), {"Authorization": "Bearer " + os.environ["T"], "Content-Type": "application/json", "User-Agent": "watchchooser-publish"})
    for go in range(4):
        try: d = json.load(urllib.request.urlopen(req, timeout=60)); break
        except Exception as e:
            print("retry", type(e).__name__, getattr(e, "code", "")); time.sleep(3 * (go + 1))
            if go == 3: raise
    r = d["result"][0]
    for k in tot: tot[k] += r["meta"].get(k) or 0
    return r["meta"].get("changes") or 0, r["results"]
P = json.load(open("publish/plan.json"))
def parts(a, n): return [a[i:i + n] for i in range(0, len(a), n)]
at = q("SELECT datetime('now') t")[1][0]["t"]; print("started", at)
n = sum(q("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
          "SELECT value->>0, value->>1, value->>2, value->>3, NULL, NULL, datetime('now'), value->>4 FROM json_each(?)", json.dumps(p))[0] for p in parts(P["o"], 500))
print("corrections added", n, "of", len(P["o"]))
n = q("INSERT OR IGNORE INTO listing_reviews (watch_id, decision, record, brand, name, reason, decided_at) "
      "SELECT value->>0, 'removed', NULL, value->>1, value->>2, 'Not a watch (page check 29 Dec)', datetime('now') FROM json_each(?)", json.dumps(P["n"]))[0]
print("non-watches hidden", n, "of", len(P["n"]))
for k, st in (("acc", "accepted"), ("skip", "skipped")):
    n = sum(q("UPDATE ai_proposals SET status=?, decided_at=datetime('now') WHERE id IN (SELECT value FROM json_each(?)) AND status='new'", st, json.dumps(p))[0] for p in parts(P[k], 500))
    print("cards", st, n, "of", len(P[k]))
print("sample", q("SELECT watch_id, field, state, value, base_value FROM overrides WHERE updated_at >= ? LIMIT 3", at)[1])
print("open now", q("SELECT kind, count(*) n FROM ai_proposals WHERE status='new' GROUP BY kind")[1]); print(tot)
