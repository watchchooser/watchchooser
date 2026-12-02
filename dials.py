"""Fill gaps in the catalogue from the Dials catalogue API (https://docs.dials.co/data/catalogue).

Terms we follow: free and keyless, 600 requests / 60 s per IP (we stay near 5 per second and obey Retry-After),
every value we use is credited with a link to its Dials model page (shown on the watch page), images are never
hotlinked or copied, and the site does not present the catalogue as its own.

Matching is strict: same brand and the watch's reference number (name, URL or variant SKU) equals the Dials
model's reference after removing punctuation and case; zero or several candidates -> skipped. Only attributes
that are still *unknown* are filled; maker-published values and N/A are never replaced.

The response shape of the list endpoint is not fully documented, so the parser accepts several wrappers and
field spellings. Run with --probe first (prints the raw structure of one result) to check it.

Output: enrichment_dials.json  {watch_url: {field: value, "_src": dials_model_page_url}}  (applied by build_site.py)

Usage:  python3 dials.py [--max-requests 3000] [--brands "Seiko,Tudor"] [--probe "Rolex 126610LN"]
"""
import argparse, json, pathlib, re, time
from urllib.parse import quote

API = "https://api.dials.co/v1"
SITE = "https://dials.co"
DELAY = 0.2                        # 5 requests / second  (limit is 10 / second)
UA = "watchchooser.com enrichment (contact via site)"
norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s or "").lower())
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")

def first(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, "", []): return d[k]

def as_list(v):
    return v if isinstance(v, list) else ([] if v in (None, "") else [v])

def names(v):
    """Strings from a value that may be a string, a {name: ...} object, or a list of either."""
    out = []
    for x in as_list(v):
        if isinstance(x, dict): x = first(x, "name", "label", "value", "title")
        if x not in (None, ""): out.append(str(x))
    return out

def num(v):
    if isinstance(v, dict): v = first(v, "mm", "value", "amount", "metres", "meters", "m", "hours", "vph", "bph")
    if isinstance(v, (int, float)): return float(v)
    m = re.search(r"\d+(?:[.,]\d+)?", str(v or ""))
    return float(m.group().replace(",", ".")) if m else None

def results(payload):
    """The list of models in a list-endpoint response, whichever wrapper it uses."""
    if isinstance(payload, list): return payload
    if isinstance(payload, dict):
        for k in ("items", "data", "results", "models"):
            v = payload.get(k)
            if isinstance(v, list): return v
            if isinstance(v, dict):
                r = results(v)
                if r: return r
    return []

def model_refs(m):
    refs = set()
    for k in ("reference", "referenceNumber", "ref", "sku", "modelNumber", "name"):
        v = m.get(k)
        if isinstance(v, str): refs.add(norm(v))
    for v in as_list(m.get("aliases") or m.get("alternateReferences") or m.get("references")):
        refs.add(norm(first(v, "reference", "name") if isinstance(v, dict) else v))
    return {r for r in refs if len(r) >= 4}

def model_url(m):
    """Public model page: https://dials.co/watches/{brand}/{series}/{model}"""
    brand = (m.get("brand") or {}).get("slug") if isinstance(m.get("brand"), dict) else m.get("brandSlug")
    series = (m.get("series") or {}).get("slug") if isinstance(m.get("series"), dict) else None
    sl = m.get("slug")
    return f"{SITE}/watches/{brand}/{series}/{sl}" if brand and series and sl else None

def mapped(m):
    """A Dials model -> our attribute values (only clearly stated ones)."""
    from timepiecepedia import pick, CRYSTAL, BEZELS, MATERIALS, SHAPES
    out = {}
    for ours, keys, lo, hi in (("size", ("diameter", "caseDiameter"), 15, 70), ("thick", ("thickness", "height", "caseThickness"), 2, 30),
                               ("lug", ("lugWidth",), 6, 36)):
        v = num(first(m, *keys))
        if v and lo <= v <= hi: out[ours] = round(v, 2)
    wr = num(first(m, "waterResistance",))
    if wr and 5 <= wr <= 5000: out["wr"] = int(wr)
    mats = names(first(m, "caseMaterials", "caseMaterial", "material"))
    if len(mats) == 1 and pick(MATERIALS, mats[0]): out["mat"] = pick(MATERIALS, mats[0])
    c = pick(CRYSTAL, " ".join(names(first(m, "glass", "crystal"))))
    if c: out["crystal"] = c
    back = " ".join(names(first(m, "back", "caseBack", "caseback"))).lower()
    if re.search(r"open|exhibition|sapphire|transparent|skeleton|see-through", back): out["caseback"] = "Exhibition"
    elif re.search(r"closed|solid", back): out["caseback"] = "Solid"
    b = pick(BEZELS, " ".join(names(first(m, "bezel"))))
    if b: out["bezel"] = b
    sh = names(first(m, "shape", "caseShape"))
    if len(sh) == 1 and sh[0].lower() in SHAPES: out["shape"] = sh[0].title()
    dm = names(first(m, "dialMaterials", "dialMaterial"))
    if len(dm) == 1: out["dial_mat"] = dm[0]
    ix = names(first(m, "indexes", "indices", "hourMarkers"))
    mk = [x for x in ix if re.search(r"arabic|roman|baton|stick|dot|diamond|gem", x, re.I)]
    if mk: out["markers"] = [("Arabic numerals" if re.search("arabic", x, re.I) else "Roman numerals" if re.search("roman", x, re.I)
                              else "Gem-set indices" if re.search("diamond|gem", x, re.I) else "Applied indices") for x in mk][:1]
    cal = m.get("caliber") if isinstance(m.get("caliber"), dict) else {}
    ref = first(cal, "reference", "name", "model")
    if ref: out["mov_model"] = str(ref)
    maker = first(cal.get("brand") if isinstance(cal.get("brand"), dict) else {}, "name") or (cal.get("brand") if isinstance(cal.get("brand"), str) else None) \
        or first(cal, "manufacturer", "maker")
    if isinstance(maker, dict): maker = first(maker, "name")
    if maker: out["mov_maker"] = str(maker)
    mt = " ".join(names(first(cal, "movement", "type", "movementType"))).lower()
    for key, lab in (("automatic", "Automatic"), ("manual", "Manual"), ("hand", "Manual"), ("quartz", "Quartz")):
        if key in mt: out["mov"] = lab; break
    f = num(first(cal, "frequency", "frequencyVph", "vph", "bph"))
    if f:
        f = f * 7200 if f <= 10 else f
        if 14400 <= f <= 43200: out["freq"] = int(round(f))
    pr = num(first(cal, "powerReserve", "powerReserveHours"))
    if pr and 20 <= pr <= 1000: out["pr"] = int(pr)
    return out

