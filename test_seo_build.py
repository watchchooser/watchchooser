"""Tests for the static SEO pages (seo_build.py)."""
import json, pathlib, re
import seo_build as S

def W(i, **kw):
    base = dict(id=f"{i:012x}", brand="Acme Watch Co", name=f"Diver {i}", url=f"https://acme.example/p/{i}", image_url="https://acme.example/i.jpg",
                size=40.0, thick=12.0, lug=20.0, l2l=47.0, mat="Titanium", wr=200, mov="Automatic", mov_model="NH35", country="Japan", price=450.0, currency="USD")
    base.update(kw); return base

def test_slug_handles_accents_and_symbols():
    assert S.slug("Glashütte Original") == "glashutte-original"
    assert S.slug("A. Lange & Söhne") == "a-lange-and-sohne"

def test_brand_short_and_model_name():
    assert S.brand_short("Matthew Mercury Watches") == "Matthew Mercury"
    assert S.brand_short("Ocean Crawler Watch Co") == "Ocean Crawler"
    assert S.model_name({"brand": "Ocean Crawler Watch Co", "name": "Ocean Crawler Core Diver"}) == "Core Diver"

def test_accessories_never_get_pages():
    assert S.is_accessory({"name": "Leather Watch Roll"})
    assert S.is_accessory({"name": "Timex Apple Watch Band (42mm - 45mm)", "size": 42})
    assert not S.is_accessory({"name": "Legacy 34mm Stainless Steel Bracelet Watch", "size": 34, "mov": "Quartz"})

def test_plan_quality_bar_duplicates_and_budget():
    ws = [W(1), W(2), W(3, name="Diver 1"),                        # 3 = exact duplicate of 1 (same name + specs)
          W(4, name="Diver 1", dial_color=["Blue"]),              # same name, visibly different -> own page
          W(5, size=None, thick=None, lug=None, l2l=None, mat=None),  # too few specs
          W(6, image_url=None), W(7, name="Strap Changing Tool")]
    info = S.plan(ws, reserved_files=0)
    ids = {w["id"] for w in info["pages"]}
    assert ids == {W(1)["id"], W(2)["id"], W(4)["id"]}
    assert ws[2]["p"] == ws[0]["p"]                               # duplicate links to the primary page
    assert ws[0]["p"].startswith("/brands/acme-watch-co/diver-1") and ws[3]["p"] != ws[0]["p"]
    assert "p" not in ws[4]
    S.FILE_LIMIT, old = S.HEADROOM + S.SHARD_SLOTS + 2, S.FILE_LIMIT
    try:
        info = S.plan([W(i) for i in range(10, 20)], 0)
        assert len(info["pages"]) == 2 and len(info["dyn"]) == 8    # the rest are built on request, not dropped
        assert all(w["p"].startswith("/brands/") for w in info["dyn"])
    finally:
        S.FILE_LIMIT = old

def test_fmt_matches_fields_js():
    assert S.fmt({"size": 38.0}, "size") == "38 mm"
    assert S.fmt({"freq": 28800}, "freq") == "28,800 bph (4 Hz)"
    assert S.fmt({"price": 1250.0, "currency": "EUR"}, "price") == "EUR 1,250"
    assert S.cell({"na": ["battery"]}, "battery").count("N/A") == 1
    assert "Unknown" in S.cell({}, "l2l")

