"""Slow, spread-out page checks (the "drip"): a few pages a day from each maker site, never the same site twice in a row,
the watches we are least sure about first, then everything else, until the whole published catalogue has been read once.

Per run (daily, from GitHub Actions): picks up to --n watches (priority: scan flags, audit issues that need the page, held
listings the AI was unsure about; then thin-spec watches; then random), at most --per-host from any one site, skips watches read in the
last 90 days and sites that are cooling off after a block. Pages are read politely (robots.txt, a few seconds between two pages of
one site). Haiku compares each page with what we store; Sonnet is asked only when the flagged field is case diameter or price.
A fix the models agree on (and the guards below pass) is applied to the live site straight away as an override (undo: /admin Corrections -> Live);
anything else becomes a card in /admin/ai. Price is never applied automatically: pages quote other currencies and VAT.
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

STRONG_FIELDS = ("size", "price")
def check_host(h, items, key, money, fetch=read_page, ask=vs.ask, robots=None, gap=4.0, rng=None, **_):
    """One site's watches, one after the other. -> (rows, blocked_status or None)."""
    rng, rows = rng or random.Random(), []
    for w, tier in items:
        if money.over(): break
        row = {"w": w, "tier": tier, "checked": 0, "mismatches": {}, "cost": 0.0}
        try:
            if robots and not robots(w["url"]): row["note"] = "robots.txt"; rows.append(row); continue
            status, text = fetch(w["url"])
            if status in BLOCKED: rows.append(dict(row, note=f"blocked {status}")); return rows, status
            if len(text) < 300: row["note"] = "page text too short"; rows.append(row); time.sleep(gap); continue
            res, usage = ask(key, HAIKU, w, text); money.add(HAIKU, usage)
            wrong = {k: v for k, v in (res.get("fields") or {}).items() if isinstance(v, dict) and v.get("verdict") == "mismatch"}
            mm = {k: {"stored": w.get(k), "page": str(v.get("page_value"))[:60], "evidence": str(v.get("evidence"))[:120], "checked_by": "haiku", "confirmed": True} for k, v in wrong.items()}
            strong = [k for k in mm if k in STRONG_FIELDS]
            if strong:                                                  # case diameter and price are the costly mistakes: the strong model must agree
                s2, u2 = ask(key, SONNET, w, text); money.add(SONNET, u2)
                sw = {k for k, v in (s2.get("fields") or {}).items() if isinstance(v, dict) and v.get("verdict") == "mismatch"}
                for k in strong: mm[k]["confirmed"] = k in sw; mm[k]["checked_by"] = "haiku+sonnet"
            row.update(checked=1, mismatches=mm)
        except Exception as e:
            u = getattr(e, "usage", None)
            if u: money.add(HAIKU, u)
            row["note"] = str(e)[:80]
        rows.append(row); time.sleep(gap)
    return rows, None

NUM_RANGE = {"size": (20, 65), "thick": (3, 25), "lug": (8, 32), "l2l": (30, 70), "wr": (10, 1000)}
AUTO_TEXT = ("mov_model",)
MATERIALS = ("Stainless steel", "Titanium", "Ceramic", "Bronze", "Carbon", "Brass", "Gold", "Silver", "Aluminium", "Wood", "Resin")   # the site's own material values
MOVEMENTS = ("Automatic", "Manual", "Quartz", "Solar", "Kinetic", "Spring Drive")
def _nums(t): return re.findall(r"\d+(?:[.,]\d+)?", str(t or ""))

_NOT_TOTAL = re.compile(r"excl|without|w/o|no includ|not includ|\+ ?(?:sapphire |glass )?crystal", re.I)

def buckle_only(ev):
    """True when a quote's only width is the buckle's or clasp's ('signature buckle, 24mm'), not the lugs' or the strap's."""
    ev = str(ev or "").lower()
    return bool(re.search(r"(?:buckle|clasp|boucle)[^\d]{0,40}\d{2}(?:[.,]\d+)? ?mm", ev)) and not re.search(
        r"lug|entrecorne|anstoss|between|tapering|width|(?:band|strap|bracelet) ?:? ?\d{2}(?:[.,]\d+)? ?mm", ev)

