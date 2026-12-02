"""Fill gaps in the catalogue from Timepiecepedia's open data (CC0): https://github.com/timepiecepedia/timepiecepedia-data

Matching is strict: same brand AND the watch's reference number (from its name, URL or variant SKUs) equals a
Timepiecepedia reference or one of its "(aka: ...)" alternates after removing punctuation and case. Only attributes
that are still *unknown* are filled; maker-published values and N/A are never replaced. Output goes to
enrichment_tpp.json, which build_site.py applies (see editorial.apply).

Usage:  python3 timepiecepedia.py [--data /path/to/timepiecepedia-data] [--out enrichment_tpp.json]
        (without --data the repo is shallow-cloned into a temp dir)
"""
import argparse, json, pathlib, re, subprocess, tempfile
from urllib.parse import urlparse

REPO = "https://github.com/timepiecepedia/timepiecepedia-data.git"
SITE = "https://timepiecepedia.com"
norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
slug = lambda s: re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

def mm(v):
    m = re.search(r"(\d+(?:\.\d+)?)\s*mm", v or "")
    return round(float(m.group(1)), 2) if m else None

def metres(v):
    m = re.search(r"(\d+(?:\.\d+)?)\s*m\b", v or "")
    return int(float(m.group(1))) if m and float(m.group(1)) > 1 and "N/A" not in (v or "") else None

CRYSTAL = [("sapphire", "Sapphire"), ("hardlex", "Hardlex (mineral)"), ("ion-x", "Mineral"), ("mineral", "Mineral"),
           ("plexi", "Acrylic"), ("acrylic", "Acrylic")]
SHAPES = {"round", "cushion", "rectangular", "tonneau", "square", "oval", "hexagonal"}
MARKERS = {"Arabic Numerals": ["Arabic numerals"], "Roman Numerals": ["Roman numerals"], "Gem-Set Indexes": ["Gem-set indices"],
           "Stick / Dot": ["Applied indices"]}
BEZELS = [("rotating, 0-60 (dive)", "Unidirectional rotating"), ("rotating, 60-0", "Bidirectional rotating"),
          ("rotating, 24", "Bidirectional 24h"), ("rotating, 12", "Bidirectional rotating"), ("rotating", "Bidirectional rotating"),
          ("tachymeter", "Tachymeter"), ("sliderule", "Slide rule"), ("compass", "Compass"), ("fixed", "Fixed"),
          ("gem-set", "Fixed (gem-set)")]
MATERIALS = [("stainless", "Stainless steel"), ("titanium", "Titanium"), ("ceramic", "Ceramic"), ("bronze", "Bronze"),
             ("brass", "Brass"), ("carbon", "Carbon"), ("platinum", "Platinum"), ("gold", "Gold"), ("aluminium", "Aluminium")]

def pick(table, text):
    low = (text or "").lower()
    for k, v in table:
        if k in low: return v

def map_specs(sp):
    """Timepiecepedia spec dict -> our fields (only values that are clearly stated)."""
    out = {}
    if mm(sp.get("Diameter")): out["size"] = mm(sp["Diameter"])
    if mm(sp.get("Height")): out["thick"] = mm(sp["Height"])
    if mm(sp.get("Lug Width")): out["lug"] = mm(sp["Lug Width"])
    wr = metres(sp.get("W/R"))
    if wr: out["wr"] = wr
    c = pick(CRYSTAL, sp.get("Glass"))
    if c: out["crystal"] = c
    back = (sp.get("Back") or "").lower()
    if back == "open": out["caseback"] = "Exhibition"
    elif back in ("closed", "hunter", "hinged"): out["caseback"] = "Solid"
    if (sp.get("Shape") or "").lower() in SHAPES: out["shape"] = sp["Shape"].title()
    m = MARKERS.get(sp.get("Indexes"))
    if m: out["markers"] = m
    b = pick(BEZELS, sp.get("Bezel"))
    if b: out["bezel"] = b
    mat = pick(MATERIALS, sp.get("Material") or "")
    if mat and "," not in (sp.get("Materials") or ""):
        out["mat"] = mat
    mv = sp.get("Movement") or ""
    m = re.search(r"^(?P<maker>.+?) caliber (?P<cal>.+?) (?:Hours|Minutes|Seconds|Date)", mv)
    if m:
        cal = re.sub(r"^caliber\s+", "", m.group("cal"), flags=re.I).strip()
        if cal: out["mov_model"] = cal
        if m.group("maker").strip(): out["mov_maker"] = m.group("maker").strip()
    return out