def test_build_writes_crawlable_site(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "INDEX_WATCH_PAGES", True)   # the rules for when watch pages are offered to search again
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    ws = [W(i, brand=b, mat=m) for i, (b, m) in enumerate([(b, m) for b in ("Acme", "Borealis", "Cobalt", "Delta") for m in ("Titanium",) * 4], 1)]
    rep = S.build(tmp_path, ws, brands_json="/nonexistent")
    assert rep["watch_pages"] == 16
    page = (tmp_path / ws[0]["p"].strip("/") / "index.html").read_text()
    assert '<link rel="canonical" href="https://watchchooser.com' + ws[0]["p"] + '">' in page
    lds = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page)]
    prod = next(x for x in lds if x["@type"] == "Product")
    assert prod["offers"]["price"] == "450" and prod["brand"]["name"] == "Acme"
    assert any(x["@type"] == "BreadcrumbList" for x in lds)
    assert (tmp_path / "materials/titanium/index.html").exists()          # 16 watches, 4 brands -> published
    assert not (tmp_path / "materials/bronze/index.html").exists()        # no data -> no thin page
    robots = (tmp_path / "robots.txt").read_text()
    assert "Disallow: /*?" in robots and "Sitemap: https://watchchooser.com/sitemap.xml" in robots
    sm = (tmp_path / "sitemaps/watches-1.xml").read_text()
    assert sm.count("<loc>") == 16
    # collection pages are linked only from /browse/ (which lists all of them); other pages don't link to them
    import re as _re
    from seo_landings import LANDINGS as _L
    lp = {l["path"] for l in _L}
    published = {"/" + str(f.parent.relative_to(tmp_path)) + "/" for f in tmp_path.rglob("index.html")} & lp
    assert published and set(_re.findall(r'href="([^"#?]+)"', (tmp_path / "browse/index.html").read_text())) >= published
    for f in tmp_path.rglob("*.html"):
        if f == tmp_path / "browse/index.html": continue
        assert not set(_re.findall(r'href="([^"#?]+)"', f.read_text())) & lp, f
    one = (tmp_path / sorted(published)[0].strip("/") / "index.html").read_text()
    assert _re.search(r"</h1>\s*<h2>At a Glance</h2>", one)          # nothing between the heading and At a glance
    assert (tmp_path / "404.html").exists() and not (tmp_path / "_routes.json").exists()


def test_robots_blocks_scrapers_but_not_search_engines():
    import seo_build as B
    from urllib.robotparser import RobotFileParser
    rp = RobotFileParser(); rp.parse(B.robots_txt().splitlines())
    for ok in ("Googlebot", "Googlebot-Image", "Bingbot", "DuckDuckBot", "Applebot", "YandexBot", "OAI-SearchBot", "Slurp"):
        assert rp.can_fetch(ok, "https://watchchooser.com/brands/seiko/"), ok
        assert not rp.can_fetch(ok, "https://watchchooser.com/admin"), ok
    for bad in ("GPTBot", "CCBot", "ClaudeBot", "Google-Extended", "Bytespider", "AhrefsBot", "PerplexityBot"):
        assert not rp.can_fetch(bad, "https://watchchooser.com/brands/seiko/"), bad
    assert "Sitemap: https://watchchooser.com/sitemap.xml" in B.robots_txt()


def test_feedback_page_and_footer_link():
    import seo_build as SB
    h = SB.feedback_page()
    assert "<h1>Feedback</h1>" in h and 'id="fb"' in h
    assert "watchchooser@gmail.com" not in h          # assembled in the browser, not harvestable from raw HTML
    assert 'href="/feedback/"' in SB.FOOT              # every generated page links to it
    assert 'href="/feedback/"' in open("index.html").read()
    for f in ("watch.html", "compare.html"):
        assert 'href="/feedback/"' in open(f).read()


def test_offers_html():
    import seo_build as SB
    assert SB.offers_html({}) == ""
    h = SB.offers_html({"offers": [{"store": "sugesswatch.com", "url": "https://x.example/p", "price": 259.0, "currency": "USD", "from": True}]})
    assert "Also sold at" in h and "sugesswatch.com" in h and "from $259" in h and 'href="https://x.example/p"' in h


def test_shards_and_hash(tmp_path):
    import json
    n = S.build_shards(tmp_path, {f"/brands/a/w{i}/": "<html>%d</html>" % i for i in range(50)})
    meta = json.loads((tmp_path / "_wdata" / "meta.json").read_text())
    assert meta == {"n": n, "pages": 50, "moved": 0}
    p = "/brands/a/w7/"
    raw = (tmp_path / "_wdata" / f"{S.fnv1a(p) % n}.txt").read_text()
    head, body = raw.split("\n", 1)
    start, length = json.loads(head)[p]
    assert body[start:start + length] == "<html>7</html>"
    assert S.fnv1a("/brands/erebus-watches/ascent-34/") == 1683746007     # same value the Pages Function computes


def test_site_pages_and_footer():
    import site_pages as SP
    assert all(p in SP.FOOTER_LINKS for p in SP.PATHS[:-1] + ["/feedback/"])
    for make in SP.ALL:
        path, title, desc, body = make()
        assert path in SP.PATHS and "<h1>" in body and "@watchchooser.com" not in body   # addresses filled in by script


