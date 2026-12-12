import re, json, random
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
import scraper as S
from build_site import load_watches
W=load_watches()
by={}
for w in W:
    if (w.get('currency') or 'USD').upper()!='USD' and '/products/' in (w.get('url') or '') and w.get('price') and w.get('available'):
        by.setdefault(w['brand'],w)
def one(item):
    b,w=item
    u=urlparse(w['url']); base=f"{u.scheme}://{u.netloc}"
    out={'b':b,'cur':w['currency'],'had':w['price']}
    try:
        out['cart']=S.get(base+'/cart.js').json().get('currency')
        p=S.get(w['url'].split('?')[0]+'.js').json(); out['js']=p['price']/100
        h=S.get(w['url']).text
        m=re.search(r'og:price:currency"\s*content="(\w+)"',h); out['ogc']=m and m.group(1)
        m=re.search(r'og:price:amount"\s*content="([^"]+)"',h); out['oga']=m and m.group(1)
    except Exception as e: out['err']=str(e)[:80]
    return out
with ThreadPoolExecutor(16) as ex:
    for o in ex.map(one, by.items()): print('CUR',json.dumps(o))
sm=S.get('https://www.squale.ch/sitemap.xml').text
locs=[l for l in re.findall(r'<loc>([^<]+)</loc>',sm) if '/en/' in l]
print('SQN',len(locs))
for i in range(0,len(locs),8): print('SQL',' '.join(l.split('/en/')[1] for l in locs[i:i+8]))
for slug in [l for l in locs if re.search(r'1521-|sub-?39-|matic-[a-z]',l.split('/en/')[1])][:3]:
    h=S.get(slug).text
    print('SQPAGE',slug); print('\n'.join(S.page_lines(h))[:5000]); print('LD',re.findall(r'<script type="application/ld\+json">(.{0,900})',h,re.S)[:2]); print('OG',re.findall(r'<meta[^>]+property="(?:og|product):[^>]+>',h)[:8])
