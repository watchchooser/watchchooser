"""Curated, indexable landing pages ("programmatic SEO") for watchchooser.com.

Each landing is a deliberate choice (a real search topic), not an automatic filter combination.
seo_build.py only publishes a landing when the data can support it (see MIN_WATCHES / MIN_BRANDS there);
otherwise it is skipped, so thin pages never go live.

Copy rules: the hand-written text below states general watch knowledge only. Every figure about specific
watches (counts, ranges, medians) is computed from the data at build time. Never put a watch's spec in here.

Fields
  path    URL path (trailing slash). Order of segments is fixed: material > complication > movement >
          size/thickness/water/lugs > price, so the same set of filters can never have two URLs.
  group   section heading used on the homepage and /watches/ hub
  title   <title> (keep under ~60 characters; " | Watch Chooser" is added when it fits)
  h1      on-page heading
  desc    meta description; {n} is replaced with the number of watches
  intro   paragraphs shown above the list
  tips    optional "what to look for" paragraphs
  f       filter: watch dict -> bool
  parent  path of the broader landing (used for breadcrumbs and related links)
"""
import re

def _v(w, k):
    v = w.get(k)
    return None if v in (None, "", []) else v

def mat(m):      return lambda w: _v(w, "mat") == m
def mov(*ms):    return lambda w: _v(w, "mov") in ms
def comp(c):     return lambda w: c in (w.get("comps") or [])
def size_in(a, b): return lambda w: _v(w, "size") is not None and a <= w["size"] < b
def thick_lt(x): return lambda w: _v(w, "thick") is not None and 0 < w["thick"] < x
def wr_ge(x):    return lambda w: _v(w, "wr") is not None and w["wr"] >= x
def usd_lt(x):   return lambda w: _v(w, "price") is not None and (w.get("currency") or "USD") == "USD" and 0 < w["price"] < x and not w.get("_price_bad")
def lug_eq(x):   return lambda w: _v(w, "lug") is not None and abs(w["lug"] - x) < 0.25
def l2l_lt(x):   return lambda w: _v(w, "l2l") is not None and 0 < w["l2l"] < x
def country(c):  return lambda w: _v(w, "country") == c
def all_of(*fs): return lambda w: all(f(w) for f in fs)
def tier(t):     return lambda w: w.get("_tier") == t            # set by seo_build from brands.json (microbrand / mainstream)
def calibre(rx): return lambda w: bool(re.search(rx, w.get("mov_model") or "", re.I))

MECHANICAL = ("Automatic", "Manual")

# ---------------------------------------------------------------------------------------------- copy blocks
TITANIUM = ["Titanium is roughly 40% less dense than stainless steel, so a titanium watch of the same size feels noticeably lighter on the wrist. Most watch cases use either commercially pure Grade 2 titanium or the harder Grade 5 alloy, and many makers add a surface-hardening treatment because untreated titanium scuffs more easily than steel.",
            "The metal has a slightly darker, greyer tone than steel and is widely used for sports and travel watches where low weight matters."]
BRONZE = ["Bronze is a copper alloy that darkens and develops a patina as it oxidizes, so every bronze watch slowly takes on a look of its own. Many bronze watches pair the case with a steel or titanium caseback, because bronze in constant contact with skin can leave a green mark.",
          "If you prefer the original shine, bronze can be cleaned back to bright metal; many owners deliberately let the patina build instead."]
CERAMIC = ["Ceramic watch cases are usually made from zirconium oxide. The material is extremely scratch-resistant and holds its color indefinitely, but it can crack or chip under a hard knock in a way metal would only dent.",
           "Ceramic is lighter than steel and feels warm on the skin, which is why it shows up in both dress and sports designs."]
STEEL = ["Stainless steel is the default material for watch cases: durable, easy to polish and refinish, and affordable to machine. Most cases use 316L steel; a few brands use 904L, a more corrosion-resistant grade.",
         "Because almost every style is offered in steel, the filters for size, thickness and movement matter more here than the material itself."]
CARBON = ["Carbon cases, whether forged carbon or layered carbon fiber composite, are among the lightest options available. Forged carbon has a random marbled pattern, so no two cases look exactly alike.",
          "Carbon is popular for sport and tool watches where weight and a technical look matter."]
BRASS = ["Brass is a copper-and-zinc alloy used mostly by smaller brands as an affordable alternative to bronze. Bare brass develops a patina over time; many brass cases are plated or coated, so check whether the finish will change."]

