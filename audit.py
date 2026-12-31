"""Data audit: what is still inconsistent after quality.py's automatic fixes, for every brand, on every build.

build_site.py calls report(); the result goes to dist/admin/quality.json (shown in /admin), to the GitHub Actions run
summary, and to the build log. Nothing here changes data: each check names a class of problem so it is seen on every
brand where it happens, not only on the brand where someone first noticed it.

Checks (severity: "fix" = almost certainly wrong, "check" = worth a look):
  movement     movement type contradicts the calibre or the words in the product name, and the evidence disagrees
  size         a spec is physically implausible (a size in the name always wins, see quality.reconcile)
  label        sale, stock, warehouse or condition wording, HTML or emoji still in a product name
  split        one model left as several watches (same brand and model name, same size and movement family)
  variants     a watch's colourways differ in case size or movement family (should be separate watches)
  template     one value on (nearly) every watch of a brand while the names say otherwise (shop-wide page text:
               case size, or a complication such as Chronograph or GMT)
  price        a price in a currency the site cannot convert, colourways priced 15x apart, a watch priced 25x above or
               below its brand's median, one shop domain labelling prices with several currencies
  coverage     a brand whose watches mostly lack case size or movement (the scraper is missing something)
  registry     curated brands missing from brands.json, sister brands on one store without a product filter
  stale        a brand's watches carried over from an older scrape for more than 30 days (merge_shards.compare)
"""
import collections, datetime, json, os, pathlib, re
import quality, review, variants

LABEL = re.compile(rf"(?:{quality.STATUS})\b|{quality.WAREHOUSE}|\b(?:{quality.CONDITION})\b|<[a-z/][^>]*>|&(?:amp|#\d+|quot);|[{quality.WRAP}]", re.I)
LABEL_OK = re.compile(r"\b(?:new|gift|hot|deal|sale|used)\b", re.I)     # too common in real names to report on their own

def _issue(check, sev, w, detail):
    return {"check": check, "severity": sev, "brand": w.get("brand"), "id": w.get("id"), "name": w.get("name"),
            "url": w.get("url"), "detail": detail}

def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None

