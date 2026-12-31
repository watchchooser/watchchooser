"""Approved corrections, built into the pages.

Visitors' browsers lay the corrections over every page (fields.js applyOverrides), but a search engine reads the page as it was
built. So the release copies the corrections from the database into corrections.json and applied() builds the pages from
corrected copies of the watches. The data files (watches-N.json) keep the scraped values: the checks that ask "does the
maker's page now agree with the correction?" (ai_review.py stage_overrides) need them.
Keep applied() in step with applyOverrides in fields.js.
"""
import json, math, pathlib

FILE = "corrections.json"


def load(path=FILE):
    """{watch id: {field: {state, value, c?}}} (missing or broken file -> none)."""
    try:
        raw = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def clean(value, kind):
    """The value in the shape its field needs, or None when it can't be (one odd correction must never stop a release)."""
    if kind == "num":
        if isinstance(value, bool): return None
        try: n = float(value)
        except (TypeError, ValueError): return None
        return (int(n) if n.is_integer() else n) if math.isfinite(n) else None
    if kind == "list":
        value = value if isinstance(value, list) else [value]
        return value if all(isinstance(x, str) and x for x in value) else None      # []: checked, the watch has none
    if kind == "bool":
        return value if isinstance(value, bool) else None
    if kind == "str":
        return value if isinstance(value, str) and value else str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None
    return None                                         # not a field of the site


def applied(watches, saved, kinds):
    """The same list with a corrected copy in place of every watch that has corrections; the originals are not changed.
    kinds: {field: "num" | "str" | "list" | "bool"}. Returns (list, number of values applied, [(id, field) skipped])."""
    if not saved: return watches, 0, []
    where = {}
    for i, w in enumerate(watches):
        where[w.get("id")] = i
    for i, w in enumerate(watches):
        for a in w.get("aka") or []: where.setdefault(a, i)
    out, done, skipped = list(watches), 0, []
    for wid, fields in saved.items():
        i = where.get(wid)
        if i is None: continue                          # the listing is gone
        w = out[i]
        if w is watches[i]:
            w = out[i] = {**w, "na": list(w.get("na") or []), "src": dict(w.get("src") or {})}
            if w.get("variants"): w["variants"] = [dict(v) for v in w["variants"]]
        v = None
        if w["id"] != wid:                              # made to a colourway when it was listed on its own
            v = next((x for x in w.get("variants") or [] if wid in (x.get("s"), x.get("id"))), None)
            if v is None: continue
        for k, c in fields.items():
            if k == "name":                             # a shop's sale slogan or cut-off name, put right (whole listings only)
                name = clean(c.get("value"), "str") if c.get("state") == "value" else None
                if name and v is None: w["name"] = name; done += 1
                continue
            state = c.get("state")
            value = clean(c.get("value"), kinds.get(k)) if state == "value" else None
            if k not in kinds or (state == "value" and value is None):
                skipped.append((wid, k)); continue
            if v is not None:
                if state == "value": v["x"] = {**(v.get("x") or {}), k: value}; done += 1
                continue
            w["na"] = [x for x in w["na"] if x != k]
            if state == "value": w[k] = value
            else: w.pop(k, None)
            if state == "na": w["na"].append(k)
            if state == "value" and c.get("c"): w["src"][k] = "community"
            else: w["src"].pop(k, None)
            done += 1
    return out, done, skipped
