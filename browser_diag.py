"""Diagnostic: for brands the browser adapter could not read, show what the rendered pages contain. Prints only; saves nothing."""
import json, re, sys, time, pathlib
import scraper as S, generic_adapter as G, browser_adapter as B
NAMES = [n.strip() for n in sys.argv[1].split("|")]
reg = {r["name"]: r for r in json.loads(pathlib.Path("brands.json").read_text())}
for c in S.curated_brands(): reg.setdefault(c["name"], {"name": c["name"], "website": c.get("site")})
S.DELAY = 1.0
for name in NAMES:
    r = reg.get(name)
    print(f"\n######## {name}  {r and r.get('website')}", flush=True)
    if not r or not r.get("website"): print("no website"); continue
    site = G.working_address(r["website"])
    try:
        with B.Session() as ss:
            deadline = time.time() + 150
            cands = B.discover(ss, site, [], deadline)
            print(f"{len(cands)} candidates; sample: {cands[:6]}")
            pick = cands[:3] + cands[len(cands)//2: len(cands)//2 + 2]
            for u in dict.fromkeys(pick):
                try: html = ss.render(u)
                except Exception as e: print("  RENDER FAIL", u, repr(e)[:100]); continue
                text = S.spec_text(html); lines = S.page_lines(html)
                ld = G.jsonld_products(html)
                og = re.search(r'property="og:type"[^>]+content="([^"]+)"', html or "")
                d = G.product_from_page(u, html)
                sp = S.parse_specs(text) if text else {}
                print(f"  {u}\n    html={len(html)} lines={len(lines)} specblock={len(text)} jsonld_products={len(ld)} og:type={og and og.group(1)} product_from_page={'YES '+str(d['name'])[:40] if d else 'None'}")
                print(f"    parsed={ {k: v for k, v in sp.items() if v} }")
                print(f"    specblock_head={text[:200]!r}")
                if not d: print(f"    first_lines={[l[:60] for l in lines[:12]]}")
    except Exception as e:
        print("  FAILED", repr(e)[:200])
