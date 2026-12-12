"""Find watches on the site for a news post: their page and a picture, as ready Markdown.
Usage: python3 news_links.py "Brand" [words from the model name]"""
import json, pathlib, sys
import build_site, seo_build

def find(brand, words=(), root=".", limit=8):
    root = pathlib.Path(root)
    live = json.loads((root / seo_build.LEDGER).read_text())["live"]
    by_id = {i: p for p, i in live.items()}
    out = []
    for part in json.loads((root / "watches.json").read_text())["parts"]:
        for w in json.loads((root / part).read_text()):
            if str(w.get("brand", "")).lower() != brand.lower() or not w.get("url"): continue
            if not all(x.lower() in str(w.get("name", "")).lower() for x in words): continue
            path = by_id.get(build_site.watch_id(w["url"]))
            if not path: continue                                # a colourway shown on another page, or not published yet
            pic = w.get("image_url") if str(w.get("image_url", "")).startswith("https:") else ("/" + w["image"] if w.get("image") else None)
            if pic: pic = pic.replace(" ", "%20").replace("(", "%28").replace(")", "%29")
            alt = w["name"] if w["name"].lower().startswith(brand.lower()) else f"{w['brand']} {w['name']}"
            out.append({"name": w["name"], "page": path, "picture": f"[![{alt.replace('[', '(').replace(']', ')')}]({pic})]({path})" if pic else None})
            if len(out) >= limit: return out
    return out

if __name__ == "__main__":
    for r in find(sys.argv[1], sys.argv[2:]): print(json.dumps(r, ensure_ascii=False))
