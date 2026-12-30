"""Extended watch specs: the fields beyond size / material / movement type.

Every attribute has three possible states, and the data keeps them apart:

  confirmed value   the key is present with a value            "crystal": "Sapphire"
  unknown           the key is absent (or null)                -- not published / not found yet
  not applicable    the key is listed in the record's "na"     "na": ["battery"]  (an automatic has no battery)

Optional "src": {field: where_it_came_from} records provenance for values that did not come
from the maker's own product page (a calibre spec, an editorial review, a community correction).

parse_extra(text, title, base)  -> new fields found in free text (merged into scraper.parse_specs)
enrich_record(rec)              -> fills what can be derived (calibre table, names, variants) and the N/A list;
                                   safe to run repeatedly, never overwrites a confirmed value
"""
import re

COLORS = {
    "black": "Black", "white": "White", "blue": "Blue", "navy": "Blue", "green": "Green", "olive": "Green",
    "silvered": "Silver", "grey": "Grey", "gray": "Grey", "anthracite": "Grey", "slate": "Grey", "gunmetal": "Grey", "silver": "Silver",
    "champagne": "Champagne", "salmon": "Salmon", "brown": "Brown", "chocolate": "Brown", "tobacco": "Brown",
    "red": "Red", "burgundy": "Red", "orange": "Orange", "yellow": "Yellow", "purple": "Purple", "lavender": "Purple",
    "pink": "Pink", "teal": "Teal", "turquoise": "Teal", "tiffany": "Teal", "aqua": "Teal", "mint": "Green",
    "cream": "Cream", "ivory": "Cream", "beige": "Cream", "sand": "Cream", "khaki": "Cream", "gold": "Gold",
    "copper": "Copper", "bronze": "Copper", "skeleton": "Skeleton", "skeletonized": "Skeleton",
}
_COLOR_RE = "|".join(sorted(COLORS, key=len, reverse=True))
_FINISH = r"(?:[- ](?:sunburst|sunray|gradient|fum[eé]|lacquer(?:ed)?|matte|glossy|textured|guilloch[eé]|stone|enamel|metallic|smoked))?"

def _first(patterns, text, flags=re.I):
    for pat, val in patterns:
        if re.search(pat, text, flags): return val
    return None

def _color(word):
    return COLORS.get(word.lower()) if word else None

def dial_colors(text):
    out = []
    for m in re.finditer(r"\b(" + _COLOR_RE + r")" + _FINISH + r"\s+dial\b", text, re.I):
        c = _color(m.group(1))
        if c and c not in out: out.append(c)
    for m in re.finditer(r"dial\s*(?:colou?r)?\s*[:\-–]\s*(?:\w+\s){0,2}?(" + _COLOR_RE + r")\b", text, re.I):
        c = _color(m.group(1))
        if c and c not in out: out.append(c)
    if not out:                                 # a table row: "Dial" in one cell, "Black, arabic numerals" in the next
        m = re.search(r"(?m)^\s*dial\s*\n\s*(?:fine |deep |dark |light |matte? )?(" + _COLOR_RE + r")\b", text, re.I)
        if m: out.append(_color(m.group(1)))
    return out

DIAL_MAT = [
    (r"meteorite", "Meteorite"), (r"mother[- ]of[- ]pearl|\bmop\b dial", "Mother-of-pearl"), (r"aventurine", "Aventurine"),
    (r"(?:grand feu |cloisonn[eé] )?enamel(?:led)? dial", "Enamel"), (r"(?:onyx|malachite|lapis|jade|tiger'?s eye|stone) dial", "Stone"),
    (r"(?:forged )?carbon(?: fib(?:er|re))? dial", "Carbon"), (r"(?:sterling )?silver dial(?! colou?r)", None),
    (r"ceramic dial", "Ceramic"), (r"wood(?:en)? dial", "Wood"), (r"brass dial|dial\s*(?:material)?\s*[:\-]\s*brass", "Brass"),
    (r"titanium dial", "Titanium"), (r"(?:stainless )?steel dial", "Steel"), (r"porcelain dial", "Porcelain"),
]
MARKERS = [
    (r"arabic (?:numerals?|indices|hour markers)|arabic\b", "Arabic numerals"), (r"roman (?:numerals?|indices)|roman\b", "Roman numerals"),
    (r"breguet numerals?", "Breguet numerals"), (r"california dial", "California dial"),
    (r"applied (?:hour )?(?:indices|indexes|markers|batons?)", "Applied indices"),
    (r"printed (?:hour )?(?:indices|indexes|markers)", "Printed indices"),
    (r"baton (?:indices|markers|hands and indices)", "Baton indices"), (r"diamond (?:indices|markers|hour markers)", "Gem-set indices"),
]
CRYSTAL = [
    (r"sapphire[^.\n]{0,25}?(?:crystal|glass)|(?:crystal|glass)\s*[:\-–]?\s*(?:\w+[ -]){0,3}?sapphire", "Sapphire"),
    (r"hardlex", "Hardlex (mineral)"), (r"\bk1\b[^.\n]{0,10}(?:crystal|glass)", "Mineral (K1)"),
    (r"mineral (?:crystal|glass)|(?:crystal|glass)\s*[:\-–]?\s*(?:\w+ ){0,2}?mineral", "Mineral"),
    (r"hesalite|acrylic (?:crystal|glass)|plexi(?:glas+)?|(?:crystal|glass)\s*[:\-–]?\s*acrylic", "Acrylic"),
]
CRYSTAL_SHAPE = [(r"double[- ]domed", "Double-domed"), (r"box(?:ed)?[- ](?:sapphire|crystal|acrylic)", "Box"),
                 (r"domed (?:sapphire|crystal|acrylic|mineral|hesalite)|(?:sapphire|crystal)[^.\n]{0,12}\bdomed\b", "Domed"),
                 (r"flat (?:sapphire|crystal|mineral)", "Flat")]
