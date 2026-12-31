"""F.P. Journe (fpjourne.com): no shop and no prices. Each collection page shows one card per watch, with a photo of
that watch, and links to the watch's own page, which lists case and movement details.

The generic reader took collection pages for watches, gave all of them the photo of the manufacture building and read
the movement's diameter as the case diameter."""
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

BASE = "https://www.fpjourne.com"
# slug -> what to add to the watch's name (collections that repeat the classic models in another finish)
COLLECTIONS = {"classique-collection": "", "ruthenium-collection": "Ruthenium", "black-label-collection": "Black Label",
               "boutique-collection": "Boutique", "linesport-collection": "", "elegante-collection": "",
               "jewellery-collection": "", "souveraine-collection": "", "octa-collection": "", "limited-series": ""}
CASE_LABELS = ("Case", "Case and bracelet", "Diameter", "Overall height", "Dial")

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
    soup = BeautifulSoup(page, "html.parser")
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
    if "Diameter" not in out: return None
    text = soup.get_text("\n", strip=True)
    start = text.lower().find("movement technical specifications")
    movement = text[start:] if start >= 0 else ""
    if re.search(r"electro-?\s?mechanical|quartz", movement, re.I): out["movement"] = "Quartz"
    elif re.search(r"automatic[^\n]{0,30}wind|self[- ]winding", movement, re.I): out["movement"] = "Automatic"
    elif re.search(r"manual[^\n]{0,10}wind", movement, re.I): out["movement"] = "Manual"
    pr = re.search(r"Power reserve\s*:?\s*(?:approx\.?\s*)?(\d{2,3})", movement, re.I)
    if pr: out["power"] = pr[1]
    return out

def spec_rows(d):
    case = d.get("Case") or d.get("Case and bracelet")
    rows = [("Case diameter", d.get("Diameter")), ("Case thickness", d.get("Overall height")), ("Case material", case),
            ("Movement", d.get("movement") and f"{d['movement']}, calibre {d.get('calibre', '')}".rstrip(", ")),
            ("Power reserve", d.get("power") and f"{d['power']} hours"), ("Dial", d.get("Dial"))]
    return [f"{k}: {v}" for k, v in rows if v]

def product(url, image, d, name):
    """A Shopify-shaped product dict for scraper.to_record."""
    return {"title": name, "handle": url.rstrip("/").rsplit("/", 1)[-1], "tags": [], "product_type": "",
            "body_html": "".join(f"<p>{r}</p>" for r in spec_rows(d)),
            "variants": [{"title": "Default Title", "price": None, "available": False}], "images": [{"src": image}], "options": []}

def names(found):
    """One name per watch: the collection's finish is added, then the reference where two would still read the same."""
    out = []
    for slug, _, _, d in found:
        extra = COLLECTIONS[slug]
        out.append(f"{d['name']} {extra}" if extra and extra.lower() not in d["name"].lower() else d["name"])
    twice = {n for n in out if out.count(n) > 1}
    out = [f"{n} {f[3]['ref']}" if n in twice and f[3].get("ref") else n for n, f in zip(out, found)]
    twice = {n for n in out if out.count(n) > 1}
    return [f"{n} {f[3]['Diameter']}" if n in twice else n for n, f in zip(out, found)]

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
            if d: found.append((slug, url, image, d))
    out = []
    for (slug, url, image, d), title in zip(found, names(found)):
        rec = S.to_record(name, BASE, product(url, image, d, title), None, None, country)
        rec["url"], rec["available"] = url, None              # made to order or sold out: the maker doesn't say
        for v in rec["variants"]: v["available"] = None
        if images: S.download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
        if limit and len(out) >= limit: break
    if not out: skipped.append(f"{label}: no watches read from {BASE}/collections")
    return out
