"""Data quality: fix what can be fixed safely, flag the rest. Runs on every build, for every brand.

The goal is that a class of problem found once (on one brand) is caught on every brand from then on, without a
per-brand rule. Three parts:

1. clean(w)     raw scraped record -> tidy product name, with the shop's own listing title kept in `listing_title`.
                Removes HTML, sale/stock/warehouse wording ("★Flash Sale★", "U.S. Warehouse -", "SOLD OUT",
                "[PRE-ORDER ONLY: Ships by 1/15]"), and notes listings that aren't a new catalogue watch
                (pre-owned, blind box, bundles of several watches, "making up the difference") in `_hold`.
2. reconcile(w) specs that contradict the product's own name are corrected, most specific evidence first:
                - movement type vs a calibre named in the title or the movement field (NH35 is never quartz)
                - movement type vs "Automatic"/"Quartz"/"Mechanical" in the title
                - case diameter vs a single "NNmm" in the title (a "36mm" watch listed at 46 mm). The title ALWAYS wins,
                  even by 0.1 mm (title "40mm", listing "41mm" -> 40): the admin's standing rule
                Every change is logged in `_fixes` and appears in the quality report.
3. dedupe(ws)   the same product listed more than once in one shop (regional warehouse, sale, sample or pre-owned
                copies of a catalogue watch): one watch kept, the other ids kept in `aka` so corrections and compare
                lists still find it. Plain listings sharing a name or reference are colourways, left to variants.py.

audit.py reports whatever is still inconsistent after these fixes.
"""
import collections, html, re
import specs_ext

# ---------------------------------------------------------------------------------------------- 1. names
STATUS = (r"not for sale|flash[- ]?sale|black[- ]?friday|cyber[- ]?monday|hot[- ]?sale|on[- ]?sale|sale(?:\s*#?\d+)?|sale ended|"
          r"new(?:[- ]?arrivals?)?|pre[- ]?orders?(?:\s*only)?(?::?\s*ships?\s*(?:by|in)\b.*)?|"
          r"ships?\s*(?:by|in)\b.*|in[- ]stock|back in stock|restock(?:ed)?|sold[- ]?out|last one|"
          r"not ava?i?lable(?: anymore)?|limited time|clearance sale|special offer|best[- ]?seller|hot|deal|"
          r"free shipping|\d+\s*% off|christmas sale|holiday sale|gift|distributor portal")
WAREHOUSE = r"(?:[A-Z][\w.]*\.?\s*){0,2}warehouse"                     # 'U.S. Warehouse', 'India Warehouse', 'AU Warehouse'
CONDITION = r"pre[- ]?owned(?:\s*:\s*\w+)?|refurbished|used(?: sample)?|(?:used )?sample(?: stock)?|like new|nearly new|open box|blind box|ex[- ]?demo"
WRAP = "★☆🔥⚡✨💥🎁🎄❄️⭐"
_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿️⭐" + WRAP + "]")
_TAG = re.compile(r"<\s*br\s*/?\s*>|</?\s*(?:span|inline|font|div|p|b|i|u|em|strong|small|sup|sub|a|h\d)\b[^>]{0,200}>", re.I)
_BRACKETS = {"<": ">", "[": "]", "(": ")", "【": "】", "〖": "〗", "{": "}", "（": "）"}
_STATUS_ONLY = re.compile(rf"^\s*(?:(?:{STATUS}|{WAREHOUSE}|{CONDITION})[\s,:/&+-]*)+$", re.I)
_WRAPPED = re.compile(rf"[{WRAP}]+\s*([^{WRAP}]{{1,40}}?)\s*[{WRAP}]+")     # ★Flash Sale★  🔥BLACK FRIDAY🔥
_LEAD_WAREHOUSE = re.compile(rf"^\s*{WAREHOUSE}\s*[-–—:|]*\s*", re.I)
_SEP = re.compile(r"\s+[-–—|]\s+|\s*\|\s*|\s*/\s+")

# listings that are not one new watch from the maker's catalogue
NOT_CATALOGUE = [
    (re.compile(r"pre[- ]?owned|refurbished|\bused(?:\s+sample)?\s*\)?$|\(used\)|[-–]\s*used\b|\bused\s*[:,]\s*(?:excellent|good|like new)|"
                r"open box|ex[- ]?demo|\bsample\b|nearly new|like new", re.I), "Pre-owned, refurbished or sample listing"),
    (re.compile(r"blind box|mystery (?:pair|box|bundle|watch)|surprise", re.I), "Mystery box listing"),
    (re.compile(r"(?<![\w-])(?:two|three|four|five|six|\d)\s+(?:\w+\s+){0,2}watches\b|\bpair box\b|\bwatch set\b|\bcouple(?:s)? watch|"
                r"\bwholesale\b|\bpackage \(\d+\s*pcs\)", re.I), "Bundle of several watches"),
    (re.compile(r"making up the difference|price difference|custom logo on|customi[sz]ed (?:company|logo)|logo print|business gifts|"
                r"holiday shopping|not for sale|personali[sz]ed watch|\bapplies to\b|replacement (?:crystal|glass)|crystal glass|"
                r"^\s*(?:product comparison|compare products?|shopping cart|wish ?list|search results?)\s*$", re.I), "Not a catalogue watch (service, custom order, part or fee)"),
]

