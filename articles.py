"""Articles built on the catalogue's own figures, listed at /guides/ beside the buying guides.

The explanations are general watch knowledge. Every number, and every sentence that compares numbers, is worked out
from the listings at build time, so the text can't disagree with the tables when the data changes."""
import collections, html, re, statistics

MIN = 20                      # a row needs this many watches before it is shown
MECH = ("Automatic", "Manual")

def _e(s): return html.escape(str(s), quote=True)

def _num(w, k, lo=0.0, hi=1e12):
    v = w.get(k)
    if isinstance(v, bool): return None
    try: v = float(v)
    except (TypeError, ValueError): return None
    return v if lo < v <= hi else None

def _usd(w):
    p = _num(w, "price")
    if p is None or w.get("_price_bad"): return None
    if w.get("fx"): return p * float(w["fx"])
    return p if (w.get("currency") or "USD") == "USD" else None

def _thick(w): return _num(w, "thick", 2, 30)
def _size(w): return _num(w, "size", 18, 62)
def _f(v): return f"{v:.1f}".removesuffix(".0")
def _money(v): return f"${v:,.0f}"
def _mm(v): return f"{_f(v)} mm"
def _pct(a, b): return 100 * a / b if b else 0
def _share(a, b): return f"{_pct(a, b):.0f}%"

def _groups(ws, key, val=lambda w: 1):
    d = collections.defaultdict(list)
    for w in ws:
        k, v = key(w), val(w)
        if k is not None and k != "" and v is not None: d[k].append(v)
    return d

