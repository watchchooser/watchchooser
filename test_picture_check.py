import nonwatch, picture_check as P, review


def test_both_models_must_reject():
    say = lambda h, s: (lambda m, n, j: P.parse(h if m == P.HAIKU else s))
    assert P.judge("x", b"", say("photo=not product=watch", "photo=not product=watch")) == ["not", "watch"]
    assert P.judge("x", b"", say("photo=not product=not", "The building shows no watch.\nphoto=watch product=watch")) == ["watch", "watch"]
    assert P.judge("x", b"", say("**photo=watch** product=watch", "never asked")) == ["watch", "watch"]


def test_build_drops_bad_photos_and_non_watches():
    checks = {P.key("https://a/logo.jpg"): ["not", "watch", "2027-01-01"], P.key("https://a/strap.jpg"): ["not", "not", "2027-01-01"]}
    kept, out, dropped = P.apply([{"name": "A", "image_url": "https://a/logo.jpg", "images": [{"url": "https://a/logo.jpg"}, {"url": "https://a/w.jpg"}]},
                                  {"name": "Strap", "image_url": "https://a/strap.jpg"}], checks)
    assert [w["image_url"] for w in kept] == ["https://a/w.jpg"] and [w["name"] for w in out] == ["Strap"] and dropped == 1


def test_every_photo_comes_round_within_4_weeks():
    ws = [{"brand": "B", "name": str(i), "image_url": f"https://a/{i}.jpg"} for i in range(40)]
    checks = {P.key(w["image_url"]): ["watch", "watch", "2026-01-01"] for w in ws[:30]}
    todo = P.due(ws, checks, "2027-01-03")
    assert len(todo) == 10 + 11 and todo[0][1] == "https://a/30.jpg"


def test_category_pages_are_removed_without_a_card():
    page = {"name": "Field Watches", "url": "https://www.hamiltonwatch.com/en-hk/field-watches", "price": 7550}
    assert nonwatch.reason(page) == nonwatch.INDEX_PAGE and review.auto_drop(page, nonwatch.INDEX_PAGE)
    real = {"name": "Castle Rock 39 mm", "url": "https://formexwatch.com/x/castle-rock-scottish-watches/", "price": 2490}
    assert not nonwatch.index_page(real)
    assert not nonwatch.index_page({"name": "Diver", "url": "https://a.com/products/dive-watches"})


def test_automatic_and_quartz_variants_are_flagged_as_two_watches():
    import audit
    w = {"brand": "B", "name": "Diver", "variants": [{"name": "Automatic"}, {"name": "Quartz"}]}
    assert any("separate watches" in i["detail"] for i in audit.record_checks(w))
