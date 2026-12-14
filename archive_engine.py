import json, re, hashlib, random
from datetime import datetime, timezone
from difflib import SequenceMatcher
from urllib.parse import urlsplit, urlunsplit
DEFAULT={'reading_wpm':300,'edition_size':30,'max_new_per_run':35,'abstract_threshold_words':750,'featured':['introducing-the-civil-engineering-qualification-insignia'],'excluded_urls':[]}
def config(root):
 return dict(DEFAULT,**json.loads((root/'config.json').read_text())) if (root/'config.json').exists() else DEFAULT.copy()
def read_archive(root):
 for name in ['archive.json','article-cache.json']:
  if (root/name).exists():return json.loads((root/name).read_text())
 return {'items':[]}
def key(a):
 u=urlsplit(a.get('url',''));return urlunsplit((u.scheme,u.netloc.lower(),u.path.rstrip('/'),'','')).lower()
def valid(a):
 return a.get('extractor_version')=='6.4' and a.get('body_kind') in ('full_release','abstract') and len(a.get('body','').split())>=40 and bool(a.get('url'))
def merge(old,new):
 out={}; hashes=set(); now=datetime.now(timezone.utc).isoformat()
 for a in old.get('items',[])+new:
  if not valid(a):continue
  a=dict(a);k=key(a);h=hashlib.sha256(' '.join(a['body'].lower().split()).encode()).hexdigest()
  if k in out or h in hashes:continue
  a.setdefault('discovered',now);a['id']=hashlib.sha256(k.encode()).hexdigest()[:20];out[k]=a;hashes.add(h)
 return {'items':list(out.values())}
def save_archive(root,a):
 p=root/'archive.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(a,ensure_ascii=False,indent=2));tmp.replace(p)
def edition(archive,c):
 now=datetime.now(timezone.utc);rng=random.Random(now.date().isoformat()); groups=[[],[],[],[]]; featured=[]
 for a in archive['items']:
  if a['url'] in c['excluded_urls']:continue
  if any(x in a['url'] for x in c['featured']):featured.append(a);continue
  cg=bool(re.search('coast guard|mycg|uscg',a.get('source','')+' '+a['title'],re.I))
  recent=(a.get('date','')>=str(now.date().replace(year=now.year-1)) if not (now.month==2 and now.day==29) else True)
  groups[1 if a.get('faculty_names') else 0 if cg and recent else 2 if cg else 3].append(a)
 for g in groups:rng.shuffle(g)
 out=featured[:]; pattern=[0,1,0,2,3,0,1,2,0,1,3,0,2,1,0,3,2,0,1,0]
 while any(groups) and len(out)<c['edition_size']:
  for i in pattern:
   if groups[i] and len(out)<c['edition_size']:out.append(groups[i].pop())
 return out