CASEBACK = [
    (r"exhibition|display (?:case\s?-?)?back\b|see[- ]through|transparent case\s?-?back|sapphire (?:crystal )?case\s?-?back|"
     r"open case\s?-?back|case\s?-?back\s*[:\-–]\s*(?:\w+[ -]){0,3}?(?:sapphire|exhibition|display|transparent)", "Exhibition"),
    (r"solid (?:(?:stainless |316l )?steel |titanium |bronze )?(?:screw[- ]?(?:down|in|ed) )?case\s?-?back|closed case\s?-?back|"
     r"(?:engraved|stamped|embossed) (?:solid )?case\s?-?back|case\s?-?back\s*[:\-–]\s*(?:\w+[ -]){0,3}?(?:solid|engraved|stamped)", "Solid"),
]
SCREW_BACK = [(r"screw[- ]?(?:down|in|ed)?\s*(?:\w+[ -]){0,3}?case\s?-?back|case\s?-?back\s*[:\-–]?\s*(?:\w+[ -]){0,3}?screw(?:ed|[- ]?down|[- ]?in)", True),
              (r"snap[- ]?(?:on|in)? case\s?-?back|press[- ]?fit case\s?-?back|case\s?-?back\s*[:\-–]?\s*(?:\w+[ -]){0,2}?snap", False)]
SCREW_CROWN = [(r"screw[- ]?(?:down|in|ed)\s*(?:\w+[ -]){0,2}?crown|crown\s*[:\-–]?\s*(?:\w+[ -]){0,3}?screw[- ]?(?:down|in)", True),
               (r"push[- ]?(?:pull|in) crown|non[- ]screw(?:[- ]down)? crown", False)]
BEZEL = [
    (r"internal (?:rotating )?bezel|inner rotating|rotating inner|compressor", "Internal rotating"),
    (r"uni[- ]?directional|one[- ]way rotating", "Unidirectional rotating"),
    (r"bi[- ]?directional[^.\n]{0,30}(?:24|gmt)|(?:24[- ]?h(?:ou)?r?|gmt)[^.\n]{0,20}bi[- ]?directional", "Bidirectional 24h"),
    (r"bi[- ]?directional", "Bidirectional rotating"),
    (r"(?:24[- ]?h(?:ou)?r?|gmt) (?:scale )?bezel", "24h (GMT)"), (r"12[- ]?h(?:ou)?r? bezel", "12h"),
    (r"tachym[eè]t(?:er|re)", "Tachymeter"), (r"count[- ]?down bezel", "Countdown"), (r"compass bezel", "Compass"),
    (r"slide[- ]rule", "Slide rule"), (r"fixed (?:\w+ ){0,2}?bezel|bezel\s*[:\-–]\s*fixed", "Fixed"),
    (r"smooth bezel|polished bezel", "Fixed (smooth)"), (r"fluted bezel", "Fixed (fluted)"),
]
SHAPE = [(r"cushion", "Cushion"), (r"tonneau", "Tonneau"), (r"octagon(?:al)?", "Octagonal"), (r"hexagon(?:al)?", "Hexagonal"),
         (r"rectangular|rectangle", "Rectangular"), (r"square (?:case|watch|dial)|case shape\s*[:\-]\s*square", "Square"),
         (r"\boval\b", "Oval"), (r"round case|case shape\s*[:\-]\s*round|circular case", "Round")]
STRAP = [
    (r"(?:stainless |steel |titanium |oyster |jubilee |president |beads[- ]of[- ]rice |h[- ]link |engineer |3[- ]link |5[- ]link |link )bracelet|\bbracelet\b(?!s? (?:sold|available) separately)", "Bracelet"),
    (r"leather|calfskin|alligator|crocodile|suede|cordovan", "Leather"),
    (r"rubber|\bfkm\b|silicone|tropic strap|isofrane", "Rubber"),
    (r"\bnato\b|zulu strap", "NATO"), (r"milanese|\bmesh\b", "Mesh"),
    (r"canvas|sailcloth|nylon|cordura|perlon|fabric strap|textile|velcro", "Fabric"),
]
MICRO = [(r"no micro[- ]?adjust", False),
         (r"micro[- ]?adjust\w*|on[- ]the[- ]fly|quick[- ]?adjust|ratchet(?:ing)? clasp|glidelock|easylink|fine[- ]adjust|"
          r"tool[- ]?(?:less|free) (?:micro[- ]?)?adjust|diver'?s? extension", True)]
