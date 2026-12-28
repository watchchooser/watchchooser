"""One Opus reading for page cards that are still unsettled after three readings (owner, 27 Dec: run it on the plan).

Same publish rule as quality_cards: Opus reads the page blind, and a value is published only when it agrees with an
earlier reading and the guards pass. Agreeing with what we store drops the difference. Each card is read once.
"""
import argparse, collections, json, os, sys, time
import d1_rest, drip, quality_cards as c, quality_push as q, settle_cards

def pick(cards, held, n, per_run):
    todo, per_host = [], collections.Counter()
    for wid, p, rid in cards:
        url = p.get("url")
        if len(todo) >= n or not url or p.get("opus_read") or not c.unsettled(p, wid, held): continue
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
        if note: d1_rest.query("UPDATE ai_proposals SET payload=? WHERE rowid=?", [json.dumps(dict(w["payload"], opus_read="page unreadable"), ensure_ascii=False)[:6000], w["rid"]])
    q.USAGE.clear()
    read = published = closed = 0
    for batch in q.batches(good, 5):
        if q.USAGE["list_price_usd_cents"] >= left: break
        try: answers = ask("opus", q.prompt_for(batch), system=c.SYSTEM)
        except q.LimitReached as e: print("plan limit reached:", str(e)[:150]); break
        except Exception as e: print("batch failed:", str(e)[:150]); continue
        for i, (w, _) in enumerate(batch):
            if str(i) not in answers: continue
            fixes, payload, close = c.judge(w["id"], w["payload"], answers[str(i)] or {}, held)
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
