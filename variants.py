"""Fold colourways of one watch into a single record with variants.

Many makers list every dial colour or material of a model as its own product (Erebus: "ASCENT 34 Blue
Mother of Pearl", "ASCENT 34 Black Enamel", ...). On the site that should be ONE watch, "ASCENT 34", with
each colourway as a variant. Rule (from Eric): same brand + same model name = one watch, unless the case
size differs ("Ascent 34" and "Ascent 40" are two watches). Dial colour, dial material and case material
are variant-level differences.

How a model name is found: descriptor words (colours, dial and case materials, finishes) are peeled off the
END of the product name, plus anything after a " - " / " | " separator that is only descriptors. What is
left is the model ("ASCENT 40 GMT White Gunmetal" -> "ASCENT 40 GMT"). If nothing is peeled off, or
nothing would be left, the product stays on its own.

Each variant keeps what differs from the main record in `x` (e.g. dial_mat, dial_color, mat, thick), its
own url / image / price / availability, a short `s` slug for links (/brands/erebus/ascent-34/?v=blue-mother-of-pearl)
and `id`, the id the product had on its own, so old corrections and compare lists still find it (`aka`).
"""
import collections, json, re
import specs_ext

# Words that describe a colourway, not a model. Multi-word phrases are matched first.
PHRASES = """mother of pearl|mother-of-pearl|tiger eye|tiger's eye|tigers eye|rose gold|yellow gold|white gold|red gold|
sky blue|ice blue|baby blue|light blue|dark blue|navy blue|royal blue|petrol blue|midnight blue|electric blue|duck egg blue|
british racing green|racing green|forest green|olive green|mint green|dark green|light green|army green|sage green|
off white|off-white|lume white|stainless steel|full lume|sand ray|black gilt|blue gilt|burnt orange|
dial only|no date|with date""".replace("\n", "").split("|")
WORDS = set("""
black white blue navy red green orange yellow pink purple violet grey gray silver gold golden bronze copper brown chocolate
cream ivory beige champagne salmon teal turquoise aqua cyan mint olive khaki sand tan burgundy maroon wine plum lavender lilac
coral peach rust amber smoke smoked graphite anthracite slate charcoal gunmetal pistachio emerald jade ruby
cobalt indigo azure panda reverse inverse
mop enamel aventurine helix fume fumé fumee gilt sunburst sunray guilloche guilloché meteorite lapis malachite agate onyx
opal pearl carbon forged dlc pvd ceramic titanium steel stainless ss brass bronzo tiger eye rhodium matte matt glossy
gloss lacquer lacquered frosted textured stripes striped linen grained granite patina radial
leather bracelet strap rubber nato mesh fkm canvas suede milanese jubilee oyster
mosaic tapisserie fade faded gradient degrade dégradé ombre obsidian blood deep dark light bright pale royal midnight ink jet snow
frost storm dusk dawn sunset sunrise blush sage moss pine forest lime mustard sienna terracotta cognac honey tobacco espresso
gilded two-tone bicolor bi-color tricolor dual tone tone hobnail clous waffle waves wave sunburst gradient
dial
""".split())
SEP = re.compile(r"\s+[-–—|/]\s+|\s*[|]\s*")
PAREN = re.compile(r"\s*[\(\[]([^\)\]]*)[\)\]]")
TOKEN = re.compile(r"[\w'’+.]+|[^\w\s]", re.U)

def _norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("’", "'").strip())

def _is_desc(word, extra=()):
    w = word.lower().strip(",.;:")
    if w in WORDS or w in extra: return True
    parts = [x for x in re.split(r"[-/]", w) if x]
    return len(parts) > 1 and all(x in WORDS or x in extra for x in parts)

def _descriptor_only(text):
    """True when every word of text is a colourway descriptor (or '&', 'and', 'with', '/', ',')."""
    t = _norm(text).lower()
    if not t: return False
    for p in sorted(PHRASES, key=len, reverse=True):
        t = t.replace(p, " ")
    words = [x for x in re.split(r"[\s,&/+]+", t) if x]
    return all(_is_desc(x) or x in ("and", "with", "on", "x") for x in words)

