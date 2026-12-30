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


def test_more_brand_rules():
    for brand, name, model, colour in [
        ("Henry Archer", "Vesterhav 36 Aventurine - Ad Astra", "Vesterhav 36", "Aventurine Ad Astra"),
        ("Henry Archer", "Moon Grey (VESTERHAV 38mm)", "Vesterhav 38", "Moon Grey"),
        ("Sugess", "Titanium S462.T", "Titanium S462", "T"),
        ("Vancouver Watch Co", "Bronze Crossfire - Red-Black Gradient", "Bronze Crossfire", "Red-Black Gradient"),
        ("The Camden Watch Company", "No.274 Skeleton Steel and Navy on Mesh", "No.274 Skeleton", "Steel and Navy on Mesh"),
        ("The Camden Watch Company", "SMALL No.88 Steel and Pink on Tan Leather", "SMALL No.88", "Steel and Pink on Tan Leather"),
    ]:
        w = W(brand, name, "https://x/products/" + name.lower().replace(" ", "-"))
        out = M.prepare([w])[0]
        assert out.get("_model") == model, name
        assert out["_colour"] == colour


def test_monogriis_is_usd_with_clean_names():
    ws = [W("MONOGRIIS", "RESTA R50-001 Automatic Small Seconds Watch – 36mm Ivory Dial, Blue Hands, Box-shaped sapphire crystal", "https://m/products/a", price=380, currency="JPY"),
          W("MONOGRIIS", "RESTA R50-001 Automatic Small Seconds Watch – 36mm Black Dial, Gold Hands, Box-shaped sapphire crystal", "https://m/products/b", price=380, currency="JPY")]
    out = M.prepare(ws)
    assert out[0]["currency"] == "USD" and out[0]["name"] == "RESTA R50-001 - Ivory Dial, Blue Hands"


def test_a_zero_price_is_an_unknown_price():
    import models
    out = models.prepare([{"brand": "Acme", "name": "Diver 40mm Automatic", "url": "https://a.example/p/diver", "price": 0.0,
                           "variants": [{"name": "Blue", "price": 0}, {"name": "Red", "price": 250}]}])
    assert out[0]["price"] != 0
    assert all(v.get("price") != 0 for w in out for v in w.get("variants") or [])


def test_nove_lines_group_and_reference_codes_are_versions():
    import models, variants, nonwatch
    def w(name, **k): return {"brand": "Nove", "name": name, "url": "https://nove.com/products/" + name.replace(" ", "-").replace("/", "-"), "price": 780, **k}
    ws = [w("NOVE Trident E001-02", size=46, mov="Quartz"), w("NOVE Trident E002-02", size=46, mov="Quartz"),
          w("NOVE Trident Automatic G001-02", size=46, mov="Automatic"), w("NOVE Trident Automatic G002-02", size=46, mov="Automatic"),
          w("NOVE Trident-42 - Arctic Blue", mov="Quartz"), w("NOVE Trident-42 - Ink Black", mov="Quartz"),
          w("Atlantean II N001-07", mov="Automatic"), w("Atlantean II N002-07", mov="Automatic")]
    out, _ = variants.group(models.prepare(ws))
    assert sorted((x["name"], len(x["variants"])) for x in out) == [("Atlantean II", 2), ("Trident", 2), ("Trident 42", 2), ("Trident Automatic", 2)]
    assert nonwatch.reason({"brand": "Nove", "name": "Item Customizations", "url": "https://nove.com/products/x", "price": 0.01})


def test_owner_grouped_watches_join_across_sizes():
    n = ["UNDONE X POPEYE™ 95th Anniversary Members Edition", "UNDONE X POPEYE™ 95th Anniversary Limited Edition Boxset", "Popeye Mono Automatic",
         "UNDONE X POPEYE™ \"SEAWEED\"", "UNDONE X POPEYE™ \"Arabian Knight\" Automatic", "UNDONE X POPEYE™ \"Blacksand\" Automatic",
         "POPEYE & FRIENDS AQUA Brutus Limited Edition Automatic", "POPEYE & FRIENDS “Destro” Popeye Limited Edition Automatic",
         "POPEYE & FRIENDS 34 Olive Limited Edition", "BRUTUS MONO Automatic"]
    s = [39.7, None, 40, 40, 37, 40, 43, 40, 34, 43]
    out, folded = V.group(M.prepare([W("Undone", x, f"https://u/{i}", size=s[i], mov="Automatic" if i > 1 else None) for i, x in enumerate(n)]))
    got = {w["name"]: sorted(v["name"] for v in w.get("variants") or []) for w in out}
    assert folded == 7 and got["UNDONE X POPEYE™"] == ["95th Anniversary Limited Edition Boxset", "95th Anniversary Members Edition", "Arabian Knight", "Blacksand", "Mono", "SEAWEED"]
    assert got["POPEYE & FRIENDS"] == ["34 Olive Limited Edition", "AQUA Brutus Limited Edition", "Destro Popeye Limited Edition"]
    assert any("BRUTUS MONO" in x for x in got)                    # its name doesn't say Popeye: its own watch


def test_averitas_aurora_copy_is_a_version():
    out, _ = V.group(M.prepare([W("AVeritas", "The Aurora", "a1", size=44, mov="Manual"), W("AVeritas", "The Aurora (Copy)", "a2", size=44), W("AVeritas", "The Primus", "a3", size=44, mov="Manual")]))
    a = next(w for w in out if w["name"] == "The Aurora")
    assert len(out) == 2 and sorted(v["name"] for v in a["variants"]) == ["Caribbean", "Standard"]


