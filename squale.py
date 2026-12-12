"""Squale (squale.ch): a custom shop with no product feed. Product pages are listed in the sitemap and print the
price and a "Technical specifications" table; straps and information pages have no table with a case diameter."""
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

SITEMAP = "https://www.squale.ch/sitemap.xml"
# Squale's English labels are loose translations: "Lugs Depth" is the lug width, "Lugs Width" the lug-to-lug
# length and "Width" (under Case) the thickness.
LABELS = {"Movement type (e.g Automatic)": "Movement", "Power Reserve": "Power reserve", "Frequence": "Frequency", "Jewels": "Jewels",
          "Lugs Depth": "Lug width", "Lugs Width": "Lug to lug", "Width": "Thickness", "Case Material": "Case material",
          "Water Resistant": "Water resistance", "Crown Type": "Crown", "Case Back Type": "Caseback", "Diameter": "Case diameter"}

def table(lines):
    """{label: value} from the "Technical specifications" block. Each value is the line after its label."""
    if "Technical specifications" not in lines: return {}
    block = lines[lines.index("Technical specifications") + 1:]
    end = next((i for i, l in enumerate(block) if l.upper().startswith("SHIPPING")), len(block))
    block, out, section = block[:end], {}, ""
    for i, l in enumerate(block[:-1]):
        nxt = block[i + 1]
        if l in ("Movement", "Case", "Insert", "Bezel", "Strap", "Crystal", "Dial"):
            if l == "Movement" and section == "movement" and re.search(r"\d", nxt): out["calibre"] = nxt      # the calibre row
            section = l.lower()
        if l == "Width" and section != "case": continue                      # the strap has a "Width" too
        if l in LABELS and l not in out and nxt != l: out[l] = nxt
        if section == "dial" and l == "Color": out["Dial color"] = nxt
        if section == "glass" or (section == "crystal" and l == "Glass"): out.setdefault("Crystal", nxt)
    return out

def spec_text(t):
    rows = []
    for k, label in LABELS.items():
        v = t.get(k)
        if not v: continue
        atm = re.match(r"(\d+)\s*ATM", v, re.I)
        if k == "Water Resistant" and atm: v = f"{int(atm[1]) * 10} m"
        if k == "Power Reserve": v = re.sub(r"\s*H$", " hours", v)
        if k == "Case Material" and re.search(r"316|steel|acciaio", v, re.I): v = "Stainless steel (316L)"
        if label == "Movement" and t.get("calibre"): v += f", {t['calibre']}"
        rows.append(f"{label}: {v}")
    rows += [f"{k}: {t[k]}" for k in ("Dial color", "Crystal") if t.get(k)]
    return rows

def price_of(lines):
    """The product's own price is printed under its "REF. ..." line. '$ 1.965,00' (European separators) -> 1965.0; the US visitor is quoted dollars."""
    start = next((i for i, l in enumerate(lines) if l.startswith("REF. ")), None)
    for l in (lines[start:start + 4] if start is not None else []):
        m = re.fullmatch(r"\$\s?([\d.]+),(\d\d)", l)
        if m: return float(m[1].replace(".", "") + "." + m[2])
    return None

def product(url, page, lines):
    """A Shopify-shaped product dict for scraper.to_record, or None when the page isn't a watch."""
    t = table(lines)
    if "Diameter" not in t: return None
    soup = BeautifulSoup(page, "html.parser")
    h1 = soup.find("h1")
    name = h1.get_text(" ", strip=True) if h1 else ""
    if not name: return None
    price = price_of(lines)
    head = lines[:lines.index("Technical specifications")]
    buyable = any(l.lower() == "add to cart" for l in head) and not any(re.search(r"sold out|not available|notify me", l, re.I) for l in head)
    main = soup.find("img", id="pdv2MainImg")                    # the big photo, then the gallery thumbnails (no alt text)
    pics = ([main] if main else []) + [i for i in soup.find_all("img", alt="") if "/assets/media/upload/" in (i.get("src") or "")]
    imgs = list(dict.fromkeys(urljoin(url, i["src"]) for i in pics if i.get("src") and "menu" not in i["src"].lower()))
    return {"title": name, "handle": url.rstrip("/").rsplit("/", 1)[-1], "tags": [], "product_type": "",
            "body_html": "".join(f"<p>{r}</p>" for r in spec_text(t)),
            "variants": [{"title": "Default Title", "price": price, "available": buyable}],
            "images": [{"src": i} for i in imgs], "options": []}

def scrape(label, name, site, outdir, skipped, images=True, limit=None, country=None):
    import scraper as S
    urls = [u for u in re.findall(r"<loc>([^<]+)</loc>", S.get(SITEMAP).text) if "/en/" in u]
    out = []
    for u in urls:
        try: page = S.get(u).text
        except Exception: continue
        p = product(u, page, S.page_lines(page))
        if not p: continue
        rec = S.to_record(name, "https://www.squale.ch", p, "USD", None, country)
        rec["url"] = u
        if images: S.download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
        if limit and len(out) >= limit: break
    if not out: skipped.append(f"{label}: no products read from {SITEMAP}")
    return out
