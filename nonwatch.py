"""Decide whether a scraped product is actually a watch.

Brand shops list straps, watch rolls, boxes, replacement dials and hands, tools, apparel, gift cards and
services next to their watches. Those must never reach the catalogue. Used by the scraper (skip at scrape
time), merge_shards.py (clean a merged run), build_site.py (never publish one) and seo_build.py.

    reason(w)            -> a short reason string if the record is not a watch, else None
    filter_watches(ws)   -> (kept, removed) where removed is a list of (record, reason)

Rules are deliberately name-based and conservative: a watch whose name mentions its strap
("Field Watch MkII - Nylon Strap", "Dress Watch on Harris Tweed Watch Strap") is kept.
"""
import hashlib, re, statistics, collections

# Anywhere in the name: these products are never watches.
NEVER = re.compile(r"\b("
    r"gift ?cards?|e-?gift|gift vouchers?|vouchers?|gift box(?:es)?|"
    r"insurance|warranty extension|extended warranty|full service|servicing|service package|repair service|"
    r"battery (?:change|replacement)|change kit|engraving|return shipping|shipping protection|membership|choose your (?:movement|strap|dial|bezel)|"
    r"watch winders?|winders?|watch rolls?|watch box(?:es)?|watch pouch(?:es)?|watch cases? for|travel (?:pouch|case|roll)|storage (?:case|box)|display (?:case|box|stand)|watch stand|"
    r"apple watch bands?|apple watch straps?|for apple watch|for galaxy watch|for garmin|for casio|"
    r"strap changing tool|spring bar tool|spring bars?|quick release pins?|strap tool|"
    r"bezel inserts?|replacement (?:dial|crystal|bezel|strap|band|bracelet|crown|hands?)|seconds hand|minute hand|hour hand|hands set|"
    r"crown upgrade|watch head replacement|crystal protector|screen protector|polishing cloth|cleaning (?:kit|cloth)|"
    r"sweatshirt|hoodie|t[- ]?shirt|tee shirt|polo shirt|beanie|socks|jacket|cufflinks?|keychains?|key ?rings?|lanyards?|wallets?|"
    r"mugs?|stickers?|decals?|posters?|art prints?|tote bags?|backpacks?|sunglasses|pocket knife|"
    r"loupe|tool kit|case opener|movement holder|"
    r"hair ?dryers?|juicers?|blenders?|(?:mini|portable|handheld|desk|electric|neck) fans?|humidifiers?|power ?banks?|"
    # lifestyle shops (Shinola, Filson, ...): even with "watch" in the name these are not watches
    r"watch garage|\d+ slot|collector'?s box|watch pendant|necklaces?|earrings?|belts?|(?:wall|table|desk|mantle|alarm|station) clocks?"
    r")\b", re.I)

# Jewelry, leather goods and home goods sold by lifestyle brands. Only applied when the name has no watch word
# and no case size, so 'Pocket Watch with Chain' or 'Signet Ring Watch 38mm' stay.
LIFESTYLE = re.compile(r"\b("
    r"rings?|signet|hoops|studs|huggies|cuffs?|cuff links|chains?|pendants?|bangles?|brooch|"
    r"bags?|crossbody|satchels?|totes?|duffle?s?|briefcases?|zip brief|computer brief|clutch|wristlet|"
    r"card (?:case|holder)s?|money clip|bifold|billfold|passport (?:holder|cover)|travel kit|cosmetic case|jewelry case|tech case|"
    r"journals?|journal cover|(?:hard|soft|plain|ruled|grid) sketchbook|planners?|notebooks?|pens?|pen holder|pencils?|"
    r"candles?|blankets?|throws?|pillows?|dog beds?|leash|comfort mat|chess|poker|dominoes|matchbox|playing cards|"
    r"(?<!o')clocks?|speakers?|headphones|turntables?|power supply|chargers?|charger cable|"
    r"caps?(?! ferrat)|hats?|gloves|robes?|umbrellas?|flasks?|leather football|shoe (?:cream|polish)|factory tours?"
    r")\b", re.I)

