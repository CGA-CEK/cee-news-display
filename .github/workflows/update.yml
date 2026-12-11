import json, re, html, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parent
RULES=[('Environmental engineering',r'oil spill|pollution|wastewater|contaminat|environmental|hazardous material','Environmental engineering supports pollution prevention, response and facility compliance.'),('Coastal and water resources',r'dredg|coastal|erosion|seawall|flood|stormwater|breakwater|sea.level','Coastal and hydraulic engineering support navigable waterways and resilient shore facilities.'),('Shore infrastructure',r'infrastructure|pier|wharf|waterfront|construction|facility|facilities|foundation|bridge|structural|port modernization','Civil engineering supports safe, reliable shore infrastructure and maritime operations.')]
MARITIME=r'coast guard|uscg|maritime|coastal|waterfront|harbor|harbour|port\b|ports\b|waterway|pier|wharf|dredg|seawall|oil spill'
def clean(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def safeurl(s): return s if urlparse(s).scheme=='https' and urlparse(s).netloc else ''
def collect():
 old=json.loads((ROOT/'news.json').read_text()); now=datetime.now(timezone.utc); found={}; failures=[]; successes=0
 for feed in json.loads((ROOT/'sources.json').read_text()):
  try:
   req=urllib.request.Request(feed['url'],headers={'User-Agent':'CEE-News-Display/1.0'})
   with urllib.request.urlopen(req,timeout=25) as r: data=r.read(5_000_000)
   root=ET.fromstring(data); entries=root.findall('./channel/item'); successes+=1
   for e in entries:
    title=clean(e.findtext('title')); source=clean(e.findtext('source')) or feed['name']; url=safeurl(e.findtext('link') or ''); raw=e.findtext('pubDate')
    try: date=parsedate_to_datetime(raw).astimezone(timezone.utc)
    except Exception: continue
    if not title or not url or date<now-timedelta(days=60) or date>now+timedelta(days=1): continue
    if not re.search(MARITIME,title,re.I): continue
    rule=next((r for r in RULES if re.search(r[1],title,re.I)),None)
    if not rule: continue
    key=re.sub(r'[^a-z0-9]','',title.lower()); image=''
    for media in e.findall('{http://search.yahoo.com/mrss/}thumbnail')+e.findall('{http://search.yahoo.com/mrss/}content'):
     if media.get('medium','image')=='image': image=safeurl(media.get('url','')); break
    # Do not scrape or republish article text or photos by default.
    found[key]={'title':title[:180],'source':source[:100],'url':url,'date':date.strftime('%Y-%m-%d'),'category':rule[0],'mission':rule[2],'summary':'Public news headline • Read the original report for details.','image':'','score':3 if re.search(r'coast guard|uscg',title,re.I) else 1}
  except Exception as exc: failures.append(feed['name']); print(feed['name'],str(exc))
 if not successes: raise RuntimeError('All feeds failed; retaining existing news.json')
 for a in old.get('items',[]):
  if a.get('date','') >= (now-timedelta(days=60)).strftime('%Y-%m-%d'):
   found.setdefault(re.sub(r'[^a-z0-9]','',a['title'].lower()),a)
 items=sorted(found.values(),key=lambda a:(a.get('score',0),a['date']),reverse=True)[:20]
 out={'updated':now.strftime('%Y-%m-%d %H:%M UTC'),'items':items,'warning':('Some feeds unavailable' if failures else '')}
 (ROOT/'news.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n'); print('Selected',len(items),'articles')
if __name__=='__main__': collect()
