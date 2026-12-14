"""Reading product pages that are not in English.

Two steps, both used by the scrapers:
  1. english_page(url, html, fetch): if the page is in another language, look for the same product in English
     (the page's own <link rel="alternate" hreflang="en">, then a plain locale swap such as /de/ -> /en/) and
     fetch that. English pages parse best and need no word list.
  2. to_english(text): when no English page exists, rewrite the spec labels and common values in the page's own
     language into the English words parse_specs() already understands ("Durchmesser 40,5 mm" -> "Diameter 40,5 mm").

Languages: German, French, Italian, Spanish, Portuguese, Dutch, Swedish, Danish, Norwegian, Polish, Czech,
Turkish, Russian, Japanese, Chinese. Add a language by adding a TERMS entry (label patterns -> English words) and
a MARKERS entry (words that tell it apart from English).
"""
import re
from urllib.parse import urljoin, urlparse

# ---------------------------------------------------------------------------------------------- word lists
# (pattern, English). Longer / more specific patterns first: the first rule to match a stretch of text wins.
_D = "Diameter"
TERMS = {
 "de": [
  (r"(?:gehäuse-?)?durchmesser", _D), (r"gehäuse-?(?:höhe|dicke)|bauhöhe|(?:gehäuse)?höhe", "Height"), (r"dicke", "Thickness"),
  (r"(?:band|armband)?anst(?:oß|oss)(?:breite|weite)|anst(?:oß|oss)breite|bandbreite|armbandbreite|stegbreite|hörnerbreite", "Lug width"),
  (r"(?:band)?anst(?:oß|oss)-?länge|gesamtlänge|hörner(?:abstand|länge)|horn-?zu-?horn", "Lug to lug"),
  (r"wasser(?:dichtigkeit|dichtheit|festigkeit|resistenz|dicht)", "Water resistance"),
  (r"gehäuse-?material|material des gehäuses", "Case material"), (r"gehäuseboden", "Caseback"), (r"gehäuse", "Case"),
  (r"uhrwerk|werk|kaliber", "Movement"), (r"gangreserve", "Power reserve"),
  (r"automatik(?:werk|uhr|aufzug)?s?|selbstaufzug|automatisch(?:e[nrs]?)?", "Automatic"), (r"handaufzug(?:swerk)?|manuell(?:er aufzug)?", "Hand-wound"), (r"quarz(?:werk)?", "Quartz"),
  (r"edelstahl", "Stainless steel"), (r"titan", "Titanium"), (r"keramik", "Ceramic"), (r"messing", "Brass"),
  (r"saphirglas|saphir-?kristall|frontglas", "Sapphire crystal"), (r"zifferblatt", "Dial"),
  (r"datum(?:sanzeige)?", "Date"), (r"wochentag", "Day"), (r"mondphase", "Moonphase"), (r"zweite zeitzone|zeitzone", "GMT"), (r"stoppuhr", "Chronograph"),
 ],
 "fr": [
  (r"diamètre(?: du| de)? boîtier|diamètre", _D), (r"épaisseur(?: du| de)? boîtier|épaisseur", "Thickness"), (r"hauteur(?: du| de)? boîtier|hauteur", "Height"),
  (r"largeur (?:entre (?:les )?cornes|d['’]entrecorne|d['’]attache|de cornes|de bracelet|du bracelet)|entre-?cornes", "Lug width"),
  (r"longueur (?:totale|corne à corne)|corne à corne", "Lug to lug"),
  (r"étanchéité|étanche", "Water resistance"), (r"matière du boîtier|matériau du boîtier|matière|matériau", "Case material"), (r"fond de boîtier|fond", "Caseback"), (r"boîtier", "Case"),
  (r"mouvement|calibre", "Movement"), (r"réserve de marche", "Power reserve"),
  (r"remontage automatique|automatique", "Automatic"), (r"remontage manuel|mécanique à remontage manuel|manuel", "Hand-wound"), (r"quartz", "Quartz"),
  (r"acier inoxydable|acier", "Stainless steel"), (r"titane", "Titanium"), (r"céramique", "Ceramic"), (r"laiton", "Brass"),
  (r"verre saphir|cristal saphir", "Sapphire crystal"), (r"cadran", "Dial"),
  (r"phase de lune|phases de lune", "Moonphase"), (r"second fuseau|deuxième fuseau|fuseau horaire", "GMT"), (r"chronographe", "Chronograph"),
 ],
 "it": [
  (r"diametro(?: della)? cassa|diametro", _D), (r"spessore(?: della)? cassa|spessore", "Thickness"), (r"altezza", "Height"),
  (r"larghezza (?:delle )?(?:anse|ansa|cinturino)|larghezza", "Lug width"), (r"lunghezza (?:totale|da ansa ad ansa)|interasse", "Lug to lug"),
  (r"impermeabilità|impermeabile|resistenza all['’]acqua", "Water resistance"), (r"materiale (?:della )?cassa|materiale", "Case material"), (r"fondello", "Caseback"), (r"cassa", "Case"),
  (r"movimento|calibro", "Movement"), (r"riserva di carica", "Power reserve"),
  (r"automatico|carica automatica", "Automatic"), (r"carica manuale|a mano", "Hand-wound"), (r"quarzo", "Quartz"),
  (r"acciaio(?: inox| inossidabile)?", "Stainless steel"), (r"titanio", "Titanium"), (r"bronzo", "Bronze"), (r"ceramica", "Ceramic"), (r"ottone", "Brass"),
  (r"vetro zaffiro|cristallo zaffiro", "Sapphire crystal"), (r"quadrante", "Dial"),
  (r"fasi lunari|fase lunare", "Moonphase"), (r"fuso orario|secondo fuso", "GMT"), (r"cronografo", "Chronograph"), (r"data", "Date"), (r"giorno", "Day"),
 ],
 "es": [
  (r"diámetro(?: de(?: la)?)? caja|diámetro", _D), (r"(?:grosor|espesor)(?: de(?: la)?)? caja|grosor|espesor", "Thickness"), (r"altura", "Height"),
  (r"ancho (?:de (?:las )?)?(?:asas?|cuernos|correa)|anchura (?:de )?(?:asas?|correa)", "Lug width"), (r"distancia entre asas|longitud total|de asa a asa", "Lug to lug"),
  (r"resistencia al agua|sumergible|hermético|estanqueidad", "Water resistance"), (r"material de (?:la )?caja|material", "Case material"), (r"fondo de caja|fondo", "Caseback"), (r"caja", "Case"),
  (r"movimiento|calibre", "Movement"), (r"reserva de marcha", "Power reserve"),
  (r"automático|carga automática", "Automatic"), (r"cuerda manual|carga manual", "Hand-wound"), (r"cuarzo", "Quartz"),
  (r"acero(?: inoxidable)?", "Stainless steel"), (r"titanio", "Titanium"), (r"bronce", "Bronze"), (r"cerámica", "Ceramic"), (r"latón", "Brass"),
  (r"cristal de zafiro|zafiro", "Sapphire crystal"), (r"esfera", "Dial"),
  (r"fase lunar|fases lunares", "Moonphase"), (r"huso horario|segundo huso", "GMT"), (r"cronógrafo", "Chronograph"), (r"fecha", "Date"), (r"día", "Day"),
 ],
 "pt": [
  (r"diâmetro(?: da)? caixa|diâmetro", _D), (r"espessura(?: da)? caixa|espessura", "Thickness"), (r"altura", "Height"),
  (r"largura (?:da |das )?(?:asas?|pulseira|alça)|largura", "Lug width"), (r"comprimento total|de asa a asa", "Lug to lug"),
  (r"resistência à água|resistência a água|à prova d['’]água|impermeabilidade", "Water resistance"), (r"material (?:da )?caixa|material", "Case material"), (r"fundo", "Caseback"), (r"caixa", "Case"),
  (r"movimento|calibre", "Movement"), (r"reserva de marcha", "Power reserve"),
  (r"automático|corda automática", "Automatic"), (r"corda manual", "Hand-wound"), (r"quartzo", "Quartz"),
  (r"aço(?: inoxidável)?", "Stainless steel"), (r"titânio", "Titanium"), (r"cerâmica", "Ceramic"), (r"latão", "Brass"),
  (r"cristal de safira|safira", "Sapphire crystal"), (r"mostrador", "Dial"),
  (r"fase lunar|fases da lua", "Moonphase"), (r"fuso horário", "GMT"), (r"cronógrafo", "Chronograph"), (r"data", "Date"), (r"dia", "Day"),
 ],
 "nl": [
  (r"hoogte", "Height"), (r"dikte", "Thickness"),
  (r"breedte (?:van )?(?:de )?(?:band|bandaanzet|horens|oren)|bandbreedte", "Lug width"), (r"waterdichtheid|waterdicht(?: tot)?|waterbestendigheid", "Water resistance"),
  (r"kastmateriaal|materiaal (?:van de )?kast|materiaal", "Case material"), (r"kastbodem|bodem", "Caseback"), (r"kast", "Case"),
  (r"uurwerk|beweging|kaliber", "Movement"), (r"gangreserve", "Power reserve"),
  (r"automatisch", "Automatic"), (r"handopwinding|handopwindbaar|handmatig", "Hand-wound"), (r"kwarts", "Quartz"),
  (r"roestvrij staal|roestvrijstaal|edelstaal|staal", "Stainless steel"), (r"brons", "Bronze"), (r"keramiek", "Ceramic"), (r"messing", "Brass"),
  (r"saffierglas|saffierkristal", "Sapphire crystal"), (r"wijzerplaat", "Dial"), (r"datum", "Date"), (r"maanfase", "Moonphase"), (r"tijdzone", "GMT"), (r"chronograaf", "Chronograph"),
 ],
 "sv": [
  (r"diameter", _D), (r"tjocklek", "Thickness"), (r"höjd", "Height"), (r"rembredd|bandbredd|bygelbredd", "Lug width"),
  (r"vattentät(?:het)?|vattenavvisande", "Water resistance"), (r"boettmaterial|fodermaterial|material", "Case material"), (r"boett", "Case"),
  (r"urverk|verk|kaliber", "Movement"), (r"gångreserv", "Power reserve"), (r"automatiskt|automatisk", "Automatic"), (r"manuell(?:t)? uppdrag(?:ning)?|handuppdragning", "Hand-wound"), (r"kvarts", "Quartz"),
  (r"rostfritt stål|stål", "Stainless steel"), (r"brons", "Bronze"), (r"keramik", "Ceramic"), (r"safirglas", "Sapphire crystal"), (r"urtavla", "Dial"), (r"datum", "Date"), (r"månfas", "Moonphase"), (r"tidszon", "GMT"),
 ],
 "da": [
  (r"diameter", _D), (r"tykkelse", "Thickness"), (r"højde|høyde", "Height"), (r"rem(?:me)?bredde|stropbredde|båndbredde", "Lug width"),
  (r"vandtæt(?:hed)?|vanntett", "Water resistance"), (r"kassemateriale|kassematerialet|materiale", "Case material"), (r"kasse", "Case"),
  (r"urværk|urverk|værk", "Movement"), (r"gangreserve", "Power reserve"), (r"automatisk", "Automatic"), (r"håndoptræk|manuel(?:t)?|håndtrekk", "Hand-wound"), (r"kvarts", "Quartz"),
  (r"rustfrit stål|rustfritt stål|stål", "Stainless steel"), (r"bronze", "Bronze"), (r"keramik", "Ceramic"), (r"safirglas", "Sapphire crystal"), (r"urskive|skive", "Dial"), (r"dato", "Date"), (r"månefase", "Moonphase"), (r"tidszone", "GMT"),
 ],
 "pl": [
  (r"średnica(?: koperty)?", _D), (r"grubość", "Thickness"), (r"wysokość", "Height"), (r"szerokość (?:paska|uszu|ucha|przy uszach)", "Lug width"),
  (r"wodoszczelność|wodoodporność", "Water resistance"), (r"materiał koperty|materiał", "Case material"), (r"koperta", "Case"),
  (r"mechanizm|kaliber", "Movement"), (r"rezerwa chodu", "Power reserve"), (r"automatyczny", "Automatic"), (r"naciąg ręczny|ręczny", "Hand-wound"), (r"kwarcowy|kwarc", "Quartz"),
  (r"stal nierdzewna|stal", "Stainless steel"), (r"tytan", "Titanium"), (r"brąz", "Bronze"), (r"ceramika", "Ceramic"), (r"szkło szafirowe|szkiełko szafirowe|szafir", "Sapphire crystal"), (r"tarcza", "Dial"),
  (r"faza księżyca", "Moonphase"), (r"strefa czasowa", "GMT"), (r"chronograf", "Chronograph"), (r"data", "Date"),
 ],
 "cs": [
  (r"průměr", _D), (r"tloušťka", "Thickness"), (r"výška", "Height"), (r"šířka (?:řemínku|ouška|ušek)", "Lug width"),
  (r"vodotěsnost|voděodolnost", "Water resistance"), (r"materiál pouzdra|materiál", "Case material"), (r"pouzdro", "Case"),
  (r"strojek|kalibr", "Movement"), (r"rezerva chodu", "Power reserve"), (r"automatický", "Automatic"), (r"ruční (?:natahování|strojek)", "Hand-wound"), (r"křemenný", "Quartz"),
  (r"nerezová ocel|ocel", "Stainless steel"), (r"titan", "Titanium"), (r"bronz", "Bronze"), (r"keramika", "Ceramic"), (r"safírové sklo", "Sapphire crystal"), (r"ciferník", "Dial"),
  (r"fáze měsíce", "Moonphase"), (r"časové pásmo", "GMT"), (r"chronograf", "Chronograph"), (r"datum", "Date"),
 ],
 "tr": [
  (r"çap", _D), (r"kalınlık", "Thickness"), (r"yükseklik", "Height"), (r"kordon genişliği|askı genişliği", "Lug width"),
  (r"su geçirmezlik|suya dayanıklılık|su direnci", "Water resistance"), (r"kasa malzemesi", "Case material"), (r"kasa", "Case"),
  (r"mekanizma|kalibre|hareket", "Movement"), (r"güç rezervi", "Power reserve"), (r"otomatik", "Automatic"), (r"manuel kurmalı|elle kurmalı", "Hand-wound"), (r"kuvars", "Quartz"),
  (r"paslanmaz çelik|çelik", "Stainless steel"), (r"titanyum", "Titanium"), (r"bronz", "Bronze"), (r"seramik", "Ceramic"), (r"safir cam", "Sapphire crystal"), (r"kadran", "Dial"),
  (r"ay fazı", "Moonphase"), (r"saat dilimi", "GMT"), (r"kronograf", "Chronograph"), (r"tarih", "Date"),
 ],
 "ru": [
  (r"диаметр", _D), (r"толщина", "Thickness"), (r"высота", "Height"), (r"ширина (?:ремешка|ушек)", "Lug width"),
  (r"водонепроницаемость|водозащита", "Water resistance"), (r"материал корпуса|материал", "Case material"), (r"корпус", "Case"),
  (r"механизм|калибр", "Movement"), (r"запас хода", "Power reserve"), (r"автоматический|автоподзавод", "Automatic"), (r"ручной завод|механический с ручным заводом", "Hand-wound"), (r"кварцевый|кварц", "Quartz"),
  (r"нержавеющая сталь|сталь", "Stainless steel"), (r"титан", "Titanium"), (r"бронза", "Bronze"), (r"керамика", "Ceramic"), (r"сапфировое стекло", "Sapphire crystal"), (r"циферблат", "Dial"),
  (r"хронограф", "Chronograph"), (r"дата", "Date"),
 ],
 "ja": [
  (r"直径|ケース径|ケースサイズ", _D), (r"厚さ|ケース厚|厚み", "Thickness"), (r"ラグ幅|ベルト幅|バンド幅|lug幅", "Lug width"), (r"防水性能|防水", "Water resistance"),
  (r"ケース素材|ケース材質|素材|材質", "Case material"), (r"ムーブメント|キャリバー|機械", "Movement"), (r"パワーリザーブ", "Power reserve"),
  (r"自動巻き|自動巻", "Automatic"), (r"手巻き|手巻", "Hand-wound"), (r"クォーツ|クオーツ", "Quartz"), (r"ステンレススチール|ステンレス", "Stainless steel"), (r"チタン", "Titanium"),
  (r"ブロンズ", "Bronze"), (r"セラミック", "Ceramic"), (r"サファイア", "Sapphire crystal"), (r"日付|デイト", "Date"), (r"クロノグラフ", "Chronograph"),
 ],
 "zh": [
  (r"表径|直径", _D), (r"厚度", "Thickness"), (r"表带宽度|带宽|耳宽|表耳宽度", "Lug width"), (r"防水深度|防水", "Water resistance"),
  (r"表壳材质|表壳材料|材质", "Case material"), (r"机芯", "Movement"), (r"动力储存|动储", "Power reserve"),
  (r"自动上链|自动机械|自动", "Automatic"), (r"手动上链|手动", "Hand-wound"), (r"石英", "Quartz"), (r"不锈钢", "Stainless steel"), (r"钛", "Titanium"),
  (r"青铜", "Bronze"), (r"陶瓷", "Ceramic"), (r"蓝宝石", "Sapphire crystal"), (r"日期", "Date"), (r"计时", "Chronograph"),
 ],
}
# Water resistance printed as pressure in the page's own words: "10気圧" -> "10 bar"
_PRESSURE = [(re.compile(r"(\d{1,3})\s*気圧"), r"\1 bar")]

