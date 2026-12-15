"""Trial-run report: what the data-quality audit says about a fresh scrape of some brands (run by scrape-brands.yml on a branch).
Prints to the log and to the Actions summary: the implausible-spec issues left, and the specs of the first watches of each brand."""
import collections, json, os, sys
import audit, build_site as B, editorial, models, nonwatch, quality

def main(path="watches.json"):
    new = json.load(open(path))
    ws, _ = nonwatch.filter_watches(models.prepare(new))
    ws = B.slim(editorial.apply(ws))
    for w in ws: quality.reconcile(w)
    ws, _ = quality.dedupe(ws)
    ws = [w for w in ws if not w.get("_hold")]
    iss = audit.verified_filter([i for w in ws for i in audit.record_checks(w) if i["check"] in ("size", "price")])
    out = [f"scraped {len(new)} listings, {len(ws)} watches", f"size/price issues left: {len(iss)} {dict(collections.Counter(i['brand'] for i in iss))}"]
    out += [f"  {i['brand']} | {i['name'][:50]} | {i['detail']}" for i in iss[:40]]
    by = collections.defaultdict(list)
    for w in ws: by[w["brand"]].append(w)
    for b, l in sorted(by.items()):
        out.append(f"{b}: {len(l)} watches")
        for w in l[:2]: out.append(f"    {w['name'][:40]} | size {w.get('size')} l2l {w.get('l2l')} lug {w.get('lug')} thick {w.get('thick')} w {w.get('case_width')} price {w.get('price')}")
    text = "\n".join(out); print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"): open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("```\n" + text + "\n```\n")

if __name__ == "__main__": main(*sys.argv[1:])
