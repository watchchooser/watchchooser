import re, json
import scraper as S
from bs4 import BeautifulSoup
def g(u):
    try:
        r=S.get(u); return r
    except Exception as e:
        print('ERR',u,e); return None
b='https://www.agavus.us'
for p in ('/meta.json','/cart.js'):
    r=g(b+p); print('AGAVUS',p, r.text[:400] if r else None)
r=g(b+'/products.json?limit=250')
if r:
    for p in r.json()['products'][:60]:
        print('AP', p['handle'], p['title'][:60], [v['price'] for v in p['variants']][:4], p['product_type'], p['tags'][:8])
r=g(b+'/products/linea-edicion-limitada-44mm-sandalo-verde')
if r: print('APAGE', re.findall(r'(?:og:price:amount|og:price:currency)"[^>]*content="([^"]+)"',r.text), re.findall(r'"priceCurrency":\s*"(\w+)"',r.text)[:3], re.findall(r'"price":\s*"?([\d.]+)',r.text)[:5])
for u in ('https://www.voidwatches.com/products/archive-sond-green','https://www.voidwatches.com/products/pkg01-iris'):
    r=g(u)
    if r:
        s=BeautifulSoup(r.text,'html.parser')
        for el in s.find_all(string=re.compile(r'notify me|sold out|email me when|back in stock',re.I))[:25]:
            par=el.parent
            chain=[(x.name, ' '.join(x.get('class') or [])[:60], 'hidden' if x.has_attr('hidden') else '', (x.get('style') or '')[:40]) for x in [par,par.parent,par.parent.parent] if x]
            print('NOTIFY',u[-25:],repr(el.strip()[:80]),chain)
for u in ('https://www.squale.ch/robots.txt','https://www.squale.ch/sitemap.xml','https://www.squale.ch/en/squale-watches','https://www.squale.ch/en/squale-1521'):
    r=g(u)
    if not r: continue
    print('SQ',u,r.status_code,len(r.text))
    if u.endswith('txt'): print(r.text[:600])
    elif u.endswith('xml'):
        locs=re.findall(r'<loc>([^<]+)</loc>',r.text); print(len(locs), locs[:80])
    else:
        s=BeautifulSoup(r.text,'html.parser')
        links=sorted({a['href'] for a in s.select('.product-item a[href], .product-title a[href]')})
        print('links',len(links),links[:20], s.select('.pager a[href]')[:5])
        if links:
            from urllib.parse import urljoin
            d=g(urljoin(u,links[0]))
            if d:
                print('PAGE', links[0]); print('\n'.join(S.page_lines(d.text))[:3500]); print(re.findall(r'<script type="application/ld\+json">(.{0,900})',d.text,re.S)[:2])
