"""Living encyclopedia. Only the offline importer accesses world data."""
import os,re,json,sqlite3,time
from pathlib import Path
from html import escape
from urllib.parse import parse_qsl,urlencode
from contextlib import closing
import equipment as gear,portraits
ROOT=Path(__file__).parent
INDEX=Path(os.environ['LIBRARY_INDEX'])/'library.db'
ADMIN='/account/database/'
BASE='/database/'
CATS=dict(zip('item creature object quest spell talent profession recipe material vendor trainer loot set faction reward mount companion zone map dungeon raid boss pool'.split(),'Items|Creatures|Game objects|Quests|Spells|Talents|Professions|Recipes|Materials|Vendors|Trainers|Loot sources|Item sets|Factions|Reputation rewards|Mounts|Companions|Zones|World maps|Dungeons|Raids|Bosses|Loot tables'.split('|')))
SLUG={t:t+'s' for t in CATS}
SLUG.update(loot='loot',set='item-sets',reward='reputation-rewards',object='objects')
GLYPH=dict(zip(CATS,'⚔♞⚿✉✧✴⚒⚗❧⚖✎♢♛⚑✪♘♙☀✥♜♚☠⚄'))
SLOT='None|Head|Neck|Shoulder|Shirt|Chest|Waist|Legs|Feet|Wrists|Hands|Ring|Trinket|One hand|Shield|Ranged|Back|Two hands|Bag|Tabard|Robe|Main hand|Off hand|Held|Ammo|Thrown|Ranged right|Quiver|Relic'.split('|')
KIND='Consumable Container Weapon Gem Armor Reagent Projectile Trade-goods Generic Recipe Money Quiver Quest Key Permanent Miscellaneous'.split()
RANK=['Normal','Elite','Rare elite','World boss','Rare']
def e(v):return escape(str(v))
def connect():
 db=sqlite3.connect(INDEX.as_uri()+'?mode=ro&immutable=1',uri=True)
 db.row_factory=sqlite3.Row
 deadline=time.monotonic()+1.8
 db.set_progress_handler(lambda:time.monotonic()>deadline,10000)
 return db
def get(db,k):return db.execute('select * from book where k=?',(k,)).fetchone()
def url(r):return f"{BASE}{r['t']}/{r['id']}/"
def cat(t):return BASE+SLUG[t]+'/'
def link(r):
 return f'<a class="liblink" data-key="{r["k"]}" href="{url(r)}">{e(r["n"])}</a>'
def options(values,current):
 if isinstance(values,list):values=dict(enumerate(values))
 return ''.join(f'<option value="{e(i)}"'+(' selected' if str(i)==current else '')+'>'+e(v)+'</option>' for i,v in values.items())
def num(v):return int(v) if re.fullmatch('[0-9]{1,9}',str(v)) else 0
def money(n):
 g,c=divmod(abs(n),10000);s,c=divmod(c,100)
 return ' '.join(f'{v}{u}' for v,u in zip((g,s,c),'gsc') if v)
def choice(l,i):return l[i] if i in range(len(l)) else str(i)
def masks(m,d):
 return ', '.join(n for i,n in d.items() if m&(1<<(i-1))) if m>0 else ''
