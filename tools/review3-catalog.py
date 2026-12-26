"""Maintainer feedback revision. Run on a text-only checkout; never push automatically."""
import argparse,base64,collections,gzip,hashlib,json,re,runpy,sys,unicodedata
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
namesmod=runpy.run_path(str(HERE/'review3-names.py'))
award=runpy.run_path(str(HERE/'review3-awards.py'))['award_list']
FIELDS=('title','subtitle','summary','body','story_headings')
NAMED=namesmod['KINDS']
SHARDS=12
BAD=re.compile(r"[ÌÏŞęňїŔ]|[ÕÓÒÈòèøÃÁÂÔÍ]\s*[sS]\b|[a-z]Ñ\b")
YEAR=re.compile(r'(?<!\d)(?:1[4-9]\d{2}|20\d{2})(?!\d)')
HYPHEN=re.compile(r'(?<=\w)-[ \t]+(?=\w)')
ABBR=re.compile(r"(?i)(?:\b(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|Prof|Inc|Ltd|Co|Corp|etc|e\.g|i\.e|vs|No|Vol|Fig)\.|\b[A-Z]\.)$")
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def hashtext(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()
def norm(s):return namesmod['norm'](s)
def canonical(d):return hashlib.sha256(json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def spacing(s):
 return HYPHEN.sub('-',s)
def split_sentences(s):
 # Keep each original sentence as a translation unit; no sentence may vanish.
 spans=[];start=0
 for m in re.finditer(r'(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ“"‘])',s):
  previous=s[start:m.start()]
  if ABBR.search(previous):continue
  spans.append((start,m.start()));start=m.end()
 spans.append((start,len(s)))
 return [(a,b,s[a:b]) for a,b in spans if s[a:b].strip()]
def years(s):return set(YEAR.findall(s))
def exact_names(pairs,t):
 normalized=norm(t)
 return [n for _,_,n in pairs if norm(n) not in normalized]
def corruption(s,t):
 # Exclude legitimate characters copied from source, and avoid uppercase accents in Portuguese.
 return any(m.group() not in s for m in BAD.finditer(t))
def field_owner(o):
 return o['fields']['title'] if not o.get('feature') and o['kind'] in NAMED else None
def get(doc,k,f,i):
 e=doc['entries'][k][f];return e[i] if isinstance(e,list) else e
def setv(doc,k,f,i,value):
 e=doc['entries'][k]
 if isinstance(e[f],list):e[f][i]=value
 else:e[f]=value
def sources():
 root=Path('target')
 row=next(x for x in read(root/'source-data.json')['compressed_files'] if x['path']=='content/catalog.json')
 raw=gzip.decompress((root/row['archive']).read_bytes())
 assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 catalogs=[json.loads(raw),read(root/'content/human-history.json')]
 projection=runpy.run_path(str(root/'tools/project-reviewed-locales.py')); owners={}
 for c in catalogs:
  for e in c['entries']:
   for i,o in enumerate([e,*e.get('editorial_features',[])]):
    owners[o['id']]={'kind':o.get('kind',e.get('kind','')),'feature':i>0,'fields':projection['source_fields'](o),'sha':projection['source_hash'](o)}
 return owners,projection,catalogs
def prepare(local=False):
 if local:
  owners=read('pt-full-source.json')['owners'];doc=read('grammar-final-source.json')
 else:
  owners,projection,catalogs=sources()
  doc=read('previous/pt-source-revision.json')
  for k,f,i,h,value in json.loads(gzip.decompress(base64.b64decode((HERE/'review3-v2-delta.b64').read_text()))):
   assert hashtext(get(doc,k,f,i))==h,(k,f,i)
   setv(doc,k,f,i,value)
  runtime,audit=projection['project'](doc,catalogs,'pt')
  assert canonical(runtime)=='6a4d30a3331ed17026b1c93dec8b7480a53304b720c64035ef4e4a73c5684c11',canonical(runtime)
 assert set(doc['entries'])==set(owners) and len(owners)==2922
 finder=namesmod['Names'](owners)
 tasks=[];changes=collections.Counter();reason=collections.Counter();lists=0;lines=0
 for k,o in owners.items():
  assert doc['entries'][k]['provenance']['source_fields_sha256']==o['sha']
  own=field_owner(o)
  for f,src in o['fields'].items():
   if f not in FIELDS:continue
   old=doc['entries'][k][f]
   arr=src if isinstance(src,list) else [src];dest=old if isinstance(old,list) else [old]
   assert len(arr)==len(dest)
   for i,(s,t) in enumerate(zip(arr,dest)):
    if not s:continue
    if f=='title' and own is not None:
     if t!=s:setv(doc,k,f,i,s);changes['official_titles']+=1
     continue
    fixed=award(s,k) if f=='body' else None
    if fixed is not None:
     assert fixed.count('\n')==s.count('\n')
     assert all(a.split('\n',1)[1]==b.split('\n',1)[1] for a,b in zip(s.split('\n\n'),fixed.split('\n\n')))
     setv(doc,k,f,i,fixed);lists+=1;lines+=s.count('\n');continue
    t2=spacing(t)
    if t2!=t:setv(doc,k,f,i,t2);changes['hyphen']+=1
    t=t2
    # Preserve the directly user-reviewed Castlevania article.
    if k=='wikipedia-756296' and f in ('summary','body','story_headings'):
     # Multiline paragraph was reviewed, but still require exact separators.
     if s.count('\n')==t.count('\n') and not (years(s)-years(t)):continue
    flags=[]
    if '\n' in s: flags.append('multiline') # reconstruct every line, not just count mismatches
    miss=finder.missing(s,t,own)
    if miss:flags.append('recognized_name')
    if years(s)-years(t):flags.append('year')
    sl=len(split_sentences(s));tl=len(split_sentences(t))
    if len(s)>100 and len(t)<len(s)*0.83:flags.append('short')
    if sl>tl+1 and sl>=3:flags.append('sentence_count')
    if len(s)>750:flags.append('long_check')
    if corruption(s,t):flags.append('unicode')
    if s.strip()==t.strip() and len(s.split())>10:flags.append('unchanged')
    if not flags:continue
    reason.update(flags);units=[]
    # Per original physical line. Store delimiters exactly.
    for li,line in enumerate(re.split(r'(\r?\n+)',s)):
     if not line or re.fullmatch(r'\r?\n+',line):
      units.append({'separator':line});continue
     # Normalize apostrophes only within prose; official names restored from the original source.
     segs=[]
     for a,b,part in split_sentences(line):
      pnames=finder.spans(part,own)
      segs.append({'source':part,'names':pnames})
     if not segs:units.append({'separator':line})
     else:units.append({'segments':segs})
    tasks.append({'id':k,'field':f,'index':i,'source':s,'old':t,'units':units,'flags':flags})
 groups=[[] for _ in range(SHARDS)];loads=[0]*SHARDS
 for t in sorted(tasks,key=lambda t:len(t['source']),reverse=True):
  i=min(range(SHARDS),key=lambda i:loads[i]);groups[i].append(t);loads[i]+=len(t['source'])
 print('Preparation:',len(tasks),'fields; reason',dict(reason),'list paragraphs',lists,'source list newlines',lines,'title/hyphen edits',dict(changes),'shard chars',loads,flush=True)
 if local:return
 write('input/data.json',{'owners':owners,'document':doc,'groups':groups,'counts':{'target_fields':len(tasks),'triggers':dict(reason),'awards_lists':lists,'awards_newlines':lines,'direct_edits':dict(changes)}})
def valid(s,t,ns):
 if not t.strip() or '\0' in t or '\n' in t or exact_names(ns,t) or years(s)-years(t):return False
 if len(s)>90 and not 0.62<=len(t)/len(s)<=2.7:return False
 if corruption(s,t):return False
 if re.search(r'98765\d{3}',t) and not re.search(r'98765\d{3}',s):return False
 if len(s.split())>=12 and norm(s).strip()==norm(t).strip():return False
 return True
def masked(s,ns,style=0):
 out=[];last=0;mapping=[]
 for j,(a,b,name) in enumerate(ns):
  marker=f'98765{j:03d}' if style==0 else f'XQ{j:03d}QX'
  assert marker not in s
  out.extend([norm(s[last:a]),marker]);last=b;mapping.append((marker,name))
 out.append(norm(s[last:]))
 return ''.join(out),mapping
def restore(t,mapping):
 for marker,name in mapping:
  if t.count(marker)!=1:return None
  # A preserved English possessive after a synthetic name is not an acceptable translation.
  if re.search(re.escape(marker)+r"\s*['’]\s*s\b",t):return None
  t=t.replace(marker,name)
 return spacing(t)
def translate(shard):
 x=read('input/data.json');tasks=x['groups'][shard]
 T=runpy.run_path(str(HERE/'pt-br-full-catalog.py'))['Translator'](Path('model'))
 def render(texts):
  parts={s:T.split(s) for s in set(texts) if s.strip()}
  pending=list(dict.fromkeys(p for pp in parts.values() for p in pp))
  tr=T.translate(pending)
  return {s:spacing(' '.join(tr[p] for p in pp)) for s,pp in parts.items()}
 out=[]; stats=collections.Counter()
 for offset in range(0,len(tasks),18):
  group=tasks[offset:offset+18];segs=[z for t in group for u in t['units'] for z in u.get('segments',[])]
  sources=[norm(z['source']) for z in segs]
  plain=render(sources)
  retry=[]
  for z in segs:
   s=z['source'];ns=z['names'];v=plain[norm(s)]
   if valid(s,v,ns): z['new']=v;stats['plain']+=1
   else:
    z['new']=None; retry.append(z)
  # Two reversible sentinel styles; no output accepted without full restoration.
  for style in (0,1):
   todo=[(z,*masked(z['source'],z['names'],style)) for z in retry if z['new'] is None and z['names']]
   r=render([s for z,s,mp in todo])
   for z,s,mp in todo:
    v=restore(r[s],mp)
    if v is not None and valid(z['source'],v,z['names']):z['new']=v;stats['masked']+=1
  # For remaining problematic units, split by protected names and sentence clauses.
  # This guarantees source names survive, but requires review for grammar.
  todo=[]
  for z in retry:
   if z['new'] is not None:continue
   s=z['source'];ns=z['names']; parts=[];last=0
   for a,b,name in ns:
    parts.append(('text',s[last:a]));parts.append(('name',name));last=b
   parts.append(('text',s[last:]))
   if not ns:
    # Smaller clause chunks avoid silent omissions. Preserve punctuation.
    parts=[]
    for p in re.split(r'([,;:]\s+)',s):
     parts.append(('separator' if re.fullmatch(r'[,;:]\s+',p) else 'text',p))
   todo.append((z,parts))
  def transfrag(s):return bool(re.search(r'[A-Za-z]{2,}',s))
  frags=list(dict.fromkeys(norm(s.strip()) for z,parts in todo for kind,s in parts if kind=='text' and transfrag(s)))
  fragoutputs=render(frags) if frags else {}
  for z,parts in todo:
   values=[]
   for kind,p in parts:
    if kind!='text' or not transfrag(p):values.append(p);continue
    lead=p[:len(p)-len(p.lstrip())];trail=p[len(p.rstrip()):]
    v=fragoutputs[norm(p.strip())]
    values.append(lead+v+trail)
   v=spacing(''.join(values))
   if valid(z['source'],v,z['names']):
    z['new']=v;z['review']='fragmented';stats['fragmented']+=1
   else:
    z['new']=v;z['review']='unresolved';stats['unresolved']+=1
  for t in group:
   final=''.join(u['separator'] if 'separator' in u else ' '.join(z['new'] for z in u['segments']) for u in t['units'])
   assert final.count('\n')==t['source'].count('\n')
   reviews=[{'source':z['source'],'candidate':z['new'],'names':[n for a,b,n in z['names']],'review':z['review']} for u in t['units'] for z in u.get('segments',[]) if 'review' in z]
   out.append({'id':t['id'],'field':t['field'],'index':t['index'],'new':final,'reviews':reviews,'flags':t['flags'],'old':t['old']})
  print('Shard',shard,'fields',min(offset+18,len(tasks)),'/',len(tasks),'stats',dict(stats),flush=True)
 write(f'parts/review3-{shard:02}.json',{'patches':out,'stats':dict(stats)})
def finalize():
 x=read('input/data.json');doc=x['document'];owners=x['owners'];patches=[];stats=collections.Counter()
 for p in sorted(Path('parts').glob('review3-*.json')):
  q=read(p);patches.extend(q['patches']);stats.update(q['stats'])
 assert len(patches)==sum(map(len,x['groups'])) and len({(p['id'],p['field'],p['index']) for p in patches})==len(patches)
 review=[]
 for p in patches:
  assert get(doc,p['id'],p['field'],p['index'])==p['old']
  assert p['new'].strip()
  setv(doc,p['id'],p['field'],p['index'],p['new'])
  if p['reviews']:review.append({'id':p['id'],'field':p['field'],'index':p['index'],'reviews':p['reviews']})
 projection=runpy.run_path(str(HERE/'project-reviewed-locales.py'))
 runtime,audit=projection['project'](doc,[{'entries':[{'id':k,**o['fields']} for k,o in owners.items()]}],'pt')
 assert len(runtime['entries'])==2922 and not audit['stale'] and not audit['not_in_package']
 assert sum(len(e['body']) for e in runtime['entries'].values())==11462
 missing_breaks=[];hyphen=[];year_diffs=[];names=[];unchanged=[];finder=namesmod['Names'](owners)
 for k,o in owners.items():
  own=field_owner(o)
  for f in FIELDS:
   src=o['fields'][f]; dst=doc['entries'][k][f]; assert type(src)==type(dst)
   if isinstance(src,list):assert len(src)==len(dst)
   for i,(a,b) in enumerate(zip(src,dst) if isinstance(src,list) else [(src,dst)]):
    if not a:continue
    if a.count('\n')!=b.count('\n'):missing_breaks.append([k,f,i,a.count('\n'),b.count('\n')])
    if HYPHEN.search(b):hyphen.append([k,f,i])
    if years(a)-years(b):year_diffs.append([k,f,i,sorted(years(a)-years(b))])
    if f=='title' and own:assert a==b
    if award(a,k) is not None and f=='body':
     assert b==award(a,k)
     continue
    miss=finder.missing(a,b,own)
    if miss:names.append([k,f,i,miss])
    if len(a.split())>=12 and a==b:unchanged.append([k,f,i])
 report={**x['counts'],'translated_fields':len(patches),'segments':dict(stats),'review_fields':len(review),'missing_breaks':missing_breaks,'spaces_after_hyphens':hyphen,'missing_years':year_diffs,'missing_recognized_names':names,'unchanged_long_prose':unchanged,'runtime_canonical_sha256':canonical(runtime),'entries':2922,'body_paragraphs':11462}
 write('output/pt-source-review3.json',doc);write('output/pt-runtime-review3.json',runtime);write('output/review3-report.json',report);write('output/review3-unresolved.json',review)
 print(json.dumps({**report,'missing_years':len(year_diffs),'missing_recognized_names':len(names),'unchanged_long_prose':len(unchanged)},ensure_ascii=False),flush=True)
 assert not missing_breaks and not hyphen,(missing_breaks,hyphen)
if __name__=='__main__':
 p=argparse.ArgumentParser(); p.add_argument('cmd',choices=['prepare','translate','finalize','local-audit']);p.add_argument('--shard',type=int);a=p.parse_args()
 if a.cmd=='translate':translate(a.shard)
 elif a.cmd=='local-audit':prepare(local=True)
 else:globals()[a.cmd]()
