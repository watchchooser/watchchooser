"""Merge the shard-N artifacts of a scrape run into watches.json, images/ and skipped.txt.

Used by the "Scrape watches" merge job and by "Publish scrape results" (which re-publishes an
earlier run's shards when its final push failed).  Usage: python3 merge_shards.py [shards_dir]
"""
import json, pathlib, shutil, sys
import nonwatch

def main(root="shards"):
    shards = sorted(pathlib.Path(root).glob("shard-*"))
    if not shards: sys.exit(f"no shard-* folders under {root}/")
    watches, skipped_sections, seen = [], [], set()
    images_out = pathlib.Path("images"); images_out.mkdir(exist_ok=True)
    for sd in shards:
        wj = sd / "watches.json"
        if not wj.exists(): wj = sd / "watches.json.partial"     # shard was cut off: use what it saved
        if wj.exists():
            for w in json.loads(wj.read_text()):
                key = w.get("url") or id(w)
                if key in seen: continue
                seen.add(key); watches.append(w)
        img = sd / "images"
        if img.is_dir():
            for f in img.iterdir():
                if not (images_out / f.name).exists(): shutil.copy2(f, images_out / f.name)
        sk = sd / "skipped.txt"
        if sk.exists(): skipped_sections.append(f"=== {sd.name} ===\n" + sk.read_text())
    real, flagged = nonwatch.filter_watches(watches)             # kept in the data: the build holds them for /admin
    if flagged: skipped_sections.append(f"=== not watches ===\n{len(flagged)} products held for admin review (nonwatch.py)")
    if len(real) < 1000:      # a broken run must not wipe the catalogue
        sys.exit(f"only {len(watches)} watches in {len(shards)} shard(s); refusing to replace watches.json")
    pathlib.Path("watches.json").write_text(json.dumps(watches, indent=1, ensure_ascii=False))
    pathlib.Path("skipped.txt").write_text("\n\n".join(skipped_sections) + "\n")
    print(f"Merged {len(watches)} watches from {len(shards)} shard(s) into watches.json")

if __name__ == "__main__":
    main(*sys.argv[1:2])