def info(r,short=False):
 d=json.loads(r['d']);t=r['t'];l=r['l'];q=r['q'];lines=[];icon=''
 def add(a,v):
  if v:lines.append(a+' · '+str(v))
 def fields(keys):
  for a in keys.split():add(re.sub('([a-z])([A-Z])',r'\1 \2',a),d.get(a))
 if t=='item':
  icon=gear.DATA['icons'].get(str(d.get('displayid')),'')
  lines.append(choice(gear.QUALITY,q)+' · '+choice(KIND,d.get('class',0)))
  lines.extend(gear.template(d,'' if d.get('InventoryType',0) in (0,13,17,23) else choice(SLOT,d['InventoryType']),portraits.CLASSES))
  if d.get('RequiredReputationFaction'):add('Standing',choice('Hated Hostile Unfriendly Neutral Friendly Honored Revered Exalted'.split(),d.get('RequiredReputationRank',0)))
  if d.get('AllowableRace',0)>0 and d['AllowableRace']<2048:add('Races',masks(d['AllowableRace'],portraits.RACES))
  fields('MaxDurability ContainerSlots')
  add('Stack size',d.get('stackable'))
  add('Unique limit',d.get('maxcount'))
  for j in '12345':
   sp=d.get('spellid_'+j,0)
   if sp>0:
    a=gear.effect(sp)
    if '$' not in a:add({0:'Use',1:'Equip',2:'Chance on hit'}.get(d.get('spelltrigger_'+j,0),'Effect'),a)
  add('Buy',money(d.get('BuyPrice',0)));add('Sell',money(d.get('SellPrice',0)))
  if d.get('description'):lines.append('“'+d['description']+'”')
 elif t=='creature':
  if d.get('SubName'):lines.append(d['SubName'])
  lines.append(f"Level {l}–{d.get('MaxLevel',l)} · "+choice(RANK,d.get('Rank',0)))
  fields('Kind Species')
  if not short:
   lines.append('Template values · runtime scaling may differ')
   fields('MinLevelHealth MaxLevelHealth MinLevelMana MaxLevelMana Armor ResistanceHoly ResistanceFire ResistanceNature ResistanceFrost ResistanceShadow ResistanceArcane')
 elif t=='quest':
  add('Quest level',l);fields('MinLevel SuggestedPlayers RequiredSkillValue RequiredMinRepValue RequiredMaxRepValue')
  if d.get('MaxLevel',255)<255:fields('MaxLevel')
  add('Classes',masks(d.get('RequiredClasses',0),portraits.CLASSES));add('Races',masks(d.get('RequiredRaces',0),portraits.RACES))
  if d.get('QuestFlags',0)&4096:lines.append('Daily')
  if d.get('SpecialFlags',0)&1:lines.append('Repeatable')
  for a in (['Objectives'] if short else ['Objectives','Details','ObjectiveText1','ObjectiveText2','ObjectiveText3','ObjectiveText4']):
   if d.get(a):lines.append(re.sub(r'\$[bB]','\n',re.sub(r'\$[nN]','adventurer',d[a])))
  if l>0 and d.get('RewMoneyMaxLevel',0)>0:
   import math
   add('Base XP before level and realm adjustments',math.ceil(d['RewMoneyMaxLevel']*10/(6 if l<=60 else min(60,12*(l-60)))))
  add('Category',{0:'Normal',1:'Group',62:'Raid',81:'Dungeon',85:'Heroic'}.get(d.get('Type',0)))
  n=d.get('RewOrReqMoney',0);add('Reward' if n>0 else 'Payment',money(n))
 elif t=='spell':
  add('Rank',d.get('Rank1','').removeprefix('Rank '))
  fields('School SpellLevel Cast Range Duration')
  if d.get('Attributes',0)&64:lines.append('Passive')
  for a in ['RecoveryTime','CategoryRecoveryTime']:
   if d.get(a):add('Cooldown' if a=='RecoveryTime' else 'Category cooldown',str(d[a]/1000)+' s')
  add({0:'Mana',1:'Rage units',2:'Focus',3:'Energy'}.get(d.get('PowerType',0),'Resource'),d.get('ManaCost'))
  if d.get('ManaCostPercentage'):add('Base mana',str(d['ManaCostPercentage'])+'%')
  if d.get('Description'):lines.append(d['Description'])
  if d.get('Scaling'):lines.append(d['Scaling'])
  if not short:
   fields('RequiresSpellFocus TotemCategory1 TotemCategory2 Category')
   if d.get('EquippedItemClass',-1)>=0:add('Equipment',choice(KIND,d['EquippedItemClass']))
   if d.get('SpellFamilyName') in (3,4,5,6,7,8,9,10,11):add('Spell family',{3:'Mage',4:'Warrior',5:'Warlock',6:'Priest',7:'Druid',8:'Rogue',9:'Hunter',10:'Paladin',11:'Shaman'}[d['SpellFamilyName']])
   for j in '123':
    a=d.get('Effect'+j);b=d.get('EffectApplyAuraName'+j)
    if a:add('Effect '+j,{2:'School damage',6:'Apply aura',10:'Heal',24:'Create item',28:'Summon',36:'Learn spell',53:'Enchant item',64:'Trigger spell'}.get(a,'Type '+str(a))+(f' · aura {b}' if b else ''))
 elif t=='map':
  add('Minimum level',d.get('levelMin'));add('Maximum level',d.get('levelMax'));add('Player limit',d.get('maxPlayers'))
 elif t=='object':add('Object',{0:'Door',1:'Button',2:'Quest giver',3:'Chest or resource node',8:'Focus',10:'Interactive',25:'Fishing hole'}.get(d.get('type',0),'Interactive'))
 art=f'<img width="38" height="38" alt="" src="/armory/_icons/{icon}.png">' if icon and re.fullmatch('[a-z0-9_-]+',icon) and (ROOT/'icons'/(icon+'.png')).is_file() else GLYPH[t]
 return f'<div class="libcard"><span>{art}</span><strong class="libq{q}">{e(r["n"])}</strong><small>{CATS[t]} · #{r["id"]}</small>'+''.join('<div>'+e(v)+'</div>' for v in lines if v)+'</div>'
