import citizen, browser_adapter as B, scraper as S
with B.Session() as s:
    for ref in ("AT8294-59E", "AW0081-54L", "BJ6560-53W"):
        h = s.render(f"https://www.citizenwatch.com/us/en/product/{ref}", scrolls=3)
        L = S.page_lines(h)
        print("PAGE", ref, len(L))
        for i, l in enumerate(L):
            if any(k in l.lower() for k in ("case", "diameter", "water", "movement", "caliber", "crystal", "thickness", "specification", "mm", "power reserve", "band")):
                print("  ", i, l[:110])
