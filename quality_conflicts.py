"""Settle page cards where a number we SHOW differs from the maker's page (owner, 28 Dec: these first).

Opus reads the page blind and decides, including cards the automatic rules held: its reading equal to ours closes the
difference; equal to an earlier reading of the page publishes it, unless the value contradicts the watch's own name or
other measurements. Anything else stays on the card. Each card is read once; testing checks what is published.
"""
import argparse, collections, json, os, re, sys, time
import d1_rest, drip, quality_audit, quality_cards as c, quality_push as q, settle_cards, verify_sample as vs

# the widest figures a wristwatch (or its strap) can have; outside them the page has a typo
RANGE = {"size": (15, 70), "thick": (3, 30), "l2l": (15, 80), "lug": (4, 32), "wr": (1, 12000)}

def conflicts(p, wid, held):
    """Number fields where we show something and the card says the page shows something else."""
    return [f for f, m in (p.get("mismatches") or {}).items() if f in RANGE and (wid, f) not in held and m.get("stored") not in (None, "")]

def one(x):
    """"38mm x 38mm" is 38; anything with two different numbers stays as written."""
    got = set(re.findall(r"\d+(?:[.,]\d+)?", str(x)))
    return got.pop() if len(got) == 1 else x

def decide(wid, p, read, held, watch):
    """-> ([(id, field, value, stored)], new payload, close the card?)."""
    mm, fixes = dict(p.get("mismatches") or {}), []
    for f in conflicts(p, wid, held):
        r = read.get(f)
        v = r.get("value") if isinstance(r, dict) else None
        if v in (None, ""): continue
        m = mm[f]
        if q.same(f, m.get("stored"), v): del mm[f]; continue
        if not any(q.same(f, one(x), v) for x in (m.get("page"), m.get("other_reading"))): continue
        value, (low, high) = q.num(v), RANGE[f]
        if value is None or not low <= value <= high: continue
        if f in quality_audit.flags(dict(watch, **{f: value})): continue
        fixes.append((wid, f, value, m.get("stored")))
    done = {f for _, f, _, _ in fixes} | {f for i, f in held if i == wid}
    close = not [f for f in mm if f not in done and f != "price"]
    return fixes, dict(p, mismatches=mm, final_read=True), close

def pick(cards, held, n, per_run):
    todo, per_host = [], collections.Counter()
    for wid, p, rid in cards:
        url = p.get("url")
        if len(todo) >= n or not url or p.get("final_read") or not conflicts(p, wid, held): continue
        h = drip.host(url)
        if per_host[h] >= per_run: continue
        per_host[h] += 1
        todo.append(({"id": wid, "url": url, "name": p.get("name"), "brand": p.get("brand"), "payload": p, "rid": rid}, "card"))
    return todo

def save(w, payload, close):
    d1_rest.query("UPDATE ai_proposals SET payload=?, status=? WHERE rowid=?",
                  [json.dumps(payload, ensure_ascii=False)[:6000], "accepted" if close else "new", w["rid"]])

def main(argv=None, fetch=drip.read_page, ask=q.claude):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=400); ap.add_argument("--gap", type=float, default=15.0)
    ap.add_argument("--per-run", type=int, default=100)
    a = ap.parse_args(argv)
    if not d1_rest.enabled(): sys.exit("CLOUDFLARE_D1_TOKEN is not set")
    left = q.room()
    if left < 100: return print("this window's share is used; waiting")
    cards = settle_cards.open_cards()
    held = d1_rest.held([x[0] for x in cards])
    todo = pick(cards, held, a.n, a.per_run)
    if not todo: return print("every number conflict has had its final reading")
    import generic_adapter as G
    live = {w.get("id"): w for w in vs.load()}
    fetched, hit = q.fetch_all(todo, fetch=fetch, robots=G.robots_ok, gap=a.gap, deadline=time.time() + 30 * 60)
    good = [(w, q.trim(text, 9000)) for w, _, text, note in fetched if not note]
    for w, _, _, note in fetched:       # an unreadable page is marked too, or it would be fetched again every run
        if note: save(w, dict(w["payload"], final_read="page unreadable"), False)
    q.USAGE.clear()
    read = published = closed = 0
    for batch in q.batches(good, 5):
        if q.USAGE["list_price_usd_cents"] >= left: break
        try: answers = ask("opus", q.prompt_for(batch), system=c.SYSTEM)
        except q.LimitReached as e: print("plan limit reached:", str(e)[:150]); break
        except Exception as e: print("batch failed:", str(e)[:150]); continue
        for i, (w, _) in enumerate(batch):
            if str(i) not in answers: continue
            watch = live.get(w["id"]) or {"name": w["name"], "brand": w["brand"]}
            fixes, payload, close = decide(w["id"], w["payload"], answers[str(i)] or {}, held, watch)
            for wid, f, v, stored in fixes:
                d1_rest.query("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
                              "VALUES (?,?,'value',?,NULL,NULL,datetime('now'),?)", [wid, f, json.dumps(v), json.dumps(stored)])
            save(w, payload, close)
            read += 1; published += len(fixes); closed += close
    text = f"## Number conflicts\n{read} of {len(todo)} cards read, {published} fixes published, {closed} cards closed; sites blocking us: {hit or 'none'}"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    q.log_usage("conflicts", read)

if __name__ == "__main__":
    main()