COMPS = [
    ("Date", r"date (?:window|display|complication|function|wheel|magnifier|aperture|at \d)|(?:quick[- ]?set|cyclops|with) date|\d o'?clock date"),
    ("Day", r"\bday[/ &-]?(?:and[- ])?date\b|\bday display"), ("GMT", r"\bgmt\b|dual[- ]time|second time ?zone|\butc\b hand"),
    ("Chronograph", r"chronograph"), ("Flyback", r"flyback"), ("Moonphase", r"moon ?phase"),
    ("Power reserve indicator", r"power reserve (?:indicator|display|gauge)"), ("Alarm", r"\balarm\b"),
    ("World time", r"world ?time(?:r)?"), ("Annual calendar", r"annual calendar"), ("Perpetual calendar", r"perpetual calendar"),
    ("Complete calendar", r"(?:complete|triple) calendar"), ("Tourbillon", r"tourbillon"),
    ("Small seconds", r"small seconds|sub[- ]?seconds|petite seconde|running seconds at"), ("Regulator", r"regulator dial|\bregulateur\b"),
    ("Jumping hour", r"jump(?:ing)? hour"), ("Big date", r"(?:big|large|panorama|grand|outsize) date"),
    ("Pointer date", r"pointer date"), ("Minute repeater", r"minute repeater"), ("Retrograde", r"retrograde"),
]
DATE_FN = [(r"\bno[- ]date\b|date[- ]?less|without (?:a )?date|no date window", "No date"),
           (r"\bday[/ &-]?(?:and[- ])?date\b", "Day-date"), (r"(?:big|large|panorama|grand|outsize) date", "Big date"),
           (r"pointer date", "Pointer date"),
           (r"date (?:window|display|complication|function|wheel|magnifier|aperture|at \d)|(?:quick[- ]?set|cyclops|with) date|\d o'?clock date", "Date")]

# --- Movement calibres -------------------------------------------------------------------------------
# Published manufacturer specs for common calibres. date: "date" / "day-date" / "none" describes the calibre;
# only "none" is used to set the watch's date function, since brands sometimes hide a calibre's date wheel.
def _c(maker, type_, freq=None, pr=None, hand=None, date=None, comps=(), battery=None, jewels=None, mov_h=None, lift=None, accuracy=None):
    return {"mov_maker": maker, "mov": type_, "freq": freq, "pr": pr, "hand_wind": hand, "_date": date, "_comps": list(comps),
            "battery": battery, "jewels": jewels, "mov_h": mov_h, "lift": lift, "accuracy": accuracy}
