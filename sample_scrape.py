#!/usr/bin/env python3
"""Quick end-to-end test: visit EVERY brand in brands.json and scrape only a few watches from each.

  python sample_scrape.py                 # 2 watches per brand, all brands, Shopify + non-Shopify
  python sample_scrape.py --per-brand 3   # 3 per brand
  python sample_scrape.py --letters A        # only brands starting with A
  python sample_scrape.py --letters A-H     # A through H
  python sample_scrape.py --tier mainstream --limit 10
  python sample_scrape.py --no-images     # faster

Writes sample.json (and shares images/ with the real catalog). It never touches watches.json.
View it at  http://localhost:8000/index.html?data=sample.json
Any other scraper.py flag works too (for example --workers 8).
"""
import sys, pathlib
import scraper

if not pathlib.Path("brands.json").exists():
    sys.exit("brands.json not found. Run  python build_brands.py  first (or  python build_brands.py --limit 20  to try it).")
args = sys.argv[1:]
defaults = [("--registry", "brands.json"), ("--per-brand", "2"), ("--out", "sample.json"), ("--workers", "8")]
for flag, val in defaults:
    if flag not in args: args += [flag, val]
if "--generic" not in args: args.append("--generic")
sys.argv = ["scraper.py"] + args
scraper.main()
