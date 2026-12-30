"""Tests for nonwatch.py: products that are not watches never reach the catalogue."""
import nonwatch as N

def W(name, **kw):
    return dict(brand=kw.pop("brand", "Acme"), name=name, **kw)

NOT_WATCHES = [
    W("Gruppo Gamma 22mm Red FKM Rubber Tropic Watch Strap"), W("Watch Roll - Cork"), W("Kennett Red Single Watch Travel Case", size=50.0),
    W("Racer Silicone Case for Apple Watch™ | Black/White"), W("Sentry Dial - Green Sunray / Gunmetal", price=0, mov="Automatic"),
    W("51-30 Seconds Hand - Orange", mov="Automatic"), W("The Dial for AD2518", price=15.0), W("Horology T-Shirt — I Have A Weakness For Watches"),
    W("Watch Repair Service – Chronograph (SW510)"), W("Gift Card"), W("Nato Black", mov="Automatic"), W("Black Oxford Leather", mov="Quartz"),
    W("Silicone, Orange (for P, PS, M, S, Q, V, W-Series)"), W("Folding clasp with ratcheting wetsuit extension"), W("20mm Rubber Black"),
    W("Aquacy Watch Bracelet 20mm for 1769 Series", size=44.0, mov="Automatic"),
]
WATCHES = [
    W("Timex Legacy 34mm Stainless Steel Bracelet Watch", size=34.0), W("Field Watch MkII Modern (Black) - Nylon Strap"),
    W("Vario Eclipse Ruby Red Handwound Dress Watch on Harris Tweed Watch Strap"), W("Wayfinder II GMT- Black Dial Bundle with Travel Case", size=42.0),
    W("Monza V2 – Black Dial / Bezel Insert Aged / Limited Edition 50 pc", size=40.0), W("Antero (40mm) - Forest Green Dial", size=40.0),
    W("Monta Noble 40, Black Dial", price=1895.0), W("41mm Arctic Steel Navigator w/ Date (SSNAV-D) on Ballistic Nylon", size=41.0),
    W("POLAR BLUE 38MM - BROWN LEATHER", price=275.0), W("Jane (Leather) - Gold/Champagne/Olive", price=195.0), W("Time Keeper Edition", price=995.0),
    W("Coalesce Shama (50% Deposit)"),
]

def test_not_watches_are_caught():
    missed = [w["name"] for w in NOT_WATCHES if not N.reason(w)]
    assert not missed, missed

def test_watches_are_kept():
    wrong = [(w["name"], N.reason(w)) for w in WATCHES if N.reason(w)]
    assert not wrong, wrong

def test_price_far_below_brand_marks_bare_strap_names():
    ws = [W(f"Model {i}", brand="Pricey", price=800.0, size=40.0) for i in range(6)] + [W("Black Rubber Adventure", brand="Pricey", price=90.0)]
    kept, removed = N.filter_watches(ws)
    assert [w["name"] for w, _ in removed] == ["Black Rubber Adventure"] and len(kept) == 6


def test_lifestyle_goods_are_not_watches():
    from nonwatch import reason
    for n in ["1 1/2\" Canfield Belt - Bourbon", "Belle Clutch - Sapphire", ".25 Carat Diamond Coin Edge Stud Earrings",
              "Runwell Watch Pendant Necklace - White", "8 Slot Watch Collector's Box - Oak / Tan", "Watch Garage 10 Slot Watch Case",
              "Large Hard Ruled Journal", "Hotel 8oz Scented Candle", "14\" Runwell Clock", "Canfield ID Card Holder - Black",
              "Detroit Graphic T Shirt", "Octagonal Inlay Signet Ring Petoskey", "Bixby Phone Crossbody - Merlot", "2 Port Power Supply - Sapphire"]:
        assert reason({"name": n, "brand": "Shinola", "mov": "Quartz"}), n
    for n in ["Runabout Watch - Emerald", "Bike Lock Watch - Silver", "Gilda Radner Runabout Watch - Red Jasper",
              "Bedrock Chronograph Watch", "Mad 2 O'Clock", "Montre N°3 Douz - Noir Mat", "Melting Clock - ABS Gold Color Case - White Dial",
              "Bourbon Charm", "Diamond Derby Watch - Silver + Gold Bracelet", "Pocket Watch with Chain"]:
        assert reason({"name": n, "brand": "X", "price": 89.0}) is None, n