# Words that tell a language apart from English: common function words plus the labels above. Latin-script languages are
# counted as whole words; Japanese, Chinese and Russian by their script.
MARKERS = {
 "en": r"the|and|with|water resistance|diameter|thickness|case|movement|automatic|stainless steel|strap|dial|lug width|power reserve|sapphire",
 "de": r"der|die|das|und|mit|ist|nicht|für|durchmesser|gehäuse|höhe|werk|uhrwerk|wasserdicht\w*|edelstahl|zifferblatt|gangreserve|armband|saphirglas|anst(?:oß|oss)\w*",
 "fr": r"les|des|avec|est|pour|diamètre|boîtier|mouvement|étanch\w*|acier|cadran|bracelet|épaisseur|réserve de marche|verre saphir",
 "it": r"gli|della|dei|per|è|diametro|cassa|movimento|impermeabil\w*|acciaio|quadrante|cinturino|spessore|riserva di carica",
 "es": r"los|las|del|para|diámetro|caja|movimiento|resistencia al agua|acero|esfera|correa|grosor|espesor|reserva de marcha",
 "pt": r"com|para|não|diâmetro|caixa|movimento|resistência à água|aço|mostrador|pulseira|espessura|reserva de marcha",
 "nl": r"het|een|van|met|voor|diameter|kast|uurwerk|waterdicht\w*|staal|wijzerplaat|horlogeband|hoogte|gangreserve",
 "sv": r"och|med|är|för|inte|boett|urverk|vattentät\w*|stål|urtavla|armband|tjocklek|höjd|gångreserv",
 "da": r"og|med|til|ikke|kasse|urværk|vandtæt\w*|stål|urskive|rem|tykkelse|højde|gangreserve",
 "pl": r"jest|dla|nie|średnica|koperta|mechanizm|wodoszczelność|stal|tarcza|pasek|grubość|rezerwa chodu",
 "cs": r"je|ale|není|průměr|pouzdro|strojek|vodotěsnost|ocel|ciferník|řemínek|tloušťka|rezerva chodu",
 "tr": r"ile|için|bir|çap|kasa|mekanizma|su geçirmezlik|çelik|kadran|kordon|kalınlık|güç rezervi",
}
_SCRIPT = {"ja": re.compile(r"[぀-ヿ]"), "zh": re.compile(r"[一-鿿]"), "ru": re.compile(r"[Ѐ-ӿ]")}
_MARKER_RX = {k: re.compile(r"(?<![^\W\d_])(?:%s)(?![^\W\d_])" % v, re.I) for k, v in MARKERS.items()}
_TERM_RX = {}

