import json, pathlib
import corrections as C, seo_build

KINDS = {f["k"]: f["type"] for f in seo_build.FIELDS}


def watch(i, **kw):
    return {"id": i, "brand": "B", "name": "N", "url": "https://shop/" + i, **kw}


def test_values_unknown_and_not_applicable_like_the_browser_does_it():
    ws = [watch("a", size=40, wr=50, crystal="Mineral", src={"size": "https://r", "wr": "calibre:x"}, na=["lug"])]
    got, n, bad = C.applied(ws, {"a": {"size": {"state": "value", "value": 41.5, "c": 1}, "wr": {"state": "unknown", "value": None},
                                       "crystal": {"state": "na"}, "lug": {"state": "value", "value": "20"}}}, KINDS)
    w = got[0]
    assert (w["size"], w["lug"], n, bad) == (41.5, 20, 4, []) and "wr" not in w and "crystal" not in w
    assert w["na"] == ["crystal"] and w["src"] == {"size": "community"}


def test_the_scraped_data_is_not_changed():
    ws = [watch("a", size=40, aka=["old"], variants=[{"s": "old", "name": "Blue", "x": {"mat": "Bronze"}}, {"s": "red", "name": "Red"}]), watch("b")]
    before = json.dumps(ws)
    got, _, _ = C.applied(ws, {"a": {"size": {"state": "value", "value": 42}}, "old": {"size": {"state": "value", "value": 38}}}, KINDS)
    assert json.dumps(ws) == before and got[1] is ws[1]
    assert got[0]["size"] == 42 and got[0]["variants"][0]["x"] == {"mat": "Bronze", "size": 38} and "x" not in got[0]["variants"][1]


def test_odd_values_and_gone_listings_never_stop_a_release():
    ws = [watch("a", size=40, comps=["Date"])]
    got, n, bad = C.applied(ws, {"zz": {"size": {"state": "value", "value": 1}}, "a": {"size": {"state": "value", "value": "big"},
                            "nofield": {"state": "value", "value": 1}, "comps": {"state": "value", "value": "GMT"}}}, KINDS)
    assert got[0]["size"] == 40 and got[0]["comps"] == ["GMT"] and n == 1 and sorted(bad) == [("a", "nofield"), ("a", "size")]
    assert C.applied(ws, {}, KINDS) == (ws, 0, []) and C.load("no-such-file.json") == {}


def test_the_release_builds_the_pages_from_the_corrected_copies():
    build = pathlib.Path("build_site.py").read_text(encoding="utf-8")
    assert "seo_build.build(dist, shown" in build and build.index("corrections.applied(") < build.index("seo_build.build(dist, shown")
    assert "corrections.json" in pathlib.Path(".github/workflows/deploy.yml").read_text(encoding="utf-8")


def test_an_empty_list_and_a_name_are_corrections_too():
    ws = [watch("a", name="Shades Of", comps=["Date"]), watch("b", aka=["old"], variants=[{"s": "old", "name": "Blue"}, {"s": "b", "name": "Red"}])]
    got, n, bad = C.applied(ws, {"a": {"comps": {"state": "value", "value": []}, "name": {"state": "value", "value": "Shades"}}, "old": {"name": {"state": "value", "value": "X"}}}, KINDS)
    assert got[0]["comps"] == [] and got[0]["name"] == "Shades" and (n, bad) == (2, [])
    assert got[1]["name"] == "N" and got[1]["variants"][0]["name"] == "Blue" and ws[0]["comps"] == ["Date"]