AUTOMATIC = ["An automatic (self-winding) watch is a mechanical watch whose movement is wound by a rotor that swings as you move your wrist. Wear it daily and it keeps running; leave it in a drawer and it stops once the power reserve runs out.",
             "Popular automatic calibres range from affordable workhorses such as the Seiko NH35 and Miyota 8- and 9-series to Swiss movements from Sellita and ETA, plus in-house calibres from larger brands."]
MANUAL = ["A manual-wind (hand-wound) watch is a mechanical watch you wind by turning the crown, usually once a day. Without a winding rotor the movement can be thinner, and you can see more of the movement through a display caseback.",
          "Many enthusiasts enjoy the daily winding ritual; check the power reserve if you plan to rotate between several watches."]
QUARTZ = ["Quartz watches are powered by a battery and regulated by a vibrating quartz crystal, which makes them far more accurate than a typical mechanical watch, cheaper to own, and ready to wear at any time.",
          "Standard quartz movements are usually accurate to within a few seconds a week; high-accuracy quartz is better still. Batteries typically last several years."]
SOLAR = ["Solar watches are quartz watches that recharge from light through a solar cell, usually hidden under the dial. A full charge can typically keep the watch running for months in darkness, so there is no routine battery change."]
MECAQUARTZ = ["Meca-quartz movements combine quartz timekeeping with a mechanical chronograph module. You get quartz accuracy and price with the crisp pusher feel and snapping hand reset of a mechanical chronograph, which is why they are common in vintage-inspired designs."]

GMT = ["A GMT watch shows a second time zone with an extra hand that rotates once every 24 hours, usually read against a 24-hour bezel or chapter ring. Travelers use it to track home time; others keep an eye on colleagues in another time zone.",
       "\"Flyer\" GMTs let you jump the local hour hand on its own, which is the most convenient when you travel; \"caller\" or \"office\" GMTs adjust the 24-hour hand instead, which suits tracking a second zone from home."]
CHRONO = ["A chronograph is a watch with a built-in stopwatch, started, stopped and reset with pushers on the side of the case. Chronographs are available with mechanical, meca-quartz and quartz movements, so prices range widely.",
          "Check the subdial layout and the maximum timing (often 30 minutes or 12 hours), and whether you want a tachymeter scale on the bezel."]
MOON = ["A moonphase complication shows the current phase of the moon through a small aperture on the dial. Common mechanisms drift by about one day every two and a half years; high-precision versions stay accurate for over a century.",
        "Moonphases are mostly decorative, which is why they appear often on dress watches."]
DATE = ["A date window is the most common complication. Watch the position (3, 4:30 or 6 o'clock), whether the date disc color matches the dial, and whether the movement has a quick-set date."]
ALARM = ["An alarm complication makes the watch buzz or beep at a set time. Mechanical alarm watches are rare and specialised; most alarm watches use quartz or digital movements."]
POWER = ["A power reserve indicator shows how much energy is left in the mainspring, so you know when a mechanical watch needs winding. It is especially useful on manual-wind watches and on movements with long reserves."]

THIN = ["Thinner watches slide under a shirt cuff and sit closer to the wrist, so they usually feel more comfortable and look more elegant. Case thickness depends heavily on the movement: quartz movements and thin mechanical calibres make slim cases possible, while automatic chronographs and dive watches tend to be thicker."]
WR = ["Water resistance ratings are laboratory pressure tests, not safe diving depths. As a rough guide, 30 m means splash-proof, 50 m is fine for brief swimming, 100 m for swimming and snorkeling, and 200 m or more for diving. ISO 6425, the standard for dive watches, requires at least 100 m plus extra tests.",
      "Keep the crown screwed down or pushed in before getting the watch wet, and have the seals checked every few years."]
L2L = ["Lug-to-lug is the distance from the tip of the top lugs to the tip of the bottom lugs. It often matters more than case diameter for how a watch wears: if the lugs overhang the top of your wrist, the watch will look and feel too big.",
       "A shorter lug-to-lug is the key measurement for smaller wrists, and our filters let you find it even when you don't care about the diameter."]
LUG = ["Lug width is the space between the lugs, which sets the strap width the watch takes. 20 mm and 22 mm are the most common and have the widest choice of straps; odd sizes like 19 mm or 21 mm have fewer options."]
PRICE = ["Prices are the makers' published list prices in US dollars at the time we collected them; non-USD prices are left out of these pages. Always confirm the current price on the maker's site."]