def test_short_name_keeps_short_names_and_cuts_long_ones():
    import seo_build as sb
    assert sb.short_name("Seiko 5 Sports SRPD", 54) == "Seiko 5 Sports SRPD"
    long = "Addiesdive Men's Quartz Analog Watch with Square Dial Leather Strap（MY-RM05）"
    out = sb.short_name(long, 54)
    assert len(out) <= 54 and "（" not in out and not out.endswith((" ", "|", "-", "("))
    assert out.startswith("Addiesdive Men's Quartz Analog")


def test_short_name_keeps_whole_pipe_segments():
    import seo_build as sb
    out = sb.short_name("1903 First Flight 40 | Black | Second Wave | Limited Edition Dive Watch Special", 45)
    assert out == "1903 First Flight 40 | Black | Second Wave"


def test_short_name_never_leaves_open_bracket():
    import seo_build as sb
    out = sb.short_name("Brand Chronograph Automatic Watch (Sapphire Crystal 200m Water Resistant)", 45)
    assert "(" not in out or out.count("(") == out.count(")")
    assert len(out) <= 45


def test_short_name_handles_tiny_or_negative_limits():
    import seo_build as sb
    assert len(sb.short_name("Brand Model Name", -5)) <= 1
    assert sb.short_name("", 10) == ""
    assert len(sb.short_name("A very long watch name indeed", 3)) <= 3


def test_shortened_titles_stay_unique():
    import seo_build as sb
    sb.TITLES.clear()
    base = "Memphis Belle Ardito 500 Acciaio Quadrante Nero Indici"
    a = dict(brand="Memphis Belle", name=base + " Tan e Cinturino Camouflage Edizione", p="/brands/x/a/")
    b = dict(brand="Memphis Belle", name=base + " Bianchi e Cinturino Gomma FKM Edizione", p="/brands/x/b/")
    ta = sb.short_name(sb.display_name(a), sb.TITLE_MAX - 6)
    tb = sb.short_name(sb.display_name(b), sb.TITLE_MAX - 6)
    assert ta == tb                      # the cut makes them identical...
    assert sb.TITLES.setdefault(ta + " Specs", a["p"]) == a["p"]
    assert sb.TITLES.setdefault(tb + " Specs", b["p"]) != b["p"]   # ...and the registry spots the collision



def test_redirects_beyond_the_cap_go_in_the_shards(tmp_path):
    import json
    pages = {"/brands/a/w1/": "<html>1</html>"}
    n = S.build_shards(tmp_path, pages, {"/brands/a/old-blue/": "/brands/a/w1/?v=blue", "/brands/a/w1/": "/x/"})
    found = {}
    for k in range(n):
        t = (tmp_path / "_wdata" / f"{k}.txt").read_text()
        found.update(json.loads(t.split("\n", 1)[0]))
    assert found["/brands/a/old-blue/"] == "/brands/a/w1/?v=blue"
    assert isinstance(found["/brands/a/w1/"], list)            # a live page is never replaced by a redirect
    assert json.loads((tmp_path / "_wdata" / "meta.json").read_text())["moved"] == 1


def test_blog_page_shells_and_crawler_files(tmp_path):
    """functions/blog/[[path]].js fills these shells from the database; robots, headers and the sitemap index know the blog."""
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    ws = [W(i, brand=b) for i, b in enumerate(["Acme", "Borealis", "Cobalt"] * 3, 1)]
    S.build(tmp_path, ws, brands_json="/nonexistent")
    for name in ("blog-index", "blog-post"):
        t = (tmp_path / "_tpl" / f"{name}.html").read_text()
        for tok in ("__WC_TITLE__", "__WC_DESC__", "__WC_BODY_HTML__", "__WC_HEAD_HTML__", "__WC_SUB__"):
            assert tok in t, (name, tok)
        assert '<link rel="canonical" href="https://watchchooser.com/blog/__WC_SUB__">' in t and 'href="/blog/">News</a>' in t
    assert '"@type":"BreadcrumbList"' in (tmp_path / "_tpl" / "blog-post.html").read_text()
    assert '<ol><li><a href="/blog/">Watch News</a></li></ol>' in (tmp_path / "_tpl" / "blog-post.html").read_text()
    assert 'class="crumbs"' not in (tmp_path / "_tpl" / "blog-index.html").read_text()


