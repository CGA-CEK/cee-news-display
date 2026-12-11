import json,re,html,urllib.request,urllib.parse,xml.etree.ElementTree as ET
from datetime import datetime,timezone,timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from difflib import SequenceMatcher
ROOT=Path(__file__).resolve().parent
RULES=[('Environmental engineering',r'oil spill (?:cleanup|clean.up|remediation|response technology)|wastewater|water treatment|stormwater|pollution (?:control|remediation)|contaminat\w* (?:soil|water|sediment)|water quality','Pollution control and treatment support environmental compliance and marine environmental protection.','oil spill cleanup boom'),('Coastal and water resources',r'dredg\w*|seawalls?|breakwaters?|shoreline (?:restoration|protection|stabilization)|coastal (?:resilience|erosion|flooding|protection)|flood (?:mitigation|protection|barrier)|beach nourishment','Coastal and hydraulic engineering support navigable waterways and resilient shore facilities.','coastal breakwater construction'),('Shore infrastructure',r'piers?|wharves|wharf|dry docks?|seawalls?|port (?:expansion|modernization|infrastructure)|waterfront (?:construction|infrastructure|facilit\w*)|bridge (?:construction|replacement|repair|design|collapse)|shore infrastructure|(?:base|station|hangar|facility) (?:construction|modernization|replacement)','Civil engineering supports safe shore infrastructure and fleet readiness.','concrete pier construction'),('Geotechnical engineering',r'pile driving|deep foundations?|soil stabilization|slope stability|geotechnical|sediment remediation','Geotechnical engineering supports stable waterfront foundations and safe shore facilities.','pile driving construction')]
MAR=r'\b(?:coast guard|uscg|maritime|coastal|waterfront|harbou?r|ports?|waterways?|piers?|wharf|dredg\w*|seawalls?|oil spill|marine|ocean|shoreline|breakwater|river|estuary)\b'
STOP=set('the a an of to in on for and at by with from new us u s coast guard army corps engineers project news says will after over'.split())
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def fetch(url):
 req=urllib.request.Request(url,headers={'User-Agent':'CEE-News-Display/2.0 (public educational display)'})
 with urllib.request.urlopen(req,timeout=20) as r:return r.read(5000000)
def classify(t):
 if not re.search(MAR,t,re.I):return None
 return next((r for r in RULES if re.search(r[1],t,re.I)),None)
def tokens(t):return set(re.findall(r'[a-z0-9]+',t.lower()))-STOP
def duplicate(a,b):
 x,y=tokens(a),tokens(b); overlap=len(x&y)
 return (overlap>=3 and (overlap/max(1,len(x|y))>=.48 or overlap/max(1,min(len(x),len(y)))>=.8)) or SequenceMatcher(None,a.lower(),b.lower()).ratio()>=.76

def image_for(query):
 # Commons search returns illustrative images, not article photographs. Only accept explicit reusable licenses.
 params={'action':'query','generator':'search','gsrsearch':query+' filetype:bitmap','gsrnamespace':6,'gsrlimit':12,'prop':'imageinfo','iiprop':'url|extmetadata','iiurlwidth':1000,'format':'json'}
 try:
  data=json.loads(fetch('https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)))
  for p in data.get('query',{}).get('pages',{}).values():
   i=p.get('imageinfo',[{}])[0]; m=i.get('extmetadata',{}); val=lambda k:clean(m.get(k,{}).get('value','')); lic=val('LicenseShortName'); url=i.get('thumburl','')
   if not url.startswith('https://upload.wikimedia.org/') or not re.match(r'^(?:Public domain|CC0|CC BY(?:-SA)? [234]\.0)$',lic,re.I):continue
   return {'image':url,'image_credit':(val('Artist') or 'Wikimedia Commons')[:150]+' · '+lic,'image_page':i.get('descriptionurl','')}
 except Exception as e: print('Image lookup:',e)
 return {}
def collect():
 now=datetime.now(timezone.utc); candidates=[]; successes=0
 for feed in json.loads((ROOT/'sources.json').read_text()):
  try:
   entries=ET.fromstring(fetch(feed['url'])).findall('./channel/item'); successes+=1
   for e in entries:
    source=clean(e.findtext('source')) or feed['name']; title=clean(e.findtext('title')); title=title.removesuffix(' - '+source); url=e.findtext('link') or ''
    try: date=parsedate_to_datetime(e.findtext('pubDate')).astimezone(timezone.utc)
    except Exception:continue
    rule=classify(title)
    if not rule or not url.startswith('https://') or not now-timedelta(days=60)<=date<=now+timedelta(days=1):continue
    candidates.append(dict(title=title,source=source,url=url,date=date.strftime('%Y-%m-%d'),category=rule[0],mission=rule[2],summary='',query=rule[3],score=3 if re.search(r'coast guard|uscg',title,re.I) else 1))
  except Exception as e:print(feed['name'],e)
 if not successes:raise RuntimeError('All feeds failed; previous data retained')
 items=[]; cache={}
 for a in sorted(candidates,key=lambda a:(a['score'],a['date']),reverse=True):
  if any(a['url']==b['url'] or duplicate(a['title'],b['title']) for b in items):continue
  q=a.pop('query')
  if q not in cache:cache[q]=image_for(q)
  a.update(cache[q]);items.append(a)
  if len(items)>=12:break
 (ROOT/'news.json').write_text(json.dumps(dict(updated=now.strftime('%Y-%m-%d %H:%M UTC'),items=items,warning='' if successes==len(json.loads((ROOT/'sources.json').read_text())) else 'Some feeds unavailable'),ensure_ascii=False,indent=2)+'\n')
 print('Selected',len(items),'articles')
if __name__=='__main__':collect()