def size_copy(mm):
    if mm <= 36:
        feel = "a classic, vintage-proportioned size that suits smaller wrists and dress styles"
    elif mm <= 39:
        feel = "a versatile mid-size that many enthusiasts consider the sweet spot for everyday wear"
    elif mm <= 41:
        feel = "the most common modern size for sports and everyday watches"
    else:
        feel = "a larger, sportier size with strong wrist presence"
    return [f"A {mm} mm case diameter is {feel}. Diameter is only part of the story, so we also show lug-to-lug length and thickness, which decide how a watch actually wears.",
            f"Listed here are watches whose published case diameter is at least {mm} mm and under {mm + 1} mm."]

def country_copy(name, adj):
    return [f"These are watches from brands based in {name}. The country shown is where the brand is based, which isn't always where the watch is assembled or where its movement comes from, so check each watch's movement maker and the brand's own information.",
            f"Use the filters to compare {adj} brands by size, movement and price, or to discover smaller independent makers alongside the established names."]

# ---------------------------------------------------------------------------------------------- landings
L = []
def add(path, group, title, h1, desc, intro, f, parent=None, tips=None):
    L.append(dict(path=path, group=group, title=title, h1=h1, desc=desc, intro=intro, f=f, parent=parent, tips=tips or []))

G = "By case material"
add("/materials/titanium/", G, "Titanium Watches: Specs, Sizes & Prices", "Titanium watches",
    "Compare {n} titanium watches by case size, thickness, lug-to-lug, movement and price. Lightweight sports, dive and field watches from established brands and microbrands.", TITANIUM, mat("Titanium"))
add("/materials/bronze/", G, "Bronze Watches: Specs, Sizes & Prices", "Bronze watches",
    "Browse {n} bronze watches that develop a unique patina. Compare case size, thickness, movement and price side by side.", BRONZE, mat("Bronze"))
add("/materials/ceramic/", G, "Ceramic Watches: Specs, Sizes & Prices", "Ceramic watches",
    "Compare {n} scratch-resistant ceramic watches by size, thickness, movement and price.", CERAMIC, mat("Ceramic"))
add("/materials/stainless-steel/", G, "Stainless Steel Watches by Size & Spec", "Stainless steel watches",
    "Filter {n} stainless steel watches by case size, thickness, lug-to-lug, movement, complications and price.", STEEL, mat("Stainless steel"))
add("/materials/carbon/", G, "Carbon Watches: Forged Carbon & Carbon Fiber", "Carbon watches",
    "Compare {n} ultralight forged carbon and carbon fiber watches by size, movement and price.", CARBON, mat("Carbon"))
add("/materials/brass/", G, "Brass Watches: Specs, Sizes & Prices", "Brass watches",
    "Browse {n} brass watches and compare case size, thickness, movement and price.", BRASS, mat("Brass"))
add("/materials/titanium/automatic/", G, "Titanium Automatic Watches Compared", "Titanium automatic watches",
    "Compare {n} titanium watches with automatic movements: case size, thickness, lug-to-lug, calibre, power reserve and price.",
    TITANIUM[:1] + AUTOMATIC[:1], all_of(mat("Titanium"), mov("Automatic")), parent="/materials/titanium/")
add("/materials/titanium/under-1000/", G, "Titanium Watches Under $1,000", "Titanium watches under $1,000",
    "{n} titanium watches with a list price under $1,000, compared by size, thickness, movement and water resistance.",
    TITANIUM[:1] + PRICE, all_of(mat("Titanium"), usd_lt(1000)), parent="/materials/titanium/")
add("/materials/titanium/200m-water-resistance/", G, "Titanium Watches With 200m+ Water Resistance", "Titanium watches with 200 m+ water resistance",
    "Compare {n} titanium watches rated to 200 m or more: size, thickness, movement and price.", TITANIUM[:1] + WR[:1],
    all_of(mat("Titanium"), wr_ge(200)), parent="/materials/titanium/")
add("/materials/bronze/automatic/", G, "Bronze Automatic Watches Compared", "Bronze automatic watches",
    "Compare {n} bronze watches with automatic movements by size, thickness, calibre and price.", BRONZE[:1] + AUTOMATIC[:1],
    all_of(mat("Bronze"), mov("Automatic")), parent="/materials/bronze/")
add("/materials/ceramic/automatic/", G, "Ceramic Automatic Watches Compared", "Ceramic automatic watches",
    "Compare {n} ceramic watches with automatic movements by size, thickness and price.", CERAMIC[:1] + AUTOMATIC[:1],
    all_of(mat("Ceramic"), mov("Automatic")), parent="/materials/ceramic/")

