"""Original buying guides at /guides/. The text states general watch knowledge; every figure about the
catalogue is worked out from the data at build time, so it can't go stale."""
import html, statistics
from articles import ARTICLES, NOTE

def _e(s): return html.escape(str(s), quote=True)
def _n(v): return str(int(v)) if float(v).is_integer() else f"{v:.1f}"

def _vals(ws, k):
    return [float(w[k]) for w in ws if isinstance(w.get(k), (int, float)) and not isinstance(w.get(k), bool) and w[k] > 0]

def _bands(ws, k, bands):
    """Table of how many watches fall in each [lo, hi) band of attribute k."""
    xs = _vals(ws, k)
    if not xs: return ""
    rows = "".join(f'<tr><th scope="row">{_e(label)}</th><td>{sum(1 for x in xs if lo <= x < hi):,}</td>'
                   f'<td>{100 * sum(1 for x in xs if lo <= x < hi) / len(xs):.0f}%</td></tr>' for label, lo, hi in bands)
    return (f'<p>From the {len(xs):,} watches in our catalogue that publish this figure (middle value {_n(statistics.median(xs))}):</p>'
            f'<table><thead><tr><th>Range</th><th>Watches</th><th>Share</th></tr></thead><tbody>{rows}</tbody></table>')

def _count(ws, k, names):
    known = [w for w in ws if w.get(k)]
    if not known: return ""
    rows = "".join(f'<tr><th scope="row">{_e(label)}</th><td>{sum(1 for w in known if test(str(w[k]))):,}</td></tr>' for label, test in names)
    return f'<p>Among the {len(known):,} watches in our catalogue with this detail published:</p><table><tbody>{rows}</tbody></table>'

def _links(items):
    return "<ul>" + "".join(f'<li><a href="{_e(u)}">{_e(t)}</a></li>' for t, u in items) + "</ul>"

def size_guide(ws):
    return f"""
<p class="lede">The diameter printed in the listing is only half the story. Whether a watch sits well depends just as much on its length from lug to lug.</p>
<h2>Measure Your Wrist First</h2>
<p>Wrap a soft tape, or a strip of paper, around the spot where you wear a watch and note the circumference. Then look down at the back of your wrist and estimate the width of the flat part on top. The second figure is the useful one: a watch that stays within that flat area looks deliberate, while one that hangs past it tends to tip and shift.</p>
<h2>Diameter and Lug-to-Lug Are Different Things</h2>
<p>Diameter is measured across the case, usually without the crown. Lug-to-lug runs from the tip of the top lugs to the tip of the bottom ones, so it is the real footprint on your arm. Two 40 mm watches can differ by 6 mm or more in that length. A square or cushion case, long curved lugs or a wide bezel all change how big a number feels.</p>
<p>As a starting point, keep the lug-to-lug shorter than the flat width of your wrist. If your wrist is small, look first at lengths under 46 mm. If you like a bold watch, 50 mm can work on a broad wrist, but try it on if you can.</p>
<h2>What Else Changes How Big It Looks</h2>
<ul><li><b>Dial opening.</b> A thin bezel makes a watch look larger than a dive-style bezel of the same diameter.</li>
<li><b>Colour.</b> Pale dials read bigger than black ones.</li>
<li><b>Thickness.</b> A tall case looks and feels heavier. See the <a href="/guides/watch-thickness/">thickness guide</a>.</li>
<li><b>Strap.</b> A bracelet with fixed end links can make the effective length longer than the lug-to-lug figure.</li></ul>
<h2>Case Diameters Out There</h2>{_bands(ws, "size", [("Under 36 mm", 0, 36), ("36 to 38.9 mm", 36, 39), ("39 to 40.9 mm", 39, 41), ("41 to 42.9 mm", 41, 43), ("43 mm and up", 43, 999)])}
<h2>Lug-to-Lug Lengths Out There</h2>{_bands(ws, "l2l", [("Under 44 mm", 0, 44), ("44 to 45.9 mm", 44, 46), ("46 to 47.9 mm", 46, 48), ("48 to 49.9 mm", 48, 50), ("50 mm and up", 50, 999)])}
<h2>Start Looking</h2>{_links([("Watches under 46 mm lug-to-lug", "/?l2l=46"), ("36 mm watches", "/?smin=36&smax=36.9"), ("38 mm watches", "/?smin=38&smax=38.9"), ("40 mm watches", "/?smin=40&smax=40.9"), ("Filter every watch by size and length", "/")])}
"""

