import json, mdm, scraper

PAGE = '''<meta property="og:image" content="https://mdm-uhren.ch/wp-content/uploads/2023/07/Zuri-Date-Blau-Stahlband-819x1024.png" />
<select class="tmcp-field" name="tmcp_select_0"><option data-text="35mm - Horn-zu-Horn: 41.5mm" value="a">x</option>
<option selected="selected" data-text="39mm - Horn-zu-Horn: 46.6mm" value="b">x</option><option data-text="42mm - Horn-zu-Horn: 49.7mm" value="c">x</option></select>
<figcaption>Die Wasserdichtigkeit beträgt 5 ATM.</figcaption>
<script type="application/ld+json">{"@type":"Product","image":"https://mdm-uhren.ch/wp-content/uploads/2023/07/Zuri-Date-Blau-Stahlband.png","offers":[{"price":"3900","priceCurrency":"CHF","availability":"https://schema.org/InStock"}]}</script>'''
REST = {"slug": "automatic-modern-zueri-date-blue", "link": "https://mdm-uhren.ch/p/automatic-modern-zueri-date-blue/",
        "title": {"rendered": "Automatic Modern: &#8222;Züri Date&#8220; Blau"},
        "acf": {"specification": [{"item": "Uhrwerk: Automatikwerk ETA 28.34-2 TOP"}, {"item": "Schweizerdeutsche Datumsanzeige mit Lupe."},
                                  {"item": "Saphir Glas mit Anti Reflex Beschichtung "}, {"item": "Gehäuse: satinierter Edelstahl 316L"}, {"item": "Höhe: 11 mm"}],
                "description": "Zuri Date\nMDM.130.ZueriDate.blue\nText"}}

def rec():
    p = mdm.product(REST, PAGE, REST["link"])
    return scraper.to_record("Maurice de Mauriac", mdm.BASE, p, p.pop("currency"), None, "CH")

def test_diameters_and_lugs():
    d = mdm.diameters(PAGE)
    assert [(x[1], x[2], x[3]) for x in d] == [(35.0, 41.5, False), (39.0, 46.6, True), (42.0, 49.7, False)]

def test_record_specs():
    r = rec()
    assert r["size"] == 39 and r["price"] == 3900 and r["currency"] == "CHF" and r["available"]
    assert r["thick"] == 11 and r["wr"] == 50 and r["l2l"] == 46.6
    assert len(r["variants"]) == 3 and r["image_url"].endswith("Stahlband.png") or r["images"]

def test_accessory_skipped():
    assert mdm.product({**REST, "acf": {"specification": [{"item": "Material: Leder"}]}}, PAGE, REST["link"]) is None

def test_sold_out():
    p = mdm.product(REST, PAGE.replace("InStock", "OutOfStock"), REST["link"])
    assert not any(v["available"] for v in p["variants"])
