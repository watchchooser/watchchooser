## API trial: claude-haiku-5-5
checked 17, failed to fetch/parse 13, input tokens 30,109, output tokens 9,274
cost so far $0.0076
per check $0.0004; projected per month at 25/50/100 a day: $0 / $1 / $1

| kind | verdict | fields |
|---|---|---|
| random | match | 16 |
| random | mismatch | 1 |
| random | not_on_page | 5 |
| targeted | match | 15 |
| targeted | not_on_page | 17 |
| targeted | unclear | 2 |

errors:
- 13x JSONDecodeError: Expecting ',' delimiter: line N column N (char N)

mismatches (to hand-check):
- [random] ArtyA | Golden skull | comps: stored ['Chronograph', 'Tourbillon'] vs page 'Hours, minutes, seconds' | https://www.artya.com/product-page/golden-skull

## API trial: claude-sonnet-5-5
checked 23, failed to fetch/parse 7, input tokens 43,897, output tokens 8,649
cost so far $0.1743
per check $0.0076; projected per month at 25/50/100 a day: $6 / $11 / $23

| kind | verdict | fields |
|---|---|---|
| random | match | 60 |
| random | mismatch | 5 |
| random | not_on_page | 7 |
| random | unclear | 2 |
| targeted | match | 34 |
| targeted | mismatch | 3 |
| targeted | not_on_page | 11 |
| targeted | unclear | 2 |

errors:
- 7x JSONDecodeError: Expecting ',' delimiter: line N column N (char N)

mismatches (to hand-check):
- [random] Bamford of London | GMT Steel - Glacier | price: stored 1576.0 vs page '£1,450.00' | https://bamfordlondon.com/products/sunburst-glacier-gmt
- [random] Kobold | Phantom Chronograph | mat: stored 'Titanium' vs page '316L stainless steel' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] Kobold | Phantom Chronograph | wr: stored 0 vs page '300 meters' | https://koboldwatch.com/products/phantom-chronograph-i
- [random] ArtyA | Golden skull | comps: stored ['Chronograph', 'Tourbillon'] vs page 'Hours, minutes, seconds' | https://www.artya.com/product-page/golden-skull
- [random] Breguet | Classique Tourbillon Messidor 5335 5335BR/42/9W6 | thick: stored 7.0 vs page '9.7 mm' | https://www.breguet.com/en/watches/classique/classique-tourbillon-messidor-5335/5335br429w6
- [targeted] Magrette | Moana Pacific Waterman | mat: stored 'Titanium' vs page '316L Stainless Steel & PVD' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] Magrette | Moana Pacific Waterman | comps: stored ['Chronograph', 'GMT'] vs page 'Hour, minute and sweeping second hands' | https://magrette.com/shop/moana-pacific-waterman
- [targeted] BOTTA Design | BOTTA Powerbank mit 8.000 mAh | mat: stored 'Titanium' vs page 'Aluminium (black)' | https://www.botta-design.de/products/botta-powerbank

