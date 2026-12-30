"""Regression test for build_site.py's loader: watches.json at the repo root can be a plain
array (old scrapes) or a {"parts": [...]} manifest (current scraper output, to stay under
Cloudflare Pages' 25 MiB/file limit) -- load_watches() must handle both."""
import json
import build_site as B


def test_load_watches_handles_plain_array(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    data = [{"brand": "Seiko", "name": "5"}, {"brand": "Citizen", "name": "Eco"}]
    (tmp_path / "watches.json").write_text(json.dumps(data))
    assert B.load_watches() == data


def test_load_watches_handles_parts_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    part_a = [{"brand": "Seiko", "name": "5"}]
    part_b = [{"brand": "Citizen", "name": "Eco"}]
    (tmp_path / "watches-0.json").write_text(json.dumps(part_a))
    (tmp_path / "watches-1.json").write_text(json.dumps(part_b))
    (tmp_path / "watches.json").write_text(json.dumps({"parts": ["watches-0.json", "watches-1.json"]}))
    assert B.load_watches() == part_a + part_b


def test_main_builds_dist_from_parts_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    watches = [{"brand": "Seiko", "name": "5", "images": ["drop-me.jpg"], "variants": [{"name": "Blue", "sku": "drop-me"}]}]
    (tmp_path / "watches-0.json").write_text(json.dumps(watches))
    (tmp_path / "watches.json").write_text(json.dumps({"parts": ["watches-0.json"]}))
    (tmp_path / "index.html").write_text("<html></html>")
    monkeypatch.setattr(B.review, "reason", lambda w: None)   # bare test records would be held for review
    B.main(str(tmp_path / "dist"))
    out = json.loads((tmp_path / "dist" / "watches.json").read_text())
    assert out[0]["brand"] == "Seiko"
    assert "images" not in out[0]
    assert "sku" not in out[0]["variants"][0]


def test_non_watches_go_to_admin_review(tmp_path, monkeypatch):
    import json, pathlib, shutil, build_site as B, review
    root = pathlib.Path(__file__).parent
    ws = [dict(brand="Acme", name=n, url=f"https://a.example/{i}", price=100.0, currency="USD", size=s)
          for i, (n, s) in enumerate([("Diver 40", 40.0), ("Doppel Uhrenbeweger Navy", None), ("Watch Roll - Cork", None), ("Gift Card", None)])]
    for p in root.iterdir():
        if p.is_file() and p.suffix in (".html", ".js", ".css", ".py"): shutil.copy(p, tmp_path / p.name)
    (tmp_path / "watches.json").write_text(json.dumps(ws))
    ids = [B.watch_id(w["url"]) for w in ws]
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(review, "load_decisions", lambda *a: {"published": {ids[2]}, "removed": {ids[3]}})
    B.main("dist")
    held = json.loads((tmp_path / "dist/admin/review.json").read_text())
    public = {w["id"] for w in json.loads((tmp_path / "dist/watches.json").read_text())}
    assert [h["watch"]["id"] for h in held] == [ids[1]] and held[0]["reason"].startswith("Not a watch")
    assert public == {ids[0], ids[2]}


def test_admin_pages_share_one_top_nav():
    """Every admin page loads /admin/nav.js (built from admin-nav.js), so the top tabs can't differ between pages."""
    import pathlib
    for page in ("admin.html", "admin-news.html", "admin-pages.html"):
        assert '<script src="/admin/nav.js"></script>' in pathlib.Path(page).read_text(), page
    js = pathlib.Path("admin-nav.js").read_text()
    for target in ("/admin#listings", "/admin#quality", "/admin/news#proposed"):
        assert target in js
    assert 'admin-nav.js' in pathlib.Path("build_site.py").read_text()


def test_site_css_keeps_phones_from_scrolling_sideways():
    """Mobile rules that stop sideways scrolling: global clip, wrapping top menu, tables that shrink on phones."""
    import pathlib
    css = pathlib.Path("site.css").read_text()
    assert "html,body{max-width:100%;overflow-x:clip}" in css
    assert "header.top nav{display:flex;flex-wrap:wrap" in css
    assert "table.list{table-layout:auto" in css


def test_stock_changes_logged(tmp_path):
    import merge_shards as m
    prev = [{"url": "a", "brand": "B", "name": "A", "available": True}, {"url": "b", "brand": "B", "name": "B", "available": False},
            {"url": "c", "brand": "B", "name": "C", "available": True}]
    new = [{"url": "a", "brand": "B", "name": "A", "available": False}, {"url": "b", "brand": "B", "name": "B", "available": True},
           {"url": "c", "brand": "B", "name": "C", "available": True}, {"url": "d", "brand": "B", "name": "D", "available": False}]
    ev = {e["url"]: e["e"] for e in m.stock_changes(prev, new, "2026-12-14")}
    assert ev == {"a": "sold_out", "b": "back", "d": "new_sold_out"}
    import build_site
    (tmp_path / "e.json").write_text('[{"d":"2026-12-01","url":"a","e":"sold_out"},{"d":"2026-12-02","url":"b","e":"sold_out"},{"d":"2026-12-05","url":"b","e":"back"},{"d":"2026-12-06","url":"d","e":"new_sold_out"}]')
    assert build_site.stock_dates(str(tmp_path / "e.json")) == {"a": "2026-12-01", "d": "~2026-12-06"}


def test_watch_pages_have_no_how_it_compares_section():
    """Removed at the owner's request, 30 Dec 2026."""
    import seo_build as S
    w = {"id": "a1", "brand": "A", "name": "Diver", "url": "https://a.example/diver", "p": "/brands/a/diver/", "size": 46, "l2l": 60, "thick": 12, "wr": 200, "mov": "Automatic", "image_url": "https://a.example/d.jpg"}
    html = S.watch_page(w, {"A": "a"}, {}, {}, {})
    assert "How It Compares" not in html and "Full Specifications" in html


def test_watch_page_breadcrumb_is_all_brands_then_the_brand():
    import seo_build as S
    w = {"id": "a1", "brand": "Benrus", "name": "Type I", "url": "https://a.example/t", "p": "/brands/benrus/type-i/", "size": 42, "image_url": "https://a.example/d.jpg"}
    html = S.watch_page(w, {"Benrus": "benrus"}, {}, {}, {})
    assert '<ol><li><a href="/brands/">All Brands</a></li><li><a href="/brands/benrus/">Benrus</a></li></ol>' in html
    brand = S.crumbs_html([("Home", "/"), ("Brands", "/brands/"), ("Benrus", "/brands/benrus/")])
    assert brand.endswith('<li aria-current="page">Benrus</li></ol></nav>')          # other pages keep theirs
