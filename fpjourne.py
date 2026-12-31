"""F.P. Journe (fpjourne.com): no shop and no prices. Each collection page shows one card per watch, with a photo of
that watch, and links to the watch's own page, which lists case and movement details.

The generic reader took collection pages for watches, gave all of them the photo of the manufacture building and read
the movement's diameter as the case diameter."""
import re
import unicodedata
from urllib.parse import urljoin
from bs4 import BeautifulSoup

BASE = "https://www.fpjourne.com"
# slug -> what to add to the watch's name (collections that repeat the classic models in another finish)
COLLECTIONS = {"classique-collection": "", "ruthenium-collection": "Ruthenium", "black-label-collection": "Black Label",
               "boutique-collection": "Boutique", "linesport-collection": "", "elegante-collection": "",
               "jewellery-collection": "", "souveraine-collection": "", "octa-collection": "", "limited-series": ""}
CASE_LABELS = ("Case", "Case and bracelet", "Diameter", "Dimensions", "Overall height", "Dial")

def cards(page, slug):
    """[(watch page address, photo address)] from a collection page."""
    soup, out = BeautifulSoup(page, "html.parser"), {}
    for a in soup.find_all("a", href=re.compile(rf"/collections/{slug}/[a-z0-9\-]+/?$")):
        img = a.find("img")
        if not img: continue
        src = None
        for s in a.find_all("source", type="image/webp"):
            urls = [p.split()[0] for p in (s.get("srcset") or "").split(",") if p.strip()]
            src = next((u for u in urls if "/medium_" in u), urls[-1] if urls else None)
        src = src or img.get("src")
        if src: out.setdefault(urljoin(BASE, a["href"]), urljoin(BASE, src))
    return list(out.items())

def details(page):
    """{name, ref, calibre, movement, Case, Diameter, ...} from a watch's page, or None when it isn't a watch."""
    soup = BeautifulSoup(unicodedata.normalize("NFC", page), "html.parser")   # some "é" come as e + accent
    h1 = soup.find("h1")
    if not h1: return None
    out = {"name": h1.get_text(" ", strip=True)}
    head = h1.parent.get_text(" ", strip=True)
    m = re.search(r"Ref\.\s*([A-Z0-9 ]+?)\s*-\s*Calibre\s*([\d.]+)", head)
    if m: out["ref"], out["calibre"] = m[1], m[2]
    for li in soup.find_all("li"):                      # the case list comes first; the movement's own figures follow
        span = li.find("span")
        if not span: continue
        label = span.get_text(" ", strip=True).rstrip(":").strip()
        if label in CASE_LABELS and label not in out:
            out[label] = li.get_text(" ", strip=True)[len(span.get_text(" ", strip=True)):].strip()
    out["Diameter"] = out.get("Diameter") or out.get("Dimensions")          # the rectangular-ish élégante gives "40 x 35 mm"
    if not out["Diameter"]: return None
    text = soup.get_text("\n", strip=True)
    start = text.lower().find("movement technical specifications")
    movement = text[start:] if start >= 0 else ""
    # "quartz" alone also turns up in prose about accuracy, so only the movement's own wording counts
    if re.search(r"electro[- ]?mechanical", movement, re.I): out["movement"] = "Quartz"
    elif re.search(r"automatic\s+wind|self[- ]winding", movement, re.I): out["movement"] = "Automatic"
    elif re.search(r"(?:manual|hand)[- ]?wind", movement, re.I): out["movement"] = "Manual"
    pr = re.search(r"Power reserve\s*:?\s*(?:approx\.?\s*)?(\d{2,3})", movement, re.I)
    if pr: out["power"] = pr[1]
    return out

def material(case):
    for pat, mat in ((r"titanium|titalyt", "Titanium"), (r"platinum", "Platinum"), (r"gold", "Gold"), (r"steel", "Stainless steel")):
        if re.search(pat, case or "", re.I): return mat
    return None

def case_size(listing, text):
    """"40 or 42 mm" -> 42 (today's size). "45.2 x 37.5 mm" (tonneau) -> 37.5, the width. The élégante, "40 x 35",
    is sold as the first figure."""
    mm = [float(x) for x in re.findall(r"\d\d(?:\.\d+)?", text or "")]
    if not mm: return None
    if listing.startswith("élégante"): return mm[0]
    return min(mm) if re.search(r"[x×]", text) else max(mm)

