import re, json
import scraper as S, squale
sk = []
rs = squale.scrape('squale', 'Squale', 'https://www.squale.ch/en/home', 'images', sk, images=False, country='Switzerland')
print('N', len(rs), sk)
for r in rs: print('REC', json.dumps({k: r.get(k) for k in ('name','price','available','size','thick','mat','mov_model','image_url')}))
base = 'https://glattwatches.com'
for path in ['/', '/meta.json', '/cart.js', '/products.json?limit=250', '/robots.txt', '/sitemap.xml', '/pages/about', '/pages/about-us']:
    try:
        r = S.SESSION.get(base + path, timeout=30)
        print('GL', path, r.status_code, r.url, len(r.text))
        if 'products.json' in path:
            for p in r.json()['products']: print('GLP', json.dumps([p['title'], p['vendor'], p['product_type'], p['variants'][0]['price'], p['tags'][:6]]))
        else: print('GLT', ' | '.join(S.page_lines(r.text))[:2500] if 'html' in r.headers.get('content-type','') else r.text[:600])
    except Exception as e: print('GL', path, 'ERR', str(e)[:150])