SEIKO, MIYOTA, ETA, SELLITA = "Seiko (TMI)", "Miyota (Citizen)", "ETA", "Sellita"
CALIBRES = [
    (r"\bNH35A?\b", _c(SEIKO, "Automatic", 21600, 41, True, "date", jewels=24, mov_h=5.32, lift=53, accuracy="-20/+40 s/day")),
    (r"\bNH36A?\b", _c(SEIKO, "Automatic", 21600, 41, True, "day-date", jewels=24, mov_h=5.32, lift=53, accuracy="-20/+40 s/day")),
    (r"\bNH38A?\b", _c(SEIKO, "Automatic", 21600, 41, True, "none", mov_h=5.32, lift=53, accuracy="-20/+40 s/day")),
    (r"\bNH34A?\b", _c(SEIKO, "Automatic", 21600, 41, True, "date", ["GMT"], jewels=24, mov_h=5.32, lift=53, accuracy="-20/+40 s/day")),
    (r"\bNH7[02]A?\b", _c(SEIKO, "Automatic", 21600, 41, True, "none", jewels=24, mov_h=5.32, lift=53, accuracy="-20/+40 s/day")),
    (r"\b4R35\b", _c("Seiko", "Automatic", 21600, 41, True, "date")),
    (r"\b4R36\b", _c("Seiko", "Automatic", 21600, 41, True, "day-date", jewels=24, lift=53, accuracy="-35/+45 s/day")),
    (r"\b6R35\b", _c("Seiko", "Automatic", 21600, 70, True, "date")),
    (r"\b6R15\b", _c("Seiko", "Automatic", 21600, 50, True, "date")),
    (r"\b6R54\b", _c("Seiko", "Automatic", 21600, 72, True, "date", ["GMT"])),
    (r"\b8L35\b", _c("Seiko", "Automatic", 28800, 50, True, "none")),
    (r"\b7S2[56]\b|\b7S36\b", _c("Seiko", "Automatic", 21600, 41, False, "day-date")),
    (r"\b9S65\b", _c("Grand Seiko", "Automatic", 28800, 72, True)),
    (r"\b9SA5\b", _c("Grand Seiko", "Automatic", 36000, 80, True)),
    (r"\b9R65\b", _c("Grand Seiko", "Spring Drive", None, 72, True)),
    (r"\bVK6[34]A?\b", _c(SEIKO, "Meca-quartz", comps=["Chronograph"], battery=3, mov_h=5.1)),
    (r"\bVK6[1-8]\b", _c(SEIKO, "Meca-quartz", comps=["Chronograph"])),
    (r"\bVH31A?\b", _c(SEIKO, "Quartz", battery=2, mov_h=3.45)),
    (r"\bVH3[1-3]\b", _c(SEIKO, "Quartz")),
    (r"\b8215\b", _c(MIYOTA, "Automatic", 21600, 42, True, "date", jewels=21, mov_h=5.67, lift=49, accuracy="-20/+40 s/day")),
    (r"\b8205\b", _c(MIYOTA, "Automatic", 21600, 42, True, jewels=21, mov_h=5.67, lift=49, accuracy="-20/+40 s/day")),
    (r"\b8315\b", _c(MIYOTA, "Automatic", 21600, 60, True, "date", jewels=21, mov_h=5.67, lift=49, accuracy="-20/+40 s/day")),
    (r"\b821A\b", _c(MIYOTA, "Automatic", 21600, 40, True, "date")),
    (r"\b9015\b", _c(MIYOTA, "Automatic", 28800, 42, True, "date", jewels=24, mov_h=3.9, accuracy="-10/+30 s/day")),
    (r"\b9039\b", _c(MIYOTA, "Automatic", 28800, 42, True, "none", jewels=24, mov_h=3.9, accuracy="-10/+30 s/day")),
    (r"\b9075\b", _c(MIYOTA, "Automatic", 28800, 42, True, "date", ["GMT"], jewels=24, mov_h=4.92, accuracy="-10/+30 s/day")),
    (r"\b90S5\b", _c(MIYOTA, "Automatic", 28800, 42, True, "date")),
    (r"miyota\D{0,12}2035\b|^2035\b", _c(MIYOTA, "Quartz", battery=3, mov_h=3.15, accuracy="±20 s/month")),
    (r"\b9122\b", _c(MIYOTA, "Automatic", 28800, 40, True, "date", jewels=26, mov_h=5.52, accuracy="-10/+30 s/day")),
    (r"miyota\D{0,12}2315\b|^2315\b", _c(MIYOTA, "Quartz", battery=3, mov_h=4.15, accuracy="±20 s/month")),
    (r"miyota\D{0,12}2305\b|^2305\b", _c(MIYOTA, "Quartz", battery=3, mov_h=4.15, accuracy="±20 s/month")),
    (r"miyota\D{0,12}2115\b|^2115\b", _c(MIYOTA, "Quartz", battery=3, mov_h=4.15, accuracy="±20 s/month")),
    (r"miyota\D{0,12}2025\b|^2025\b", _c(MIYOTA, "Quartz", battery=3, mov_h=3.15, accuracy="±20 s/month")),
    (r"miyota\D{0,12}2036\b|^2036\b", _c(MIYOTA, "Quartz", battery=3, mov_h=3.15, accuracy="±20 s/month")),
    (r"\b[0O]S20\b", _c(MIYOTA, "Quartz", comps=["Chronograph"], battery=5, mov_h=5.1, accuracy="±20 s/month")),
    (r"miyota\s*(?:cal(?:iber|ibre)?\.?\s*)?(?:1L|2[01]\d\d|2[23]\d\d|6P\d\d|0S\d\d|JS\d\d|FS\d\d|GL\d\d)", _c(MIYOTA, "Quartz")),
    (r"(?<!\d)2824(?:-2)?\b", _c(ETA, "Automatic", 28800, 42, True, "date", jewels=25, mov_h=4.6, lift=50)),
    (r"\b2836(?:-2)?\b", _c(ETA, "Automatic", 28800, 38, True, "day-date")),
    (r"(?<!\d)2892(?:[-/ ]?A2)?(?!\d)", _c(ETA, "Automatic", 28800, 50, True, "date", jewels=21, mov_h=3.6, lift=51)),
    (r"(?<!\d)2893-2(?!\d)", _c(ETA, "Automatic", 28800, 42, True, "date", ["GMT"], jewels=21, mov_h=4.1, lift=51)),
    (r"(?<!\d)7001(?!\d)", _c(ETA, "Manual", 21600, 42, True, "none", jewels=17, mov_h=2.5)),
    (r"\b2671\b", _c(ETA, "Automatic", 28800, 38, True, "date")),
    (r"\b2804(?:-2)?\b", _c(ETA, "Manual", 28800, 42, True, "none")),
    (r"\b649[78](?:-[12])?\b", _c(ETA + " (Unitas)", "Manual", 18000, 46, True, "none")),
    (r"(?<!soprod )(?<!\d)7750(?![\da-z])", _c(ETA + " (Valjoux)", "Automatic", 28800, 54, True, comps=["Chronograph"], jewels=25, mov_h=7.9, lift=49)),
    (r"(?<!\d)7753(?!\d)", _c(ETA + " (Valjoux)", "Automatic", 28800, 42, True, comps=["Chronograph"])),
    (r"powermatic ?80|\bC07\.?111\b", _c(ETA, "Automatic", 21600, 80, True)),
    (r"\bH-?10\b", _c(ETA, "Automatic", 21600, 80, True)),
    (r"\bSW ?200(?:-1)?\s*b\b", _c(SELLITA, "Automatic", 28800, 41, True, "date")),
    (r"\bSW ?200-2", _c(SELLITA, "Automatic", 28800, 65, True, "date", jewels=26, mov_h=4.6, lift=50)),
    (r"\bSW ?200-1\b", _c(SELLITA, "Automatic", 28800, 41, True, "date", jewels=26, mov_h=4.6, lift=50)),
    # "SW200" alone could be the -1 (41 h typical) or the -2 (65 h): show only the 38 h both guarantee
    (r"\bSW ?200\b", _c(SELLITA, "Automatic", 28800, 38, True, "date", jewels=26, mov_h=4.6, lift=50)),
    (r"\bSW ?220(?:-1)?\b", _c(SELLITA, "Automatic", 28800, 38, True, "day-date")),
    (r"\bSW ?210(?:-1)?\b", _c(SELLITA, "Manual", 28800, 45, True, "none", mov_h=3.35)),
    (r"\bSW ?300(?:-1)?\b", _c(SELLITA, "Automatic", 28800, 56, True, "date", jewels=25, mov_h=3.6, lift=51)),
    (r"\bSW ?330-2\b", _c(SELLITA, "Automatic", 28800, 56, True, "date", ["GMT"], jewels=25, mov_h=4.1)),
    (r"\bSW ?330(?:-[12])?\b", _c(SELLITA, "Automatic", 28800, None, True, "date", ["GMT"])),
    (r"\bSW ?500\b", _c(SELLITA, "Automatic", 28800, 62, True, comps=["Chronograph"], jewels=25, mov_h=7.9, lift=50)),
    (r"\bSW ?510\b", _c(SELLITA, "Automatic", 28800, 62, True, comps=["Chronograph"], jewels=27, mov_h=7.9, lift=50)),
    (r"soprod\s*P024|\bP024\b", _c("Soprod", "Automatic", 28800, 38, True, "date", jewels=25, mov_h=4.6)),
    (r"soprod\W{0,3}M100\b", _c("Soprod", "Automatic", 28800, 42, True, "date", jewels=25, mov_h=3.6)),
    (r"soprod", _c("Soprod", None)),
    (r"\bG100\b", _c("La Joux-Perret", "Automatic", 28800, 68, True, jewels=24, mov_h=4.45)),
    (r"la joux[- ]perret", _c("La Joux-Perret", None)),
    (r"\bPT5000\b", _c(None, "Automatic", 28800, 38, True, "date")),
    (r"ronda\s*(?:cal(?:iber|ibre)?\.?\s*)?R\s?1[0-9]{2}", _c("Ronda", "Automatic", 28800, 40, True)),   # Ronda R150: mechanical
    (r"ronda\D{0,12}515[.-]24\s?-?H\b", _c("Ronda", "Quartz", comps=["GMT"], battery=3.8, jewels=1, mov_h=3.0, accuracy="-10/+20 s/month")),
    (r"ronda\D{0,12}515\.24(?![\d])", _c("Ronda", "Quartz", battery=3.8, jewels=1, mov_h=3.0, accuracy="-10/+20 s/month")),
    (r"ronda\D{0,12}515(?![\d.a-z])", _c("Ronda", "Quartz", battery=3.8, jewels=1, mov_h=3.0)),
    (r"ronda\D{0,12}762(?![\da-z])", _c("Ronda", "Quartz", battery=10, mov_h=2.5)),
    (r"ronda\D{0,12}763(?![\da-z])", _c("Ronda", "Quartz", battery=3.3, mov_h=2.5)),
    (r"ronda\D{0,12}751(?![\da-z])", _c("Ronda", "Quartz", battery=7, mov_h=2.5)),
    (r"ronda\D{0,12}708(?![\d.a-z])", _c("Ronda", "Quartz", battery=5, mov_h=2.98)),
    (r"ronda\D{0,12}1062(?![\da-z])", _c("Ronda", "Quartz", battery=6, mov_h=1.9, accuracy="-10/+20 s/month")),
    (r"ronda\D{0,12}1069(?![\da-z])", _c("Ronda", "Quartz", battery=2.1, mov_h=2.3, accuracy="-10/+20 s/month")),
    (r"ronda\D{0,12}3540\.?D\b", _c("Ronda", "Quartz", comps=["Chronograph"], battery=4.5, jewels=5, mov_h=4.9)),
    (r"ronda\D{0,12}715(?![a-z0-9])", _c("Ronda", "Quartz", battery=5, mov_h=2.5)),
    (r"ronda", _c("Ronda", "Quartz")),
    (r"seagull|\bST\d{4}\b", _c("Seagull", None)),
    (r"hangzhou", _c("Hangzhou", None)),
    (r"\b3235\b", _c("Rolex", "Automatic", 28800, 70, True, "date")),
    (r"\b3230\b", _c("Rolex", "Automatic", 28800, 70, True, "none")),
    (r"\b3285\b", _c("Rolex", "Automatic", 28800, 70, True, "date", ["GMT"])),
    (r"\b8800\b", _c("Omega", "Automatic", 25200, 55, True, "date")),
    (r"\b8900\b", _c("Omega", "Automatic", 25200, 60, True, "date")),
    (r"\bMT5602\b", _c("Tudor", "Automatic", 28800, 70, True, "none")),
    (r"\bMT5612\b", _c("Tudor", "Automatic", 28800, 70, True, "date")),
    (r"\bF6724\b", _c("Orient", "Automatic", 21600, 40, True, "date", jewels=22)),
    (r"\bF6922\b", _c("Orient", "Automatic", 21600, 40, True, "date")),
    (r"\bF6722\b", _c("Orient", "Automatic", 21600, 40, True, "day-date")),
]

