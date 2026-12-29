"""Operator-side, read-only TBC import. Run under timeout with low priority."""
import os,sys,json,struct,re,sqlite3,fcntl,time,pymysql
from pathlib import Path
from collections import defaultdict
cfg=json.load(open(sys.argv[1]))
out=Path(cfg['output'])
lock=open(out/'build.lock','w')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
tmp=out/'next.db'
tmp.unlink(missing_ok=True)
db=sqlite3.connect(tmp)
x=db.execute
db.executescript('''pragma journal_mode=off;pragma cache_size=-10000;
create table book(k text primary key,t text,id int,n text,s text,l int,q int,d text);
create table tag(t text,k text,primary key(t,k)) without rowid;
create table edge(a text,b text,r text,v text);
create table meta(name text,value text);''')
conn=pymysql.connect(unix_socket=cfg.get('socket','/run/mysqld/mysqld.sock'),database=cfg['world'],charset='utf8mb4',read_default_file=cfg.get('defaults'),cursorclass=pymysql.cursors.SSDictCursor,autocommit=True)
conn.cursor().execute('SET SESSION TRANSACTION READ ONLY')
import one_world
native=cfg.get('implementation')=='one'
def rows(table,fields='*'):
 if native and table=='spell_template':
  yield from one_world.spells(dbc('Spell'))
  return
 if native and (table=='creature_spell_list' or table.startswith('instance_dungeon_encounters ')):return
 if native and table in one_world.RELATIONS:
  fields,table='entry AS id,quest',one_world.RELATIONS[table]
 with conn.cursor() as c:
  try:c.execute('SELECT '+fields+' FROM '+table)
  except pymysql.MySQLError as err:
   if err.args[0] not in (1146,1054,1142):raise
   x('insert into meta values("missing",?)',(table,));return
  for row in c:yield one_world.adapt(table,row) if native else row
def dbc(name):
 p=Path(cfg.get('dbc',''))/(name+'.dbc')
 if not p.exists():
  x('insert into meta values("missing",?)',(name,));return
 with p.open('rb') as f:
  magic,count,n,w,size=struct.unpack('<4s4I',f.read(20))
  if magic!=b'WDBC' or n*4!=w:raise ValueError(name)
  f.seek(20+w*count);s=f.read(size);f.seek(20)
  def text(i):return s[i:s.index(b'\0',i)].decode(errors='replace').strip()
  for _ in range(count):yield struct.unpack('<%dI'%n,f.read(w)),text
def tag(k,*tags):
 for t in tags:
  if t:x('insert or ignore into tag values(?,?)',(t,k))
def book(t,i,n,d={},l=0,q=-1):
 k=t+str(i)
 if n and not re.search(r'(?i)\b(?:zzold|unused|deprecated|debug|test|dnt|internal|placeholder)\b|^zz',n):
  x('insert or replace into book values(?,?,?,?,?,?,?,?)',(k,t,i,n,n.casefold(),l,q,json.dumps({a:b for a,b in d.items() if b and not a.endswith(('ScriptName','AIName','Script'))},default=float,ensure_ascii=False)))
  tag(k,t)
 return k
def edge(a,t,i,r,v=''):
 if a and (i or t=='map'):x('insert into edge values(?,?,?,?)',(a,t+str(i),r,str(v or '')))
def money(c):
 g,c=divmod(abs(c),10000);s,c=divmod(c,100)
 return ' '.join(str(n)+u for n,u in zip((g,s,c),'gsc') if n)
