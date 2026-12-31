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
synthetic silicone resin fabric nylon perlon sailcloth textile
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
    """('ASCENT 34', 'Blue Mother of Pearl') -- model and colourway. Colourway is '' when nothing was peeled off.
    A trailing 'Watch' is ignored when what comes before it is colourway words: Timex 'Waterbury Ace 41mm Leather Strap
    Watch' -> ('Waterbury Ace 41mm', 'Leather Strap'). 'Dive Watch' alone keeps its name."""
    m = re.match(r"(.+?)\s+watch(?:es)?$", _norm(name), re.I)
    if m:
        model, desc = _split_name(m.group(1), brand)
        if desc and model: return model, desc
    return _split_name(name, brand)

def _split_name(name, brand=None):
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
    if len(m) < 3 or not (re.search(r"[a-z]", m) or re.fullmatch(r"\d{3,}", m)): return False   # '1930' (Chronofixe) is a model
    if m in (b, b.split(" ")[0], "watch", "the watch", "automatic", "automatic watch", "diver", "dive watch", "chronograph"): return False
    return True

def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[̀-ͯ]", "", _norm(s).lower())).strip("-")
    return s[:60] or "v"

def _size_key(w):
    """Case size to the half millimetre. A size the product name states ('Constance 36mm') wins over the spec
    table, which shops often fill from another colourway."""
    import quality
    n = quality.size_in_name(w.get("name") or "")
    v = n if n else w.get("size")
    try: return round(float(v) * 2) / 2
    except (TypeError, ValueError): return None

def _named_size(w):
    import quality
    return bool(quality.size_in_name(w.get("name") or ""))

def _mov_key(w):
    m = (w.get("mov") or "").split(" ")
    return m[0].lower() if m and m[0] else None

# fields that stay per-colourway (shown when that variant is picked); everything else comes from the main record
NOT_SPECS = {"id", "brand", "name", "url", "image", "image_url", "images", "variants", "option_names", "price", "available",
             "currency", "p", "aka", "src", "na", "offers", "us_verified", "country"}

def _quality(w):
    known = sum(1 for k, v in w.items() if k not in NOT_SPECS and v not in (None, "", []))
    return (bool(w.get("image") or w.get("image_url")), known, w.get("available") is not False)

EDITION_AXIS = re.compile(r"edition|serial|caseback number|\bnumber\b|\bno\.?$|^#", re.I)
EDITION_VALUE = re.compile(r"^\s*(?:no\.?|n[°º]|#|nr\.?|number)?\s*0*(\d{1,4})\s*(?:/\s*\d{1,4})?\s*$", re.I)

def collapse_editions(w):
    """A limited edition sold with a 'pick your number' option is one watch, not 100 colourways (Call Sign 'No. 001' ...
    'No. 200', Detrash '1' ... '100'). The number axis is dropped, the remaining options kept once each, and the
    edition size stored in `limited`. Colour codes that happen to be numbers (a.b.art '285', '265') are not touched:
    the axis must be named as an edition/number, or its values must run 1, 2, 3 ..."""
    vs, names = w.get("variants") or [], list(w.get("option_names") or [])
    if len(vs) < 5: return w
    axes = max((len(v.get("options") or []) for v in vs), default=0) or 1
    for i in range(axes):
        vals = [((v.get("options") or [v.get("name")])[i] if len(v.get("options") or [v.get("name")]) > i else None) for v in vs]
        nums = [EDITION_VALUE.match(str(x or "")) for x in vals]
        if sum(bool(n) for n in nums) < 0.9 * len(vals): continue
        ints = sorted({int(n.group(1)) for n in nums if n})
        label = names[i] if i < len(names) else ""
        run = len(ints) >= 10 and ints[0] <= 1 and sum(1 for a, b in zip(ints, ints[1:]) if b == a + 1) >= 0.8 * (len(ints) - 1)
        if re.search(r"colou?r|dial|style|strap|band|design|version|variant|model|size", label, re.I): continue   # Corgeut 'Color' 1..20
        pics = {v.get("image") or v.get("image_url") for v in vs} - {None}
        if not (EDITION_AXIS.search(label) or (run and len(pics) <= 2)): continue          # numbered colours have their own pictures
        stated = re.search(r"(?:of|/)\s*(\d{2,5})\b", label)
        w["limited"] = int(stated.group(1)) if stated else max(ints[-1], len(ints))
        keep, seen = [], set()
        for v in vs:
            opts = list(v.get("options") or [])
            rest = opts[:i] + opts[i + 1:]
            key = tuple(rest)
            if key in seen:
                if v.get("available") and keep: keep[[tuple(k.get("options") or []) for k in keep].index(key)]["available"] = True
                continue
            seen.add(key)
            v = dict(v, options=rest, name=" / ".join(rest) if rest else w.get("name"))
            keep.append(v)
        w["variants"] = keep if any(k.get("options") for k in keep) else []
        w["option_names"] = names[:i] + names[i + 1:]
        if not w["variants"]: w.pop("option_names", None)
        w.setdefault("_fixes", []).append(("variants", len(vs), len(keep), f"edition numbers are not colourways: limited edition of {w['limited']}"))
        return w
    return w

