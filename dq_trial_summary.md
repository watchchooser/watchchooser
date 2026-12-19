## API trial: claude-haiku-5-5
checked 30, failed to fetch/parse 0, input tokens 63,079, output tokens 24,592
cost so far $0.0186
per check $0.0006; projected per month at 25/50/100 a day: $0 / $1 / $2

| kind | verdict | fields |
|---|---|---|
| random | match | 86 |
| random | mismatch | 8 |
| random | not_on_page | 9 |
| random | unclear | 6 |
| targeted | match | 52 |
| targeted | mismatch | 8 |
| targeted | not_on_page | 12 |
| targeted | unclear | 2 |

errors:

mismatches (to hand-check):
- [random] Nixon | Patrol Leather - Black / Silver / Black | comps: stored ['Chronograph'] vs page '3-hand time display; no chronograph' | https://www.nixon.com/products/patrol-leather-black-silver-black
- [random] Oris | Regulateur “Der Meistertaucher” | size: stored 25.6 vs page '43.50 mm' | https://www.oris.ch/en-US/product/watch/aquis/regulateur-der-meistertaucher/01-749-7734-7154-Set
- [random] Bamford of London | GMT Steel - Glacier | price: stored 1576.0 vs page '£1,450.00' | https://bamfordlondon.com/products/sunburst-glacier-gmt
- [random] Kobold | Phantom Chronograph | mat: stored 'Titanium' vs page 'surgical-grade (316L) stainless steel' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] Kobold | Phantom Chronograph | wr: stored 0 vs page '30 atmospheres (300 meters/1,000 feet)' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] Akrone | C-02 Tactik Evo Noctis | comps: stored ['Chronograph', 'Date', 'World time'] vs page 'Date (guichet à 3 h) only; no chronograp' | https://akrone.fr/products/c-02-tactik-evo-noctis
- [random] ArtyA | Golden skull | comps: stored ['Chronograph', 'Tourbillon'] vs page 'Hours, minutes, seconds' | https://www.artya.com/product-page/golden-skull
- [random] Breguet | Classique Tourbillon Messidor 5335 5335BR/42/9W6 | thick: stored 7.0 vs page '9.7 mm' | https://www.breguet.com/en/watches/classique/classique-tourbillon-messidor-5335/5335br429w6
- [targeted] Nixon | Sentry Stainless Steel - Matte Black / Gold | comps: stored ['Chronograph', 'Date', 'Day'] vs page '3-hand with day and date complications' | https://www.nixon.com/products/sentry-stainless-steel-matte-black-gold
- [targeted] Charlie Paris Watches | INITIAL 36 - Ajourée - Doré rose | price: stored 695.0 vs page '485 €' | https://charlie-paris.com/products/initial-36-ajouree-dore-rose
- [targeted] Charlie Paris Watches | INITIAL 36 - Ajourée - Doré rose | comps: stored ['Chronograph', 'Date', 'GMT', 'Moonphase'] vs page 'Hours, minutes, seconds only' | https://charlie-paris.com/products/initial-36-ajouree-dore-rose
- [targeted] Magrette | Moana Pacific Waterman | mat: stored 'Titanium' vs page '316L Stainless Steel & PVD' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] Magrette | Moana Pacific Waterman | comps: stored ['Chronograph', 'GMT'] vs page 'Hour, minute and sweeping second hands' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] Davosa | Argonautic Lumis BS | lug: stored 20.0 vs page '22.0' | https://www.davosa.com/products/argonautic-lumis-bs-16152910
- [targeted] Davosa | Argonautic Lumis BS | comps: stored ['Chronograph', 'Date', 'Day', 'GMT'] vs page 'Stunden, Minuten, Sekunden, Datum, Datum' | https://www.davosa.com/products/argonautic-lumis-bs-16152910
- [targeted] BOTTA Design | BOTTA Powerbank mit 8.000 mAh | mat: stored 'Titanium' vs page 'Aluminium' | https://www.botta-design.de/products/botta-powerbank

## API trial: claude-sonnet-5-5
checked 29, failed to fetch/parse 1, input tokens 61,915, output tokens 12,890
cost so far $0.2527
per check $0.0087; projected per month at 25/50/100 a day: $7 / $13 / $26

| kind | verdict | fields |
|---|---|---|
| random | match | 82 |
| random | mismatch | 7 |
| random | not_on_page | 7 |
| random | unclear | 5 |
| targeted | match | 53 |
| targeted | mismatch | 7 |
| targeted | not_on_page | 13 |
| targeted | unclear | 1 |

errors:
- 1x JSONDecodeError: Extra data: line N column N (char N)

mismatches (to hand-check):
- [random] Nixon | Patrol Leather - Black / Silver / Black | comps: stored ['Chronograph'] vs page '3-hand (no chronograph mentioned)' | https://www.nixon.com/products/patrol-leather-black-silver-black
- [random] Oris | Regulateur “Der Meistertaucher” | size: stored 25.6 vs page '43.50 mm' | https://www.oris.ch/en-US/product/watch/aquis/regulateur-der-meistertaucher/01-749-7734-7154-Set
- [random] Bamford of London | GMT Steel - Glacier | price: stored 1576.0 vs page '£1,450.00' | https://bamfordlondon.com/products/sunburst-glacier-gmt
- [random] Kobold | Phantom Chronograph | mat: stored 'Titanium' vs page '316L stainless steel' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] Kobold | Phantom Chronograph | wr: stored 0 vs page '300 meters' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] ArtyA | Golden skull | comps: stored ['Chronograph', 'Tourbillon'] vs page 'Hours, minutes, seconds' | https://www.artya.com/product-page/golden-skull
- [random] Breguet | Classique Tourbillon Messidor 5335 5335BR/42/9W6 | thick: stored 7.0 vs page '9.7 mm' | https://www.breguet.com/en/watches/classique/classique-tourbillon-messidor-5335/5335br429w6
- [targeted] Charlie Paris Watches | INITIAL 36 - Ajourée - Doré rose | price: stored 695.0 vs page '485 €' | https://charlie-paris.com/products/initial-36-ajouree-dore-rose
- [targeted] Charlie Paris Watches | INITIAL 36 - Ajourée - Doré rose | comps: stored ['Chronograph', 'Date', 'GMT', 'Moonphase'] vs page 'Hours, minutes, seconds, skeleton displa' | https://charlie-paris.com/products/initial-36-ajouree-dore-rose
- [targeted] Magrette | Moana Pacific Waterman | mat: stored 'Titanium' vs page '316L Stainless Steel & PVD' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] Magrette | Moana Pacific Waterman | comps: stored ['Chronograph', 'GMT'] vs page 'Hour, minute and sweeping second hands' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] Davosa | Argonautic Lumis BS | lug: stored 20.0 vs page '22.0 mm' | https://www.davosa.com/products/argonautic-lumis-bs-16152910
- [targeted] Davosa | Argonautic Lumis BS | comps: stored ['Chronograph', 'Date', 'Day', 'GMT'] vs page 'Hours, minutes, seconds, date, quick-set' | https://www.davosa.com/products/argonautic-lumis-bs-16152910
- [targeted] BOTTA Design | BOTTA Powerbank mit 8.000 mAh | mat: stored 'Titanium' vs page 'Aluminium (black aluminium housing)' | https://www.botta-design.de/products/botta-powerbank

