"""One Opus reading for page cards that are still unsettled after three readings (owner, 27 Dec: run it on the plan).

Same publish rule as quality_cards: Opus reads the page blind, and a value is published only when it agrees with an
earlier reading and the guards pass. Agreeing with what we store drops the difference. Each card is read once.
"""
import argparse, collections, json, os, sys, time
import d1_rest, drip, quality_cards as c, quality_push as q, settle_cards

def jumps(p, wid, held):
    """Fields two readers agree on that are held only because the number changes a lot."""
    w = {"name": p.get("name"), "brand": p.get("brand")}
    return [f for f, m in (p.get("mismatches") or {}).items() if (wid, f) not in held and drip.jump_held(w, f, m)]

def check_jumps(wid, p, read, held):
    """Opus agreeing with the two readers releases a big change; otherwise it stays on the card and is not asked again."""
    mm, fixes = dict(p.get("mismatches") or {}), []
    for f in jumps(p, wid, held):
        r = read.get(f)
        v = r.get("value") if isinstance(r, dict) else None
        ok = v not in (None, "") and q.same(f, mm[f].get("page"), v)
        mm[f] = dict(mm[f], opus_ok=True) if ok else dict(mm[f], jump_checked=True)
        value = drip.auto_value({"name": p.get("name"), "brand": p.get("brand")}, f, mm[f]) if ok else None
        if value is not None: fixes.append((wid, f, value, mm[f].get("stored")))
    return fixes, dict(p, mismatches=mm)

def pick(cards, held, n, per_run):
    todo, per_host = [], collections.Counter()
    for wid, p, rid in cards:
        url = p.get("url")
        if len(todo) >= n or not url: continue
        if not (not p.get("opus_read") and c.unsettled(p, wid, held)) and not jumps(p, wid, held): continue
        h = drip.host(url)
        if per_host[h] >= per_run: continue
        per_host[h] += 1
        todo.append(({"id": wid, "url": url, "name": p.get("name"), "brand": p.get("brand"), "payload": p, "rid": rid}, "card"))
    return todo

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
    if not todo: return print("every unsettled card has had its Opus reading")
    import generic_adapter as G
    fetched, hit = q.fetch_all(todo, fetch=fetch, robots=G.robots_ok, gap=a.gap, deadline=time.time() + 30 * 60)
    good = [(w, q.trim(text, 9000)) for w, _, text, note in fetched if not note]
    for w, _, _, note in fetched:       # an unreadable page is marked too, or it would be fetched again every run
        if note:
            p = dict(w["payload"], opus_read="page unreadable")
            p["mismatches"] = {f: dict(m, jump_checked=True) if f in jumps(w["payload"], w["id"], held) else m for f, m in (p.get("mismatches") or {}).items()}
            d1_rest.query("UPDATE ai_proposals SET payload=? WHERE rowid=?", [json.dumps(p, ensure_ascii=False)[:6000], w["rid"]])
    q.USAGE.clear()
    read = published = closed = 0
    for batch in q.batches(good, 5):
        if q.USAGE["list_price_usd_cents"] >= left: break
        try: answers = ask("opus", q.prompt_for(batch), system=c.SYSTEM)
        except q.LimitReached as e: print("plan limit reached:", str(e)[:150]); break
        except Exception as e: print("batch failed:", str(e)[:150]); continue
        for i, (w, _) in enumerate(batch):
            if str(i) not in answers: continue
            answer = answers[str(i)] or {}
            big, payload = check_jumps(w["id"], w["payload"], answer, held)
            fixes, payload, close = c.judge(w["id"], payload, answer, held)       # judge handles the unsettled fields
            fixes = big + fixes
            done = {f for _, f, _, _ in fixes} | {f for i_, f in held if i_ == w["id"]}
            close = not [f for f in payload["mismatches"] if f not in done and f != "price"]
            for wid, f, v, stored in fixes:
                d1_rest.query("INSERT OR IGNORE INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) "
                              "VALUES (?,?,'value',?,NULL,NULL,datetime('now'),?)", [wid, f, json.dumps(v), json.dumps(stored)])
            d1_rest.query("UPDATE ai_proposals SET payload=?, status=? WHERE rowid=?",
                          [json.dumps(dict(payload, opus_read=True), ensure_ascii=False)[:6000], "accepted" if close else "new", w["rid"]])
            read += 1; published += len(fixes); closed += close
    text = f"## Opus readings\n{read} of {len(todo)} cards read, {published} fixes published, {closed} cards closed; sites blocking us: {hit or 'none'}"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text + "\n")
    q.log_usage("opus_cards", read)

if __name__ == "__main__":
    main()
