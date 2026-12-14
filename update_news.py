import json,re,html,calendar,urllib.request
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit,urljoin,urlencode,parse_qs
from difflib import SequenceMatcher
from collections import Counter
from html.parser import HTMLParser
import feedparser
ROOT=Path(__file__).resolve().parent
RULES=[('Environmental engineering',r'wastewater|water treatment|stormwater|pfas|groundwater remediation|oil spill (?:cleanup|clean.up|remediation|response)|pollution (?:control|remediation)|contaminated (?:soil|water|sediment)|water quality','Treatment and remediation support marine environmental protection and installation compliance.'),('Coastal and water resources',r'dredg\w*|seawalls?|breakwaters?|shoreline (?:restoration|protection|stabilization)|coastal (?:resilience|erosion|flooding|protection)|flood (?:mitigation|protection|barrier)|beach nourishment','Coastal and hydraulic engineering support navigable waterways and resilient shore facilities.'),('Shore infrastructure',r'piers?|wharves|wharf|dry docks?|port (?:expansion|modernization|infrastructure)|waterfront (?:construction|infrastructure|facilit\w*)|bridge (?:construction|replacement|repair|design|collapse)|shore infrastructure|shore facilities|cutter berthing|homeport infrastructure|fuel pier|bulkheads?|runway recapitalization|(?:base|station|hangar|facility|installation) (?:construction|modernization|replacement)|military construction','Civil engineering supports safe shore facilities and operational readiness.'),('Geotechnical engineering',r'pile driving|deep foundations?|soil stabilization|slope stability|geotechnical|sediment remediation','Geotechnical engineering supports stable foundations and safe shore facilities.')]
CONTEXT=r'\b(?:coast guard|uscg|navy|naval|military|maritime|coastal|waterfront|harbou?r|ports?|waterways?|piers?|wharf|dredg\w*|seawalls?|oil spill|marine|ocean|shoreline|breakwater|river|estuary|installation)\b'
EXCLUDE=r'\b(?:pay raises?|recruiting|commissioning ceremony|drug interdiction|migrant interdiction|missile test|election|sports)\b'
STOP=set('the a an of to in on for and at by with from new us u s coast guard army corps engineers project news says will after over'.split())
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def fetch(u):
 with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (compatible; CEE educational news reader/4.2)' }),timeout=15) as r:return r.read(8000000),r.geturl(),r.headers.get_content_type()
def classify(t,s):
 if re.search(EXCLUDE,t,re.I) or not re.search(CONTEXT,t+' '+s,re.I):return None
 return next((r for r in RULES if re.search(r[1],t+' '+s,re.I)),None)
def duplicate(a,b):
 x=set(re.findall(r'[a-z0-9]+',a.lower()))-STOP;y=set(re.findall(r'[a-z0-9]+',b.lower()))-STOP;n=len(x&y)
 return SequenceMatcher(None,a.lower(),b.lower()).ratio()>=.74 or (n>=3 and (n/max(1,len(x|y))>=.45 or n/max(1,min(len(x),len(y)))>=.8))
def federal(u):return urlsplit(u).scheme=='https' and (urlsplit(u).hostname or '').endswith(('.gov','.mil'))
class Meta(HTMLParser):
 def __init__(self):super().__init__();self.data={};self.images=[];self.project_images=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta':self.data[a.get('property') or a.get('name')]=a.get('content','')
  if tag=='img':
   v=a.get('data-src') or a.get('src') or '';self.images.append(v)
   if re.search(r'construction|pier|waterfront|aerial view|rendering',a.get('alt',''),re.I):self.project_images.append(v)
