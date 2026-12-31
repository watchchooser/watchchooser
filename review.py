"""Listings that look wrong are held back from the public site for review.

A listing is held when it is very likely not a real, usable watch entry: a price no watch sells for (gift wrap
at 1 AUD, "import duties" at 2 EUR), or no specs at all together with no price or no photo. Held listings go to
dist/admin/review.json (behind the admin login). In /admin -> "Listings to review" each one can be published
(it then appears on the site straight away, and every later build keeps it public) or removed for good (later
builds drop it). Those decisions live in the D1 table listing_reviews; the deploy workflow copies them into
listing_decisions.json before building.
"""
import json, pathlib, re

# Names of clothing, accessories, fees and tools. A real watch with one of these words has size, thickness or lug
# width recorded, so this only applies when none of those is known.
NON_WATCH_NAME = re.compile(r"\b(t-?shirts?|tees?|jerseys?|shorts|bib|pants|trousers|sweaters?|hoodies?|scarf|scarves|"
    r"hats?|socks?|jackets?|shirts?|apparel|water ?bottles?|mugs?|totes?|keyrings?|carrier|lapel pins?|pin badge|pouch|"
    r"screwdrivers?|gift ?cards?|gift ?wraps?|duties|shipping (fee|cost)s?|repair (cost|fee)s?|service and repairs?|vouchers?|mesh back)\b", re.I)

CORE = ("size", "l2l", "thick", "lug", "mat", "mov", "wr")
MIN_USD = 15            # no real watch on the site lists below this; 0 means "price on request" and is fine
# rough conversion, only to compare against MIN_USD
FX = {"USD": 1, "AUD": .66, "CAD": .73, "NZD": .6, "EUR": 1.08, "GBP": 1.27, "CHF": 1.13, "SEK": .095, "NOK": .094,
      "DKK": .145, "PLN": .25, "CZK": .043, "HUF": .0027, "JPY": .0067, "CNY": .14, "HKD": .13, "SGD": .74, "MYR": .21,
      "THB": .028, "IDR": .000064, "PHP": .017, "INR": .012, "KRW": .00072, "TWD": .031, "AED": .27, "ILS": .27, "TRY": .03,
      "BRL": .18, "MXN": .055, "ZAR": .055, "UAH": .024, "RUB": .011, "CLP": .00105, "COP": .00025, "ARS": .001, "PEN": .27, "VND": .00004, "SAR": .27,
      "QAR": .27, "KWD": 3.25, "EGP": .02, "NGN": .00065, "KES": .0077, "RON": .22, "BGN": .55, "ISK": .0072,
      "BHD": 2.65, "NPR": .0075, "GHS": .065, "BDT": .0082}

def known_specs(w):
    return sum(1 for k in CORE if w.get(k) not in (None, "", []))

def price(w):
    p = w.get("price")
    if p is None:
        prices = [v.get("price") for v in w.get("variants") or [] if isinstance(v.get("price"), (int, float))]
        p = min(prices) if prices else None
    return p if isinstance(p, (int, float)) else None

def usd(w):
    p = price(w)
    if p is None: return None
    rate = FX.get((w.get("currency") or "USD").upper())
    return None if rate is None else float(p) * rate

AUTO_DROP_USD = 12     # held listings priced under this (and obvious clothing) are removed without bothering the admin
CLOTHING = re.compile(r"cloth|apparel|garment|t-?shirt|\btees?\b|hoodie|sweater|jacket|\bcaps?\b|\bhats?\b|beanie|\bsocks?\b|"
    r"jersey|\bshorts\b|trouser|\bpants\b|scarf|scarves|\bwear\b|\bbags?\b|\btotes?\b|\bmugs?\b|\bbottles?\b", re.I)

def auto_drop(w, why):
    """True for a held listing that needs no human look: obvious clothing, or priced under $12 (no price = keep)."""
    u = usd(w)
    if u is not None and 0 < u < AUTO_DROP_USD: return True
    if "not one watch" in (why or ""): return True       # certain from the address and the name: removed, no card
    return bool(CLOTHING.search(why or "")) and not (w.get("size") or w.get("thick") or w.get("lug") or w.get("l2l"))

def has_photo(w):
    return bool(w.get("image") or w.get("image_url") or any(v.get("image") or v.get("image_url") for v in w.get("variants") or []))

def reason(w):
    """Why this listing should be held for review, or None."""
    u = usd(w)
    if u is not None and 0 < u < MIN_USD:
        return f"Price {price(w):g} {w.get('currency') or 'USD'} (about ${u:.2f}) is too low for a watch"
    if not (w.get("size") or w.get("thick") or w.get("lug") or w.get("l2l")) and NON_WATCH_NAME.search(w.get("name") or ""):
        return "Name looks like clothing, an accessory or a fee, not a watch"
    if known_specs(w) == 0:
        p = price(w)
        if not p: return "No specs and no price"     # a price in a currency missing from FX still counts as a price
        if not has_photo(w): return "No specs and no photo"
    return None

def load_decisions(path="listing_decisions.json"):
    """{'published': set(ids), 'removed': set(ids)} from the copy of the admin's decisions (missing file -> none)."""
    p = pathlib.Path(path)
    d = json.loads(p.read_text()) if p.exists() else {}
    return {"published": set(d.get("published", [])), "removed": set(d.get("removed", []))}

def ids(w):
    return {w.get("id"), *(w.get("aka") or [])} - {None}

def split(watches, decisions=None):
    """(public watches, held for review [(watch, reason)], removed count). Decisions are by watch id (or a
    colourway's old id)."""
    d = decisions or {"published": set(), "removed": set()}
    public, held, removed = [], [], 0
    for w in watches:
        i = ids(w)
        if i & d["removed"]:
            removed += 1; continue
        r = None if i & d["published"] else reason(w)
        if r and auto_drop(w, r): removed += 1; continue
        if r: held.append((w, r))
        else: public.append(w)
    return public, held, removed
