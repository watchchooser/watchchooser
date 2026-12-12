import re, json
import scraper as S, squale
sk = []
rs = squale.scrape('squale', 'Squale', 'https://www.squale.ch/en/home', 'images', sk, images=False, country='Switzerland')
print('N', len(rs), sk)
for r in rs: print('REC', json.dumps({k: r.get(k) for k in ('name','url','price','available','size','thick','l2l','lug','wr','mat','mov','mov_model','image_url')}))
h = S.get('https://www.squale.ch/en/2002-blue').text
print('IMGS', re.findall(r'<img[^>]+>', h)[:40])
print('MEDIA', sorted(set(re.findall(r'[^"\'\s()]*/assets/media/[^"\'\s()]+', h)))[:60])