# calibres whose maker publishes a stop-seconds (hacking) function; anything else stays unknown unless the page says
HACKS = re.compile(r"NH3\d|NH7\d|[46]R[357]\d|6R[15]\d|8L35|^9[0-9]{3}$|9015|9039|9075|9019|90S[56]|8315|2824|2836|2892|2893|2671|2804|775[03]|9122|"
                   r"SW ?[2-5]\d0|P024|PT5000|G100|Powermatic|C07|H-?10|3235|3230|3285|8800|8900|MT56", re.I)

# Calibre names distinctive enough to trust when they appear in a product title.
NAME_CALIBRE = (r"\bNH3[4-9]A?\b|\bNH7[02]A?\b|\b[46]R3[56]\b|\b6R15\b|\b6R54\b|\b8L35\b|\bVH31\b|\bVK6[1-8]\b|"
                r"\bSW ?[235][0-3]0(?:-1)?\b|\bPT5000\b|(?:ETA|Miyota|Valjoux)\s?\d{4}(?:-\d)?\b|\bG100\b")

def calibre_for(model):
    if not model: return None, None
    for pat, spec in CALIBRES:
        m = re.search(pat, model, re.I)
        if m: return m.group(0).strip(), spec
    return None, None

def _freq(t):
    m = re.search(r"(\d{2}[,.  ]?\d{3})\s*(?:bph|a/h|vph|v/h|vibrations?(?: per hour)?|beats?(?: per hour)?|alternations)", t, re.I)
    if m:
        v = int(re.sub(r"\D", "", m.group(1)))
        if 14400 <= v <= 43200: return v
    m = re.search(r"(\d(?:[.,]\d{1,2})?)\s*hz\b", t, re.I)
    if m:
        hz = float(m.group(1).replace(",", "."))
        if 2 <= hz <= 6: return int(round(hz * 7200))
    return None