def refs_of(spec_ref):
    """'M126610LN-0001 (aka: Kermit, LV, M126610LV-0002)' -> normalised, usable reference tokens."""
    main, _, rest = (spec_ref or "").partition("(")
    toks = [main] + rest.replace("aka:", "").rstrip(") ").split(",")
    out = set()
    for t in toks:
        n = norm(t)
        if len(n) >= 4 and re.search(r"\d", n): out.add(n)
    return out

def watch_refs(w):
    """Reference-like tokens in a scraped watch's name, URL path and variant SKUs (normalised)."""
    texts = [w.get("name") or "", urlparse(w.get("url") or "").path.rsplit("/", 1)[-1]] + [v.get("sku") or "" for v in w.get("variants") or []]
    out = set()
    for t in texts:
        for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9.\-/]{3,}", t):
            n = norm(tok)
            if len(n) >= 4 and re.search(r"\d", n) and re.search(r"[a-z]|\d{4,}", n) and not re.fullmatch(r"\d+(mm|m|atm)", n):
                out.add(n)
    return out

def load_index(data_dir):
    """{brand_slug: {norm_ref: (url, specs)}} and {brand_slug}."""
    idx = {}
    for f in pathlib.Path(data_dir, "catalog").glob("*_full.json"):
        d = json.loads(f.read_text())
        bs = d.get("brand_slug") or f.stem.replace("_full", "")
        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("specs"), dict) and o.get("url"):
                    for r in refs_of(o["specs"].get("Reference", "")): idx.setdefault(bs, {}).setdefault(r, (SITE + o["url"], o["specs"]))
                for v in o.values(): walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(d)
    return idx

def brand_slugs(data_dir):
    """Timepiecepedia brand slug for each of their brand names (brands.json) plus the plain slug of the name."""
    out = {}
    p = pathlib.Path(data_dir, "brands.json")
    if p.exists():
        raw = json.loads(p.read_text())
        items = raw if isinstance(raw, list) else raw.get("brands", [])
        for b in items:
            if isinstance(b, dict) and b.get("name") and b.get("slug"): out[slug(b["name"])] = b["slug"]
    return out

def enrich(watches, idx, slugs):
    out = {}
    for w in watches:
        b = slugs.get(slug(w.get("brand")), slug(w.get("brand")))
        table = idx.get(b)
        if not table: continue
        hits = {table[r][0]: table[r] for r in watch_refs(w) if r in table}
        if len(hits) != 1: continue                      # none, or ambiguous: skip
        url, sp = next(iter(hits.values()))
        fill = {k: v for k, v in map_specs(sp).items() if w.get(k) in (None, "", []) and k not in (w.get("na") or [])}
        if fill: out[w["url"]] = {**fill, "_src": url}
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="")
    ap.add_argument("--out", default="enrichment_tpp.json")
    a = ap.parse_args()
    from build_site import load_watches
    data = a.data
    if not data:
        data = tempfile.mkdtemp(prefix="tpp-")
        subprocess.run(["git", "clone", "--depth", "1", REPO, data], check=True)
    idx = load_index(data)
    out = enrich(load_watches(), idx, brand_slugs(data))
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"timepiecepedia: {sum(len(v) for v in idx.values())} references, {len(out)} watches enriched -> {a.out}")

if __name__ == "__main__":
    main()
