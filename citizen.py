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

US = "https://www.citizenwatch.com"
US_PRODUCT = re.compile(r"/us/en/product/([A-Za-z0-9]+-[A-Za-z0-9]+)(?:[/?#]|$)")
AMT = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d\d)?")

def us_refs(html):
    """Reference numbers of the US store's product links on a page."""
    return {m[1].upper() for a in BeautifulSoup(html, "html.parser").find_all("a", href=True) if (m := US_PRODUCT.search(a["href"]))}

def us_price(html):
    """The watch's own price on a US product page: the banner amounts ($30 off, $850 offers) appear once, the price repeats."""
    text = BeautifulSoup(html, "html.parser").get_text("\n", strip=True)
    n = {}
    for m in AMT.finditer(text):
        v = int(m[1].replace(",", ""))
        if v >= 40: n[v] = n.get(v, 0) + 1
    best = sorted(n.items(), key=lambda kv: (-kv[1], -kv[0]))
    return float(best[0][0]) if best and best[0][1] >= 2 else None

US_LABELS = {"Case Width": "Case diameter", "Lug Width": "Lug width", "Case Material": "Case material", "Water Resistance": "Water resistance",
             "Band Type": "Strap", "Dial": "Dial color", "Movement": "Movement"}

def us_table(lines):
    """{label: value} from the US page's 'Additional Details' block, where a label, ':' and the value are separate lines."""
    out, start = {}, (lines.index("Additional Details") if "Additional Details" in lines else 0)
    mat_next = False
    for k in range(start, len(lines) - 2):
        l = lines[k]
        if lines[k + 1] == ":" and l and l not in out: out[l] = lines[k + 2]
        if l == "Crystal" and lines[k + 1] == "Material" and lines[k + 2] == ":" and k + 3 < len(lines): out.setdefault("Crystal", lines[k + 3])
    return out

def us_price_from(lines, html=None):
    for l in lines:
        m = re.match(r"current price\s*\$\s?([\d,]+(?:\.\d\d)?)", l, re.I)
        if m: return float(m[1].replace(",", ""))
    return us_price(html) if html else None

def us_product(url, html, lines, eu=None):
    """Shopify-shaped dict from a US product page; `eu` is the European spec table (when the reference exists there) for thickness, calibre, power reserve."""
    t = us_table(lines)
    if "Case Width" not in t: return None
    title = next((l.split(" | ")[0].strip() for l in lines[:6] if " | CITIZEN" in l.upper()), "")
    ref = t.get("Model", "").strip()
    if not title or not ref: return None
    rows = []
    for k, label in US_LABELS.items():
        v = t.get(k)
        if not v: continue
        if k == "Water Resistance":
            m = re.search(r"WR\s?(\d+)", v) or re.search(r"(\d+)\s*bar", v, re.I)
            if m: v = f"{int(m[1])} m" if "WR" in m[0].upper() else f"{int(m[1]) * 10} m"
        if k == "Movement":
            cal = v.split()[0] if re.match(r"[A-Z]\d{3,4}", v) else ""
            kind = "Solar" if re.search(r"eco-?drive", v, re.I) else ("Automatic" if re.search(r"automatic|mechanical", v, re.I) else v)
            v = kind + (f", Caliber {cal}" if cal else "")
        rows.append(f"{label}: {v}")
    if t.get("Crystal"): rows.append(f"Crystal: {t['Crystal']}")
    for k, label in (("Height", "Thickness"), ("Power Reserve", "Power reserve")):
        if eu and eu.get(k): rows.append(f"{label}: {eu[k]}")
    soup = BeautifulSoup(html, "html.parser")
    imgs = [urljoin(url, i["src"]) for i in soup.find_all("img", src=True) if ref.lower().replace("-", "") in i["src"].lower().replace("-", "")]
    return {"title": title, "handle": ref.lower(), "tags": [], "product_type": "", "body_html": "".join(f"<p>{r}</p>" for r in rows),
            "variants": [{"title": "Default Title", "price": us_price_from(lines, html), "available": True}],
            "images": [{"src": i} for i in dict.fromkeys(imgs)][:4], "options": []}

def scrape(label, name, site, outdir, skipped, images=True, limit=None, country=None, session=None):
    """US store first: its references are the catalogue, its price and link are the buy side. Specs come from the same reference on
    the European shop. European references with no US page are kept in citizen_europe_only.json for a later 'Europe only' listing."""
    import json, pathlib, scraper as S, browser_adapter as B
    out, eu_only, no_eu = [], [], []
    try:
        with (session or B.Session()) as sess:
            home = sess.render(US + "/", scrolls=1)
            cats = sorted({urljoin(US, a["href"]) for a in BeautifulSoup(home, "html.parser").find_all("a", href=True) if "/us/en/collection/" in a["href"]})
            us, cut = {}, False
            for c in cats:
                try: h = sess.render(c, scrolls=8)
                except B.Challenge: raise
                except Exception: continue
                for r in us_refs(h): us.setdefault(r, f"{US}/us/en/product/{r}")
                if limit and len(us) >= limit * 2: cut = True; break
            S.log(f"{label}: {len(us)} US product references found in {len(cats)} collections")
            eu = {}
            for start in START:
                try: h = sess.render(start, scrolls=8)
                except B.Challenge: raise
                except Exception: continue
                for u in product_links(h, start): eu.setdefault(u.rstrip("/").rsplit("/", 1)[1].upper(), u)
            S.log(f"{label}: {len(eu)} European product references found")
            S.log(f"{label}: US sample {sorted(us)[:12]}; in EU list: {[r for r in sorted(us) if r in eu][:12]}; EU sample {sorted(eu)[:12]}")
            for ref, uus in sorted(us.items()):
                if S.out_of_time(): skipped.append(f"{label}: NOTE stopped on the time budget"); break
                try: hus = sess.render(uus, scrolls=2)
                except B.Challenge: raise
                except Exception: no_eu.append(ref); continue
                lines = S.page_lines(hus)
                extra = None
                if ref in eu:
                    try: extra = table(S.page_lines(sess.render(eu[ref], scrolls=1)))
                    except B.Challenge: raise
                    except Exception: extra = None
                p = us_product(uus, hus, lines, extra)
                if not p: no_eu.append(ref); continue
                rec = S.to_record(name, US, p, "USD", None, country)
                rec["url"] = uus
                if images: S.download_images(rec, outdir)
                else: rec["image"] = None
                out.append(rec)
                if limit and len(out) >= limit: break
            if not cut:
                eu_only = [{"reference": r, "url": u} for r, u in sorted(eu.items()) if r not in us]
    except Exception as e:
        skipped.append(f"{label}: Citizen read failed ({type(e).__name__}: {str(e)[:120]})")
    d = pathlib.Path(outdir); d.mkdir(parents=True, exist_ok=True)
    (d / "citizen_europe_only.json").write_text(json.dumps({"europe_only": eu_only, "us_pages_unreadable": no_eu}, indent=1))
    S.log(f"{label}: {len(out)} read, {sum(1 for r in out if r.get('price'))} with a US price, {len(eu_only)} Europe-only, {len(no_eu)} US pages unreadable")
    if not out: skipped.append(f"{label}: no products read")
    return out
