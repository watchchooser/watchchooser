"""Slow, spread-out page checks (the "drip"): a few pages a day from each maker site, never the same site twice in a row,
the watches we are least sure about first, then everything else, until the whole published catalogue has been read once.

Per run (daily, from GitHub Actions): picks up to --n watches (priority: scan flags, audit issues that need the page, held
listings the AI was unsure about; then thin-spec watches; then random), at most --per-host from any one site, skips watches read in the
last 90 days and sites that are cooling off after a block. Pages are read politely (robots.txt, a few seconds between two pages of
one site). Haiku compares each page with what we store; about 1 in 20 flagged fields is re-checked by Sonnet as a quality sample.
Mismatches become cards in /admin/ai (same one-click Fix; price is never one-click). Nothing in the catalogue changes by itself.
Needs ANTHROPIC_API_KEY and CLOUDFLARE_D1_TOKEN. Tables: verify_results (history), drip_hosts (cool-off), ai_proposals (cards).
"""
import argparse, collections, datetime, json, os, random, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
import d1_rest, verify_sample as vs

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
PRICES = {HAIKU: (0.10, 0.50), SONNET: (2.00, 10.00)}
SKIP_DAYS, COOL_FIRST, COOL_REPEAT = 90, 7, 30
BLOCKED = (401, 403, 429, 503)
CHALLENGE = re.compile(r"just a moment|cf-chl|attention required|px-captcha|datadome|checking your browser|pardon our interruption|access denied", re.I)

CRIT = ("size", "thick", "lug", "mat", "mov", "wr")
def host(url): return urlparse(url).netloc.lower()
def missing(w): return sum(1 for k in CRIT if w.get(k) in (None, "", []))

def select(watches, n, per_host, priority, done, blocked, rng):
    """[(watch, tier)] — priority ids first (in the order given), then thin-spec, then random; max per_host per site."""
    ok = [w for w in watches if w.get("url") and w.get("name") and not w.get("stale") and w.get("id") not in done and host(w["url"]) not in blocked]
    by_id = {w["id"]: w for w in ok if w.get("id")}
    tiers = [("flagged", [by_id[i] for i in priority if i in by_id]),
             ("thin", sorted([w for w in ok if missing(w) >= 2], key=lambda w: rng.random())),
             ("random", sorted(ok, key=lambda w: rng.random()))]
    used, count, out = set(), collections.Counter(), []
    for name, ws in tiers:
        for w in ws:
            if len(out) >= n: return out
            h = host(w["url"])
            if w["url"] in used or count[h] >= per_host: continue
            used.add(w["url"]); count[h] += 1; out.append((w, name))
    return out

def priority_ids(d1_rows):
    """Watch ids the AI review wanted looked at, most useful first: high-confidence scan flags, audit issues that need the page, then the rest."""
    first, second = [], []
    for r in d1_rows:
        try: p = json.loads(r["payload"])
        except Exception: continue
        wid = r.get("watch_id")
        if not wid: continue
        if r["kind"] == "scan": (first if p.get("confidence") == "high" else second).append(wid)
        elif r["kind"] == "issue" and p.get("need_page"): first.append(wid)
        elif r["kind"] == "held" and p.get("verdict") == "unsure": second.append(wid)
    seen, out = set(), []
    for i in first + second:
        if i not in seen: seen.add(i); out.append(i)
    return out

def read_page(url, limit=14000):
    """(status, text). A block (403/429/503 or a challenge page) comes back as its status with no text."""
    r = requests.get(url, headers=vs.UA, timeout=25)
    if r.status_code in BLOCKED: return r.status_code, ""
    r.raise_for_status()
    if CHALLENGE.search(r.text[:6000]) and len(r.text) < 20000: return 403, ""
    soup = BeautifulSoup(r.text, "lxml")
    for t in soup(["script", "style", "nav", "header", "footer", "noscript", "svg", "form"]): t.decompose()
    return r.status_code, re.sub(r"\s+", " ", soup.get_text(" ")).strip()[:limit]