ENGRAVING_AXIS = re.compile(r"engrav|inscri|monogram|personali[sz]|initials|caseback (?:text|message|design)", re.I)

def collapse_engravings(w):
    """An option that only changes the engraving (Filippo Loreti 'Caseback Engraving': 75 historic moments) is not a
    colourway: the watch is the same. The axis is dropped and the number of choices kept in `engraving_choices`."""
    vs, names = w.get("variants") or [], list(w.get("option_names") or [])
    for i, label in enumerate(names):
        if not ENGRAVING_AXIS.search(label or ""): continue
        keep, at = [], {}
        for v in vs:
            opts = list(v.get("options") or [])
            if len(opts) <= i: return w
            rest = opts[:i] + opts[i + 1:]
            k = tuple(rest)
            if k in at:
                if v.get("available"): keep[at[k]]["available"] = True
                continue
            at[k] = len(keep); keep.append(dict(v, options=rest, name=" / ".join(rest) if rest else w.get("name")))
        n = len({(v.get("options") or [None] * (i + 1))[i] for v in vs})
        w["engraving_choices"] = n
        w["variants"] = keep if any(k.get("options") for k in keep) else []
        w["option_names"] = names[:i] + names[i + 1:]
        if not w["variants"]: w.pop("option_names", None)
        w.setdefault("_fixes", []).append(("variants", len(vs), len(keep), f"engraving choices are not colourways ({n} choices)"))
        return w
    return w

# Brands whose listings are separate watches even when the names look alike (Eric: each Glatt flavour is its own watch)
KEEP_SEPARATE = {"glatt watches"}

# Listings the owner says are one watch, whatever their names and sizes say (Eric, 30 Dec 2026). First match wins:
# (name pattern, model name shown[, colourway name]). Without a third part the colourway is what the name says beyond the pattern.
# Undone sells one case with many dials, each under its own name. A GMT, another size and automatic / quartz stay apart
# (except Popeye, where Eric wants just these two).
SAME_WATCH = {
    "undone": [(r"^popeye\W+(?:&|and)\W*friends", "POPEYE & FRIENDS"), (r"^(?:undone\s*x\s*)?popeye™?", "UNDONE X POPEYE™"),
               (r"^daruma\b", "Daruma"), (r"^urban 34\b", "Urban 34"), (r"^urban 37\b", "Urban 37"), (r"^enamel\b", "Enamel Automatic"),
               (r"^basecamp (?=collector|quest|stealth|titanium)", "Basecamp GMT"), (r"^basecamp (?=cali|classic)", "Basecamp Automatic"),
               (r"^aquadeep\s*(?:-\s*)?signal\b", "Aquadeep Signal"), (r"^aquadeep submerge\b", "Aquadeep Submerge"), (r"^aqualume\b", "AquaLume"),
               (r"^aero worldtimer\b", "Aero Worldtimer"), (r"^party2gether\b", "PARTY2GETHER"), (r"^blockbuster\b", "BLOCKBUSTER"),
               (r"^\W*shibuya\W*hachi pawfect\b", "× SHIBUYA HACHI Pawfect"), (r"^the undone shunga\b", "The UNDONE Shunga"),
               (r"^the (?:undone )?slim\b| - 4\.9mm$", "The UNDONE Slim"), (r"^terra (?=daybreak|red)", "Terra"),
               (r"^disney (?=.*terra gmt)|\bterra gmt\b", "Disney Terra GMT"), (r"^urban automatic\b", "Urban Automatic"),
               (r"^vintage killy\b", "Vintage Killy"), (r"^(?:vintage )?mystique\b", "Mystique"),
               (r"^vintage (?=arctic blue|pistachio|salmon)", "Vintage"), (r"^undone x kevin lyons\b|\bmonsters\b", "UNDONE x Kevin Lyons Monsters")],
    "rockwell": [(r"^(?:the )?coliseum fit™? ?(?:-\s*)?forum\b|^(?:the )?coliseum fit™?(?=.*\bforum\b)", "Coliseum Fit™ Forum"),
                 (r"^(?:the )?coliseum fit™?|(?<=\w )coliseum fit™?|(?<=- )coliseum fit™?", "Coliseum Fit™"), (r"^coliseum\b|^lsu coliseum\b|^we fight\b", "Coliseum"),
                 (r"^rook\b", "Rook"), (r"^apostle\b", "Apostle"), (r"^cartel\b", "Cartel"), (r"^cf(?! lite)\b(?: leather)?", "CF"), (r"^mercedes\b", "Mercedes"),
                 (r"^apex\b", "Apex"), (r"^40mm2\b", "40mm2"), (r"^50mm2\b", "50mm2"), (r"^50mm automatic\b", "50mm Automatic"), (r"^duel(?: time)?\b", "Duel"),
                 (r"^747\b", "747"), (r"^vanguard\b", "Vanguard"), (r"^(?:utah )?vanessa\b", "Vanessa"), (r"^katelynn\b", "Katelynn"),
                 (r"^commander elite\b", "Commander Elite")],
    "averitas": [(r"^the aurora$", "The Aurora", "Standard"), (r"^the aurora \(copy\)$", "The Aurora", "Caribbean")],
}