def _pr(t):
    for pat, mult in ((r"power[- ]reserve\W{0,4}(?:of\s*)?(?:approx\.?|approximately|up to|about|min(?:imum|\.)?|>|~|\+/-)?\s*(\d{2,3})\s*(?:h\b|hrs?|hours)", 1),
                      (r"(\d{2,3})\s*[- ]?(?:h\b|hrs?|hours?)\s*(?:of\s*)?power[- ]reserve", 1),
                      (r"(\d{1,2})[- ]?days?\s*(?:of\s*)?power[- ]reserve|power[- ]reserve\W{0,4}(?:of\s*)?(\d{1,2})\s*days", 24),
                      (r"\b(\d{2,3})\s?h\b", 1)):
        m = re.search(pat, t, re.I)
        if m:
            v = int(next(g for g in m.groups() if g)) * mult
            if 20 <= v <= 1000 and (mult == 24 or pat != r"\b(\d{2,3})\s?h\b" or len(t) < 40): return v
    return None

def _weight(t):
    m = re.search(r"weight\W{0,4}(?:\(?[A-Za-z ]{0,20}\)?\W{0,3})?(?:approx\.?|approximately|about|~)?\s*(\d{2,3}(?:[.,]\d)?)\s*(?:g\b|grams?|gr\b)", t, re.I) \
        or re.search(r"(\d{2,3}(?:[.,]\d)?)\s*(?:g|grams)\b[^.\n]{0,20}\bweight", t, re.I)
    if m:
        v = float(m.group(1).replace(",", "."))
        if 15 <= v <= 400: return v
    return None

def _battery(t):
    m = re.search(r"battery(?: life)?\W{0,4}(?:approx\.?|approximately|up to|about|~)?\s*(\d{1,2}(?:[.,]\d)?)\s*(?:years?|yrs?)\b", t, re.I) \
        or re.search(r"(\d{1,2}(?:[.,]\d)?)[- ]?(?:years?|yrs?)\s*(?:of\s*)?battery(?: life)?", t, re.I)
    if m:
        v = float(m.group(1).replace(",", "."))
        if 0.5 <= v <= 20: return v
    return None

