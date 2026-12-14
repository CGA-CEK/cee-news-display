import json,re,html,calendar,urllib.request,urllib.error,urllib.robotparser,hashlib,os
from functools import lru_cache
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit,urljoin,urlencode,parse_qs
from difflib import SequenceMatcher
from collections import Counter
from html.parser import HTMLParser
import feedparser
from archive_engine import merge, edition, read_archive, config, save_archive
ROOT=Path(__file__).resolve().parent
RULES=[('Environmental engineering',r'wastewater|water treatment|stormwater|pfas|groundwater remediation|oil spill (?:cleanup|clean.up|remediation|response)|pollution (?:control|remediation)|contaminated (?:soil|water|sediment)|water quality','Treatment and remediation support marine environmental protection and installation compliance.'),('Coastal and water resources',r'dredg\w*|seawalls?|breakwaters?|shoreline (?:restoration|protection|stabilization)|coastal (?:resilience|erosion|flooding|protection)|flood (?:mitigation|protection|barrier)|beach nourishment','Coastal and hydraulic engineering support navigable waterways and resilient shore facilities.'),('Shore infrastructure',r'piers?|wharves|wharf|dry docks?|port (?:expansion|modernization|infrastructure)|waterfront (?:construction|infrastructure|facilit\w*)|bridge (?:construction|replacement|repair|design|collapse)|shore infrastructure|shore facilities|cutter berthing|homeport infrastructure|fuel pier|bulkheads?|runway recapitalization|(?:base|station|hangar|facility|installation) (?:construction|modernization|replacement)|military construction','Civil engineering supports safe shore facilities and operational readiness.'),('Geotechnical engineering',r'pile driving|deep foundations?|soil stabilization|slope stability|geotechnical|sediment remediation','Geotechnical engineering supports stable foundations and safe shore facilities.')]
RULES.extend([('Structural engineering',r'bridge|structural engineering|seismic retrofit|structural failure',''),('Transportation',r'road construction|highway|transportation infrastructure',''),('Materials',r'concrete|cement|steel corrosion|construction materials',''),('Water resources',r'hydrology|flooding|dam safety|water resources',''),('Engineering ethics',r'engineering ethics|engineering failure','')])
CONTEXT=r'\b(?:coast guard|uscg|navy|naval|military|maritime|coastal|waterfront|harbou?r|ports?|waterways?|piers?|wharf|dredg\w*|seawalls?|oil spill|marine|ocean|shoreline|breakwater|river|estuary|installation)\b'
EXCLUDE=r'\b(?:pay raises?|recruiting|commissioning ceremony|drug interdiction|migrant interdiction|missile test|election|sports)\b'
STOP=set('the a an of to in on for and at by with from new us u s coast guard army corps engineers project news says will after over'.split())
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
STATS=Counter()
UA='CEE educational news reader/6.6'
@lru_cache(maxsize=512)
def fetch(u):
 try:
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':UA,'Accept':'*/*'}),timeout=15) as r:return r.read(8000000),r.geturl(),r.headers.get_content_type()
 except urllib.error.HTTPError as ex:
  STATS['HTTP '+str(ex.code)]+=1
  raise

def rendered(u):
 # Rendering is for accessible HTML, not for overriding a refusal.
 raw,final,typ=fetch(u)
 if typ!='text/html' or not authorized(final):return raw,final,typ
 try:
  robots=urllib.robotparser.RobotFileParser(); origin=urlsplit(final)
  data,_,_=fetch(origin.scheme+'://'+origin.netloc+'/robots.txt');robots.parse(data.decode(errors='replace').splitlines())
  if not robots.can_fetch(UA,final):return raw,final,typ
  from playwright.sync_api import sync_playwright
  with sync_playwright() as pw:
   browser=pw.chromium.launch(headless=True);page=browser.new_page(user_agent=UA)
   response=page.goto(final,wait_until='domcontentloaded',timeout=15000)
   if response and response.ok and authorized(page.url):
    page.wait_for_timeout(800); result=page.content().encode(),page.url,'text/html';STATS['browser rendered']+=1;browser.close();return result
   browser.close()
 except Exception as ex:print('Browser fallback unavailable:',ex)
 return raw,final,typ

def alternatives(title):
 try:
  raw,_,_=fetch('https://www.bing.com/news/search?'+urlencode({'q':'"'+title+'" (site:uscg.mil OR site:content.govdelivery.com OR site:reed.senate.gov)','format':'rss'}))
  for e in feedparser.parse(raw).entries[:8]:
   u=resolve_search(e.get('link',''))
   if authorized(u) and SequenceMatcher(None,clean(e.get('title')).lower(),title.lower()).ratio()>=.86:yield u
 except Exception as ex:print('Alternate discovery:',ex)

def classify(t,s):
 if re.search(EXCLUDE,t,re.I):return None
 return next((r for r in RULES if re.search(r[1],t+' '+s,re.I)),None)
def duplicate(a,b):
 x=set(re.findall(r'[a-z0-9]+',a.lower()))-STOP;y=set(re.findall(r'[a-z0-9]+',b.lower()))-STOP;n=len(x&y)
 return SequenceMatcher(None,a.lower(),b.lower()).ratio()>=.74 or (n>=3 and (n/max(1,len(x|y))>=.45 or n/max(1,min(len(x),len(y)))>=.8))
def federal(u):return urlsplit(u).scheme=='https' and (urlsplit(u).hostname or '').endswith(('.gov','.mil'))
def image(a,e):
 from bs4 import BeautifulSoup
 candidates=[]
 def add(v):
  if isinstance(v,str) and v:candidates.append(v)
  elif isinstance(v,list):
   for x in v:add(x)
  elif isinstance(v,dict):add(v.get('contentUrl') or v.get('url'))
 def scan(node):
  for key in ('data-src','data-original','data-lazy-src','src'):add(node.get(key))
  for key in ('srcset','data-srcset'):
   for part in reversed((node.get(key) or '').split(',')):
    if part.strip():add(part.strip().split()[0])
 base=a.get('body_source',a['url'])
 try:
  raw,base,_=fetch(base);doc=BeautifulSoup(raw,'html.parser')
  for n in doc.select('meta[property="og:image"],meta[property="og:image:secure_url"],meta[name="twitter:image"],link[rel="image_src"]'):add(n.get('content') or n.get('href'))
  def walk(obj):
   if isinstance(obj,dict):
    if 'article' in str(obj.get('@type','')).lower():add(obj.get('image'))
    for v in obj.values():walk(v)
   elif isinstance(obj,list):
    for v in obj:walk(v)
  for n in doc.select('script[type="application/ld+json"]'):
   try:walk(json.loads(n.get_text()))
   except ValueError:pass
  for n in doc.select('article img, article source, [itemprop="articleBody"] img, .article-body img, .article-content img, .news-content img, .field--name-body img, .article-image img, .article-image source, .article-photo img, .dnnArticle img, figure img, .captioned-image img, .article-image a[href]'):
   if n.name=='a':add(n.get('href'))
   else:scan(n)
 except Exception as ex:print('Article image discovery failed:',ex)
 for m in e.get('media_content',[])+e.get('media_thumbnail',[])+e.get('enclosures',[]):
  if not str(m.get('type','')).startswith(('video/','audio/')):add(m.get('url') or m.get('href'))
 for v in [e.get('summary','')]+[x.get('value','') for x in e.get('content',[])]:
  for n in BeautifulSoup(v,'html.parser').select('img,source'):scan(n)
 for v in dict.fromkeys(candidates):
  u=urljoin(base,v)
  if urlsplit(u).scheme!='https' or re.search(r'logo|banner|seal|placeholder|default|\.svg|tracking|pixel|avatar|icon',u,re.I):continue
  # Only government-hosted images on government releases; scholarly text license does not automatically cover images.
  if not authorized(base) or not federal(u):continue
  try:
   raw,final,typ=fetch(u)
   if federal(final) and len(raw)>5000 and (raw.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')) or raw[:4]==b'RIFF' and raw[8:12]==b'WEBP'):
    return final
  except Exception as ex:print('Image unavailable:',u,ex)
 return ''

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
     if not date or not (date<=now.date()):continue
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
 for selector in ['[itemprop="articleBody"]','.field--name-body','.press-release-content','.news-content','.article-body','.article-content','.bulletin-content','#bulletin-content','.govdelivery_content','td.gd_publisher_content','[class*="bulletin-body"]','article','.article-body-content','.article-text','.article-content-body']:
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
  if n<minimum or len(re.findall(r'https?://',body))>n/15 or re.search(r'copyright|all rights reserved|reprinted with permission|associated press|reuters|subscribe to continue|read more at|access denied',body,re.I):continue
  if body.endswith(('…','...')) or (preview and clean(body).startswith(preview) and n<=len(preview.split())+40):continue
  valid.append((method,body))
 if not valid:return None
 # Prefer explicit article markup; otherwise use extraction with the most text.
 explicit=[v for v in valid if v[0] in ('JSON-LD','[itemprop="articleBody"]')]
 method,body=max(explicit or valid,key=lambda v:len(v[1].split()))
 return method,body

def published_abstract(doc):
 for node in doc.select('[itemprop="abstract"], section.abstract, #abstract, .article-abstract, .abstract, [role="doc-abstract"]'):
  text=node.get_text(' ',strip=True)
  text=re.sub(r'^abstract\s*[:–—]?\s*','',text,flags=re.I)
  if 40<=len(text.split())<=750 and not text.endswith(('…','...')) and not re.search(r'read more|subscribe to|purchase access',text,re.I):return text
 return ''

def choose_text(body, abstract):
 if len(body.split())>750 and abstract:return abstract,'abstract'
 return body,'full_release'

def primary_body(a):
 u=a['url']
 if not authorized(u):return False
 if a.get('body_kind') in ('full_release','abstract') and a.get('extractor_version')=='6.4' and len(a.get('body','').split())>=90:
  print('Retained prior article:',len(a['body'].split()),'words',u);return True
 try:
  raw,final,_=fetch(u)
  if not authorized(final):return False
  result=extract_body(raw,final,a.get('summary',''))
  if not result:
   raw,final,_=rendered(u);result=extract_body(raw,final,a.get('summary',''))
  if not result:STATS['full text rejected']+=1;return False
  method,body=result
  from bs4 import BeautifulSoup
  doc=BeautifulSoup(raw,'html.parser')
  body,kind=choose_text(body,published_abstract(doc))
  title=doc.select_one('meta[property="og:title"]')
  if title and title.get('content'):a['title']=title['content'].strip()
  a.update(body=body,body_kind=kind,body_source=final,extractor_version='6.4',word_count=len(body.split()),extraction_method=method)
  print('Article extracted:',a['word_count'],'words via',method, u);return True
 except Exception as ex:print('Full text unavailable:',u,ex);return False

def article_body(a):
 if primary_body(a):return True
 if not authorized(a['url']):STATS['rights or source rejected']+=1;return False
 for u in alternatives(a['title']):
  if u==a['url']:continue
  candidate=dict(a,url=u)
  if primary_body(candidate):
   candidate['url']=a['url'];a.update(candidate);STATS['alternate recovered']+=1;return True
 return False

def cache_image(u):
 try:
  raw,final,_=fetch(u)
  ext='jpg' if raw.startswith(b'\xff\xd8\xff') else 'png' if raw.startswith(b'\x89PNG') else 'webp' if raw[:4]==b'RIFF' and raw[8:12]==b'WEBP' else None
  if not ext or not federal(final):return ''
  folder=ROOT/'article-images';folder.mkdir(exist_ok=True)
  name=hashlib.sha256(raw).hexdigest()+'.'+ext;(folder/name).write_bytes(raw);return 'article-images/'+name
 except Exception:return ''


def collect():
 print('CEE News Collector V6.6'); now=datetime.now(timezone.utc); pool=[(a,{}) for a in json.loads((ROOT/"projects.json").read_text())]; ok=0
 pool.append((dict(title="Introducing the Civil Engineering Qualification Insignia",url=INSIGNIA,source="MyCG · LCDR Cory Fagan",date="2025-04-09",category="CE Qualification Insignia",score=100,project=True),{}))
 pool.extend(mycg_items(now))
 for src in json.loads((ROOT/'sources.json').read_text())+list(discovery()):
  try:
   raw,_,_=fetch(src['url']);f=feedparser.parse(raw)
   if not f.entries:raise ValueError('No feed entries')
   ok+=1;n=0
   for e in f.entries:
    STATS['feed entries discovered']+=1
    t=clean(e.get('title'));s=clean(e.get('summary'));u=e.get('link','');d=e.get('published_parsed') or e.get('updated_parsed')
    if not d or not t or urlsplit(u).scheme!='https':continue
    host=urlsplit(u).hostname or '';base=(urlsplit(src['url']).hostname or '').removeprefix('www.')
    if src.get('search'):
     u=resolve_search(u)
     if not approved(u):continue
    elif not (host==base or host.endswith('.'+base)):continue
    date=datetime.fromtimestamp(calendar.timegm(d),timezone.utc);r=classify(t,s)
    cg=bool(re.search(r'coast guard|uscg',t+' '+s,re.I))
    if not r:STATS['relevance rejected']+=1;continue
    if not now-timedelta(days=36500 if cg else 365)<=date<=now+timedelta(days=1):STATS['age rejected']+=1;continue
    n+=1;score=10 if re.search(r'coast guard|uscg',t+' '+s,re.I) else 3 if federal(u) else 1
    pool.append((dict(title=t,summary=(s if len(s)<=420 else s[:417].rsplit(" ",1)[0]+"…"),url=u,source=(e.get('source',{}).get('title') or host.removeprefix('www.')) if src.get('search') else src['name'],date=date.strftime('%Y-%m-%d'),category=r[0],score=score),e))
   print(src['name'],len(f.entries),'entries;',n,'qualified; parser warning:',bool(f.bozo))
  except Exception as ex:print(src['name'],'FAILED:',ex)
 # Recover last deployed articles, if available, rather than losing them on each run.
 try:
  old=read_archive(ROOT)
  if not old['items']:
   try:old=json.loads(fetch('https://cga-cek.github.io/cee-news-display/news.json')[0])
   except Exception:pass
  for a in old.get('items',[]):
   if a.get('faculty_names'):continue
   date=datetime.strptime(a['date'],'%Y-%m-%d').replace(tzinfo=timezone.utc)
   cg=bool(re.search(r'coast guard|uscg',a['title']+' '+a.get('summary',''),re.I))
   if a.get('project') and authorized(a['url']):
    pool.append((a,{}));continue
   if a.get('source')=='MyCG' and authorized(a['url']) and date<=now:
    a['score']=25;pool.append((a,{}));continue
   if approved(a['url']) and classify(a['title'],a.get('summary','')) and now-timedelta(days=36500 if cg else 365)<=date<=now:
    a['score']=10 if cg else 3 if federal(a['url']) else 1;pool.append((a,{}))
 except Exception as ex:print('Previous collection unavailable:',ex)
 items=[];counts=Counter();images=set()
 for a,e in sorted(pool,key=lambda p:(p[0]['score'],p[0].get('extractor_version')=='6.4',p[0]['date']),reverse=True):
  if any(a['url']==b['url'] or duplicate(a['title'],b['title']) for b in items):continue
  if any(a['url']==b['url'] for b in old.get('items',[])):continue
  if not article_body(a):continue
  img=image(a,e)
  if img:img=cache_image(img) or img
  elif a.get('image_kind')=='article' and str(a.get('image','')).startswith('article-images/') and (ROOT/a['image']).is_file():img=a['image']
  a.pop('image_kind',None);a.pop('image_source_url',None)
  a.pop('image',None);a.pop('image_credit',None)
  if img and img not in images:images.add(img);a.update(image=img,image_credit=a.get('photo_credit') or a['source']+' · Article image',image_kind='article')
  print('Selected:',a['source'],a['title'],'| image:',bool(a.get('image')));items.append(a);counts[a['source']]+=1
  if len(items)>=config(ROOT)['max_new_per_run']:break
 items.extend(faculty_items(old if 'old' in locals() else {}))
 archive=merge(old if 'old' in locals() else {},items)
 save_archive(ROOT,archive)
 items=edition(archive,config(ROOT))
 STATS['published']=len(items);STATS['archive total']=len(archive['items']);STATS['new candidates']=len(pool)
 (ROOT/'collection-report.json').write_text(json.dumps(dict(STATS),indent=2))
 if not items:raise SystemExit('No qualifying articles; deployment stopped')
 (ROOT/'news.json').write_text(json.dumps(dict(version='7.0',updated=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),items=items),ensure_ascii=False,indent=2))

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

def indexed_abstract(w):
 idx=w.get('abstract_inverted_index') or {};positions={}
 for word, offsets in idx.items():
  for i in offsets:positions[i]=word
 if not positions or set(positions)!=set(range(len(positions))):return ''
 text=' '.join(positions[i] for i in range(len(positions)))
 return text if 40<=len(positions)<=750 and not text.endswith(('…','...')) else ''

def long_paper(w):
 # Page ranges are evidence, not a measured word count.
 b=w.get('biblio') or {}
 try:return int(b['last_page'])-int(b['first_page'])+1>=5
 except (ValueError,TypeError,KeyError):return w.get('type')=='dissertation'

def faculty_abstract(w,title,u,date,names,verified,loc,abstract,final):
 STATS['faculty abstract recovered']+=1
 return dict(title=title,url=u,date=date,source='USCGA Faculty Research · '+names+' · '+loc['license'],category='Faculty Research',body=abstract,body_kind='abstract',faculty_names=verified,word_count=len(abstract.split()),body_source=final,extractor_version='6.4',license=loc['license'],length_basis='estimated from publication page range or dissertation type')

def faculty_items(old):
 roster=faculty_roster(); results={a['url']:a for a in old.get('items',[]) if a.get('faculty_names') and a.get('license') in ('cc-by','cc0','public-domain') and a.get('body_kind') in ('abstract','full_release') and a.get('body')}
 # Query by author and require an Academy affiliation on that author, not a coauthor.
 for name in roster:
  try:
   works=[]
   # Author search is more reliable than searching work text.
   raw,_,_=fetch('https://api.openalex.org/authors?'+urlencode({'search':name,'per_page':5}))
   for au in json.loads(raw).get('results',[]):
    if not matches(name,{'author':au}):continue
    if not any('coast guard academy' in i.get('institution',{}).get('display_name','').lower() for i in au.get('affiliations',[])) and not any('coast guard academy' in i.get('display_name','').lower() for i in au.get('last_known_institutions',[])):continue
    raw,_,_=fetch('https://api.openalex.org/works?'+urlencode({'filter':'author.id:'+au['id'].rsplit('/',1)[-1],'per_page':50,'sort':'publication_date:desc'}));works+=json.loads(raw).get('results',[])
   for w in works:
    authors=w.get('authorships',[])
    verified=[n for n in roster if any(matches(n,a) and any('coast guard academy' in i.get('display_name','').lower() for i in a.get('institutions',[])) for a in authors)]
    if name not in verified:continue
    title=w.get('display_name');u=w.get('doi') or w.get('id');date=w.get('publication_date')
    if not title or not u or not date or w.get('is_retracted') or w.get('type') not in ('article','preprint','dissertation','book-chapter','report','proceedings-article'):continue
    if u in results:continue
    names=', '.join(a.get('author',{}).get('display_name','') for a in authors)
    venue=((w.get('primary_location') or {}).get('source') or {}).get('display_name','Published research')
    a=None
    for loc in [w.get('best_oa_location') or {}]+w.get('locations',[]):
     if loc.get('license') not in ('cc-by','cc0','public-domain'):continue
     landing=loc.get('landing_page_url') or ''
     if not landing.startswith('https://'):continue
     try:
      raw,final,typ=fetch(landing)
      if typ not in ('text/html','application/xhtml+xml'):continue
      from bs4 import BeautifulSoup
      doc=BeautifulSoup(raw,'html.parser')
      abstract=published_abstract(doc)
      # Require explicit full article markup, not generic landing page or abstract.
      node=doc.select_one('[itemprop="articleBody"], #article-body, .article-body, .article__body, .fulltext, .full-text')
      if not node:
       if abstract and long_paper(w):
        a=faculty_abstract(w,title,u,date,names,verified,loc,abstract,final);break
       continue
      for x in node.select('nav,aside,script,style,.abstract,.related-content'):x.decompose()
      body='\n\n'.join(x.get_text(' ',strip=True) for x in node.select('h2,h3,h4,p,li,table') if not x.find_parent(['p','li','table']))
      if len(body.split())<90 or not re.search(r'\b(?:conclusions?|discussion|results)\b',body,re.I) or re.search(r'subscribe to continue|purchase access|read the full article',body,re.I):continue
      body,kind=choose_text(body,abstract)
      a=dict(title=title,url=u,date=date,source='USCGA Faculty Research · '+names+' · '+loc['license'],category='Faculty Research',body=body,body_kind=kind,faculty_names=verified,word_count=len(body.split()),body_source=final,extractor_version='6.4',license=loc['license'])
      break
     except Exception as ex:print('Faculty full text unavailable:',landing,ex)
    if not a:
     for loc in w.get('locations',[]):
      if loc.get('license') not in ('cc-by','cc0','public-domain'):continue
      abstract=indexed_abstract(w)
      if abstract and long_paper(w):
       a=faculty_abstract(w,title,u,date,names,verified,loc,abstract,loc.get('landing_page_url') or u);break
    if not a:STATS['faculty text unavailable']+=1;continue
    results[u]=a
  except Exception as ex:print('Faculty discovery failed:',name,ex)
 # Rotate by UTC day among up to 40 newest verified records.
 ranked=sorted(results.values(),key=lambda a:a['date'],reverse=True)
 if ranked:
  offset=(datetime.now(timezone.utc).date().toordinal()*5)%len(ranked); ranked=ranked[offset:]+ranked[:offset]
 return list(results.values())

def blend(news,faculty):
 out=[];f=iter(faculty)
 for i,a in enumerate(news):
  out.append(a)
  if i%2==1:
   b=next(f,None)
   if b:out.append(b)
 out.extend(f)
 return out

if __name__=='__main__':collect()