# The product is the accessory when the accessory noun directly follows the only "watch" in the name:
# 'Tropic Watch Strap', 'Watch Bracelet 20mm for 1769 Series', '3 Watch Case'.
WATCH_NOUN = re.compile(r"\bwatch\s+(straps?|bands?|bracelets?|rolls?|case|kit|box|pouch|tool|winder|buckle|clasp|stand|tray|pillow|cushion)\b", re.I)

# Strap/band products named by size or material, with no watch word at all:
# '22mm Red FKM Rubber Tropic Strap', '20mm Rubber Black', 'Pilot's Brown Italian Grain Leather | 23mm'.
STRAP_WORDS = re.compile(r"\b(straps?|bands?|nato|zulu|perlon|rubber|silicone|fkm|leather|canvas|cordura|suede|nylon|mesh|bracelets?|buckles?|clasps?|deployants?|end ?links?)\b", re.I)
SIZE_TAG = re.compile(r"(^|\W)(1[2-9]|2[0-6])(\.\d+)?\s?mm\b", re.I)   # strap widths, not case sizes (28 mm and up)
WATCHISH = re.compile(r"\b(watch(es)?|automatic|quartz|chronograph|diver|gmt|mechanical|hand-?wound|solar|field|pilot|dress|skeleton|tourbillon|moonphase|limited edition)\b", re.I)

# A watch part sold on its own: 'Time Teller Dial - Silver Sunray', 'The Dial for AD2518', '51-30 Seconds Hand - Orange'.
PART = re.compile(r"\b(dial|hands?|bezel|crown|crystal|movement|caseback|case back|insert|rotor)\s*(?:[-–|:]|for\b|$)", re.I)

HARDWARE = re.compile(r"\b(buckles?|clasps?|deployants?|end ?links?|strap adapters?)\b", re.I)
FOR_MODEL = re.compile(r"\(for\b|\bfor (?:the )?[\w.-]+(?:[ -][\w.-]+)? (?:series|models?|collection)\b|\bcompatible\b", re.I)
# Terms that can appear in a real watch's name ('GMT ... Bundle with Travel Case', 'Dial / Bezel Insert Aged',
# 'VH31 seconds hand'): they only mark a non-watch when nothing in the name says watch type or dial.
CONTEXTUAL = {"necklace", "necklaces", "seconds hand", "minute hand", "hour hand", "bezel insert", "bezel inserts", "travel case", "travel pouch", "travel roll",
              "gift box", "gift boxes", "engraving", "pocket knife", "warranty extension", "extended warranty"}
WATCH_TYPE = re.compile(r"\b(automatic|quartz|chronograph|diver|gmt|mechanical|hand-?wound|hand winding|solar|pilot|skeleton|tourbillon|moonphase|"
                        r"limited edition|pocket watch|pendant watch|dial|sapphire|swiss|movement)\b", re.I)
# watch evidence that can't be a product color ("Belle Clutch - Sapphire" is a bag)
NOT_LIFESTYLE = re.compile(r"\b(automatic|quartz|chronograph|diver|gmt|mechanical|hand-?wound|solar|pilot|skeleton|tourbillon|moonphase|"
                           r"pocket watch|pendant watch|dial|movement|wristwatch)\b", re.I)
# The store's own category (Shopify product_type) for things that are never watches. Categories that mention
# watches ("Watches", "Watch Straps", "Watch Accessories") are left to the name rules.
STORE_CATEGORY = re.compile(r"\b(belts?|bags?|leather goods|small leather|wallets?|jewel(?:le)?ry|rings?|necklaces?|earrings?|bracelets? \(jewel|"
                            r"apparel|clothing|t-?shirts?|hats?|caps?|home|candles?|stationery|journals?|notebooks?|pens?|audio|speakers?|"
                            r"bicycles?|bikes?|gift ?cards?|pet|dog)\b", re.I)
