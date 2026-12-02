"""Turn one shard artifact from an old scrape run (full-size images, old code) into the current format.

usage: python3 recover_shard.py SHARD_DIR OUT_DIR

- drops brands that look like resellers (their titles name 4+ other well-known brands) and anything in skip_brands.txt
- photos on hosts a visitor's browser can link to straight away keep only the link (image = None)
- photos on blocked hosts become 400px WebP thumbnails in OUT_DIR/images
- gallery photos aren't shown on the site, so they stay as links
"""
import hashlib, json, pathlib, sys
from collections import defaultdict
from PIL import Image
import scraper as S

def thumb(shard, out, url, local):
    f = shard / local if local else None
    if not f or not f.is_file(): return None
    fn = hashlib.sha1(url.encode()).hexdigest()[:12] + ".webp"
    path = out / "images" / fn
    if not path.exists():
        try:
            im = Image.open(f); im.load(); im.thumbnail((S.THUMB_PX, S.THUMB_PX))
            im.convert("RGBA" if "A" in im.getbands() else "RGB").save(path, "WEBP", quality=70, method=6)
        except Exception:
            return None
    return f"images/{fn}"

def fixed(shard, out, url, local):
    if not url or S.hotlinkable(url): return None
    return thumb(shard, out, url, local)

def main(shard, out):
    shard, out = pathlib.Path(shard), pathlib.Path(out)
    (out / "images").mkdir(parents=True, exist_ok=True)
    src = next((p for p in (shard / "watches.json", shard / "watches.json.partial") if p.exists()), None)
    recs = json.loads(src.read_text()) if src else []
    names = defaultdict(list)
    for r in recs: names[r.get("brand") or ""].append(r.get("name"))
    skip_file = pathlib.Path("skip_brands.txt")
    listed = {x.strip().lower() for x in skip_file.read_text().splitlines() if x.strip() and not x.startswith("#")} if skip_file.exists() else set()
    dropped = {}
    for b, n in names.items():
        other = S.other_brands_in(n, b)
        if b.lower() in listed: dropped[b] = "on skip list"
        elif len(other) >= 4: dropped[b] = "titles mention " + ", ".join(sorted(other)[:6])
    keep = [r for r in recs if (r.get("brand") or "") not in dropped]
    for r in keep:
        r["image"] = fixed(shard, out, r.get("image_url"), r.get("image"))
        for v in r.get("variants") or []: v["image"] = fixed(shard, out, v.get("image_url"), v.get("image"))
        for im in r.get("images") or []: im["local"] = None
    (out / "watches.json").write_text(json.dumps(keep, ensure_ascii=False))
    (out / "dropped.json").write_text(json.dumps(dropped))
    thumbs = len(list((out / "images").iterdir()))
    print(f"{shard.name}: {len(recs)} watches read, {len(keep)} kept, {len(dropped)} reseller brands dropped, {thumbs} thumbnails")

if __name__ == "__main__":
    main(*sys.argv[1:3])