prof=dict(zip([171,164,333,202,182,755,165,186,393,197,185,129,356],'Alchemy Blacksmithing Enchanting Engineering Herbalism Jewelcrafting Leatherworking Mining Skinning Tailoring Cooking First_Aid Fishing'.replace('First_Aid','First-aid').split()))
for i,n in prof.items():book('profession',i,n.replace('-',' '))
def names(file,col):return {r[0]:s(r[col]) for r,s in dbc(file)}
for i,n in names('Faction',23).items():book('faction',i,n)
fac={r[0]:r[1] for r,s in dbc('FactionTemplate')}
family=names('CreatureFamily',8);types=names('CreatureType',1)
instances={r['map']:r for r in rows('instance_template','map,levelMin,levelMax,maxPlayers')}
maps={}
for r,s in dbc('Map'):
 maps[r[0]]=r[2]
 k=book('map',r[0],s(r[4]),instances.get(r[0],{}))
 tag(k,{1:'dungeon',2:'raid'}.get(r[2]))
 edge(k,'zone',r[27],'Linked area')
for r,s in dbc('AreaTable'):
 k=book('zone',r[0],s(r[11]));edge(k,'map',r[1],'Map');edge(k,'zone',r[2],'Parent zone')
for r in rows('areatrigger_teleport'):
 k='map'+str(r['target_map'])
 for a in ['required_item','required_item2','heroic_key','heroic_key2','required_quest_done','required_quest_done_heroic']:
  edge(k,'quest' if 'quest' in a else 'item',r[a],a.replace('_',' '),r['name'])
for r in rows('instance_dungeon_encounters d join instance_encounters e on e.entry=d.Id','MapId,EncounterName,creditType,creditEntry,Difficulty'):
 if not r['creditType']:
  tag('creature'+str(r['creditEntry']),'boss')
  edge('map'+str(r['MapId']),'creature',r['creditEntry'],'Encounter',r['EncounterName']+(' · heroic' if r['Difficulty']==1 and maps.get(r['MapId'])==1 else ''))
for i,n in cfg.get('bosses',{}).items():
 for j in n:tag('creature'+str(j),'boss');edge('map'+i,'creature',j,'Encounter')
cat=json.load(open(cfg['catalog'])) if cfg.get('catalog') and Path(cfg['catalog']).exists() else {}
for r,text in dbc('ItemSet'):
 if len(r)==53:cat.setdefault('sets',{}).setdefault(str(r[0]),[text(r[1]),[(r[j+8],r[j]) for j in range(35,43) if r[j]]])
for i,(n,bonuses) in cat.get('sets',{}).items():
 k=book('set',int(i),n)
 for count,spell in bonuses:edge(k,'spell',spell,'Set bonus',str(count)+' pieces')
sources=defaultdict(list)
prices={}
for r in rows('item_template'):
 i=r['entry'];prices[i]=money(r['BuyPrice'])
 k=book('item',i,r['name'],r,r['ItemLevel'],r['Quality'])
 edge(k,'set',r['itemset'],'Equipment set');edge(k,'quest',r['startquest'],'Starts')
 edge(k,'profession',r['RequiredSkill'],'Requires skill',r['RequiredSkillRank'])
 if r['RequiredReputationFaction']:
  tag(k,'reward');edge(k,'faction',r['RequiredReputationFaction'],'Reputation','Hated Hostile Unfriendly Neutral Friendly Honored Revered Exalted'.split()[min(7,r['RequiredReputationRank'])])
 if r['DisenchantID']:sources['disenchant',r['DisenchantID']].append(k)
 for j in '12345':
  sp=r['spellid_'+j]
  if sp>0:
   cd=r['spellcooldown_'+j]
   edge(k,'spell',sp,{0:'Use',1:'Equip',2:'Chance on hit',6:'Learn'}.get(r['spelltrigger_'+j],'Effect'),str(cd/1000)+' s' if cd>0 else '')
