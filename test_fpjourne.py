import fpjourne as F

CARD = ('<a href="/collections/ruthenium-collection/octa-calendrier"><picture><source type="image/webp" '
        'srcset="https://back.fpjourne.com/uploads/small_q.webp 640w, https://back.fpjourne.com/uploads/medium_q.webp 1280w">'
        '<img src="https://back.fpjourne.com/uploads/thumbnail_q.png"></picture><h3>Octa Calendrier</h3></a>')
PAGE = ('<div><h1>Octa Calendrier</h1><small>Ruthenium Collection</small><p>Ref. Q - Calibre 1300</p></div>'
        '<ul><li><p><span>Case:&nbsp;</span>Platinum</p></li><li><p><span>Diameter:&nbsp;</span>40 mm</p></li>'
        '<li><p><span>Overall height:&nbsp;</span>10.6 mm</p></li></ul><h3>Movement technical specifications</h3>'
        '<p>Automatic winding<br>Power reserve: 120 hours</p><p>Diameter: 30.80 mm</p>')


def test_card_gives_the_watch_its_own_photo():
    assert F.cards(CARD, "ruthenium-collection") == [("https://www.fpjourne.com/collections/ruthenium-collection/octa-calendrier",
                                                      "https://back.fpjourne.com/uploads/medium_q.webp")]


def test_case_figures_not_the_movement_ones():
    d = F.details(PAGE)
    assert (d["Diameter"], d["Overall height"], d["movement"], d["ref"], d["calibre"]) == ("40 mm", "10.6 mm", "Automatic", "Q", "1300")
    assert F.details("<h1>Ruthenium Collection</h1><p>The first limited series</p>") is None


def test_record(tmp_path, monkeypatch):
    import scraper as S

    class R:
        def __init__(self, t): self.text = t
    pages = {F.BASE + "/collections/ruthenium-collection": CARD,
             F.BASE + "/collections/ruthenium-collection/octa-calendrier": PAGE}
    monkeypatch.setattr(S, "get", lambda u, *a, **k: R(pages.get(u, "")))
    [rec] = F.scrape("F.P. Journe", "F.P. Journe", F.BASE, tmp_path, [], images=False)
    assert rec["name"] == "Octa Calendrier Ruthenium"
    assert (rec["size"], rec["thick"], rec["mov"], rec["available"]) == (40.0, 10.6, "Automatic", None)


def test_variant_or_separate_watch():
    def w(slug, name, cal, url="u"):
        return (slug, url, "i", {"name": name, "calibre": cal, "Diameter": "40 mm"})
    names = [(n, len(v)) for n, v in F.group([
        w("elegante-collection", "élégante 40 mm Titanium", "1210"),
        w("elegante-collection", "élégante 40 mm Titalyt® 2 rows of diamonds", "1210"),
        w("classique-collection", "Divine DN 40 or 42 mm", "1300.3"),
        w("octa-collection", "Divine DN 40 or 42 mm", "1300.3"),
        w("ruthenium-collection", "Octa Calendrier", "1300"),
        w("octa-collection", "Octa Calendrier", "1300"),
    ])]
    assert names == [("élégante 40 mm", 2), ("Divine DN", 2), ("Octa Calendrier Ruthenium", 1), ("Octa Calendrier", 1)]


def test_materials_are_variants_and_same_names_stay_distinct():
    def w(slug, name, cal, url, ref, case="Platinum"):
        return (slug, url, "i", {"name": name, "calibre": cal, "ref": ref, "Diameter": "44 mm", "Case": case})
    names = [(n, len(v)) for n, v in F.group([
        w("linesport-collection", "Centigraphe CTS2", "1506", "a", "CTS2", "Titanium"),
        w("linesport-collection", "Centigraphe CT2", "1506", "b", "CT2"),
        w("classique-collection", "Chronomètre à Résonance", "1520", "c", "RQ"),
        w("souveraine-collection", "Chronomètre à Résonance", "1499", "d", "RN"),
        w("elegante-collection", "élégante Titalyt® 48 mm", "1210", "e", "ELHT"),
        w("elegante-collection", "élégante 48 mm Titanium", "1210", "f", "ELHT"),
    ])]
    assert names == [("Centigraphe", 2), ("Chronomètre à Résonance", 1), ("Chronomètre à Résonance RN", 1), ("élégante 48 mm", 2)]


def test_case_size():
    assert F.case_size("Octa UTC", "38 or 40 mm") == 40
    assert F.case_size("Vagabondage", "45.2 x 37.5 mm") == 37.5
    assert F.case_size("élégante 48 mm", "48 x 40 mm") == 48