def _rockwell_label(w, model, rest):
    """'(Gunmetal/Plaid) Watch 1st Gen' -> 'Gunmetal/Plaid 1st Gen'; a listing named only 'Rook' takes its colours from its address."""
    rest = re.sub(r"\s+", " ", re.sub(r"\bwatch\b|[()™]", " ", rest, flags=re.I)).strip(" -–|:")
    if model.endswith("Forum"): rest = re.sub(r"\s+", " ", re.sub(r"\bforum(?: edition)?\b", " ", rest, flags=re.I)).strip(" -–|:")
    if rest: return rest
    drop = set(re.findall(r"\w+", model.lower())) | {"watch", "copy", "of", "the", "time", "edition", "utah", "s"}
    return " ".join(p.capitalize() for p in str(w.get("url") or "").rstrip("/").split("/")[-1].lower().split("-") if p not in drop and not p.isdigit())

def _owner_group(w):
    """(model, colourway) for a listing in SAME_WATCH, else None."""
    name = _norm(w.get("name"))
    name = re.sub(r"^" + re.escape(w["brand"].strip()) + r"\s+(?!x\b)\W*", "", name, flags=re.I)      # "UNDONE | BLOCKBUSTER", "UNDONE × SHIBUYA..."
    for pat, model, *label in SAME_WATCH.get(re.sub(r" time$", "", w["brand"].strip().lower()), []):
        if re.search(pat, name, re.I):
            rest = label[0] if label else re.sub(r"[\"“”]|\s+for her$|(?:^|\s+)automatic(?: date)?$", "", _norm(re.sub(pat, " ", name, flags=re.I)), flags=re.I)
            if w["brand"].strip().lower().startswith("rockwell"): rest = _rockwell_label(w, model, rest)
            return model, re.sub(r"\s+", " ", rest).strip(" -–|:") or "Standard"
    return None

def drop_price_codes(w):
    """A shop's product designer adds hidden options named after their price ('mczr_price_320'): not versions."""
    vs = w.get("variants") or []
    keep = [x for x in vs if not re.match(r"mczr_price", str(x.get("name") or ""), re.I)]
    if len(keep) < len(vs):
        w["variants"] = keep
        if len(keep) < 2: w["variants"] = []; w.pop("option_names", None)
    return w

