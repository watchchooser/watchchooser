"""Split watches.json into size-limited parts so no single file exceeds Cloudflare
Pages' 25 MiB per-file limit, and rewrite watches.json itself as a small manifest
{"parts": [...]} that index.html already knows how to load and concatenate.

Usage: python3 split_watches.py [source.json]
"""
import json
import pathlib
import sys

MAX_BYTES = 18 * 1024 * 1024  # well under the 25 MiB cap, to leave room for growth


def main():
    src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "watches.json")
    watches = json.loads(src.read_text())
    if isinstance(watches, dict) and "parts" in watches:
        print("watches.json is already a manifest; nothing to split (run against a raw array).")
        return

    parts = []
    chunk = []
    chunk_bytes = 4  # "[\n" ... "\n]"
    idx = 0

    def flush():
        nonlocal chunk, chunk_bytes, idx
        if not chunk:
            return
        fname = f"watches-{idx}.json"
        # one watch per line: still plain JSON, but git can store the next scrape as a small change
        # (line deltas) instead of a whole new 18 MB blob per part
        pathlib.Path(fname).write_text("[\n" + ",\n".join(json.dumps(w, ensure_ascii=False, separators=(",", ":")) for w in chunk) + "\n]\n")
        parts.append(fname)
        idx += 1
        chunk = []
        chunk_bytes = 2

    for w in watches:
        piece_bytes = len(json.dumps(w, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) + 1
        if chunk and chunk_bytes + piece_bytes > MAX_BYTES:
            flush()
        chunk.append(w)
        chunk_bytes += piece_bytes
    flush()

    # remove any stale parts from a previous run that produced more/fewer files
    for old in pathlib.Path(".").glob("watches-*.json"):
        if old.name not in parts:
            old.unlink()

    pathlib.Path("watches.json").write_text(json.dumps({"parts": parts}, ensure_ascii=False))
    sizes = [round(pathlib.Path(p).stat().st_size / 1024 / 1024, 1) for p in parts]
    print(f"Split {len(watches)} watches into {len(parts)} part(s): {list(zip(parts, sizes))} MiB")


if __name__ == "__main__":
    main()