PART_FOR = re.compile(r"\b(dial|hands?|bezel|crown|crystal|movement|case ?back|insert|rotor)\s+for\b", re.I)
PART_HEAD = re.compile(r"\b(dial|hands?|bezel|crown|crystal|case ?back|insert|rotor)\s*(?:[-–|]|$)", re.I)
# a name made only of strap words, colors and finishes: 'Grey nato', 'Black & White Oxford Leather', 'Locman Silicone'
FILLER = set("""black white grey gray blue navy green olive khaki brown tan cognac camel red orange yellow pink purple lilac teal beige cream sand
desert gold silver rose bronze steel stainless light dark vintage oxford bamboo genuine italian premium suede washed waxed distressed quick release
and with & / - | x the in on of vegan cotton heritage classic original sport padded tapered slim new old""".split())

def _only_strap_words(n, brand):
    words = re.findall(r"[a-z]+", n.lower())
    brand_words = set(re.findall(r"[a-z]+", (brand or "").lower()))
    rest = [x for x in words if x not in FILLER and x not in brand_words and not STRAP_WORDS.fullmatch(x)]
    return bool(words) and not rest

# Store categories (exact product_type) that only hold straps and bracelets. A listing with a case size and a
# normal price for its brand stays: some shops file complete watches under the strap they come on.
STRAP_CATEGORY = re.compile(r"((mens |womens |men's |women's |leather |customi[sz]ed |animal friendly )?(watch )?(straps?|bands?|bracelets?)( serie?s| serises)?"
                            r"|in-strap|straps? serises|cinturini( per orologi)?|correas\b.*|.*\bcorreas( .*)?|.* (rubber |leather )?straps?)", re.I)
STRAP_CATEGORY_WATCH = re.compile(r"leather band|steel band|melting|\+ \d strap|& ", re.I)
# Store categories that never hold a watch. Specs on these are noise picked up from page text, so they don't count.
GOODS_CATEGORY = re.compile(r"(.*sunglass(es)?|shirt|mug|coffee cup|(digital )?print|books|handbag|writing tools|(col-)?merch|access - .*|gear|"
                            r"(watch )?parts?|tools|wall clock|dual time clocks|\d+\W* clocks|magnifying glass|buckle|shipping|watch(making)? services?|"
                            r"case backs|watch accessor(y|ies)|lifestyle|gift item|watch (- )?cases?|watch box|watch roll|(watch )?travel (pouch|cases)|"
                            r"pouch|watch pad|lasers|flashlight|lighter|bougie|sav)", re.I)
# The same, but a case size wins (Anicorn's NASA skateboard, balls, scent and puzzle, 29 Dec 2026).
GOODS_CATEGORY_NO_SIZE = re.compile(r"(golf |foot|basket)?balls?|skateboards?( decks?)?|aroma|candles?|puzzles?|clothing|clothes|bags?|socks|toys?", re.I)
GOODS_CATEGORY_WATCH = re.compile(r"\bwatch head\b|\bautomatic watch\b|: .*\bautomatic$|\bpocket watch\b(?!.*chain)", re.I)
# Never a watch, whatever specs were scraped with it.
ALWAYS = re.compile(r"\b(long sleeve|sweatshirts?|coffee cup|insulated cup|whiske?y glass|travel holder|watch holder|mouse ?pad|pin buttons|"
                    r"bandana|balaclava|apple watch (adapters?|bands?|straps?)|smart ?watch (uhrenband|armband|band|strap)|uhrenb(?:a|ä)nder?|compatible adapter|with your watch|einzelglied)\b|"
                    r"\bwatch (travel |collector'?s? )cases?\b|\bwatch cases\b|"
                    r"\b(strap|band|bracelet) to suit\b|\bwatch ?band holder\b|\bbottle holder\b|\bprotection case\b|\bsolo correa\b", re.I)
