import json
import pictures


def watch(i, **kw):
    return {"id": i, "brand": "B", "name": "N" + i, "url": "https://shop/x" + i, "p": f"/brands/b/n{i}/", **kw}


def test_apply_watch_and_variant_and_stale():
    ws = [watch("aaaaaa"), watch("bbbbbb", image_url="https://x/a.jpg", variants=[{"name": "Blue", "s": "blue"}, {"name": "Red"}])]
    links = [{"id": "aaaaaa", "v": "", "url": "https://x/1.jpg"}, {"id": "bbbbbb", "v": "blue", "url": "https://x/2.jpg"},
             {"id": "bbbbbb", "v": "Red", "url": "https://x/3.jpg"}, {"id": "zzzzzz", "v": "", "url": "https://x/4.jpg"},
             {"id": "bbbbbb", "v": "gone", "url": "https://x/5.jpg"}]
    done, stale = pictures.apply(ws, links)
    assert done == 3 and len(stale) == 2
    assert ws[0]["image_url"] == "https://x/1.jpg" and ws[0]["image"] is None
    assert ws[1]["variants"][0]["image_url"] == "https://x/2.jpg" and ws[1]["variants"][1]["image_url"] == "https://x/3.jpg"
    assert ws[1]["image_url"] == "https://x/a.jpg"


def test_missing_lists_watches_and_colourways():
    ws = [watch("aaaaaa", variants=[{"name": "Size S"}, {"name": "Blue", "s": "blue"}]),
          watch("bbbbbb", image_url="https://x/a.jpg", variants=[{"name": "Blue", "s": "blue", "image_url": "https://x/b.jpg"}, {"name": "Red", "s": "red"}, {"name": "L"}]),
          watch("cccccc", image="images/c.jpg")]
    m = pictures.missing(ws)
    keys = {(x["id"], x["v"]) for x in m}
    assert ("aaaaaa", "") in keys                      # no picture at all
    assert ("aaaaaa", "blue") in keys                  # a real colourway of it
    assert ("aaaaaa", "Size S") not in keys            # a size option is covered by its watch
    assert ("bbbbbb", "red") in keys and ("bbbbbb", "blue") not in keys
    assert not any(x["id"] == "cccccc" for x in m)
    red = next(x for x in m if x["v"] == "red")
    assert red["page"] == "/brands/b/nbbbbbb/?v=red" and red["own"]


def test_applied_pictures_leave_the_list():
    ws = [watch("aaaaaa")]
    pictures.apply(ws, [{"id": "aaaaaa", "v": "", "url": "https://x/1.jpg"}])
    assert pictures.missing(ws) == []


def test_load_links_and_marker(tmp_path):
    a = [{"id": "a", "v": "", "url": "u1"}, {"id": "b", "v": "x", "url": "u2"}]
    p = tmp_path / "l.json"
    p.write_text(json.dumps(a + [{"nope": 1}]))
    assert pictures.load_links(str(p)) == a
    assert pictures.load_links(str(tmp_path / "missing.json")) == []
    m = tmp_path / "m.txt"
    m.write_text("2026-12-13 18:50:00\n")
    assert pictures.load_marker(str(m)) == "2026-12-13 18:50:00"
    assert pictures.load_marker(str(tmp_path / "none.txt")) == ""


def test_a_wrong_picture_is_cleared_or_replaced_with_the_colourways_that_share_it():
    ws = [watch("aaaaaa", image_url="https://x/logo.png", variants=[{"name": "Blue", "s": "blue", "image_url": "https://x/logo.png"}, {"name": "Red", "s": "red", "image_url": "https://x/red.jpg"}]),
          watch("bbbbbb", image_url="https://x/dead.jpg", variants=[{"name": "Blue", "s": "blue", "image_url": "https://x/dead.jpg"}])]
    pictures.apply(ws, [{"id": "aaaaaa", "v": "", "url": "none"}, {"id": "bbbbbb", "v": "", "url": "https://x/good.jpg"}])
    assert not pictures.has_pic(ws[0]) and not pictures.has_pic(ws[0]["variants"][0]) and pictures.has_pic(ws[0]["variants"][1])
    assert ws[1]["image_url"] == ws[1]["variants"][0]["image_url"] == "https://x/good.jpg"
    assert {(x["id"], x["v"]) for x in pictures.missing(ws)} == {("aaaaaa", ""), ("aaaaaa", "blue")}      # still offered for review
