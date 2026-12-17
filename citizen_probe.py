"""One-off probe (not part of the site build): print what citizen.com.hk's pages look like so the reader can be written."""
import re, sys, requests
from bs4 import BeautifulSoup
H = {"User-Agent": "Mozilla/5.0 (compatible; WatchChooserBot/1.0; +https://watchchooser.com)"}
def get(u):
    r = requests.get(u, headers=H, timeout=40); print("GET", u, r.status_code, len(r.text)); return r
base = "https://www.citizen.com.hk"
for sm in (base + "/sitemap.xml", base + "/html/en/sitemap.xml", base + "/robots.txt"):
    try:
        r = get(sm); print(r.text[:1500].replace("\n", " | "))
    except Exception as e: print("ERR", sm, e)
r = get(base + "/html/en/"); s = BeautifulSoup(r.text, "html.parser")
links = sorted({a["href"] for a in s.find_all("a", href=True)})
print("LINKS", len(links)); [print(" ", l) for l in links[:120]]
prod = [l for l in links if re.search(r"product|watch|collection|series|model", l, re.I)]
print("PRODUCT-LIKE", prod[:40])
