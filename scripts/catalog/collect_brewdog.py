#!/usr/bin/env python3
"""Collect official public BrewDog products into a separate attributed inventory."""
import argparse,json,re,sqlite3
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from collect import connect,policy,allowed,fetch,store_product,image_job,now
BASE='https://www.brewdog.com'
SOURCE='brewdog-official'

def parse_product(value):
    if value.get('product_type','').lower()!='beer':return None
    tags=value.get('tags') or []
    if isinstance(tags,str):tags=[part.strip() for part in tags.split(',')]
    if any('hidden' in str(tag).lower() or str(tag).lower() in ('hide','hid') for tag in tags):return None
    name=value.get('title','').strip();handle=value.get('handle','')
    if not name or not re.fullmatch(r'[a-z0-9][a-z0-9-]*',handle) or not isinstance(value.get('id'),int):return None
    text=BeautifulSoup(value.get('body_html') or '', 'html.parser').get_text(' ',strip=True)
    strength=re.search(r'\b(?:ABV\s*:?\s*(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*ABV\b)',text,re.I)
    if strength and float(strength.group(1) or strength.group(2))==0:return None
    if any(re.search(r'alcohol.?free|non.?alcoholic',str(tag),re.I) for tag in tags):return None
    url=BASE+'/products/'+handle
    variants=[{key:variant.get(key) for key in ('id','title','sku','price','available')} for variant in (value.get('variants') or [])[:60]]
    attrs={'브랜드':'BrewDog','종류':'beer'}
    if strength:attrs['도수']=(strength.group(1) or strength.group(2))+'%'
    images=value.get('images') or []
    image=images[0].get('src') if images and isinstance(images[0],dict) else None
    return {'id':SOURCE+'-'+str(value['id']),'name':name,'category':'beer','aliases':[name],
      'attributes':attrs,'sourceCategories':[value.get('product_type')],'sourceTags':tags,
      'variants':variants,'variantsTruncated':len(value.get('variants') or [])>60,
      'descriptionExcerpt':text[:220],
      'manufacturerProvidedNotes':[], 'retailerProvidedNotes':[], 'prices':[],
      'source':{'provider':SOURCE,'kind':'producer','url':url,'checkedAt':now()},
      'imageSourceUrl':urljoin(BASE,image) if image else None,
      'rightsStatus':'permission_unconfirmed','tasteVerification':'not_reviewed'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True);parser.add_argument('--pages',type=int,default=20);parser.add_argument('--images',action='store_true')
    args=parser.parse_args();args.root.mkdir(parents=True,exist_ok=True);db=connect(args.root);policy(db,SOURCE,'https://brewdog.com')
    observed=0;seen=set();new=0
    for page in range(1,min(args.pages,40)+1):
      url=BASE+f'/products.json?limit=250&page={page}';allowed(SOURCE,url)
      data,_=fetch(url);products=json.loads(data).get('products')
      if not isinstance(products,list):raise ValueError('INVALID_PRODUCT_LIST')
      fresh=[item for item in products if item.get('id') not in seen]
      if not fresh:break
      for value in fresh:
        seen.add(value.get('id'));observed+=1;document=parse_product(value)
        if not document:continue
        product_url=document['source']['url'];allowed(SOURCE,product_url)
        exists=db.execute('select 1 from products where id=?',(document['id'],)).fetchone()
        db.execute('insert or ignore into jobs(url,source) values(?,?)',(product_url,SOURCE));db.commit()
        store_product(db,document,str(value['id']),SOURCE,product_url)
        if not exists:new+=1
        if args.images and document.get('imageSourceUrl'):image_job(args.root,(document['id'],document['imageSourceUrl']))
      print(json.dumps({'page':page,'observed':observed,'acceptedNew':new}),flush=True)
      if len(products)<250:break
    report={'source':SOURCE,'checkedAt':now(),'observedProducts':observed,'newBeerProducts':new,'products':db.execute('select count(*) from products').fetchone()[0],'images':dict(db.execute('select state,count(*) from images group by state')),'automaticRecommendationPromotion':False}
    (args.root/'collection-report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