class Money:
    def __init__(self, cap): self.cap, self.spent, self.lock = cap, 0.0, threading.Lock()
    def add(self, model, usage):
        pi, po = PRICES[model]
        with self.lock: self.spent += ((usage or {}).get("input_tokens", 0) * pi + (usage or {}).get("output_tokens", 0) * po) / 1e6
    def over(self): return self.spent >= self.cap

def check_host(h, items, key, money, fetch=read_page, ask=vs.ask, robots=None, gap=4.0, qc_rate=0.05, rng=None):
    """One site's watches, one after the other. -> (rows, blocked_status or None)."""
    rng, rows = rng or random.Random(), []
    for w, tier in items:
        if money.over(): break
        row = {"w": w, "tier": tier, "checked": 0, "mismatches": {}, "qc": None, "cost": 0.0}
        try:
            if robots and not robots(w["url"]): row["note"] = "robots.txt"; rows.append(row); continue
            status, text = fetch(w["url"])
            if status in BLOCKED: rows.append(dict(row, note=f"blocked {status}")); return rows, status
            if len(text) < 300: row["note"] = "page text too short"; rows.append(row); time.sleep(gap); continue
            res, usage = ask(key, HAIKU, w, text); money.add(HAIKU, usage)
            wrong = {k: v for k, v in (res.get("fields") or {}).items() if isinstance(v, dict) and v.get("verdict") == "mismatch"}
            mm = {k: {"stored": w.get(k), "page": str(v.get("page_value"))[:60], "evidence": str(v.get("evidence"))[:120], "checked_by": "haiku", "confirmed": k != "price"} for k, v in wrong.items()}
            if mm and rng.random() < qc_rate:                          # quality sample: the strong model re-reads this page
                s, u2 = ask(key, SONNET, w, text); money.add(SONNET, u2)
                sw = {k for k, v in (s.get("fields") or {}).items() if isinstance(v, dict) and v.get("verdict") == "mismatch"}
                for k, m in mm.items(): m["confirmed"] = m["confirmed"] and k in sw; m["checked_by"] = "haiku+sonnet"
                row["qc"] = {"flagged": len(mm), "agreed": sum(1 for k in mm if k in sw)}
            row.update(checked=1, mismatches=mm)
        except Exception as e:
            u = getattr(e, "usage", None)
            if u: money.add(HAIKU, u)
            row["note"] = str(e)[:80]
        rows.append(row); time.sleep(gap)
    return rows, None

def proposals(rows, day):
    import ai_review
    props = [{"kind": "page", "id": r["w"].get("id"), "brand": r["w"].get("brand"), "name": r["w"].get("name"), "url": r["w"].get("url"),
              "found_by": "drip:" + r["tier"], "mismatches": r["mismatches"]} for r in rows if r["checked"] and r["mismatches"]]
    return ai_review.add_suggestions(props)

def deliver(props, rows, day, hosts_blocked):
    if not d1_rest.enabled(): return "CLOUDFLARE_D1_TOKEN not set: nothing saved"
    d1_rest.query("DELETE FROM verify_results WHERE day < date(?, '-120 day')", [day])
    d1_rest.insert_rows("verify_results", ("day", "pick", "watch_id", "brand", "name", "url", "model", "mismatches", "checked", "cost_usd"),
                        [(day, r["tier"], r["w"].get("id"), r["w"].get("brand"), r["w"].get("name"), r["w"].get("url"), HAIKU,
                          json.dumps(r["mismatches"], ensure_ascii=False), r["checked"], r["cost"]) for r in rows], per_call=9)
    have = {x["watch_id"] for x in d1_rest.query("SELECT watch_id FROM ai_proposals WHERE kind='page' AND status='new'")}
    new = [p for p in props if p["id"] not in have]
    if new:
        d1_rest.insert_rows("ai_proposals", ("run", "kind", "watch_id", "brand", "name", "payload", "has_fix"),
                            [("drip-" + day, "page", p["id"], p["brand"], p["name"], json.dumps(p, ensure_ascii=False)[:6000], 1 if p.get("suggest") else 0) for p in new], per_call=14)
    for h, st in hosts_blocked.items():
        row = d1_rest.query("SELECT strikes FROM drip_hosts WHERE host = ?", [h])
        strikes = (row[0]["strikes"] if row else 0) + 1
        until = (datetime.date.fromisoformat(day) + datetime.timedelta(days=COOL_FIRST if strikes == 1 else COOL_REPEAT)).isoformat()
        d1_rest.query("INSERT INTO drip_hosts (host, blocked_until, strikes, last_status) VALUES (?,?,?,?) ON CONFLICT(host) DO UPDATE SET blocked_until=excluded.blocked_until, strikes=excluded.strikes, last_status=excluded.last_status", [h, until, strikes, st])
    return f"saved {len(rows)} results, {len(new)} new cards, {len(hosts_blocked)} sites cooling off"

