## AI review

Spent $1.41 (cap $3.00); stages: held, issues, scan, pages, noprice

| stage | model | input tokens | output tokens | cost |
|---|---|---|---|---|
| held | claude-haiku-5-5 | 838,129 | 249,777 | $0.209 |
| issues | claude-haiku-5-5 | 54,872 | 57,835 | $0.034 |
| noprice | claude-haiku-5-5 | 118,433 | 4,170 | $0.014 |
| pages | claude-haiku-5-5 | 270,354 | 73,964 | $0.064 |
| pages_openai | gpt-6.1-terra | 29,645 | 4,444 | $0.052 |
| pages_strong | claude-sonnet-5-5 | 58,766 | 6,971 | $0.187 |
| scan | claude-haiku-5-5 | 4,039,732 | 883,901 | $0.846 |

### Held listings: 4,510 judged; 4,012 settled with high confidence (171 to publish, 3841 to remove); the rest need you

| held because | remove | publish | unsure |
|---|---|---|---|
| Not a watch | 4029 | 59 | 108 |
| Pre-owned, refurbished or sample listing | 1 | 134 | 3 |
| No specs and no price | 7 | 66 | 10 |
| No specs and no photo | 12 | 12 | 5 |
| Bundle of several watches | 4 | 17 | 2 |
| Not a catalogue watch | 8 | 5 | 3 |
| Mystery box listing | 1 | 5 | 2 |
| Price 20 CAD | 3 | 0 | 0 |
| Price 14 USD | 2 | 0 | 0 |
| Price 10 GBP | 1 | 1 | 0 |
| Price 12 USD | 2 | 0 | 0 |
| Price 12.66 USD | 1 | 0 | 0 |

### Audit issues: 240 judged

| check | false alarm | real | unsure | needs the page |
|---|---|---|---|---|
| coverage | 22 | 10 | 34 | 43 |
| label | 0 | 2 | 0 | 1 |
| movement | 1 | 0 | 3 | 3 |
| price | 50 | 33 | 25 | 49 |
| size | 0 | 1 | 2 | 3 |
| split | 7 | 9 | 22 | 28 |
| template | 0 | 0 | 4 | 4 |
| variants | 14 | 1 | 0 | 1 |

### Whole-catalogue scan: 2059 watches flagged (1085 high confidence)

| problem field | flagged |
|---|---|
| name | 1427 |
| mat | 287 |
| mov | 122 |
| mov_model | 74 |
| wr | 47 |
| size | 38 |
| comps | 17 |
| l2l | 16 |
| mov/mov_model | 11 |
| lug | 8 |

### Brands with no price: 64 checked (one watch each)

- price IS shown on the maker's page (scraper fault, fix): 30
- not shown (price on request or none): 32
- unclear or unreadable: 2

- fault: Dekla (60 watches), page shows '630,00€ ohne MwSt. / 529,41€ zzgl. Versa'
- fault: Maurice Lacroix (45 watches), page shows '1,175.00 USD'
- fault: Worden Watch Studio (34 watches), page shows '$ 1,200 CAD'
- fault: Outline (33 watches), page shows '¥19,800'
- fault: Towson Watch Co (33 watches), page shows '$9,500'
- fault: Tourby Watches (22 watches), page shows '2,075.00 Euro (NET excluded VAT)'
- fault: Rolf Cremer (21 watches), page shows '179,- EUR'
- fault: Kudoke (14 watches), page shows 'Base price from 8,641 EUR excl. VAT/ dut'
- fault: De Guzman & Co. (12 watches), page shows 'PHP 15,888.00 (SRP: PHP 18,888.00)'
- fault: Nauticfish (11 watches), page shows 'Preis ab 1.150,00 €'
- fault: Buser Freres (10 watches), page shows '950.00€'
- fault: Jean Marcel (10 watches), page shows '999,00 €'
- fault: POLPORA (6 watches), page shows '9490 PLN'
- fault: Otsuka Lotec (5 watches), page shows '税込価格：1,089,000円 / Price: JPY 1,089,000 ('
- fault: Riskers (5 watches), page shows '$ 769 incl. VAT USD (struck-through $ 1 '
- fault: Defakto (4 watches), page shows '1.487,50 EUR (incl. VAT); 1.250,00 EUR ('
- fault: Double-Ve (4 watches), page shows 'CHF. 790.–'
- fault: Tsikolia (3 watches), page shows '670.00 $'
- fault: A-13A (3 watches), page shows '710€ net (Rest of the World); 866,20€ ne'
- fault: Vultura (2 watches), page shows '249,90 €'
- fault: Levenaig (2 watches), page shows '31,950 SEK'
- fault: LOTH Watches (1 watches), page shows '6498 SGD (40% deposit)'
- fault: Autran & Viala (1 watches), page shows '€680.00 incl. VAT'
- fault: Barrelhand (1 watches), page shows '30,000 USD'
- fault: Paradisi Watches (1 watches), page shows '3400€ (Titanium Grade 23); 3300€ (Bronze'
- fault: Christopher Ward (1 watches), page shows '$3,095.00'
- fault: Primitive Haus (1 watches), page shows '$329'
- fault: Aurelia Horology (1 watches), page shows '5500.00 EUR excl. VAT'
- fault: Boschett Timepieces (1 watches), page shows '$ 750 (Cave Dweller); $ 395 (Legacy)'
- fault: Takano (1 watches), page shows 'JPY 880,000'

### Page checks: 119 watches; 12 with a mismatch; 11 confirmed by both Claude models; second opinion from gpt-6.1-terra on 15 fields: 12 agree, 3 disagree

- Piaget | Piaget | size: stored 29.9 vs page '42 mm'
- DriftElement | Bestseller Bundle | price: stored 105.0 vs page '€95,00'
- Piaget | Piaget | size: stored 29.9 vs page '42 mm'
- Adina Watches | Adina | mat: stored 'Ceramic' vs page 'Stainless steel (316L) case with Cerakote finish'
- Adina Watches | Adina | mat: stored 'Ceramic' vs page 'Stainless steel (316L) case with Cerakote finish'
- Adina Watches | Adina | mat: stored 'Ceramic' vs page '316L stainless steel (Cerakote ceramic-based coating)'
- Yema | Superman Bronze CMM.10 Limited Edition | mat: stored 'Stainless steel' vs page 'Bronze', comps: stored ['Date'] vs page 'Hours, minutes, seconds'
- Tandorio | Cusn8 Bronze Willard Captain | price: stored 17.2 vs page '$185.20 USD (sale), regular $207.27', mat: stored 'Titanium' vs page 'CUSN8 Solid Bronze'
- Tandorio | CUSN8 Solid Bronze Turtle | mat: stored 'Titanium' vs page 'CUSN8 Solid Bronze'
- Tandorio | 41mm NH36A Black Dial 200M dive | wr: stored 100 vs page '200m'
- Outline | コンプレダイバー1960｜Divers1960｜完売しました | thick: stored 12.0 vs page '12.7mm', mov: stored 'Quartz' vs page '自動巻き (automatic)'

4,420 proposals come with a one-click Accept in /admin/ai.

3 page checks failed (blocked or script-only pages).

Nothing was changed. Proposals are in the workflow artifact (14 days).
6,858 proposals delivered to /admin/ai.
