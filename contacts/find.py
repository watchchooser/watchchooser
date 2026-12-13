"""One-off: find each brand's published contact email. Falls back to admin@<domain>."""
import csv, html, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse, unquote
import requests

UA = {"User-Agent": "WatchChooser contact finder (+http://watchchooser.com; admin@watchchooser.com)"}
EMAIL = re.compile(r"[a-z0-9._+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}", re.I)
JUNK = re.compile(r"\.(png|jpe?g|gif|webp|svg|css|js)$|example\.|domain\.com|yourdomain|youremail|@email\.com|sentry|wixpress|shopify\.com|schema\.org|godaddy|noreply|no-reply|^(john|jane)(\.doe)?@|^(privacy|legal|dpo|gdpr|abuse|webmaster|careers|jobs)@", re.I)
FREE = {"gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com"}
PREF = ["affiliat", "partner", "marketing", "press", "media", "hello", "info", "contact", "sales", "support", "service"]
PATHS = ["/pages/contact", "/pages/contact-us", "/contact", "/contact-us", "/pages/about", "/pages/affiliate"]

def domain(url):
    h = (urlparse(url).hostname or "").lower()
    return re.sub(r"^(www2?|us|en|shop|store)\.(?=[^.]+\.)", "", h)

def cf(hexs):
    b = bytes.fromhex(hexs)
    return bytes(x ^ b[0] for x in b[1:]).decode("utf-8", "ignore")

def emails(text):
    found = [cf(h) for h in re.findall(r'(?:data-cfemail="|email-protection#)([0-9a-f]{6,})', text)]
    t = unquote(html.unescape(text))
    t = re.sub(r"\s*[\[\(]\s*at\s*[\]\)]\s*", "@", t, flags=re.I)
    found += EMAIL.findall(t)
    return {e.lower().strip(".") for e in found if EMAIL.fullmatch(e.strip(".")) and not JUNK.search(e)}

def get(url):
    try:
        r = requests.get(url, headers=UA, timeout=12)
        return (r.url, r.text[:2_000_000]) if r.ok else None
    except Exception:
        return None

def pick(found, dom):
    name = dom.split(".")[0]
    ok = [e for e in found if e.split("@")[1] == dom or e.split("@")[1].split(".")[0] == name
          or (e.split("@")[1] in FREE and name.replace("-", "") in e.split("@")[0].replace(".", ""))]
    rank = lambda e: (next((i for i, p in enumerate(PREF) if p in e.split("@")[0]), len(PREF)), len(e), e)
    return min(ok, key=rank) if ok else None

def has_mail(dom):
    out = subprocess.run(["dig", "+short", "MX", dom], capture_output=True, text=True).stdout.strip()
    return bool(out) and out not in ("0 .",)

def one(row):
    site = row["Website"]
    dom = domain(site)
    found, aff = {}, ""
    if dom:
        home = get(site)
        base = home[0] if home else site
        urls = [urljoin(base, p) for p in PATHS]
        if home:
            for href in re.findall(r'href=["\']([^"\']+)["\']', home[1]):
                if re.search(r"contact|affiliate|wholesale|press", href, re.I) and not href.startswith(("mailto:", "#")):
                    u = urljoin(base, html.unescape(href))
                    if domain(u) == dom:
                        urls.append(u)
        pages = [home] if home else []
        for u in list(dict.fromkeys(urls))[:10]:
            p = get(u)
            if p:
                pages.append(p)
        for url, text in pages:
            if not aff and re.search(r"affiliate", urlparse(url).path, re.I):
                aff = url
            for e in emails(text):
                found.setdefault(e, url)
    best = pick(found, dom)
    row["Email"] = best or (f"admin@{dom}" if dom else "")
    row["Source"] = "published" if best else ("guessed" if dom else "no website")
    row["Found on"] = found.get(best, "")
    row["Domain accepts mail"] = "yes" if dom and has_mail(dom) else "no"
    row["Affiliate page"] = aff
    return row

def main():
    for name in ("product_list", "affiliate"):
        rows = list(csv.DictReader(open(f"contacts/{name}.csv", encoding="utf-8-sig")))
        with ThreadPoolExecutor(24) as ex:
            rows = list(ex.map(one, rows))
        with open(f"contacts/{name}_emails.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(name, len(rows), {s: sum(r["Source"] == s for r in rows) for s in ("published", "guessed", "no website")})

if __name__ == "__main__":
    main()