# Only when the listing has no case size. English, German, French, Spanish, Italian and Polish shop words.
NO_SIZE = re.compile(r"\b(shirt|sweater|tee(?= —|$)|neck ?tie|coasters?|leash|organi[sz]er|pouches|pouch|collector case|tool (and )?roll|"
                     r"(wooden|luxury|commemorative) box|commemorative coin|lug screws?( pins)?|screwdriver|set of screws|screws|laser pointer|"
                     r"uv torch|lighter|field notebook|cleaning machine|case for (samsung|iphone)|snap case|logo (\w+ )?hat|balance spring|"
                     r"movement accessories|mechanical movement-|automatic movement$|"
                     r"uhrenbeweger|uhrenbox|uhrenetui|uhrenband|reise-?etui|holz-etui|\w*-etui|etui|étui|hundeleine|schlüsselanhänger|"
                     r"socken|handschuhe|kaffeebecher|maßband|tischständer|halteklammer|schreibbrett|manschettenknöpfe|gutschein|zertifikat|"
                     r"boucle ardillon|set de vis|bougie|coffret|boîte étanche)\b|"
                     r"^(\w+ )?(correas?|cinturin[oi]|brazalete|pasek|paski)\b|\| *correa\b|– correa\b|"
                     r"\b(\d+|two|three|four|six)[- ](watch(es)?|montres)\b.*\b(case|roll|box|vault|cuir)\b|\bwatch (leather )?roll\b|\bcases$| print$|-correa\b|\bwood ?box\b|\bpresentation box\b|\bexhibition case\b|\btime roll\b|^watchstrap\b|"
                     r"^watch case \d|"
                     r"\b(dial|bezel|crown) (of|for) |\b(dial|bezel|crown) of the\b|^accessories for\b", re.I)
# Found in the second audit: eyewear, buckles, chargers, repairs and fees, keepsakes. Only without a case size.
MORE_GOODS = re.compile(r"\bpolarized\b|\bansi ?z87|\) - (floatable|lightweight)\b|\bshort sleeve\b|\bbaseball glove leather\b|\bleather with \w+ stitch\b|"
                        r"\bboucle (semi-)?déployante\b|^boucle\b|^bracciale\b|\bset de deux outils\b|\w*etui\b|"
                        r"\b(charging cable|cavo di ricarica|ladekabel|cable cargador|câble chargeur)\b|"
                        r"^((dial|hand|crown) )?repair( level ?\d)?$|\brepair and shipment\b|\bafter sales service\b|\bservice and shipping\b|\bpayment link\b|"
                        r"^free \w+ shipping$|\breship product\b|\bproduct (customi[sz]ation|comparison)\b|\bitem customi[sz]ations?\b|\bphoto print service\b|\bglass replacement\b|"
                        r"\bspare parts?\b|\bbattery hatch\b|\btravel box\b|\bchallenge coin\b|\bpin set\b|\bfirst aid kit\b|\bchow kit\b|"
                        r"\bpocket watch chain\b|\bcrown bead\b|^quest\b.*\(\d+ ?l\)|\bdesktop stand\b|\bwatch care kit\b|\bkit set for\b|\bback cover\b.*\bfor\b|\bband compatible with apple watch\b|\bwash basin\b|\bcase guard cover\b|\b(valet|exploration) tray\b|\bbook cover\b|\bparfüm\b|^accessories$", re.I)
# strap leathers and weaves used as the whole product name ('Graues Family Flannel', 'Milanese')
STRAP_MATERIAL = re.compile(r"\b(flannel|cordovan|milanese|mesh|saffiano|alligator|calfskin|kautschuk)\b", re.I)
STRAP_IMAGE = re.compile(r"/straps?[-_][^/]*$", re.I)
# shops that sell only watch displays
ACCESSORY_BRANDS = {"fieldstand"}
# 'Green nato strap / steel buckle for Tube watch T40'; Corrigia's hand-made straps ('PILOT13 Blue - ARTISAN CRAFTED')
FOR_A_WATCH = re.compile(r"\b(strap|band|bracelet|buckle)\b.{0,40}\b(for|to suit)\b.{0,40}\bwatch(es)?\b|\bartisan crafted$", re.I)

def _category_reason(w, n, pt, price_low):
    size = w.get("size")
    if pt and STRAP_CATEGORY.fullmatch(pt) and not STRAP_CATEGORY_WATCH.search(pt) and (not size or price_low):
        return "store category: " + pt.lower()
    if pt and not size and GOODS_CATEGORY_NO_SIZE.fullmatch(pt):
        return "store category: " + pt.lower()
    if pt and GOODS_CATEGORY.fullmatch(pt) and not GOODS_CATEGORY_WATCH.search(n):
        return "store category: " + pt.lower()
    return None

