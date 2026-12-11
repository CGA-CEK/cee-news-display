import json,re,html,calendar,urllib.request
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit,urljoin
from difflib import SequenceMatcher
from collections import Counter
from html.parser import HTMLParser
import feedparser
ROOT=Path(__file__).resolve().parent
RULES=[('Environmental engineering',r'wastewater|water treatment|stormwater|pfas|groundwater remediation|oil spill (?:cleanup|clean.up|remediation|response)|pollution (?:control|remediation)|contaminated (?:soil|water|sediment)|water quality','Treatment and remediation support marine environmental protection and installation compliance.'),('Coastal and water resources',r'dredg\w*|seawalls?|breakwaters?|shoreline (?:restoration|protection|stabilization)|coastal (?:resilience|erosion|flooding|protection)|flood (?:mitigation|protection|barrier)|beach nourishment','Coastal and hydraulic engineering support navigable waterways and resilient shore facilities.'),('Shore infrastructure',r'piers?|wharves|wharf|dry docks?|port (?:expansion|modernization|infrastructure)|waterfront (?:construction|infrastructure|facilit\w*)|bridge (?:construction|replacement|repair|design|collapse)|shore infrastructure|(?:base|station|hangar|facility|installation) (?:construction|modernization|replacement)|military construction','Civil engineering supports safe shore facilities and operational readiness.'),('Geotechnical engineering',r'pile driving|deep foundations?|soil stabilization|slope stability|geotechnical|sediment remediation','Geotechnical engineering supports stable foundations and safe shore facilities.')]
CONTEXT=r'\b(?:coast guard|uscg|navy|naval|military|maritime|coastal|waterfront|harbou?r|ports?|waterways?|piers?|wharf|dredg\w*|seawalls?|oil spill|marine|ocean|shoreline|breakwater|river|estuary|installation)\b'
EXCLUDE=r'\b(?:pay raises?|recruiting|commissioning ceremony|drug interdiction|migrant interdiction|missile test|election|sports)\b'
STOP=set('the a an of to in on for and at by with from new us u s coast guard army corps engineers project news says will after over'.split())
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def fetch(u):
 with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'CEE educational news reader/4.0'}),timeout=15) as r:return r.read(8000000),r.geturl(),r.headers.get_content_type()
def classify(t,s):
 if re.search(EXCLUDE,t,re.I) or not re.search(CONTEXT,t+' '+s,re.I):return None
 return next((r for r in RULES if re.search(r[1],t,re.I)),None)
def duplicate(a,b):
 x=set(re.findall(r'[a-z0-9]+',a.lower()))-STOP;y=set(re.findall(r'[a-z0-9]+',b.lower()))-STOP;n=len(x&y)
 return SequenceMatcher(None,a.lower(),b.lower()).ratio()>=.74 or (n>=3 and (n/max(1,len(x|y))>=.45 or n/max(1,min(len(x),len(y)))>=.8))
def federal(u):return urlsplit(u).scheme=='https' and (urlsplit(u).hostname or '').endswith(('.gov','.mil'))
class Meta(HTMLParser):
 def __init__(self):super().__init__();self.data={}
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta':self.data[a.get('property') or a.get('name')]=a.get('content','')
def image(a,e):
 # Link to publisher-provided images; do not copy or redistribute image files.
 candidates=[m.get('url','') for m in e.get('media_content',[])+e.get('media_thumbnail',[]) if m.get('medium','image')=='image' and not str(m.get('type','')).startswith('video/')]
 candidates += [m.get('href','') for m in e.get('enclosures',[]) if str(m.get('type','')).startswith('image/')]
 try:
  raw,u,_=fetch(a['url']);p=Meta();p.feed(raw.decode('utf8','replace'))
  candidates += [p.data.get('og:image',''),p.data.get('twitter:image','')]
 except Exception as ex:print('Article metadata unavailable:',a['source'],ex)
 for v in candidates:
  if not v:continue
  u=urljoin(a['url'],v)
  if urlsplit(u).scheme!='https' or re.search(r'logo|banner|seal|placeholder|default|\.svg',u,re.I):continue
  try:
   _,final,typ=fetch(u)
   if urlsplit(final).scheme=='https' and typ in ('image/jpeg','image/png','image/webp'):return final
  except Exception as ex:print('Image unavailable:',a['source'],ex)
 return ''

def collect():
 now=datetime.now(timezone.utc); pool=[]; ok=0
 for src in json.loads((ROOT/'sources.json').read_text()):
  try:
   raw,_,_=fetch(src['url']);f=feedparser.parse(raw)
   if not f.entries:raise ValueError('No feed entries')
   ok+=1;n=0
   for e in f.entries:
    t=clean(e.get('title'));s=clean(e.get('summary'));u=e.get('link','');d=e.get('published_parsed') or e.get('updated_parsed')
    if not d or not t or urlsplit(u).scheme!='https':continue
    host=urlsplit(u).hostname or '';base=(urlsplit(src['url']).hostname or '').removeprefix('www.')
    if not (host==base or host.endswith('.'+base)):continue
    date=datetime.fromtimestamp(calendar.timegm(d),timezone.utc);r=classify(t,s)
    if not r or not now-timedelta(days=90)<=date<=now+timedelta(days=1):continue
    n+=1;score=10 if re.search(r'coast guard|uscg',t+' '+s,re.I) else 3 if federal(u) else 1
    pool.append((dict(title=t,summary=(s if len(s)<=420 else s[:417].rsplit(" ",1)[0]+"…"),url=u,source=src['name'],date=date.strftime('%Y-%m-%d'),category=r[0],score=score),e))
   print(src['name'],len(f.entries),'entries;',n,'qualified; parser warning:',bool(f.bozo))
  except Exception as ex:print(src['name'],'FAILED:',ex)
 items=[];counts=Counter();images=set()
 for a,e in sorted(pool,key=lambda p:(p[0]['score'],p[0]['date']),reverse=True):
  if counts[a['source']]>=4 or any(a['url']==b['url'] or duplicate(a['title'],b['title']) for b in items):continue
  img=image(a,e)
  if img and img not in images:images.add(img);a.update(image=img,image_credit=a['source']+' · Publisher image')
  print('Selected:',a['source'],a['title'],'| image:',bool(a.get('image')));items.append(a);counts[a['source']]+=1
  if len(items)>=20:break
 print('V4.1:',ok,'working feeds;',len(items),'unique articles;',len(images),'images')
 if not items:raise SystemExit('No qualifying articles; deployment stopped to preserve live site')
 (ROOT/'news.json').write_text(json.dumps(dict(updated=now.strftime('%Y-%m-%d %H:%M UTC'),items=items),ensure_ascii=False,indent=2))
if __name__=='__main__':collect()