def watch_tokens(w):
    """Raw reference-like strings for a watch, longest first, one per normalised form."""
    from urllib.parse import urlparse
    texts = [w.get("name") or "", urlparse(w.get("url") or "").path.rsplit("/", 1)[-1]] + [v.get("sku") or "" for v in w.get("variants") or []]
    seen, out = set(), []
    for t in texts:
        for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-/]{3,}", t):
            n = norm(tok)
            if n in seen or len(n) < 4 or not re.search(r"\d", n) or not re.search(r"[a-z]|\d{4,}", n) or re.fullmatch(r"\d+(mm|m|atm)", n): continue
            seen.add(n); out.append(tok)
    return sorted(out, key=len, reverse=True)

def pick_model(w, token, models):
    """The single model of the same brand whose reference equals the token, else None."""
    n, b = norm(token), slug(w.get("brand"))
    hits = []
    for m in models:
        mb = m.get("brand")
        mbs = slug(first(mb, "name", "slug") if isinstance(mb, dict) else (mb or m.get("brandSlug") or m.get("brandName")))
        if mbs and mbs != b and not (mbs in b or b in mbs): continue
        if any(r == n or (len(n) >= 6 and r.startswith(n)) for r in model_refs(m)): hits.append(m)   # "126610LN" -> "126610LN-0001"
    return hits[0] if len(hits) == 1 else None

def fetch(session, url, params=None):
    for attempt in range(4):
        r = session.get(url, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(min(float(r.headers.get("Retry-After") or 30), 90)); continue
        if r.status_code >= 500: time.sleep(5 * (attempt + 1)); continue
        r.raise_for_status()
        time.sleep(DELAY)
        return r.json()
    raise RuntimeError(f"gave up on {url}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-requests", type=int, default=3000)
    ap.add_argument("--brands", default="")
    ap.add_argument("--out", default="enrichment_dials.json")
    ap.add_argument("--probe", default="", help="search this text, print the first raw result, and exit")
    a = ap.parse_args()
    import requests
    s = requests.Session(); s.headers["User-Agent"] = UA
    if a.probe:
        if a.probe.startswith("detail:"):               # e.g. detail:rolex/126610ln-0001
            print("RAW:", json.dumps(fetch(s, f"{API}/models/{a.probe[7:]}"), indent=1)[:7000]); return
        raw = fetch(s, f"{API}/models", {"q": a.probe, "pageSize": 3})
        print("RAW:", json.dumps(raw, indent=1)[:5000])
        res = results(raw)
        print("parsed models:", len(res)); print("mapped:", mapped(res[0]) if res else None); return
    from build_site import load_watches
    from editorial import FILLABLE, unknown
    watches = load_watches()
    if a.brands:
        keep = {slug(b) for b in a.brands.split(",")}
        watches = [w for w in watches if slug(w.get("brand")) in keep]
    out_path = pathlib.Path(a.out)
    out = json.loads(out_path.read_text()) if out_path.exists() else {}
    tried = {w for w, v in out.items() if v.get("_tried")}
    used = 0
    for w in watches:
        if used >= a.max_requests: break
        if w["url"] in out or w["url"] in tried or not any(unknown(w, k) for k in FILLABLE): continue
        toks = watch_tokens(w)[:2]
        if not toks: continue
        found = None
        for tok in toks:
            try: models = results(fetch(s, f"{API}/models", {"q": tok, "brand": slug(w.get("brand")), "pageSize": 10}))
            except Exception as e: print(f"  {w['name']}: {e}"); models = []
            used += 1
            m = pick_model(w, tok, models)
            if m: found = m; break
        if not found:
            out[w["url"]] = {"_tried": True}; continue
        try: detail = fetch(s, f"{API}/models/{found['brand']['slug']}/{found['slug']}")
        except Exception as e: print(f"  {w['name']}: detail failed ({e})"); out[w["url"]] = {"_tried": True}; continue
        used += 1
        found = {**found, **detail}
        fill = {k: v for k, v in mapped(found).items() if unknown(w, k)}
        link = model_url(found)
        out[w["url"]] = {**fill, "_src": link} if fill and link else {"_tried": True}
        if fill and link: print(f"  {w['brand']} {w['name']}: {', '.join(fill)}")
        if used % 100 == 0: out_path.write_text(json.dumps(out, indent=0, ensure_ascii=False))
    out_path.write_text(json.dumps(out, indent=0, ensure_ascii=False))
    print(f"dials: {used} requests, {sum(1 for v in out.values() if '_src' in v)} watches enriched")

if __name__ == "__main__":
    main()
