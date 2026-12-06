import models as M, variants as V


def W(brand, name, url, **kw):
    return {"brand": brand, "name": name, "url": url, "id": url, "price": 100, **kw}


def test_colour_titles_get_model_names():
    ws = [W("Spinnaker", c, f"https://s/products/fleuss-automatic-{c.lower().replace(' ', '-')}-sp-5055-0{i}", size=43, mov="Automatic")
          for i, c in enumerate("Black,White,Horizon Blue,Pine,Sand,Rose,Jet,Ivory,Teal,Plum".split(","))]
    ws.append(W("Spinnaker", "Moss", "https://s/products/sp-5055-0z", size=43, mov="Automatic"))
    out, _ = V.group(M.prepare(ws))
    assert [w["name"] for w in out] == ["Fleuss Automatic"] and len(out[0]["variants"]) == 11


def test_rze_and_loresum():
    ws = [W("Vostra Designs", "UTD-8000-BK", "u1"), W("Vostra Designs", "UTD-8000-STG", "u2"),
          W("Vostra Designs", "Seeker - Spruce Green", "u3"), W("Vostra Designs", "Seeker - Metropolis Blue", "u4"),
          W("Loresum", "LS04 - All Black", "l1", size=39.5, thick=10, mov="Automatic"), W("Loresum", "LS04 -Mother of Pearl", "l2", size=39.5, thick=13, mov="Automatic", price=900),
          W("Loresum", "LS04 V2 - Bloodstone", "l3", size=36.5, mov="Automatic")]
    out, _ = V.group(M.prepare(ws))
    assert sorted((w["brand"], w["name"]) for w in out) == [("Loresum", "LS04"), ("Loresum", "LS04 V2 - Bloodstone"),
                                                            ("RZE Watches", "Seeker"), ("RZE Watches", "UTD-8000")]


def test_quartz_and_mechanical_are_two_listings():
    w = W("A", "Aurora", "https://a/p", mov="Quartz", variants=[{"name": "Ronda Quartz / 40mm", "price": 200}, {"name": "Miyota Automatic / 40mm", "price": 400}])
    a, b = M.prepare([w])
    assert (a["mov"], a["price"], a["url"]) == ("Automatic", 400, "https://a/p") and (b["mov"], b["price"]) == ("Quartz", 200) and a["url"] != b["url"]
    out, _ = V.group([W("A", "Field Blue", "1", mov="Quartz"), W("A", "Field Black", "2", mov="Automatic")])
    assert len(out) == 2


def test_display_type():
    assert M.display_type({"name": "Base Tide", "product_type": "Watch - Digital"}) == "Digital"
    assert M.display_type({"name": "Ana-Digi Diver"}) == "Analog-digital"
    assert M.display_type({"name": "Digital Hour", "mov": "Automatic"}) == "Analog"
    assert M.display_type({"name": "Field 38"}) == "Analog"


def test_other_address_shapes():
    ws = [W("Spinnaker", f"C{i}", f"https://s/products/hull-c{i}-sp-5068-0{i}") for i in range(10)]
    ws += [W("Spinnaker", "Rosso", "https://s/products/sp-5021-06-amalfi-chronograph-mens-watch"), W("Spinnaker", "Silver", "https://s/products/atlantica-sp-2048-ii")]
    assert [w["name"] for w in M.prepare(ws)[10:]] == ["Amalfi Chronograph - Rosso", "Atlantica - Silver"]
