import review as R

def w(**k):
    base = {"id": "a1", "brand": "B", "name": "N", "price": 450, "currency": "USD", "size": 40, "image": "x.jpg"}
    base.update(k); return base

def test_gift_wrap_price_is_held():
    assert R.reason(w(price=1, currency="AUD", size=None)).startswith("Price 1 AUD")

def test_cheap_yen_held_but_normal_yen_not():
    assert R.reason(w(price=380, currency="JPY"))
    assert R.reason(w(price=38000, currency="JPY")) is None

def test_price_on_request_is_fine_with_specs():
    assert R.reason(w(price=0)) is None

def test_no_specs_needs_price_and_photo():
    assert R.reason(w(size=None, price=None)) == "No specs and no price"
    assert R.reason(w(size=None, image=None)) == "No specs and no photo"
    assert R.reason(w(size=None)) is None          # real listing that just lacks a spec table

def test_decisions():
    bad = w(id="b2", price=13)
    pub, held, gone = R.split([w(), bad], {"published": set(), "removed": set()})
    assert [x["id"] for x in pub] == ["a1"] and held[0][0]["id"] == "b2" and gone == 0
    pub, held, gone = R.split([w(), bad], {"published": {"b2"}, "removed": set()})
    assert len(pub) == 2 and not held
    pub, held, gone = R.split([w(), bad], {"published": set(), "removed": {"b2"}})
    assert len(pub) == 1 and not held and gone == 1


def test_clothing_with_default_movement_is_held():
    # the bib shorts that got through: a quartz default and a weight, but no watch dimensions
    assert R.reason(w(name="Men's bib shorts", size=None, thick=None, lug=None, l2l=None, mov="Quartz", price=175, currency="USD"))

def test_watch_named_with_a_case_word_is_fine():
    assert R.reason(w(name="Hurricane GMT - Titanium Case", size=None, thick=None, lug=None, l2l=None, mov="Automatic")) is None
    assert R.reason(w(name="Crafter Blue Precision Screwdriver", size=40)) is None


def test_auto_drop_clothing_and_cheap():
    assert R.auto_drop(w(price=8, currency="USD"), "Price too low")
    assert not R.auto_drop(w(price=0), "No specs and no price")
    assert R.auto_drop(w(size=None, thick=None, lug=None, l2l=None), "store category: clothing")
    assert not R.auto_drop(w(price=14, currency="USD"), "Price too low")