COMMON={'min':('Min level',None),'max':('Max level',None)}
FILTER={
'item':{'class':('Type',KIND),'qly':('Quality',gear.QUALITY),'InventoryType':('Slot',SLOT),'subclass':('Subtype',{**{'2-'+str(i):n for i,n in gear.WEAPONS.items()},**{'4-'+str(i):n for i,n in gear.ARMOR.items()}}),'RequiredLevel':('Usable at',None),'AllowableClass':('Class',portraits.CLASSES),'AllowableRace':('Race',portraits.RACES),'RequiredSkill':('Skill ID',None),'bonding':('Binding',['None','Pickup','Equip','Use','Quest']),'stat':('Has stat',gear.STATS)},
'creature':{'CreatureType':('Type',['Other','Beast','Dragonkin','Demon','Elemental','Giant','Undead','Humanoid','Critter','Mechanical','Unspecified','Totem','Pet','Gas cloud']),'Rank':('Rank',RANK),'Family':('Family ID',None),'Faction':('Faction template',None),'role':('Role',{t:CATS.get(t,t) for t in ['vendor','trainer','boss','giver','dungeonNPC','raidNPC']}),'zone':('Zone ID',None),'map':('Map ID',None)},
'quest':{'MinLevel':('Usable at',None),'MaxLevel':('Max required',None),'ZoneOrSort':('Zone ID',None),'RequiredClasses':('Class',portraits.CLASSES),'RequiredRaces':('Race',portraits.RACES),'RequiredSkill':('Skill ID',None),'Type':('Category',{0:'Normal',1:'Group',62:'Raid',81:'Dungeon',85:'Heroic'}),'SuggestedPlayers':('Party size',None),'role':('Schedule',{'daily':'Daily','repeatable':'Repeatable'})},
'spell':{'role':('Kind',{'talent':'Talent','recipe':'Recipe','mount':'Mount','racial':'Racial','companion':'Companion'})}}
def filters(t):return {**COMMON,**FILTER[t]} if t in FILTER else {}
def search(db,t,p,limit,offset=0):
 q=p.get('q','').strip()[:80].casefold()
 w=[];args=[]
 def test(s,*a):w.append(s);args.extend(a)
 if q:
  if num(q):test('id=?',num(q))
  else:test('instr(s,?)',q)
 if t:test('k in (select k from tag where t=?)',t)
 detail=False
 for a,(label,values) in filters(t).items():
  v=p.get(a,'')
  if not v:continue
  i=num(v)
  if a=='role':test('k in (select k from tag where t=?)',v)
  elif a in ('zone','map'):test('k in (select a from edge where b=?)',a+str(i))
  elif a in ('min','max','qly'):test({'min':'l>=?','max':'l<=?','qly':'q=?'}[a],i)
  else:
   detail=True
   expr=f"coalesce(json_extract(d,'$.{a}'),0)"
   if a=='subclass':test("json_extract(d,'$.class')||'-'||coalesce(json_extract(d,'$.subclass'),0)=?",v)
   elif a=='stat':test('('+' or '.join(f"(json_extract(d,'$.stat_type{j}')=? and json_extract(d,'$.stat_value{j}')<>0)" for j in range(1,11))+')',*([i]*10))
   elif a.endswith(('Race','Class','Races','Classes')):test(f'({expr}=0 or {expr}&?)',1<<(min(30,max(1,i))-1))
   else:test(expr+('<=?' if a in ('RequiredLevel','MinLevel') else '=?'),i)
 order={'level':'l desc,s','low':'l,s','quality':'q desc,l desc,s','id':'id','name':'s'}.get(p.get('sort'))
 if not order:
  order='s'
  if q and not num(q):order='s=? desc,instr(s,?)=1 desc,length(s),s';args.extend([q,q])
 sql='select k,t,id,n,l,q from '+('book' if detail else 'search')+(' where '+' and '.join(w) if w else '')+' order by '+order+',k limit ? offset ?'
 return list(db.execute(sql,args+[limit,offset]))
