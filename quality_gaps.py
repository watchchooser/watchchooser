"""Second pass over pages already read: fill specs that are still blank.

The first pass showed Haiku only the spec-like 3,500 characters of a page. Here Sonnet reads more of it, blind; where it finds a
value for a blank field, Haiku reads the same text blind. Published only when both agree and drip.auto_value's guards pass.
Only blanks are filled, and no review cards are made. gap_seen records each watch so it is read once.
"""
import argparse, collections, datetime, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
import d1_rest, drip, verify_sample as vs, quality_push as q, quality_cards

BLANKS = ("size", "thick", "lug", "l2l", "mat", "mov", "mov_model", "wr")
CENTS_PER_PAGE = 2.0      # estimate; the run also stops on what it has really used
DAY_GAPS, HOST_DAY = 12000, 2000    # database writes a day; page visits a site a day (owner, 24 Dec: as many as needed)

def blanks(w, held):
    na = w.get("na") or []
    return [f for f in BLANKS if w.get(f) in (None, "") and f not in na and (w.get("id"), f) not in held]

def choose(watches, read, seen, held, used, n, per_host=150, blocked=()):
    """Watches already read that still have blanks, the emptiest first."""
    out, count = [], collections.Counter()
    for w in sorted((w for w in watches if w.get("id") in read and w.get("id") not in seen and w.get("url") and w.get("name") and not w.get("stale")),
                    key=lambda w: -len(blanks(w, held))):
        h = drip.host(w["url"])
        if len(out) >= n: break
        if not blanks(w, held) or h in blocked or count[h] >= per_host or used.get(h, 0) + count[h] >= HOST_DAY: continue
        count[h] += 1; out.append((w, "gap"))
    return out

def filled(w, first, second, held):
    """-> [(id, field, value)] that both readings give and the guards accept."""
    out = []
    for f in blanks(w, held):
        a, b = first.get(f), second.get(f)
        if not isinstance(a, dict) or not isinstance(b, dict) or not q.same(f, a.get("value"), b.get("value")): continue
        m = {"stored": None, "page": str(a.get("value"))[:60], "evidence": str(a.get("evidence"))[:120], "confirmed": True, "checked_by": "haiku+sonnet"}
        v = drip.auto_value(w, f, m)
        if v is not None: out.append((w["id"], f, v))
    return out

def read_batch(batch, held, ask=q.claude):
    """batch: [(w, text)] -> [(id, field, value)]."""
    first = ask("sonnet", q.prompt_for(batch), system=quality_cards.SYSTEM)
    need = [i for i, (w, _) in enumerate(batch) if any(f in (first.get(str(i)) or {}) for f in blanks(w, held))]
    second = ask("haiku", q.prompt_for([batch[i] for i in need]), system=quality_cards.SYSTEM) if need else {}
    return [x for j, i in enumerate(need) for x in filled(batch[i][0], first.get(str(i)) or {}, second.get(str(j)) or {}, held)]

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1200); ap.add_argument("--gap", type=float, default=15.0)
    a = ap.parse_args(argv)
    if not d1_rest.enabled(): sys.exit("CLOUDFLARE_D1_TOKEN is not set")
    left = q.room()
    if left < 100: return print(f"this window's share is used ({left:.0f} cents left); waiting")
    today = d1_rest.query("SELECT host, COUNT(*) n FROM gap_seen WHERE day = date('now') GROUP BY host")
    used = {r["host"]: r["n"] for r in today}
    a.n = min(a.n, int(left / CENTS_PER_PAGE), DAY_GAPS - sum(used.values()))
    if a.n < 50: return print("today's allowance for second reads is used; waiting")
    read = {r["watch_id"] for r in d1_rest.query("SELECT DISTINCT watch_id FROM verify_results WHERE checked=1")}
    seen = {r["watch_id"] for r in d1_rest.query("SELECT watch_id FROM gap_seen")}
    seen |= {r["watch_id"] for r in d1_rest.query("SELECT watch_id FROM ai_proposals WHERE kind='page' AND status='new'")}   # quality_cards has these
    held = {(x["watch_id"], x["field"]) for x in d1_rest.query("SELECT watch_id, field FROM overrides")}
    blocked = {r["host"] for r in d1_rest.query("SELECT host FROM drip_hosts WHERE blocked_until > date('now')")}
    picks = choose(vs.load(), read, seen, held, used, a.n, blocked=blocked)
    if not picks: return print("no read watches with blanks left")
    import generic_adapter as G
    fetched, hit = q.fetch_all(picks, robots=G.robots_ok, gap=a.gap, deadline=time.time() + 40 * 60)
    q.USAGE.clear()
    stop, done, published = [], [w for w, _, _, note in fetched if note], 0
    def one(batch):
        if stop or q.USAGE["list_price_usd_cents"] >= left: return [], []
        try: return [w for w, _ in batch], read_batch(batch, held)
        except q.LimitReached as e: stop.append(str(e)[:150])
        except Exception as e: print("batch failed:", str(e)[:150])
        return [], []
    good = [(w, q.trim(text, 9000)) for w, _, text, note in fetched if not note]
    with ThreadPoolExecutor(3) as ex:
        for watches, fixes in ex.map(one, q.batches(good, 5)):
            done += watches
            for wid, f, v in fixes:
                d1_rest.query("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
                              "VALUES (?,?,'value',?,NULL,NULL,datetime('now'),NULL)", [wid, f, json.dumps(v)])
            published += len(fixes)
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    for part in q.batches(done, 30):
        d1_rest.query("INSERT OR IGNORE INTO gap_seen (watch_id, day, host) VALUES " + ",".join("(?,?,?)" for _ in part),
                      [x for w in part for x in (w["id"], day, drip.host(w["url"]))])
    text = f"## Second reads\n{len(done)} of {len(picks)} watches, {published} blanks filled; sites blocking us: {hit or 'none'}" + (f"; stopped: {stop[0]}" if stop else "")
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    q.log_usage("gaps", len(done))
    if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"more={'yes' if len(done) >= 100 and not stop else 'no'}\n")

if __name__ == "__main__":
    main()
