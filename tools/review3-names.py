"""Conservative catalog gazetteer from canonical titles and source capitalization."""
import collections, re, unicodedata
KINDS={'game','console','computer','hardware','organization','person','publication','event'}
IGNORE=set('A An The And Or But If When While As In On Of To For By From With At This That These Those They He She It Its His Her Their There Here One Two Three First Second Third Later After Before During Since United States United Kingdom North America South America Latin America Central America Europe Asia Africa European American Japanese German French Italian Spanish Portuguese Brazilian Chinese Korean Russian British English Dutch Polish Swedish Finnish Danish Norwegian Canadian Australian Indian International Western Eastern Northern Southern September October November December January February March April May June July August Monday Tuesday Wednesday Thursday Friday Saturday Sunday Earth World City New Old Game Games Play Player Players Video Museum Screen Story History Part Chapter Level Title Best Original Final First Last Main Mode Version Edition Release Development Gameplay Reception Awards Award Music Sound Design Graphics Director Producer Studio Studios Team Company Interactive Entertainment Software Online Arcade Home Console PC'.split())
# For multiword names, geographic/temporal descriptions generally have local equivalents.
GEO={'United States','United Kingdom','North America','South America','Latin America','Central America','New York City','West Germany','East Germany','New York','New Zealand','South Korea','North Korea','Soviet Union','European Union','Middle East','World War','World War I','World War II','Second World War','First World War','Cold War','World Wide Web','International Space Station','Modern Era','Middle Ages','American Civil War','French Revolution','Industrial Revolution','Great Depression','Gulf War','Korean War','Vietnam War','United Nations','English Channel','Pacific Ocean','Atlantic Ocean','Indian Ocean','South Africa','Saudi Arabia','Hong Kong','San Francisco','Los Angeles','Las Vegas','San Diego','Rio de Janeiro','São Paulo','Costa Rica','Puerto Rico','Great Britain','Northern Ireland','Czech Republic','New Jersey','New Mexico','New England','Silicon Valley','Western Europe','Eastern Europe','Central Europe'}
SHORT_AMBIG=set('Control Inside Outside Journey Flower Flow Fez Limbo Home Gone Life Portal Prey Doom Rage Doom II Doom 3 Black White Red Blue Green Gold Silver Driver Track Tag Pong Pitfall Rush Hero Adventure Combat Tennis Football Golf Soccer Baseball Basketball Hockey Boxing Questions Star Wars Star Move Go Up Down Left Right Breakout Overwatch Destiny Anthem Dreams Stray Returnal Celeste Hades Bastion Transistor Pyre Tunic Echo Soma Dune Earthbound'.split())
EXTRA="""Nintendo|Sega|SEGA|Sony|Microsoft|Atari|Capcom|Konami|Namco|Bandai|Bandai Namco|Ubisoft|Electronic Arts|Activision|Activision Blizzard|Blizzard Entertainment|Naughty Dog|Rockstar Games|Rockstar North|Square Enix|SquareSoft|Square|Enix|SNK|Taito|Hudson Soft|Hudson|Rare|Retro Studios|FromSoftware|Team Ninja|Tecmo|Koei Tecmo|Koei|Game Freak|HAL Laboratory|Intelligent Systems|The Pokémon Company|PlayStation Studios|Xbox Game Studios|Hello Games|Sandfall Interactive|Kepler Interactive|Larian Studios|Valve|Valve Corporation|Bethesda|Bethesda Softworks|Bethesda Game Studios|id Software|Supergiant Games|Team Cherry|PlatinumGames|Insomniac Games|Remedy Entertainment|Epic Games|Games Workshop|LucasArts|Lucasfilm|Disney|MGM|Warner Bros.|Warner Bros. Games|Twitch|YouTube|Steam|GOG|PlayStation|PlayStation 2|PlayStation 3|PlayStation 4|PlayStation 5|PlayStation Vita|PSP|PS1|PS2|PS3|PS4|PS5|Xbox|Xbox 360|Xbox One|Xbox Series X/S|Xbox Series X|Xbox Series S|Game Boy|Game Boy Color|Game Boy Advance|GameCube|Nintendo Switch|Nintendo DS|Nintendo 3DS|Nintendo 64|Super Nintendo|Super Famicom|Famicom|NES|SNES|Master System|Mega Drive|Genesis|Dreamcast|Saturn|Neo Geo|Neo Geo Pocket Color|Wii|Wii U|PC Engine|TurboGrafx-16|DualShock|DualSense|The Game Awards|Golden Joystick Awards|Clair Obscur: Expedition 33|No Man's Sky|Castlevania: Rondo of Blood|Castlevania III: Dracula's Curse|Castlevania II: Simon's Quest|Rondo of Blood|Dungeons & Dragons|Wizards of the Coast|NES Zapper|Power Glove"""
def norm(s):
 return unicodedata.normalize('NFC',s).replace('’',"'").replace('‘',"'")