def thickness_guide(ws):
    return f"""
<p class="lede">Thickness decides whether a watch slides under a shirt cuff or catches on every door frame.</p>
<h2>What the Numbers Feel Like</h2>
<p><b>Under 10 mm</b> is slim. It suits dress wear and sits flat. <b>10 to 12.9 mm</b> is the everyday middle ground, where many sports and field watches live. <b>13 mm and above</b> is substantial, common on chronographs and high water-resistance dive watches.</p>
<h2>Why Some Watches Are Thicker</h2>
<ul><li><b>The movement.</b> Quartz movements can be very thin. A self-winding movement needs room for its rotor, and a chronograph stacks extra parts on top.</li>
<li><b>Water resistance.</b> Deeper ratings usually call for a sturdier case back and crystal.</li>
<li><b>The crystal.</b> A domed or box-shaped crystal can add a couple of millimetres to the published figure while the metal case stays slim.</li></ul>
<h2>Read the Figure Carefully</h2>
<p>Brands don't all measure the same way. Some quote total height including the crystal, others the case alone. If two figures look surprisingly different, check the maker's page for a side view. A curved case back that hugs the wrist also hides some of its height.</p>
<h2>How Thick Watches Are</h2>{_bands(ws, "thick", [("Under 8 mm", 0, 8), ("8 to 9.9 mm", 8, 10), ("10 to 11.9 mm", 10, 12), ("12 to 13.9 mm", 12, 14), ("14 mm and up", 14, 999)])}
<h2>Start Looking</h2>{_links([("Watches under 10 mm thick", "/?tmax=10"), ("Automatics under 10 mm", "/?tmax=10&mov=Automatic"), ("Automatics under 12 mm", "/?tmax=12&mov=Automatic")])}
"""

def strap_guide(ws):
    return f"""
<p class="lede">Changing the strap is the cheapest way to make a watch feel new, as long as you buy the right width.</p>
<h2>What Lug Width Means</h2>
<p>Lug width is the gap between the lugs, in millimetres. A 20 mm lug width takes a 20 mm strap. It is not the width of the case, and it is not the width of the strap at the buckle, which is usually a few millimetres narrower.</p>
<h2>How to Measure It</h2>
<p>Take the strap off, or measure just behind the case, with a caliper or a ruler with millimetre marks. Round to the nearest whole millimetre. If you are between sizes, check the maker's specification rather than forcing a wider strap in: it will bunch at the edges and strain the spring bars.</p>
<h2>Fitting Tips</h2>
<ul><li>Quick-release spring bars let you swap straps without a tool.</li>
<li>Curved end links on a bracelet are made for one particular case and rarely fit another.</li>
<li>A pass-through (NATO-style) strap goes under the case back, so it raises the watch by a millimetre or so.</li>
<li>Protect the lugs with a bit of tape while working with a spring bar tool.</li></ul>
<h2>The Most Common Widths</h2>{_bands(ws, "lug", [("Under 18 mm", 0, 18), ("18 mm", 18, 19), ("19 mm", 19, 20), ("20 mm", 20, 21), ("21 mm", 21, 22), ("22 mm", 22, 23), ("Over 22 mm", 23, 999)])}
<p>Even widths, especially 20 and 22 mm, give you the widest choice of straps.</p>
<h2>Start Looking</h2>{_links([("18 mm lug width", "/?lug=18"), ("20 mm lug width", "/?lug=20"), ("22 mm lug width", "/?lug=22")])}
"""

def movement_guide(ws):
    has = lambda key: (lambda m: key in m.upper().replace(" ", ""))
    return f"""
<p class="lede">Four movements turn up again and again in watches from smaller brands. Here is how they differ.</p>
<h2>Seiko NH35 and NH36</h2>
<p>The NH35 is an automatic with hand-winding, a seconds hand that stops when you set the time, and a date. It beats at 21,600 vibrations an hour and runs for about 41 hours. The NH36 is the closely related version that adds a day display. Both are known for being tough and cheap to replace. Their stated accuracy is wide, about -20 to +40 seconds a day, though many run much better than that.</p>
<h2>Miyota 9015</h2>
<p>Miyota is Citizen's movement maker. The 9015 beats faster, at 28,800 an hour, so the seconds hand sweeps more smoothly. It is under 4 mm tall, which helps brands build slimmer cases, and runs for about 42 hours. Its rotor winds in one direction, and some owners can hear or feel it spin freely.</p>
<h2>Sellita SW200-1</h2>
<p>A Swiss automatic built to the same basic layout as the long-serving ETA 2824. It beats at 28,800 an hour with roughly 38 hours of reserve, somewhat more in newer versions. It usually appears in pricier watches, and most watchmakers know the design well.</p>
<h2>Which Should You Pick?</h2>
<ul><li>For the lowest cost and easy repair, the NH35 family.</li>
<li>For a slim case and smoother sweep at moderate cost, the 9015.</li>
<li>For Swiss origin, the SW200-1.</li></ul>
<p>Regulation and quality control at the watch brand matter too, so two watches with the same movement can keep different time. Prefer quartz if you want to set it and forget it.</p>
<h2>How Often Each Appears</h2>{_count(ws, "mov_model", [("Seiko NH35", has("NH35")), ("Seiko NH36", has("NH36")), ("Miyota 9015", has("9015")), ("Sellita SW200", has("SW200"))])}
<h2>Start Looking</h2>{_links([("Watches with the Seiko NH35", "/?q=NH35"), ("Watches with the Miyota 9015", "/?q=9015"), ("Watches with the Sellita SW200", "/?q=SW200")])}
"""