def _rx(lang):
    if lang not in _TERM_RX:
        latin = lang not in ("ja", "zh")
        parts = [(re.compile((r"(?<![^\W\d_])" if latin else "") + r"(?:%s)" % p + (r"(?![^\W\d_])" if latin else ""), re.I), en) for p, en in TERMS[lang]]
        _TERM_RX[lang] = parts
    return _TERM_RX[lang]

def detect(text):
    """'en' unless the text is clearly in one of the other languages."""
    t = (text or "")[:6000]
    if not t.strip(): return "en"
    for lang, rx in _SCRIPT.items():
        n = len(rx.findall(t))
        if n >= 6 and n >= len(t) * 0.04: return lang
    counts = {k: len(rx.findall(t)) for k, rx in _MARKER_RX.items()}
    en = counts.pop("en")
    best = max(counts, key=counts.get)
    return best if counts[best] >= 3 and counts[best] > en * 1.3 else "en"

# Measurement labels that are never English words: translated even when the page as a whole reads as English
# (an English menu around a German spec table: "Maße: Durchmesser 42 mm, Höhe 13,6 mm").
_SAFE_EN = {"Diameter", "Height", "Thickness", "Lug width", "Lug to lug", "Water resistance"}
_SAFE_SKIP = {"diameter", "altura", "hoogte"}   # English already, or too common in English text
def _safe_rules():
    out = []
    for code, rules in TERMS.items():
        if code in ("ja", "zh"): continue
        for pat, en in rules:
            if en in _SAFE_EN and pat not in _SAFE_SKIP:
                out.append((re.compile(r"(?<![^\W\d_])(?:%s)(?![^\W\d_])" % pat, re.I), en))
    return out
