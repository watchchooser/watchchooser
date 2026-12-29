"""Test the corrections this push published: every one of them, as far as the plan's budget goes.

1. Rule checks on all of them (no model): a value that contradicts the watch's own name or its other measurements.
2. Sonnet reads the maker's page again, blind. Where it gives a different value, Opus reads the page, blind too.
   right     Sonnet (or Opus) gives the published value
   wrong     Sonnet and Opus agree on another value -> the correction is deleted (the old value is kept in audit_results)
   unclear   the two readings disagree with each other and with the correction
   not_found neither page reading states the field
Rule-flagged watches go first, then corrections that changed a value, then filled blanks. Admin and owner fixes are never touched.
"""
import argparse, collections, datetime, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import d1_rest, drip, verify_sample as vs, quality_push as q, quality_cards

CENTS_PER_PAGE, DAY_WATCHES, ALERT = 1.0, 9000, 0.05

def flags(w):
    """Contradictions visible without reading anything. w: the watch with its corrections applied -> [field]."""
    name = str(w.get("name") or "").lower()
    n = lambda f: q.num(w.get(f))
    out = set()
    mm = [float(x.replace(",", ".")) for x in re.findall(r"(?<![a-z0-9.])(\d{2}(?:[.,]\d)?)\s?mm", name)]
    mm = [x for x in mm if 24 <= x <= 55]
    if n("size") and len(mm) == 1 and abs(mm[0] - n("size")) > 1 and not re.search(r"strap|band|lug", name): out.add("size")
    wr = [float(x) for x in re.findall(r"(?<![a-z0-9-])(\d{2,4})\s?m(?![a-z0-9])", name) if int(x) >= 30]
    if n("wr") and len(wr) == 1 and wr[0] != n("wr"): out.add("wr")
    mov = str(w.get("mov") or "")
    if mov == "Quartz" and re.search(r"automati[ck]|automatique", name): out.add("mov")
    if mov in ("Automatic", "Manual") and re.search(r"quartz|quarz", name) and not re.search(r"mecha|smoky|rose quartz", name): out.add("mov")
    s = n("size")
    if s:
        if n("thick") and n("thick") >= s * 0.6: out |= {"thick", "size"}
        if n("lug") and n("lug") >= s * 0.75: out |= {"lug", "size"}
        if n("l2l") and (n("l2l") < s - 3 or n("l2l") > s * 1.6): out |= {"l2l", "size"}
    return out

def queue(watches, fixes, audited):
    """-> [(watch with url, {field: (value, base)})], flagged first, then changed values, then filled blanks."""
    by_id = collections.defaultdict(dict)
    for wid, f, v, base in fixes:
        if (wid, f) not in audited: by_id[wid][f] = (v, base)
    out = []
    for w in watches:
        mine = by_id.get(w.get("id"))
        if not mine or not w.get("url"): continue
        flagged = flags(dict(w, **{f: v for f, (v, _) in mine.items()})) & set(mine)
        rank = 0 if flagged else 1 if any(b not in (None, "") for _, b in mine.values()) else 2
        out.append((rank, w.get("id"), w, mine))
    return [(w, m) for _, _, w, m in sorted(out, key=lambda x: (x[0], x[1]))]

def verdict(field, value, first, second):
    """(verdict, what was found)."""
    got = [r.get(field) for r in (first, second or {})]
    got = [g.get("value") if isinstance(g, dict) else None for g in got]
    a, b = got
    if q.same(field, value, a) or q.same(field, value, b): return "right", a if q.same(field, value, a) else b
    if a in (None, "") and b in (None, ""): return "not_found", None
    if q.same(field, a, b): return "wrong", a
    return "unclear", a if a not in (None, "") else b

def audit_batch(batch, ask=q.claude):
    """batch: [(watch, text, fixes)] -> [(watch_id, field, verdict, published, found, base)]."""
    pairs = [(w, t) for w, t, _ in batch]
    first = ask("sonnet", q.prompt_for(pairs), system=quality_cards.SYSTEM)
    need = [i for i, (_, _, fx) in enumerate(batch) if str(i) in first and any(not q.same(f, v, ((first[str(i)] or {}).get(f) or {}).get("value")) for f, (v, _) in fx.items())]
    second = ask("opus", q.prompt_for([pairs[i] for i in need]), system=quality_cards.SYSTEM) if need else {}
    out = []
    for i, (w, _, fx) in enumerate(batch):
        if str(i) not in first: continue
        o = second.get(str(need.index(i))) if i in need else {}
        for f, (v, base) in fx.items():
            res, found = verdict(f, v, first[str(i)] or {}, o or {})
            out.append((w["id"], f, res, v, found, base))
    return out

