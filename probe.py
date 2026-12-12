import json
import scraper as S
base='https://glattwatches.com'
for p in S.SESSION.get(base+'/products.json').json()['products']:
    h=S.get(f"{base}/products/{p['handle']}").text
    print('PAGE',p['handle']); print(' | '.join(S.page_lines(h))[:3500])
    r=S.to_record('Glatt Watches',base,p,'USD',h,'United States'); print('REC',json.dumps({k:r.get(k) for k in ('name','price','available','size','thick','lug','l2l','mat','mov','mov_model','wr','gender')}))
    break