def water_guide(ws):
    return f"""
<p class="lede">A rating in metres comes from a pressure test. It is not a promise that you can dive that deep.</p>
<h2>What Each Rating Is Good For</h2>
<ul><li><b>30 m:</b> rain and hand washing. Don't swim with it.</li>
<li><b>50 m:</b> light contact with water; swimming is possible on many, but check the maker's advice.</li>
<li><b>100 m:</b> swimming and snorkelling.</li>
<li><b>200 m and more:</b> water sports and recreational diving, especially if sold as a diver's watch.</li></ul>
<p>The diver's watch standard, ISO 6425, asks for at least 100 m plus further tests such as legibility and a way to track elapsed time. Plenty of watches carry a high rating without being certified to it.</p>
<h2>Keeping It Sealed</h2>
<ul><li>Screw the crown down fully before water, and never pull it or press pushers while submerged unless the maker says you can.</li>
<li>Gaskets age. Have them checked every couple of years if the watch gets wet often.</li>
<li>Rinse with fresh water after the sea or a pool.</li>
<li>Hot showers and saunas are hard on seals, and leather straps dislike any water.</li></ul>
<h2>How Watches Are Rated</h2>{_bands(ws, "wr", [("Under 50 m", 0, 50), ("50 to 99 m", 50, 100), ("100 to 199 m", 100, 200), ("200 to 299 m", 200, 300), ("300 m and up", 300, 1e9)])}
<h2>Start Looking</h2>{_links([("100 m watches", "/?wr=100"), ("200 m watches", "/?wr=200"), ("200 m watches under $500", "/?wr=200&pmax=500")])}
"""

def material_guide(ws):
    is_ = lambda word: (lambda m: word in m.lower())
    return f"""
<p class="lede">The case material changes weight, how scratches show and how the watch ages.</p>
<h2>Stainless Steel</h2>
<p>The default, usually 316L grade. It is strong, resists corrosion and can be polished when scratched. It is also fairly heavy.</p>
<h2>Titanium</h2>
<p>A bit over 40% less dense than steel, with a darker grey tone and good corrosion resistance. Untreated titanium marks easily, so look for a hardened coating if scratches bother you.</p>
<h2>Bronze</h2>
<p>A copper alloy that darkens and develops a patina with wear, so no two age alike. Many bronze watches use a steel or titanium case back to keep the alloy off the skin, where it can leave a green mark.</p>
<h2>Ceramic</h2>
<p>Usually zirconium oxide: very hard to scratch and it keeps its colour, but a sharp knock can crack it.</p>
<h2>Carbon</h2>
<p>Very light, often with a marbled or woven pattern. Popular on sports watches.</p>
<h2>What Brands Use</h2>{_count(ws, "mat", [("Stainless steel", is_("steel")), ("Titanium", is_("titanium")), ("Bronze", is_("bronze")), ("Ceramic", is_("ceramic")), ("Carbon", is_("carbon")), ("Brass", is_("brass"))])}
<h2>Start Looking</h2>{_links([("Titanium watches", "/?mat=Titanium"), ("Bronze watches", "/?mat=Bronze"), ("Ceramic watches", "/?mat=Ceramic"), ("Stainless steel watches", "/?mat=Stainless+steel")])}
"""

GUIDES = [
    ("/guides/watch-size/", "How to Choose a Watch Size", "Pick a watch that fits: wrist width, case diameter and lug-to-lug explained.", size_guide),
    ("/guides/watch-thickness/", "Watch Thickness Explained", "What slim, medium and thick watches feel like, and why some cases are taller.", thickness_guide),
    ("/guides/lug-width-and-straps/", "Lug Width and Straps", "Measure lug width and buy a strap that fits.", strap_guide),
    ("/guides/nh35-miyota-9015-sw200/", "NH35, Miyota 9015 and SW200 Compared", "How the common automatic movements differ in beat rate, reserve and cost.", movement_guide),
    ("/guides/water-resistance/", "Watch Water Resistance Ratings", "What 30 m, 100 m and 200 m really mean, and how to keep a watch sealed.", water_guide),
    ("/guides/case-materials/", "Watch Case Materials", "Steel, titanium, bronze, ceramic and carbon cases compared.", material_guide),
]
PATHS = ["/guides/"] + [g[0] for g in GUIDES + ARTICLES]

_FROM_DATA = {a[3] for a in ARTICLES}

def build(watches):
    """(path, title, description, body) for the guide list and every guide."""
    entry = lambda items: "".join(f'<h3><a href="{p}">{_e(t)}</a></h3><p>{_e(d)}</p>' for p, t, d, _ in items)
    index = f"<h2>Buying Guides</h2>{entry(GUIDES)}<h2>From Our Data</h2>{entry(ARTICLES)}"
    out = [("/guides/", "Watch Buying Guides", "Plain guides to watch size, thickness, straps, movements, water resistance and case materials.",
            f'<main class="list-page prose"><h1>Watch Buying Guides</h1><p class="lede">Short, practical guides to the specs that decide whether a watch will suit you.</p>{index}</main>')]
    for path, title, desc, make in GUIDES + ARTICLES:
        out.append((path, title, desc, f'<main class="list-page prose"><h1>{_e(title)}</h1>{make(watches)}{NOTE if make in _FROM_DATA else ""}<p><a href="/guides/">All guides →</a></p></main>'))
    return out