# Goods seen in the catalogue that the general rules missed. Each pattern is narrow on purpose: it must never
# match a watch ('BR 01 Compass' and 'Frame Automatic' are watches).
OTHER_GOODS = re.compile(r"("
    r"\bwanduhr(?:en)?\b|\btischuhr(?:en)?\b|"                 # German wall / table clocks (BOTTA, Waidzeit, Santurce)
    r"\blantern light\b|motion sensor|\bbarometer\b|\bthermometer\b|wall ?clock|mantel clock|\bchimemantle clock\b|"
    r"\b(?:tisch|wand)kalender\b|\bwatch book\b|north adventure book|eyeglass(?:es)? frames?|^frame$|"
    r"hair pins|dress[- ]up set|desk pad|embroidered trucker|\bcrewneck\b|logo vest|ultra microfib(?:er|re)|sling pack|"
    r"\brollerball\b|druckbleistift|tragetasche|personalisierte gravur|etuit? passeport|portefeuille|\bsac de voyage\b|\bklockfodral\b|"
    r"\bbransoleta\b|\bquarter links\b|\b(?:clip|navigator) compass\b|sog\)? compass$|\bhumidor\b|\bcare kit\b|curated kit|"
    r"^(?:watch )?service$|\brepair watch\b|\b(?:watch|movement) repair\b|shipping for watch|assembling service|^service (?:by|-)|^reservation$|"
    r"crown with stem|ohrringe?\b|ohrstecker|halskette|manschettenkn(?:ö|oe)pfe|handyh(?:ü|ue)lle|^correa\b|\bestuche\b|anillo de compromiso|^snow flakes watch hands$|\bmod case$|\bbagel case\b|^watch cap$|usb cable|pocket watch chains|gift set upgrade|^lentes de sol\b|"
    # French jewellery sold beside watches (Herbelin: ring, necklace, bangle), and straps sold as spares
    r"^(?:bague|collier|jonc)\b(?!.*\b(?:montre|quartz|automatique)\b)|^spare\b.*\bstraps?\b|"
    # found by the 15 Dec 2026 trial scrape: merchandise patches, sticky notes, gift vouchers, a strap sold by its leather and width
    r"^[\w' -]*\bpatch(?:es)?$|haftnotiz|\bsticky notes?\b|geschenk(?:gutschein|karte)|\bgift (?:card|voucher|certificate)s?\b|\b(?:saffiano|calf) leather\b.*\(\d{2} ?mm\)$"
    r")", re.I)

# Goods found on the live site on 29 Dec (wallets, sunglasses, jewellery, clothing, pens, dials, clocks) that had slipped
# past because they carried a case size or the word "watch", or were named in German or French. These win over both.
SURE_GOODS = re.compile(
    r"geldb\u00f6rse|portemonnaie|geldklammer|sonnenbrille|\bbrille\b|schmuckset|ringschatulle|\bschatulle\b|kugelschreiber|schreibtafel|"
    r"lederunterlage|taschenlampe|stiftentferner|garantieverl\u00e4ngerung|\bkatalog\b|trade-?in programm|^(?:individuelle |motiv)?gravur\b|"
    r"^pers\u00f6nliche botschaft|silberkette|m\u00e4nnerkette|\bkette (?:barrique|walnuss|zirbe|goldfarben|silberfarben)|elementarmband|"
    r"silberarmband|^armband\s*$|(?:lederband|cordband|lodenband) f\u00fcr|tweedb\u00e4nder|ersatzb\u00fcgel|^bohème set|^duft\b|parfum|"
    r"^(?:ajouter |)(?:votre )?gravure|^ajouter pi\u00e8ces|pochette de transport|lunettes (?:de soleil|brentwood)|^lunettes\b|^chemise\b|\u00e9crin de|"
    r"^prendre rdv|^nantes - |^personal consultation|convert your heirloom|"
    r"v-neck|windbreaker|sweatpants|\bhoody\b|goggles?\b|wrist wraps|\bbcaa\b|\bsnapback\b|\btee$|racerback|muscle tank|tank top|\bog tank\b|"
    r"rockwell (?:poly|tri)-blend|^strap segment set|wind vest|carbon fiber shades|wave wash short|cali crop\b|camo crew\b|poem .*on canvas|maintenance plan|"
    r"\bsilver round\b|kunststoff-clip|snake chain|\bbezel inlay\b|replacement watch battery|\b(?:travel|globe|table|alarm|wall|desk) clock\b|"
    # found by the 30 Dec card check: optics, timers, headwear, wallets, calendars, tickets
    r"\bbinoculars?\b[:,]|additionsstopper|additions-doppelstopper|kronenstopper|\bdigital (?:stopwatch )?timer\b|\bstopwatch timer\b|"
    r"^bon\u00e9 |^carteira |^pulseira |advent calendar|raffle (?:ticket|entry)|^(?!.*gift set).*\bcuff ?links\b|^custodia porta orologi|^porta collezioni per|"
    r"^dashboard platte|\bcurved end ?links\b|\bcase protot"
    r"|"
    r"luxury pen$|^concrete alphabet|cardholder|\bvase\b|deployant clasp|^pin \"|\bpin set\b|temp dali product|^(?:seleccione|selezionare|s\u00e9lectionner|select)$", re.I)