def part_thickness(ev, value=None):
    """True when a quoted thickness leaves out the crystal, or gives two figures with and without it: the site shows the total.
    With the value being published: the largest of two or more thickness figures is the total, and leaving out only lugs or crown is fine."""
    ev = str(ev or "")
    figs = {float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d+)?)\s?mm", ev)}
    figs = {x for x in figs if x <= 25}
    if re.search(r"\+\s*\d+(?:[.,]\d+)?\s?mm[^.;]{0,20}(?:crystal|glass)", ev, re.I): return True   # "10.7mm case + 1.45mm crystal"
    if value is not None and len(figs) > 1 and value == max(figs): return False
    glass = bool(re.search(r"crystal|glass|glas|verre", ev, re.I))
    if value is not None and not glass and re.search(r"(?:excl\w*|without|w/o|not includ\w*)\s+(?:the\s+)?(?:lugs?|crown)\b", ev, re.I): return False
    return bool(_NOT_TOTAL.search(ev)) or (glass and len(figs) > 1)

_MAT = {"Stainless steel": r"stainless|316\s?l|904\s?l|\bsteel\b|\bacier\b|edelstahl|acciaio|\bacero\b|ステンレス",
        "Titanium": r"titanium|\btitane\b|\btitan\b|titanio|チタン", "Ceramic": r"ceramic|c[ée]ramique|keramik|cerakote",
        "Bronze": r"bronze|bronzo|cusn", "Carbon": r"carbon|carbone", "Brass": r"\bbrass\b|messing|laiton"}
# The five materials added 28 Dec (owner). The loose word says a material is being talked about; only the strict form names the case.
_STRICT = {"Gold": r"(?<![\w.])(?:9|10|14|18|22|24)\s?(?:k|kt|ct|carats?|karat)\b[^.;,]{0,25}\b(?:gold|or|oro)\b|\bsolid\s+(?:(?:yellow|rose|white|red|pink)\s+)?gold\b|\bgold\s+(?:9|10|14|18|22)\s?(?:k|kt|ct)\b|\b(?:750|585)\s+(?:yellow|rose|white|red)\s+gold\b|\bor (?:rose|jaune|gris|blanc) (?:18|14) ?(?:k|carats)\b",
           "Silver": r"sterling|\b925\b|solid silver|silver\s?9\d\d|argent massif|\bargent 9\d\d",
           "Aluminium": r"alumin", "Wood": r"\bwood(?:en)?\b|bamboo|sandalwood|\bbois\b|\bholz\b",
           "Resin": r"\bresin\b|\br[ée]sine\b|\bplastic\b|polymer|polycarbonate|\btr-?90\b|tide ocean material"}
_LOOSE = {"Gold": r"gold|\bor (?:rose|jaune)\b", "Silver": r"silver|\bargent\b"}
_MAT.update(_STRICT)
_OTHER_MAT = r"platinum|tungsten|damas|sapphire|alloy|zinc"
_NOT_NEW = r"dial|crystal|glass|hands?\b|ind(?:ex|ices)|rotor|insert|tone|colou?r|pvd|finish|coat|\bip\b"   # words that make a new material something other than the case
_NOT_CASE = r"case ?back|caseback|bezel|strap|bracelet|\bband\b|buckle|clasp|crown|lunette|fond"
_MOV = {"Automatic": r"automati[ck]|automatique|self[- ]?wind|自動巻", "Manual": r"manual|hand[- ]?w(?:ou)?nd|handaufzug|remontage manuel|手巻",
        "Quartz": r"quartz|quarz|クオーツ|クォーツ", "Solar": r"solar|solaire|eco-?drive", "Kinetic": r"kinetic", "Spring Drive": r"spring ?drive"}

def material_of(page, ev):
    """The one site material a case description names, or None when it names two, another material, or some other part."""
    t, p = f"{page} {ev}".lower(), str(page).lower()
    found = [k for k, rx in _MAT.items() if re.search(rx, p)]
    if len(found) != 1 or re.search(_NOT_CASE + "|plat(?:ed|ing)", t) or re.search(_OTHER_MAT, p): return None
    v = found[0]
    if any(k != v and re.search(rx, p) for k, rx in _LOOSE.items()): return None          # "steel, rose gold tone"
    if v in _STRICT and re.search(_NOT_NEW, t): return None
    return v if re.search(_MAT[v], str(ev).lower()) else None

def model_in_quote(page, ev):
    """A movement's name whose every word is in the quote, in any order ("Miyota 9132" in "Miyota cal. 9132")."""
    words = lambda t: re.findall(r"[a-z0-9]+", str(t).lower())
    want = [x for x in words(page) if x not in ("cal", "calibre", "caliber", "movement")]
    have = set(words(ev))
    return any(re.search(r"\d", x) for x in want) and all(x in have for x in want)

