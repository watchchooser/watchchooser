"""Build dist/, the only folder published to Cloudflare Pages.

Only what the site needs goes in: index.html, a slimmed watches.json and the thumbnails it points at.
Scraper code, brands.json and the rest of the repo are not published.
Pages rejects any single file over 25 MiB, so data bigger than LIMIT is split into watches-1.json, watches-2.json ...
and watches.json becomes {"parts": [...]}, which index.html knows how to load.
"""
import hashlib, json, pathlib, shutil, sys
from specs_ext import enrich_record
import editorial

DROP_WATCH = {"images", "source", "spec_source"}   # gallery photos etc. aren't shown on the site
DROP_VARIANT = {"sku"}
PAGES = ("index.html", "watch.html", "compare.html", "admin.html", "fields.js", "_headers")   # everything the browser loads
LIMIT = 20 * 1024 * 1024        # one file may not pass this; bigger data is split into parts (Pages allows 25 MiB)

def watch_id(url):
    """Short stable id for links and corrections (same url -> same id across rebuilds)."""
    return hashlib.sha1(url.encode()).hexdigest()[:12]

def slim(watches):
    out = []
    for w in watches:
        w = enrich_record({k: v for k, v in w.items() if k not in DROP_WATCH})
        w["id"] = watch_id(w.get("url") or w.get("brand", "") + w.get("name", ""))
        if w.get("variants"):
            w["variants"] = [{k: v for k, v in x.items() if k not in DROP_VARIANT} for x in w["variants"]]
        out.append(w)
    return out

def load_watches(path="watches.json"):
    """watches.json at the repo root may be a plain array, or (since the scraper started
    splitting its output to stay under Cloudflare Pages' 25 MiB/file limit) a manifest
    {"parts": [...]} pointing at the real arrays. Either way, return one flat list."""
    raw = json.loads(pathlib.Path(path).read_text())
    if isinstance(raw, dict) and "parts" in raw:
        watches = []
        for part in raw["parts"]:
            watches += json.loads(pathlib.Path(part).read_text())
        return watches
    return raw

def main(dist="dist"):
    dist = pathlib.Path(dist)
    if dist.exists(): shutil.rmtree(dist)
    dist.mkdir(parents=True)
    watches = slim(editorial.apply(load_watches()))   # review values first, so calibre rules can use them
    data = json.dumps(watches, ensure_ascii=False, separators=(",", ":"))
    size = len(data.encode())
    if size <= LIMIT:
        (dist / "watches.json").write_text(data)
        parts = 1
    else:
        parts = -(-size // LIMIT) + 1                       # a spare part so none comes near the limit
        step = -(-len(watches) // parts)
        names = []
        for i in range(parts):
            chunk = watches[i * step:(i + 1) * step]
            if not chunk: continue
            names.append(f"watches-{len(names) + 1}.json")
            (dist / names[-1]).write_text(json.dumps(chunk, ensure_ascii=False, separators=(",", ":")))
        parts = len(names)
        (dist / "watches.json").write_text(json.dumps({"parts": names}))
    biggest = max(p.stat().st_size for p in dist.glob("watches*.json"))
    if biggest > 24 * 1024 * 1024: sys.exit(f"a data file is {biggest/2**20:.1f} MiB; Pages allows 25 MiB per file")
    for page in PAGES:
        if pathlib.Path(page).exists(): shutil.copy(page, dist / page)
    if pathlib.Path("images").is_dir(): shutil.copytree("images", dist / "images")
    n = sum(1 for _ in dist.rglob("*") if _.is_file())
    print(f"dist/: {n} files, {len(watches)} watches in {parts} data file(s), largest {biggest/2**20:.1f} MiB")

if __name__ == "__main__":
    main(*sys.argv[1:2])
