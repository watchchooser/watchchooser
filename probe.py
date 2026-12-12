import re, requests
import scraper as S
s = requests.Session(); s.headers['User-Agent'] = S.SESSION.headers.get('User-Agent') if hasattr(S,'SESSION') else 'Mozilla/5.0'
sm = s.get('https://www.squale.ch/sitemap.xml', timeout=30).text
locs = [l for l in re.findall(r'<loc>([^<]+)</loc>', sm) if '/en/' in l]
for path in ['2002-blue', 'matic-light-blue-leather', '1521-classic-bracelet'] :
    u = next((l for l in locs if l.endswith('/en/' + path)), None) or 'https://www.squale.ch/en/' + path
    h = s.get(u, timeout=30).text
    print('PAGE', u, len(h))
    txt = '\n'.join(S.page_lines(h)); i = txt.find('Add to'); j = txt.find('before Christmas')
    print(txt[-4000:] if len(txt) > 4000 else txt)
    print('LD', re.findall(r'<script type="application/ld\+json">(.{0,1200})', h, re.S)[:3])
    print('META', re.findall(r'<meta[^>]+(?:og:|product:|itemprop)[^>]+>', h)[:12])
    print('H1', re.findall(r'<h1[^>]*>(.*?)</h1>', h, re.S)[:3])
    print('PRICE', re.findall(r'.{120}(?:€|EUR|CHF|US\$|\$)\s?\d[\d.,]{2,}.{60}', h)[:6])
# listing pages may load products from an endpoint
h = s.get('https://www.squale.ch/en/1521-watches', timeout=30).text
print('JS', re.findall(r'(?:fetch|ajax|url)\s*[\(:]\s*["\']([^"\']+)["\']', h)[:20])
print('HREFS', sorted(set(re.findall(r'href="(/?en/[^"#?]+)"', h)))[:60])