def test_store_category():
    from nonwatch import reason
    assert reason({"name": "Canfield Classic", "product_type": "Leather Goods"})
    assert reason({"name": "Coin Edge Hoop", "product_type": "Jewelry"})
    assert reason({"name": "Runwell 41mm", "product_type": "Watches"}) is None
    assert reason({"name": "Runwell", "product_type": "Bags", "size": 41}) is None     # a case size wins
    assert reason({"name": "Runwell", "product_type": "Watch Straps"})                  # a straps-only category
    assert reason({"name": "Runwell", "product_type": "Watch Accessories & Watches"}) is None


def test_reported_non_watches():
    """Listings reported as not watches (Dec 2026)."""
    bad = [W("Green nato strap / steel buckle for Tube watch T40", price=50.0, lug=20.0),
           W("The Titan - Black/Red Plaid Long Sleeve", price=89.0),
           W("Evolvens® Travel Holder", product_type="watch case"),
           W("Cognac", image_url="https://perun.watch/wp-content/uploads/2026/09/strap-cognac.webp"),
           W("Rippl Coffee Cup | 12oz 340ML | Grey or Green", product_type="Coffee Cup", mov="Solar"),
           W("Set of Four Kennett Black Watch Travel Cases", product_type="Travel Cases", mov="Solar"),
           W("Kennett 6 Watch Hexagon Case - Black & Green PU Leather", product_type="Watch Roll", mov="Solar"),
           W("Timex Apple Watch® Band (38mm - 41mm)", size=38.0),
           W("Doppel Uhrenbeweger Navy"), W("Correa de piel color negro"), W("PILOT13 Blue - ARTISAN CRAFTED", brand="Corrigia"),
           W("Forte (Black/Black Polarized)", product_type="Nylon Sunglasses"), W("Adina Watch PU band to suit Model NK129"),
           W("Coromandel Watch Co. 20mm Premium FKM Rubber Strap – Black"), W("Watch case 3, for three watches"), W("WMT – Woodbox")]
    missed = [w["name"] for w in bad if not N.reason(w)]
    assert not missed, missed

def test_watches_near_the_new_rules_are_kept():
    ok = [W("Corrigia01 Bronze S-Blue Ref.608-613-576-577", brand="Corrigia", price=8900.0), W("TORCH LIMITED EDITION – NEW", price=3490.0),
          W("Moon Grey (VESTERHAV 38mm)", size=38.0, product_type="Mens watch straps"), W("Bloc Large Silver", product_type="Leather Band"),
          W("Dark Matter Interchangeable Automatic Watch Head", product_type="Watch Accessories"),
          W("Field Watch with leather pouch"), W("Cartel (Mint Houndstooth/Black Leather) Watch", product_type="Accessory")]
    wrong = [(w["name"], N.reason(w)) for w in ok if N.reason(w)]
    assert not wrong, wrong


def test_second_audit():
    bad = ["Breach XL - Matte Black - Red Sunset Polarized ANSI Z87+", "Monaco (Blue/Black) - Lightweight", "B1 – #7 Shiro Nakai Baseball Glove Leather",
           "BR-05 Boucle déployante en or rose", "Boucle titane grade 1", "Ladies Vitality Ladekabel", "Crown Repair", "TSAR BOMBA Payment Link",
           "Green Travel Box", "Watch Care Kit", "Wooden Band Compatible with Apple Watch", "Bronze Watch Crown and Spring Kit Set for AD2104", "SAV - Sapphire Glass Replacement", "The Titan - White Short Sleeve", "Lederetui"]
    assert not [n for n in bad if not N.reason(W(n))]
    ok = ["Singularity Series: Rasengan.006 -Sapphire glass", "PROFESSIONAL 500 BLACK EDITION | NEOPREN-ARMBAND", "Archimede Pilot 42 jetzt kaufen",
          "ICON LEGEND G.M.T. bracciale 3-link", "Classic Vegan", "Forest Service Edition Ranger"]
    assert not [(n, N.reason(W(n))) for n in ok if N.reason(W(n))]


def test_smartwatch_band_in_german_is_not_a_watch():
    # Waidzeit sells 'Smartwatch Uhrenband' (a band for smartwatches) with a case size scraped from the product text
    w = {"brand": "Waidzeit", "name": "Smartwatch Uhrenband aus Merino-Loden Grasgrün, Moosgrün & Schwarz", "size": 40.0}
    assert N.reason(w)