print('items',flush=True)
for r in rows('creature_template'):
 i=r['Entry'];r['Kind']=types.get(r['CreatureType']);r['Species']=family.get(r['Family'])
 k=book('creature',i,r['Name'],r,r['MinLevel'])
 if native and r['FactionHorde']!=r['FactionAlliance']:
  for side in ('Alliance','Horde'):
   edge(k,'faction',fac.get(r['Faction'+side]),'Faction',side)
 else:edge(k,'faction',fac.get(r['Faction']),'Faction')
 edge(k,'creature',r['HeroicEntry'],'Heroic')
 for t,a in zip('creature pickpocketing skinning vendor trainer ability'.split(),'LootId PickpocketLootId SkinningLootId VendorTemplateId TrainerTemplateId SpellList'.split()):
  if r[a]:sources[t,r[a]].append(k)
 for flag,t in [(2,'giver'),(16,'trainer'),(128,'vendor')]:
  if r['NpcFlags']&flag:tag(k,t)
 if r['Rank']==3:tag(k,'boss')
for r in rows('gameobject_template'):
 if r['type'] not in (0,1,2,3,5,6,8,10,11,17,18,19,22,23,25):continue
 k=book('object',r['entry'],r['name'],r)
 if r['type'] in (3,25):sources['gameobject',r['data1']].append(k)
for t in ['creature','gameobject']:
 for r in rows(t,'distinct id,map,spawnMask'):
  k=('object' if t=='gameobject' else t)+str(r['id'])
  edge(k,'map',r['map'],'Spawn map',{1:'Normal',2:'Heroic',3:'Both'}.get(r['spawnMask'],'') if maps.get(r['map'])==1 else '')
  tag(k,{1:'dungeonNPC',2:'raidNPC'}.get(maps.get(r['map'])))
 for suffix,label in [('questrelation','Starts'),('involvedrelation','Completes')]:
  for r in rows(t+'_'+suffix):
   edge(('creature' if t=='creature' else 'object')+str(r['id']),'quest',r['quest'],label)
for r in rows('creature_template_spells'):
 for j in range(1,11):edge('creature'+str(r['entry']),'spell',r.get('spell'+str(j),0),'Ability')
for r in rows('creature_spell_list'):
 for k in sources.get(('ability',r['Id']),[]):edge(k,'spell',r['SpellId'],'Ability')
costs={r[0]:r for r,s in dbc('ItemExtendedCost')}
for t in ['vendor','trainer']:
 for suffix in ['','_template']:
  for r in rows('npc_'+t+suffix):
   for k in (sources.get((t,r['entry']),[]) if suffix else ['creature'+str(r['entry'])]):
    tag(k,t)
    note=' · conditional' if r.get('condition_id') else ''
    if t=='vendor':
     i=r['item'];cost=r['ExtendedCost'];v=prices.get(i,'')
     if cost:
      v='Cost #'+str(cost)
      if cost in costs:
       c=costs[cost];v+=''.join(' · '+str(c[j])+a for j,a in [(1,' honor'),(2,' arena points'),(13,' rating')] if c[j])
       for j in range(3,8):
        if c[j]:edge('item'+str(i),'item',c[j],'Purchased with',str(c[j+5])+' × · cost #'+str(cost))
     edge(k,'item',i,'Sells',v+(f" · stock {r['maxcount']}" if r['maxcount'] else '')+note)
    else:
     v=money(r['spellcost'])
     if r['reqlevel']:v+=f" · level {r['reqlevel']}"
     if r['reqskill']:v+=' · '+prof.get(r['reqskill'],str(r['reqskill']))+' '+str(r['reqskillvalue'])
     for j in '123':
      if r.get('ReqAbility'+j):v+=' · requires spell '+str(r['ReqAbility'+j])
     edge(k,'spell',r['spell'],'Trains',v+note)