def image(a,e):
 # Publisher images remain remote; only explicitly cleared images may be copied.
 candidates=[]
 for m in e.get('media_content',[])+e.get('media_thumbnail',[])+e.get('enclosures',[]):
  if not str(m.get('type','')).startswith(('video/','audio/')):
   candidates.append(m.get('url') or m.get('href') or '')
 for v in [e.get('summary','')]+[x.get('value','') for x in e.get('content',[])]:
  p=Meta();p.feed(v);candidates.extend(p.images)
 try:
  raw,u,_=fetch(a['url']);p=Meta();p.feed(raw.decode('utf8','replace'))
  candidates.extend([p.data.get(k,'') for k in ('og:image','og:image:secure_url','twitter:image','twitter:image:src')])
  if a.get('project') and a.get('photo_credit'): candidates=p.project_images
 except Exception as ex:print('Article metadata unavailable:',a['source'],ex)
 print('Image candidates:',a['source'],len([v for v in candidates if v]))
 for v in dict.fromkeys(candidates):
  if not v:continue
  if not a.get('photo_credit') and not federal(urljoin(a['url'],v)):
   print('Image skipped: reuse permission not established');continue
  u=urljoin(a['url'],v)
  if urlsplit(u).scheme!='https' or re.search(r'logo|banner|seal|placeholder|default|\.svg|tracking|pixel',u,re.I):
   print('Image rejected: URL or placeholder',u);continue
  try:
   raw,final,typ=fetch(u)
   valid=raw.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')) or (raw[:4]==b'RIFF' and raw[8:12]==b'WEBP')
   if valid and len(raw)>5000 and urlsplit(final).scheme=='https':
    print('Image validated:',final);return final
   print('Image rejected: invalid or small payload',typ,len(raw))
  except Exception as ex:print('Image unavailable:',u,ex)
 return ''

def representative(a):
 title=a['title'].lower(); category=a.get('category','')
 rules=[(r'icebreaker|cutter|homeport|berthing','Coast Guard cutter pier'),(r'wastewater|water treatment|pfas','wastewater treatment plant'),(r'dredg','dredging vessel'),(r'erosion|shoreline|beach|sea level','coastal erosion shoreline'),(r'bridge','bridge construction'),(r'pile|foundation|geotechnical','pile driving construction'),(r'pier|waterfront|port|wharf','harbor pier construction')]
 query=next((q for pattern,q in rules if re.search(pattern,title)),{'Environmental engineering':'water treatment plant','Coastal and water resources':'coastal engineering breakwater','Geotechnical engineering':'construction foundation','Shore infrastructure':'harbor infrastructure'}.get(category,'civil engineering construction'))
 try:
  params=dict(action='query',generator='search',gsrsearch=query+' filetype:bitmap',gsrnamespace=6,gsrlimit=15,prop='imageinfo',iiprop='url|extmetadata',iiurlwidth=900,format='json')
  raw,_,_=fetch('https://commons.wikimedia.org/w/api.php?'+urlencode(params))
  pages=json.loads(raw).get('query',{}).get('pages',{})
  for page in sorted(pages.values(),key=lambda p:p.get('index',999)):
   info=page.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{});lic=meta.get('LicenseShortName',{}).get('value','')
   if lic not in ('Public domain','CC0','CC0 1.0'):continue
   if re.search(r'logo|map|diagram|flag|seal|drawing',page.get('title',''),re.I):continue
   u=info.get('thumburl') or info.get('url','')
   if urlsplit(u).hostname!='upload.wikimedia.org':continue
   try:
    data,final,_=fetch(u)
    if len(data)>5000 and data.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')):
     return u,'Representative photo · '+clean(meta.get('Artist',{}).get('value','Wikimedia Commons'))[:100]+' · '+lic,info.get('descriptionurl','')
   except Exception:continue
 except Exception as ex:print('Representative photo search failed:',ex)
 return '', '', ''

SEARCHES=['"Coast Guard" (pier OR waterfront OR bulkhead) construction','"Coast Guard" (Kodiak OR Newport) (construction OR pier OR homeport)','"Coast Guard" (shore infrastructure OR military construction OR recapitalization)','"Coast Guard" (PFAS OR wastewater OR remediation OR dredging)','"Coast Guard" (Arctic Security Cutter OR Polar Security Cutter) (pier OR infrastructure)']
APPROVED=('content.govdelivery.com','gov','mil','militarytimes.com','navytimes.com','defensenews.com','news.usni.org','seapowermagazine.org','gcaptain.com','navalnews.com','military.com','breakingdefense.com','defenseone.com','stripes.com','maritime-executive.com','marinelink.com','workboat.com','kmxt.org','tutorperini.com','skanska.com','dredgingtoday.com')
def approved(u):
 h=(urlsplit(u).hostname or '').lower();return any(h==x or h.endswith('.'+x) for x in APPROVED)
