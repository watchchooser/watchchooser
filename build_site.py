"""Build dist/, the only folder published to Cloudflare Pages.

Only what the site needs goes in: index.html, a slimmed watches.json and the thumbnails it points at.
Scraper code, brands.json and the rest of the repo are not published.
Pages rejects any single file over 25 MiB, so data bigger than LIMIT is split into watches-1.json, watches-2.json ...
and watches.json becomes {"parts": [...]}, which index.html knows how to load.
"""
import json, pathlib, shutil, sys

DROP_WATCH = {"images", "source", "spec_source"}   # gallery photos etc. aren't shown on the site
DROP_VARIANT = {"sku"}
LIMIT = 20 * 1024 * 1024        # one file may not pass this; bigger data is split into parts (Pages allows 25 MiB)

def slim(watches):
    out = []
    for w in watches:
        w = {k: v for k, v in w.items() if k not in DROP_WATCH}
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
    watches = slim(load_watches())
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
    shutil.copy("index.html", dist / "index.html")
    if pathlib.Path("images").is_dir(): shutil.copytree("images", dist / "images")
    n = sum(1 for _ in dist.rglob("*") if _.is_file())
    print(f"dist/: {n} files, {len(watches)} watches in {parts} data file(s), largest {biggest/2**20:.1f} MiB")

if __name__ == "__main__":
    main(*sys.argv[1:2])