def _strip_html(s):
    s = _TAG.sub(lambda m: " - " if m.group(0).lower().replace(" ", "").startswith("<br") else " ", s)
    return html.unescape(s)

def _lead_bracket(s):
    """('<Blind box>', rest) when the name starts with a bracketed segment, else (None, s)."""
    s = s.lstrip()
    close = _BRACKETS.get(s[:1])
    if not close: return None, s
    j = s.find(close, 1)
    if j <= 0 or j > 60: return None, s
    return s[1:j].strip(), s[j + 1:].strip()

def _tidy(s):
    s = re.sub(r"\s+", " ", s).strip(" -–—|:,")
    s = re.sub(r"\(\s*\)|\[\s*\]", "", s)
    return re.sub(r"\s+", " ", s).strip(" -–—|:,")

def clean_name(name):
    """(clean name, set of notes). Notes: 'html', 'promo', 'warehouse', 'condition'."""
    raw = name or ""
    notes, s = set(), raw
    if _TAG.search(s) or "&" in s and html.unescape(s) != s: notes.add("html")
    s = _strip_html(s)
    def wrapped(m):                                          # '★Flash Sale★', '★India Pre-Owned★', '🔥BLACK FRIDAY🔥'
        inner = m.group(1)
        if re.search(CONDITION, inner, re.I): notes.add("condition"); return " "
        if _STATUS_ONLY.match(inner) or re.search(rf"\b(?:{STATUS})\b|{WAREHOUSE}", inner, re.I): notes.add("promo"); return " "
        return f" {inner} "
    s = _WRAPPED.sub(wrapped, s)
    s = _EMOJI.sub(" ", s)
    moved = []
    for _ in range(4):                                       # several leading labels: '<Blind box> Pre-owned ...'
        inner, rest = _lead_bracket(s)
        if inner is not None:
            if _STATUS_ONLY.match(inner): notes.add("promo")
            elif re.search(CONDITION, inner, re.I): notes.add("condition")
            else: moved.append(inner)                        # '<Sterile Version>', '【Limited Edition】' -> end of name
            s = rest; continue
        m = _LEAD_WAREHOUSE.match(s)
        if m: notes.add("warehouse"); s = s[m.end():]; continue
        m = re.match(r"\s*(?:on sale(?: now)?|sale|new|hot)\s*!+\s*|\s*on sale now\s+", s, re.I)
        if m: notes.add("promo"); s = s[m.end():]; continue
        m = re.match(rf"\s*({CONDITION})\s+", s, re.I)
        if m: notes.add("condition"); s = s[m.end():]; continue
        break
    # trailing status: 'Polar PRE-ORDER', '... - RED & GRAY IN STOCK - WHITE PRE-ORDER', '(SOLD OUT)'
    for _ in range(4):
        m = re.search(r"\s*[\(\[]([^\(\)\[\]]{1,50})[\)\]]\s*$", s)
        if m and _STATUS_ONLY.match(m.group(1)):
            notes.add("condition" if re.search(CONDITION, m.group(1), re.I) else "promo"); s = s[:m.start()]; continue
        parts = _SEP.split(s)
        if len(parts) > 1 and _STATUS_ONLY.match(parts[-1]):
            notes.add("condition" if re.search(CONDITION, parts[-1], re.I) else "promo"); s = s[:s.rfind(parts[-1])]; s = _tidy(s); continue
        m = re.search(r"[\s\-–]+ships?\s+(?:by|in)\b.*$", s, re.I)
        if m and m.start() > 3: notes.add("promo"); s = s[:m.start()]; continue
        m = re.search(r"\s+(?:sample|used|refurbished|pre[- ]?owned)\s*$", s, re.I)
        if m: notes.add("condition"); s = s[:m.start()]; continue
        m = re.search(rf"\s+(?:{STATUS})\s*$", s, re.I)
        if m and re.search(r"pre[- ]?order|sold[- ]?out|in[- ]stock|sale|new arrival", m.group(0), re.I) and len(s) - len(m.group(0)) > 3:
            notes.add("promo"); s = s[:m.start()]; continue
        break
    s2 = re.sub(r"\s*\b(?:new arrival|flash sale|black friday|pre[- ]?orders?|in[- ]stock|back in stock|sold[- ]?out)\b\s*", " ", s, flags=re.I)
    if s2 != s: notes.add("promo"); s = s2
    s2 = re.sub(r"\s*\b(?:pre[- ]?owned|refurbished|like new|sample stock)\b\s*", " ", s, flags=re.I)
    if s2 != s: notes.add("condition"); s = s2   # 'SD1952V New Arrival Ceramic...'
    s = _tidy(s)
    if moved: s = f"{s} ({', '.join(_tidy(x) for x in moved)})"
    if s == _tidy(raw): notes.discard("promo")
    return (s or _tidy(_strip_html(raw))), notes

def hold_reason(name, notes=()):
    """Why a listing is not a new catalogue watch, or None."""
    for pat, why in NOT_CATALOGUE:
        if pat.search(name or ""): return why
    if "condition" in notes: return NOT_CATALOGUE[0][1]
    return None

COPY_NOTES = {"promo", "warehouse", "condition"}       # a listing with these is a copy of a catalogue product

def _bare(s):
    s = re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()
    return re.sub(r"\s+(?:watch(?:es)?|co|company|and co)$", "", s).strip()

