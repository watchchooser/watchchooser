"""A third reading for page cards the first two readings did not settle (they differed, or the second gave no value).

Sonnet reads the page again, blind, with more of its text. A value is published only when this reading agrees with one of
the earlier two AND drip.auto_value's guards pass. When it agrees with what we store, the difference is dropped.
Each card gets one third reading. Runs from the second budget phase on.
"""
import argparse, collections, datetime, json, os, sys, time
import d1_rest, drip, quality_push as q, settle_cards

SYSTEM = q.SYSTEM + (" Read carefully: size, thickness and material describe the watch case only, never the strap, bracelet, "
                     "crystal, caseback, dial or movement.")

def unsettled(p, wid, held):
    return [f for f, m in (p.get("mismatches") or {}).items() if f != "price" and not m.get("confirmed") and (wid, f) not in held]

def judge(wid, p, third, held):
    """One card against the third reading. -> ([(id, field, value, stored)], new payload, close the card?)."""
    mm, fixes = dict(p.get("mismatches") or {}), []
    for f in unsettled(p, wid, held):
        r = third.get(f)
        v = r.get("value") if isinstance(r, dict) else None
        if v in (None, ""): continue
        m = mm[f]
        if q.same(f, m.get("stored"), v): del mm[f]; continue
        earlier = next((x for x in (m.get("page"), m.get("other_reading")) if q.same(f, x, v)), None)
        if earlier is None: continue
        m = {k: x for k, x in m.items() if k != "other_reading"}
        if earlier != m.get("page"): m.update(page=str(v)[:60], evidence=str(r.get("evidence"))[:120])
        mm[f] = dict(m, confirmed=True, checked_by="haiku+sonnet", third=True)
        value = drip.auto_value({"name": p.get("name"), "brand": p.get("brand")}, f, mm[f])
        if value is not None: fixes.append((wid, f, value, m.get("stored")))
    done = {f for _, f, _, _ in fixes} | {f for i, f in held if i == wid}
    close = not [f for f in mm if f not in done and f != "price"]
    return fixes, dict(p, mismatches=mm, third_read=True), close

def main(argv=None, fetch=drip.read_page, ask=q.claude):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=600); ap.add_argument("--gap", type=float, default=20.0)
    ap.add_argument("--per-run", type=int, default=15)
    a = ap.parse_args(argv)
    now = datetime.datetime.now(datetime.timezone.utc)
    if now.strftime("%Y-%m-%d %H:%M:%S") < q.PHASES[1][0]: return print("third readings start with the second budget phase")
    if not d1_rest.enabled(): sys.exit("CLOUDFLARE_D1_TOKEN is not set")
    if q.room() < 100: return print("this window's share is used; waiting")
    held = {(x["watch_id"], x["field"]) for x in d1_rest.query("SELECT watch_id, field FROM overrides")}
    todo, per_host = [], collections.Counter()
    for wid, p, rid in settle_cards.open_cards():
        url = p.get("url")
        if len(todo) >= a.n or not url or p.get("third_read") or not unsettled(p, wid, held): continue
        h = drip.host(url)
        if per_host[h] >= a.per_run: continue
        per_host[h] += 1
        todo.append(({"id": wid, "url": url, "name": p.get("name"), "brand": p.get("brand"), "payload": p, "rid": rid}, "card"))
    if not todo: return print("no cards need a third reading")
    import generic_adapter as G
    fetched, hit = q.fetch_all(todo, fetch=fetch, robots=G.robots_ok, gap=a.gap, deadline=time.time() + 45 * 60)
    good = [(w, q.trim(text, 9000)) for w, _, text, note in fetched if not note]
    q.USAGE.clear()
    read = published = closed = 0
    for batch in q.batches(good, 5):
        try: third = ask("sonnet", q.prompt_for(batch), system=SYSTEM)
        except q.LimitReached as e: print("plan limit reached:", str(e)[:150]); break
        except Exception as e: print("batch failed:", str(e)[:150]); continue
        for i, (w, _) in enumerate(batch):
            if str(i) not in third: continue
            fixes, payload, close = judge(w["id"], w["payload"], third[str(i)] or {}, held)
            for wid, f, v, stored in fixes:
                d1_rest.query("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
                              "VALUES (?,?,'value',?,NULL,NULL,datetime('now'),?)", [wid, f, json.dumps(v), json.dumps(stored)])
            d1_rest.query("UPDATE ai_proposals SET payload=?, status=? WHERE rowid=?",
                          [json.dumps(payload, ensure_ascii=False)[:6000], "accepted" if close else "new", w["rid"]])
            read += 1; published += len(fixes); closed += close
    text = f"## Third readings\n{read} of {len(todo)} cards read, {published} fixes published, {closed} cards closed; sites blocking us: {hit or 'none'}"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    q.log_usage("cards", read)

if __name__ == "__main__":
    main()