G = "By movement"
add("/movements/automatic/", G, "Automatic Watches: Compare Specs & Prices", "Automatic watches",
    "Compare {n} automatic watches by case size, thickness, lug-to-lug, calibre, power reserve and price, from affordable microbrands to Swiss makers.", AUTOMATIC, mov("Automatic"))
add("/movements/manual-wind/", G, "Manual-Wind (Hand-Wound) Watches Compared", "Manual-wind watches",
    "Compare {n} hand-wound mechanical watches by size, thickness, calibre, power reserve and price.", MANUAL, mov("Manual"))
add("/movements/quartz/", G, "Quartz Watches: Compare Specs & Prices", "Quartz watches",
    "Compare {n} quartz watches by case size, thickness, material, water resistance and price.", QUARTZ, mov("Quartz"))
add("/movements/solar/", G, "Solar Watches: Compare Specs & Prices", "Solar-powered watches",
    "Compare {n} light-powered solar watches by size, material, water resistance and price.", SOLAR, mov("Solar"))
add("/movements/meca-quartz/", G, "Meca-Quartz Chronograph Watches", "Meca-quartz watches",
    "Compare {n} meca-quartz watches: quartz accuracy with a mechanical chronograph feel.", MECAQUARTZ, mov("Meca-quartz"))
add("/movements/automatic/under-200/", G, "Automatic Watches Under $200", "Automatic watches under $200",
    "{n} automatic watches with a list price under $200, compared by size, thickness, calibre and water resistance.", AUTOMATIC[:1] + PRICE,
    all_of(mov("Automatic"), usd_lt(200)), parent="/movements/automatic/")
add("/movements/automatic/under-300/", G, "Automatic Watches Under $300", "Automatic watches under $300",
    "{n} automatic watches with a list price under $300, compared by size, thickness, calibre and water resistance.", AUTOMATIC[:1] + PRICE,
    all_of(mov("Automatic"), usd_lt(300)), parent="/movements/automatic/")
add("/movements/automatic/under-500/", G, "Automatic Watches Under $500", "Automatic watches under $500",
    "{n} automatic watches under $500 compared by case size, thickness, lug-to-lug, calibre and power reserve.", AUTOMATIC + PRICE,
    all_of(mov("Automatic"), usd_lt(500)), parent="/movements/automatic/")
add("/movements/automatic/under-1000/", G, "Automatic Watches Under $1,000", "Automatic watches under $1,000",
    "{n} automatic watches under $1,000 compared by case size, thickness, lug-to-lug, calibre, power reserve and material.", AUTOMATIC + PRICE,
    all_of(mov("Automatic"), usd_lt(1000)), parent="/movements/automatic/")
add("/movements/manual-wind/under-1000/", G, "Hand-Wound Watches Under $1,000", "Manual-wind watches under $1,000",
    "{n} hand-wound mechanical watches under $1,000, compared by size, thickness, calibre and power reserve.", MANUAL[:1] + PRICE,
    all_of(mov("Manual"), usd_lt(1000)), parent="/movements/manual-wind/")

G = "By complication"
add("/complications/gmt/", G, "GMT Watches: Compare Specs & Prices", "GMT watches",
    "Compare {n} GMT watches for tracking a second time zone, by size, thickness, movement and price.", GMT, comp("GMT"))
add("/complications/chronograph/", G, "Chronograph Watches: Compare Specs & Prices", "Chronograph watches",
    "Compare {n} chronograph watches by movement type, case size, thickness and price.", CHRONO, comp("Chronograph"))
add("/complications/moonphase/", G, "Moonphase Watches: Compare Specs & Prices", "Moonphase watches",
    "Compare {n} moonphase watches by size, thickness, movement and price.", MOON, comp("Moonphase"))
add("/complications/power-reserve-indicator/", G, "Watches With a Power Reserve Indicator", "Watches with a power reserve indicator",
    "Compare {n} watches that show the remaining power reserve on the dial.", POWER, comp("Power reserve"))
add("/complications/alarm/", G, "Alarm Watches: Compare Specs & Prices", "Alarm watches",
    "Compare {n} watches with an alarm function by size, movement and price.", ALARM, comp("Alarm"))
add("/complications/date/", G, "Watches With a Date: Compare Specs", "Watches with a date",
    "Compare {n} watches with a date complication by size, thickness, movement and price.", DATE, comp("Date"))