def form(t,p):
 q=e(p.get('q','')[:80]);f=filters(t)
 h=f'<form class="libform" action="{BASE}"><div><input name="q" aria-label="Name or ID" placeholder="Name or ID…" maxlength="80" value="{q}" autocomplete="off" list="libnames"><datalist id="libnames"></datalist><select name="type" aria-label="Category"><option value="">All records</option>'+options(CATS,t)+'</select><button>Search</button></div>'
 if t or q:
  h+='<details'+(' open' if any(p.get(a) for a in f) else '')+'><summary>Filters &amp; ordering</summary><div>'
  for a,(label,values) in {**f,'sort':('Order',{'name':'Name','id':'ID','level':'Highest level','low':'Lowest level','quality':'Quality'})}.items():
   v=p.get(a,'')
   h+='<label>'+label+(f'<select name="{a}"><option value="">—</option>'+options(values,v)+'</select>' if values else f'<input type="number" min="0" name="{a}" value="{e(v)}">')+'</label>'
  h+='</div></details>'
 return h+'</form>'
def pager(p,page,more):
 return '<nav class="libpages">'+''.join('<a href="?'+e(urlencode({**p,'page':i}))+'">'+a+'</a>' for i,a in [(page-1,'‹ Previous'),(page+1,'Next ›')] if i>0 and (i<page or more))+'</nav>'
def row(r,v=''):
 return f'<div class="librow"><b aria-hidden="true">{GLYPH[r["t"]]}</b>'+link(r)+'<small>'+e(v or (CATS[r['t']]+' · #'+str(r['id'])+(f" · Lv {r['l']}" if r['l'] else '')+(' · '+choice(gear.QUALITY,r['q']) if r['q']>=0 else '')))+'</small></div>'
