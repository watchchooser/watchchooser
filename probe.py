import json, scraper as S
sk=[]
rs=S.scrape_site('glatt','Glatt Watches','https://glattwatches.com','images',sk,images=False,country='United States')
print(sk)
for r in rs: print('REC',json.dumps({k:r.get(k) for k in ('name','price','available','size','l2l','lug','thick','wr','mat','mov_model','image_url')}))
