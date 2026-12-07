"""Brand registry checks, kept free of network libraries so every workflow can import them.

validate(records) lists what is wrong with a brands.json; build_brands.py refuses to save a registry that fails it,
and the build's data audit reports it. curated_brands() is the hand-listed brands the registry must contain.
"""
import collections, json, pathlib
from urllib.parse import urlparse

def host(u): return urlparse(u).netloc.lower().removeprefix("www.") if u else ""

def curated_brands(paths=("brands_extra.json", "brands_mainstream.json")):
    """Hand-listed brands (brands_extra.json, then brands_mainstream.json), without '_' comment entries."""
    out = []
    for f in paths:
        p = pathlib.Path(__file__).with_name(f)
        if p.exists(): out += [r for r in json.loads(p.read_text()) if r.get("name") and not r["name"].startswith("_")]
    return out

def drop_aliases(recs, alias):
    """A brand that has been renamed or folded into another (models.BRAND_ALIAS: 'Vostra Designs' -> 'RZE Watches') and now
    shares the other's shop is one brand, not two: drop the old name from the registry. Returns (records, dropped names)."""
    names = {r.get("name") for r in recs}
    drop = {a for a, canon in alias.items() if a in names and canon in names}
    return [r for r in recs if r.get("name") not in drop], sorted(drop)

def validate(recs, curated=None):
    """Problems with a brand registry, as [(brand, what is wrong)]. Each rule comes from a bug that happened once:
    - a hand-listed or mainstream brand missing (the registry was built before it was added: Seiko/Casio, Agelocer/Mondaine)
    - two brands on one store with nothing to tell their products apart (Merkur's sister brands all landed under Merkur)
    - the same brand listed twice"""
    curated = curated_brands() if curated is None else curated
    out = []
    names = collections.Counter((r.get("name") or "").strip().lower() for r in recs)
    for r in curated:
        if r["name"].strip().lower() not in names:
            out.append((r["name"], f"hand-listed brand missing from brands.json (run 'Rebuild brand registry')"))
    for n, c in names.items():
        if c > 1: out.append((n, f"listed {c} times"))
    by_host = collections.defaultdict(list)
    for r in recs:
        h = host(r.get("website") or r.get("site"))
        if h: by_host[h].append(r)
    for h, rs in by_host.items():
        if len(rs) < 2 or all(r.get("tier") == "mainstream" for r in rs): continue
        pickers = [r for r in rs if r.get("vendor") or r.get("title_has")]
        house = [r for r in rs if r not in pickers]
        if len(house) > 1:
            out.append((", ".join(r["name"] for r in house), f"share {h} with no vendor/title_has to tell their watches apart"))
        for r in house:
            siblings = {s.lower() for p in pickers for s in (p.get("title_has") or [p.get("vendor")]) if s}
            missing = siblings - {s.lower() for s in r.get("title_not") or []}
            if missing:
                out.append((r["name"], f"shares {h} with {', '.join(p['name'] for p in pickers)}; add title_not {sorted(missing)} so their watches aren't listed under {r['name']}"))
    return out
