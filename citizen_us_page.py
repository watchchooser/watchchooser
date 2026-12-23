import browser_adapter as B, scraper as S
with B.Session() as s:
    for ref in ("AT8294-59E", "AW0081-54L"):
        L = S.page_lines(s.render(f"https://www.citizenwatch.com/us/en/product/{ref}", scrolls=3))
        i = L.index("Specifications") if "Specifications" in L else 0
        print("SPEC", ref, " || ".join(L[i:i+80]))
        print("TITLE", ref, " || ".join(L[:14]))