def name_from_url(url):
    """'.../watches/guilloche/guilloche-arabic-42/' -> 'Guilloche Arabic 42'; 'sarek-midnight-blue-2' -> 'Sarek Midnight Blue'.
    Shopify adds '-2', '-3' to repeated handles: that suffix is dropped."""
    m = re.match(r"https?://[^/]+(/[^?#]*)", url or "")
    if not m: return None
    seg = [x for x in m.group(1).split("/") if x]
    if not seg: return None
    h = re.sub(r"\.(?:html?|php|aspx?)$", "", seg[-1], flags=re.I)
    h = re.sub(r"(?<=[a-z])-[2-9]$", "", h, flags=re.I)
    words = [x for x in re.split(r"[-_+]+", h) if x]
    if not words or not any(re.search(r"[a-z]{2}", x, re.I) for x in words): return None
    return " ".join(x.upper() if re.search(r"\d", x) and re.search(r"[a-z]", x, re.I) else x.capitalize() for x in words)

# Applied by build_site once colourways are grouped (grouping and de-duplication still see the full name).
# The brand is shown beside every watch name (cards, tables, page headings), so a product name that starts with it repeats it:
# 'ADDIESDIVE 41mm Sports Quartz Watch' under the brand Addiesdive. Some shops use a second spelling of the brand as a line name.
BRAND_NAME_EXTRA = {"Addiesdive": ["Addiesdive", "Addiesive", "Addieskin", "Addies"]}   # spellings and sub-lines used by the shop
_BRAND_SUFFIX = re.compile(r"\s+(watch(es)?(\s+(co\.?|company|ltd\.?))?|timepieces|orologiai)$", re.I)
_BRAND_SEP = " \t-–—:|·.,/_"

def brand_forms(brand):
    b = re.sub(r"\s+", " ", (brand or "").strip())
    forms = {b, _BRAND_SUFFIX.sub("", b)} | set(BRAND_NAME_EXTRA.get(b, []))
    return sorted((f for f in forms if len(f) >= 3), key=len, reverse=True)

def strip_brand(name, brand):
    """The product name without a leading brand: 'Glycine Men's Lagunare 42mm' -> "Men's Lagunare 42mm".
    Left alone when nothing meaningful would remain, or the brand is part of a collaboration ('Timex x Jacquie Aiche')."""
    n = re.sub(r"\s+", " ", (name or "").strip())
    for f in brand_forms(brand):
        pat = r"[\W_]*" + r"[\s\-_]*".join(re.escape(t) for t in re.split(r"[\s\-_]+", f)) + r"(?:[®™℠]+|(?=$|[\s\-–—:|·.,/_]))"
        m = re.match(pat, n, re.I)
        if not m: continue
        rest = n[m.end():].lstrip(_BRAND_SEP)
        if len(rest) < 3 or re.match(r"x\s", rest, re.I) or not re.search(r"[A-Za-z0-9]", rest): return n
        if re.match(r"[A-Za-z]{1,2}(\s|$)", rest): return n          # 'Slow Mo 17': the brand's own model name starts with it
        return rest[0].upper() + rest[1:] if rest[0].islower() else rest
    return n

def strip_brand_anywhere(name, brand):
    """Brands whose shop puts the name in the middle of titles too ('EarlyBird ADDIESDIVE 37mm ...') lose it there as well."""
    if brand not in BRAND_NAME_EXTRA: return name
    pat = r"\b(?:" + "|".join(re.escape(x) for x in BRAND_NAME_EXTRA[brand]) + r")[®™℠]*\s*"
    out = re.sub(pat, "", name or "", flags=re.I)
    return re.sub(r"\s+", " ", out).strip(_BRAND_SEP) or name

_STUFF = re.compile(r"\s+(?:men'?s?|man|male|women'?s?|ladies|unisex|luxury|fashion(?:able)?|mechanical|automatic|wristwatch(?:es)?|watch(?:es)?|"
                    r"sapphire|sunburst|sports?|business|diver|waterproof|stainless|dress|retro|new)\b.*$", re.I)
_CODE = re.compile(r"\b([A-Z]{1,4}-?\d{2,4}(?:-[A-Z0-9]{1,5})?)\b")
_SIZE = re.compile(r"\b(\d{2}(?:\.\d)?)\s?mm\b", re.I)

def shorten_stuffed(name, brand=""):
    """Marketplace-style titles ('Proxima PX1747 39mm Men Mechanical Watches C3 BGW9 Sunburst Dial ... 10Bar Waterproof') become the model:
    the product code and size when there is one, else the words before the first keyword. Only names over 70 characters are touched."""
    if len(name) <= 70: return name
    n = re.sub(r"^(?:(?:19|20)\d\d\s+)?(?:new\s+)?", "", strip_brand_anywhere(name, brand) if brand else name, flags=re.I).strip(" -–:,")
    m = _CODE.search(n[:40])
    if m:
        z = _SIZE.search(n)
        return f"{m.group(1)} {z.group(1)}mm" if z else m.group(1)
    cut = _STUFF.sub("", n).strip(" -–:,")
    if len(cut) < 4: cut = n
    if len(cut) > 50: cut = cut[:50].rsplit(" ", 1)[0]
    if brand and _bare(cut) == _bare(brand): return name      # 'Piaget Automatic White Gold ... G0A49006' must not shrink to 'Piaget'
    return cut