# Spare casebacks sold beside the watches (Vario, $20-48). Shops file them under the watch's own category and the page repeats its specs.
CASEBACK = re.compile(r"\bcase ?back$|\bcase ?back (?:cover|personali[sz]ation|with custom engraving)\b", re.I)
# Fitness programmes, and mission merchandise with a mission name (Rockwell, Anicorn)
OTHER_SURE = re.compile(r"\btischstoppuhr\b|\b(?:training|online) (?:online )?program(?:me)?\b|\bgym membership\b|\bexploration (?:wear|container|tray)\b", re.I)
# Magazine and company pages that quote a watch's specs: seikowatches.com/.../story_evolution2023, aristo-uhren.de/specials
STORY_URL = re.compile(r"/story[_-][^/?#]*/?(?:[?#]|$)|/specials/?(?:[?#]|$)", re.I)
SURE_URL = re.compile(r"/products/[^?#]*(?:goggle|sunglass|wall-clock|mens-rtf-|[a-z-]*slugger)", re.I)
# makers whose own watches all cost far more than the other things their shop sells
BRAND_FLOOR = {"\u00e9gard": 200}                 # crosses, pendants and shirts at $35-95; the cheapest watch is $250
EXCLUDE_IDS = {"cdf737c4fc0b"}                  # Normalzeit "WALL": a wall clock that reads like a watch in every way

# spare parts and engraving orders, whose names do say "Uhr" (watch)
SERVICE = re.compile(r"^ersatz(?:glas|krone|band|teile)\b|^individuelle gravur|^pers\u00f6nliche botschaft|^men's (?:rtf|shield) slugger", re.I)

def sure_goods(w, n):
    brand = (w.get("brand") or "").lower()
    price = w.get("price")
    if SERVICE.search(n):
        return "not a watch: spare part, engraving or shirt"
    m = SURE_GOODS.search(n)
    if m and not re.search(r"uhr\b|\buhr|holzuhr|taschenuhr", n, re.I):      # "Geschenkset aus Holzuhr & Elementarmband" is a watch
        return "not a watch: " + m.group(0).strip().lower()
    if CASEBACK.search(n) and isinstance(price, (int, float)) and 0 < price <= 100:
        return "watch part: caseback"
    if OTHER_SURE.search(n):
        return "not a watch: " + OTHER_SURE.search(n).group(0).lower()
    if STORY_URL.search(w.get("url") or "") or (re.search(r"\bGmbH\b", n) and not price):
        return "article or company page, not a product"
    if SURE_URL.search(w.get("url") or ""):
        return "not a watch: its shop address says so"
    if brand in BRAND_FLOOR and isinstance(price, (int, float)) and 0 < price < BRAND_FLOOR[brand]:
        return "not a watch: far cheaper than any watch this maker sells"
    if brand == "andoandoando" and isinstance(price, (int, float)) and 0 < price <= 120 \
            and not re.search(r"watch|auto|quartz|vinyl|cassette", n, re.I):
        return "watch part: dial or strap"
    if EXCLUDE_IDS and w.get("url") and hashlib.sha1(w["url"].encode()).hexdigest()[:12] in EXCLUDE_IDS:
        return "not a watch: checked by hand"
    return None