add("/complications/gmt/automatic/", G, "Automatic GMT Watches Compared", "Automatic GMT watches",
    "Compare {n} mechanical GMT watches with automatic movements by size, thickness, calibre and price.", GMT[:1] + AUTOMATIC[:1],
    all_of(comp("GMT"), mov("Automatic")), parent="/complications/gmt/")
add("/complications/gmt/under-1000/", G, "GMT Watches Under $1,000", "GMT watches under $1,000",
    "{n} GMT watches under $1,000 compared by movement, size, thickness and water resistance.", GMT + PRICE,
    all_of(comp("GMT"), usd_lt(1000)), parent="/complications/gmt/")
add("/complications/gmt/under-500/", G, "GMT Watches Under $500", "GMT watches under $500",
    "{n} GMT watches under $500 compared by movement, size, thickness and water resistance.", GMT[:1] + PRICE,
    all_of(comp("GMT"), usd_lt(500)), parent="/complications/gmt/")
add("/complications/gmt/under-40mm/", G, "GMT Watches Under 40mm", "GMT watches under 40 mm",
    "Compare {n} GMT watches with a case under 40 mm by lug-to-lug, thickness, movement and price.", GMT[:1] + L2L[:1],
    all_of(comp("GMT"), size_in(0.1, 40)), parent="/complications/gmt/")
add("/complications/chronograph/mechanical/", G, "Mechanical Chronograph Watches", "Mechanical chronographs",
    "Compare {n} automatic and hand-wound chronographs by size, thickness, calibre and price.", CHRONO[:1],
    all_of(comp("Chronograph"), mov(*MECHANICAL)), parent="/complications/chronograph/")
add("/complications/chronograph/under-500/", G, "Chronograph Watches Under $500", "Chronograph watches under $500",
    "{n} chronographs under $500 compared by movement type, size, thickness and water resistance.", CHRONO + PRICE,
    all_of(comp("Chronograph"), usd_lt(500)), parent="/complications/chronograph/")
add("/complications/moonphase/automatic/", G, "Automatic Moonphase Watches", "Automatic moonphase watches",
    "Compare {n} automatic watches with a moonphase display by size, thickness and price.", MOON[:1] + AUTOMATIC[:1],
    all_of(comp("Moonphase"), mov("Automatic")), parent="/complications/moonphase/")

G = "By case size"
for mm in range(34, 45):
    add(f"/case-size/{mm}mm/", G, f"{mm}mm Watches: Compare Specs & Prices", f"{mm} mm watches",
        "Compare {n} watches with a %d mm case by lug-to-lug, thickness, material, movement and price." % mm, size_copy(mm), size_in(mm, mm + 1))
for mm in (36, 38, 39, 40):
    add(f"/case-size/{mm}mm/automatic/", G, f"{mm}mm Automatic Watches Compared", f"{mm} mm automatic watches",
        "Compare {n} automatic watches with a %d mm case by thickness, lug-to-lug, calibre and price." % mm, size_copy(mm)[:1] + AUTOMATIC[:1],
        all_of(size_in(mm, mm + 1), mov("Automatic")), parent=f"/case-size/{mm}mm/")
add("/case-size/small/", G, "Small Watches (Under 38mm) for Small Wrists", "Small watches under 38 mm",
    "Compare {n} watches under 38 mm by lug-to-lug, thickness, movement and price.",
    ["Smaller watches suit smaller wrists, dressier outfits and anyone who prefers vintage proportions. Listed here are watches with a published case diameter under 38 mm.", L2L[0]], size_in(0.1, 38))
add("/case-size/large/", G, "Large Watches (44mm and Up)", "Large watches, 44 mm and up",
    "Compare {n} watches 44 mm and larger by lug-to-lug, thickness, movement and price.",
    ["Large watches have strong wrist presence and are common among dive, pilot and sports styles. Listed here are watches with a published diameter of 44 mm or more.", L2L[0]], size_in(44, 80))

G = "By thickness & fit"
add("/thickness/under-10mm/", G, "Thin Watches Under 10mm Thick", "Thin watches under 10 mm",
    "Compare {n} watches under 10 mm thick by diameter, lug-to-lug, movement and price.", THIN, thick_lt(10))
add("/thickness/under-8mm/", G, "Ultra-Thin Watches Under 8mm", "Ultra-thin watches under 8 mm",
    "Compare {n} watches under 8 mm thick by size, movement and price.", THIN, thick_lt(8), parent="/thickness/under-10mm/")
