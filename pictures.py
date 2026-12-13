"""Watches (and colourways) with no picture, and the pictures the admin adds for them.

The admin reviews them in /admin/pictures (dist/admin/missing-pictures.json) and pastes the address of a web page or of a
picture. The link is saved in the D1 table image_links, shown on the site at once (GET /api/overrides -> images) and baked
into the next build: the deploy workflow copies the saved links into image_links.json, and apply() lays them over the
watches. The watches stay on the public site meanwhile.

A link is keyed by (watch id, variant): variant "" is the watch's own picture, otherwise the colourway's slug `s`
(or its name when it has none).
"""
import hashlib, json, pathlib

LINKS_FILE = "image_links.json"


def vkey(v):
    """Stable key of a variant: its slug, else its name."""
    return v.get("s") or v.get("name") or ""


def has_pic(x):
    return bool(x.get("image") or x.get("image_url"))


def load_links(path=LINKS_FILE):
    """[{id, v, url}] from the copy of the saved links (missing or broken file -> none)."""
    try:
        raw = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return []
    return [l for l in raw if isinstance(l, dict) and l.get("id") and l.get("url")]


def links_hash(links):
    """Short fingerprint of a set of links: the build stores it in the site, the sync workflow compares it."""
    rows = sorted([l["id"], l.get("v") or "", l["url"]] for l in links)
    return hashlib.sha1(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()[:16]


def apply(watches, links):
    """Lay the saved pictures over the watches. Returns (applied, stale): stale = links whose watch or colourway is gone."""
    by = {w.get("id"): w for w in watches}
    applied, stale = 0, []
    for l in links:
        w = by.get(l["id"])
        if not w:
            stale.append(l)
            continue
        target = w
        if l.get("v"):
            target = next((v for v in w.get("variants") or [] if vkey(v) == l["v"]), None)
            if target is None:
                stale.append(l)
                continue
        target["image_url"] = l["url"]
        target["image"] = None
        applied += 1
    return applied, stale


def missing(watches):
    """Everything the admin should look at: a watch with no picture of its own (whatever its colourways show), and every
    colourway that has none of its own. Returns [{id, v, brand, name, variant, url, page, own}] (own: the watch has a picture)."""
    out = []
    for w in watches:
        own = has_pic(w)
        base = {"id": w.get("id"), "brand": w.get("brand"), "name": w.get("name"), "url": w.get("url"), "page": w.get("p"), "own": own}
        if not own:
            out.append({**base, "v": "", "variant": ""})
        for v in w.get("variants") or []:
            if has_pic(v):
                continue
            if not own and not v.get("s"):
                continue            # a size/strap option of a watch that is already listed without a picture
            out.append({**base, "v": vkey(v), "variant": v.get("name") or "", "url": v.get("url") or w.get("url"),
                        "page": (w.get("p") + "?v=" + v["s"]) if w.get("p") and v.get("s") else w.get("p")})
    return out