def group(watches):
    """Returns (watches with colourways folded into one record each, number of products folded away)."""
    for w in watches: drop_price_codes(w); collapse_editions(w); collapse_engravings(w)
    for w in watches:                                    # one spelling per dial material, so the filter lists it once
        if isinstance(w.get("dial_mat"), str) and re.fullmatch(r"mother[- ]of[- ]pearl|mop", w["dial_mat"].strip(), re.I):
            w["dial_mat"] = "Mother-of-pearl"
    fam = collections.defaultdict(list)          # (brand, model key) -> [(watch, model, colourway)]
    by_brand = collections.defaultdict(list)     # brand -> [[watch, model, colourway]] before grouping
    alone = []
    for w in watches:
        if not w.get("brand") or not w.get("name") or w["brand"].strip().lower() in KEEP_SEPARATE:
            alone.append(w); continue
        own = _owner_group(w)
        if own:
            w["_model"], w["_colour"] = own; w["_same_watch"] = True
        if w.get("_model"):                                  # models.py knows this shop's naming
            model, desc = w["_model"], w.get("_colour") or ""
        else:
            model, desc = split_name(w["name"], w["brand"])
        if not w.get("_model") and not _meaningful(model, w["brand"]):  # the whole name is colour words ("Azure"): use it as is
            model, desc = _norm(w["name"]), ""
            if not _meaningful(model, w["brand"]):
                alone.append(w); continue
        by_brand[w["brand"].strip().lower()].append([w, model, desc])
    for brand, entries in by_brand.items():
        _absorb(entries)                                     # colour names the word lists don't know ("Camden Orange")
        # identical model names group too, even when the name says nothing about the colour: many makers list every
        # colourway under one name (Orient "AA08 Diver" x4) and tell them apart only by reference/SKU
        for w, model, desc in entries:
            fam[(brand, model_key(model, w["brand"]))].append((w, model, desc))
    out, folded = list(alone), 0
    for key, members in fam.items():
        if len(members) == 1:
            out.append(members[0][0]); continue
        for g in _split(members):
            if len(g) == 1:
                out.append(g[0][0]); continue
            out.append(_merge(g)); folded += len(g) - 1
    return out, folded

# Words that name a different watch, not a colourway: never moved from the model into the colour name
MODELISH = set("""gmt chrono chronograph diver dive divers pro professional automatic auto quartz solar manual date day
moonphase moon skeleton skeletonised skeletonized open heart worldtimer world timer alarm regulator tourbillon power reserve
mini midi small large slim thin lady ladies women womens men mens unisex jumbo xl limited edition le titanium compressor
field pilot flieger chronometer sport sports""".split())

def _beyond_brand(prefix, brand):
    """The name says more than the brand ('Zegarek Vratislavia Conceptum' is only the brand, in Polish)."""
    bw = {x for x in re.split(r"[^a-z0-9]+", (brand or "").lower()) if x}
    rest = [x for x in re.split(r"[^a-z0-9]+", prefix.lower()) if x and x not in bw and x not in ("watch", "watches", "zegarek", "montre", "uhr", "reloj", "orologio", "the", "co")]
    return bool(rest)

def _same_watch(a, b):
    """No spec says these are different watches (complications, case size, movement family and calibre agree where known)."""
    if sorted(a.get("comps") or []) != sorted(b.get("comps") or []): return False
    sa, sb = _size_key(a), _size_key(b)
    if sa is not None and sb is not None and abs(sa - sb) > 1: return False
    fa, fb = _mov_family(a), _mov_family(b)
    if fa and fb and fa != fb: return False
    ma, mb = model_key(a.get("mov_model") or ""), model_key(b.get("mov_model") or "")
    return not (ma and mb and ma != mb)