def shorten(w):
    """Shorten a keyword-stuffed name in place (run after the maker-specific naming rules)."""
    short = shorten_stuffed(w.get("name") or "", w.get("brand") or "")
    if short != w.get("name") and len(short) >= 3:
        w.setdefault("listing_title", w["name"])
        w.setdefault("_fixes", []).append(("name", w["name"], short, "keyword-stuffed title shortened to the model"))
        w["name"] = short

def clean(w):
    """Tidy the product name in place. The shop's own title stays in `listing_title` when it differs.
    A name that is only the brand ('Tourby Watches', 'GoS watches': the shop's page title, not the product's) is
    replaced by the product's address ('guilloche-arabic-42' -> 'Guilloche Arabic 42')."""
    raw = w.get("listing_title") or w.get("name") or ""
    if raw and w.get("brand") and _bare(raw) and _bare(raw) == _bare(w["brand"]):
        better = name_from_url(w.get("url"))
        if better and _bare(better) != _bare(w["brand"]):
            w["listing_title"] = raw; w["name"] = better
            w.setdefault("_fixes", []).append(("name", raw, better, "the shop gave only the brand as the name; taken from the product address"))
            raw = better
    name, notes = clean_name(raw)
    hold = hold_reason(raw, notes)
    if hold: w["_hold"] = hold
    if notes & COPY_NOTES: w["_copy"] = sorted(notes & COPY_NOTES)
    if name != raw:
        w["listing_title"] = raw
        w["name"] = name
        w.setdefault("_fixes", []).append(("name", raw, name, "sale, stock or warehouse wording removed from the product name"))
    for v in w.get("variants") or []:
        if v.get("name"):
            v["name"] = clean_name(v["name"])[0]
    return w

# ---------------------------------------------------------------------------------------------- 2. specs
MECH, QUARTZ = "mech", "quartz"
FAMILY = {"Automatic": MECH, "Manual": MECH, "Quartz": QUARTZ, "Meca-quartz": QUARTZ, "Solar": QUARTZ, "Kinetic": QUARTZ,
          "Spring Drive": MECH}
# calibres beyond specs_ext.CALIBRES that cheap and homage brands name in titles. (pattern, movement type)
EXTRA_CALIBRES = [
    (r"\bST\s?(?:16|18|2[0-9])\d{2}\b", "Automatic"),             # Seagull ST2130, ST1612, ST2555
    (r"\bST\s?(?:17|19|36)\d{2}\b", "Manual"),                     # Seagull ST1901 chronograph, ST3600 (6497 clone)
    (r"\bPT\s?5000\b|\bSW\s?\d{3}\b|\bSellita\b", "Automatic"),
    (r"\bTY\s?27\d\d\b|\bDG\s?2813\b|\bNH\d{2}A?\b|\b4R\d\d\b|\b6R\d\d\b", "Automatic"),
    (r"\bVK6\d\b|\bmeca[- ]?quartz\b", "Meca-quartz"),
    (r"\bVH3\d\b|\bronda\b(?!\s*R\s?1\d\d)|\bETA\s?(?:F0\d|9\d{2}|2\d{2}\.\d{3})|eco[- ]?drive", "Quartz"),
]
# codes that are also used as model names or references ('OVD VX04', 'Audaz ADZ-2045'): trusted only next to the maker's name
WEAK_CALIBRES = [
    (r"\b(?:VD|PC|VX|YM)\d{2}\b|\b[0O]S\s?[1-6]\d\b|\b(?:Super\s?)?20[34]5\b|\b21[01]5\b|\b1L\d\d\b|\bGL\d\d\b|\bFS\d\d\b|\bJS\d\d\b|\b6P\d\d\b", "Quartz"),
]
MAKER = re.compile(r"seiko|miyota|citizen|epson|hattori|\btmi\b|super\s?20[34]5|movement|quartz|caliber|calibre", re.I)

_WORDS = [  # movement words in a product name, strongest first
    (re.compile(r"\bmeca[- ]?quartz\b", re.I), "Meca-quartz"),
    (re.compile(r"\bsolar[- ](?:powered|quartz|movement|charging|drive)\b|\btough solar\b|eco[- ]?drive", re.I), "Solar"),
    (re.compile(r"\bautomatic\b|\bself[- ]?winding\b|\bauto\b", re.I), "Automatic"),
    (re.compile(r"\bhand[- ]?w(?:ou|i)nd(?:ing)?\b|\bmanual[- ]?wind", re.I), "Manual"),
    (re.compile(r"\bmechanical\b", re.I), "Mechanical"),
    (re.compile(r"\bquartz\b", re.I), "Quartz"),
]

def calibre_types(text):
    """Movement types of every calibre named in text: [('NH35', 'Automatic'), ('8215', 'Automatic')]. A number inside a
    longer code ('ADZ-2045-05') is not a calibre."""
    out, seen = [], []
    t = text or ""
    def inside_code(m):
        a, b = m.start(), m.end()
        return (a >= 2 and t[a - 1] == "-" and t[a - 2].isalnum()) or (b + 1 < len(t) and t[b] == "-" and t[b + 1].isalnum())
    def add(m, typ):
        if inside_code(m) or any(a < m.end() and m.start() < b for a, b in seen): return
        seen.append(m.span()); out.append((m.group(0).strip(), typ))
    for pat, spec in specs_ext.CALIBRES:
        if spec.get("mov"):
            for m in re.finditer(pat, t, re.I): add(m, spec["mov"])
    rules = EXTRA_CALIBRES + (WEAK_CALIBRES if MAKER.search(t) else [])
    for pat, typ in rules:
        for m in re.finditer(pat, t, re.I): add(m, typ)
    return out

