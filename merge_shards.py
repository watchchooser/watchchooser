"""Merge the shard-N artifacts of a scrape run into watches.json, images/ and skipped.txt.

Used by the "Scrape watches" merge job and by "Publish scrape results" (which re-publishes an
earlier run's shards when its final push failed).  Usage: python3 merge_shards.py [shards_dir] [--light]
--light: the shards come from the weekly light scrape, so brands they do not contain keep their last records.
"""
import collections, datetime, json, os, pathlib, shutil, sys
import nonwatch

def load_previous(path="watches.json"):
    try:
        from build_site import load_watches
        return load_watches(path)
    except (OSError, ValueError, KeyError):
        return []

def _skipped_brands():
    p = pathlib.Path(__file__).with_name("skip_brands.txt")
    return {l.strip().lower() for l in p.read_text().splitlines() if l.strip() and not l.startswith("#")} if p.exists() else set()

def _registry(path="brands.json"):
    try:
        names = {(r.get("name") or "").lower() for r in json.loads(pathlib.Path(path).read_text())}
    except (OSError, ValueError):
        return None
    from registry_check import curated_brands
    return names | {r["name"].lower() for r in curated_brands()}

def compare(previous, watches, today=None, registry=None):
    """(watches, report lines, fatal reason or None). A brand that had watches last time and produced none now keeps
    its last scraped watches, marked `stale` with the date they were first carried over: an empty brand is almost
    always a blocked or broken fetch, not a maker that stopped selling everything. A catalogue that shrank by more
    than a quarter is refused outright (a failed shard, a parser regression)."""
    today = today or datetime.date.today().isoformat()
    if not previous: return watches, ["no previous scrape to compare with"], None
    old_n, new_n = collections.Counter(w.get("brand") for w in previous), collections.Counter(w.get("brand") for w in watches)
    skip = _skipped_brands()
    lines, carried = [], []
    for b, n in sorted(old_n.items(), key=lambda x: -x[1]):
        m = new_n.get(b, 0)
        if m == 0 and (b or "").lower() not in skip and (registry is None or (b or "").lower() in registry):
            keep = [{**w, "stale": w.get("stale") or today} for w in previous if w.get("brand") == b]
            carried += keep
            lines.append(f"{b}: none this time (had {n}); kept the last scraped watches")
        elif n >= 10 and m < 0.5 * n:
            lines.append(f"{b}: {m} watches, down from {n}")
    for b, m in new_n.items():
        if b not in old_n and m: lines.append(f"{b}: new, {m} watches")
    total_old, total_new = len(previous), len(watches)
    lines.insert(0, f"{total_new:,} watches from {len(new_n)} brands (last time {total_old:,} from {len(old_n)})"
                    + (f"; {len(carried)} watches of {len({w['brand'] for w in carried})} brands carried over" if carried else ""))
    # brands carried over count: a failed shard loses whole brands, which the carry-over already keeps; a parser
    # regression loses part of every brand, which it doesn't
    fatal = f"only {total_new:,} watches, down from {total_old:,}" if total_new + len(carried) < 0.75 * total_old else None
    return watches + carried, lines, fatal

def with_untouched_brands(previous, watches):
    """Weekly light scrape: only Shopify stores were re-read, so every brand the shards did not return keeps its
    last records exactly as they were (no `stale` mark: it was never asked, unlike a brand that came back empty)."""
    done = {w.get("brand") for w in watches}
    return watches + [w for w in previous if w.get("brand") not in done]

def reread_shrink(previous, new, ratio=0.5):
    """Brands that were read again but came back with less than `ratio` of what they had (a blocked or half-failed
    read of one brand): [(brand, old, new)]. Used for a run of a few brands, where nothing else could catch it."""
    old_n, new_n = collections.Counter(w.get("brand") for w in previous), collections.Counter(w.get("brand") for w in new)
    return [(b, old_n[b], n) for b, n in new_n.items() if old_n.get(b, 0) >= 10 and n < ratio * old_n[b]]

EVENTS_FILE = "stock_events.json"
EVENTS_KEEP = 40000

def stock_changes(previous, watches, today):
    """Events for listings whose stock changed since the last scrape: [{d, url, brand, name, e}] with e = "sold_out" (was
    available, now not), "back" (was sold out, now available) or "new_sold_out" (first seen already sold out)."""
    prev = {w.get("url"): w for w in previous if w.get("url")}
    out = []
    for w in watches:
        u = w.get("url")
        if not u or w.get("stale") or w.get("available") is None: continue
        p = prev.get(u)
        if p is None: e = "new_sold_out" if w["available"] is False else None
        elif p.get("available") is None or p.get("stale"): e = None
        elif p["available"] and not w["available"]: e = "sold_out"
        elif not p["available"] and w["available"]: e = "back"
        else: e = None
        if e: out.append({"d": today, "url": u, "brand": w.get("brand"), "name": w.get("name"), "e": e})
    return out

def log_stock(previous, watches, path=EVENTS_FILE, today=None):
    today = today or datetime.date.today().isoformat()
    try: log = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError): log = []
    new = stock_changes(previous, watches, today)
    log = (log + new)[-EVENTS_KEEP:]
    pathlib.Path(path).write_text(json.dumps(log, separators=(",", ":"), ensure_ascii=False))
    return len(new)

def main(root="shards", light=False, only=False):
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
    if only:                  # a run of a few brands is small by design: the catalogue floor does not apply
        if not real: sys.exit("no watches came back from the brands that were read; refusing to replace watches.json")
    elif len(real) < 1000:    # a broken run must not wipe the catalogue
        sys.exit(f"only {len(watches)} watches in {len(shards)} shard(s); refusing to replace watches.json")
    previous = load_previous()
    if only:
        shrunk = reread_shrink(previous, watches)
        if shrunk and not os.environ.get("ALLOW_SHRINK"):
            sys.exit("; ".join(f"{b}: {n} watches, down from {o}" for b, o, n in shrunk) + "; refusing to replace its watches (set ALLOW_SHRINK=1 to accept)")
    if light or only: watches = with_untouched_brands(previous, watches)
    watches, lines, fatal = compare(previous, watches, registry=_registry())
    skipped_sections.append("=== compared with the last scrape ===\n" + "\n".join(lines))
    print("\n".join(lines))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f: f.write("## Compared with the last scrape\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")
    if fatal and not os.environ.get("ALLOW_SHRINK"):
        sys.exit(fatal + "; refusing to replace watches.json (set ALLOW_SHRINK=1 to accept)")
    n_stock = log_stock(previous, watches)
    print(f"{n_stock} stock changes logged in {EVENTS_FILE}")
    pathlib.Path("watches.json").write_text(json.dumps(watches, indent=1, ensure_ascii=False))
    pathlib.Path("skipped.txt").write_text("\n\n".join(skipped_sections) + "\n")
    print(f"Merged {len(watches)} watches from {len(shards)} shard(s) into watches.json")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(*args[:1], light="--light" in sys.argv, only="--only" in sys.argv)