def _absorb(entries):
    """Within one brand, move the end of a model name into the colourway when a sibling shows that the shorter name
    is the model. Shops name colourways with words no list can hold: "Steel Torsk GMT 39 - Camden Orange" splits as
    model "... GMT 39 - Camden" + "Orange", while "Steel Torsk GMT 39 - Purple Meteorite" gives the real model.
    Two moves, repeated until nothing changes:
      1. a trailing " - xxx" segment of up to 3 words, when the name before it is another listing's model, or is
         shared by two or more listings ("... Pastel Series - Arctic" / "... Pastel Series - Cotton Candy");
      2. up to two trailing words (no digits, nothing in MODELISH) of a name that already had a colour peeled off,
         when the shorter name is another listing's model ("Steel Torsk-Diver Pro Polar" + White -> "Steel Torsk-Diver Pro").
    A move is made only when the specs agree with the sibling (_same_watch): a GMT or a 42 mm version stays its own watch.
    Shop-specific names from models.py (`_model`) are left alone."""
    for _ in range(3):
        changed = False
        models = collections.defaultdict(list)
        for e in entries: models[model_key(e[1])].append(e)
        def target(prefix, e):
            k = model_key(prefix)
            return next((o for o in models.get(k, []) if o is not e and _same_watch(e[0], o[0])), None) if k else None
        seg_count = collections.Counter()
        for e in entries:
            parts = SEP.split(e[1])
            if len(parts) > 1 and not e[0].get("_model"): seg_count[model_key(" - ".join(parts[:-1]))] += 1
        for e in entries:
            w, model, desc = e
            if w.get("_model"): continue
            parts = SEP.split(model)
            if (len(parts) > 1 and not e[0].get("_seg") and 1 <= len(parts[-1].split()) <= 3 and not re.search(r"\d", parts[-1])
                    and not any(x.lower().strip(",.()") in MODELISH for x in parts[-1].split())):
                prefix = " - ".join(parts[:-1])
                if _meaningful(prefix, w["brand"]) and _beyond_brand(prefix, w["brand"]) and (target(prefix, e) or (seg_count[model_key(prefix)] >= 2 and (desc or _descriptor_only(parts[-1]) or any(_is_desc(x) for x in parts[-1].split())))):
                    e[1], e[2] = prefix, f"{parts[-1]} {desc}".strip(); changed = True
                    e[0]["_seg"] = True                      # one segment per listing: "A | B – C – D" never shrinks to "A"
                    continue
            if not desc: continue
            words = model.split(" ")
            for n in (1, 2):
                tail = words[-n:]
                if len(words) - n < 2 or any(re.search(r"\d", x) or x.lower().strip(",.") in MODELISH for x in tail): break
                prefix = " ".join(words[:-n])
                if _meaningful(prefix, w["brand"]) and target(prefix, e):
                    e[1], e[2] = prefix, f"{' '.join(tail)} {desc}".strip(); changed = True
                    break
        if not changed: break
    for e in entries: e[0].pop("_seg", None)

def model_key(model, brand=""):
    """'Contemporary Semi-Skeleton' and 'Contemporary Semi Skeleton', 'Orient Kamasu' and 'Kamasu' -> one key."""
    k = re.sub(r"[\u0300-\u036f]", "", _norm(model).lower())
    for b in sorted({(brand or "").lower().strip(), (brand or "").lower().split(" ")[0]}, key=len, reverse=True):
        if b and k.startswith(b + " ") and len(k) > len(b) + 2: k = k[len(b) + 1:]
    k = re.sub(r"[-–—_/.,:;'’\"()]+", " ", k)
    return re.sub(r"\s+", " ", k).strip()

def _mov_family(w):
    """'mech' / 'quartz' / None (unknown). Uses the calibre text too, so one mislabelled 'Quartz' entry with a
    mechanical calibre doesn't split a model."""
    t = f"{w.get('mov') or ''} {w.get('mov_model') or ''}".lower()
    if re.search(r"automatic|mechanical|manual|hand[- ]?wound|self[- ]?winding", t): return "mech"
    if re.search(r"quartz|solar|eco[- ]?drive|kinetic|battery|spring drive|meca[- ]?quartz", t): return "quartz"
    return None

def _split(members):
    """Same model name -> one watch, unless the case size differs (rule from Eric) or one is mechanical and the
    other quartz. Members with no size / no movement listed join the group when there is only one to join."""
    if all(m[0].get("_same_watch") for m in members): return [members]      # the owner's word beats size and movement
    groups = collections.defaultdict(list)
    for m in members:
        groups[(_size_key(m[0]), _mov_family(m[0]))].append(m)   # quartz and mechanical are always two listings
    def fold(axis):
        for k in [k for k in groups if k[axis] is None]:
            fits = [o for o in groups if o[axis] is not None and all(o[i] == k[i] for i in range(2) if i != axis and k[i] is not None)]
            if len({o[axis] for o in fits}) == 1:
                groups[fits[0]] += groups.pop(k)
    fold(1); fold(0)
    # sizes half a millimetre apart on the same name are one case measured differently (Branch 'The Sector' 36 / 36.5 /
    # 37), unless a name states the size; a run of such steps never spans more than 1 mm
    for fam in {k[1] for k in groups}:
        keys = sorted(k for k in groups if k[1] == fam and k[0] is not None)
        run = []
        for k in keys:
            named = any(_named_size(m[0]) for m in groups[k])
            if run and not named and not run[-1][1] and k[0] - run[-1][0][0] <= 0.5 and k[0] - run[0][0][0] <= 1.0:
                groups[run[0][0]] += groups.pop(k); run.append((k, named))
            else:
                run = [(k, named)]
    out = []
    for g in groups.values(): out += [g] if g[0][0].get("_model") else _by_thickness(g)
    return out