def _movement_details(t):
    """Jewels, movement height, lift angle and rated accuracy as the brand's own page states them."""
    out = {}
    m = re.search(r"\b(?:jewels|rubies)(?:\s*count)?\s*[:\-–|]\s*(\d{1,2})\b(?![.,]\d)", t, re.I) \
        or re.search(r"\bnumber of (?:jewels|rubies)\W{0,4}(\d{1,2})\b", t, re.I) \
        or re.search(r"(?<![\d.,])(\d{1,2})[ -]?(?:synthetic )?(?:ruby )?(?:jewels?|rubies)\b"
                     r"(?![- ]?(?:hour|marker|ind[ei]|set\b|on the (?:dial|bezel)|at\b|like))", t, re.I)
    if m and 1 <= int(m.group(1)) <= 80: out["jewels"] = int(m.group(1))
    m = re.search(r"\b(?:movement|calib(?:er|re))\s*(?:height|thickness)\W{0,4}(\d(?:[.,]\d{1,2})?)\s*mm", t, re.I)
    if m:
        v = float(m.group(1).replace(",", "."))
        if 1 <= v <= 10: out["mov_h"] = v
    m = re.search(r"\b(?:lift(?:ing)? angle|angle of lift)\D{0,12}(\d{2})\b", t, re.I)
    if m and 36 <= int(m.group(1)) <= 60: out["lift"] = int(m.group(1))
    m = re.search(r"(±|\+\s?/\s?-|[-−–+]\s?(?=\d))\s?(\d{1,2})(?:\s*(?:/|~|to)\s*\+\s?(\d{1,2}))?"
                  r"\s*(?:s|sec|secs|seconds?)\.?\s*(?:/|per\s+|a\s+)\s?(day|d\b|month|year)", t, re.I)
    if m:
        sign, a, b, unit = m.groups()
        unit = "day" if unit.lower() == "d" else unit.lower()
        if b and sign.strip() in ("-", "−", "–"): out["accuracy"] = f"-{a}/+{b} s/{unit}"
        elif not b and (sign == "±" or "/" in sign): out["accuracy"] = f"±{a} s/{unit}"
    return out

def parse_extra(t, title="", base=None):
    """New fields found in a spec text. Unknown fields are simply left out."""
    base = base or {}
    low = (t or "").lower()
    both = (title or "") + "\n" + (t or "")
    s = {}
    dc = dial_colors(both)
    if dc: s["dial_color"] = dc
    dm = next((v for p, v in DIAL_MAT if v and re.search(p, low)), None)
    if dm: s["dial_mat"] = dm
    mk = [v for p, v in MARKERS if re.search(p, low)]
    if mk: s["markers"] = mk
    for key, table in (("crystal", CRYSTAL), ("crystal_shape", CRYSTAL_SHAPE), ("caseback", CASEBACK),
                       ("caseback_screw", SCREW_BACK), ("screw_crown", SCREW_CROWN), ("bezel", BEZEL), ("shape", SHAPE),
                       ("micro_adj", MICRO), ("date_fn", DATE_FN)):
        v = _first(table, low)
        if v is not None: s[key] = v
    straps = [v for p, v in STRAP if re.search(p, both, re.I)]
    if straps: s["strap"] = straps
    for key, fn in (("freq", _freq), ("pr", _pr), ("weight", _weight), ("battery", _battery)):
        v = fn(t or "")
        if v is not None: s[key] = v
    s.update(_movement_details(t or ""))
    if re.search(r"no hand[- ]?wind|cannot be (?:hand|manually)[- ]?wound|non[- ]hand[- ]?wind", low): s["hand_wind"] = False
    elif re.search(r"hand[- ]?wind(?:ing)?|manual(?:ly)?[- ]?wind(?:ing)?|hand[- ]?wound|can be wound by hand", low): s["hand_wind"] = True
    if re.search(r"no hack|non[- ]hack|(?:does not|doesn't|do not|don't|cannot|can't) hack|without hack|no stop[- ]seconds?", low): s["hacking"] = False
    elif re.search(r"\bhack(?:ing|s)?\b[- ]*(?:seconds?|second[- ]hand|function|feature|mechanism|movement|device)|(?:seconds?|second[- ]hand) hack|"
                   r"\bhack(?:ing)?\b[^.\n]{0,30}\bwind|\bwind[^.\n]{0,30}\bhacking\b|stop[- ]seconds?\b|stop second|second[- ]hand stops", low): s["hacking"] = True
    if re.search(r"spring drive", low): s["mov"] = "Spring Drive"
    elif re.search(r"meca[- ]?quartz|mecha[- ]?quartz|mechaquartz", low): s["mov"] = "Meca-quartz"
    elif re.search(r"\bsolar\b|eco[- ]drive|light[- ]powered|solar[- ]powered", both, re.I): s["mov"] = "Solar"
    elif re.search(r"\bkinetic\b|automatic quartz", low): s["mov"] = "Kinetic"
    if re.search(r"in[- ]house (?:movement|calib(?:er|re)|manufacture)|manufacture calib(?:er|re)", low): s["mov_maker"] = "In-house"
    comps = [n for n, p in COMPS if re.search(p, low)]
    if comps: s["comps_extra"] = comps
    return s

# --- record-level enrichment --------------------------------------------------------------------------
LIST_FIELDS = ("comps", "markers", "strap", "dial_color", "na")
QUARTZ_LIKE = {"Quartz", "Meca-quartz", "Solar"}

def _set(rec, key, val, src=None):
    """Fill key only if unknown and not marked N/A by someone."""
    if val in (None, "", []) or rec.get(key) not in (None, "", []) or key in (rec.get("na") or []): return False
    rec[key] = val
    if src: rec.setdefault("src", {})[key] = src
    return True

def _name_text(rec):
    parts = [rec.get("name") or ""] + [v.get("name") or "" for v in rec.get("variants") or []]
    return " | ".join(parts)

