"""Spec layouts found on brand sites whose watches came back without a case size (December 2026 diagnosis)."""
import scraper as S

def sp(text, title=""): return S.parse_specs(text, title)

def test_diameter_and_thickness_given_together():
    r = sp("Diameter/thickness\n26.87mm/6.87mm\n2-year warranty")            # Adina
    assert r["size"] == 26.87 and r["thick"] == 6.87

def test_dimension_strings():
    r = sp("Case size: 43 × 50.5 × 15.5 mm (W × H × T)\nWeight: 130 g")      # Tsar Bomba
    assert (r["size"], r["l2l"], r["thick"]) == (43.0, 50.5, 15.5)
    r = sp("Case size -\n39*46.5MM\nCase thickness -\n10MM")                  # Benlydesign
    assert (r["size"], r["l2l"], r["thick"]) == (39.0, 46.5, 10.0)
    r = sp("Dimensioni della cassa 40 x 47 x 13 mm.")                         # Lamberti, Italian inside an English page
    assert (r["size"], r["l2l"], r["thick"]) == (40.0, 47.0, 13.0)

def test_diameter_symbol_and_size_label():
    assert sp("DIMENSIONS\n: Ø42mm, lug to lug 49mm")["size"] == 42.0         # Venezianico
    assert sp("Saphirglas\n⌀ 42 mm | Uhrband 20 mm")["size"] == 42.0          # Waidzeit
    assert sp("Dimension\nSize approx. 44mm without crown")["size"] == 44.0   # Theorema
    assert sp("Dimensions:\nCase: 26 mm\nBand: 12 mm wide")["size"] == 26.0   # Watchcraft (small cases count)

def test_diameter_of_something_else_is_not_the_case():
    r = sp("Case width\n40 mm\nCase length\n40 mm\nGlass opening diameter\n35 mm")   # Slow
    assert r["size"] == 40.0

def test_german_labels_inside_an_english_page():
    r = sp("Menu\nShop\nMaße: Durchmesser 42 mm, Höhe 13,6 mm, Länge über Anstöße 51 mm\nZifferblatt Schwarz")   # Archimede
    assert r["size"] == 42.0 and r["thick"] == 13.6

def test_table_rows_and_label_value_elements():
    page = ('<table><tr><td>Case Material</td><td>Stainless Steel</td></tr><tr><td>Case Size (mm)</td><td>50.0</td></tr>'
            '<tr><td>Case Thickness (mm)</td><td>17</td></tr></table>')                                   # Nubeo / AVI-8
    r = sp(S.spec_text(page)); assert r["size"] == 50.0 and r["thick"] == 17.0
    page = '<div><span class="product-metafield-label">Diameter</span> <span class="product-metafield-value">35</span></div>'   # Kelton
    assert sp(S.spec_text(page))["size"] == 35.0
    page = '<script>var v = "<tr><th>Diam\\u00e8tre du bo\\u00eetier<\\/th><td><p>46mm<\\/p><\\/td><\\/tr>";</script>'          # WooCommerce in JSON
    assert sp(S.spec_text(page))["size"] == 46.0

def test_wix_unlabelled_measurements():
    page = ('{"textData":{"text":"Stainless Steel 316L"}}{"textData":{"text":"30 ATM"}}{"textData":{"text":"41 mm"}}'
            '{"textData":{"text":"13 mm"}}{"textData":{"text":"Black Rubber"}}')                           # Armand Nicolet
    r = sp(S.spec_text(page)); assert r["size"] == 41.0 and r["thick"] == 13.0

def test_shopify_spec_tags_and_prose():
    p = {"title": "M1", "handle": "m1", "body_html": "<p>A playful twist on road signs.</p>", "tags": ["Movement: quartz", "Width: 37mm"],
         "variants": [], "images": [], "options": []}
    assert S.to_record("Mr Jones", "https://x", p, "GBP")["size"] == 37.0
    p = dict(p, tags=[], body_html="<p>Inspired by the 60s, these trendy 40mm mecha-quartz beauties come on a 20mm strap.</p>")
    assert S.to_record("Undone", "https://x", p, "USD")["size"] == 40.0

def test_prose_fallback_needs_exactly_one_size():
    assert S.free_size("Available in 36mm and 40mm.") is None
    assert S.free_size("Comes on a 20mm strap with a 42mm box.") is None
    assert S.free_size("A daring, oversized 49mm face.") == 49.0


def test_header_is_identical_on_every_page():
    """One header everywhere: finder, compare, watch, advanced and the generated pages, with Blog and Advanced in it."""
    import re, seo_build
    want = re.search(r'<header class="top">.*?</header>', seo_build.NAV, re.S).group(0)
    assert 'href="/blog/"' in want and 'href="/advanced.html"' in want
    for f in ("index.html", "compare.html", "watch.html", "advanced.html"):
        got = re.search(r'<header class="top">.*?</header>', open(f, encoding="utf-8").read(), re.S)
        assert got and got.group(0) == want, f