for r in rows('quest_template'):
 k=book('quest',r['entry'],r['Title'],r,r['QuestLevel'])
 if r['ZoneOrSort']>0:edge(k,'zone',r['ZoneOrSort'],'Zone')
 if r['SpecialFlags']&1:tag(k,'repeatable')
 if r['QuestFlags']&4096:tag(k,'daily')
 for a,label in [('PrevQuestId','Prior quest'),('NextQuestId','Next dependency'),('NextQuestInChain','Next in chain'),('BreadcrumbForQuestId','Breadcrumb')]:
  edge(k,'quest',abs(r[a]),label,'active link' if r[a]<0 else '')
 for a,t in [('RequiredSkill','profession'),('SrcItemId','item'),('RewSpell','spell'),('RewSpellCast','spell'),('RequiredMinRepFaction','faction'),('RequiredMaxRepFaction','faction')]:edge(k,t,r[a],a)
 for a,count,label in [('ReqItem',4,'Requires'),('RewChoiceItem',6,'Choose'),('RewItem',4,'Rewards'),('ReqCreatureOrGO',4,'Objective')]:
  for j in range(1,count+1):
   i=r[a+'Id'+str(j)];edge(k,('creature' if i>0 else 'object') if a.startswith('ReqC') else 'item',abs(i),label,r[a+'Count'+str(j)])
 for j in '12345':edge(k,'faction',r['RewRepFaction'+j],'Reputation reward',r['RewRepValue'+j])
print('quests',flush=True)
def signed(i):return i if i<2**31 else i-2**32
desc={r[0]:s(r[161]) for r,s in dbc('Spell') if len(r)==216}
duration={r[0]:signed(r[1]) for r,s in dbc('SpellDuration')}
cast={r[0]:signed(r[1]) for r,s in dbc('SpellCastTimes')}
ranges={r[0]:struct.unpack('<ff',struct.pack('<II',*r[1:3])) for r,s in dbc('SpellRange')}
pets={r[0] for r,s in dbc('SummonProperties') if r[3]==5}
for r,s in dbc('Talent'):
 for i in r[4:9]:
  if i:tag('spell'+str(i),'talent')
for r,s in dbc('SkillLineAbility'):
 if r[1] in prof:
  k='spell'+str(r[2])
  edge(k,'profession',r[1],'Profession',' · '.join(a+str(r[j]) for j,a in [(7,'Skill '),(11,'Yellow '),(10,'Grey ')] if r[j]))
 if r[3]:tag('spell'+str(r[2]),'racial')