def title(slug, d):
    """(listing name, variant name). The élégante comes in two sizes, each in many materials and settings: one
    listing per size. Elsewhere the collection's finish (Ruthenium, Black Label, Boutique) makes its own watch."""
    name = d["name"]
    if re.match(r"[ée]l[ée]gante\b", name, re.I):               # "élégante Titalyt® 48 mm ..." in any order
        said = re.search(r"\b(\d\d) mm\b", name)
        mm = said[1] if said else (re.search(r"\d\d", d.get("Diameter") or "") or [""])[0]
        version = re.sub(r"^[ée]l[ée]gante|\b\d\d mm\b", "", name, flags=re.I).strip()
        return f"élégante {mm} mm", version or "Standard"
    size = re.search(r"\s*\b(\d\d(?: or \d\d)? mm)\b", name)
    if size: name = name.replace(size[0], "")
    name = re.sub(r"\b(\w+) \1\b", r"\1", name)                     # "Octa UTC UTC"
    extra = COLLECTIONS[slug]
    if extra and extra.lower() not in name.lower(): name = f"{name} {extra}"
    return name, d.get("Diameter")

def group(found):
    """[(listing name, [(slug, url, image, details, variant name)])]: a variant or a separate watch?
    - same name and calibre in two collections (a current model and its earlier, smaller size): one watch
    - the élégante and the lineSport in another case material or setting: variants of one watch
    - same name twice inside another collection, or with another calibre: separate watches, told apart by reference"""
    groups = {}
    for slug, url, image, d in found:
        name, variant = title(slug, d)
        if slug == "linesport-collection":
            name = re.sub(r"\s+(?:ARS?2|CTS?2|CMS?)$", "", name)
            variant = material(d.get("Case") or d.get("Case and bracelet")) or d.get("ref")
        key = (name.lower(), d.get("calibre"))
        same = groups.get(key)
        if same and slug not in ("elegante-collection", "linesport-collection") and any(x[0] == slug for x in same[1]):
            key = (name.lower(), url)
        groups.setdefault(key, (name, []))[1].append((slug, url, image, d, variant))
    out = list(groups.values())
    names = [n.lower() for n, _ in out]
    seen = set()
    for i, (name, items) in enumerate(out):                    # the first (current) model keeps the plain name
        if names.count(name.lower()) > 1:
            if name.lower() in seen:
                url, d = items[0][1], items[0][3]
                tail = "analog-digital" if "analog-digital" in url else d.get("ref")
                name = f"{name} {tail}"
                if name.lower() in seen: name = f"{name} {d.get('Diameter')}"
                out[i] = (name, items)
            seen.add(name.lower())
    return out

def product(name, items):
    """A Shopify-shaped product dict for scraper.to_record; the first item (the current model) gives the specs."""
    url, d = items[0][1], items[0][3]
    case = d.get("Case") or d.get("Case and bracelet")
    rows = [("Case diameter", d.get("Diameter")), ("Case thickness", d.get("Overall height")), ("Case material", case),
            ("Power reserve", d.get("power") and f"{d['power']} hours"), ("Dial", d.get("Dial"))]
    variants = [{"title": v if len(items) > 1 else "Default Title", "price": None, "available": False,
                 "featured_image": {"src": image}} for _, _, image, _, v in items]
    return {"title": name, "handle": url.rstrip("/").rsplit("/", 1)[-1], "tags": [], "product_type": "",
            "body_html": "".join(f"<p>{k}: {v}</p>" for k, v in rows if v), "variants": variants,
            "images": [{"src": i} for i in dict.fromkeys(x[2] for x in items)],
            "options": [{"name": "Version"}] if len(items) > 1 else []}

def scrape(label, name, site, outdir, skipped, images=True, limit=None, country=None):
    import scraper as S
    found, seen = [], set()
    for slug in COLLECTIONS:
        try: listed = cards(S.get(f"{BASE}/collections/{slug}").text, slug)
        except Exception as e: skipped.append(f"{label}: NOTE {slug} not read ({e!r:.80})"); continue
        for url, image in listed:
            if url in seen: continue
            seen.add(url)
            try: d = details(S.get(url).text)
            except Exception as e: skipped.append(f"{label}: NOTE {url} not read ({e!r:.80})"); continue
            # a boxed set of watches is not a watch
            if d and not re.search(r"\bset$", d["name"], re.I): found.append((slug, url, image, d))
    out = []
    for listing, items in group(found):
        d = items[0][3]
        rec = S.to_record(name, BASE, product(listing, items), None, None, country)
        rec["url"], rec["available"] = items[0][1], None      # made to order or sold out: the maker doesn't say
        size = case_size(listing, d["Diameter"])
        if size: rec["size"] = size
        rec["mov"], rec["mat"] = d.get("movement"), material(d.get("Case") or d.get("Case and bracelet"))
        for v in rec["variants"]: v["available"] = None
        if images: S.download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
        if limit and len(out) >= limit: break
    if not out: skipped.append(f"{label}: no watches read from {BASE}/collections")
    return out