def resolve_search(u):
 for key in ('url','u','r'):
  v=parse_qs(urlsplit(u).query).get(key,[''])[0]
  if approved(v) and urlsplit(v).scheme=='https':return v
 return u

def discovery():
 # Bing RSS provides direct publisher links in some results; reject unresolved redirects.
 for q in SEARCHES:
  yield {'name':'Targeted discovery','url':'https://www.bing.com/news/search?'+urlencode({'q':q,'format':'rss'}),'search':True}
MYCG_TOPICS=r'civil engineering|shore infrastructure|shore facilit|waterfront|pier construction|environmental engineering|facility engineering|facilities engineering|military construction|public works|wastewater|coastal resilience|geotechnical|recapitalization'
def mycg_items(now):
 from bs4 import BeautifulSoup
 from email.utils import parsedate_to_datetime
 seen=set(); out=[]
 for path in ['Default.aspx','Civilian/','News/Category/16905/','News/Category/16905/?Page=2','News/Search/civil%20engineering/','News/Search/shore%20infrastructure/']:
  try:
   raw,final,_=fetch('https://www.mycg.uscg.mil/'+path)
   soup=BeautifulSoup(raw,'html.parser')
   for link in soup.select('a[href]'):
    u=urljoin(final,link['href']).split('?')[0].split('#')[0]; t=link.get_text(' ',strip=True)
    if not authorized(u) or 'mycg.uscg.mil' not in u or u in seen or not re.search(MYCG_TOPICS,t+' '+u.replace('-',' '),re.I):continue
    seen.add(u)
    try:
     data,end,_=fetch(u); doc=BeautifulSoup(data,'html.parser')
     if not authorized(end):continue
     title=doc.select_one('meta[property="og:title"]'); t=title.get('content',t) if title else t
     date=None
     for node in doc.select('meta[property="article:published_time"],meta[name="date"],time[datetime]'):
      try:date=datetime.fromisoformat((node.get('content') or node.get('datetime')).replace('Z','+00:00')).date();break
      except (ValueError,AttributeError):pass
     if not date:
      m=re.search(r'\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? \d{1,2}, \d{4}',doc.get_text(' ',strip=True),re.I)
      if m:
       v=m.group().replace('.','').replace('Sept ','Sep '); date=datetime.strptime(v[:3]+v[v.index(' '):],'%b %d, %Y').date()
     if not date or not (now.date()-timedelta(days=365)<=date<=now.date()):continue
     a=dict(title=t,url=u,source='MyCG',date=date.isoformat(),category='Coast Guard Civil Engineering',score=25)
     if article_body(a):out.append((a,{}))
    except Exception as ex:print('MyCG article failed:',u,ex)
   print('MyCG discovery:',path,len(out),'qualified so far')
  except Exception as ex:print('MyCG discovery failed:',path,ex)
 return out

def authorized(u):
 host=urlsplit(u).hostname or ''
 return (u.startswith('https://content.govdelivery.com/accounts/USDHSCG/bulletins/') or
         (host=='www.reed.senate.gov' and '/news/releases/' in u) or
         (host.endswith('.uscg.mil') and '/press-releases/' in u.lower()) or
         host in ('www.usgs.gov','oceanservice.noaa.gov') or (host=='www.mycg.uscg.mil' and '/News/Article/' in u))

