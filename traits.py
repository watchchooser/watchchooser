"""Facts about a listing that drive the finder's filters and badges: sold out, "Notify me" pages, men's / women's,
pocket watches, solid gold, and archived models that can no longer be bought. Each rule runs on every brand."""
import re

NOTIFY = re.compile(r"^\W*(?:notify me|email me|tell me|alert me)\b(?:[^.!?]{0,40}\b(?:available|back|stock|restock\w*)\b)?[^.!?]{0,20}$|"
                    r"^\W*(?:notify when (?:available|back in stock)|back[- ]in[- ]stock (?:alert|notification)s?)\W*$", re.I)
HIDDEN_CLASS = re.compile(r"(?:^|[\s_-])(?:hidden|hide|d-none|visually-hidden|sr-only|is-hidden|modal|popup|drawer)(?:$|[\s_-])", re.I)

def _hidden(el):
    while el is not None and el.name not in (None, "body", "html", "[document]"):
        if el.has_attr("hidden") or el.get("aria-hidden") == "true" or el.name in ("template", "dialog"): return True
        if re.search(r"display\s*:\s*none|visibility\s*:\s*hidden", el.get("style") or "", re.I): return True
        if HIDDEN_CLASS.search(" ".join(el.get("class") or [])): return True
        el = el.parent
    return False

def says_notify_me(page):
    """True when a product page shows a "Notify me" button: the maker is out of stock. Buttons hidden in the page's
    code (many shop themes carry one on every product) don't count."""
    if not page or not re.search(r"notify|back[- ]in[- ]stock|alert me|email me|tell me", page, re.I): return False
    from bs4 import BeautifulSoup      # here, not at the top: the merge jobs load this file without it installed
    soup = BeautifulSoup(page, "html.parser")
    for tag in soup(["script", "style", "noscript"]): tag.decompose()
    for el in soup.find_all(["button", "a", "input"]):
        label = el.get("value") if el.name == "input" else el.get_text(" ", strip=True)
        if el.name == "input" and el.get("type") not in ("button", "submit"): continue
        if label and len(label) <= 60 and NOTIFY.search(label) and not _hidden(el): return True
    return False

def sold_out(w):
    """Every variant (or the watch itself) is known to be unavailable."""
    vs = w.get("variants") or []
    if vs: return all(v.get("available") is False for v in vs)
    return w.get("available") is False

ARCHIVE = re.compile(r"\barchived?\b|\barchives\b", re.I)

def dead_archive(w):
    """An "Archive" listing that can't be bought (sold out, or its page says "Notify me"): taken off the site."""
    text = " ".join(str(w.get(k) or "") for k in ("name", "listing_title"))
    return bool(ARCHIVE.search(text)) and sold_out(w)

WOMEN = re.compile(r"\b(?:wom[ae]n'?s?|ladies'?|lady'?s?|for her|damen(?:uhr(?:en)?)?|femmes?|donna|para ella|mujer(?:es)?|feminino)\b", re.I)
MEN = re.compile(r"\b(?:men'?s?|man's|gents?'?|gentlem[ae]n'?s?|for him|herren(?:uhr(?:en)?)?|hommes?|uomo|para (?:él|el)|hombres?|masculino)(?![\w'])", re.I)
UNISEX = re.compile(r"\bunisex\b", re.I)

def gender_in(*texts):
    """"Men's", "Women's" or "Unisex" as the shop states it (name, category, tags, address); None when it doesn't say."""
    t = " | ".join(str(x) for x in texts if x).replace("’", "'")
    t = re.sub(r"[_/]|(?<=[a-z])-(?=[a-z])", " ", t)
    if UNISEX.search(t): return "Unisex"
    w, m = bool(WOMEN.search(t)), bool(MEN.search(t))
    if w and m: return "Unisex"
    return "Women's" if w else "Men's" if m else None

def gender_of(w):
    return w.get("gender") or gender_in(w.get("listing_title") or w.get("name"), w.get("product_type"),
                                        (w.get("url") or "").rstrip("/").rsplit("/", 1)[-1])

POCKET = re.compile(r"\bpocket[- ]?watch(?:es)?\b|\btaschenuhr(?:en)?\b|\bmontre (?:de poche|à gousset|gousset)\b|\breloj de bolsillo\b|\borologio da tasca\b", re.I)
NOT_THE_WATCH = re.compile(r"\b(?:chain|case|stand|box|holder|pouch|strap|bag|display|fob|print|poster)s?\b\W*(?:#\w+)?\s*$", re.I)

def is_pocket(w):
    name = str(w.get("listing_title") or w.get("name") or "")
    if NOT_THE_WATCH.search(name.split("(")[0].strip()): return False
    return bool(POCKET.search(name + " | " + str(w.get("product_type") or "")))

GOLD = re.compile(r"(?<![\w.])(?:9|10|14|18|22|24)\s?(?:k|kt|ct|carat|karat)\b\s*(?:solid\s+)?(?:(?:yellow|rose|white|red|pink|5n|3n)\s+)?gold\b|"
                  r"\bsolid\s+(?:(?:yellow|rose|white|red|pink)\s+)?gold\b|\bgold\s+(?:9|10|14|18|22)\s?(?:k|kt|ct)\b|\b(?:750|585)\s+(?:yellow|rose|white)\s+gold\b", re.I)
NOT_SOLID = re.compile(r"plat(?:ed|ing)|pvd|vermeil|filled|tone|rotor|crown\b|dial|hands?|indices|buckle|bezel|accent|cap", re.I)

def solid_gold(text):
    """A solid gold case named in the text (not plating, and not a gold rotor, bezel or dial)."""
    for m in GOLD.finditer(text or ""):
        if not NOT_SOLID.search(text[max(0, m.start() - 25):m.end() + 25]): return True
    return False

def apply(w):
    """Set the derived fields on a record. Runs at build time, after colourways are grouped."""
    g = gender_of(w)
    if g: w["gender"] = g
    w["kind"] = "Pocket watch" if is_pocket(w) else "Wristwatch"
    if w.get("mat") in (None, "", "Stainless steel", "Brass") and solid_gold(w.get("listing_title") or w.get("name")): w["mat"] = "Gold"
    if sold_out(w): w["sold_out"] = True
    else: w.pop("sold_out", None)
    return w