def record_checks(w):
    out = []
    name = w.get("name") or ""
    # movement: evidence that disagrees with itself, or a calibre family the record contradicts
    tcal, fcal = quality.calibre_types(name), quality.calibre_types(w.get("mov_model") or "")
    tf = quality._one_family([t for _, t in tcal]); ff = quality._one_family([t for _, t in fcal])
    have = quality.FAMILY.get(w.get("mov"))
    if tcal and fcal and tf and ff and tf != ff:
        out.append(_issue("movement", "fix", w, f"name says {'/'.join(c for c, _ in tcal)}, movement field says {w.get('mov_model')}"))
    elif have and (tf or ff) and (tf or ff) != have:
        out.append(_issue("movement", "fix", w, f"movement {w.get('mov')} but calibre {'/'.join(c for c, _ in (tcal or fcal))} is {tf or ff}"))
    # size (a size stated in the name always wins in quality.reconcile, so a mismatch cannot survive to here)
    s = _num(w.get("size"))
    th, lug, l2l = _num(w.get("thick")), _num(w.get("lug")), _num(w.get("l2l"))
    bad = []
    if s and not 15 <= s <= 62: bad.append(f"case {s:g} mm")
    if th and not 2.5 <= th <= 28: bad.append(f"thickness {th:g} mm")
    if th and s and th >= s: bad.append(f"thickness {th:g} ≥ case {s:g}")
    if lug and s and lug > s: bad.append(f"lug width {lug:g} > case {s:g}")
    if lug and not 6 <= lug <= 30: bad.append(f"lug width {lug:g} mm")
    rect = bool(w.get("case_width") or w.get("case_length") or w.get("shape") not in (None, "", "Round"))   # 47 x 28 mm: no diameter to compare
    if l2l and s and not rect and not (0.8 * s <= l2l <= 1.75 * s): bad.append(f"lug-to-lug {l2l:g} vs case {s:g}")
    wr = _num(w.get("wr"))
    if wr and wr > 12000: bad.append(f"water resistance {wr:g} m")
    if bad: out.append(_issue("size", "fix", w, "implausible: " + ", ".join(bad)))
    # leftover labels
    m = LABEL.search(name)
    if m and not LABEL_OK.fullmatch(m.group(0)):
        out.append(_issue("label", "fix", w, f"'{m.group(0)}' in the product name"))
    # colourways that should be separate watches
    base_fam = quality.FAMILY.get(w.get("mov"))
    for v in w.get("variants") or []:
        x = v.get("x") or {}
        vs = _num(x.get("size"))
        if vs and s and abs(vs - s) > 1.0:
            out.append(_issue("variants", "fix", w, f"colourway '{v.get('name')}' is {vs:g} mm, the watch is {s:g} mm")); break
        vf = quality.FAMILY.get(x.get("mov"))
        if vf and base_fam and vf != base_fam:
            out.append(_issue("variants", "fix", w, f"colourway '{v.get('name')}' is {x.get('mov')}, the watch is {w.get('mov')}")); break
    cur = (w.get("currency") or "USD").upper()
    if w.get("price") and cur not in review.FX:
        out.append(_issue("price", "check", w, f"price in {cur}, which the site cannot convert to USD"))
    vp = [v["price"] for v in w.get("variants") or [] if isinstance(v.get("price"), (int, float)) and v["price"] > 0]
    if len(vp) > 1 and max(vp) > 15 * min(vp):
        out.append(_issue("price", "check", w, f"colourway prices range from {min(vp):g} to {max(vp):g} {cur}"))
    if w.get("stale") and w["stale"] < (datetime.date.today() - datetime.timedelta(days=30)).isoformat():
        out.append(_issue("stale", "check", w, f"not refreshed since {w['stale']}: the last scrapes found nothing for {w.get('brand')}"))
    vs = w.get("variants") or []
    said = " | ".join(str(v.get("name") or v.get("title") or "") for v in vs).lower()
    if re.search(r"\bquartz\b", said) and re.search(r"\bautomatic\b", said):      # these are two watches, not two colours
        out.append(_issue("variants", "fix", w, "automatic and quartz versions are folded into one watch: they are separate watches"))
    if len(vs) > 60 and len(w.get("option_names") or []) < 2:   # a configurator (dial x bezel x case) is many by design
        looks = len({v.get("image") or v.get("image_url") or v.get("name") for v in vs})
        out.append(_issue("variants", "check", w, f"{len(vs)} colourways ({looks} different pictures) folded into one watch"))
    return out