def nkey(s):return norm(s).casefold()
class Names:
 def __init__(self,owners):
  names=set(EXTRA.split('|')); singles=set(names); self.mid=collections.Counter()
  mid=collections.Counter()
  for o in owners.values():
   f=o['fields'];title=norm(f['title']).strip()
   if o['kind'] in KINDS and not o.get('feature') and len(title)>=3:
    if ' ' in title or (o['kind']!='game' and title not in IGNORE and title not in SHORT_AMBIG): names.add(title)
   for v in f.values():
    for s in v if isinstance(v,list) else [v]:
     for m in re.finditer(r"(?<![\w])(?:[A-ZÀ-ÖØ-Þ][\w-]{2,}|[A-Z]{2,}[\w-]*)(?!\w)",s):
      word=m.group();prev=s[:m.start()].rstrip()
      if prev and prev[-1] not in '.!?\n:;' and word not in IGNORE and word not in SHORT_AMBIG:mid[word]+=1
  # Repeated mid-sentence capitalized terms are useful for character/studio names.
  self.mid=mid
  self.names=set(n for n in names if n not in GEO and n not in IGNORE and len(n)<=160 and not n.endswith((' and',' in',' of',' to',' for')) and not n.startswith(('and ','of ','& ')))
  self.extra=singles
  # Exact longest first, case sensitive; source spelling is always used in output.
  self.rx=re.compile(r"(?<![\w])(?:"+'|'.join(re.escape(n) for n in sorted(self.names,key=lambda n:(-len(n),n)))+r")(?![\w])")
  self.multi=re.compile(r"(?<![\w])(?:[A-ZÀ-ÖØ-Þ][\w-]*)(?:[ \t]+(?:(?:of|the|de|du|des|van|von|da|di|la|le)\s+){0,2}[A-ZÀ-ÖØ-Þ][\w-]*){1,7}(?!\w)")
 def spans(self,s,owner=None):
  normalized=norm(s); arr=[]
  if owner and len(owner)>=3 and owner not in IGNORE:
   for m in re.finditer(r"(?<!\w)"+re.escape(norm(owner))+r"(?!\w)",normalized):arr.append((m.start(),m.end()))
  for m in self.rx.finditer(normalized):
   name=m.group();prev=normalized[:m.start()].rstrip()
   if name in SHORT_AMBIG and (not prev or prev[-1] in '.!?') and name!=owner:continue
   arr.append(m.span())
  selected=[]
  for a,b in sorted(set(arr),key=lambda ab:(-(ab[1]-ab[0]),ab[0])):
   if not any(a<y and b>x for x,y in selected):selected.append((a,b))
  arr=[]
  for m in self.multi.finditer(normalized):
   a,b=m.span();v=m.group().strip(' .');b=a+len(v)
   # Trim generic leading and trailing words but don't split catalog names.
   vwords=v.split()
   while len(vwords)>1 and vwords[0] in IGNORE and vwords[0] not in ('The','Final','Last','New','Star','Super'):
    offset=normalized[a:b].find(' ')+1;a+=offset;vwords=vwords[1:]
   while len(vwords)>1 and vwords[-1] in IGNORE and vwords[-1] not in ('Studio','Studios','Games','Team','Interactive','Entertainment','Software','World'):
    b-=len(vwords[-1])+1;vwords=vwords[:-1]
   name=normalized[a:b]
   if not name or not name[0].isupper() or re.search(r'\b(?:of the Year|Most Wanted|Most Anticipated|Best |Art Direction|Role Playing|Civil War|War I|Nobel Prize|Grand Prix|Computer System)\b',name):continue
   if len(vwords)<2 or name in GEO or name in IGNORE or any(name.startswith(x+' ') for x in GEO):continue
   if any(w in ('Japan','Britain','Tokyo','London','Germany','France','Italy','Spain','China','Russia','Europe','America','Brazil','Canada','Korea','Australia','Kyoto','England','Scotland','Wales','Ireland') for w in vwords):continue
   if name.startswith(('The ','A ','An ')):continue
   if any(a<y and b>x for x,y in selected):continue
   if any(w in ('January','February','March','April','May','June','July','August','September','October','November','December') for w in vwords):continue
   arr.append((a,b))
  # Do not expand an exact name to a generic phrase; merge overlapping candidates by longest span.
  for a,b in sorted(set(arr),key=lambda ab:(-(ab[1]-ab[0]),ab[0])):
   if not any(a<y and b>x for x,y in selected):selected.append((a,b))
  return [(a,b,s[a:b]) for a,b in sorted(selected)]
 def missing(self,s,t,owner=None):
  target=nkey(t)
  return sorted(set(n for a,b,n in self.spans(s,owner) if nkey(n) not in target),key=lambda x:(-len(x),x))
