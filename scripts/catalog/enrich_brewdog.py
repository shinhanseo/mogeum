#!/usr/bin/env python3
"""Read explicit ABV/ingredients from official product pages; never infer tasting facts."""
import argparse,json,re
from pathlib import Path
from bs4 import BeautifulSoup
from collect import connect,policy,allowed,fetch,now
from collect_brewdog import SOURCE
BASE='https://brewdog.com'
def detail_attributes(data):
 soup=BeautifulSoup(data,'html.parser')
 for node in soup(['script','style','noscript']):node.decompose()
 info=soup.select_one('.product-details__info')
 detail=soup.select_one('.product__right')
 text=info.get_text(' ',strip=True) if info else ''
 detail_text=detail.get_text(' ',strip=True) if detail else ''
 attrs={};match=re.search(r'\bABV\s*:?\s*(\d+(?:\.\d+)?)\s*%',text,re.I)
 if match:attrs['도수']=match.group(1)+'%'
 ingredients=re.search(r'\bIngredients\s+(.{1,400}?)\s+(?:Brew sheet|Nutritional|Nutrition)\b',detail_text,re.I)
 if ingredients:attrs['원재료']=ingredients.group(1).strip()
 return attrs

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True);args=parser.parse_args()
 db=connect(args.root);policy(db,SOURCE,BASE);done=0;failed=[]
 for product_id,raw in db.execute('select id,document from products').fetchall():
  row=json.loads(raw)
  if row.get('officialDetailScope')=='product-detail-v1':continue
  url=row['source']['url'].replace('https://www.brewdog.com/','https://brewdog.com/');allowed(SOURCE,url)
  try:
   data,kind=fetch(url)
   if kind!='text/html':raise ValueError('EXPECTED_HTML')
   attrs=detail_attributes(data)
   for key in ('도수','원재료'):row['attributes'].pop(key,None)
   row['attributes'].update(attrs);row['officialDetailScope']='product-detail-v1';row['officialDetailSourceUrl']=url;row['officialDetailCheckedAt']=now()
   if attrs.get('도수') and float(attrs['도수'][:-1])==0:row['category']='other';row['excludedReason']='official_zero_abv'
   db.execute('update products set document=?,category=?,collected_at=? where id=?',(json.dumps(row,ensure_ascii=False),row['category'],now(),product_id));db.commit();done+=1
   if done%10==0:print(json.dumps({'detailsCompleted':done}),flush=True)
  except Exception as error:failed.append({'id':product_id,'error':str(error)[:200]})
 report={'checkedAt':now(),'detailsCompletedThisRun':done,'failures':failed,'explicitAbv':sum('도수' in json.loads(row[0])['attributes'] for row in db.execute('select document from products')),'categories':dict(db.execute('select category,count(*) from products group by category'))}
 (args.root/'detail-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False),flush=True)
if __name__=='__main__':main()
