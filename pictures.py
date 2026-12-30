"""Watches (and colourways) with no picture, and the pictures the admin adds for them.

The admin reviews them in /admin/pictures (dist/admin/missing-pictures.json) and pastes the address of a web page or of a
picture. The link is saved in the D1 table image_links and shown on the site at once (GET /api/overrides -> images). It is
baked into the pages only when the admin presses "Publish pictures": that records a time in the D1 table pictures_publish,
the sync workflow sees it and starts a deploy, and the deploy copies the saved links into image_links.json, where apply()
lays them over the watches. The watches stay on the public site meanwhile.

A link is keyed by (watch id, variant): variant "" is the watch's own picture, otherwise the colourway's slug `s`
(or its name when it has none). The url "none" means: the picture found was not of the watch (a shop logo, a dead link), show
our own logo instead. Such a watch counts as having no picture, so it is listed in /admin/pictures until a real one is added.
"""
import json, pathlib

LINKS_FILE = "image_links.json"


def vkey(v):
    """Stable key of a variant: its slug, else its name."""
    return v.get("s") or v.get("name") or ""


def has_pic(x):
    return bool(x.get("image") or x.get("image_url"))


NO_PICTURE = "none"


def load_links(path=LINKS_FILE):
    """[{id, v, url}] from the copy of the saved links (missing or broken file -> none)."""
    try:
        raw = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return []
    return [l for l in raw if isinstance(l, dict) and l.get("id") and l.get("url")]


def load_marker(path="pictures_publish.txt"):
    """When the admin last pressed "Publish pictures" (text from the deploy's copy of /api/overrides; none -> "")."""
    try:
        return pathlib.Path(path).read_text().strip()
    except OSError:
        return ""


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
        old, new = target.get("image") or target.get("image_url"), None if l["url"] == NO_PICTURE else l["url"]
        same = [] if l.get("v") or not old else [v for v in w.get("variants") or [] if (v.get("image") or v.get("image_url")) == old]
        for t in [target] + same:             # colourways showing the same wrong picture change with it
            t["image_url"], t["image"] = new, None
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
