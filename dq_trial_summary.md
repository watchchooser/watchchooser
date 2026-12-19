## API trial: claude-haiku-5-5
checked 58, failed to fetch/parse 2, input tokens 142,364, output tokens 44,186
cost so far $0.0363
per check $0.0006; projected per month at 25/50/100 a day: $0 / $1 / $2

| kind | verdict | fields |
|---|---|---|
| random | match | 162 |
| random | mismatch | 14 |
| random | not_on_page | 14 |
| random | unclear | 8 |
| residual_comps | match | 81 |
| residual_comps | mismatch | 11 |
| residual_comps | not_on_page | 15 |
| residual_comps | unclear | 5 |
| targeted | match | 34 |
| targeted | mismatch | 2 |
| targeted | not_on_page | 3 |
| targeted | unclear | 2 |

errors:
- 2x ValueError: page text too short (JS page or blocked)

mismatches (to hand-check):
- [random] Peacock Watches | HAIYI Tourbillon Watch Diver [Limited Edition] | mov_model: stored 'Peacock' vs page 'PAX9610B' | https://peacockwatches.com/products/peacock-haiyi-tourbillon-watch-diver
- [random] Lamberti Orologiai | Ref. 10125 GIANO | mov: stored 'Automatic' vs page 'manual winding (carica manuale)' | https://lamberti-orologiai.com/products/lamberti-orologiai-ref-10125-giano
- [random] Mr Jones Watches | Smiths for JW Benson (1955) | mov: stored 'Quartz' vs page 'mechanical (balance spring, Breguet over' | https://mrjoneswatches.com/products/smiths-for-jw-benson
- [random] Nixon | Time Teller - Light Gunmetal / Dusty Blue | lug: stored 18.0 vs page '20mm' | https://www.nixon.com/products/time-teller-light-gunmetal-dusty-blue
- [random] Makydo | Deep Black 38 | price: stored 383.0 vs page '£299.00' | https://www.makydo.com/products/deep-black-38
- [random] Elka Watch Co | D03-0901 | size: stored 36.0 vs page '40.8 mm' | https://www.elkawatch.ch/watches-straps/elka-d03-0901
- [random] Mathey-Tissot | Bolton II H121CHARN | price: stored 526.0 vs page 'CHF 449.00' | https://matheytissot.com/products/bolton-ii-h121charn
- [random] Aquacy | 1769 Hei Matau Men's Automatic 300M Black Dive Watch 1769.B.B.S | wr: stored 500 vs page '300M/1000 FT' | https://aquacywatch.com/products/black-dive-watches-under-500
- [random] Galvin Watch Company | Suvi Special Edition | price: stored 686.0 vs page '$1,049.00' | https://galvinwatchcompany.com.au/products/suvi-special-edition
- [random] Balticus Watches | Moonfish | price: stored 838.0 vs page '4.193,00 zł (sale price); 5.990,00 zł (r' | https://balticus-watches.com/products/balticus-moonfish-blt-btmfgre-grey-limited-edition
- [random] Balticus Watches | Moonfish | comps: stored ['Date'] vs page 'Date and stop-second (two complications)' | https://balticus-watches.com/products/balticus-moonfish-blt-btmfgre-grey-limited-edition
- [random] Vero Watch Company | SW-Q Silver Falls Sunburst | mov: stored 'Solar' vs page 'Swiss-Made Ronda 763 Movement (quartz, b' | https://vero-watch.com/products/sw-q-sunburst
- [random] Venezianico | Nereide Avventurina Nera - 3121550C | mov_model: stored 'Soprod M100)' vs page 'Cal. V3250 (base: Soprod M100)' | https://www.venezianico.com/products/nereide-avventurina-nera-3121550
- [random] Venezianico | Nereide Avventurina Nera - 3121550C | comps: stored ['Date'] vs page 'No date function' | https://www.venezianico.com/products/nereide-avventurina-nera-3121550
- [targeted] Outline | グレー＆ブラックダイバー｜GRAY＆BLACK DIVER｜¥70,400 | mov: stored 'Quartz' vs page '自動巻き（セイコーエプソン製 Cal.YN55A）' | https://outlinewatches.tokyo/collection/gybk-diver
- [targeted] MECEXP | Watch MS1002 | price: stored 1039.0 vs page '¥7,071.00 CNY' | https://mecexp.com/products/mecexp-watch-ms1002-green-steel
- [residual_comps] Isotope | Chronograph Moonshot Terra Maris | price: stored 200.0 vs page '£0.00' | https://isotopewatches.com/products/chronograph-moonshot-terra-maris
- [residual_comps] Omologato | Bathurst 1963 | price: stored 506.47 vs page '$504.45' | https://www.omologatowatches.com/bathurst
- [residual_comps] AVI-8 Watches | Hawker Hurricane Carey Dual Time Airfix Edition - Silver White | comps: stored ['Chronograph', 'Date', 'GMT'] vs page 'Dual Time' | https://avi-8.com/products/hawker-hurricane-carey-dual-time-airfix-edition-silver-white-av-4088-06
- [residual_comps] Mathey-Tissot | Lagoon H123CHPLN | price: stored 644.0 vs page 'CHF 549.00' | https://matheytissot.com/products/lagoon-h123chpln
- [residual_comps] Andersmann Watch Co | BRONZE ANN0933 | comps: stored ['Chronograph', 'Date'] vs page 'Hours, minutes, seconds, 42 hours power ' | https://www.andersmann.com/products/bronze-ann0933
- [residual_comps] Omologato | British Racing Green | price: stored 506.47 vs page '$504.45' | https://www.omologatowatches.com/british-racing-green
- [residual_comps] Omologato | British Racing Green | size: stored 39.0 vs page '42.5mm' | https://www.omologatowatches.com/british-racing-green
- [residual_comps] Whitby Watch Co. | Alpine Automatic Dark Side | mat: stored 'Ceramic' vs page '316 stainless steel with DLC coating' | https://whitbywatchco.com/products/alpine-automatic-dark-side
- [residual_comps] Whitby Watch Co. | Alpine Automatic Dark Side | comps: stored ['Chronograph'] vs page 'No chronograph; the chronograph is the e' | https://whitbywatchco.com/products/alpine-automatic-dark-side

