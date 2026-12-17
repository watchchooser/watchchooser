"""Build-time fixes to brand and model names, and one listing per movement type.

prepare(watches) runs on the raw scraped records, before non-watch filtering and colourway grouping.
It sets w["_model"] / w["_colour"] where a shop's product title doesn't say which model it is; variants.py
groups on those. display_type(w) says whether a watch is Analog, Digital or Analog-digital.
"""
import collections, pathlib, re
import quality

BRAND_ALIAS = {"Vostra Designs": "RZE Watches"}      # the shop at rzewatches.com is RZE

# Solar Time-style shops: the title is only the colour; the address is <model>-<colour>-xx-1234-ab
SKU = re.compile(r"(?:^|-)([a-z]{2,3})-(\d{4})-([0-9a-z]{2})$")
SKU_FIRST = re.compile(r"^[a-z]{2,3}-\d{4}-[0-9a-z]{2,3}-(.+?)(?:-mens?-watch|-watch)?$")     # sp-5021-06-amalfi-chronograph-mens-watch
FILLER = {"automatic", "quartz", "japan", "japanese", "watch", "mens", "the"}
UPPER = {"gmt", "ii", "iii", "iv", "nasa", "usa", "pvd", "dlc", "bb", "xl", "wwii", "raf", "gt"}

def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")

def _handle(w):
    return (w.get("url") or "").split("?")[0].rstrip("/").split("/")[-1].lower()

def _title(slug):
    return " ".join(x.upper() if x in UPPER else x.capitalize() for x in slug.split("-") if x)

def _key(slug):
    return "-".join(x for x in slug.split("-") if x not in FILLER) or slug

# shops known to title products by colour even where most addresses leave the colour out
COLOUR_TITLED = {"DUFA", "Spinnaker", "Duxot"}

def _sku_models(ws, known=False):
    """Models read from the addresses of one brand's colour-titled products."""
    own, base, shown = {}, collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for i, w in enumerate(ws):
        h, colour = _handle(w), _slug(w.get("name"))
        m = SKU.search(h)
        stem = h[:m.start()] if m else h
        if colour and stem.endswith("-" + colour):
            model = stem[:-len(colour) - 1]
            own[i] = model; shown[_key(model)][model] += 1
            if m: base[m.group(2)][_key(model)] += 1
    if not known and (len(own) < 0.5 * len(ws) or len(own) < 10):          # not this naming style
        return {}
    if known:                                                # '<model>-df-9011-05': the model without the colour
        for i, w in enumerate(ws):
            h = _handle(w); m = SKU.search(h)
            if i not in own and m and h[:m.start()] and not SKU_FIRST.match(h) and not base[m.group(2)]:
                k = _key(h[:m.start()]); shown[k][h[:m.start()]] += 1; base[m.group(2)][k] += 1
    keys = sorted(shown, key=len, reverse=True)
    out = {}
    for i, w in enumerate(ws):
        h = _handle(w); m = SKU.search(h)
        k = _key(own[i]) if i in own else None
        if not k and m and base[m.group(2)]:                 # address is only the SKU: take its siblings' model
            k = base[m.group(2)].most_common(1)[0][0]
        if not k:                                            # address cut short: starts with a known model
            k = next((x for x in keys if any(h.startswith(s + "-") for s in shown[x])), None)
        if k: out[i] = _title(shown[k].most_common(1)[0][0]); continue
        first = SKU_FIRST.match(h)
        if first: out[i] = _title(first.group(1))
        elif m and h[:m.start()]: out[i] = _title(h[:m.start()])     # <model>-xx-1234-ab, colour not in the address
    return out

def _rze(name):
    m = re.match(r"(UTD-\d{4})-(\w+)$", name)
    if m: return m.group(1), m.group(2)
    m = re.match(r"(.+?)\s+[-–]\s+(.+)$", name)
    if m: return m.group(1).strip(), m.group(2).strip()
    return None

def _loresum(name):
    m = re.match(r"([A-Z]{1,3}\d{1,2}(?:\s+V\d)?)\s*[-–]\s*(.+)$", name)
    return (m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()) if m else None

