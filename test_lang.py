"""Pages in other languages: find the English twin, or read the labels in the page's own language."""
import pytest, lang, scraper as S

CASES = {
"de":("Detailinformationen\nArtikelnummer ED-PTJHG914\nDurchmesser 40,5 mm\nHöhe 11,25 mm\nAnstossbreite 20 mm\nGehäuse-Material Edelstahl\nFrontglas Saphirglas\nGehäuseboden Glassichtboden\nWasserdichtigkeit 5 Bar\nUhrwerk\nDas Werk MS-JH-01 auf Basis des Schweizer Automatikwerks Sellita SW300 mit einer Gangreserve von 47 Stunden",
  dict(size=40.5,thick=11.25,lug=20.0,wr=50,mat="Stainless steel",mov="Automatic",mov_model="Sellita SW300")),
"fr":("Caractéristiques\nDiamètre du boîtier 40 mm\nÉpaisseur 11,5 mm\nLargeur entre cornes 20 mm\nÉtanchéité 10 bar\nMatière du boîtier Acier inoxydable\nMouvement automatique Sellita SW200-1\nRéserve de marche 38 heures",
  dict(size=40.0,thick=11.5,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic",mov_model="Sellita SW200-1")),
"it":("Specifiche\nDiametro 41 mm\nSpessore 12 mm\nLarghezza anse 22 mm\nImpermeabilità 200 m\nMateriale cassa Acciaio inox\nMovimento automatico Sellita SW200\nRiserva di carica 38 ore",
  dict(size=41.0,thick=12.0,lug=22.0,mat="Stainless steel",mov="Automatic")),
"es":("Características\nDiámetro 42 mm\nGrosor 13 mm\nAncho de asas 22 mm\nResistencia al agua 10 ATM\nMaterial de la caja Titanio\nMovimiento automático Miyota 9015",
  dict(size=42.0,thick=13.0,lug=22.0,wr=100,mat="Titanium",mov="Automatic",mov_model="Miyota 9015")),
"pt":("Especificações\nDiâmetro 40 mm\nEspessura 12 mm\nLargura da pulseira 20 mm\nResistência à água 10 bar\nMaterial da caixa Aço inoxidável\nMovimento automático",
  dict(size=40.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"nl":("Specificaties\nDiameter 39 mm\nHoogte 11 mm\nBreedte van de band 20 mm\nWaterdichtheid 10 bar\nKastmateriaal Roestvrij staal\nUurwerk automatisch Sellita SW200",
  dict(size=39.0,thick=11.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic",mov_model="Sellita SW200")),
"sv":("Specifikationer\nDiameter 40 mm\nTjocklek 11 mm\nRembredd 20 mm\nVattentäthet 10 bar\nBoettmaterial Rostfritt stål\nUrverk automatiskt",
  dict(size=40.0,thick=11.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"pl":("Dane techniczne\nŚrednica koperty 41 mm\nGrubość 12 mm\nSzerokość paska 20 mm\nWodoszczelność 10 bar\nMateriał koperty Stal nierdzewna\nMechanizm automatyczny",
  dict(size=41.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"tr":("Teknik özellikler\nÇap 40 mm\nKalınlık 12 mm\nKordon genişliği 20 mm\nSu geçirmezlik 10 bar\nKasa malzemesi Paslanmaz çelik\nMekanizma otomatik",
  dict(size=40.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"ja":("仕様\nケース径 40mm\n厚さ 12mm\nラグ幅 20mm\n防水性能 10気圧\nケース素材 ステンレススチール\nムーブメント 自動巻き",
  dict(size=40.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"zh":("规格\n表径 40mm\n厚度 12mm\n表带宽度 20mm\n防水 10 bar\n表壳材质 不锈钢\n机芯 自动机械",
  dict(size=40.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
"ru":("Характеристики\nДиаметр 40 mm\nТолщина 12 mm\nШирина ремешка 20 mm\nВодонепроницаемость 10 bar\nМатериал корпуса Нержавеющая сталь\nМеханизм автоматический",
  dict(size=40.0,thick=12.0,lug=20.0,wr=100,mat="Stainless steel",mov="Automatic")),
}


@pytest.mark.parametrize("code", sorted(CASES))
def test_specs_are_read_from_a_page_in_its_own_language(code):
    text, want = CASES[code]
    assert lang.detect(text) == code
    got = S.parse_specs(text)
    for k, v in want.items(): assert got.get(k) == v, (code, k, got.get(k))


def test_english_text_is_left_alone():
    t = "Specifications\nCase material: Stainless steel\nDiameter 40.5 mm\nHeight 12.3 mm\nLug width 20 mm\nWater resistance 5 Bar\nThe watch is powered by an automatic movement with date."
    assert lang.detect(t) == "en" and lang.to_english(t) == t
    # an English page that happens to carry a German product name stays English
    assert lang.detect("The Edition Panthero Guillochage Blau is a watch with a 40 mm case and a sapphire crystal, water resistant to 5 bar.") == "en"
    assert S.parse_specs(t)["size"] == 40.5 and S.parse_specs(t)["thick"] == 12.3


def _page(lang_code, body, alt=None):
    link = f'<link rel="alternate" hreflang="en" href="{alt}">' if alt else ""
    return f'<html lang="{lang_code}"><head>{link}<link rel="alternate" hreflang="de" href="https://x.example/de/p/"></head><body>{body}</body></html>'

DE_BODY = "<h1>Edition Panthero</h1><table><tr><td>Durchmesser</td><td>40,5 mm</td></tr><tr><td>Höhe</td><td>11,25 mm</td></tr><tr><td>Wasserdichtigkeit</td><td>5 Bar</td></tr></table><p>Die Uhr ist mit einem Gehäuse aus Edelstahl und mit Saphirglas ausgestattet, und das Werk ist ein Automatikwerk.</p>"
EN_BODY = "<h1>Panthero</h1><table><tr><td>Diameter</td><td>40,5 mm</td></tr><tr><td>Height</td><td>12,3 mm</td></tr><tr><td>Water resistance</td><td>5 Bar</td></tr></table><p>The watch has a stainless steel case and a sapphire crystal, and the movement is an automatic with the date.</p>"


def test_english_twin_is_found_from_the_pages_own_hreflang():
    de = _page("de", DE_BODY, alt="/en/product/panthero/")
    asked = []
    def fetch(u): asked.append(u); return _page("en", EN_BODY)
    got = lang.english_page("https://x.example/de/produkt/panthero/", de, fetch)
    assert got and got[1] == "https://x.example/en/product/panthero/" and asked == [got[1]]
    assert lang.english_page("https://x.example/en/product/panthero/", _page("en", EN_BODY), fetch) is None   # already English: no extra request


def test_locale_swap_is_tried_when_the_page_names_no_english_twin_and_must_read_as_english():
    de = _page("de", DE_BODY)
    assert lang.locale_swaps("https://x.example/de/produkt/panthero/") == ["https://x.example/en/produkt/panthero/"]
    assert lang.locale_swaps("https://x.example/shop/panthero?lang=de") == ["https://x.example/shop/panthero?lang=en"]
    # the swapped page must really be English: a redirect back to German is not accepted
    assert lang.english_page("https://x.example/de/produkt/panthero/", de, lambda u: de) is None
    assert lang.english_page("https://x.example/de/produkt/panthero/", de, lambda u: (_ for _ in ()).throw(OSError("404"))) is None
    assert lang.english_page("https://x.example/de/produkt/panthero/", de, lambda u: _page("en", EN_BODY))[1].startswith("https://x.example/en/")


def test_english_page_values_win_and_the_native_page_fills_gaps():
    p = {"title": "Edition Panthero", "handle": "edition-panthero", "body_html": "", "variants": [{"price": "100"}], "images": [], "options": []}
    rec = S.to_record("Meistersinger", "https://x.example", p, "EUR", _page("de", DE_BODY), "Germany", _page("en", EN_BODY.replace("Height", "Thickness")))
    assert rec["size"] == 40.5 and rec["thick"] == 12.3 and rec["wr"] == 50 and rec["mat"] == "Stainless steel"   # English value for thickness
    only_de = S.to_record("Meistersinger", "https://x.example", p, "EUR", _page("de", DE_BODY), "Germany", None)
    assert only_de["size"] == 40.5 and only_de["thick"] == 11.25 and only_de["wr"] == 50 and only_de["lang_v"] == S.LANG_VERSION


def test_generic_adapter_reads_the_english_twin(monkeypatch):
    import generic_adapter as G
    de = _page("de", DE_BODY, alt="/en/product/panthero/")
    monkeypatch.setattr(G, "robots_ok", lambda u: True)
    monkeypatch.setattr(S, "get", lambda u, **kw: type("R", (), {"text": _page("en", EN_BODY)})())
    d = G.product_from_page("https://x.example/de/produkt/panthero/", de.replace("<body>", '<body><script type="application/ld+json">{"@type":"Product","name":"Edition Panthero","offers":{"price":"7990","priceCurrency":"EUR"}}</script>'))
    sp = S.parse_specs(d["text"])
    assert sp["size"] == 40.5 and sp["thick"] == 12.3 and sp["wr"] == 50     # thickness 12.3 comes from the English page, 11.25 from German is second


def test_incomplete_records_from_before_lang_py_are_read_again_once():
    p = {"updated_at": "2026-12-01"}
    old = {"updated_at": "2026-12-01", "parser": S.PARSER_VERSION, "size": None, "thick": None}
    assert S.unchanged(old, p) is False
    assert S.unchanged(dict(old, size=40.0), p) is True                      # complete records are not re-read
    assert S.unchanged(dict(old, lang_v=S.LANG_VERSION), p) is True          # already read with lang.py: leave it


def test_plain_english_marketing_copy_is_not_mistaken_for_another_language():
    for t in ["A lovely watch. A great diver. A steel case, a sapphire crystal, a date window and a 200 m rating. I wear it every day.",
              "Made in Italy by a small team. Pro divers love it. Is it for you? Do not miss it: a case of 40 mm with a date.",
              "Material: Titanium. Data sheet. Case 41 mm. Date. Dial: blue."]:
        assert lang.detect(t) == "en", t
        assert lang.to_english(t) == t
