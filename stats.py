"""The /stats/ page: figures about everything in the catalogue, computed at build time."""
import collections, html, re

esc = lambda s: html.escape(str(s), quote=True)

def usd(w):
    p = w.get("price")
    if not p or w.get("_price_bad"): return None
    if (w.get("currency") or "USD") != "USD":
        if not w.get("fx"): return None
        p = float(p) * w["fx"]
    p = float(p)
    return p if p >= 20 else None                          # a few dollars is a deposit or placeholder, not a watch price

def _num(w, k, lo, hi):
    v = w.get(k)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None

def _table(head, rows):
    return (f'<table class="list"><thead><tr><th>{esc(head[0])}</th><th>{esc(head[1])}</th></tr></thead><tbody>'
            + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in rows) + "</tbody></table>")

def _counts(ws, head, values, top=12):
    c = collections.Counter()
    for w in ws:
        for v in values(w):
            if v not in (None, ""): c[v] += 1
    known = sum(1 for w in ws if any(v not in (None, "") for v in values(w)))
    if not c: return ""
    rows = [(esc(k), f"{n:,}") for k, n in c.most_common(top)]
    return f"<h2>{esc(head)}</h2>" + _table((head, "Watches"), rows) + f'<p class="note">Known for {known:,} of {len(ws):,} watches.</p>'

# Records that would top a ranking without being a single watch for sale: sets, "contact us" prices, clocks
ODD = re.compile(r"\bset (of|de)\b|contact(ez)?[ -]+(us|nous)|\bclocks?\b|\bstrap\b", re.I)

def _rank(ws, head, key, show, high=True, n=5):
    got = [(key(w), w) for w in ws if w.get("p") and w.get("mov") and not ODD.search(w["name"])]     # no movement listed: may be a strap
    got = sorted([x for x in got if x[0] is not None], key=lambda x: (-x[0] if high else x[0], x[1]["p"]))[:n]
    if not got: return ""
    return f"<h2>{esc(head)}</h2>" + _table(("Watch", head.split()[-1]), [
        (f'<a href="{esc(w["p"])}">{esc(w["brand"])} {esc(w["name"])}</a>', esc(show(v))) for v, w in got])

def body(ws):
    brands = {w["brand"] for w in ws}
    countries = {w["country"] for w in ws if w.get("country")}
    prices = sorted(p for p in map(usd, ws) if p)
    facts = [("Watches", f"{len(ws):,}"), ("Brands", f"{len(brands):,}"), ("Countries", f"{len(countries):,}")]
    if prices: facts.append(("Median price", f"${prices[len(prices) // 2]:,.0f}"))
    facts.append(("Sold out", f"{sum(1 for w in ws if w.get('sold_out')):,}"))
    mat = lambda w: [("Stainless steel" if str(w.get("mat")).startswith("Stainless") else w.get("mat"))]
    money = lambda v: f"${v:,.0f}"
    mm = lambda v: f"{v:g} mm"
    ranks = (_rank(ws, "Most Expensive by Price", usd, money) + _rank(ws, "Least Expensive by Price", usd, money, high=False)
             + _rank(ws, "Thinnest by Thickness", lambda w: _num(w, "thick", 3, 30), mm, high=False) + _rank(ws, "Thickest by Thickness", lambda w: _num(w, "thick", 3, 30), mm)
             + _rank(ws, "Smallest by Diameter", lambda w: _num(w, "size", 22, 60), mm, high=False) + _rank(ws, "Largest by Diameter", lambda w: _num(w, "size", 22, 60), mm)
             + _rank(ws, "Deepest Water Resistance", lambda w: _num(w, "wr", 1, 12000), lambda v: f"{v:,g} m")
             + _rank(ws, "Longest Power Reserve", lambda w: _num(w, "pr", 1, 2000), lambda v: f"{v:g} hours"))
    counts = (_counts(ws, "Case Material", mat) + _counts(ws, "Movement", lambda w: [w.get("mov")])
              + _counts(ws, "Country of Origin", lambda w: [w.get("country")]) + _counts(ws, "Brands With the Most Watches", lambda w: [w.get("brand")])
              + _counts(ws, "Complications", lambda w: w.get("comps") or []) + _counts(ws, "Case Size", lambda w: [_size_band(w)])
              + _counts(ws, "Men's and Women's", lambda w: [w.get("gender")]) + _counts(ws, "Watch Type", lambda w: [w.get("kind")]))
    return ('<main class="list-page stats"><h1>Watch Statistics</h1><p class="lede">Figures for every watch listed on Watch Chooser, recalculated each time the catalogue is updated. '
            'Prices are list prices, converted to US dollars where needed.</p>'
            '<dl class="statfacts">' + "".join(f"<div><dt>{esc(a)}</dt><dd>{b}</dd></div>" for a, b in facts) + "</dl>"
            + f'<div class="statgrid">{"".join(f"<section>{s}</section>" for s in _split(ranks + counts))}</div></main>')

def _split(markup):
    return ["<h2>" + part for part in markup.split("<h2>") if part]

def _size_band(w):
    s = _num(w, "size", 18, 60)
    if s is None: return None
    return "Under 36 mm" if s < 36 else "36–38 mm" if s < 39 else "39–41 mm" if s < 42 else "42–44 mm" if s < 45 else "45 mm and over"