def _dash(name):
    """'Model - Colour'. Dial-type words before the dash (Meteorite, Aventurine...) belong to the colour side."""
    m = re.match(r"(.+?)\s+[-–]\s+(.+)$", name)
    if not m: return None
    model, colour = m.group(1).strip(), m.group(2).strip()
    t = re.match(r"(.+?)\s+((?:Element|Meteorite|Aventurine|Titanium)(?:\s+\w+)*)$", model)
    if t and t.group(1).strip(): model, colour = t.group(1).strip(), f"{t.group(2)} {colour}"
    return model, colour

def _henry_archer(name):
    m = re.match(r"(.+?)\s*\((Vesterhav)\s*(\d+)\s*mm\)$", name, re.I)          # 'Moon Grey (VESTERHAV 38mm)'
    if m: return f"Vesterhav {m.group(3)}", m.group(1).strip()
    return _dash(name)

def _sugess(name):
    m = re.match(r"(.+?\bS\d{3}[A-Z]?(?:-\d)?)\.([\w.]+)(\s+V\d)?$", name)           # 'Titanium S462.T'
    return (m.group(1) + (m.group(3) or ""), m.group(2)) if m else None

CAMDEN_EDITIONS = r"Type II Swiss Made Quartz|Type II|Skeleton|Witchcraft|Midnight Edition|Camden Crest Edition|1843 Edition|Camden Chef Edition"
def _camden(name):
    m = re.match(rf"((?:SMALL\s+)?No\.?\s?\d+)\s*({CAMDEN_EDITIONS})?\s*(.*)$", name, re.I)
    if m and m.group(3): return (m.group(1) + (" " + m.group(2) if m.group(2) else "")).strip(), m.group(3).strip()
    m = re.match(r"(Till Death)\s+(.+)$", name, re.I)
    return (m.group(1), m.group(2).strip()) if m else None

# NOVE titles end in a reference code ('NOVE Trident E001-02'): the line is the watch, the code is the version
NOVE_CODE = re.compile(r"^(.+?)\s+([A-Z]\d{3}-\d{2}(?:/[A-Z]\d{3}-\d{2})?)(?:\s*\([\d.]+\s*mm\))?$")
def _nove(name):
    n = re.sub(r"^nove\s+", "", name, flags=re.I).replace("Trident-42", "Trident 42")
    m = NOVE_CODE.match(n)
    if m: return m.group(1), m.group(2)
    m = re.match(r"(Trident 42)\s+-\s+(.+)$", n)
    return (m.group(1), m.group(2)) if m else None

def _nove_sizes(w):
    """Streamliner pages sell 40 and 46 mm together; the pages that sell only 46 mm are their own watch."""
    sizes = {o for v in w.get("variants") or [] for o in re.findall(r"\b(4[06])\s?mm\b", str(v.get("name") or ""))}
    if sizes == {"40", "46"}: w["size"] = 40.0
    elif sizes == {"46"}: w["_model"] += " 46mm"

NAME_RULES = {"RZE Watches": _rze, "Loresum": _loresum, "Henry Archer": _henry_archer, "Sugess": _sugess,
              "Vancouver Watch Co": _dash, "Nove": _nove, "The Camden Watch Company": _camden}

# shops whose feed labels prices with the wrong currency (no US storefront served to the scraper)
CURRENCY_FIX = {"MONOGRIIS": "USD"}

def _monogriis(name):
    m = re.match(r"(.+?)\s+(?:Automatic\s+)?(?:Small Seconds\s+)?Watch\s*[-–]\s*(?:\d+\s?mm\s+)?(.+?)(?:,\s*Box-shaped sapphire crystal)?$", name)
    return (m.group(1).strip(), m.group(2).strip()) if m else None

NAME_RULES["MONOGRIIS"] = _monogriis
TIDY_NAMES = {"MONOGRIIS"}                    # the title is replaced by 'Model - Colour'

# ---- one listing per movement type ---------------------------------------------------------------------
def _option_movement(label):
    t = (label or "").lower()
    if re.search(r"meca[- ]?quartz", t): return "Meca-quartz"
    if re.search(r"\bquartz\b|\bsolar\b", t): return "Solar" if "solar" in t else "Quartz"
    if re.search(r"\bautomatic\b|\bself[- ]?winding\b", t): return "Automatic"
    if re.search(r"\bmechanical\b|\bhand[- ]?w(ou)?nd\w*|\bmanual\b", t): return "Manual"
    return None