def extract_body(raw, u, summary=''):
 from bs4 import BeautifulSoup
 soup=BeautifulSoup(raw,'html.parser')
 candidates=[]
 def add(method, text):
  text=re.sub(r'\n{3,}','\n\n',text.strip())
  if text:candidates.append((method,text))
 # Structured articleBody is preferable to a generic page description.
 def walk(obj):
  if isinstance(obj,dict):
   if isinstance(obj.get('articleBody'),str):add('JSON-LD',obj['articleBody'])
   for v in obj.values():walk(v)
  elif isinstance(obj,list):
   for v in obj:walk(v)
 for node in soup.select('script[type="application/ld+json"]'):
  try:walk(json.loads(node.get_text()))
  except (ValueError,TypeError):pass
 try:
  import trafilatura
  add('Trafilatura',trafilatura.extract(raw.decode('utf-8','replace'),url=u,include_comments=False,include_tables=True,favor_recall=True) or '')
 except Exception as ex:print('Trafilatura unavailable:',ex)
 for selector in ['[itemprop="articleBody"]','.field--name-body','.press-release-content','.news-content','.article-body','.article-content','.bulletin-content','#bulletin-content','.govdelivery_content','td.gd_publisher_content','[class*="bulletin-body"]','article','main','[role="main"]']:
  for node in soup.select(selector):
   clone=BeautifulSoup(str(node),'html.parser')
   for x in clone.select('script,style,nav,footer,header,aside,form,.social-share,.related-content,.share-buttons'):x.decompose()
   blocks=clone.select('p,h2,h3,h4,li,blockquote')
   add(selector,'\n\n'.join(x.get_text(' ',strip=True) for x in blocks if not x.find_parent(['p','li','blockquote'])))
 # GovDelivery often uses tables without semantic article markup.
 if 'content.govdelivery.com' in u:
  for node in soup.select('td'):
   if node.select('td'):continue
   add('bulletin table','\n\n'.join(x.get_text(' ',strip=True) for x in node.select('p,h2,h3,li')))
 preview=clean(summary).rstrip('… .'); minimum=max(90,len(preview.split())+40)
 valid=[]
 for method,body in candidates:
  # Strip subscription boilerplate only at a clear paragraph boundary.
  body=re.split(r'(?im)^\s*(?:unsubscribe|manage your subscriptions|subscriber preferences|update your subscriptions|stay connected with the coast guard)\b',body)[0].strip()
  n=len(body.split())
  if n<minimum or re.search(r'copyright|all rights reserved|reprinted with permission|associated press|reuters|subscribe to continue|read more at|access denied',body,re.I):continue
  if body.endswith(('…','...')) or (preview and clean(body).startswith(preview) and n<=len(preview.split())+40):continue
  valid.append((method,body))
 if not valid:return None
 # Prefer explicit article markup; otherwise use extraction with the most text.
 explicit=[v for v in valid if v[0] in ('JSON-LD','[itemprop="articleBody"]')]
 method,body=max(explicit or valid,key=lambda v:len(v[1].split()))
 return method,body

def article_body(a):
 u=a['url']
 if not authorized(u):return False
 if a.get('body_kind')=='full_release' and a.get('extractor_version')=='5.3' and len(a.get('body','').split())>=90:
  print('Retained prior article:',len(a['body'].split()),'words',u);return True
 try:
  raw,final,_=fetch(u)
  if not authorized(final):return False
  result=extract_body(raw,final,a.get('summary',''))
  if not result:print('Full text rejected: no sufficiently complete candidate',u);return False
  method,body=result
  from bs4 import BeautifulSoup
  title=BeautifulSoup(raw,'html.parser').select_one('meta[property="og:title"]')
  if title and title.get('content'):a['title']=title['content'].strip()
  a.update(body=body,body_kind='full_release',body_source=final,extractor_version='5.3',word_count=len(body.split()),extraction_method=method)
  print('Article extracted:',a['word_count'],'words via',method, u);return True
 except Exception as ex:print('Full text unavailable:',u,ex);return False