REV={'Sells':'Sold by','Drops':'Dropped by','Requires':'Required by','Reagent':'Used by','Creates':'Crafted by','Trains':'Taught by','Starts':'Started by','Completes':'Completed at','Rewards':'Reward from','Choose':'Choice from','Contains':'Contained in','Disenchants':'Disenchanted from','Profession':'Recipes & skills','Encounter':'Encounter in','Ability':'Known by','Object loot':'Found in','Parent zone':'Subzones','Equipment set':'Pieces','Prior quest':'Follow-up','Next in chain':'Previous in chain','Next dependency':'Prior dependency','Previous rank':'Next rank','Terrain zone':'Outdoor spawns','Zone':'Quests','Reputation':'Rewards','Pool':'In loot table','Teaches':'Learned from','Faction':'Members','Purchased with':'Currency for','Heroic':'Normal version'}
LOOT={'Pool','Drops','Object loot','Skinning','Pickpocket','Prospecting','Fishing','Disenchants','Contains'}
def relations(db,k,p,page):
 groups={}
 for a,b in [('a','b'),('b','a')]:
  for r,n in db.execute(f'select r,count(*) from edge where {a}=? group by r',(k,)):
   if a=='b' and r in ('vendor location','giver location','trainer location','Profession material','Encounter loot','Instance faction','Instance quest','Indirect source') and r!='Profession material':continue
   label=r.title() if a=='a' else REV.get(r,r+' · sources')
   groups[a+r]=(label,a,b,r,n)
 selected=p.get('rel','');s=p.get('find','')[:60]
 h=''
 if k.startswith('item'):
  pools=[r[0] for r in db.execute("select a from edge where b=? and r='Pool' limit 16",(k,))]
  if pools:
   parents=list(db.execute("select distinct search.* from edge join search on k=a where b in ("+','.join('?' for _ in pools)+") and r in ('Drops','Object loot','Contains','Prospecting','Disenchants','Skinning','Fishing','Pickpocket') limit 12",pools))
   if parents:h+='<h3>Sources via shared tables</h3>'+''.join(row(z) for z in parents)+'<small>Selected sources. Open each loot table for its conditions and remaining sources.</small>'
 if k.startswith('spell'):
  manuals=list(db.execute("select distinct search.* from edge join search on k=a where b in (select a from edge where b=? and r='Teaches') and r in ('Trains','Learn','Use') limit 12",(k,)))
  if manuals:h+='<h3>Teaching sources</h3>'+''.join(row(z) for z in manuals)
 if not groups:return h+'<p>No linked records are available for this entry.</p>'
 if any(v[3] in LOOT for v in groups.values()):h+='<p>Loot shows base table values. Groups, shared rolls, quest eligibility, conditions and realm rates can change the outcome. Follow linked pools for indirect sources. Effective odds are unknown.</p>'
 if k.startswith('quest'):
  prev=[];nxt=[]
  for z in db.execute("select * from search where k in (select b from edge where a=? and r='Prior quest' union select a from edge where b=? and r in ('Next dependency','Next in chain')) limit 16",(k,k)):prev.append(link(z))
  for z in db.execute("select * from search where k in (select a from edge where b=? and r='Prior quest' union select b from edge where a=? and r in ('Next dependency','Next in chain')) limit 16",(k,k)):nxt.append(link(z))
  if prev or nxt:h+='<h3>Quest chain</h3><div class="librow">'+(' / '.join(prev)+' → ' if prev else '')+'<strong>'+e(get(db,k)['n'])+'</strong>'+(' → '+' / '.join(nxt) if nxt else '')+'</div>'
  h+='<p>Prior dependencies are alternatives unless an all-group applies. Active links require an ongoing quest. Chain order alone does not establish eligibility.</p>'
 if any(v[3]=='Terrain zone' for v in groups.values()):h+='<p>Outdoor samples use terrain cells and zone map percentages (x, y). Buildings and caves can overlap the surface.</p>'
 if selected in groups:h+='<a href="?">‹ All relationships</a><form class="libform"><input type="hidden" name="rel" value="'+e(selected)+'"><input name="find" placeholder="Filter this list" aria-label="Filter relationships" value="'+e(s)+'"><button>Filter</button></form>'
 for g,(label,a,b,r,n) in sorted(groups.items(),key=lambda j:(j[1][3] not in ('Encounter','Prior quest','Next in chain','Next dependency','Creates','Reagent','Rewards'),j[1][0])):
  if selected in groups and selected!=g:continue
  limit=30 if selected==g else 8
  rows=list(db.execute(f'select search.*,v from edge join search on k={b} where {a}=? and r=? and instr(s,?) order by s,k limit ? offset ?',(k,r,s.casefold(),limit+1,(page-1)*limit if selected==g else 0)))
  if not rows and not selected:continue
  h+='<h3>'+e(label)+'</h3>'+(''.join(row(z,z['v']) for z in rows[:limit]) or 'No matching entries.')
  if n>3 and selected!=g and len(rows)<=limit:h+='<a href="?'+e(urlencode({'rel':g}))+'">Filter this list ›</a>'
  if selected==g:h+=pager(p,page,len(rows)>limit)
  elif len(rows)>limit:h+='<a href="?'+e(urlencode({'rel':g}))+'">Browse and filter ›</a>'
 return h
def compare(db,p):
 ids=[num(a) for a in p.get('ids','').split(',')[:4]]
 rs=[r for i in ids if (r:=get(db,'item'+str(i)))]
 h='<form class="libform"><input name="ids" aria-label="Item IDs" placeholder="Up to four IDs, comma separated" value="'+e(p.get('ids',''))+'"><button>Compare</button></form>'
 data=[]
 for r in rs:
  d=json.loads(r['d']);slot=d.get('InventoryType')
  group={20:5,21:13,22:13,26:15}.get(slot,slot)
  if not slot or (data and base!=group):return h+'Choose equipment for the same slot.'
  base=group
  stats={a:d.get(a,0) for a in ['ItemLevel','RequiredLevel','armor','block','MaxDurability']}
  for j in range(1,11):
   if v:=d.get('stat_value'+str(j)):stats[gear.STATS.get(d.get('stat_type'+str(j),0),'Other')]=v
  if d.get('delay'):
   stats['Speed']=d['delay']/1000
   stats['Weapon DPS']=round(sum(d.get('dmg_'+m+j,0) for m in ('min','max') for j in '12345')/2/stats['Speed'],1)
  data.append(stats)
 if not data:return h
 h+='<div class="libscroll"><table><tr><th>Attribute</th>'+''.join('<th>'+link(r)+'</th>' for r in rs)+'</tr>'
 for a in dict.fromkeys(k for d in data for k in d):
  h+='<tr><th>'+a+'</th>'+''.join(f'<td>{d.get(a,0)}'+(f' ({d.get(a,0)-data[0].get(a,0):+g})' if j else '')+'</td>' for j,d in enumerate(data))+'</tr>'
 return h+'</table></div>'