def split_movements(w):
    """A product sold in both quartz and mechanical versions becomes two records."""
    vs = w.get("variants") or []
    fam = collections.defaultdict(list)
    for v in vs:
        mv = _option_movement(" ".join([str(v.get("name") or "")] + [str(o) for o in v.get("options") or []]))
        if mv: fam["mech" if mv in ("Automatic", "Manual") else "quartz"].append((v, mv))
    if len(fam) < 2 or sum(map(len, fam.values())) != len(vs):
        return [w]
    out = []
    for n, (f, members) in enumerate(sorted(fam.items())):          # "mech" first: it keeps the original address and id
        r = dict(w)
        r["variants"] = [v for v, _ in members]
        r["mov"] = collections.Counter(m for _, m in members).most_common(1)[0][0]
        for k in ("mov_model", "mov_maker", "freq", "pr", "jewels", "hand_wind", "battery", "mov_h", "lift", "accuracy"):
            r.pop(k, None)
        r["na"] = [k for k in r.get("na") or [] if k not in ("battery", "freq", "hand_wind", "pr")]
        prices = [v.get("price") for v in r["variants"] if v.get("price") is not None]
        if prices: r["price"] = min(prices)
        r["available"] = any(v.get("available") is not False for v in r["variants"])
        if n: r["url"] = f'{w.get("url", "")}#{f}'
        r["name"] = f'{w.get("name")} ({"Mechanical" if f == "mech" else "Quartz"})'
        out.append(r)
    return out

def _skipped_brands(path="skip_brands.txt"):
    p = pathlib.Path(__file__).with_name(path)
    return {l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")} if p.exists() else set()

def free(p):
    try: return p is not None and float(p) < 1
    except (TypeError, ValueError): return False

def prepare(watches):
    ws, skip = [], _skipped_brands()           # brands the owner left out stay off the site even if older data has them
    for w in watches:
        if w.get("brand") in skip: continue
        w = dict(w)
        w["variants"] = [dict(v) for v in w.get("variants") or []]
        for r in [w, *w["variants"]]:           # a shop's 0 means "no price given", never free
            if free(r.get("price")): r["price"] = None
        if w.get("brand") in CURRENCY_FIX: w["currency"], w["us_verified"] = CURRENCY_FIX[w["brand"]], True
        if w.get("brand") in BRAND_ALIAS: w["brand"] = BRAND_ALIAS[w["brand"]]
        quality.clean(w)                        # sale/warehouse/HTML out of the name before any naming rule reads it
        ws.extend(split_movements(w))
    quality.prepare(ws)                         # specs that contradict the name; other makers' goods held
    by = collections.defaultdict(list)
    for w in ws: by[w.get("brand")].append(w)
    for brand, group in by.items():
        if brand in NAME_RULES:
            for w in group:
                r = NAME_RULES[brand]((w.get("name") or "").strip())
                if r:
                    w["_model"], w["_colour"] = r
                    if brand == "Nove": _nove_sizes(w)
                    if brand in TIDY_NAMES: w["name"] = f"{r[0]} - {r[1]}"
            continue
        for i, model in _sku_models(group, brand in COLOUR_TITLED).items():
            w = group[i]
            colour = (w.get("name") or "").strip()
            if _slug(model) in _slug(colour): continue                # the title already names the model
            w["_model"], w["_colour"] = model, colour
            w["name"] = f"{model} - {colour}"
    for w in ws: quality.shorten(w)
    return ws

def display_type(w):
    t = f'{w.get("name") or ""} {w.get("product_type") or ""}'.lower()
    if re.search(r"ana[- ]?digi|digi[- ]?ana|analog(ue)?\s*(/|-|&|and)?\s*digital|digital\s*(/|-|&|and)?\s*analog", t):
        return "Analog-digital"
    if re.search(r"automatic|mechanical|manual|wound", str(w.get("mov") or "").lower()):
        return "Analog"                                   # 'digital' on a mechanical watch means jumping numerals
    if re.search(r"\bdigital\b|\blcd\b|\bsmart ?watch\b", t):
        return "Digital"
    return "Analog"
