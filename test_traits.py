import traits
from specs_ext import parse_extra

def test_notify_me_button_means_out_of_stock():
    assert traits.says_notify_me('<button type="button">Notify me when available</button>')
    assert traits.says_notify_me('<a href="#">NOTIFY ME</a>')
    assert not traits.says_notify_me('<div class="hidden"><button>Notify me when available</button></div>')
    assert not traits.says_notify_me('<button style="display: none">Notify me</button>')
    assert not traits.says_notify_me('<button>Add to cart</button><p>We will notify you about shipping.</p>')

def test_sold_out_needs_every_variant():
    assert traits.sold_out({"variants": [{"available": False}, {"available": False}]})
    assert not traits.sold_out({"variants": [{"available": False}, {"available": True}]})
    assert not traits.sold_out({"name": "x"})

def test_only_sold_out_archive_listings_are_dropped():
    assert traits.dead_archive({"name": "Archive: SOND-green", "available": False})
    assert not traits.dead_archive({"name": "Archive: SOND-green", "available": True})
    assert not traits.dead_archive({"name": "Sond green", "available": False})

def test_gender():
    assert traits.gender_of({"name": "Ladies Classic 30"}) == "Women's"
    assert traits.gender_of({"name": "Reloj", "product_type": "Relojes | Para él"}) == "Men's"
    assert traits.gender_of({"name": "Field", "url": "https://a.b/products/field-mens-black"}) == "Men's"
    assert traits.gender_of({"name": "Men's and Women's Field"}) == "Unisex"
    assert traits.gender_of({"name": "Menorca Diver"}) is None

def test_pocket_watch_not_its_chain():
    assert traits.is_pocket({"name": "Heritage Pocket Watch"})
    assert not traits.is_pocket({"name": "Pocket Watch Chain"})
    assert not traits.is_pocket({"name": "Diver 200"})

def test_solid_gold_is_not_plating_or_rotor():
    assert traits.solid_gold("Dress 36 18K Rose Gold")
    assert not traits.solid_gold("Gold PVD Diver")
    assert not traits.solid_gold("Automatic with 22k gold rotor")

def test_hacking():
    assert parse_extra("Automatic with hacking seconds", "x", {})["hacking"] is True
    assert parse_extra("The movement does not hack", "x", {})["hacking"] is False

def test_reservation_deposit_is_not_the_price():
    from scraper import to_record
    page = "<h1>Soda</h1><p>$600</p><p>$18 to reserve</p><p>316L stainless steel case, 3-piece · 40.0 × 46.0mm lug-to-lug</p>"
    p = {"title": "Soda", "handle": "soda", "variants": [{"title": "Default Title", "price": "18.00", "available": True}], "images": []}
    r = to_record("Glatt Watches", "https://glattwatches.com", p, "USD", page)
    assert (r["price"], r["size"]) == (600.0, 40.0)
