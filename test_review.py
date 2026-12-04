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
    bad = w(id="b2", price=1)
    pub, held, gone = R.split([w(), bad], {"published": set(), "removed": set()})
    assert [x["id"] for x in pub] == ["a1"] and held[0][0]["id"] == "b2" and gone == 0
    pub, held, gone = R.split([w(), bad], {"published": {"b2"}, "removed": set()})
    assert len(pub) == 2 and not held
    pub, held, gone = R.split([w(), bad], {"published": set(), "removed": {"b2"}})
    assert len(pub) == 1 and not held and gone == 1