def _one_family(types):
    fams = {FAMILY[t] for t in types if t in FAMILY}
    return fams.pop() if len(fams) == 1 else None

def _pick_type(types):
    """One movement type from several of one family (NH35/8215 -> Automatic)."""
    c = collections.Counter(t for t in types if t != "Mechanical")
    return c.most_common(1)[0][0] if c else None

def movement_evidence(w):
    """(movement type the product's own name and calibre say, why) or (None, None). Title calibres win over the
    movement field, which wins over plain words in the title."""
    name = w.get("name") or ""
    tcal, fcal = calibre_types(name), calibre_types(w.get("mov_model") or "")
    tf, ff = _one_family([t for _, t in tcal]), _one_family([t for _, t in fcal])
    if tcal and fcal and tf != ff:                           # name and movement field disagree: the name wins only when
        words = {FAMILY.get(t) for pat, t in _WORDS if pat.search(name)} - {None}    # its own words back its calibre
        if not (tf and words == {tf}): return None, None
    if tcal and tf:
        return _pick_type([t for _, t in tcal]), "calibre " + "/".join(dict.fromkeys(c for c, _ in tcal)) + " in the product name"
    if fcal and ff:
        return _pick_type([t for _, t in fcal]), "calibre " + "/".join(dict.fromkeys(c for c, _ in fcal)) + " in the movement field"
    words = [typ for pat, typ in _WORDS if pat.search(name)]
    if words:
        fams = {FAMILY.get(t, MECH if t == "Mechanical" else None) for t in words}
        if len(fams) == 1:
            return (_pick_type(words) or "Mechanical"), "'" + words[0].lower() + "' in the product name"
    return None, None

INCOMPATIBLE = {MECH: ("battery",), QUARTZ: ("freq", "pr", "hand_wind", "jewels")}

def _set_mov(w, new, why):
    old = w.get("mov")
    fam = MECH if new == "Mechanical" else FAMILY.get(new)
    if new == "Mechanical":                                  # mechanical, but which kind isn't stated
        if FAMILY.get(old) == MECH: return
        new = None
    w["mov"] = new
    for k in INCOMPATIBLE.get(fam, ()):
        if w.get(k) not in (None, "", []): w[k] = None
    if w.get("na"):                                          # N/A marks that belonged to the old movement type
        w["na"] = [k for k in w["na"] if k not in INCOMPATIBLE.get(MECH if fam == QUARTZ else QUARTZ, ())] if fam else w["na"]
    w.setdefault("_fixes", []).append(("mov", old, new, why))
    specs_ext.derive_na(w)                                   # N/A marks that fit the new movement type

def _title_calibre(name):
    """The one calibre a title names (not 'NH35/8215'), as specs_ext would store it."""
    hits = list(re.finditer(specs_ext.NAME_CALIBRE + r"|\bST\s?\d{4}\b|\b(?:Miyota\s?)?(?:82\d5|9015|90S5)\b", name or "", re.I))
    found = {m.group(0).upper().replace(" ", "") for m in hits}
    either = any("/" in (name or "")[max(0, m.start() - 1):m.end() + 1] for m in hits)
    return found.pop() if len(found) == 1 and not either else None

SIZE_IN_NAME = re.compile(r"(?<![\d.])(\d{2}(?:[.,]\d{1,2})?)\s?mm\b(?!\s*(?:strap|band|bracelet|lugs?|wide|width|thick))", re.I)
LUG_BEFORE = re.compile(r"(?:lugs?|strap|band|bracelet|thick(?:ness)?|height|l2l|lug[- ]to[- ]lug)\W{0,3}$", re.I)

STRAP_WORDS_NEAR = re.compile(r"\b(?:leather|strap|band|bracelet|nato|rubber|canvas|calf|suede|silicone|nylon|lugs?)\b", re.I)

def size_in_name(name):
    """The one case diameter a product name states, or None (none, several, a rectangle 'W x H mm', or not a case size)."""
    n = name or ""
    if re.search(r"\d\s*(?:mm)?\s*[x×*]\s*\d", n, re.I): return None
    vals = set()
    for m in SIZE_IN_NAME.finditer(n):
        if LUG_BEFORE.search(n[max(0, m.start() - 14):m.start()]): continue
        v = float(m.group(1).replace(",", "."))
        if v <= 26 and STRAP_WORDS_NEAR.search(n[max(0, m.start() - 30): m.end() + 30]): continue   # "Saffiano Calf Leather - Blue (18mm)": a strap width
        if 18 <= v <= 60: vals.add(v)
    return vals.pop() if len(vals) == 1 else None

