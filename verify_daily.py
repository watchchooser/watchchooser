"""Daily page check: 35 watches (random, thin-spec and residual-complication picks) from the PUBLISHED catalogue are compared with
the maker's own page by Haiku. Results go to D1 table verify_results (30 days, then deleted) and are shown in /admin/ai.
Reports only; changes nothing. Needs ANTHROPIC_API_KEY; CLOUDFLARE_D1_TOKEN is optional (without it the result is only in the run summary)."""
import argparse, datetime, json, os, sys, time
import d1_rest, verify_sample as vs

HAIKU, PRICE_IN, PRICE_OUT = "claude-haiku-5-5", 0.10, 0.50

def seed_for(day): return int(day.replace("-", ""))

def run(watches, n, day, key, ask=vs.ask, fetch=vs.page_text, sleep=1.5, skip_ids=()):
    pool = [w for w in watches if w.get("id") not in set(skip_ids)] or watches
    rows, cost = [], 0.0
    sample = vs.pick(pool, n, seed=seed_for(day))
    if len(sample) < n:                                    # few thin-spec or residual picks today: top up with more random watches
        import random
        used = {w["url"] for w, _ in sample}
        rest = [w for w in pool if w.get("url") and w.get("name") and not w.get("stale") and w["url"] not in used]
        sample += [(w, "random") for w in random.Random(seed_for(day)).sample(rest, min(n - len(sample), len(rest)))]
    for w, kind in sample:
        try:
            text = fetch(w["url"])
            if len(text) < 300: raise ValueError("page text too short")
            res, usage = ask(key, HAIKU, w, text)
        except Exception as e:
            u = getattr(e, "usage", None) or {}; cost += (u.get("input_tokens", 0) * PRICE_IN + u.get("output_tokens", 0) * PRICE_OUT) / 1e6
            rows.append({"day": day, "pick": kind, "w": w, "checked": 0, "mismatches": {}, "cost": 0.0}); continue
        c = (usage.get("input_tokens", 0) * PRICE_IN + usage.get("output_tokens", 0) * PRICE_OUT) / 1e6; cost += c
        mm = {k: {"stored": w.get(k), "page": str(v.get("page_value"))[:60], "evidence": str(v.get("evidence"))[:120]}
              for k, v in (res.get("fields") or {}).items() if isinstance(v, dict) and v.get("verdict") == "mismatch"}
        rows.append({"day": day, "pick": kind, "w": w, "checked": 1, "mismatches": mm, "cost": c}); time.sleep(sleep)
    return rows, cost

def save(rows, day):
    d1_rest.query("DELETE FROM verify_results WHERE day < date(?, '-30 day')", [day])
    d1_rest.insert_rows("verify_results", ("day", "pick", "watch_id", "brand", "name", "url", "model", "mismatches", "checked", "cost_usd"),
                        [(r["day"], r["pick"], r["w"].get("id"), r["w"].get("brand"), r["w"].get("name"), r["w"].get("url"), HAIKU,
                          json.dumps(r["mismatches"], ensure_ascii=False), r["checked"], r["cost"]) for r in rows], per_call=9)

def summary(rows, cost, day):
    done = [r for r in rows if r["checked"]]; bad = [r for r in done if r["mismatches"]]
    L = [f"## Daily check {day}", f"{len(done)} of {len(rows)} pages read, {len(bad)} with a mismatch, cost ${cost:.4f}", ""]
    L += [f"- [{r['pick']}] {r['w'].get('brand')} | {r['w'].get('name')} | " + ", ".join(f"{k}: stored {m['stored']!r} vs page {m['page']!r}" for k, m in r["mismatches"].items()) for r in bad]
    return "\n".join(L) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=35); ap.add_argument("--day", default=datetime.date.today().isoformat())
    a = ap.parse_args(argv); key = os.environ.get("ANTHROPIC_API_KEY") or sys.exit("ANTHROPIC_API_KEY is not set")
    skip = []
    if d1_rest.enabled():
        try: skip = [r["watch_id"] for r in d1_rest.query("SELECT DISTINCT watch_id FROM verify_results WHERE day >= date(?, '-30 day')", [a.day])]
        except Exception as e: print("could not read earlier checks:", str(e)[:100])
    rows, cost = run(vs.load(), a.n, a.day, key, skip_ids=skip)
    text = summary(rows, cost, a.day); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text)
    if d1_rest.enabled(): save(rows, a.day); print("saved to D1")
    else: print("CLOUDFLARE_D1_TOKEN not set: not saved")

if __name__ == "__main__":
    main()