def save(results):
    for wid, f, res, v, found, _ in results:
        if res == "wrong":      # only our own automatic correction, and only if it still has the value audited
            d1_rest.query("DELETE FROM overrides WHERE watch_id=? AND field=? AND value=? AND source_url IS NULL AND submission_id IS NULL", [wid, f, json.dumps(v)])
    for part in q.batches(results, 16):
        d1_rest.query("INSERT OR REPLACE INTO audit_results (watch_id, field, verdict, value, found) VALUES " + ",".join("(?,?,?,?,?)" for _ in part),
                      [x for wid, f, res, v, found, _ in part for x in (wid, f, res, json.dumps(v), None if found is None else str(found)[:60])])

def report():
    rows = d1_rest.query("SELECT field, verdict, COUNT(*) n FROM audit_results GROUP BY field, verdict")
    by = collections.defaultdict(collections.Counter)
    for r in rows: by[r["field"]][r["verdict"]] = r["n"]
    lines = ["| field | tested | right | wrong (removed) | unclear | not found |", "|---|---|---|---|---|---|"]
    for f, c in sorted(by.items()):
        lines.append(f"| {f} | {sum(c.values())} | {c['right']} | {c['wrong']} | {c['unclear']} | {c['not_found']} |")
        judged = c["right"] + c["wrong"]
        if judged >= 100 and c["wrong"] / judged > ALERT: lines.append(f"ALERT: {f} is wrong {c['wrong'] / judged:.1%} of the time")
    return "\n".join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1200); ap.add_argument("--gap", type=float, default=15.0)
    a = ap.parse_args(argv)
    if not d1_rest.enabled(): sys.exit("CLOUDFLARE_D1_TOKEN is not set")
    left = q.room()
    if left < 100: return print(f"this window's share is used ({left:.0f} cents left); waiting")
    d1_rest.query("CREATE TABLE IF NOT EXISTS audit_results (watch_id TEXT NOT NULL, field TEXT NOT NULL, verdict TEXT NOT NULL, value TEXT, found TEXT, "
                  "at TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (watch_id, field)) WITHOUT ROWID")
    d1_rest.query("CREATE INDEX IF NOT EXISTS audit_at ON audit_results (at, watch_id)")    # without it, counting today read the whole table
    today = d1_rest.query("SELECT COUNT(DISTINCT watch_id) n FROM audit_results WHERE at>=date('now')")[0]["n"]
    a.n = min(a.n, int(left / CENTS_PER_PAGE), DAY_WATCHES - today)
    if a.n < 50: return print("today's testing allowance is used; waiting")
    fixes = [(r["watch_id"], r["field"], json.loads(r["value"]), None if r["base_value"] is None else json.loads(r["base_value"]))
             for r in d1_rest.query("SELECT watch_id, field, value, base_value FROM overrides WHERE source_url IS NULL AND submission_id IS NULL AND state='value'")]
    audited = {(r["watch_id"], r["field"]) for r in d1_rest.query("SELECT watch_id, field FROM audit_results")}
    blocked = {r["host"] for r in d1_rest.query("SELECT host FROM drip_hosts WHERE blocked_until > date('now')")}
    picks, per = [], collections.Counter()
    for w, fx in queue(vs.load(), fixes, audited):
        h = drip.host(w["url"])
        if len(picks) >= a.n: break
        if h not in blocked and per[h] < 150: per[h] += 1; picks.append((w, fx))
    if not picks: return print("every published correction has been tested\n" + report())
    import generic_adapter as G
    fetched, hit = q.fetch_all(picks, robots=G.robots_ok, gap=a.gap, deadline=time.time() + 45 * 60)
    q.USAGE.clear()
    gone = [(w["id"], f, "not_found", v, "page unreadable", b) for w, fx, _, note in fetched if note for f, (v, b) in fx.items()]
    save(gone)
    good = [(w, q.trim(text, 9000), fx) for w, fx, text, note in fetched if not note]
    stop, tally, done = [], collections.Counter(), 0
    def one(batch):
        if stop or q.USAGE["list_price_usd_cents"] >= left: return []
        try: return audit_batch(batch)
        except q.LimitReached as e: stop.append(str(e)[:150])
        except Exception as e: print("batch failed:", str(e)[:150])
        return []
    with ThreadPoolExecutor(3) as ex:
        for res in ex.map(one, q.batches(good, 5)):
            save(res); tally.update(r[2] for r in res); done += len({r[0] for r in res})
    text = f"## Testing corrections\n{done} watches tested this run: {dict(tally)}; {len(gone)} fields on unreadable pages" + (f"; stopped: {stop[0]}" if stop else "") + "\n\n" + report()
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    q.log_usage("audit", done)
    if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"more={'yes' if done >= 100 and not stop else 'no'}\n")

if __name__ == "__main__":
    main()