def test_goods_that_are_not_watches_and_names_that_only_sound_like_it():
    goods = ["MoriMori Minimo: LED Lantern Light with Motion Sensor", "Coastline Ship's Barometer", "Retro Metal Eyeglass Frames",
             "Frame", "Watch Service", "Navigator Compass", "Portefeuille Diplomate"]
    for name in goods:
        assert N.reason({"brand": "X", "name": name, "size": 41}), name
    for name in ["BR 01 Compass", "Jack-O-Lantern Edition Watch", "Mixtape Green Lantern | Spring Edition", "Frame Automatic", "General Service Watch"]:
        assert not N.reason({"brand": "X", "name": name, "size": 41}), name


def test_spanish_straps_and_ring_boxes():
    for name in ["Correa | Apple Watch | Teca", "Estuche | Anillo de Compromiso | Nogal"]:
        assert N.reason({"brand": "Agavus", "name": name, "size": 30.0}), name
    assert not N.reason({"brand": "Agavus", "name": "Línea Agavia | 44mm | Caoba | Carátula Ébano", "size": 44.0})


def test_french_jewellery_and_spare_straps():
    for n in ("BAGUE NEWPORT - ACIER", "COLLIER NEWPORT DUO - TITANE", "JONC NEWPORT - ACIER & OR", "Spare silicone straps for Sher Kids Watch"):
        assert N.reason({"name": n, "brand": "Herbelin", "size": 40}), n
    for n in ("PERLES - QUARTZ - NACRE & DIAMANTS", "COFFRET ANTARES", "NEWPORT - AUTOMATIQUE - BLEU", "Diver with Spare Strap", "Moorea Vintage watch: Quartz Baguette"):
        assert not N.reason({"name": n, "brand": "Herbelin", "size": 36}), n


import nonwatch


def test_goods_found_live_on_29_dec():
    goods = [("Waidzeit", "GIANNA - Damengeldbörse grau & beige", 69, 40), ("Waidzeit", "Elementarmband Unisex Walnuss", 59, None),
             ("Waidzeit", "Individuelle Gravur auf Taschenuhr", 25, None), ("Égard", "Mama - Silver", 70, 50),
             ("Rockwell Time", "Women's Watch Co V-Neck", 30, None), ("Bravur Watches", "Wind vest", 95, None),
             ("AndoAndoAndo", "Lucifer 28.5mm", 90, 28.5), ("Resco", "Carbon Fiber Shades", 100, 45),
             ("BOTTA Design", "BOTTA Kugelschreiber", 35, None), ("Abingdon Co.", "Racerback Motorcycle Tank", 50, 33)]
    for brand, name, price, size in goods:
        assert N.reason({"brand": brand, "name": name, "price": price, "size": size}), name


def test_watches_that_resemble_those_goods_stay():
    watches = [("Waidzeit", "Geschenksset aus Holzuhr & Elementarmband", 239, None), ("BOMBFROG", "PROFESSIONAL 500 | NATO-ARMBAND", 192, 53),
               ("Herbelin", "CAP CAMARAT", 850, 42), ("Nivrel", "Répétition POLO", 15900, 40), ("Égard", "Remember The Fallen", 375, 44),
               ("Dennison", "Shades Of", 850, 36), ("Mondia Swiss", "ICON HISTORY bracciale 3-link", 740, 40),
               ("Exaequo", "Melting Clock - Gold Case - White Dial", 89, None), ("AndoAndoAndo", "The Vinyl Record", 425, None)]
    for brand, name, price, size in watches:
        assert N.reason({"brand": brand, "name": name, "price": price, "size": size}) is None, name


def test_menu_links_are_not_a_movement():
    import scraper
    page = "<nav><a>Automatik</a><a>Uhren</a></nav><div><p>Geldbeutel aus Holz</p></div>"
    assert "Automatik" not in scraper.spec_text(page)
    assert scraper.parse_specs("Shop our automatic watches and quartz watches")["mov"] is None
    assert scraper.parse_specs("Movement: automatic")["mov"] == "Automatic"
    assert not scraper.is_watch({"title": "GIANNA", "tags": ["Geldbörsen"], "body_html": "size 40 mm quartz"})


