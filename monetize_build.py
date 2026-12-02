"""Monetization pieces of the build (called from build_site.py after seo_build).

Writes into dist/:
  monetize.js        monetize.json (minus its _help notes) baked in front of the monetize.js runtime
  ads.txt            only once an AdSense publisher id is set
  advertise/         'Feature your brand' page: what sponsors get, prices, contact link
  privacy/           privacy policy + affiliate / sponsored / advertising disclosures
"""
import json, pathlib, urllib.parse
import seo_build
from seo_build import esc, page, write

def contact(cfg):
    """(user, domain) for sponsor/privacy mail: monetize.json's contact_email, else the Feedback page's address."""
    e = (cfg.get("contact_email") or "").strip()
    return tuple(e.split("@", 1)) if "@" in e else seo_build.FEEDBACK_EMAIL

def mail_link(cfg, text, subject="", body="", cls=""):
    """A mailto link assembled in the browser (like the Feedback page) so address-harvesting bots don't read it from the HTML."""
    user, domain = contact(cfg)
    q = urllib.parse.urlencode({k: v for k, v in (("subject", subject), ("body", body)) if v}, quote_via=urllib.parse.quote)
    return (f'<a{" class=" + chr(34) + cls + chr(34) if cls else ""} data-wcm-mail="{esc(json.dumps([user, domain, q]))}" href="/feedback/">{esc(text)}</a>'
            '<script>document.querySelectorAll("[data-wcm-mail]").forEach(a=>{const[u,d,q]=JSON.parse(a.dataset.wcmMail),e=u+"@"+d;'
            'a.href="mailto:"+e+(q?"?"+q:"");a.textContent=a.textContent.replace("{email}",e);a.removeAttribute("data-wcm-mail")})</script>')

CONFIG = "monetize.json"

