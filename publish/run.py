"""Saves the picture choices of 29 Dec and hides the listings that are not watches. Safe to run twice."""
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
ids = json.dumps([x[0] for x in P["p"]])
print("replaced earlier admin pictures", q("SELECT watch_id, variant, url FROM image_links WHERE watch_id IN (SELECT value FROM json_each(?))", ids)[1])
n = sum(q("INSERT INTO image_links (watch_id, variant, url, source_url, brand, name, variant_name, saved_at) SELECT value->>0, '', value->>1, value->>2, value->>3, value->>4, NULL, datetime('now') FROM json_each(?) WHERE true "
          "ON CONFLICT(watch_id, variant) DO UPDATE SET url = excluded.url, source_url = excluded.source_url, saved_at = excluded.saved_at", json.dumps(p))[0] for p in parts(P["p"], 200))
print("pictures saved", n, "of", len(P["p"]))
n = q("INSERT INTO listing_reviews (watch_id, decision, record, brand, name, reason, decided_at) SELECT value->>0, 'removed', NULL, value->>1, value->>2, 'Not a watch (Eric, 29 Dec)', datetime('now') FROM json_each(?) WHERE true "
      "ON CONFLICT(watch_id) DO UPDATE SET decision = 'removed', record = NULL, reason = excluded.reason, decided_at = excluded.decided_at", json.dumps(P["h"]))[0]
print("hidden", n, "of", len(P["h"])); print(tot)