def test_popular_search_links_are_not_specs():
    import scraper
    page = ('<div><h3>Oft gesucht</h3><ul><li><a>Automatik Uhren</a></li><li><a>Chronograph</a></li><li><a>Holzuhr</a></li>'
            '<li><a>Taschenuhr</a></li></ul></div><p>Japanisches Miyota Uhrwerk, <a>Batterie</a> inklusive</p>')
    text = scraper.spec_text(page)
    assert "Automatik" not in text and "Miyota" in text


def test_a_battery_in_the_description_beats_automatic_found_elsewhere():
    import scraper
    product = {"title": "Chronograph Barista", "body_html": "<li>Uhr wird inklusive Batterie geliefert</li>", "variants": []}
    page = "<div><p>Gamskar Automatic watch you may like</p></div>"
    assert scraper.to_record("Waidzeit", "https://x.example", dict(product, handle="a"), page_html=page)["mov"] is None


def test_goods_and_articles_eric_found_on_29_dec():
    bad = [dict(brand="Anicorn", name='NASA themed - ANICORN - "Mars Mission" The Mars ' + n, price=p, product_type=t)
           for n, p, t in (("Edge", 112, "skateboard deck"), ("Swing", 45, "ball"), ("Scent", 90, "aroma"), ("Puzzle", 65, "puzzle"), ("Wear", 68, "clothing"), ("Messenger", 58, "bag"))]
    bad += [dict(brand="Anicorn", name="Europa Clipper Mission - The Exploration Container", price=48),
            dict(brand="Rockwell Time", name="Rockwell Training Online Program", price=1000, product_type="Digital", mov="Automatic"),
            dict(brand="Vario Watches", name="Vario 1945 D12 Field Watch Sapphire Exhibition Caseback", price=30, size=37, product_type="1945"),
            dict(brand="Vario Watches", name="Vario 1945 D12 Field Watch Empty Caseback", price=20, size=37, product_type="1945"),
            dict(brand="Seiko", name="Reasons for choosing Seiko Astron", size=45.2, url="https://www.seikowatches.com/us-en/products/astron/story_gpssolarwatch"),
            dict(brand="ARISTO", name="ARISTO VOLLMER GmbH in Pforzheim", size=42, url="https://www.aristo-uhren.de/specials")]
    for w in bad:
        assert N.reason(w), w["name"]
    good = [dict(brand="Anicorn", name='NASA themed - ANICORN - "Mars Mission" The Mars Time Limited Edition (200pcs worldwide)', price=895, size=42, product_type="watches"),
            dict(brand="Anicorn", name="Europa Clipper Mission - The Exploration Watch", price=840, size=42),
            dict(brand="Rockwell Time", name="The 50mm", price=200, size=50, product_type="Digital"),
            dict(brand="Oblvlo", name="Skeleton Dial Automatic Watch Transparent Caseback", price=308),
            dict(brand="Eska Watches", name="Heritage Noir", price=2373, size=38, url="https://www.eskawatches.com/products/heritage-noir"),
            dict(brand="Impossible Watch Company", name="SPECIAL PROJECT 2026", price=1675, url="https://impossiblewatchco.com/products/special-project-2026")]
    for w in good:
        assert N.reason(w) is None, w["name"]


def test_goods_found_by_the_30_dec_card_check():
    for n in ("Binocular, Marine: 6x30 Shockproof", "Tischstoppuhr Prisma 400 1/10 Sek.", "Additionsstopper – 1/5 Sek.", "Boné Vittorino - Club", "Carteira Vittorino Preta",
              "Pulseira de Silicone Azul", "Limited Advent Calendar Swiss", "Raffle Ticket - Olmsted 200 NAOP", "Watch Gear Cuff Links - Round", "ADANAC 7000 Professional Stopwatch Timer"):
        assert N.reason({"brand": "B", "name": n, "size": 40, "mov": "Quartz", "price": 300, "url": "https://x/p"}), n
    for n in ("Calendar Automatic", "Stopwatch Chronograph 1968", "Timer GMT", "Dashboard Chronograph 42mm", "Linked Bracelet Watch"):
        assert not N.reason({"brand": "B", "name": n, "size": 40, "mov": "Quartz", "price": 300, "url": "https://x/p"}), n