def derive_na(rec):
    """List the attributes that cannot exist for this watch (and are not already set)."""
    na = set(rec.get("na") or [])
    mov = rec.get("mov")
    if mov in ("Quartz", "Meca-quartz"): na |= {"pr", "hand_wind", "freq", "hacking"}
    if mov == "Solar": na |= {"hand_wind", "freq", "battery", "hacking"}
    if mov in ("Automatic", "Manual", "Kinetic", "Spring Drive"): na.add("battery")
    if mov == "Spring Drive": na.add("freq")
    straps = set(rec.get("strap") or [])
    if straps and not straps & {"Bracelet", "Rubber", "Mesh"}: na.add("micro_adj")
    na = {k for k in na if rec.get(k) in (None, "", [])}
    if na: rec["na"] = sorted(na)
    elif "na" in rec: del rec["na"]
    return rec

def enrich_record(rec):
    """Derive what can be derived. Idempotent; never overwrites a confirmed value."""
    # values that came from this table are worked out afresh, so a corrected spec replaces the stored one
    src0 = rec.get("src") or {}
    old = [k for k, s in src0.items() if str(s).startswith("calibre:")]
    if old:
        for k in old: rec.pop(k, None)
        rec["src"] = {k: s for k, s in src0.items() if k not in old}
        if not rec["src"]: del rec["src"]
    names = _name_text(rec)
    # a calibre named in the product title ("... NH35 Automatic") when the page didn't state one;
    # skipped when the title names more than one ("NH35/8215" = either movement)
    if not rec.get("mov_model"):
        name = rec.get("name") or ""
        hits = list(re.finditer(NAME_CALIBRE, name, re.I))
        found = {m.group(0).upper().replace(" ", "") for m in hits}
        either = any("/" in name[max(0, m.start() - 1):m.end() + 1] for m in hits)   # "NH35/8215", "SW200/2824"
        if len(found) == 1 and not either: _set(rec, "mov_model", found.pop(), "product name")
    # movement calibre -> published calibre specs
    model = rec.get("mov_model")
    cal, spec = calibre_for(model)
    if spec:
        src = "calibre:" + cal
        for k in ("mov_maker", "freq", "pr", "hand_wind", "battery", "jewels", "mov_h", "lift", "accuracy"):
            if k == "battery" and rec.get("mov") not in (None, "", "Quartz", "Meca-quartz") and spec["mov"] != "Meca-quartz": continue
            _set(rec, k, spec[k], src)
        if HACKS.search(cal): _set(rec, "hacking", True, src)
        if spec["mov"] and (rec.get("mov") in (None, "") or (rec.get("mov") == "Quartz" and spec["mov"] == "Meca-quartz")):
            rec["mov"] = spec["mov"]; rec.setdefault("src", {})["mov"] = src
        if spec["_date"] == "none" and not {"Date", "Day"} & set(rec.get("comps") or []): _set(rec, "date_fn", "No date", src)
        elif spec["_date"] and "Date" in (rec.get("comps") or []):        # calibre has a date and the page mentions one
            _set(rec, "date_fn", "Day-date" if spec["_date"] == "day-date" and "Day" in rec["comps"] else "Date")
        for c in spec["_comps"]:
            if c not in (rec.get("comps") or []): rec["comps"] = sorted(set(rec.get("comps") or []) | {c})
    if model and rec.get("pr") is None and "pr" not in (rec.get("na") or []):
        m = re.search(r"(\d{2,3})\s?h\b", model)
        if m and 20 <= int(m.group(1)) <= 1000: _set(rec, "pr", int(m.group(1)))
    if rec.get("mov") == "Manual": _set(rec, "hand_wind", True)
    # names and variants
    dc = dial_colors(names)
    opt_names = [o.lower() for o in rec.get("option_names") or []]
    for i, on in enumerate(opt_names):
        if re.search(r"dial|^colou?r(?:way)?$", on):
            for v in rec.get("variants") or []:
                opts = v.get("options") or []
                if i < len(opts):
                    w = re.findall(_COLOR_RE, opts[i] or "", re.I)
                    if w and len(w) <= 2 and _color(w[0]) not in dc: dc.append(_color(w[0]))
    if dc: _set(rec, "dial_color", dc)
    straps = [v for p, v in STRAP if re.search(p, names, re.I)]
    if straps:
        if rec.get("strap"): rec["strap"] = sorted(set(rec["strap"]) | set(straps))
        else: _set(rec, "strap", straps)
    if re.search(r"\bsolar\b|eco[- ]drive", names, re.I) and rec.get("mov") in (None, "Quartz"): rec["mov"] = "Solar"
    if re.search(r"\bno[- ]date\b|date[- ]?less", names, re.I): _set(rec, "date_fn", "No date")
    elif "Day" in (rec.get("comps") or []): _set(rec, "date_fn", "Day-date")
    if re.search(r"\bgmt\b", names, re.I) and "GMT" not in (rec.get("comps") or []): rec["comps"] = sorted(set(rec.get("comps") or []) | {"GMT"})
    if re.search(r"chronograph|\bchrono\b", names, re.I) and "Chronograph" not in (rec.get("comps") or []): rec["comps"] = sorted(set(rec.get("comps") or []) | {"Chronograph"})
    return derive_na(rec)