def collect():
 print('CEE News Collector V6.1'); now=datetime.now(timezone.utc); pool=[(a,{}) for a in json.loads((ROOT/"projects.json").read_text())]; ok=0
 pool.append((dict(title="Introducing the Civil Engineering Qualification Insignia",url=INSIGNIA,source="MyCG · LCDR Cory Fagan",date="2025-04-09",category="CE Qualification Insignia",score=100,project=True),{}))
 pool.extend(mycg_items(now))
 for src in json.loads((ROOT/'sources.json').read_text())+list(discovery()):
  try:
   raw,_,_=fetch(src['url']);f=feedparser.parse(raw)
   if not f.entries:raise ValueError('No feed entries')
   ok+=1;n=0
   for e in f.entries:
    t=clean(e.get('title'));s=clean(e.get('summary'));u=e.get('link','');d=e.get('published_parsed') or e.get('updated_parsed')
    if not d or not t or urlsplit(u).scheme!='https':continue
    host=urlsplit(u).hostname or '';base=(urlsplit(src['url']).hostname or '').removeprefix('www.')
    if src.get('search'):
     u=resolve_search(u)
     if not approved(u):continue
    elif not (host==base or host.endswith('.'+base)):continue
    date=datetime.fromtimestamp(calendar.timegm(d),timezone.utc);r=classify(t,s)
    cg=bool(re.search(r'coast guard|uscg',t+' '+s,re.I))
    if not r or not now-timedelta(days=180 if cg else 90)<=date<=now+timedelta(days=1):continue
    n+=1;score=10 if re.search(r'coast guard|uscg',t+' '+s,re.I) else 3 if federal(u) else 1
    pool.append((dict(title=t,summary=(s if len(s)<=420 else s[:417].rsplit(" ",1)[0]+"…"),url=u,source=(e.get('source',{}).get('title') or host.removeprefix('www.')) if src.get('search') else src['name'],date=date.strftime('%Y-%m-%d'),category=r[0],score=score),e))
   print(src['name'],len(f.entries),'entries;',n,'qualified; parser warning:',bool(f.bozo))
  except Exception as ex:print(src['name'],'FAILED:',ex)
 # Recover last deployed articles, if available, rather than losing them on each run.
 try:
  raw,_,_=fetch('https://cga-cek.github.io/cee-news-display/news.json');old=json.loads(raw)
  for a in old.get('items',[]):
   date=datetime.strptime(a['date'],'%Y-%m-%d').replace(tzinfo=timezone.utc)
   cg=bool(re.search(r'coast guard|uscg',a['title']+' '+a.get('summary',''),re.I))
   if a.get('project') and authorized(a['url']):
    pool.append((a,{}));continue
   if a.get('source')=='MyCG' and authorized(a['url']) and now-timedelta(days=365)<=date<=now:
    a['score']=25;pool.append((a,{}));continue
   if approved(a['url']) and classify(a['title'],a.get('summary','')) and now-timedelta(days=180 if cg else 90)<=date<=now:
    a['score']=10 if cg else 3 if federal(a['url']) else 1;pool.append((a,{}))
 except Exception as ex:print('Previous collection unavailable:',ex)
 items=[];counts=Counter();images=set()
 for a,e in sorted(pool,key=lambda p:(p[0]['score'],p[0].get('extractor_version')=='5.3',p[0]['date']),reverse=True):
  if (not a.get("project") and counts[a['source']]>=4) or any(a['url']==b['url'] or duplicate(a['title'],b['title']) for b in items):continue
  if not article_body(a):continue
  img=image(a,e) if not a.get('image') or a.get('image_kind')=='representative' else a['image']
  a.pop('image_kind',None);a.pop('image_source_url',None)
  a.pop('image',None);a.pop('image_credit',None)
  if img and img not in images:images.add(img);a.update(image=img,image_credit=a.get('photo_credit') or a['source']+' · Article image',image_kind='article')
  else:
   fallback,credit,link=representative(a)
   if fallback:a.update(image=fallback,image_credit=credit,image_kind='representative',image_source_url=link)
  print('Selected:',a['source'],a['title'],'| image:',bool(a.get('image')));items.append(a);counts[a['source']]+=1
  if len(items)>=20:break
 items=blend(items,faculty_items(old if 'old' in locals() else {}))
 print('V6.1:',ok,'working feeds;',len(items),'unique articles;',len(images),'images')
 if not items:raise SystemExit('No qualifying articles; deployment stopped to preserve live site')
 (ROOT/'news.json').write_text(json.dumps(dict(version='6.1',updated=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),items=items),ensure_ascii=False,indent=2))

INSIGNIA='https://www.mycg.uscg.mil/News/Article/4150229/introducing-the-civil-engineering-qualification-insignia/'
ROSTER=['Brian Maggi','Hudson Jackson','Kassim Tarhini','Sharon Zelmanowitz','Dounia Elkhatib','Angel Fay','Kiera Hollenbeck','Kelli Knight','Bryon Kravchuck']
DIRECTORY='https://uscga.edu/academics/majors/civil-engineering/ce-faculty/'

