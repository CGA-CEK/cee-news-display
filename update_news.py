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

from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

def federal(url):
 h=urlsplit(url).hostname or ''
 return urlsplit(url).scheme=='https' and (h.endswith('.gov') or h.endswith('.mil'))

class Page(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.links=[];self.meta={};self.anchor=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta':self.meta[a.get('property') or a.get('name') or '']=a.get('content','')
  if tag=='a':self.anchor=[a.get('href',''),'']
  if tag=='link' and 'rss' in a.get('type',''):self.links.append((a.get('href',''),'RSS'))
 def handle_data(self,data):
  if self.anchor:self.anchor[1]+=data
 def handle_endtag(self,tag):
  if tag=='a' and self.anchor:self.links.append(tuple(self.anchor));self.anchor=None

def page(url):
 p=Page();p.feed(fetch(url).decode('utf-8','replace'));return p

def feeds(src):
 if not src.get('directory'):return [src['url']]
 p=page(src['url']);out=[]
 for href,label in p.links:
  u=urljoin(src['url'],href)
  if not federal(u):continue
  if not re.search(r'rss|feed|xml',href,re.I):continue
  if not re.search(r'all entries|news|coastal|construction|dredging|environment|civil works|water resources|infrastructure|rss',label,re.I):continue
  if u!=src['url'] and u not in out:out.append(u)
 return out[:12]

def article_image(url,entry):
 # Use only media explicitly associated with this article, never a category search.
 try:
  p=page(url);m=p.meta
  if re.search(r'copyright|all rights reserved',m.get('og:image:alt',''),re.I):return ''
  candidates=[]
  for e in entry.iter():
   if e.tag.endswith('}thumbnail') or (e.tag.endswith('}content') and (e.get('medium')=='image' or e.get('type','').startswith('image/'))) or (e.tag=='enclosure' and e.get('type','').startswith('image/')):candidates.append(e.get('url',''))
  candidates += [m.get('og:image',''),m.get('twitter:image','')]
  for raw in candidates:
   if not raw:continue
   u=urljoin(url,raw)
   if not federal(u) or re.search(r'logo|seal|banner|default|placeholder|social.share|\.svg',u,re.I):continue
   req=urllib.request.Request(u,headers={'User-Agent':'CEE-News-Display/3.0'})
   with urllib.request.urlopen(req,timeout=12) as r:
    if federal(r.geturl()) and r.headers.get_content_type() in ('image/jpeg','image/png','image/webp'):return r.geturl()
 except Exception as e:print('Article image unavailable:',e)
 return ''

def collect():
 now=datetime.now(timezone.utc); candidates=[]; successes=0; used_feeds=set()
 for src in json.loads((ROOT/'sources.json').read_text()):
  try: urls=feeds(src)
  except Exception as e:print(src['name'],e);continue
  print(src['name'],len(urls),'feeds discovered')
  for u in urls:
   if u in used_feeds:continue
   used_feeds.add(u)
   try:
    entries=ET.fromstring(fetch(u)).findall('./channel/item');successes+=1
    for e in entries:
     title=clean(e.findtext('title'));url=(e.findtext('link') or '').strip();summary=clean(e.findtext('description'))
     try:date=parsedate_to_datetime(e.findtext('pubDate')).astimezone(timezone.utc)
     except Exception:continue
     rule=classify(title)
     if not rule or not federal(url) or not now-timedelta(days=90)<=date<=now+timedelta(days=1):continue
     candidates.append((dict(title=title,source=src['name'],url=url,date=date.strftime('%Y-%m-%d'),category=rule[0],mission=rule[2],summary=summary[:280],score=3 if 'Coast Guard' in src['name'] else 1),e))
   except Exception as e:print(u,e)
 items=[];images=set()
 for a,e in sorted(candidates,key=lambda pair:(pair[0]['score'],pair[0]['date']),reverse=True):
  if any(a['url']==b['url'] or duplicate(a['title'],b['title']) for b in items):continue
  img=article_image(a['url'],e)
  if img and img not in images:
   images.add(img);a.update(image=img,image_credit=a['source']+' · Article-associated image',image_page=a['url'])
  items.append(a)
  if len(items)>=12:break
 # Never retain third-party articles from older versions, even if feeds fail.
 if not successes:
  try:old=json.loads((ROOT/'news.json').read_text()).get('items',[])
  except Exception:old=[]
  items=[a for a in old if federal(a.get('url','')) and a.get('image_credit','').endswith('Article-associated image') and a.get('date','')>= (now-timedelta(days=90)).strftime('%Y-%m-%d')]
 (ROOT/'news.json').write_text(json.dumps(dict(updated=now.strftime('%Y-%m-%d %H:%M UTC'),items=items,warning='' if successes else 'Federal feeds unavailable; retrying'),ensure_ascii=False,indent=2)+'\n')
 print('Selected',len(items),'articles from',successes,'feeds')
if __name__=='__main__':collect()
