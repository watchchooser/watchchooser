import json
import editorial as E

def test_refs_in():
    assert E.refs_in("Prospex SPB177J1 Alpinist 38mm") == {"spb177j1"}
    assert E.refs_in("Black Bay 58 M79030N-0001") == {"m79030n-0001"}
    assert E.refs_in("Field 40mm 200m") == set()

def test_match_needs_brand_and_reference():
    ws = [{"brand": "Seiko", "name": "Prospex SPB143", "url": "a"}, {"brand": "Tudor", "name": "Ranger M79950", "url": "b"}]
    urls = ["https://x.com/seiko-prospex-spb143-review/", "https://x.com/spb143-vs-others/", "https://x.com/tudor-ranger-m79950-hands-on/",
            "https://x.com/seiko-spb1430-limited/"]
    assert [(w["url"], u) for w, u in E.match(ws, urls)] == [("a", urls[0]), ("b", urls[2])]

def test_specs_from_article_spec_box():
    html = """<article><p>Long review text about the watch.</p><h3>Specifications</h3><ul>
    <li>Case: 38mm diameter, 12.9mm thick, 46mm lug-to-lug</li><li>Crystal: box sapphire</li>
    <li>Movement: Seiko 6R35 automatic, 70-hour power reserve</li><li>Screw-down crown and caseback</li></ul>
    <h3>You may also like</h3></article>"""
    sp = E.specs_from_article(html)
    assert sp["size"] == 38 and sp["thick"] == 12.9 and sp["crystal"] == "Sapphire" and sp["crystal_shape"] == "Box"
    assert sp["screw_crown"] is True and sp["pr"] == 70

def test_apply_only_fills_unknowns(tmp_path):
    p = tmp_path / "e.json"
    p.write_text(json.dumps({"u": {"thick": 12.0, "crystal": "Sapphire", "battery": 3, "_src": "https://review"}}))
    w = {"url": "u", "thick": 11.0, "na": ["battery"]}
    E.apply([w], p)
    assert w["thick"] == 11.0 and w["crystal"] == "Sapphire" and "battery" not in w and w["src"] == {"crystal": "https://review"}