INDEX_PAGE = "a collection or category page, not one watch"
_PRODUCT_PATH = re.compile(r"/(?:products?|produit|product-page|webshop|p)/", re.I)

def index_page(w):
    """A shop's collection or category page read as if it were one watch ("Field Watches", "Collection"). Judged on
    the address AND the name, so a real watch whose address merely ends in "-watches" stays."""
    path = re.sub(r"^\w+://[^/]+", "", (w.get("url") or "").split("?")[0].split("#")[0]).rstrip("/")
    if not path or _PRODUCT_PATH.search(path): return False
    last = re.sub(r"\.html?$", "", path.rsplit("/", 1)[-1].lower())
    name = w.get("name") or ""
    if re.search(r"\d ?mm\b|Ø|\b[A-Z]\d\.\d{3}", name): return False              # a size or a reference: one particular watch
    if last in ("watches", "collection", "collections") or last.endswith("-watches"): return True
    return bool(re.search(r"(?:^|-)(?:collection|series)$", last) and not w.get("price") and re.search(r"\b(?:collection|series|watches)\b", name, re.I))

def reason(w, price_low=False):
    """price_low: the record's US price is far below its brand's typical price (filter_watches works it out)."""
    n = re.sub(r"\s+", " ", re.sub("[­®™]", "", w.get("name") or "")).strip()
    pt = (w.get("product_type") or "").strip()
    r = sure_goods(w, n)
    if r:
        return r
    if index_page(w):
        return INDEX_PAGE
    if (w.get("brand") or "").lower() in ACCESSORY_BRANDS and not w.get("size"):
        return "strap or accessory maker"
    # Corrigia is a strap maker that also builds its own watches, named Corrigia01, 02 ... (353 listings, mostly straps, 23 Dec)
    if (w.get("brand") or "").lower() == "corrigia" and not re.search(r"corrigia ?\d|u-special", n, re.I):
        return "strap or accessory maker"
    # straps sold under plain names, seen in the 25 Dec second-read sample
    brand = (w.get("brand") or "").lower()
    if (brand == "vulcain" and re.search(r"calf skin leather|calf leather imitation", n, re.I)) or (brand == "auricoste" and re.match(r"super ?nato\b", n, re.I)) \
            or (brand == "agelocer" and re.match(r"agelocer original .*(watch straps?|leather box)\b", n, re.I)):
        return "strap or bracelet"
    if brand == "schofield" and not w.get("size") and (w.get("price") in (89, 155, 168) or re.search(r"saffiano|\bperf$|buffalo|^cashmere$", n, re.I)):
        return "strap or accessory"
    if re.search(r"/(?:articles?|blogs?|news|journal|guides?)/[^/?#]+", w.get("url") or "", re.I) and not re.search(r"/products?/", w.get("url") or "", re.I):
        return "article or guide page, not a product"      # vanninwatches.com/articles/womens-watch-sizes
    r = _category_reason(w, n, pt, price_low)
    if r:
        return r
    if not w.get("size") and not w.get("price") and re.match(r"(?:why|how|what|when|the (?:history|story) of|a guide to)\b", n, re.I):
        return "article, not a product"          # "Why HORAGE Reinvented Watch Regulation": no size, no price
    m = OTHER_GOODS.search(n)
    if m:
        return "not a watch: " + m.group(0).strip().lower()
    m = ALWAYS.search(n)
    if m:
        return "accessory or merchandise: " + m.group(0).lower()
    if not w.get("size"):
        if FOR_A_WATCH.search(n) and not re.match(r".*\bwatch\b.*\b(strap|band|bracelet|buckle)\b.*\bfor\b", n, re.I):
            return "strap or bracelet"
        bare = re.sub(r"(\bby )?\b[\w']+ watch co\b\.?", "", n, flags=re.I)     # a maker's name is not a watch word
        if bare != n and STRAP_WORDS.search(bare) and SIZE_TAG.search(bare) and not re.search(r"\bwatch", bare, re.I):
            return "strap or bracelet"
        m = MORE_GOODS.search(n)
        if m:
            return "accessory, service or merchandise: " + m.group(0).strip().lower()
        if price_low and re.search(r"\bansa \d\d ?mm\b", n, re.I):
            return "strap or bracelet"
        m = NO_SIZE.search(n)
        if m and not re.search(r"(\bwith\b|\+|&|\bincl\w*) [\w ]{0,30}\b(pouch|etui|étui|coffret)\b", n, re.I):
            return "accessory or merchandise: " + m.group(0).strip(" |–").lower()
        if price_low and STRAP_MATERIAL.search(n) and not WATCH_TYPE.search(n):
            return "strap or bracelet"
        if STRAP_IMAGE.search((w.get("image_url") or "").split("?")[0]) and not WATCHISH.search(n):
            return "strap (from its photo)"
        if not w.get("mov") and re.search(r"(^(1[2-9]|2[0-6])\s?mm\b|\((1[2-9]|2[0-6])\s?mm\s?\)$)", n, re.I) and (price_low or not WATCHISH.search(n)):
            return "strap or bracelet"
    if pt and not re.search(r"\bwatch", pt, re.I) and STORE_CATEGORY.search(pt) and not w.get("size"):
        return "store category: " + pt.lower()
    if not n:
        return None
    m = NEVER.search(n)
    if m and not (m.group(0).lower() in CONTEXTUAL and WATCH_TYPE.search(n)):
        return "accessory, service or merchandise: " + m.group(0).lower()
    watch_words = len(re.findall(r"\bwatch(es)?\b", n, re.I))
    if watch_words == 1 and WATCH_NOUN.search(n):
        return "accessory: " + WATCH_NOUN.search(n).group(0).lower()
    if watch_words or WATCHISH.search(n) or w.get("size"):
        return None                                   # names a watch, or has a case size: keep
    # no watch word and no case size from here on
    m = LIFESTYLE.search(n)
    if m and not NOT_LIFESTYLE.search(n):         # 'Melting Clock - Gold Case - White Dial' is a watch
        return "lifestyle product: " + m.group(0).lower()
    if PART_FOR.search(n):
        return "watch part: " + PART_FOR.search(n).group(1).lower()
    if PART_HEAD.search(n) and (price_low or not w.get("price")) and not re.search(r"\bcase\b.*\bdial\b", n, re.I):
        return "watch part: " + PART_HEAD.search(n).group(1).lower()
    if HARDWARE.search(n) or (STRAP_WORDS.search(n) and FOR_MODEL.search(n)):
        return "strap or bracelet"
    if STRAP_WORDS.search(n) and " on " not in f" {n.lower()} " and (SIZE_TAG.search(n) or price_low or _only_strap_words(n, w.get("brand"))):
        return "strap or bracelet"
    return None