def split_name(name, brand=None):
    """('ASCENT 34', 'Blue Mother of Pearl') -- model and colourway. Colourway is '' when nothing was peeled off."""
    n = _norm(name)
    peeled = []
    for m in reversed(list(PAREN.finditer(n))):             # "(Blue Dial)" -> descriptor; "(Ref. 1234)" stays
        if _descriptor_only(m.group(1)):
            peeled.insert(0, m.group(1).strip()); n = (n[:m.start()] + n[m.end():]).strip()
    parts = SEP.split(n)
    while len(parts) > 1 and _descriptor_only(parts[-1]):    # "Model X - Blue Dial / Steel" -> "Model X"
        peeled.insert(0, parts.pop().strip())
    n = " - ".join(parts)
    extra = {x for x in re.split(r"[\s&]+", (brand or "").lower()) if len(x) > 2 and x not in ("watch", "watches", "the", "co", "company")}
    words = n.split(" ")
    low = [w.lower().strip(",.;:") for w in words]
    cut = len(words)
    while cut > 0:
        hit = 0
        for p in sorted(PHRASES, key=len, reverse=True):     # longest phrase ending at `cut`
            pw = p.split(" ")
            if cut - len(pw) >= 0 and low[cut - len(pw):cut] == pw:
                hit = len(pw); break
        if not hit and cut < len(words) + 1 and (_is_desc(low[cut - 1], extra) or low[cut - 1] in ("&", "and", "/", "+", "-", "–", "on", "with")):
            hit = 1
        if not hit: break
        cut -= hit
    tail = " ".join(words[cut:]).strip(" -–&/+")
    if tail: peeled.insert(0, tail)
    model = re.sub(r"\s+(in|with|on|and|-|–)$", "", " ".join(words[:cut]).strip(" -–,&/+:"), flags=re.I).strip(" -–,&/+:")
    desc = " ".join(peeled).strip()
    if brand:                                              # "Black - Carl Suchy & Söhne" -> "Black"
        desc = re.sub(r"\s*[-–|]?\s*" + re.escape(brand.strip()) + r"$", "", desc, flags=re.I).strip()
    return model, re.sub(r"^(and|with|on)\s+", "", desc, flags=re.I)

def _meaningful(model, brand):
    """A model name we're willing to group on: has a letter, isn't just the brand or a generic word."""
    m = model.lower()
    b = (brand or "").lower()
    if not re.search(r"[a-z]", m) or len(m) < 3: return False
    if m in (b, b.split(" ")[0], "watch", "the watch", "automatic", "automatic watch", "diver", "dive watch", "chronograph"): return False
    return True

def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[̀-ͯ]", "", _norm(s).lower())).strip("-")
    return s[:60] or "v"

def _size_key(w):
    v = w.get("size")
    try: return round(float(v) * 2) / 2
    except (TypeError, ValueError): return None

def _mov_key(w):
    m = (w.get("mov") or "").split(" ")
    return m[0].lower() if m and m[0] else None

# fields that stay per-colourway (shown when that variant is picked); everything else comes from the main record
NOT_SPECS = {"id", "brand", "name", "url", "image", "image_url", "images", "variants", "option_names", "price", "available",
             "currency", "p", "aka", "src", "na", "offers", "us_verified", "country"}

def _quality(w):
    known = sum(1 for k, v in w.items() if k not in NOT_SPECS and v not in (None, "", []))
    return (bool(w.get("image") or w.get("image_url")), known, w.get("available") is not False)

def group(watches):
    """Returns (watches with colourways folded into one record each, number of products folded away)."""
    for w in watches:                                    # one spelling per dial material, so the filter lists it once
        if isinstance(w.get("dial_mat"), str) and re.fullmatch(r"mother[- ]of[- ]pearl|mop", w["dial_mat"].strip(), re.I):
            w["dial_mat"] = "Mother-of-pearl"
    fam = collections.defaultdict(list)          # (brand, model, mov) -> [(watch, colourway)]
    alone = []
    for w in watches:
        if not w.get("brand") or not w.get("name"):
            alone.append(w); continue
        model, desc = split_name(w["name"], w["brand"])
        if not desc or not _meaningful(model, w["brand"]):
            alone.append(w); continue
        fam[(w["brand"].strip().lower(), model.lower(), _mov_key(w))].append((w, model, desc))
    out, folded = list(alone), 0
    for key, members in fam.items():
        by_size = collections.defaultdict(list)
        for m in members: by_size[_size_key(m[0])].append(m)
        sized = [k for k in by_size if k is not None]
        if None in by_size and len(sized) == 1:              # a colourway with no size listed joins the only sized group
            by_size[sized[0]] += by_size.pop(None)
        for g in by_size.values():
            if len(g) == 1:
                out.append(g[0][0]); continue
            out.append(_merge(g)); folded += len(g) - 1
    return out, folded