def test_undone_lines_join():
    n = {"Daruma | Bichi Mao - Monday Blues": 40, "Daruma | Udon - We Will Rob You": 40, "Urban 34 Killy Beige For Her": 34, "Urban 34 Valentine's special edition": 34,
         "Urban 37 Dorian": 37, "Urban 37 Ellis": 37, "Enamel Ambra Automatic": 40, "Enamel Azura Automatic": 40, "Basecamp Cali Black Automatic": 40,
         "Basecamp Classic Blue Automatic Date": 40, "Basecamp Quest": 40, "Basecamp Titanium GIFC Limited Edition": None, "Aquadeep - Signal Orange Automatic": 43,
         "Aquadeep Signal Black Automatic": 43, "Aquadeep Submerge Automatic": None, "Aquadeep Submerge Carbon - Black Edition": 43, "Aquadeep Trigalight": 43.5,
         "UNDONE Disney Donald Terra GMT Automatic": 37, "UNDONE Disney Pinocchio Terra GMT Automatic": 37, "Urban Stellar Tiff Blue": 40, "UNDONE | BLOCKBUSTER: E.T.": 40, "UNDONE | BLOCKBUSTER: CASPER THE FRIENDLY GHOST": 40,
         "UNDONE × SHIBUYA♡HACHI Pawfect Black": 40, "UNDONE × SHIBUYA♡HACHI Pawfect Classic": 40}
    out, _ = V.group(M.prepare([W("Undone", k, f"https://u/{i}", size=s) for i, (k, s) in enumerate(n.items())]))
    got = {w["name"]: {v["name"] for v in w.get("variants") or []} for w in out}
    assert got["Daruma"] == {"Bichi Mao - Monday Blues", "Udon - We Will Rob You"} and got["Urban 34"] == {"Killy Beige", "Valentine's special edition"}
    assert got["Urban 37"] == {"Dorian", "Ellis"} and got["Enamel Automatic"] == {"Ambra", "Azura"}
    assert got["Basecamp Automatic"] == {"Cali Black", "Classic Blue"} and got["Basecamp GMT"] == {"Quest", "Titanium GIFC Limited Edition"}
    assert got["Aquadeep Signal"] == {"Orange", "Black"} and got["Aquadeep Submerge"] == {"Standard", "Carbon - Black Edition"}
    assert got["Disney Terra GMT"] == {"Donald", "Pinocchio"} and got["BLOCKBUSTER"] == {"E.T.", "CASPER THE FRIENDLY GHOST"} and len(out) == 13
    assert got["× SHIBUYA HACHI Pawfect"] == {"Black", "Classic"}


def test_slim_keeps_its_blue_and_price_codes_go():
    c = [{"name": x, "price": 295} for x in ("Silver", "Black", "Blue")]
    out, _ = V.group(M.prepare([W("Undone", "The Undone Slim Black - 4.9mm", "s1", size=37, variants=[dict(x) for x in c]), W("Undone", "The Undone Slim Silver - 4.9mm", "s2", size=37, variants=[dict(x) for x in c]),
                                W("Undone", "Sport Newman", "s3", size=41.8, variants=[{"name": "mczr_price_285"}, {"name": "mczr_price_305"}], option_names=["Title"])]))
    got = {w["name"]: sorted(v["name"] for v in w.get("variants") or []) for w in out}
    assert got == {"The UNDONE Slim": ["Black", "Blue", "Silver"], "Sport Newman": []}


def test_rockwell_lines_join():
    n = ["Rook (Gunmetal/Plaid) Watch 1st Gen", "Rook", "Apostle Police Edition Watch", "Apostle", "Coliseum Fit™ Navy Edition (Phantom Black) Watch", "Scotty Dog - Coliseum Fit™ (Phantom Black)",
         "The Coliseum Fit™ - Jason FORUM EDITION (Phantom Black) Watch", "Coliseum Fit™ Forum (Shark Blue/Orange) Watch", "Duel", "Duel Time (Phantom Black) Watch", "CF Lite",
         "CF Leather (White) Watch", "CF (Navy/White) Watch", "Coliseum", "Coliseum Army Edition (OD Green/Black) Watch", "The Plymouth", "Coliseum Fit™"]
    u = {1: "rook-silver-grey", 3: "apostle-silver", 8: "duel-time-silver-white-black", 13: "coliseum-black-white", 16: "coliseum-fit-army-red-watch"}
    out, _ = V.group(M.prepare([W("Rockwell Time", x, "https://r/products/" + u.get(i, f"p-{i}")) for i, x in enumerate(n)]))
    got = {w["name"]: sorted(v["name"] for v in w.get("variants") or []) for w in out}
    assert got["Rook"] == ["Gunmetal/Plaid 1st Gen", "Silver Grey"] and got["Apostle"] == ["Police Edition", "Silver"]
    assert got["Coliseum Fit™ Forum"] == ["Jason EDITION Phantom Black", "Shark Blue/Orange"], got
    assert got["Coliseum Fit™"] == ["Army Red", "Navy Edition Phantom Black", "Scotty Dog - Phantom Black"], got
    assert got["Duel"] == ["Phantom Black", "Silver White Black"] and got["CF"] == ["Navy/White", "White"] and len(got["Coliseum"]) == 2
    assert got["CF Lite"] == [] and got["The Plymouth"] == [] and len(out) == 9
