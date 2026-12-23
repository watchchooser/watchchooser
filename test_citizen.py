import citizen
LINES = ["Please choose", "Male", "NB6030-59L", "NB6030-59L", "Series 8 GMT", "Male Stainless steel | blue | ø 42mm", "Features", "Manufacturer information",
         "Modell:", "NB6030-59L", "Movement:", "Automatic", "Caliber:", "9054", "Power Reserve:", "50 hours", "Dial colour:", "blue", "Glass:", "Sapphire glass",
         "Case Material:", "Stainless Steel", "Water Resistant:", "10 bar", "Diameter (X-axis):", "42 mm", "Height:", "13 mm", "Strap lug width:", "41 mm", "EAN:", "4974374337351"]
HTML = "<html><body><h1>NB6030-59L</h1></body></html>"

def test_table_and_specs():
    t = citizen.table(LINES)
    assert t["Diameter (X-axis)"] == "42 mm" and t["Height"] == "13 mm" and t["Caliber"] == "9054"
    rows = citizen.spec_text(t)
    assert "Case diameter: 42 mm" in rows and "Water resistance: 100 m" in rows and "Movement: Automatic, Caliber 9054" in rows and "Thickness: 13 mm" in rows
    assert not any("lug" in r.lower() for r in rows)          # "Strap lug width: 41 mm" is not a lug width the site can trust

def test_product_name_has_series_and_reference():
    p = citizen.product("https://citizenwatch.eu/en/p/nb6030-59l/", HTML, LINES)
    assert p["title"] == "NB6030-59L" or p["title"].endswith("NB6030-59L")
    assert p["variants"][0]["price"] is None

def test_no_diameter_is_not_a_watch():
    assert citizen.product("u", "<h1>X1</h1>", ["Movement:", "Automatic"]) is None

def test_product_links_only_en_p():
    h = '<a href="/en/p/nb6092-01e/">a</a><a href="/en/series-8/">b</a><a href="https://citizenwatch.eu/en/p/nb6031-56e/#x">c</a>'
    assert citizen.product_links(h, "https://citizenwatch.eu/en/series-8/") == {"https://citizenwatch.eu/en/p/nb6092-01e/", "https://citizenwatch.eu/en/p/nb6031-56e/"}

def test_name_drops_gender_strap_and_colour():
    lines = ["AR3120-16A", "AR3120-16A", "AR3120-16A Eco-Drive Suratto Male Leather | silver", "Diameter (X-axis):", "38.4 mm"]
    lines = lines[:4]; lines[3:3] = []
    L = ["AR3120-16A", "AR3120-16A", "AR3120-16A Eco-Drive Suratto Male Leather | silver", "Diameter (X-axis):", "38.4 mm"]
    p = citizen.product("u", "<h1>AR3120-16A</h1>", L)
    assert p["title"] == "Eco-Drive Suratto AR3120-16A"

def test_us_refs_and_price():
    h = '<a href="/us/en/product/AT8294-59E">a</a><a href="/us/en/collection/attesa">b</a><a href="/us/en/product/AT8295-56E?x=1">c</a>'
    assert citizen.us_refs(h) == {"AT8294-59E", "AT8295-56E"}
    page = "<p>$30 off</p><p>Offers from $850</p><span>$1,225.00</span><div>$1,225.00</div><i>$1,225.00</i>"
    assert citizen.us_price(page) == 1225.0
    assert citizen.us_price("<p>$30</p><p>$850</p>") is None

US_LINES = ["AT8294-59E ATTESA | CITIZEN" if False else "ATTESA Black Dial Super Titanium Bracelet AT8294-59E | CITIZEN", "Additional Details", "Model & Movement", "Model", ":", "AT8294-59E",
            "Movement", ":", "H800 Eco-Drive", "Case Width", ":", "42mm", "Lug Width", ":", "21mm", "Case Material", ":", "Black Super Titanium",
            "Water Resistance", ":", "WR100/10Bar/333ft [Swimming]", "Crystal", "Material", ":", "Anti-Reflective Sapphire Crystal", "Dial", ":", "Black",
            "$1,225.00", "Add to Cart", "current price $1,225.00", "original price $1,400.00"]

def test_us_product_specs_price_and_eu_extras():
    p = citizen.us_product("https://www.citizenwatch.com/us/en/product/AT8294-59E", "<html></html>", US_LINES, {"Height": "13 mm", "Power Reserve": "50 hours"})
    assert p["title"].endswith("AT8294-59E") and p["variants"][0]["price"] == 1225.0
    b = p["body_html"]
    for need in ("Case diameter: 42mm", "Lug width: 21mm", "Water resistance: 100 m", "Movement: Solar, Caliber H800", "Crystal: Anti-Reflective Sapphire Crystal", "Thickness: 13 mm", "Power reserve: 50 hours"):
        assert need in b, need

def test_us_product_without_case_width_is_skipped():
    assert citizen.us_product("u", "<html></html>", ["x | CITIZEN", "Additional Details", "Model", ":", "A-1"]) is None