add("/thickness/under-12mm/automatic/", G, "Thin Automatic Watches Under 12mm", "Automatic watches under 12 mm thick",
    "Compare {n} automatic watches under 12 mm thick by diameter, lug-to-lug, calibre and price.", THIN + AUTOMATIC[:1],
    all_of(thick_lt(12), mov("Automatic")), parent="/thickness/under-10mm/")
add("/thickness/under-10mm/automatic/", G, "Thin Automatic Watches Under 10mm", "Automatic watches under 10 mm thick",
    "Compare {n} automatic watches under 10 mm thick by diameter, lug-to-lug, calibre and price.", THIN + AUTOMATIC[:1],
    all_of(thick_lt(10), mov("Automatic")), parent="/thickness/under-10mm/")
add("/thickness/under-12mm/automatic/under-1000/", G, "Thin Automatic Watches Under $1,000", "Automatic watches under 12 mm thick, under $1,000",
    "{n} automatic watches under 12 mm thick with a list price under $1,000, compared by diameter, lug-to-lug and calibre.", THIN + PRICE,
    all_of(thick_lt(12), mov("Automatic"), usd_lt(1000)), parent="/thickness/under-12mm/automatic/")
add("/thickness/under-12mm/automatic/under-500/", G, "Thin Automatic Watches Under $500", "Automatic watches under 12 mm thick, under $500",
    "{n} automatic watches under 12 mm thick with a list price under $500, compared by diameter, lug-to-lug and calibre.", THIN + PRICE,
    all_of(thick_lt(12), mov("Automatic"), usd_lt(500)), parent="/thickness/under-12mm/automatic/")
add("/lug-to-lug/under-46mm/", G, "Watches With Short Lug-to-Lug (Under 46mm)", "Watches with a lug-to-lug under 46 mm",
    "Compare {n} watches with a lug-to-lug under 46 mm, ideal for smaller wrists, by diameter, thickness and movement.", L2L, l2l_lt(46))
add("/lug-to-lug/under-48mm/", G, "Watches With Lug-to-Lug Under 48mm", "Watches with a lug-to-lug under 48 mm",
    "Compare {n} watches with a lug-to-lug under 48 mm by diameter, thickness, movement and price.", L2L, l2l_lt(48), parent="/lug-to-lug/under-46mm/")
for mm in (18, 19, 20, 21, 22):
    add(f"/lug-width/{mm}mm/", G, f"Watches With {mm}mm Lug Width", f"Watches with {mm} mm lug width",
        "Compare {n} watches with %d mm lugs by case size, thickness, movement and price." % mm, LUG, lug_eq(mm))

G = "By water resistance"
add("/water-resistance/100m/", G, "Watches With 100m Water Resistance or More", "Watches with 100 m+ water resistance",
    "Compare {n} watches rated to at least 100 m by size, thickness, movement and price.", WR, wr_ge(100))
add("/water-resistance/200m/", G, "Watches With 200m Water Resistance or More", "Watches with 200 m+ water resistance",
    "Compare {n} watches rated to at least 200 m, including dive watches, by size, thickness, movement and price.", WR, wr_ge(200), parent="/water-resistance/100m/")
add("/water-resistance/300m/", G, "Watches With 300m Water Resistance or More", "Watches with 300 m+ water resistance",
    "Compare {n} watches rated to at least 300 m by size, thickness, movement and price.", WR, wr_ge(300), parent="/water-resistance/200m/")
add("/water-resistance/200m/automatic/", G, "Automatic Watches With 200m+ Water Resistance", "Automatic watches with 200 m+ water resistance",
    "Compare {n} automatic watches rated to 200 m or more by size, thickness, calibre and price.", WR[:1] + AUTOMATIC[:1],
    all_of(wr_ge(200), mov("Automatic")), parent="/water-resistance/200m/")
add("/water-resistance/200m/under-40mm/", G, "Small Dive-Ready Watches: 200m+ Under 40mm", "Watches with 200 m+ water resistance under 40 mm",
    "Compare {n} watches rated to 200 m or more with a case under 40 mm, by lug-to-lug, thickness, movement and price.", WR[:1] + L2L[:1],
    all_of(wr_ge(200), size_in(0.1, 40)), parent="/water-resistance/200m/")
