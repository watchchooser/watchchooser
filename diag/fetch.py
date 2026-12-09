"""Fetch sample product pages (and Shopify .js product JSON) for offline diagnosis. One request per second per host."""
import pathlib, time, hashlib, json, sys, collections
from urllib.parse import urlparse
import requests
sys.path.insert(0, ".")
import scraper
out = pathlib.Path("diag/out"); out.mkdir(parents=True, exist_ok=True)
last = collections.defaultdict(float); log = []
H = {"User-Agent": scraper.UA if hasattr(scraper, "UA") else "Mozilla/5.0 watchchooser-bot", "Accept-Language": "en-US,en;q=0.8"}
def get(u):
    h = urlparse(u).netloc; time.sleep(max(0, 1 - (time.time() - last[h]))); last[h] = time.time()
    return requests.get(u, headers=H, timeout=30)
for u in [l.strip() for l in open("diag/urls.txt") if l.strip()]:
    k = hashlib.md5(u.encode()).hexdigest()[:10]
    for suffix, url in [("html", u), ("json", u.split("?")[0].rstrip("/") + ".js" if "/products/" in u else None)]:
        if not url: continue
        try:
            r = get(url); (out / f"{k}.{suffix}").write_bytes(r.content)
            log.append({"url": url, "key": k, "kind": suffix, "status": r.status_code, "bytes": len(r.content), "final": r.url})
        except Exception as e:
            log.append({"url": url, "key": k, "kind": suffix, "error": str(e)[:200]})
    try:
        r = get(u); html = r.text
        en = scraper.english_of(u, html)
        sp = scraper.parse_specs(scraper.spec_text(en or html))
        log[-1]["parsed"] = {k2: sp.get(k2) for k2 in ("size", "thick", "lug", "l2l", "wr", "mov", "mat")}
    except Exception as e:
        log[-1]["parse_error"] = str(e)[:200]
json.dump(log, open("diag/out/log.json", "w"), indent=1)
print(json.dumps(log, indent=1)[:5000])