_SAFE = None

def to_english(text, lang=None):
    """Spec labels and common values rewritten in English; numbers and everything else are left as they are."""
    global _SAFE
    if not text: return text
    lang = lang or detect(text)
    if lang == "en" or lang not in TERMS:
        if _SAFE is None: _SAFE = _safe_rules()
        out = text
        for rx, en in _SAFE: out = rx.sub(en, out)
        return out
    out = text
    for rx, en in _rx(lang):
        out = rx.sub(en, out)
    for rx, rep in _PRESSURE: out = rx.sub(rep, out)
    return out

# ---------------------------------------------------------------------------------------------- the English page
_ALT = re.compile(r"<link\b[^>]*>", re.I)
def _attr(tag, name):
    m = re.search(r"\b%s\s*=\s*(?:\"([^\"]*)\"|'([^']*)')" % name, tag, re.I)
    return (m.group(1) or m.group(2)) if m else None

def english_alternates(html, url):
    """URLs the page itself names as its English version, best first (en-US, en, other en-*)."""
    found = []
    for tag in _ALT.findall(html or ""):
        if (_attr(tag, "rel") or "").lower() != "alternate": continue
        hl, href = (_attr(tag, "hreflang") or "").lower().replace("_", "-"), _attr(tag, "href")
        if href and (hl == "en" or hl.startswith("en-")):
            found.append((0 if hl == "en-us" else 1 if hl == "en" else 2, urljoin(url, href.replace("&amp;", "&"))))
    return [u for _, u in sorted(found, key=lambda x: x[0])]