def feet_to_metres(page, ev):
    """A depth the reader converted from feet: the round figure in metres, or None."""
    v = metres_of(page)
    if v is None: return None
    for x in re.findall(r"(\d[\d,]*)\s?(?:ft|feet)\b", str(ev).lower()):
        m = float(x.replace(",", "")) * 0.3048
        if abs(m - v) <= max(2, v * 0.02): return float(round(m / 10) * 10)
    return None

def movement_of(page, ev):
    found = {k for k, p in _MOV.items() if re.search(p, str(page).lower())}
    if "Automatic" in found: found.discard("Manual")          # "automatic, hand-winding"
    if len(found) != 1: return None
    v = found.pop()
    return v if re.search(_MOV[v], str(ev).lower()) else None

def metres_of(page):
    """Water resistance in metres from text such as '200 meters (20ATM)'; None unless every figure says the same."""
    t = str(page).lower().replace(",", "")
    got = {float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s?(?:m\b|meters?|metres?)", t)}
    got |= {float(x) * 10 for x in re.findall(r"(\d+(?:\.\d+)?)\s?(?:bar|atm)", t)}
    if not got and re.fullmatch(r"\s*\d+(?:\.\d+)?\s*", t): got = {float(t)}
    return got.pop() if len(got) == 1 else None

def jump_held(w, field, m):
    """True when only the size-of-change rule holds back an agreed value: Opus can then be asked."""
    return (field in NUM_RANGE and field != "wr" and not m.get("opus_ok") and not m.get("jump_checked")
            and auto_value(w, field, m) is None and auto_value(w, field, dict(m, opus_ok=True)) is not None)

def auto_value(w, field, m):
    """The value to publish by itself, or None: both models agreed (or Haiku alone for fields Sonnet is not asked about), the page value is
    a single sane value, the quoted evidence contains it, and a size never contradicts the size printed in the watch's own title."""
    if not m.get("confirmed") or field == "price": return None
    page, ev = str(m.get("page") or "").strip(), str(m.get("evidence") or "")
    if field == "thick":
        ns = _nums(page)
        if part_thickness(ev, float(ns[0].replace(",", ".")) if len(ns) == 1 else None): return None
    if field == "lug" and buckle_only(ev): return None
    if field == "wr":
        v = metres_of(page)
        if v is None or not NUM_RANGE["wr"][0] <= v <= NUM_RANGE["wr"][1]: return None
        said = {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", ev) if x.replace(",", "")}
        if v in said or round(v / 10, 2) in said: return v
        ft = feet_to_metres(page, ev)
        try: same_as_ours = ft is not None and float(m.get("stored")) == ft
        except (TypeError, ValueError): same_as_ours = False
        return None if same_as_ours else ft
    if field in NUM_RANGE:
        ns = _nums(page)
        if len(ns) != 1: return None
        v = float(ns[0].replace(",", ".")); lo, hi = NUM_RANGE[field]
        said = re.sub(r"(\d) \.(\d)", r"\1.\2", ev.replace(",", "."))                    # "48 .00 mm"
        in_cm = field == "thick" and re.search(rf"(?<![\d.]){v / 10:g}\s?cm\b", said)
        if not lo <= v <= hi or not (ns[0].replace(",", ".") in said or in_cm): return None
        if field == "size":
            named = {float(x.replace(",", ".")) for x in re.findall(r"(\d{2}(?:[.,]\d)?)\s?mm", w.get("name") or "", re.I)}
            if named and v not in named: return None          # title size wins
        try: st = float(m.get("stored"))
        except (TypeError, ValueError): st = None
        if field != "wr" and st and not 0.67 <= v / st <= 1.5 and not m.get("opus_ok"): return None   # a jump this big needs an Opus reading that agrees
        return v
    if field in ("mat", "mov"):                               # only the site's own words; material needs both readers
        v = material_of(page, ev) if field == "mat" else movement_of(page, ev)
        if field == "mat" and m.get("checked_by") != "haiku+sonnet": return None
        return v if v and v.lower() != str(m.get("stored") or "").lower() else None
    if field in AUTO_TEXT:
        if not page or len(page) > 40 or not (page.lower() in ev.lower() or field == "mov_model" and model_in_quote(page, ev)): return None
        return None if page.lower() == str(m.get("stored") or "").lower() else page
    return None

def proposals(rows, day):
    import ai_review
    props = [{"kind": "page", "id": r["w"].get("id"), "brand": r["w"].get("brand"), "name": r["w"].get("name"), "url": r["w"].get("url"),
              "found_by": "drip:" + r["tier"], "mismatches": r["mismatches"]} for r in rows if r["checked"] and r["mismatches"]]
    props = ai_review.add_suggestions(props)
    by_id = {r["w"].get("id"): r["w"] for r in rows}
    for p in props:                                       # the same guard decides automatic publishing
        w = by_id.get(p["id"]) or {}; autos = {}
        for k, m in p["mismatches"].items():
            v = auto_value(w, k, m)
            if v is not None: autos[k] = v
        if autos: p["auto"] = autos
    return props

def deliver(props, rows, day, hosts_blocked):
    if not d1_rest.enabled(): return "CLOUDFLARE_D1_TOKEN not set: nothing saved"
    d1_rest.query("DELETE FROM verify_results WHERE day < date(?, '-120 day')", [day])
    d1_rest.insert_rows("verify_results", ("day", "pick", "watch_id", "brand", "name", "url", "model", "mismatches", "checked", "cost_usd"),
                        [(day, r["tier"], r["w"].get("id"), r["w"].get("brand"), r["w"].get("name"), r["w"].get("url"), HAIKU,
                          json.dumps(r["mismatches"], ensure_ascii=False), r["checked"], r["cost"]) for r in rows], per_call=9)
    have = {x["watch_id"] for x in d1_rest.query("SELECT watch_id FROM ai_proposals WHERE kind='page' AND status='new'")}
    new = [p for p in props if p["id"] not in have]
    held = d1_rest.held([p["id"] for p in new])   # a person's earlier fix is never overwritten
    applied = []
    for p in new:
        for k, v in (p.get("auto") or {}).items():
            if (p["id"], k) in held: continue
            m = p["mismatches"][k]
            d1_rest.query("INSERT INTO overrides (watch_id, field, state, value, source_url, submission_id, updated_at, base_value) VALUES (?,?,?,?,NULL,NULL,datetime('now'),?) "
                          "ON CONFLICT (watch_id, field) DO UPDATE SET state=excluded.state, value=excluded.value, source_url=NULL, submission_id=NULL, updated_at=excluded.updated_at, base_value=excluded.base_value",
                          [p["id"], k, "value", json.dumps(v), json.dumps(m.get("stored"))])
            applied.append((p["id"], k))
        p["auto"] = {k: v for k, v in (p.get("auto") or {}).items() if (p["id"], k) not in held}
    if new:
        d1_rest.insert_rows("ai_proposals", ("run", "kind", "watch_id", "brand", "name", "payload", "has_fix", "status"),
                            [("drip-" + day, "page", p["id"], p["brand"], p["name"], json.dumps(p, ensure_ascii=False)[:6000], 1 if p.get("suggest") else 0,
                              "accepted" if p.get("auto") and not [k for k in p["mismatches"] if k not in p["auto"] and k != "price"] else "new") for p in new], per_call=16)
    for h, st in hosts_blocked.items():
        row = d1_rest.query("SELECT strikes FROM drip_hosts WHERE host = ?", [h])
        strikes = (row[0]["strikes"] if row else 0) + 1
        until = (datetime.date.fromisoformat(day) + datetime.timedelta(days=COOL_FIRST if strikes == 1 else COOL_REPEAT)).isoformat()
        d1_rest.query("INSERT INTO drip_hosts (host, blocked_until, strikes, last_status) VALUES (?,?,?,?) ON CONFLICT(host) DO UPDATE SET blocked_until=excluded.blocked_until, strikes=excluded.strikes, last_status=excluded.last_status", [h, until, strikes, st])
    return f"saved {len(rows)} results, {len(new)} new cards, {len(applied)} fixes published automatically, {len(hosts_blocked)} sites cooling off"

def summary(rows, money, day, blocked, stats):
    done = [r for r in rows if r["checked"]]; bad = [r for r in done if r["mismatches"]]
    L = [f"## Drip check {day}", f"{len(done)} of {len(rows)} pages read, {len(bad)} with a mismatch, cost ${money.spent:.3f}; sites touched {stats['hosts']}, cooling off {len(blocked)}",
         f"queue: {stats['left']:,} published watches not yet read in {SKIP_DAYS} days"]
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