def catalogue_checks(watches):
    out = []
    by = collections.defaultdict(list)
    for w in watches: by[w.get("brand")].append(w)
    for brand, ws in by.items():
        # one model left as several watches
        fam = collections.defaultdict(list)
        for w in ws:
            key = variants.model_key(variants.split_name(w.get("name") or "", brand)[0], brand)
            if len(key) >= 3: fam[(key, round(_num(w.get("size")) or 0), quality.FAMILY.get(w.get("mov")))].append(w)
        for (key, size, f), g in fam.items():
            if len(g) > 1 and size:
                msg = (f"{len(g)} watches whose model name is too generic to group on" if key in variants.model_key(brand, brand) or not variants._meaningful(key, brand)
                       else f"{len(g)} separate watches named '{key}' at {size} mm")
                out.append(_issue("split", "check", g[0], msg + ": " + "; ".join(x["name"] for x in g[:4])))
        usd = [(review.usd(w), w) for w in ws if review.usd(w)]
        if len(usd) >= 8:                                # a price far from the brand's usual: wrong currency, a part or a gift card
            med = sorted(u for u, _ in usd)[len(usd) // 2]
            for u, w in usd:
                if u > 25 * med or u < med / 25:
                    out.append(_issue("price", "check", w, f"${u:,.0f} against a brand median of ${med:,.0f}"))
        hosts = collections.defaultdict(collections.Counter)    # one shop domain, several currencies: a mislabelled feed
        for w in ws:
            m = re.match(r"https?://([^/]+)", w.get("url") or "")
            if m and w.get("price") and w.get("currency"): hosts[m.group(1)][w["currency"]] += 1
        for h, c in hosts.items():
            if len(c) > 1 and sum(c.values()) >= 5:
                out.append(_issue("price", "check", ws[0], f"{h} lists prices in {', '.join(f'{k} x{n}' for k, n in c.most_common())}"))
        for comp in quality.MENU_COMPS:                  # still claimed by (nearly) every watch though the names don't say so
            have = [w for w in ws if comp in (w.get("comps") or [])]
            bare = [w for w in have if not quality.comp_supported(w, comp)]
            if len(ws) >= 8 and len(have) >= 0.9 * len(ws) and len(bare) >= max(3, 0.5 * len(have)):
                out.append(_issue("template", "check", bare[0], f"{comp} on {len(have)} of {len(ws)} watches, {len(bare)} without it in the name, options or calibre (shop-wide page text?)"))
        if len(ws) >= 10:
            # template values: the same number on (nearly) every watch, while names state other sizes
            for k in ("size",):                         # lug width etc. really are the same across many brands
                vals = [_num(w.get(k)) for w in ws if _num(w.get(k))]
                if len(vals) < 10: continue
                v, n = collections.Counter(vals).most_common(1)[0]
                named = {quality.size_in_name(w.get("name")) for w in ws} - {None}
                if n >= 0.9 * len(vals) and (k != "size" or len(named - {v}) >= 2):
                    out.append(_issue("template", "fix" if k == "size" else "check", ws[0],
                                      f"{k} is {v:g} on {n} of {len(vals)} watches" + (f" but names say {', '.join(f'{x:g}' for x in sorted(named)[:5])} mm" if k == "size" and named else "")))
            # coverage
            for k, label in (("size", "case size"), ("mov", "movement")):
                miss = sum(1 for w in ws if w.get(k) in (None, "", []) and k not in (w.get("na") or []))
                if miss >= 0.6 * len(ws):
                    out.append(_issue("coverage", "check", ws[0], f"{miss} of {len(ws)} watches have no {label}"))
    return out

def image_checks(watches, min_names=4):
    """One picture shared by several differently named watches of a brand is a logo, a banner or a placeholder, not
    the watch (Outline's logo on 33 watches, F.P. Journe's factory photo on 31). Colourways of one model share
    pictures legitimately, so only 'min_names' or more different names count. The query string is ignored."""
    seen = collections.defaultdict(list)
    for w in watches:
        u = (w.get("image_url") or w.get("image") or "")
        if isinstance(u, str) and u: seen[(w.get("brand"), u.split("?")[0])].append(w)
    out = []
    for (brand, u), g in seen.items():
        if len({w.get("name") for w in g}) >= min_names:
            out.append(_issue("image", "check", g[0], f"the same picture is on {len(g)} differently named watches of {brand} (logo or placeholder?): {u[-60:]}"))   # one item per picture, not per watch
    return out

COMPLETENESS_FIELDS = ("price", "size", "thick", "lug", "l2l", "mat", "mov", "mov_model", "wr", "image_url")
CRITICAL = ("price", "size", "mov", "wr", "mat", "image_url")        # what the finder filters on, plus the picture

def completeness(watches, fields=COMPLETENESS_FIELDS):
    """How much of each field is filled, overall and for every brand (small brands included), as absolute counts.
    A field a watch is marked not applicable for (w['na']) is left out of both numbers. Not a problem list: a low
    number may be a maker that does not publish the value. Written to quality.json for the /admin Data quality tab."""
    tot = {k: [0, 0] for k in fields}                                   # [applicable, filled]
    brands = collections.defaultdict(lambda: {k: [0, 0] for k in fields} | {"_n": 0})
    for w in watches:
        b = brands[w.get("brand")]; b["_n"] += 1
        for k in fields:
            if k in (w.get("na") or []): continue
            filled = w.get(k) not in (None, "", [], {})
            tot[k][0] += 1; tot[k][1] += filled; b[k][0] += 1; b[k][1] += filled
    rows = []
    for name, b in brands.items():
        miss = {k: b[k][0] - b[k][1] for k in fields}
        crit = [k for k in CRITICAL if k in fields and b[k][0]]
        pct = round(100 * sum(b[k][1] / b[k][0] for k in crit) / len(crit)) if crit else None
        rows.append([name, b["_n"], pct] + [miss[k] for k in fields])
    rows.sort(key=lambda r: (r[2] if r[2] is not None else 101, -r[1]))
    return {"fields": list(fields), "critical": [k for k in CRITICAL if k in fields],
            "totals": {k: {"applicable": a, "filled": f, "missing": a - f} for k, (a, f) in tot.items()},
            "brands": rows}            # [brand, watches, critical-field % filled, missing count per field in 'fields' order]

def registry_checks(brands_path="brands.json"):
    """Brand registry problems (see also build_brands.validate, which stops a bad rebuild)."""
    import registry_check
    p = pathlib.Path(brands_path)
    if not p.exists(): return []
    return [{"check": "registry", "severity": "fix", "brand": b, "id": None, "name": None, "url": None, "detail": d}
            for b, d in registry_check.validate(json.loads(p.read_text()))]

def verified_filter(issues, path="quality_verified.json"):
    """Drop issues the admin has confirmed against the maker's own page (quality_verified.json)."""
    p = pathlib.Path(__file__).with_name(path)
    if not p.exists(): return issues
    rules = json.loads(p.read_text()).get("verified", [])
    def ok(i):
        return any(r["brand"] == i["brand"] and r["check"] == i["check"] and r.get("name_has", "").lower() in (i.get("name") or "").lower() for r in rules)
    return [i for i in issues if not ok(i)]

def report(watches, fixes=(), held=(), dist=None, brands_path="brands.json"):
    """Run every check; write dist/admin/quality.json and the Actions summary. Returns the issue list."""
    issues = verified_filter([i for w in watches for i in record_checks(w)] + catalogue_checks(watches) + image_checks(watches) + registry_checks(brands_path))
    fix_counts = collections.Counter(f[2][0] for f in fixes)
    by_check = collections.Counter(i["check"] for i in issues)
    data = {"issues": issues, "fixed": dict(fix_counts), "held": len(held), "completeness": completeness(watches),
            "fixed_examples": [{"brand": b, "name": n, "field": f, "from": a, "to": t, "why": why} for b, n, (f, a, t, why) in list(fixes)[:400]]}
    if dist:
        d = pathlib.Path(dist) / "admin"; d.mkdir(parents=True, exist_ok=True)
        (d / "quality.json").write_text(json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":")))
    lines = ["## Data quality", "",
             "Fixed automatically: " + (", ".join(f"{n:,} {k}" for k, n in fix_counts.most_common()) or "nothing"), "",
             f"Held for review in /admin: {len(held):,}", "",
             "Still to look at: " + (", ".join(f"{n:,} {k}" for k, n in by_check.most_common()) or "nothing"), ""]
    top = collections.Counter((i["brand"], i["check"]) for i in issues if i["severity"] == "fix").most_common(15)
    if top:
        lines += ["| Brand | Check | Count |", "|---|---|---|"] + [f"| {b} | {c} | {n} |" for (b, c), n in top]
    for i in [i for i in issues if i["check"] == "registry"]:
        lines.append(f"- registry: {i['brand']}: {i['detail']}")
    text = "\n".join(lines) + "\n"
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f: f.write(text)
    return issues