add("/water-resistance/200m/under-500/", G, "200m Water-Resistant Watches Under $500", "Watches with 200 m+ water resistance under $500",
    "{n} watches rated to 200 m or more with a list price under $500, compared by size, thickness and movement.", WR[:1] + PRICE,
    all_of(wr_ge(200), usd_lt(500)), parent="/water-resistance/200m/")
add("/water-resistance/200m/automatic/under-1000/", G, "200m Automatic Watches Under $1,000", "Automatic watches with 200 m+ water resistance under $1,000",
    "{n} automatic watches rated to 200 m or more with a list price under $1,000, compared by size, thickness and calibre.", WR[:1] + PRICE,
    all_of(wr_ge(200), mov("Automatic"), usd_lt(1000)), parent="/water-resistance/200m/automatic/")

G = "By price"
for p in (200, 500, 1000, 2000, 5000):
    add(f"/price/under-{p}/", G, f"Watches Under ${p:,}: Compare Specs", f"Watches under ${p:,}",
        "Compare {n} watches with a list price under $%s by size, thickness, material, movement and complications." % f"{p:,}", PRICE, usd_lt(p))

G = "By brand origin"
for name, adj, slug, c in [("Switzerland", "Swiss", "switzerland", "Switzerland"), ("Japan", "Japanese", "japan", "Japan"),
                            ("Germany", "German", "germany", "Germany"), ("the United States", "American", "united-states", "United States"),
                            ("the United Kingdom", "British", "united-kingdom", "United Kingdom"), ("Denmark", "Danish", "denmark", "Denmark"),
                            ("France", "French", "france", "France"), ("Italy", "Italian", "italy", "Italy"), ("Canada", "Canadian", "canada", "Canada"),
                            ("Australia", "Australian", "australia", "Australia"), ("the Netherlands", "Dutch", "netherlands", "Netherlands"),
                            ("Singapore", "Singaporean", "singapore", "Singapore"), ("Hong Kong", "Hong Kong", "hong-kong", "Hong Kong"),
                            ("China", "Chinese", "china", "China"), ("India", "Indian", "india", "India"), ("Sweden", "Swedish", "sweden", "Sweden"),
                            ("Poland", "Polish", "poland", "Poland"), ("Spain", "Spanish", "spain", "Spain"), ("Malaysia", "Malaysian", "malaysia", "Malaysia")]:
    add(f"/origin/{slug}/", G, f"{adj} Watch Brands & Watches", f"Watches from {adj} brands",
        "Compare {n} watches from brands based in %s by size, material, movement and price." % name, country_copy(name, adj), country(c))
add("/origin/switzerland/automatic/", G, "Swiss Automatic Watches Compared", "Automatic watches from Swiss brands",
    "Compare {n} automatic watches from Swiss brands by size, thickness, calibre and price.", country_copy("Switzerland", "Swiss")[:1] + AUTOMATIC[:1],
    all_of(country("Switzerland"), mov("Automatic")), parent="/origin/switzerland/")
add("/origin/japan/automatic/", G, "Japanese Automatic Watches Compared", "Automatic watches from Japanese brands",
    "Compare {n} automatic watches from Japanese brands by size, thickness, calibre and price.", country_copy("Japan", "Japanese")[:1] + AUTOMATIC[:1],
    all_of(country("Japan"), mov("Automatic")), parent="/origin/japan/")

MICRO = ["Microbrands are small, independent watch companies, often founded by enthusiasts, that sell mostly online and in limited runs. Many build on proven movements from Seiko, Miyota or Sellita and compete on design, materials and value for money.",
         "We count a brand as a microbrand when it is listed by Microbrand Atlas and is not one of the major watch groups or long-established mainstream makers."]

G = "Microbrands"
add("/microbrands/", G, "Microbrand Watches: Compare Specs & Prices", "Microbrand watches",
    "Compare {n} watches from independent microbrands by case size, thickness, lug-to-lug, movement and price.", MICRO, tier("microbrand"))
add("/microbrands/under-500/", G, "Microbrand Watches Under $500", "Microbrand watches under $500",
    "{n} microbrand watches with a list price under $500, compared by size, thickness, movement and water resistance.", MICRO[:1] + PRICE,
    all_of(tier("microbrand"), usd_lt(500)), parent="/microbrands/")
add("/microbrands/under-1000/", G, "Microbrand Watches Under $1,000", "Microbrand watches under $1,000",
    "{n} microbrand watches with a list price under $1,000, compared by size, thickness, movement and water resistance.", MICRO[:1] + PRICE,
    all_of(tier("microbrand"), usd_lt(1000)), parent="/microbrands/")