def state():
 import post
 return Path(post.DB).parent
def admin(db,env,user):
 import post,gate
 if not user or not post.owner(user):return 404,'Page unavailable'
 raw=gate.cookie(env,gate.COOKIE)
 notice='';request=state()/'library.request';hidden=state()/'library.hidden'
 if env['REQUEST_METHOD']=='POST':
  data=gate.posted(env,{'csrf','action'})
  if not gate.valid(data.get('csrf',''),raw,'library'):return 403,'Request expired'
  a=data['action']
  if a=='refresh':
   if time.time()-INDEX.stat().st_mtime<300 or request.exists():notice='Refresh pending or within five-minute cooldown.'
   else:
    try:request.touch(exist_ok=False);notice='Refresh requested. The previous edition remains available until publication.'
    except FileExistsError:notice='Refresh already queued.'
  elif a in CATS:
   current=hidden.read_text().split() if hidden.exists() else []
   hidden.write_text(' '.join(set(current)^{a}))
 h='<p>'+notice+'</p><p>Local world templates · CMaNGOS TBC · read-only SQLite snapshot · Armory icon catalog · optional client DBC and terrain grids</p>'
 for a,b in db.execute('select * from meta'):h+='<p>'+e(a.title())+' · '+e(b)+'</p>'
 h+='<p>Base loot values only. Category switches control Grand Index visibility. Direct links remain available.</p><form method="post"><input type="hidden" name="csrf" value="'+e(gate.csrf(raw,'library'))+'"><button name="action" value="refresh">Refresh index</button>'
 for t,n in db.execute('select * from counts order by t'):
  if t in CATS:h+=f'<div class="librow">{CATS[t]} · {n:,}<button name="action" value="{t}">'+('Show' if hidden.exists() and t in hidden.read_text().split() else 'Hide')+'</button></div>'
 return 200,h+'</form>'
def route(path,env,user,render):
 if path==ADMIN:
  import post
  if not user or not post.owner(user):return 404,render(ADMIN,'Page unavailable','')
 if not INDEX.exists():return 503,render(BASE,'Living Encyclopedia','The local index is awaiting publication.')
 if path!=ADMIN and env['REQUEST_METHOD'] not in ('GET','HEAD'):return 405,''
 p=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=32))
 page=max(1,min(5000,num(p.get('page'))))
 t=next((a for a in CATS if cat(a)==path),p.get('type','') if path==BASE else '')
 if t not in CATS:t=''
 m=re.fullmatch('/database/([a-z]+)/([0-9]{1,9})/',path)
 with closing(connect()) as db:
  title='The Living Encyclopedia';code=200
  h='<section class="lib"><nav><a href="/guide/">Game Guide</a> › <a href="/database/">Grand Index</a>'
  if path==ADMIN:
   title='Royal Archivist';code,body=admin(db,env,user);h+='</nav>'+body
  elif m and m[1] in CATS:
   r=get(db,m[1]+m[2])
   if not r:return 404,render(BASE,'Entry unavailable',form('',{}))
   title=r['n'];t=r['t']
   h+=' › <a href="'+cat(t)+'">'+CATS[t]+'</a></nav>'+form('',{})+'<article data-recent="'+r['k']+'">'+info(r)+'</article>'
   if t=='item':h+='<a href="/database/compare/?ids='+m[2]+'">Compare equipment ›</a>'
   if t=='spell':h+='<a href="/guide/talents/">Talent Calculator</a> · <a href="/guide/classes/">Class guides</a>'
   h+=relations(db,r['k'],p,page)
  elif path==BASE+'compare/':title='Compare equipment';h+='</nav>'+compare(db,p)
  elif t or path==BASE:
   if t:title=CATS[t]
   h+=' › '+title+'</nav>'+form(t,p)
   if t=='item':h+='<a href="/database/compare/">Compare equipment ›</a>'
   if t in ('vendor','trainer'):
    h+='<p>Search by name or open a listing to filter its '+('inventory' if t=='vendor' else 'lessons')+'.</p>'
   if t or p.get('q'):
    rows=search(db,t,p,31,(page-1)*30)
    h+=(''.join(row(r) for r in rows[:30]) or '<p>No matching records. Try a shorter name or remove a filter.</p>')+pager(p,page,len(rows)>30)
   else:
    counts=dict(db.execute('select * from counts'))
    hidden=state()/'library.hidden'
    hide=hidden.read_text().split() if hidden.exists() else []
    h+='<div class="libgrid">'+''.join(f'<a href="{cat(a)}"><b>{GLYPH[a]}</b>{n}<small>{counts[a]:,}</small></a>' for a,n in CATS.items() if counts.get(a) and a not in hide)+'</div><h3>From the archives</h3>'
    for k in ['item19019','map532','creature22917','quest7848','spell116']:
     if r:=get(db,k):h+=row(r)
    h+='<div id="librecent"></div>'
  else:return 404,render(BASE,'Entry unavailable',form('',{}))
  return code,render(path,title,h+'</section>')
