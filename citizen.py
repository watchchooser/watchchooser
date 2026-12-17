"""Citizen (citizenwatch.com): the US store (Salesforce Commerce Cloud) gives the plain reader almost nothing, and its regional
sister, the European online shop citizenwatch.eu, prints a full "Manufacturer information" table on every product page
(/en/p/<reference>/). Citizen's reference numbers are the same worldwide, so the specs are read there. The shop needs a
browser to render. Prices there are euros, so none is recorded; the maker link stays the shop page until the US affiliate
feed (Impact) gives a US link."""
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup

SHOP = "https://citizenwatch.eu"
START = [SHOP + "/en/watches/", SHOP + "/en/mens/", SHOP + "/en/ladies/", SHOP + "/en/eco-drive/", SHOP + "/en/automatic/", SHOP + "/en/promaster/",
         SHOP + "/en/series-8/", SHOP + "/en/super-titanium/", SHOP + "/en/tsuyosa/", SHOP + "/en/citizen-l/", SHOP + "/en/photon/"]
PRODUCT = re.compile(r"^https?://(?:www\.)?citizenwatch\.eu/en/p/[a-z0-9-]+/?$", re.I)
LABELS = {"Movement": "Movement", "Caliber": "Calibre", "Power Reserve": "Power reserve", "Glass": "Crystal", "Case Material": "Case material",
          "Dial colour": "Dial color", "Diameter (X-axis)": "Case diameter", "Height": "Thickness", "Water Resistant": "Water resistance"}

def table(lines):
    """{label: value}: the "Manufacturer information" block alternates 'Label:' and value lines."""
    out = {}
    for i, l in enumerate(lines[:-1]):
        if l.endswith(":") and l[:-1] in LABELS and l[:-1] not in out and not lines[i + 1].endswith(":"): out[l[:-1]] = lines[i + 1]
    return out

def spec_text(t):
    rows = []
    for k, label in LABELS.items():
        v = t.get(k)
        if not v: continue
        bar = re.fullmatch(r"(\d+)\s*bar", v, re.I)
        if k == "Water Resistant" and bar: v = f"{int(bar[1]) * 10} m"
        if k == "Caliber" and t.get("Movement"): continue
        if label == "Movement" and t.get("Caliber"): v += f", Caliber {t['Caliber']}"
        rows.append(f"{label}: {v}")
    return rows

def product(url, html, lines):
    """A Shopify-shaped product dict for scraper.to_record, or None when the page is not a watch with a diameter."""
    t = table(lines)
    if "Diameter (X-axis)" not in t: return None
    soup = BeautifulSoup(html, "html.parser")
    ref = (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else "").strip()
    m = re.search(r"\b" + re.escape(ref) + r"\b", "\n".join(lines))
    sub = ""
    if ref and ref in lines:                                  # the line after the reference line (twice on the page) is the series
        i = [k for k, l in enumerate(lines) if l == ref]
        if i and i[-1] + 1 < len(lines): sub = lines[i[-1] + 1]
    if not ref or not re.search(r"\d", ref): return None
    sub = re.split(r"\s+(?:Male|Female|Unisex)\b|\s*\|", sub)[0].strip()      # "AR3120-16A Eco-Drive Suratto Male Leather | silver" -> the series words
    sub = re.sub(r"^" + re.escape(ref) + r"\s*", "", sub, flags=re.I)
    series = sub if sub and not sub.lower().startswith(("male", "female", "unisex", "featured")) else ""
    title = f"{series} {ref}".strip() if series else ref
    imgs = [urljoin(url, i["src"]) for i in soup.find_all("img", src=True) if "/media/" in i["src"] and ref.lower().replace("-", "") in i["src"].lower().replace("-", "")]
    return {"title": title, "handle": ref.lower(), "tags": [], "product_type": "",
            "body_html": "".join(f"<p>{r}</p>" for r in spec_text(t)),
            "variants": [{"title": "Default Title", "price": None, "available": True}],
            "images": [{"src": i} for i in dict.fromkeys(imgs)][:4], "options": []}

def product_links(html, base):
    return {u.split("#")[0].rstrip("/") + "/" for u in (urljoin(base, a["href"]) for a in BeautifulSoup(html, "html.parser").find_all("a", href=True)) if PRODUCT.match(u.split("#")[0])}

def scrape(label, name, site, outdir, skipped, images=True, limit=None, country=None, session=None):
    import scraper as S, browser_adapter as B
    out, seen = [], set()
    try:
        with (session or B.Session()) as sess:
            urls = []
            for start in START:
                try: html = sess.render(start, scrolls=8)
                except B.Challenge: raise
                except Exception: continue
                for u in sorted(product_links(html, start)):
                    if u not in seen: seen.add(u); urls.append(u)
                if limit and len(urls) >= limit * 2: break
            S.log(f"{label}: {len(urls)} Citizen product pages found")
            for u in urls:
                if S.out_of_time(): skipped.append(f"{label}: NOTE stopped on the time budget"); break
                try: html = sess.render(u, scrolls=1)
                except B.Challenge: raise
                except Exception: continue
                p = product(u, html, S.page_lines(html))
                if not p: continue
                rec = S.to_record(name, SHOP, p, "EUR", None, country)
                rec["url"] = u; rec["price"] = None
                if images: S.download_images(rec, outdir)
                else: rec["image"] = None
                out.append(rec)
                if limit and len(out) >= limit: break
    except Exception as e:
        skipped.append(f"{label}: Citizen shop read failed ({type(e).__name__}: {str(e)[:120]})")
    if not out: skipped.append(f"{label}: no products read from {SHOP}")
    return out