add("/microbrands/automatic/under-1000/", G, "Microbrand Automatic Watches Under $1,000", "Microbrand automatic watches under $1,000",
    "{n} automatic watches from microbrands under $1,000, compared by size, thickness, calibre and power reserve.", MICRO[:1] + AUTOMATIC[:1],
    all_of(tier("microbrand"), mov("Automatic"), usd_lt(1000)), parent="/microbrands/under-1000/")

G = "By calibre"
CAL_NOTE = "Movement details on each watch page come from the maker's listing or the calibre's published specification, and the source is marked."
for slug, name, rx, parent, copy in [
    ("seiko-nh35", "Seiko NH35", r"\bNH35A?\b", "/movements/automatic/", "The Seiko NH35 is an automatic movement with a date, hand-winding and hacking seconds, sold by Seiko to other brands. It is the most common movement in affordable microbrand watches because it is robust, inexpensive and easy to service."),
    ("seiko-nh34", "Seiko NH34", r"\bNH34A?\b", "/complications/gmt/", "The Seiko NH34 adds a 24-hour GMT hand to the NH35 platform. The GMT hand is set on its own, the \"caller\" style of GMT, which makes it an affordable way into a mechanical GMT."),
    ("miyota-9015", "Miyota 9015", r"\b9015\b", "/movements/automatic/", "The Miyota 9015, from Citizen's movement maker Miyota, is a thinner, higher-beat automatic than Miyota's 8-series. It is a popular step up from the NH35 in microbrand watches, below Swiss movements in price."),
    ("miyota-9039", "Miyota 9039", r"\b9039\b", "/movements/automatic/", "The Miyota 9039 is the no-date version of the Miyota 9015, chosen when a brand wants a clean dial without a date window."),
    ("miyota-9075", "Miyota 9075", r"\b9075\b", "/complications/gmt/", "The Miyota 9075 is the GMT version of Miyota's 9-series, with a local hour hand that jumps on its own, the \"flyer\" style of GMT preferred by travelers."),
    ("miyota-8215", "Miyota 8215", r"\b8215\b", "/movements/automatic/", "The Miyota 8215 is Miyota's long-running entry-level automatic, found in many inexpensive mechanical watches."),
    ("sellita-sw200", "Sellita SW200", r"\bSW\s?-?200", "/movements/automatic/", "The Sellita SW200 is a Swiss automatic developed as a drop-in alternative to the ETA 2824-2, with the same dimensions. It is common in Swiss-made watches and in higher-priced microbrands."),
    ("sellita-sw500", "Sellita SW500", r"\bSW\s?-?500\b", "/complications/chronograph/", "The Sellita SW500 is Sellita's Swiss automatic chronograph, built on the architecture of the Valjoux 7750."),
    ("eta-2824", "ETA 2824", r"\b2824", "/movements/automatic/", "The ETA 2824 is the Swiss automatic workhorse produced for decades by ETA; the 2824-2 is the reference that the Sellita SW200 was built to match."),
    ("soprod-p024", "Soprod P024", r"\bP024\b", "/movements/automatic/", "The Soprod P024 is a Swiss automatic from Soprod, an alternative to ETA and Sellita movements in the same size class."),
    ("miyota-2035", "Miyota 2035", r"\b2035\b", "/movements/quartz/", "The Miyota 2035 is a basic three-hand quartz movement from Miyota, used in many inexpensive watches."),
    ("seiko-vh31", "Seiko VH31", r"\bVH31\b", "/movements/quartz/", "The Seiko VH31 is a quartz movement whose seconds hand moves in small steps several times a second, giving a near-sweeping look on a quartz watch."),
    ("ronda-515", "Ronda 515", r"Ronda\s+515", "/movements/quartz/", "The Ronda 515 is a Swiss quartz movement from Ronda, common in Swiss-made quartz watches."),
    ("seiko-vk-mecaquartz", "Seiko VK meca-quartz", r"\bVK6\d", "/movements/meca-quartz/", "Seiko's VK-series movements are meca-quartz chronographs: quartz timekeeping with a mechanical chronograph module, so the pushers feel crisp and the hands snap back to zero."),
]:
    add(f"/movements/calibre/{slug}/", G, f"Watches With the {name} Movement", f"Watches with the {name} movement",
        "Compare {n} watches powered by the %s by case size, thickness, lug-to-lug, brand and price." % name, [copy, CAL_NOTE], calibre(rx), parent=parent)

LANDINGS = L