def from_name(desc):
    """Dial material and colour a colourway's name states ('Blue Mother of Pearl' -> Mother-of-pearl, Blue)."""
    low = (desc or "").lower() + " dial"
    out = {}
    dm = next((v for pat, v in specs_ext.DIAL_MAT if v and re.search(pat, low)), None)
    if dm: out["dial_mat"] = dm
    cols = [specs_ext._color(m) for m in re.findall(r"\b(" + specs_ext._COLOR_RE + r")\b", desc or "", re.I)]
    cols = [c for c in dict.fromkeys(cols) if c]
    if cols: out["dial_color"] = cols[:1]
    return out

def _from_names(g):
    """Copies of the members with the dial material / colour their own name states. When one product page lists
    every dial option, all members carry the same (page-wide) value; if the names disagree with it, the name wins
    and members whose name says nothing about it get Unknown instead of a value that belongs to a sibling."""
    named = [from_name(desc) for _, _, desc in g]
    out = []
    for (w, model, desc), nm in zip(g, named):
        w = dict(w)
        for k in ("dial_mat", "dial_color"):
            shared = len({json.dumps(m[0].get(k), sort_keys=True) for m in g}) == 1
            disagree = any(n.get(k) and n.get(k) != w.get(k) for n in named)
            if nm.get(k): w[k] = nm[k]
            elif shared and disagree: w[k] = None
        out.append((w, model, desc))
    return out

def _merge(g):
    g = _from_names(g)
    g = sorted(g, key=lambda m: _quality(m[0]), reverse=True)
    base_w, model, _ = g[0]
    base = dict(base_w)
    base["name"] = model
    variants, seen = [], set()
    for w, _, desc in g:
        s = slug(desc); i = 2
        while s in seen: s, i = f"{slug(desc)}-{i}", i + 1
        seen.add(s)
        x = {k: v for k, v in w.items() if k not in NOT_SPECS and not k.startswith("_") and (v is not None or base_w.get(k) is not None)
             and json.dumps(v, sort_keys=True) != json.dumps(base_w.get(k), sort_keys=True)}
        own = w.get("variants") or []
        price = w.get("price")
        if price is None and own: price = next((o.get("price") for o in own if o.get("price") is not None), None)
        v = {"name": desc, "s": s, "id": w.get("id"), "url": w.get("url"), "image": w.get("image") or (own[0].get("image") if own else None),
             "image_url": w.get("image_url") or (own[0].get("image_url") if own else None), "price": price,
             "available": w.get("available") if w.get("available") is not None else (any(o.get("available") for o in own) if own else None)}
        if x: v["x"] = x
        variants.append({k: val for k, val in v.items() if val is not None})
    names = collections.Counter(v["name"] for v in variants)
    for v in variants:                                   # same colourway name twice: tell them apart by what differs
        if names[v["name"]] > 1:
            diff = [str(v.get("x", {}).get(k)) for k in ("strap", "mat", "bezel", "dial_color", "mov_model", "thick") if v.get("x", {}).get(k) not in (None, "")]
            if diff: v["name"] = f'{v["name"]} ({", ".join(diff[:2])})'
    base["variants"] = variants
    base["option_names"] = ["Colourway"]
    base["aka"] = [v["id"] for v in variants[1:] if v.get("id")]
    base["_orig"] = [(w.get("name"), v["s"]) for (w, _, _), v in zip(g, variants)]   # build-only: old page URLs -> redirects
    prices = [v["price"] for v in variants if v.get("price") is not None]
    if prices: base["price"] = variants[0].get("price", min(prices))
    base["available"] = any(v.get("available") is not False for v in variants)
    return base