_LOCALE = re.compile(r"/(?:de|fr|it|es|pt|nl|sv|da|nb|no|pl|cs|tr|ru|ja|zh)(?:[-_][a-z]{2})?(?=/)", re.I)
def locale_swaps(url):
    """Plain guesses for the English address when the page names none: /de/ -> /en/, ?lang=de -> ?lang=en."""
    out = []
    if _LOCALE.search(urlparse(url).path):
        out.append(_LOCALE.sub("/en", url, count=1))
    if re.search(r"[?&](?:lang|language|locale)=(?!en\b)[a-z]{2}", url, re.I):
        out.append(re.sub(r"([?&](?:lang|language|locale)=)[a-z]{2}(?:[-_][A-Za-z]{2})?", r"\1en", url, count=1, flags=re.I))
    return [u for u in out if u != url]

def page_text(html):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "template"]): tag.decompose()
    return soup.get_text("\n")

def page_language(html):
    m = re.search(r"<html\b[^>]*\blang\s*=\s*[\"']?([A-Za-z]{2})", html or "", re.I)
    declared = m.group(1).lower() if m else None
    guess = detect(page_text(html))
    return guess if guess != "en" or declared in (None, "en") else declared   # the text decides; the tag only breaks ties

def english_page(url, html, fetch, max_tries=3):
    """(english_html, english_url) for a page that is not in English, or None.
    `fetch(url)` returns the page text (or raises). Returns None when the page is already English or no English
    version can be found and verified (a fetched page must really read as English)."""
    if page_language(html) == "en": return None
    tries = (english_alternates(html, url) + locale_swaps(url))[:max_tries]
    for u in tries:
        try: h = fetch(u)
        except Exception: continue
        if h and page_language(h) == "en": return h, u
    return None
