import json, pathlib, scraper as S, citizen, browser_adapter as B
out = []; sk = []
class Stop(Exception): pass
# run only the list-building half: no product pages are read (limit large, time budget zero after lists)
orig = S.out_of_time
S.out_of_time = lambda: True
res = citizen.scrape("Citizen", "Citizen", "https://www.citizenwatch.com", "trial", sk, False, 600, "Japan")
print("LISTS", pathlib.Path("trial/citizen_europe_only.json").read_text())