def _table(head, rows):
    if not rows: return "<p>Not enough listings publish this yet to show a fair table.</p>"
    return ('<table><thead><tr>' + "".join(f"<th>{_e(h)}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join(f'<tr><th scope="row">{_e(r[0])}</th>' + "".join(f"<td>{_e(c)}</td>" for c in r[1:]) + "</tr>" for r in rows)
            + "</tbody></table>")

def _medians(ws, key, val, fmt, order=None, label="Group", what="Middle value", top=10):
    d = _groups(ws, key, val)
    keys = [k for k in (order or sorted(d, key=lambda k: -len(d[k]))) if len(d.get(k, ())) >= MIN][:top]
    return _table([label, "Watches", what], [(k, f"{len(d[k]):,}", fmt(statistics.median(d[k]))) for k in keys])

def _med(ws, val, test):
    xs = [val(w) for w in ws if test(w) and val(w) is not None]
    return statistics.median(xs) if len(xs) >= MIN else None

def _cmp(a_name, a, b_name, b, fmt, more="higher", less="lower"):
    """A sentence comparing two middle values, or nothing when either is missing."""
    if a is None or b is None: return ""
    if fmt(a) == fmt(b): return f"<p>In the current listings, {a_name} and {b_name} have the same middle value, {fmt(a)}.</p>"
    return (f"<p>In the current listings the middle value for {a_name} is {fmt(a)}, {more if a > b else less} than the "
            f"{fmt(b)} for {b_name}.</p>")

def _links(items):
    return "<h2>Look for Yourself</h2><ul>" + "".join(f'<li><a href="{_e(u)}">{_e(t)}</a></li>' for t, u in items) + "</ul>"

NOTE = ('<p class="note">How we count: these figures come from the listings in our catalogue that publish the detail in '
        'question, and are recalculated when the site is rebuilt. "Middle value" means the median. The catalogue leans toward '
        'independent and smaller brands, so read it as a picture of what we list, not of every watch sold. Prices are list '
        'prices in US dollars, or converted where we hold a rate.</p>')

PRICE_BANDS = [("Under $250", 0, 250), ("$250 to $499", 250, 500), ("$500 to $999", 500, 1000),
               ("$1,000 to $2,499", 1000, 2500), ("$2,500 and up", 2500, 1e12)]
def _band(w):
    p = _usd(w)
    return None if p is None else next(n for n, lo, hi in PRICE_BANDS if lo <= p < hi)
BANDS = [b[0] for b in PRICE_BANDS]

def _crystal(w):
    c = str(w.get("crystal") or "").lower()
    if "sapphire" in c: return "Sapphire"
    if "mineral" in c or "hardlex" in c: return "Mineral"
    if "acrylic" in c or "hesalite" in c: return "Acrylic"
    return None

def _calibre(w):
    """One name per calibre: makers write the same movement several ways."""
    c = re.sub(r"[\s\-]+", "", str(w.get("mov_model") or "").upper())
    for pat, name in (("NH35", "Seiko NH35"), ("NH36", "Seiko NH36"), ("NH38", "Seiko NH38"), ("NH70", "Seiko NH70"),
                      ("NH34", "Seiko NH34"), ("9015", "Miyota 9015"), ("9039", "Miyota 9039"), ("8215", "Miyota 8215"),
                      ("SW200", "Sellita SW200-1"), ("VK63", "Seiko VK63"), ("VK64", "Seiko VK64"), ("762", "Ronda 762"),
                      ("2824", "ETA 2824-2"), ("ST1901", "Seagull ST1901")):
        if pat in c: return name
    return None

# ------------------------------------------------------------------------------------------------ articles
def thickness_by_movement(ws):
    order = ["Automatic", "Manual", "Quartz", "Meca-quartz", "Solar", "Kinetic"]
    a, q = _med(ws, _thick, lambda w: w.get("mov") == "Automatic"), _med(ws, _thick, lambda w: w.get("mov") == "Quartz")
    m = _med(ws, _thick, lambda w: w.get("mov") == "Manual")
    return f"""
<p class="lede">People often assume a mechanical watch has to be chunky. The movement matters, but it is only one layer in the stack.</p>
<h2>What Adds Height</h2>
<p>Seen from the side, a watch is a sandwich: case back, movement, dial and hands, the air above the hands, and the crystal. A self-winding movement carries a rotor, a weighted segment that swings as your arm moves, which costs height that a hand-wound movement does not spend. A quartz movement swaps the whole mainspring and gear train for a battery, a circuit and a small motor, and can be very flat.</p>
<p>The rest of the sandwich can outweigh those differences. A tall domed crystal, a deep water-resistance rating or an exhibition back will each add something, and chronographs stack extra parts whatever powers them.</p>
<h2>Thickness by Movement Type</h2>
{_medians(ws, lambda w: w.get("mov"), _thick, _mm, order, "Movement", "Middle thickness")}
{_cmp("automatic watches", a, "quartz watches", q, _mm, "thicker", "thinner")}
{_cmp("automatic watches", a, "hand-wound watches", m, _mm, "thicker", "thinner")}
<h2>How to Use This</h2>
<p>Treat the table as a starting expectation and not a rule. If you want something that hides under a cuff, filter on thickness itself and then pick among the movement types that survive. Also check what the maker measured: some quote the metal case alone, leaving out a crystal that may add a couple of millimetres.</p>
{_links([("Automatics up to 11 mm thick", "/?tmax=11&mov=Automatic"), ("Hand-wound watches", "/?mov=Manual"), ("All watches up to 9 mm thick", "/?tmax=9")])}
"""

def thickness_by_water(ws):
    def band(w):
        v = _num(w, "wr", 0, 12000)
        if v is None: return None
        return "Under 100 m" if v < 100 else "100 to 199 m" if v < 200 else "200 to 299 m" if v < 300 else "300 m and up"
    order = ["Under 100 m", "100 to 199 m", "200 to 299 m", "300 m and up"]
    lo, hi = _med(ws, _thick, lambda w: band(w) == order[0]), _med(ws, _thick, lambda w: band(w) == order[3])
    return f"""
<p class="lede">A deeper rating usually comes with a taller case. The question is how much taller.</p>
<h2>Why Depth Costs Millimetres</h2>
<p>Water pressure pushes hardest on the flat, unsupported parts of a case: the crystal and the back. To resist it, a maker can thicken both, give the gaskets deeper seats and fit a crown that screws down onto its own tube. Each change is small. Together they show.</p>
<p>A rating is also partly a choice about identity. Dive watches tend to carry rotating bezels and chunky guards around the crown, which add bulk that has little to do with keeping water out.</p>
<h2>Thickness by Water-Resistance Rating</h2>
{_medians(ws, band, _thick, _mm, order, "Rating", "Middle thickness")}
{_cmp("watches rated 300 m and up", hi, "watches rated under 100 m", lo, _mm, "thicker", "thinner")}
<h2>Buying With This in Mind</h2>
<p>For swimming, 100 m is enough, and you give up less comfort than with a serious dive rating. If you want 200 m in a slim case, it exists, but the choice narrows, so filter by both at once. A thin watch with a high rating is harder to engineer, and it is worth reading the maker's notes on testing before trusting it in deep water.</p>
{_links([("200 m watches up to 12 mm thick", "/?wr=200&tmax=12"), ("100 m watches up to 10 mm thick", "/?wr=100&tmax=10")])}
"""

def price_by_material(ws):
    order = ["Stainless steel", "Titanium", "Bronze", "Ceramic", "Carbon", "Brass"]
    t, s = _med(ws, _usd, lambda w: w.get("mat") == "Titanium"), _med(ws, _usd, lambda w: w.get("mat") == "Stainless steel")
    return f"""
<p class="lede">Titanium, bronze and ceramic are often sold as upgrades. Here is what the price lists show.</p>
<h2>Why Materials Cost Different Amounts</h2>
<p>The raw metal is a small part of a watch's price. What costs money is shaping it. Titanium is gummy under a cutting tool and wears tooling faster than steel. Ceramic is pressed as a powder, fired until it shrinks to size and then ground with diamond. Brass is soft and easy to machine, and is normally plated or coated to protect it.</p>
<h2>List Prices by Case Material</h2>
{_medians(ws, lambda w: w.get("mat"), _usd, _money, order, "Material", "Middle price")}
{_cmp("titanium watches", t, "stainless steel watches", s, _money)}
<h2>Don't Read It as a Surcharge</h2>
<p>A gap between two materials is not the price of swapping one for the other. Brands that choose an unusual case material often also choose a costlier movement and finish, so the table mixes all of those together. The cleanest comparison is a single model offered in two materials: check whether the maker sells the same watch both ways and look at that difference alone.</p>
<p>Think about wear as well as price. Titanium is light but marks easily unless hardened. Bronze changes colour. Ceramic shrugs off scratches but can crack if struck.</p>
{_links([("Titanium watches under $500", "/?mat=Titanium&pmax=500"), ("Bronze watches", "/?mat=Bronze"), ("Ceramic watches", "/?mat=Ceramic")])}
"""

def crystal_by_price(ws):
    d = _groups(ws, _band, _crystal)
    rows = [(b, f"{len(d[b]):,}", _share(d[b].count("Sapphire"), len(d[b])), _share(d[b].count("Mineral"), len(d[b])),
             _share(d[b].count("Acrylic"), len(d[b]))) for b in BANDS if len(d.get(b, ())) >= MIN]
    cheap = d.get(BANDS[0], [])
    lead = (f"<p>Even under $250, {_share(cheap.count('Sapphire'), len(cheap))} of listings that name a crystal name sapphire.</p>" if len(cheap) >= MIN else "")
    return f"""
<p class="lede">Sapphire was once a mark of an expensive watch. How far down the price range does it now reach?</p>
<h2>The Three Common Crystals</h2>
<p><b>Sapphire</b> is synthetic corundum. It is very hard to scratch, but it can shatter and it reflects strongly unless coated. <b>Mineral</b> glass is toughened ordinary glass: cheaper, easier to replace and more easily scratched. <b>Acrylic</b> is a plastic. It scratches readily, yet light marks can be polished out at home, and many vintage-style watches use it for its warm, domed look.</p>
<h2>Crystal by Price Band</h2>
{_table(["Price", "Watches", "Sapphire", "Mineral", "Acrylic"], rows)}
{lead}
<h2>What to Check</h2>
<p>"Sapphire coated" mineral glass is not the same thing as a sapphire crystal: the coating can wear or chip. Look for the plain statement that the crystal itself is sapphire, and whether it has an anti-reflective layer. If the coating is on the outside, it can pick up scratches even though the sapphire beneath does not.</p>
<p>Don't rule out acrylic on principle. It is a deliberate choice on some watches, not only a saving.</p>
{_links([("Watches under $250", "/?pmax=250"), ("All watches under $500", "/?pmax=500")])}
"""

def lug_to_lug(ws):
    def size(w):
        s = _size(w)
        return None if s is None or w.get("case_length") else int(s)
    def gap(w):
        l, s = _num(w, "l2l", 20, 75), _size(w)
        return None if l is None or s is None or not 2 <= l - s <= 20 else l - s
    d = _groups(ws, size, gap)
    def usual(xs):                                  # the middle nine in ten: a few odd listings shouldn't set the range
        xs = sorted(xs); n = len(xs) - 1
        return f"{_f(xs[round(n * .05)])} to {_mm(xs[round(n * .95)])}"
    rows = [(f"{k} to {k}.9 mm", f"{len(d[k]):,}", _mm(statistics.median(d[k])), usual(d[k]))
            for k in range(34, 47) if len(d.get(k, ())) >= MIN]
    return f"""
<p class="lede">Two watches with the same diameter can fit completely differently. The number that explains why is lug-to-lug.</p>
<h2>Two Measurements, Two Jobs</h2>
<p>Diameter is taken across the case, normally ignoring the crown. Lug-to-lug is taken from the tip of one lug to the tip of the opposite one. The first describes how large the dial looks; the second decides whether the watch sits within your wrist or overhangs it.</p>
<h2>How Much Longer Than Wide</h2>
<p>For each diameter, the table shows how many millimetres the lug-to-lug typically adds, and the range that covers nine in ten of them.</p>
{_table(["Diameter", "Watches", "Middle extra length", "Usual range"], rows)}
<h2>Using the Gap</h2>
<p>The spread is the point. A short-lugged case can wear like a watch a size or two smaller, while long straight lugs do the reverse. If you already own a watch that fits well, measure its lug-to-lug with a ruler and use that as your ceiling when shopping, not its diameter.</p>
<p>Square, rectangular and integrated-bracelet designs need extra care. With a bracelet that leaves the case without bending, the first link can act like part of the case, so the watch feels longer than its quoted figure.</p>
{_links([("Watches up to 46 mm lug-to-lug", "/?l2l=46"), ("40 mm watches", "/?smin=40&smax=40.9")])}
"""

def power_reserve(ws):
    mech = [w for w in ws if w.get("mov") in MECH]
    pr = lambda w: _num(w, "pr", 20, 500)
    def band(w):
        v = pr(w)
        if v is None: return None
        return "Under 40 hours" if v < 40 else "40 to 47 hours" if v < 48 else "48 to 71 hours" if v < 72 else "72 hours and up"
    order = ["Under 40 hours", "40 to 47 hours", "48 to 71 hours", "72 hours and up"]
    d = _groups(mech, band)
    total = sum(len(v) for v in d.values())
    long = len(d.get(order[3], ()))
    return f"""
<p class="lede">Power reserve is how long a mechanical watch keeps running once you take it off. It decides whether Monday starts with resetting the time.</p>
<h2>The Weekend Test</h2>
<p>Take a watch off on Friday evening and put it back on Monday morning: that is roughly 60 hours. A watch with about 40 hours of reserve will have stopped. One rated at 72 hours or more should still be going, provided it was fully wound when you set it down, which is not guaranteed after a quiet day at a desk.</p>
<h2>What Mechanical Watches Offer</h2>
{_table(["Reserve", "Watches", "Share"], [(k, f"{len(d[k]):,}", _share(len(d[k]), total)) for k in order if d.get(k)])}
<p>Among the {total:,} mechanical listings that state a figure, {_share(long, total)} reach 72 hours.</p>
<h2>By Movement</h2>
{_medians(mech, _calibre, pr, lambda v: _f(v) + " hours", None, "Movement", "Middle quoted reserve", 8)}
<h2>Getting More From What You Have</h2>
<p>A long reserve is convenient, not a sign of accuracy. If your watch stops between wears, winding it by hand before setting it is usually all it needs, if the movement allows hand-winding. A watch winder is an option for complicated calendars that are tedious to reset, and unnecessary for a simple time-only watch.</p>
{_links([("Automatic watches", "/?mov=Automatic"), ("Hand-wound watches", "/?mov=Manual")])}
"""

def movement_height(ws):
    h = lambda w: _num(w, "mov_h", 1, 12)
    a, b = _med(ws, _thick, lambda w: _calibre(w) == "Miyota 9015"), _med(ws, _thick, lambda w: _calibre(w) == "Seiko NH35")
    return f"""
<p class="lede">Does a thinner movement actually give you a thinner watch? Comparing popular calibres gives a clue.</p>
<h2>The Movement Is One Layer</h2>
<p>Designers build a case around the movement, so a flat calibre gives them room to work with. They don't have to use it. A thicker crystal, a deeper water rating or a domed case back can spend the saving again.</p>
<h2>Movement Height</h2>
{_medians(ws, _calibre, h, _mm, None, "Movement", "Quoted height")}
<h2>Height of the Finished Watch</h2>
<p>The same movements, this time showing how thick the whole watch is in the middle of the range.</p>
{_medians(ws, _calibre, _thick, _mm, None, "Movement", "Middle watch thickness")}
{_cmp("watches using the Miyota 9015", a, "watches using the Seiko NH35", b, _mm, "thicker", "thinner")}
<h2>What This Means for a Buyer</h2>
<p>If slimness matters, choose by the finished thickness and treat the calibre as a hint. Watches sharing a movement can differ by several millimetres. Chronograph movements belong in their own category, since their extra mechanism makes a like-for-like comparison with time-and-date calibres unfair.</p>
{_links([("Watches with the Miyota 9015", "/?q=9015"), ("Watches with the Seiko NH35", "/?q=NH35")])}
"""

def calibres_by_price(ws):
    d = _groups(ws, _band, _calibre)
    sections = ""
    for b in BANDS:
        xs = d.get(b, [])
        if len(xs) < MIN: continue
        top = collections.Counter(xs).most_common(4)
        sections += f"<h3>{_e(b)}</h3>" + _table(["Movement", "Watches"], [(k, f"{n:,}") for k, n in top])
    return f"""
<p class="lede">A handful of movements power a large share of watches from smaller brands. Which ones you meet depends on what you spend.</p>
<h2>Why Brands Share Movements</h2>
<p>Designing a movement and tooling up to make it is far beyond most small companies. Instead they buy a proven calibre from a specialist and put their effort into the case, dial and finishing. That is good for owners: a common movement is one that many watchmakers know and for which parts are comparatively easy to find.</p>
<h2>Most Common Movements by Price</h2>
<p>Only the widely shared calibres are counted here; in-house and rare movements are left out.</p>
{sections}
<h2>Judging a Watch by Its Calibre</h2>
<p>Seeing a modest movement in an expensive watch is not automatically a bad sign, but it is a fair prompt to ask what else you are paying for: finishing, a low production run, unusual case work or regulation. Some makers adjust a standard movement and say so, ideally with a figure for how accurate it should be. A vague phrase such as "premium Japanese movement" with no calibre named is worth a question before you buy.</p>
{_links([("Watches with the Sellita SW200", "/?q=SW200"), ("Watches with the Miyota 8215", "/?q=8215"), ("Watches with the VK64 meca-quartz", "/?q=VK64")])}
"""

def accuracy(ws):
    d = collections.Counter((str(w.get("accuracy")).strip(), _calibre(w)) for w in ws if w.get("accuracy") and _calibre(w))
    best = {}
    for (acc, cal), n in d.most_common():
        best.setdefault(cal, (acc, n))
    rows = [(c, a, f"{n:,}") for c, (a, n) in sorted(best.items(), key=lambda x: -x[1][1]) if n >= MIN][:10]
    return f"""
<p class="lede">Accuracy figures look simple and are easy to misread, starting with the difference between per day and per month.</p>
<h2>Seconds per Day or per Month</h2>
<p>Mechanical movements are rated in seconds <em>per day</em>. Ordinary quartz movements are rated in seconds <em>per month</em>. So a quartz figure of 20 seconds is roughly thirty times tighter than a mechanical figure of 20 seconds. That gap is basic physics: a quartz crystal vibrates tens of thousands of times a second and is disturbed far less by position and knocks than a balance wheel.</p>
<h2>What Makers Quote</h2>
{_table(["Movement", "Most often quoted", "Listings"], rows)}
<h2>Why Your Watch May Do Better, or Worse</h2>
<p>A quoted range is a tolerance the movement maker is prepared to stand behind, not a prediction for your example. A watch can run well inside it. Position during the night, temperature, how fully it is wound and exposure to magnets all shift the rate.</p>
<p>To measure yours, set it against a phone or an online atomic clock, wear it normally for several days, then divide the drift by the number of days. A sudden large gain often points to magnetism, which a watchmaker can remove quickly.</p>
{_links([("Quartz watches", "/?mov=Quartz"), ("Solar watches", "/?mov=Solar")])}
"""

def jewels(ws):
    mech = [w for w in ws if w.get("mov") in MECH]
    j = lambda w: int(_num(w, "jewels", 4, 80)) if _num(w, "jewels", 4, 80) else None
    c = collections.Counter(j(w) for w in mech if j(w))
    rows = [(f"{k} jewels", f"{n:,}") for k, n in c.most_common(6) if n >= MIN]
    return f"""
<p class="lede">"25 jewels" sounds like decoration. It is a bearing count.</p>
<h2>What the Jewels Do</h2>
<p>The jewels in a modern movement are small synthetic rubies. Set where a pivot turns or where two parts slide against each other, they give a hard, smooth surface that wears slowly and holds oil well. They have little value as gems.</p>
<p>A simple hand-wound movement needs around 17 to cover the important points. Automatic winding adds wheels and pivots, so self-winding calibres usually list more. Complications add more again.</p>
<h2>Common Counts in Mechanical Watches</h2>
{_table(["Jewel count", "Watches"], rows)}
<h2>More Is Not Always Better</h2>
<p>Comparing 21 with 25 jewels between two different designs tells you almost nothing about quality. The count follows from how the movement was laid out. A well finished, well regulated 21-jewel movement can easily outlast a poorly serviced one with more.</p>
<p>Quartz movements may list a few jewels or none, which is normal. Use the calibre name, not the jewel count, when you want to research reliability and servicing.</p>
{_links([("Hand-wound watches", "/?mov=Manual"), ("Automatic watches", "/?mov=Automatic")])}
"""

def beat_rate(ws):
    mech = [w for w in ws if w.get("mov") in MECH]
    def rate(w):
        v = _num(w, "freq", 10000, 80000)
        return None if v is None else f"{int(v):,} vph"
    c = collections.Counter(rate(w) for w in mech if rate(w))
    total = sum(c.values())
    rows = [(k, f"{int(k.split()[0].replace(',', '')) / 7200:g} Hz", f"{n:,}", _share(n, total)) for k, n in c.most_common(6) if n >= MIN and _pct(n, total) >= 1]
    return f"""
<p class="lede">The smoothness of a seconds hand comes down to how fast the balance wheel swings.</p>
<h2>Reading the Number</h2>
<p>Beat rate is given in vibrations per hour (vph) or hertz. One hertz is one full swing there and back, which counts as two vibrations. So 28,800 vph is 4 Hz, and the seconds hand moves in eight small steps each second. At 21,600 vph, or 3 Hz, it moves in six.</p>
<h2>What Watches in Our Catalogue Use</h2>
{_table(["Beat rate", "Frequency", "Watches", "Share"], rows)}
<h2>Faster or Slower?</h2>
<p>A faster rate gives a smoother sweep and can make a movement less sensitive to small disturbances. It also uses more energy and asks more of lubrication. Slower rates suit long power reserves and give many vintage-style watches a more visible tick.</p>
<p>Neither is a measure of accuracy by itself. Regulation matters more than the headline figure, and two watches with the same beat rate can keep noticeably different time. If the look of the sweep matters to you, watch a video of the model before buying: the difference between 6 and 8 steps a second is visible, though subtle.</p>
{_links([("Watches with the 4 Hz Miyota 9015", "/?q=9015"), ("Watches with the 3 Hz Seiko NH35", "/?q=NH35")])}
"""

def casebacks(ws):
    cb = lambda w: str(w.get("caseback") or "") if w.get("caseback") in ("Exhibition", "Solid") else None
    d = _groups(ws, lambda w: w.get("mov"), cb)
    rows = [(k, f"{len(d[k]):,}", _share(d[k].count("Exhibition"), len(d[k]))) for k in ("Automatic", "Manual", "Quartz", "Meca-quartz") if len(d.get(k, ())) >= MIN]
    return f"""
<p class="lede">A window in the back lets you watch the movement work. Not every movement is worth watching, and not every watch can afford the window.</p>
<h2>Solid or See-Through</h2>
<p>A solid back is one piece of metal: simple, strong and slim. An exhibition back sets a crystal into a ring so the movement shows. It needs an extra seal and can add a little height. Solid backs are also where you find engravings, and some divers and field watches keep them for toughness.</p>
<h2>How Often Each Movement Type Gets a Window</h2>
<p>Among listings that say which back they have:</p>
{_table(["Movement", "Watches", "Exhibition back"], rows)}
<h2>Is It Worth Having?</h2>
<p>That depends on what is behind it. A decorated rotor and finished bridges reward a look. A plain mass-produced calibre is still pleasant to watch if you enjoy the mechanism, but it is not a sign of higher quality. A window also rests glass against your skin, and on some bronze watches a solid steel or titanium back is preferred so the bronze never touches you.</p>
<p>If the data surprises you for quartz, remember that listings which mention a back at all are more likely to be ones where the maker thought it worth showing.</p>
{_links([("Automatic watches", "/?mov=Automatic"), ("Meca-quartz watches", "/?mov=Meca-quartz")])}
"""

def meca_quartz(ws):
    mv = lambda name: (lambda w: w.get("mov") == name)
    mq, au, q = (_med(ws, _usd, mv(n)) for n in ("Meca-quartz", "Automatic", "Quartz"))
    order = ["Meca-quartz", "Quartz", "Automatic"]
    return f"""
<p class="lede">Meca-quartz aims to give you a crisp mechanical-feeling chronograph without the price of a mechanical one.</p>
<h2>A Hybrid Movement</h2>
<p>A meca-quartz chronograph keeps time with quartz, so it is accurate and needs no winding. The stopwatch part uses a mechanical module for some of its action. Press the reset pusher and the hand snaps back to zero at once, instead of crawling round as on many plain quartz chronographs. While timing, the seconds hand typically moves in small quick steps that look close to a sweep.</p>
<p>The Seiko VK63 and VK64 are the names you will meet most often.</p>
<h2>Price Compared</h2>
{_medians(ws, lambda w: w.get("mov"), _usd, _money, order, "Movement", "Middle price")}
{_cmp("meca-quartz watches", mq, "automatic watches", au, _money)}
{_cmp("meca-quartz watches", mq, "quartz watches", q, _money)}
<h2>Who Should Consider One</h2>
<p>If you like the look of a chronograph and use it now and then, this is a sensible route. You get easy ownership and satisfying pushers. If what you love is a fully mechanical movement, with a rotor and nothing powered by a battery, it won't scratch that itch.</p>
<p>Plan for a battery change every few years, and have the seals checked when the back is opened.</p>
{_links([("Meca-quartz watches", "/?mov=Meca-quartz"), ("Watches with the VK63", "/?q=VK63")])}
"""

def dial_colours(ws):
    def colours(w):
        v = w.get("dial_color")
        return [str(x) for x in (v if isinstance(v, list) else [v] if v else [])]
    have = [w for w in ws if colours(w)]
    c = collections.Counter(x for w in have for x in set(colours(w)))
    rows = [(k, f"{n:,}", _share(n, len(have))) for k, n in c.most_common(10) if n >= MIN]
    first = f"<p>{_e(rows[0][0])} leads, appearing on {rows[0][2]} of listings that state a dial colour.</p>" if rows else ""
    return f"""
<p class="lede">Which dial colours do brands offer most? We counted them.</p>
<h2>What We Counted</h2>
<p>Each listing that names a dial colour counts once for each colour it offers, so a model sold in several colours adds to more than one row and the shares can total more than 100%.</p>
<h2>Most Common Dial Colours</h2>
{_table(["Colour", "Watches", "Share of listings"], rows)}
{first}
<h2>Choosing a Colour You Will Keep Liking</h2>
<p><b>Black</b> gives the strongest contrast and goes with nearly anything. <b>White and silver</b> look larger on the wrist and suit dressier use. <b>Blue</b> is the easy way to add colour without losing versatility. Brighter or unusual shades are fun as a second watch, and harder to live with as the only one.</p>
<p>Product photos are lit to flatter. Sunburst finishes in particular swing from nearly black to bright depending on the angle, so look for a video or a photo taken in daylight.</p>
{_links([("Green dials", "/?q=green"), ("Blue dials", "/?q=blue"), ("White dials", "/?q=white")])}
"""

def countries(ws):
    d = _groups(ws, lambda w: w.get("country"), lambda w: w)
    top = sorted(d, key=lambda k: -len(d[k]))[:12]
    rows = []
    for k in top:
        if len(d[k]) < MIN: continue
        prices = [_usd(w) for w in d[k] if _usd(w)]
        rows.append((k, f"{len({w['brand'] for w in d[k]}):,}", f"{len(d[k]):,}", _money(statistics.median(prices)) if len(prices) >= MIN else "–"))
    return f"""
<p class="lede">Independent watch brands are spread far beyond Switzerland.</p>
<h2>Brand Country Is Not Factory Country</h2>
<p>The country shown here is where a brand is based. A company may design at home, buy a movement from Japan or Switzerland and assemble with parts made in several places. "Swiss Made" on a dial is a legal claim with its own conditions; a Swiss postal address is not the same thing.</p>
<h2>Brands, Watches and Prices by Country</h2>
{_table(["Country", "Brands", "Watches", "Middle price"], rows)}
<h2>Reading the Price Column</h2>
<p>A higher middle price for a country usually reflects which of its brands we list, their movements and their production volumes. It does not mean each watch from there is better made. A small studio building a few dozen pieces by hand and a large direct-to-consumer label can share a flag and little else.</p>
<p>If origin matters to you, read what the maker says about where assembly and finishing happen. Brands proud of the answer tend to state it plainly, and it is reasonable to ask the ones that don't.</p>
{_links([("Watch brands A to Z", "/brands/"), ("Watch statistics", "/stats/")])}
"""

ARTICLES = [
    ("/guides/thickness-by-movement/", "Are Automatic Watches Thicker?", "Watch thickness compared across automatic, hand-wound, quartz and other movements.", thickness_by_movement),
    ("/guides/water-resistance-and-thickness/", "Does Water Resistance Add Thickness?", "How case thickness changes from everyday ratings up to 300 m dive watches.", thickness_by_water),
    ("/guides/price-by-case-material/", "What Titanium, Bronze and Ceramic Cost", "List prices by watch case material, and why they differ.", price_by_material),
    ("/guides/sapphire-crystal-by-price/", "How Cheap Can Sapphire Crystal Get?", "Sapphire, mineral and acrylic crystals compared across price bands.", crystal_by_price),
    ("/guides/lug-to-lug-by-diameter/", "Lug-to-Lug by Case Diameter", "How much longer than wide watches are at each case size.", lug_to_lug),
    ("/guides/power-reserve/", "How Long Do Mechanical Watches Run?", "Power reserve in mechanical watches, and which last through a weekend.", power_reserve),
    ("/guides/movement-height-and-watch-thickness/", "Do Thin Movements Make Thin Watches?", "Movement height against finished watch thickness for popular calibres.", movement_height),
    ("/guides/movements-by-price/", "Common Watch Movements by Price", "Which shared calibres turn up most often in each price band.", calibres_by_price),
    ("/guides/quoted-accuracy/", "How Accurate Is a Watch Meant to Be?", "Quoted accuracy of popular movements, per day and per month.", accuracy),
    ("/guides/watch-jewels/", "What Do Watch Jewels Do?", "Why movements list 17, 21 or 25 jewels and what the count tells you.", jewels),
    ("/guides/beat-rate/", "Watch Beat Rate: 3 Hz or 4 Hz?", "What vibrations per hour mean and which rates are common.", beat_rate),
    ("/guides/exhibition-casebacks/", "Exhibition or Solid Case Back?", "How often each movement type gets a see-through back, and whether you want one.", casebacks),
    ("/guides/meca-quartz/", "Meca-Quartz Explained", "How hybrid chronograph movements work and what they cost.", meca_quartz),
    ("/guides/dial-colours/", "The Most Common Watch Dial Colours", "Which dial colours appear most, and how to choose one.", dial_colours),
    ("/guides/watch-brands-by-country/", "Where Watch Brands Come From", "Brands, watches and typical prices by the country each brand is based in.", countries),
]