def clear_misreads(w):
    """A value that is physically impossible is a misread, and unknown is more honest than wrong (the three-state rule).
    - case size equal to the lug width with a lug-to-lug far larger ("40 mm diameter. 20 mm lug width ..." read as 20): the
      lug width was taken for the diameter. Blank, so the next scrape (or the title) fills the real one.
    - thickness above 28 mm or not below the case size (a page's other number read as thickness).
    - water resistance of 0 (Kobold, MONTA, KENTEX: 33 listings) is unknown, never a rating."""
    s, lug, l2l, th = (w.get(k) if isinstance(w.get(k), (int, float)) and not isinstance(w.get(k), bool) else None for k in ("size", "lug", "l2l", "thick"))
    if s and lug and s == lug and (l2l is None or l2l >= 1.5 * s) and not w.get("case_width"):
        w["size"] = None; w.setdefault("_fixes", []).append(("size", s, None, f"case size {s:g} mm is the lug width, not the diameter"))
    elif s and s < 26 and l2l and l2l >= 1.8 * s and not w.get("case_width"):
        w["size"] = None; w.setdefault("_fixes", []).append(("size", s, None, f"case size {s:g} mm against a {l2l:g} mm lug-to-lug is a misread"))
    wr = w.get("wr")
    if isinstance(wr, (int, float)) and not isinstance(wr, bool) and wr <= 0:       # no shop rates a watch at 0 m: a missed number, not a rating
        w["wr"] = None; w.setdefault("_fixes", []).append(("wr", wr, None, "water resistance 0 is a misread, not a rating"))
    if th and (th > 28 or (s and th >= s) or (lug and th == lug and th >= 16)):      # thickness equal to the lug width (5280 Antero: 20.0 on 8 colourways)
        w["thick"] = None; w.setdefault("_fixes", []).append(("thick", th, None, f"thickness {th:g} mm is impossible"))
    return w

def reconcile(w):
    """Correct specs that contradict the product's own name. Returns w (changed in place)."""
    name = w.get("name") or ""
    # calibre: the title's own calibre beats a different one on the page (page text is often shop-wide)
    tc = _title_calibre(name)
    mm = w.get("mov_model")
    if tc and mm and tc.lower().replace(" ", "") not in mm.lower().replace(" ", "") and calibre_types(mm):
        w.setdefault("_fixes", []).append(("mov_model", mm, tc, "calibre in the product name"))
        w["mov_model"] = tc
        for k in ("mov_maker", "freq", "pr", "hand_wind", "jewels"): w.pop(k, None)
    # movement type
    want, why = movement_evidence(w)
    if want and why.endswith("in the product name") and w.get("mov_model"):
        fcal = calibre_types(w["mov_model"])                 # the page's calibre is of the other family: the name's replaces it
        if fcal and _one_family([t for _, t in fcal]) not in (None, FAMILY.get(want)):
            tc = "/".join(dict.fromkeys(c for c, _ in calibre_types(name)))
            w.setdefault("_fixes", []).append(("mov_model", w["mov_model"], tc, why))
            w["mov_model"] = tc
            for k in ("mov_maker", "freq", "pr", "hand_wind", "jewels"): w.pop(k, None)
    have = w.get("mov")
    if want and have and FAMILY.get(have) and FAMILY.get(want, MECH if want == "Mechanical" else None) != FAMILY[have]:
        _set_mov(w, want, why)
    elif want and not have and want != "Mechanical":
        w["mov"] = want
        w.setdefault("_fixes", []).append(("mov", None, want, why))
    clear_misreads(w)
    # case diameter
    t = size_in_name(name)
    s = w.get("size")
    if t is not None:
        if not isinstance(s, (int, float)):
            if t < 26: return w                                  # '20 mm', '22mm' on its own is usually a strap width
            w["size"] = t; w.setdefault("_fixes", []).append(("size", s, t, "case size in the product name"))
        elif abs(s - t) > 0.05:                                  # any mismatch: the title always wins (Eric's rule, 15 Dec 2026)
            w["size"] = t; w.setdefault("_fixes", []).append(("size", s, t, "case size in the product name"))
    return w


# ---------------------------------------------------------------------------------------------- 2b. prices
PLACEHOLDER_USD = 500000          # no catalogue watch lists above this; shops use 999999 / 9999999 for "sold out" or "ask"
TLD_CURRENCY = {"uk": "GBP", "au": "AUD", "de": "EUR", "fr": "EUR", "it": "EUR", "es": "EUR", "nl": "EUR", "ch": "CHF",
                "se": "SEK", "dk": "DKK", "pl": "PLN", "ca": "CAD", "nz": "NZD", "jp": "JPY"}

def _tld(url):
    m = re.match(r"https?://([^/:?#]+)", url or "")
    return m.group(1).rsplit(".", 1)[-1].lower() if m else ""

_DEPOSIT = re.compile(r"reserv|deposit|pre-?order|hold", re.I)

def fix_reservation(w):
    """A shop that sells a small reservation deposit as the product's price ("$18 to reserve", full price $600 on claim)
    lists the deposit in the feed. When one option is a reservation/deposit and another costs 3x or more (or is named
    "full price"), the watch's price is the full price and the deposit is kept as `deposit`. Glatt Watches: $600, $18 to reserve."""
    vs = w.get("variants") or []
    dep = [v for v in vs if _DEPOSIT.search(v.get("name") or "") and isinstance(v.get("price"), (int, float)) and v["price"] > 0]
    if not dep: return w
    d = min(v["price"] for v in dep)
    full = [v for v in vs if v not in dep and isinstance(v.get("price"), (int, float)) and v["price"] >= 3 * d]
    if not full: return w
    top = max(v["price"] for v in full)
    if w.get("price") != top:
        w.setdefault("_fixes", []).append(("price", w.get("price"), top, f"price was the {d:g} reservation deposit, the full price is {top:g}"))
    w["price"] = top; w["deposit"] = d
    w["variants"] = [v for v in vs if v not in dep]
    return w