def _by_thickness(g):
    """Same name and size but a clearly different case (thickness apart by more than 1.5 mm, e.g. Doxa's
    'Professional' on the SUB 200, 300 and 600T) is a different watch, not a colourway."""
    known = sorted((m for m in g if isinstance(m[0].get("thick"), (int, float))), key=lambda m: m[0]["thick"])
    def apart(a, b): return b - a > 1.5 and b - a > 0.15 * a        # 11.2 -> 14.2 is another case; 14 -> 16 is a measuring difference
    if len(known) < 2 or not apart(known[0][0]["thick"], known[-1][0]["thick"]): return [g]
    clusters = []
    for m in known:                                       # each step compared with the previous watch, so 10, 11, 12 stays one
        if clusters and not apart(clusters[-1][-1][0]["thick"], m[0]["thick"]): clusters[-1].append(m)
        else: clusters.append([m])
    rest = [m for m in g if not isinstance(m[0].get("thick"), (int, float))]
    max(clusters, key=len).extend(rest)                   # no thickness listed: joins the largest case
    return clusters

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

def _label(w):
    """A colourway name when the product name doesn't give one: its dial colour/material, else its reference."""
    cols = w.get("dial_color") or []
    parts = ([", ".join(cols[:2])] if isinstance(cols, list) and cols else []) + ([w["dial_mat"]] if isinstance(w.get("dial_mat"), str) and w["dial_mat"] not in ("Metal",) else [])
    ref = re.sub(r"[^A-Za-z0-9-]+", "", (w.get("url") or "").rstrip("/").split("/")[-1].split("?")[0]).upper()[:24]
    if parts: return " ".join(parts) + (f" ({ref})" if ref else "")
    return ref or "Version"

def _merge(g):
    g = _from_names(g)
    g = sorted(g, key=lambda m: _quality(m[0]), reverse=True)
    base_w, model, _ = g[0]
    base = dict(base_w)
    base["name"] = model
    variants, seen = [], set()
    for w, _, desc in g:
        desc = desc or _label(w)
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
    if all(m[0].get("_same_watch") for m in g):          # dial colours sold only as options of one listing (The Slim in blue)
        have = {v["name"].lower() for v in variants}
        for w, _, _ in g:
            for o in w.get("variants") or []:
                n = _norm(o.get("name"))
                if n.lower() in have or not from_name(n).get("dial_color") or re.search(r"strap|leather|bracelet|rubber|nato", n, re.I): continue
                have.add(n.lower())
                variants.append({k: val for k, val in {"name": n, "s": slug(n), "url": w.get("url"), "image": o.get("image"), "image_url": o.get("image_url"),
                                 "price": o.get("price"), "available": o.get("available"), "x": from_name(n)}.items() if val is not None})
    names = collections.Counter(v["name"] for v in variants)
    for v in variants:                                   # same colourway name twice: tell them apart by what differs
        if names[v["name"]] > 1:
            val = lambda x: ", ".join(map(str, x)) if isinstance(x, list) else str(x)
            diff = [val(v.get("x", {}).get(k)) for k in ("strap", "mat", "bezel", "dial_color", "mov_model", "thick")
                    if v.get("x", {}).get(k) not in (None, "", []) and val(v.get("x", {}).get(k)) not in v["name"]]
            if diff: v["name"] = f'{v["name"]} ({", ".join(diff[:2])})'
    base["variants"] = variants
    base["option_names"] = ["Colourway"]
    aka = [v["id"] for v in variants[1:] if v.get("id")]
    for w, _, _ in g:                                    # ids of duplicate listings merged earlier (quality.dedupe)
        aka += [i for i in w.get("aka") or [] if i not in aka and i != base.get("id")]
    base["aka"] = aka
    base["_orig"] = [(w.get("listing_title") or w.get("name"), v["s"]) for (w, _, _), v in zip(g, variants)]   # build-only: old page URLs -> redirects
    prices = [v["price"] for v in variants if v.get("price") is not None]
    if prices: base["price"] = variants[0].get("price", min(prices))
    base["available"] = any(v.get("available") is not False for v in variants)
    return base
