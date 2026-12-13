"""Maurice de Mauriac (mdm-uhren.ch): WordPress + WooCommerce with a custom theme.

Every colourway (and every strap version) is its own product page /p/<slug>/. The WordPress REST API lists them
all (no pagination on the site itself) and carries the spec lines in `acf.specification`; the case diameters
(35/39/42 mm with lug-to-lug) are only in the page, in the "Durchmesser" dropdown; price, stock and picture are
in the page's Product JSON-LD. Accessories (cases, NATO straps, newspaper, vouchers) have no "Uhrwerk" line."""
import html as _html
import json
import re
from urllib.parse import urlparse

BASE = "https://mdm-uhren.ch"
REST = BASE + "/wp-json/wp/v2/product?per_page=100&page={n}&_fields=slug,link,title,acf,class_list"

def spec_lines(acf):
    """['Uhrwerk: ...', ...] from acf.specification (a list of {item: text})."""
    out = []
    for r in (acf or {}).get("specification") or []:
        t = r.get("item") if isinstance(r, dict) else r
        t = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()
        if t: out.append(t)
    return out

def reference(acf):
    """Line 2 of acf.description is the model reference, e.g. 'MDM.130.ZueriDate.blue'."""
    lines = [re.sub(r"<[^>]+>", "", l).strip() for l in re.split(r"[\r\n]+|<br\s*/?>|</p>", (acf or {}).get("description") or "")]
    lines = [l for l in lines if l]
    return lines[1] if len(lines) > 1 and re.fullmatch(r"[A-Za-z0-9._\- ]{4,40}", lines[1]) else None

def diameters(page):
    """[(label, diameter_mm, lug_to_lug_mm, selected)] from the Durchmesser dropdown ('39mm - Horn-zu-Horn: 46.6mm')."""
    out = []
    for m in re.finditer(r'<option\b([^>]*)\bdata-text="([^"]+)"', page):
        t = _html.unescape(m[2])
        d = re.match(r"\s*(\d{2}(?:[.,]\d)?)\s*mm\b(?:.*?(?:Horn-zu-Horn|Hornabstand)\s*:?\s*(\d{2}(?:[.,]\d)?)\s*mm)?", t, re.I)
        if d:
            f = lambda s: float(s.replace(",", ".")) if s else None
            out.append((t.strip(), f(d[1]), f(d[2]), "selected" in m[1]))
    return out

def jsonld_product(page):
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try: j = json.loads(m[1])
        except ValueError: continue
        for n in (j if isinstance(j, list) else [j]):
            if isinstance(n, dict) and n.get("@type") == "Product": return n
    return None

def offer(prod):
    o = (prod or {}).get("offers") or {}
    o = o[0] if isinstance(o, list) and o else o
    try: price = float(o.get("price"))
    except (TypeError, ValueError): price = None
    return price, o.get("priceCurrency") or "CHF", "InStock" in str(o.get("availability") or "")

def pictures(page, prod):
    urls = []
    img = (prod or {}).get("image")
    urls += [img] if isinstance(img, str) else (img or [])
    urls += re.findall(r'<meta property="og:image" content="([^"]+)"', page)
    return list(dict.fromkeys(u for u in urls if isinstance(u, str) and "/wp-content/uploads/" in u))

def spec_text(lines, page, diam):
    """English spec rows parse_specs understands."""
    rows, seen_glass = [], False
    for l in lines:
        k, _, v = l.partition(":")
        k, v = k.strip().lower(), v.strip()
        if k == "uhrwerk" and v:
            rows.append("Movement: " + v)
            if re.match(r"automatik", v, re.I): rows.append("Winding: Automatic")
            elif re.match(r"quarz", v, re.I): rows.append("Movement type: Quartz")
        elif k == "gehäuse" and v:
            rows.append("Case material: " + re.sub(r"(?i)edelstahl", "Stainless steel", v))
        elif k in ("höhe", "hoehe") and v: rows.append("Thickness: " + v)
        elif re.search(r"saphir", l, re.I) and not seen_glass:
            seen_glass = True; rows.append("Crystal: Sapphire")
    m = re.search(r"(\d+)\s*ATM", page)
    if m: rows.append(f"Water resistance: {int(m[1]) * 10} m")
    if diam:
        rows.append(f"Case diameter: {diam[1]:g} mm")
        if diam[2]: rows.append(f"Lug to lug: {diam[2]:g} mm")
    return rows

def product(rest, page, url):
    """A Shopify-shaped dict for scraper.to_record, or None for accessories / unreadable pages."""
    acf = rest.get("acf") or {}
    lines = spec_lines(acf)
    if not any(l.lower().startswith("uhrwerk") for l in lines): return None      # straps, cases, newspaper, vouchers
    title = _html.unescape(re.sub(r"<[^>]+>", "", (rest.get("title") or {}).get("rendered") or "")).strip()
    prod = jsonld_product(page)
    price, cur, stock = offer(prod)
    if not title or not price: return None
    sizes = diameters(page)
    pick = next((s for s in sizes if s[3]), sizes[0] if sizes else None)
    body = "".join(f"<p>{r}</p>" for r in spec_text(lines, page, pick))
    ref = reference(acf)
    if ref: body += f"<p>Reference: {ref}</p>"
    variants = [{"title": s[0], "option1": s[0], "price": price, "available": stock, "sku": ref} for s in sizes] \
        or [{"title": "Default Title", "price": price, "available": stock}]
    return {"title": title, "handle": rest.get("slug") or urlparse(url).path.strip("/").rsplit("/", 1)[-1], "tags": [],
            "product_type": "", "body_html": body, "variants": variants, "currency": cur,
            "images": [{"src": u} for u in pictures(page, prod)],
            "options": [{"name": "Diameter"}] if sizes else []}

def list_products(S, skipped, limit=None):
    out, n = [], 1
    while True:
        try: r = S.get(REST.format(n=n))
        except Exception as e:
            if n == 1: skipped.append(f"Maurice de Mauriac: product list failed ({e!r:.80})")
            break
        try: batch = r.json()
        except ValueError: break
        if not isinstance(batch, list) or not batch: break
        out += batch
        if len(batch) < 100 or (limit and len(out) >= limit * 3): break
        n += 1
    return out

def scrape(label, name, site, outdir, skipped, images=True, limit=None, country="CH"):
    import scraper as S
    out = []
    for rest in list_products(S, skipped, limit):
        url = rest.get("link") or ""
        if not url: continue
        try: page = S.get(url).text
        except Exception: continue
        p = product(rest, page, url)
        if not p: continue
        rec = S.to_record(name, BASE, p, p.pop("currency", "CHF"), None, country)
        rec["url"] = url
        if images: S.download_images(rec, outdir)
        else: rec["image"] = None
        out.append(rec)
        if limit and len(out) >= limit: break
    if not out: skipped.append(f"{label}: no watches read from {BASE}/wp-json/wp/v2/product")
    return out
