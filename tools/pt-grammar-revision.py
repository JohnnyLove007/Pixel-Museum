"""Context-aware PT-BR possessive and token spacing revision."""
import argparse, collections, gzip, hashlib, json, re, runpy, unicodedata, zipfile
from pathlib import Path

FIELDS=("title","subtitle","summary","body","story_headings")
BAD=re.compile(r"[ÌÏŞęňń\u0301їŔ]|[ÕÓÒÈòèøÃÁÂÔÍ]\s*[sS]\b|\b\w+\s+[ÕÓÒÈòèø]\b|[a-z]Ñ\b")
POS=re.compile(r"\b[\w-]+\s*['’‘´`ʼ]\s*[sS]\b")
ALLOWED=["Assassin's Creed","Tony Hawk's Pro Skater","Marvel's Spider-Man","Baldur's Gate","Kirby's Dream Land","Yoshi's New Island","Yoshi's Island","Yoshi's Crafted World","Kirby's Return to Dream Land","Link's Awakening","Dragon's Dogma","Dracula's Curse","Simon's Quest","Ripto's Rage","Diddy's Kong Quest","Dixie Kong's Double Trouble","Bowser's Fury","Senua's Saga","Senua's Sacrifice","Hogan's Alley","Hogan’s Alley","Hogan's","Traveller's Tales","Traveler's Tales","McDonald's","Crispy's!","Gamer's Edge","St John's","St Catherine's Court","No Man's Sky","Death's Door","King's Quest","Girl's Garden","Takeshi's Castle","What's the Story","What's Going On","What's Up Danger","Here's the Sex Pistols","It's About Time","Do They Know It's Christmas","Baby It's You","Director's Cut","Fortune's Weave","Operator's Side","Rondo of Blood","The Dragon's Trap","PlayerUnknown's Battlegrounds","Jimmy White's 'Whirlwind' Snooker","Samurai's Destiny","Wily's Revenge","Devil's Crush","Duke Nukem","Let’s Go","Let's Go","Risky's Revenge","Everybody's Gone to the Rapture","Everyone's Gone to the Rapture","Goemon's Great Adventure","Conker's Quest","The Cuckoo's Nest","Sorcerer's Stone","Sgt. Pepper's Lonely Hearts Club Band","Marvel's Guardians of the Galaxy","Oddworld: Stranger's Wrath"]
def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def normalized(s):
 return unicodedata.normalize('NFC',s).translate(str.maketrans({'’':"'",'‘':"'",'ʼ':"'",'´':"'",'`':"'","“":'"',"”":'"'}))
def spacing(s):
 # remove orphan spaces after an in-word hyphen, but retain separated dashes
 s=re.sub(r'(?<=\w)-[ \t]+(?=\w)', '-',s)
 # common hyphenated words accidentally split on both sides
 s=re.sub(r'\b(Pac|Counter|quebra|guarda|Grã)\s+-\s*(?=(?:Man|Strike|cabeças?|caixas?|chuva|Bretanha)\b)',r'\1-',s,flags=re.I)
 # apostrophe inside a word/title when model added space
 s=re.sub(r"(?<=\w)[ \t]*(['’‘])[ \t]+(?=[sS]\b)",r'\1',s)
 s=re.sub(r"(?<=\w)[ \t]+(['’‘])(?=[sS]\b)",r'\1',s)
 return s
def names(owners):
 result=set(ALLOWED)
 for o in owners.values():
  title=spacing(normalized(o['fields']['title']))
  if POS.search(title) and not o.get('feature',False) and o['kind'] in {'game','console','computer','organization','person','hardware','publication','history','technology'}:
   result.add(title)
 # Keep canonical names/series in matching source and translated strings.
 return sorted({spacing(normalized(x)).casefold() for x in result},key=len,reverse=True)
def possessive_issues(s,known):
 t=spacing(normalized(s)).casefold()
 spans=[]
 for name in known:
  if name not in t:continue
  for m in re.finditer(re.escape(name),t): spans.append(m.span())
 return [m.group() for m in POS.finditer(t) if not any(a<=m.start() and m.end()<=b for a,b in spans)]
def issues(src,dst,known,field):
 if field=='title' and dst==src:return []
 unexpected=[m.group() for m in BAD.finditer(dst) if m.group() not in src]
 # Characters are legitimate if the exact word containing them is present in source.
 for token in re.findall(r'\S+',dst):
  if BAD.search(token) and token not in src and token not in unexpected:unexpected.append(token)
 # Some corruption variants such as accented apostrophe plus s can coincide with common words.
 bad=bool(unexpected)
 pos=possessive_issues(dst,known)
 return (['corrupt_unicode'] if bad else [])+(['untranslated_possessive'] if pos else [])
