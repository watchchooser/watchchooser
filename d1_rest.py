"""Tiny Cloudflare D1 client for the workflows (REST API). Needs CLOUDFLARE_D1_TOKEN (D1 edit only) in the environment.
Account and database ids are not secret (they are already in deploy.yml)."""
import os, requests

ACCOUNT = os.environ.get("CF_ACCOUNT_ID", "523d5d017f1fe10a6e9a9b043dd37e4d")
DATABASE = os.environ.get("CF_D1_DATABASE", "f4c1c850-184a-48c8-a1eb-7c2f5b8101bf")

def enabled(): return bool(os.environ.get("CLOUDFLARE_D1_TOKEN"))

def query(sql, params=()):
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/d1/database/{DATABASE}/query", timeout=60,
                      headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_D1_TOKEN"]}, json={"sql": sql, "params": list(params)})
    r.raise_for_status(); d = r.json()
    if not d.get("success"): raise RuntimeError(str(d.get("errors"))[:200])
    return d["result"][0].get("results", [])

def held(ids):
    """{(watch_id, field)} already fixed, for these watches only (reading the whole table each time used up the free reads)."""
    ids, out = sorted({i for i in ids if i}), set()
    for i in range(0, len(ids), 90):
        part = ids[i:i + 90]
        marks = ",".join("?" * len(part))
        out |= {(x["watch_id"], x["field"]) for x in query(f"SELECT watch_id, field FROM overrides WHERE watch_id IN ({marks})", part)}
        # a value testing removed as wrong stays out, or a later step publishes it again
        out |= {(x["watch_id"], x["field"]) for x in query(f"SELECT watch_id, field FROM audit_results WHERE verdict='wrong' AND watch_id IN ({marks})", part)}
    return out

def insert_rows(table, cols, rows, per_call=10):
    """Multi-row INSERT in chunks that stay under D1's 100 bound parameters per statement."""
    per_call = max(1, min(per_call, 100 // len(cols)))
    for i in range(0, len(rows), per_call):
        part = rows[i:i + per_call]
        query(f"INSERT INTO {table} ({','.join(cols)}) VALUES " + ",".join("(" + ",".join("?" * len(cols)) + ")" for _ in part),
              [v for row in part for v in row])
