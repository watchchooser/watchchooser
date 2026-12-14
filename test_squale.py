import squale
from scraper import page_lines, to_record

PAGE = """<h1>2002 Blue</h1><p>REF. 2002.X</p><p>$ 1.965,00</p><button>Add to Cart</button><img id="pdv2MainImg" src="/live/assets/media/upload/a.png">
<h4>Technical specifications</h4><p>Movement</p><p>Movement type (e.g Automatic)</p><p>Automatic</p><p>Movement</p><p>Sellita SW 200-1</p>
<p>Case</p><p>Lugs Depth</p><p>22 mm</p><p>Lugs Width</p><p>49 mm</p><p>Width</p><p>16 mm</p><p>Case Material</p><p>316 L Steel</p>
<p>Water Resistant</p><p>100 ATM</p><p>Diameter</p><p>44 mm</p><p>Strap</p><p>Width</p><p>22 mm</p><p>SHIPPING &amp; RETURNS</p>"""

def test_squale_page():
    p = squale.product("https://www.squale.ch/en/2002-blue", PAGE, page_lines(PAGE))
    r = to_record("Squale", "https://www.squale.ch", p, "USD")
    assert (r["price"], r["size"], r["thick"], r["l2l"], r["lug"], r["wr"], r["mat"], r["available"]) == (1965.0, 44, 16, 49, 22, 1000, "Stainless steel", True)
    assert r["image_url"].endswith("a.png")

def test_squale_strap_page_is_not_a_watch():
    assert squale.product("u", "<h1>Strap</h1>", ["Strap"]) is None