def test_no_breadcrumb_names_home_or_the_page_itself(tmp_path):
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    S.build(tmp_path, [W(i, brand=b) for i, b in enumerate(["Acme", "Borealis", "Cobalt", "Delta"] * 4, 1)], brands_json="/nonexistent")
    seen = 0
    for f in tmp_path.rglob("index.html"):
        path = "/" + f.parent.relative_to(tmp_path).as_posix().strip(".") + "/"
        m = re.search(r'<nav class="crumbs".*?</nav>', f.read_text(encoding="utf-8"), re.S)
        if not m: continue
        links = re.findall(r'href="([^"]*)"', m.group(0)); seen += 1
        assert links and "/" not in links and path not in links and "aria-current" not in m.group(0), (path, links)
    assert seen >= 16
    for top in ("brands", "browse", "guides", "stats", "about", "feedback"):
        assert 'class="crumbs"' not in (tmp_path / top / "index.html").read_text(encoding="utf-8"), top
    assert "Disallow: /_tpl/" in (tmp_path / "robots.txt").read_text()
    assert "/_tpl/*\n  X-Robots-Tag: noindex" in (tmp_path / "_headers").read_text()
    assert "<loc>https://watchchooser.com/blog/sitemap.xml</loc>" in (tmp_path / "sitemap.xml").read_text()


def test_offer_availability_follows_the_data(tmp_path):
    """Offer.availability says InStock only for watches the shop lists as available; unknown stays out."""
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    ws = [W(1, available=True), W(2, available=False), W(3, available=None), W(4, price=None)]
    S.build(tmp_path, ws, brands_json="/nonexistent")
    def offer(w):
        page = (tmp_path / w["p"].strip("/") / "index.html").read_text()
        for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
            d = json.loads(blob)
            if d.get("@type") == "Product": return d.get("offers")
    got = {w["id"]: offer(w) for w in ws if "p" in w}
    assert got[ws[0]["id"]]["availability"].endswith("InStock")
    assert got[ws[1]["id"]]["availability"].endswith("OutOfStock")
    assert "availability" not in got[ws[2]["id"]]
    assert got[ws[3]["id"]] is None


def test_makers_description_is_never_copied(tmp_path):
    """Search and ad reviews treat copied text as low value: the maker's words stay off our pages and schema."""
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    ws = [W(1, blurb="A 38 mm field watch inspired by Swedish archive designs, built to be worn every day.")]
    S.build(tmp_path, ws, brands_json="/nonexistent")
    page = (tmp_path / ws[0]["p"].strip("/") / "index.html").read_text()
    assert "inspired by Swedish archive designs" not in page


def test_thin_pages_are_noindex_without_ads(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "INDEX_WATCH_PAGES", True)   # the rules for when watch pages are offered to search again
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    full, thin = W(1), W(2)
    thin.pop("l2l", None)
    S.build(tmp_path, [full, thin], brands_json="/nonexistent")
    read = lambda w: (tmp_path / w["p"].strip("/") / "index.html").read_text()
    sitemap = "".join(p.read_text() for p in (tmp_path / "sitemaps").glob("*.xml"))
    for w, ok in ((full, S.indexable_watch(full)), (thin, False)):
        assert ("noindex" not in read(w)) == ok
        assert ("adsbygoogle.js" in read(w)) == ok
        assert (w["p"] in sitemap) == ok
    assert "adsbygoogle.js" in (tmp_path / "guides/watch-size/index.html").read_text()
    assert "adsbygoogle.js" not in (tmp_path / "404.html").read_text()
    assert "adsbygoogle.js" not in (tmp_path / "privacy/index.html").read_text()

def _read_redirects(dist):
    return dict((l.split()[0], l.split()[1]) for l in (dist / "_redirects").read_text().splitlines() if l.count(" ") >= 2 and l.endswith("301"))

def test_published_page_stays_down_to_stay_score_but_new_pages_need_the_full_bar():
    weak = dict(size=None, thick=None, lug=None, l2l=None)            # four specs gone: score 6
    a = W(1)
    b = W(2, **weak, mat=None)                                         # score 5: below the entry bar
    c = W(3, **weak, mat=None, wr=None, mov_model=None)                # score 3: below the stay bar too
    assert S.score(b) == 5 and S.score(c) == 3
    ids = lambda info: {w["id"] for w in info["pages"] + info["dyn"]}
    assert ids(S.plan([dict(a), dict(b), dict(c)], 0)) == {a["id"]}                           # nothing published yet: only the full bar
    assert ids(S.plan([dict(a), dict(b), dict(c)], 0, stay={b["id"], c["id"]})) == {a["id"], b["id"]}   # b is kept, c is not