def refs(text):
 import realm_modules
 if '[' not in text or not realm_modules.enabled('library'):return text
 try:
  with closing(connect()) as db:
   def resolve(m):
    r=get(db,('creature' if m[1]=='npc' else m[1])+m[2])
    return link(r) if r else m[0]
   return re.sub(r'\[(item|npc|quest|spell|creature)=([1-9][0-9]{0,8})\]',resolve,text,count=40)
 except sqlite3.Error:return text
def chrome(page,path,user):
 import post
 page=page.replace('</head>','<link rel="stylesheet" href="/database/style/"><script defer integrity="sha256-UKEuU6k7F7FwY5w+8kZR87go3nQEcVb8u28kjIOcjUU=" src="/database/script/"></script></head>',1)
 page=page.replace('<li><a href="/guide/">Guide Index</a></li>','<li><a href="/guide/">Guide Index</a></li><li><a href="/database/">Living Encyclopedia</a></li>')
 for a in ['dungeons','raids','professions','mounts','quests']:
  page=page.replace('href="/guide/'+a+'/"','href="/database/'+a+'/"')
 if path.startswith(('/account/scriptorium/','/forums/')) and '<textarea' in page:
  page=page.replace('</main>','<p class="lib">Encyclopedia links · [item=19019] [spell=116] [quest=7848] [npc=22917]</p></main>',1)
 if path.startswith(('/guide/classes/','/guide/races/','/guide/talents/')):
  page=page.replace('</main>','<p class="lib"><a href="/database/spells/">Spellbook</a> · <a href="/database/talents/">Talent records</a> · <a href="/database/spells/?role=racial">Racial abilities</a></p></main>',1)
 if user and post.owner(user):page=page.replace('<a href="/account/portraits/">','<a href="/account/database/">Royal Archivist</a><a href="/account/portraits/">',1)
 return page
def asset(env,start):
 path=env['PATH_INFO'];mime='text/html';body=''
 if path in (BASE+'script/',BASE+'style/'):
  js=path.endswith('script/');mime='application/javascript' if js else 'text/css'
  body=(ROOT/('library.js' if js else 'library.css')).read_text()
 elif INDEX.exists():
  try:
   p=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=4))
   with closing(connect()) as db:
    if path==BASE+'suggest/':
     mime='application/json';q=p.get('q','')
     body=json.dumps(list(dict.fromkeys(r['n'] for r in search(db,p.get('type',''),p,32)))[:10]) if len(q)>=2 else '[]'
    elif r:=get(db,p.get('k','')):body=info(r,True)
  except (ValueError,sqlite3.Error):pass
 data=body.encode()
 start('200 OK' if data else '404 Not Found',[('Content-Type',mime+'; charset=utf-8'),('Content-Length',str(len(data))),('Cache-Control','public,max-age=300'),('X-Content-Type-Options','nosniff')])
 return [data if env['REQUEST_METHOD']=='GET' else b'']