def _price(w):
    p = w.get("price")
    return float(p) if isinstance(p, (int, float)) and p > 0 else None

def filter_watches(watches):
    """Records that are watches, plus (record, reason) for those that are not."""
    key = lambda w: (w.get("brand"), w.get("currency") or "USD")
    by = collections.defaultdict(list)
    for w in watches:
        if _price(w): by[key(w)].append(_price(w))
    med = {k: statistics.median(v) for k, v in by.items() if len(v) >= 5}
    kept, removed = [], []
    for w in watches:
        m, p = med.get(key(w)), _price(w)
        r = reason(w, price_low=bool(m and p and p < 0.25 * m))
        (removed.append((w, r)) if r else kept.append(w))
    return kept, removed

if __name__ == "__main__":
    # python3 nonwatch.py watches.json -> report of what would be removed
    import json, pathlib, sys
    raw = json.loads(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "watches.json").read_text())
    if isinstance(raw, dict) and "parts" in raw:
        raw = [w for p in raw["parts"] for w in json.loads(pathlib.Path(p).read_text())]
    kept, removed = filter_watches(raw)
    print(f"{len(raw)} records: {len(kept)} watches, {len(removed)} not watches")
    for (w, r), c in collections.Counter((None, r.split(":")[0]) for w, r in removed).most_common():
        print(f"  {c:5}  {r}")