def test_page_that_disappears_is_redirected_in_this_and_every_later_build(tmp_path):
    ledger = tmp_path / "ledger.json"
    good, other = W(1), W(2, name="Other 2")
    d1 = tmp_path / "d1"; d1.mkdir()
    S.build(d1, [dict(good), dict(other)], brands_json="/nonexistent", ledger_path=str(ledger))
    led = json.loads(ledger.read_text())
    path = next(p for p, i in led["live"].items() if i == good["id"])
    assert path.startswith("/brands/acme-watch-co/") and not led["gone"]
    # the watch loses its image and most specs: below even the stay bar
    broken = W(1, image_url=None, size=None, thick=None, lug=None, l2l=None, mat=None, wr=None)
    d2 = tmp_path / "d2"; d2.mkdir()
    S.build(d2, [broken, dict(other)], brands_json="/nonexistent", ledger_path=str(ledger))
    assert not (d2 / path.strip("/") / "index.html").exists()
    assert _read_redirects(d2)[path] == "/brands/acme-watch-co/"        # the brand still has a page: send visitors there
    assert json.loads(ledger.read_text())["gone"] == [path]
    # a later build does not forget it
    d3 = tmp_path / "d3"; d3.mkdir()
    S.build(d3, [broken, dict(other)], brands_json="/nonexistent", ledger_path=str(ledger))
    assert _read_redirects(d3)[path] == "/brands/acme-watch-co/"

def test_gone_page_of_a_brand_without_pages_goes_to_brand_index_and_comes_back_when_live_again(tmp_path):
    ledger = tmp_path / "ledger.json"
    only = W(1, brand="Solo Brand", name="Solo 1")
    d1 = tmp_path / "d1"; d1.mkdir()
    S.build(d1, [dict(only), W(2, name="Other 2")], brands_json="/nonexistent", ledger_path=str(ledger))
    path = next(p for p, i in json.loads(ledger.read_text())["live"].items() if i == only["id"])
    d2 = tmp_path / "d2"; d2.mkdir()
    S.build(d2, [W(1, brand="Solo Brand", name="Solo 1", image_url=None), W(2, name="Other 2")], brands_json="/nonexistent", ledger_path=str(ledger))
    assert _read_redirects(d2)[path] == "/brands/"                      # no brand page left to send them to
    d3 = tmp_path / "d3"; d3.mkdir()
    S.build(d3, [dict(only), W(2, name="Other 2")], brands_json="/nonexistent", ledger_path=str(ledger))
    assert path not in _read_redirects(d3) and json.loads(ledger.read_text())["gone"] == []   # back: no redirect, forgotten


def test_indexnow_key_file_is_published(tmp_path):
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    S.build(tmp_path, [W(1)], brands_json="/nonexistent")
    assert (tmp_path / f"{S.INDEXNOW_KEY}.txt").read_text() == S.INDEXNOW_KEY


def test_ads_txt_is_published(tmp_path):
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    S.build(tmp_path, [W(1)], brands_json="/nonexistent")
    assert (tmp_path / "ads.txt").read_text() == "google.com, pub-7455278552185023, DIRECT, f08c47fec0942fa0\n"


def test_card_name_is_short_on_brand_pages():
    import seo_build as sb
    long = "Proxima PX1747 39mm Men Mechanical Watches C3 BGW9 Sunburst Dial Sapphire Glass Automatic Watch Ceramic Bezel"
    assert sb.card_name({"brand": "Proxima", "name": long}) == "PX1747 39mm"
    assert len(sb.card_name({"brand": "X", "name": "A very long model name that just keeps going and going on"})) <= 39


def test_watch_pages_stay_out_of_search(tmp_path):
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    w = W(1)
    S.build(tmp_path, [w], brands_json="/nonexistent")
    page = (tmp_path / w["p"].strip("/") / "index.html").read_text()
    assert "noindex" in page and "adsbygoogle.js" not in page
    assert "watches-1.xml" not in (tmp_path / "sitemap.xml").read_text()


def test_articles_are_listed_and_carry_ads(tmp_path):
    (tmp_path / "index.html").write_text("<html><body><!--SEO:BROWSE--></body></html>")
    S.build(tmp_path, [W(i) for i in range(1, 30)], brands_json="/nonexistent")
    index = (tmp_path / "guides/index.html").read_text()
    pages = (tmp_path / "sitemaps/pages.xml").read_text()
    for path, *_ in S.guides.ARTICLES:
        page = (tmp_path / path.strip("/") / "index.html").read_text()
        assert path in index and path in pages and "adsbygoogle.js" in page and "noindex" not in page