def fix_price(w):
    """Price and currency that cannot be right are corrected or cleared (a missing price is honest, a wrong one is not).
    - a price with no currency on a shop whose domain names one (.co.uk, .com.au, .de): that currency
    - a placeholder price (999999, 9999999, 1,000,000 ...): no price
    - a colourway priced absurdly against the watch's other colourways (a currency-conversion slip): that price removed"""
    import review
    fx = review.FX
    if w.get("price") not in (None, 0) and not w.get("currency") and _tld(w.get("url")) in TLD_CURRENCY:
        w["currency"] = TLD_CURRENCY[_tld(w["url"])]
        w.setdefault("_fixes", []).append(("currency", None, w["currency"], f"price had no currency; the shop's .{_tld(w['url'])} domain implies it"))
    rate = fx.get((w.get("currency") or "USD").upper(), 1)
    def absurd(p): return isinstance(p, (int, float)) and p * rate >= PLACEHOLDER_USD
    if absurd(w.get("price")):
        w.setdefault("_fixes", []).append(("price", w["price"], None, "placeholder price removed"))
        w["price"] = None
    vs = w.get("variants") or []
    for v in vs:
        if absurd(v.get("price")): v["price"] = None
    ps = sorted(v["price"] for v in vs if isinstance(v.get("price"), (int, float)) and v["price"] > 0)
    if len(ps) >= 3:
        med = ps[len(ps) // 2]
        for v in vs:
            p = v.get("price")
            if isinstance(p, (int, float)) and p > 40 * med:
                w.setdefault("_fixes", []).append(("price", p, None, f"colourway price {p:g} is over 40x the others' median ({med:g})"))
                v["price"] = None
    return w

# ---------------------------------------------------------------------------------------------- 3. duplicates
_REF = re.compile(r"(?<![\w-])([A-Z]{1,5}-?[A-Z]?\d[A-Z0-9]*(?:[-./][A-Z0-9]+)*|\d{3,}[A-Z]{1,4}[A-Z0-9]*)(?![\w-])")
_NOT_REF = re.compile(r"^(?:\d+(?:MM|M|ATM|BAR|H|PCS|PC|K|L|G|S|C|ND|TH|ST|RD)|316L|904L|BGW9|C[13]|X\d|V\d|MK\d|GEN\d|\d{4}|"
                      r"[A-Z]{2,4}\d{1,2}|[A-Z]\d)$")

def refs_in(name):
    """Reference-like codes in a product name, most likely last: 'AD2066', 'AW25901', 'SPB143J1', 'MY-H9'."""
    out = []
    for m in _REF.finditer(name or ""):
        tok = m.group(1).strip("./-")
        if len(tok) < 4 or _NOT_REF.match(tok) or calibre_types(tok): continue
        if not re.search(r"\d", tok) or not re.search(r"[A-Z]", tok): continue
        out.append(tok)
    return out

def _ref(w, banned=()):
    rs = [r for r in refs_in(w.get("name")) if r not in banned]
    return rs[-1] if rs else None

def _key_name(n):
    return re.sub(r"[^a-z0-9]+", " ", (n or "").lower()).strip()

def _rank(w):
    """Which copy of a duplicated listing to keep: US/USD first, then no sale or warehouse label, photo, specs, colourways."""
    usd = (w.get("currency") or "USD").upper() == "USD"
    label = bool(w.get("_copy"))
    specs = sum(1 for k in ("size", "thick", "l2l", "lug", "mat", "mov", "mov_model", "wr", "crystal") if w.get(k) not in (None, "", []))
    return (bool(w.get("us_verified")) or usd, not label, bool(w.get("image") or w.get("image_url")), specs,
            len(w.get("variants") or []), w.get("available") is not False, -len(w.get("url") or ""))

def dedupe(watches):
    """(watches, removed): one record per product per shop. Same brand and the same tidy name, or the same reference
    code, with no conflicting case size or movement, is one product listed twice."""
    by_brand = collections.defaultdict(list)
    out, removed = [], []
    for w in watches:                                    # held listings never stand for a product; a pre-owned or sample
        if w.get("_hold") and "condition" not in (w.get("_copy") or []): out.append(w)   # copy may fold into the new one
        else: by_brand[w.get("brand")].append(w)
    for brand, ws in by_brand.items():
        # a 'reference' shared by several different models isn't a reference (a lume or steel code, a collection tag)
        models = collections.defaultdict(set)
        for w in ws:
            for r in refs_in(w.get("name")): models[r].add(_key_name(re.sub(re.escape(r), "", w.get("name") or "")))
        banned = {r for r, ms in models.items() if len(ms) > 3}
        parent = list(range(len(ws)))
        def find(i):
            while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
            return i
        def compatible(a, b):
            sa, sb = a.get("size"), b.get("size")
            if isinstance(sa, (int, float)) and isinstance(sb, (int, float)) and abs(sa - sb) > 1.0: return False
            fa, fb = FAMILY.get(a.get("mov")), FAMILY.get(b.get("mov"))
            return not (fa and fb and fa != fb)
        labelled = lambda w: bool(w.get("_copy"))
        first = {}
        for i, w in enumerate(ws):
            keys = [("n", _key_name(w.get("name")))]
            r = _ref(w, banned)
            if r: keys.append(("r", r))
            for k in keys:
                if not k[1]: continue
                j = first.get(k)
                if j is None: first[k] = i; continue
                # a copy only when one of the two carried a sale, warehouse or condition label. Plain listings that
                # share a name or a reference are colourways of one model, which variants.py folds into one watch
                if not (labelled(w) or labelled(ws[j])): continue
                if (w.get("listing_title") or w.get("name")) == (ws[j].get("listing_title") or ws[j].get("name")): continue   # same title twice: colourways
                if compatible(ws[find(j)], w): parent[find(i)] = find(j)
        groups = collections.defaultdict(list)
        for i, w in enumerate(ws): groups[find(i)].append(w)
        for g in groups.values():
            if len(g) == 1:
                out.append(g[0]); continue
            g.sort(key=lambda w: (not w.get("_hold"), _rank(w)), reverse=True)
            if g[0].get("_hold"):                         # only pre-owned/sample copies: the admin decides on each
                out += g; continue
            keep = dict(g[0])
            aka = list(keep.get("aka") or [])
            for d in g[1:]:
                aka += [x for x in [d.get("id"), *(d.get("aka") or [])] if x and x not in aka and x != keep.get("id")]
                removed.append((d, keep))
            if aka: keep["aka"] = aka
            keep.setdefault("_fixes", []).append(("listing", len(g), 1, f"{len(g)} listings of the same product merged (e.g. regional warehouses or sale copies)"))
            out.append(keep)
    return out, removed

def ref_of(w):
    """Reference code for display/search (the last one in the name), or None."""
    return _ref(w)

# ---------------------------------------------------------------------------------------------- all together
def identify(w):
    """Store the reference code (e.g. AD2066, SPB143J1) as its own field, taken from the shop's title.
    A reference the scraper or an enrichment source already supplied is kept."""
    if not w.get("ref"):
        r = _ref(w)
        if r and len(r) >= 5 and sum(c.isdigit() for c in r) >= 3: w["ref"] = r      # 'S-05' is a model name, 'AD2066' a reference
    return w

def model_of(w):
    """The model name without a trailing reference or colour: 'Tradition Seconde Rétrograde 7097 7097BB/G1/9WU' -> the model."""
    import variants
    n = w.get("name") or ""
    r = w.get("ref")
    if r: n = re.sub(r"[\s\-–—(\[]*" + re.escape(r) + r"[\s)\]]*$", "", n).strip() or n
    return n

def prepare(watches):
    """clean + reconcile every record. In place; returns the list."""
    for w in watches:
        clean(w); reconcile(w); fix_reservation(w); fix_price(w)
    return watches

# ---------------------------------------------------------------------------------------------- 4. complications
# Complications that a shop's navigation menu can name ("Chronograph Watch", "GMT Watch"): when one scraper read the
# menu as specs, every watch of that shop got them. A watch keeps one only if its own name, options or calibre say so.
MENU_COMPS = {"Chronograph": r"chrono|crono|kronos|\bchr\b|stopwatch", "GMT": r"\bgmt\b|dual[- ]?time|second time ?zone|world ?time|\butc\b|\bworld\b",
              "Moonphase": r"moon|lune|luna|mond|lunar", "Tourbillon": r"tourbillon", "World time": r"world", "Alarm": r"alarm",
              "Flyback": r"flyback", "Minute repeater": r"repeater", "Perpetual calendar": r"perpetual",
              "Annual calendar": r"annual", "Retrograde": r"retrograde", "Regulator": r"regulat", "Jumping hour": r"jump"}
POLLUTED_SHARE = 0.2        # a brand where this share of watches claims the complication ...
UNSUPPORTED_SHARE = 0.6     # ... and this share of those say nothing of it themselves, is reading it from the shop

def _own_text(w):
    return " | ".join([w.get("name") or "", w.get("listing_title") or "", w.get("mov_model") or "", w.get("ref") or ""]
                      + [str(o) for o in w.get("option_names") or []] + [v.get("name") or "" for v in w.get("variants") or []])

def comp_supported(w, comp):
    """True when the watch's own name, options or calibre vouches for the complication."""
    if re.search(MENU_COMPS[comp], _own_text(w), re.I): return True
    _, spec = specs_ext.calibre_for(w.get("mov_model"))
    return bool(spec and comp in spec["_comps"])

def clean_comps(watches, min_brand=8):
    """Strip complications a shop's menu put on its watches. Returns {(brand, complication): watches changed}.
    Brand by brand: a complication claimed by many of the brand's watches, most of them unsupported by the watch's own
    name/options/calibre, is shop-wide text. Its unsupported claims are removed; supported ones stay."""
    by_brand = collections.defaultdict(list)
    for w in watches: by_brand[w.get("brand")].append(w)
    changed = collections.Counter()
    for brand, ws in by_brand.items():
        if len(ws) < min_brand: continue
        for comp in MENU_COMPS:
            have = [w for w in ws if comp in (w.get("comps") or [])]
            if len(have) < 3 or len(have) < POLLUTED_SHARE * len(ws): continue
            bare = [w for w in have if not comp_supported(w, comp)]
            if len(bare) < UNSUPPORTED_SHARE * len(have): continue
            for w in bare:
                w["comps"] = [c for c in w["comps"] if c != comp]
                w.setdefault("_fixes", []).append(("comps", comp, None, "complication read from the shop's menu, not this watch"))
                changed[(brand, comp)] += 1
    return changed
