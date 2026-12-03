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
    assert reason({"name": "Runwell", "product_type": "Watch Straps"}) is None          # left to the name rules