def summary(rows, money, day, blocked, stats):
    done = [r for r in rows if r["checked"]]; bad = [r for r in done if r["mismatches"]]
    qc = [r["qc"] for r in rows if r["qc"]]
    L = [f"## Drip check {day}", f"{len(done)} of {len(rows)} pages read, {len(bad)} with a mismatch, cost ${money.spent:.3f}; sites touched {stats['hosts']}, cooling off {len(blocked)}",
         f"queue: {stats['left']:,} published watches not yet read in {SKIP_DAYS} days"]
    if qc: L.append(f"Sonnet quality sample: {sum(q['agreed'] for q in qc)} of {sum(q['flagged'] for q in qc)} flagged fields confirmed")
    if blocked: L.append("blocked: " + ", ".join(f"{h} ({s})" for h, s in blocked.items()))
    return "\n".join(L) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1500); ap.add_argument("--per-host", type=int, default=3)
    ap.add_argument("--cap-usd", type=float, default=2.0); ap.add_argument("--gap", type=float, default=4.0); ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--day", default=datetime.date.today().isoformat())
    a = ap.parse_args(argv); key = os.environ.get("ANTHROPIC_API_KEY") or sys.exit("ANTHROPIC_API_KEY is not set")
    done, blocked, prio = set(), set(), []
    if d1_rest.enabled():
        done = {r["watch_id"] for r in d1_rest.query("SELECT DISTINCT watch_id FROM verify_results WHERE checked=1 AND day >= date(?, ?)", [a.day, f"-{SKIP_DAYS} day"])}
        done |= {r["watch_id"] for r in d1_rest.query("SELECT DISTINCT watch_id FROM ai_proposals WHERE kind='page'")}
        blocked = {r["host"] for r in d1_rest.query("SELECT host FROM drip_hosts WHERE blocked_until > ?", [a.day])}
        prio = priority_ids(d1_rest.query("SELECT watch_id, kind, payload FROM ai_proposals WHERE kind IN ('scan','issue','held')"))
    watches = vs.load(); rng = random.Random(int(a.day.replace("-", "")))
    picks = select(watches, a.n, a.per_host, prio, done, blocked, rng)
    left = sum(1 for w in watches if w.get("id") not in done and w.get("url"))
    by_host = collections.defaultdict(list)
    for w, t in picks: by_host[host(w["url"])].append((w, t))
    import generic_adapter as G
    money, rows, hosts_blocked = Money(a.cap_usd), [], {}
    def work(h):
        r, st = check_host(h, by_host[h], key, money, robots=G.robots_ok, gap=a.gap, rng=random.Random(h + a.day))
        return h, r, st
    with ThreadPoolExecutor(a.workers) as ex:
        for h, r, st in ex.map(work, list(by_host)):
            rows += r
            if st: hosts_blocked[h] = st
    props = proposals(rows, a.day)
    text = summary(rows, money, a.day, hosts_blocked, {"hosts": len(by_host), "left": left}); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write(text)
    print(deliver(props, rows, a.day, hosts_blocked))

if __name__ == "__main__":
    main()
