"""Diagnostic 2: spec formats on pages that parsed badly, and home-page links of sites with no candidates. Prints only."""
import json, re, sys, time, pathlib
import scraper as S, generic_adapter as G, browser_adapter as B
S.DELAY = 1.0
URLS = ["https://www.bulova.com/us/en/product/B7800", "https://www.midowatches.com/en/watches/collections/multifort/multifort-tv-35.html",
        "https://nomos-glashuette.com/en/watches/families/tangente/all-tangente-models", "https://www.blancpain.com/en/carrousel-incline",
        "https://www.perpetual-watch.com/regulator.html", "https://www.vacheron-constantin.com/us/en/watches/all-collections/overseas.html"]
SITES = ["https://www.neodewatches.com/", "https://takanowatch.jp/en/", "https://www.quietclub.com/", "https://www.sinn.de/en", "https://www.keatonmyrick.com/",
         "https://www.geniusxgenius.com/en/"]
KEY = re.compile(r"\b\d{1,3}(?:[.,]\d{1,2})?\s?mm\b|diameter|dimension|case|water|caliber|calibre|movement|lug|thickness|height|width", re.I)
with B.Session() as ss:
    for u in URLS:
        print(f"\n#### PAGE {u}", flush=True)
        for expand in (False, True):
            try: html = ss.render(u, expand=expand)
            except Exception as e: print("  render fail", repr(e)[:100]); break
            text = S.spec_text(html); sp = S.parse_specs(text)
            print(f"  expand={expand} opened={ss.opened if expand else 0} specblock={len(text)} parsed={ {k: v for k, v in sp.items() if v} }")
            if expand:
                lines = [l.strip() for l in S.page_lines(html) if KEY.search(l)]
                print("  key lines:", [l[:90] for l in lines[:30]])
    for u in SITES:
        print(f"\n#### SITE {u}", flush=True)
        try:
            html = ss.render(u, scrolls=2)
            links = B.links_in(html, u, u)
            print(f"  html={len(html)} anchors_in_dom={html.count('<a ')} same_site_links={len(links)} frames={html.count('<iframe')}")
            print("  sample:", links[:25])
            print("  title/text head:", re.sub(r"\s+", " ", S.spec_text(html))[:300])
            for sm in ("/sitemap.xml", "/robots.txt"):
                try: r = S.SESSION.get(u.split("/", 3)[0] + "//" + u.split("/", 3)[2] + sm, timeout=15); print("  ", sm, r.status_code, len(r.text))
                except Exception as e: print("  ", sm, "ERR", repr(e)[:60])
        except Exception as e: print("  FAILED", repr(e)[:150])