def owner_map(catalogs,projection):
 out={}
 for c in catalogs:
  for e in c['entries']:
   for i,o in enumerate([e,*e.get('editorial_features',[])]):
    out[o['id']]={'kind':o.get('kind',e.get('kind','')),'feature':i>0,'fields':projection['source_fields'](o),'sha':projection['source_hash'](o)}
 return out
CAST={
 'summary':'Castlevania: Symphony of the Night leva Alucard a um castelo projetado para ser explorado. Suas rotas abertas e elementos de RPG mudaram a direção da série e conquistaram uma base de fãs que cresceu apesar das vendas iniciais modestas.',
 'body':[
 'Castlevania: Symphony of the Night é um RPG de ação da Konami, lançado inicialmente para PlayStation em 1997, seguido por uma versão para Sega Saturn em 1998. Sua história dá continuidade a Castlevania: Rondo of Blood, cinco anos após os acontecimentos daquele jogo. Toru Hagihara dirigiu e produziu o título, com Koji Igarashi como diretor assistente.',
 "Alucard, filho de Drácula, metade humano e metade vampiro, retorna de Castlevania III: Dracula's Curse como protagonista. O castelo de Drácula reapareceu após o desaparecimento de Richter Belmont. Alucard o explora enquanto tenta impedir que seu pai recupere todo o seu poder. A estrutura coloca a exploração, as rotas não lineares e os elementos de RPG no centro da aventura. Castlevania II: Simon's Quest já havia experimentado essas ideias; Symphony of the Night as desenvolve em uma nova direção para a série.",
 'As vendas foram inicialmente modestas, mas a divulgação boca a boca transformou gradualmente Symphony of the Night em um sucesso tardio. O título conquistou fãs dedicados e vendeu mais de 700 mil cópias nos Estados Unidos e no Japão. A crítica elogiou as mudanças na jogabilidade, a atmosfera, os gráficos e a trilha sonora, embora tenha criticado a dublagem. O jogo aparece frequentemente em listas dos melhores títulos.\n\nA combinação de Castlevania com a exploração associada a Metroid ajudou a estabelecer o modelo conhecido como Metroidvania. Numerosas aventuras de ação centradas na exploração se inspiraram nele, e muitos títulos posteriores da série principal Castlevania adotaram sua abordagem.',
 'As relíquias concedem habilidades de movimentação a Alucard, incluindo um salto duplo e a capacidade de se transformar em morcego ou névoa. Uma passagem avistada muito antes pode se tornar acessível quando ele adquire o poder adequado. Assim, o castelo se expande tanto quando o jogador retorna a áreas conhecidas quanto quando faz descobertas: lembrar de uma rota bloqueada pode ser tão importante quanto avançar para outra sala.',
 'A trilha sonora de Michiru Yamane transita entre composições orquestrais, rock, jazz e sonoridades barrocas. Diferentes áreas adquirem identidade musical própria, associando a cada sala lembrada um som e uma posição no mapa. Faixas como Wood Carving Partita e The Tragic Prince mostram como essas sonoridades podem ser distintas mesmo pertencendo ao mesmo castelo.'
 ],
 'story_headings':['A aventura de Alucard continua a história de Rondo of Blood','Explore o castelo de Drácula como seu filho','A divulgação boca a boca conquista fãs duradouros','Uma nova habilidade torna um corredor antigo digno de ser revisitado','Michiru Yamane dá diversas vozes musicais ao castelo']}
def plan(document,owners):
 known=names(owners);todo=[];spaced=[];manual=[]
 for k,e in document['entries'].items():
  src=owners[k]['fields']
  for f in FIELDS:
   original=src[f]; old=e[f]
   if f=='title' and original==old:continue
   values=old if isinstance(old,list) else [old]; sources=original if isinstance(original,list) else [original]
   assert len(values)==len(sources)
   for i,(a,b) in enumerate(zip(sources,values)):
    if k=='wikipedia-756296' and f in CAST:
     new=CAST[f][i] if isinstance(CAST[f],list) else CAST[f]
     if isinstance(old,list):e[f][i]=new
     else:e[f]=new
     manual.append([k,f,i]);continue
    new=spacing(b)
    if new!=b:
     if isinstance(old,list):e[f][i]=new
     else:e[f]=new
     spaced.append([k,f,i])
    flags=issues(a,new,known,f)
    if flags:todo.append({'id':k,'field':f,'index':i,'source':a,'current':new,'flags':flags})
 return known,todo,spaced,manual