for r in rows('spell_chain'):edge('spell'+str(r['spell_id']),'spell',r['prev_spell'],'Previous rank')
for r in rows('spell_template'):
 i=r['Id'];k='spell'+str(i)
 for a in list(r):
  if re.fullmatch('SpellName[0-9]+|Rank(?:[2-9]|1[0-6])',a):del r[a]
 dur=duration.get(r['DurationIndex'])
 if dur:r['Duration']='Permanent' if dur==-1 else f'{dur/1000:g} s'
 if r['CastingTimeIndex'] in cast:r['Cast']=str(cast[r['CastingTimeIndex']]/1000)+' s'
 if r['RangeIndex'] in ranges:r['Range']='–'.join('%g'%a for a in ranges[r['RangeIndex']])+' yd'
 r['School']=' / '.join(a for j,a in enumerate('Physical Holy Fire Nature Frost Shadow Arcane'.split()) if r['SchoolMask']&(1<<j))
 text=cat.get('spells',{}).get(str(i),['',''])[1] or desc.get(i,'')
 if dur and dur>0:text=re.sub(r'\$d\b',f'{dur/1000:g} sec',text)
 for j in '123':
  eff=r['Effect'+j];aura=r['EffectApplyAuraName'+j];m=r['EffectMiscValue'+j]
  if aura==78:tag(k,'mount')
  if eff==28:
   edge(k,'creature',m,'Summons')
   if r['EffectMiscValueB'+j] in pets:tag(k,'companion')
  if eff in (24,53,54):tag(k,'recipe')
  qty=r['EffectBasePoints'+j]+r['EffectBaseDice'+j]
  fixed=r['EffectDieSides'+j]<=1 and not r['EffectRealPointsPerLevel'+j] and not r['EffectDicePerLevel'+j]
  if fixed and dur and dur>0 and r['EffectAmplitude'+j]>0 and dur%r['EffectAmplitude'+j]==0:
   text=text.replace('$o'+j,str(abs(qty)*dur//r['EffectAmplitude'+j]))
  if not fixed and r['EffectDieSides'+j]>=1 and qty>0 and not r['EffectDicePerLevel'+j] and '$s'+j in text:
   text=text.replace('$s'+j,str(qty)+'–'+str(r['EffectBasePoints'+j]+r['EffectDieSides'+j]))
   r['Scaling']='Base roll before level scaling and bonuses'
  if fixed:text=re.sub(r'\$s'+j+r'(?!\d)',str(abs(qty)),text)
  if eff==24:edge(k,'item',r['EffectItemType'+j],'Creates',qty if fixed and qty>0 else '')
  edge(k,'spell',r['EffectTriggerSpell'+j],'Teaches' if eff==36 else 'Triggers')
 if '$' in text:
  text=re.sub(r'\$(?:[0-9]*[a-zA-Z]+[0-9]*)','[…] ',text)
  if '$' in text or ';' in text:text='Variable description · see effect and requirement data.'
  else:r['Scaling']='[…] denotes a variable value.'
 r['Description']=text
 for j in '12345678':
  a=r['Reagent'+j]
  if a>0:edge(k,'item',a,'Reagent',r['ReagentCount'+j]);tag('item'+str(a),'material')
 for j in '12':edge(k,'item',r['Totem'+j],'Tool')
 book('spell',i,r['SpellName'],r,r['SpellLevel'])
print('spells',flush=True)
for t,label in zip('reference creature gameobject item disenchant fishing skinning pickpocketing prospecting'.split(),['Pool','Drops','Object loot','Contains','Disenchants','Fishing','Skinning','Pickpocket','Prospecting']):
 for r in rows(t+'_loot_template','entry,item,ChanceOrQuestChance as chance,groupid,mincountOrRef as low,maxcount as high,condition_id'):
  i=r['entry'];low=r['low'];high=r['high'];p=r['chance'];g=r['groupid']
  if t=='reference':ks=['pool'+str(i)]
  elif t in ('item','prospecting','fishing'):ks=[('zone' if t=='fishing' else 'item')+str(i)]
  else:ks=sources.get((t,i),[])
  if not ks:continue
  v=(f'{high} reference rolls' if low<0 else f'×{low}' + (f'–{high}' if high!=low else ''))
  v+=(' · base %g%%'%abs(p) if p else ' · shared weight' if g else ' · unresolved')+(f' · group {g}' if g else '')+(' · quest only' if p<0 else '')+(' · conditional' if r['condition_id'] else '')
  for k in ks:
   if low<0:edge(k,'pool',-low,label,v)
   else:edge(k,'item',r['item'],label,v)
x("insert into book select distinct a,'pool',cast(substr(a,5) as integer),'Loot table '||substr(a,5),a,0,-1,'{}' from edge where a glob 'pool*'")
x("insert or ignore into tag select distinct 'loot',a from edge where r in ('Pool','Drops','Object loot','Contains','Disenchants','Fishing','Skinning','Pickpocket','Prospecting')")
print('index',flush=True)
from functools import lru_cache
@lru_cache(4096)
def grid(m,gx,gy):
 p=Path(cfg['maps'])/f'{m:03}{gx:02}{gy:02}.map'
 if p.exists():
  with p.open('rb') as f:
   if f.read(8)!=b'MAPSs1.4':return
   f.seek(struct.unpack('<I',f.read(4))[0])
   if f.read(4)!=b'AREA':return
   flags,a=struct.unpack('<HH',f.read(4))
   return [a]*256 if flags&1 else struct.unpack('<256H',f.read(512))
areas={r[3]:(r[0],r[2] or r[0],r[1]) for r,s in dbc('AreaTable') if r[3]}
bounds={r[2]:struct.unpack('<4f',struct.pack('<4I',*r[4:8])) for r,s in dbc('WorldMapArea') if r[2]}
if cfg.get('maps'):
 seen=set()
 for t in ['gameobject','creature']:
  for r in rows(t,'id,map,position_x,position_y'):
   m=r['map']
   if m not in (0,1,530):continue
   a,b=float(r['position_x']),float(r['position_y'])
   u,v=[16*(32-n/(1600/3)) for n in (a,b)]
   g=grid(m,int(u)//16,int(v)//16)
   if not g:continue
   z=areas.get(g[int(u)%16*16+int(v)%16])
   if not z or z[2]!=m:continue
   k=('object' if t=='gameobject' else t)+str(r['id'])
   if (k,z[0]) in seen:continue
   seen.add((k,z[0]))
   note=''
   if z[1] in bounds:
    l,h,top,bot=bounds[z[1]]
    if h!=l and top!=bot:
     px,py=100*(b-l)/(h-l),100*(a-top)/(bot-top)
     if 0<=px<=100 and 0<=py<=100:note=f'Sample {px:.1f}, {py:.1f}'
   edge(k,'zone',z[1],'Terrain zone',note)
   if z[0]!=z[1]:edge(k,'zone',z[0],'Subzone')
else:x('insert into meta values("missing","Terrain grids")')
groups=defaultdict(list)
for i,g in x("select id,json_extract(d,'$.ExclusiveGroup') from book where t='quest'"):
 if g:groups[g].append(i)
for g,ids in groups.items():
 for i in ids:
  for j in ids[:50]:
   if i!=j:edge('quest'+str(i),'quest',j,'Alternative' if g>0 else 'All-group member')
x("insert or ignore into tag select 'pool',k from book where t='pool'")
# Bounded roll-up for nested reference tables. Retain the raw links for inspection.
x('create index pool_links on edge(b) where b glob "pool*"')
x("""with recursive parents(pool,src,depth) as (
 select b,a,1 from edge where b glob 'pool*'
 union select p.pool,e.a,p.depth+1 from parents p join edge e on p.src=e.b where e.b glob 'pool*' and p.depth<6 limit 120000)
 insert into edge select distinct pool,src,'Indirect source','Via nested reference' from parents where depth>1 and src not glob 'pool*'""")
x("insert into edge select distinct e.a,v.a,'Instance quest','Linked area' from edge e join edge v on e.b=v.b where e.r='Linked area' and v.r='Zone'")
x('create table search as select k,t,id,n,s,l,q from book')
x('create index sn on search(s)')
x('create unique index sk on search(k)')
x('create index si on search(id)')
db.executescript('''create index ea on edge(a,r,b); create index eb on edge(b,r,a);
create index name on book(s);create index num on book(id);create index tk on tag(k,t);
create table counts as select tag.t,count(*) n from tag join book using(k) group by tag.t;
create index type on book(t,s);
insert into edge select distinct p.b,r.b,'Profession material','Used by a recipe' from edge p join edge r on p.a=r.a where p.r='Profession' and r.r='Reagent';
insert into edge select distinct z.b,z.a,t.t||' location','' from edge z join tag t on t.k=z.a where z.r in ('Terrain zone','Spawn map') and t.t in ('vendor','trainer','giver');
insert into edge select distinct c.a,l.b,'Encounter loot','Direct table' from edge c join edge l on l.a=c.b where c.r='Encounter' and l.r='Drops' and l.b glob 'item*';
insert into edge select distinct c.b,l.b,'Instance faction','' from edge c join edge l on l.a=c.b where c.r='Spawn map' and l.r='Faction' and c.b in (select k from tag where t in ('raid','dungeon'));''')
for t in ('item','creature','quest'):
 if not x('select 1 from book where t=?',(t,)).fetchone():raise ValueError(t)
x('insert into meta values("built",?)',(time.strftime('%F %T UTC',time.gmtime()),))
db.commit();db.close();tmp.chmod(0o644);os.replace(tmp,out/'library.db')