def faculty_roster():
 # Refresh known names against official directory; retain baseline if layout changes.
 try:
  from bs4 import BeautifulSoup
  raw,_,_=fetch(DIRECTORY); soup=BeautifulSoup(raw,'html.parser')
  names=[]
  for node in soup.select('main h2,main h3,main h4,main li,main p'):
   t=node.get_text(' ',strip=True)
   m=re.match(r'^(?:(?:Dr|CAPT|LT)\.?\s+)?([A-Z][a-z]+(?: [A-Z][a-z]+){1,2})(?:,|$)',t)
   if m and (',' in t or m.group(1) in ROSTER) and not re.search(r'Coast Guard|Civil Engineering|United States',m.group(1)):names.append(m.group(1))
  known=[n for n in ROSTER if n in soup.get_text(' ',strip=True)]
  if len(known)>=5:return list(dict.fromkeys(known+names))[:20]
 except Exception as ex:print('Faculty directory unavailable:',ex)
 return ROSTER

def norm(s):return re.sub(r'[^a-z]','',s.lower())
def matches(name,author):
 parts=name.split(); a=author.get('author',{}).get('display_name','').split()
 return len(a)>=2 and norm(parts[0])==norm(a[0]) and norm(parts[-1])==norm(a[-1])

def faculty_items(old):
 roster=faculty_roster(); results={}
 for a in old.get('items',[]):
  if a.get('body_kind')=='faculty_spotlight' and any(n in a.get('faculty_names',[]) for n in roster):results[a['url']]=a
 # Query by author and require an Academy affiliation on that author, not a coauthor.
 for name in roster:
  try:
   works=[]
   # Author search is more reliable than searching work text.
   raw,_,_=fetch('https://api.openalex.org/authors?'+urlencode({'search':name,'per_page':5}))
   for au in json.loads(raw).get('results',[]):
    if not matches(name,{'author':au}):continue
    if not any('coast guard academy' in i.get('institution',{}).get('display_name','').lower() for i in au.get('affiliations',[])) and not any('coast guard academy' in i.get('display_name','').lower() for i in au.get('last_known_institutions',[])):continue
    raw,_,_=fetch('https://api.openalex.org/works?'+urlencode({'filter':'author.id:'+au['id'].rsplit('/',1)[-1],'per_page':15,'sort':'publication_date:desc'}));works+=json.loads(raw).get('results',[])
   for w in works:
    authors=w.get('authorships',[])
    verified=[n for n in roster if any(matches(n,a) and any('coast guard academy' in i.get('display_name','').lower() for i in a.get('institutions',[])) for a in authors)]
    if name not in verified:continue
    title=w.get('display_name');u=w.get('doi') or w.get('id');date=w.get('publication_date')
    if not title or not u or not date or w.get('is_retracted') or w.get('type') not in ('article','preprint','dissertation','book-chapter','report','proceedings-article'):continue
    if u in results:continue
    names=', '.join(a.get('author',{}).get('display_name','') for a in authors)
    venue=((w.get('primary_location') or {}).get('source') or {}).get('display_name','Published research')
    body=f'Faculty research spotlight. USCGA authors: {", ".join(verified)}.\n\nAuthors: {names}.\n\nPublication: {venue} ({date}).\n\nOriginal publication: {u}'
    a=dict(title=title,url=u,date=date,source='USCGA Faculty Research · '+', '.join(verified),category='Faculty Research Spotlight',body=body,body_kind='faculty_spotlight',faculty_names=verified,word_count=len(body.split()))
    results[u]=a
  except Exception as ex:print('Faculty discovery failed:',name,ex)
 # Rotate by UTC day among up to 40 newest verified records.
 ranked=sorted(results.values(),key=lambda a:a['date'],reverse=True)[:40]
 if ranked:
  offset=(datetime.now(timezone.utc).date().toordinal()*5)%len(ranked); ranked=ranked[offset:]+ranked[:offset]
 for a in ranked[:8]:
  if not a.get('image'):
   img,credit,link=representative(a)
   if img:a.update(image=img,image_credit=credit,image_kind='representative',image_source_url=link)
 return ranked[:8]

def blend(news,faculty):
 out=[];f=iter(faculty)
 for i,a in enumerate(news):
  out.append(a)
  if i%2==1:
   b=next(f,None)
   if b:out.append(b)
 if not news:out.extend(f)
 return out

if __name__=='__main__':collect()