def strip_help(x):
    if isinstance(x, dict): return {k: strip_help(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, list): return [strip_help(v) for v in x]
    return x

def load(path=CONFIG):
    p = pathlib.Path(path)
    return strip_help(json.loads(p.read_text())) if p.exists() else {}

def check(cfg, brands):
    """Warnings for names that don't match any brand on the site (a typo there silently shows nothing)."""
    out = []
    for f in (cfg.get("featured") or {}).get("brands") or []:
        if f.get("brand") and f["brand"] not in brands and f["brand"] != "Example Brand":
            out.append(f"featured brand {f['brand']!r} has no watches on the site")
    for b in (cfg.get("affiliate") or {}).get("brands") or {}:
        if b not in brands and b != "Example Brand":
            out.append(f"affiliate brand {b!r} has no watches on the site")
    for r in (cfg.get("affiliate") or {}).get("retailers") or []:
        if "chrono24" in (r.get("search", "") + r.get("name", "")).lower():
            out.append("Chrono24 is listed as a retailer; it was meant to be left out")
    return out

def runtime(cfg, src=pathlib.Path(__file__).with_name("monetize.js")):
    return "window.WCM_CONFIG=" + json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n" + pathlib.Path(src).read_text()

def ads_txt(cfg):
    ads = cfg.get("ads") or {}
    client = (ads.get("client") or "").strip()
    if ads.get("provider") != "adsense" or not client.startswith("ca-pub-"): return None
    return f"google.com, {client[3:]}, DIRECT, f08c47fec0942fa0\n"

def advertise_page(cfg, n_watches, n_brands):
    tiers = (cfg.get("featured") or {}).get("pricing") or []
    mail = mail_link(cfg, "Email {email} →", "Featured placement on Watch Chooser",
                     "Brand name:\nWebsite:\nPlacement (Featured brand / Launch spotlight):\nPreferred start date:\nModel to feature (optional):\nTagline (optional, max 80 characters):\n", "maker")
    rows = "".join(f"<tr><td><b>{esc(t.get('name'))}</b></td><td>{esc(t.get('what'))}</td><td>{esc(t.get('price'))}</td></tr>" for t in tiers)
    body = ('<main class="list-page"><h1>Feature your brand on Watch Chooser</h1>'
            f'<p class="lede">Watch Chooser helps buyers find watches by the specs they care about: case size, lug-to-lug, thickness, movement, materials and more. '
            f'It lists {n_watches:,} watches from {n_brands:,} brands, most of them independent microbrands. A featured placement puts your watches in front of '
            'people who are already filtering for exactly what you make.</p>'
            '<h2>What you get</h2><ul>'
            '<li>Your watches in the <b>Sponsored</b> strip above the watch finder results. They only appear when they match the visitor\'s filters, so the people who see them are looking for a watch like yours.</li>'
            '<li>A <b>Featured</b> badge on your watch cards in the finder.</li>'
            '<li>Your own tagline under the sponsored listing.</li>'
            '<li>Spec accuracy: we check your listings before the placement starts, and you can send corrections at any time.</li></ul>'
            + (f'<h2>Placements and prices</h2><table class="list"><tr><th>Placement</th><th>What it includes</th><th>Price</th></tr>{rows}</table>' if rows else "")
            + '<h2>Ground rules</h2><ul><li>Sponsored placements are always labeled as sponsored.</li>'
            '<li>Paying never changes your specs, the filters, the sort order of normal results or anyone\'s position in them.</li>'
            '<li>We only feature brands that make their own watches (no resellers of other brands).</li></ul>'
            + f'<h2>Get in touch</h2><p>{mail}</p><p class="note">Or use the <a href="/feedback/">Feedback page</a> and pick “I run a watch brand”.</p>'
            + "</main>")
    return page("/advertise/", "Advertise: Feature Your Watch Brand", f"Put your watches in front of buyers filtering {n_watches:,} watches by spec. Featured placements for watch brands and microbrands.",
                body, [("Home", "/"), ("Advertise", "/advertise/")], ad="")

def privacy_page(cfg):
    aff = cfg.get("affiliate") or {}
    body = ('<main class="list-page"><h1>Privacy &amp; disclosures</h1>'
            '<h2>How Watch Chooser makes money</h2>'
            '<p><b>Sponsored listings.</b> Brands can pay to appear in the Sponsored strip above the watch finder results and to carry a Featured badge. '
            'These placements are always labeled. Paying does not change a brand\'s specs, the filters, or the order of normal results.</p>'
            f'<p><b>Affiliate links.</b> {esc(aff.get("disclosure") or "Some links are affiliate links: if you buy through them we may earn a commission, at no extra cost to you.")} '
            'Affiliate links are marked for search engines with rel="sponsored". We list watches whether or not their maker has an affiliate program.</p>'
            '<p><b>Advertising.</b> Some pages may show ads served by Google. Ads are labeled and are kept apart from the watch listings.</p>'
            '<h2>What we collect</h2><ul>'
            '<li><b>Your compare list</b> and a few display preferences are stored in your own browser (local storage). They never leave your device.</li>'
            '<li><b>Correction suggestions</b> you send are stored with the details you enter (an email address is optional). To stop abuse we keep a salted, one-way hash of your IP address, never the address itself.</li>'
            '<li><b>Hosting.</b> The site is served by Cloudflare, which processes standard request data (such as IP address and browser type) to deliver pages and protect against attacks.</li></ul>'
            '<h2>Cookies and advertising</h2>'
            '<p>When ads are shown, third-party vendors, including Google, use cookies to serve ads based on your prior visits to this and other websites. '
            'Google\'s use of advertising cookies enables it and its partners to serve ads based on your visits to this site and/or other sites on the Internet. '
            'You can opt out of personalized advertising in <a href="https://adssettings.google.com/" target="_blank" rel="noopener">Google Ads Settings</a>, '
            'or opt out of many third-party vendors\' cookies at <a href="https://www.aboutads.info/choices/" target="_blank" rel="noopener">aboutads.info</a>. '
            'See also <a href="https://policies.google.com/technologies/partner-sites" target="_blank" rel="noopener">how Google uses information from sites that use its services</a>.</p>'
            '<p>Affiliate partners may set a cookie when you follow one of their links, so the purchase can be credited to us.</p>'
            + f'<h2>Contact</h2><p>Questions about this page: {mail_link(cfg, "{email}", "Privacy question")}</p>'
            + "</main>")
    return page("/privacy/", "Privacy & Disclosures", "How Watch Chooser handles your data, and how it makes money: sponsored listings, affiliate links and ads.",
                body, [("Home", "/"), ("Privacy & disclosures", "/privacy/")], ad="")

def build(dist, watches, config=CONFIG):
    dist = pathlib.Path(dist)
    cfg = load(config)
    brands = {w.get("brand") for w in watches if w.get("brand")}
    for msg in check(cfg, brands): print("monetize.json:", msg)
    (dist / "monetize.js").write_text(runtime(cfg))
    txt = ads_txt(cfg)
    if txt: (dist / "ads.txt").write_text(txt)
    write(dist, "/advertise/", advertise_page(cfg, len(watches), len(brands)))
    write(dist, "/privacy/", privacy_page(cfg))
    on = [k for k, v in (("featured", any(1 for _ in (cfg.get("featured") or {}).get("brands") or [] if _.get("brand") != "Example Brand")),
                         ("affiliate", any(r.get("enabled") for r in (cfg.get("affiliate") or {}).get("retailers") or [])
                          or any(b != "Example Brand" for b in (cfg.get("affiliate") or {}).get("brands") or {})),
                         ("ads", bool(txt))) if v]
    print("monetize:", ", ".join(on) if on else "nothing switched on yet (preview with ?wcmdemo=1)")