def prepare():
 root=Path('target')
 row=next(x for x in read(root/'source-data.json')['compressed_files'] if x['path']=='content/catalog.json')
 raw=gzip.decompress((root/row['archive']).read_bytes())
 assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
 catalogs=[json.loads(raw),read(root/'content/human-history.json')]
 project=runpy.run_path(str(root/'tools/project-reviewed-locales.py'))
 doc=read(root/'content/museum-locales/pt.json')
 runtime,audit=project['project'](doc,catalogs,'pt')
 assert len(runtime['entries'])==2922 and not audit['stale'] and not audit['not_in_package']
 assert hashlib.sha256(json.dumps(runtime,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()=='f2baff1a7244a3d48646eb07460878765e14ed865d0598b09035c1f82c6f7488'
 owners=owner_map(catalogs,project)
 known,todo,spaced,manual=plan(doc,owners)
 groups=[[] for _ in range(4)];loads=[0]*4
 for t in sorted(todo,key=lambda t:len(t['source']),reverse=True):
  i=min(range(4),key=lambda i:loads[i]);groups[i].append(t);loads[i]+=len(t['source'])
 write('input/revision.json',{'document':doc,'owners':owners,'known':known,'groups':groups,'spaced':spaced,'manual':manual})
 print('Targeted fields:',len(todo),dict(collections.Counter(t['field'] for t in todo)),'spacing fields:',len(spaced),'manual:',len(manual),'shard lengths:',loads,flush=True)

def translate(shard):
 x=read('input/revision.json');group=x['groups'][shard];known=x['known']
 trans=runpy.run_path('ci/tools/pt-br-full-catalog.py')['Translator'](Path('model'))
 patches=[]
 for offset in range(0,len(group),30):
  tasks=group[offset:offset+30];parts={};pending={}
  for j,t in enumerate(tasks):
   src=normalized(t['source'])
   blocks=re.split(r'\n\s*\n',src)
   blocks=[trans.split(b) for b in blocks]
   parts[j]=blocks
   for block in blocks:
    for seg in block:pending[seg]=None
  translated=trans.translate(list(pending))
  for j,t in enumerate(tasks):
   out=spacing('\n\n'.join(' '.join(translated[p] for p in b) for b in parts[j]))
   # Never accept a suspiciously short, empty, or newly untranslated result.
   flag=issues(t['source'],out,known,t['field'])
   if len(t['source'])>100 and not 0.55<=len(out)/len(t['source'])<=2.8:flag.append('unusual_length_ratio')
   if len(t['source'].split())>=12 and out.strip()==t['source'].strip():flag.append('unchanged_english')
   if t['field'] in ('body','summary') and t['source'].strip().endswith(('.','!','?')) and not out.strip().endswith(('.','!','?','”','"','’',')','…',']')):flag.append('possible_truncation')
   patches.append({**t,'new':out,'remaining_flags':flag})
  print('Shard',shard,'done',min(offset+30,len(group)),'/',len(group),flush=True)
 write(f'parts/revision-{shard}.json',patches)

def finalize():
 x=read('input/revision.json');doc=x['document'];owners=x['owners'];known=x['known']
 patches=[p for f in sorted(Path('parts').glob('revision-*.json')) for p in read(f)]
 assert len(patches)==sum(map(len,x['groups'])) and len({(p['id'],p['field'],p['index']) for p in patches})==len(patches)
 remaining=[];accepted=0
 for p in patches:
  e=doc['entries'][p['id']];f=p['field'];i=p['index']
  # Keep candidate even if residual needs human review, only if structural/length safe.
  if any(a in p['remaining_flags'] for a in ('unusual_length_ratio','possible_truncation','unchanged_english')) or not p['new'].strip():
   remaining.append({**p,'applied':False});continue
  if isinstance(e[f],list):e[f][i]=p['new']
  else:e[f]=p['new']
  accepted+=1
  if p['remaining_flags']:remaining.append({**p,'applied':True})
 project=runpy.run_path('ci/tools/project-reviewed-locales.py')
 runtime,audit=project['project'](doc,[{'entries':[{'id':k,**v['fields']} for k,v in owners.items()]}],'pt')
 assert len(runtime['entries'])==2922 and not audit['stale'] and not audit['not_in_package']
 assert sum(len(e['body']) for e in runtime['entries'].values())==11462
 write('output/pt-source-revision.json',doc)
 write('output/pt-runtime-revision.json',runtime)
 write('output/targeted-review.json',{'attempted_fields':len(patches),'accepted_auto':accepted,'spacing_corrected_fields':len(x['spaced']),'castlevania_manual_fields':len(x['manual']),'remaining':remaining})
 write('output/field-changes.json',patches)
 print('Attempted',len(patches),'accepted',accepted,'remaining review',len(remaining),'spacing fields',len(x['spaced']),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','translate','finalize']);p.add_argument('--shard',type=int);a=p.parse_args()
 if a.command=='translate':translate(a.shard)
 else:globals()[a.command]()
