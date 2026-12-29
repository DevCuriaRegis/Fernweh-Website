"""Read-only, scheduled observation. No visitor requests reach this importer."""
import sys,os,sqlite3,time,json,re,socket,fcntl,pymysql
from pathlib import Path
from realm_common import classify,uptime_seconds
cfg=json.load(open(sys.argv[1]))
base=Path(cfg['output']);base.mkdir(mode=0o755,exist_ok=True)
lock=open(base/'observe.lock','w')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
rid=int(cfg['id']);now=int(time.time())
db=sqlite3.connect(base/'realm.sqlite',timeout=4)
x=db.execute
x('create table if not exists sample(realm int,stamp int,state text,others int,bots int,alliance int,horde int,uptime int,primary key(realm,stamp))')
x('create table if not exists snapshot(realm int,k text,stamp int,data text,primary key(realm,k))')
def put(k,v):x('replace into snapshot values(?,?,?,?)',(rid,k,now,json.dumps(v,separators=(',',':'))))
def table(schema,t):
 n=cfg[schema]
 if not re.fullmatch('[a-zA-Z0-9_]+',n):raise ValueError(schema)
 return f'`{n}`.`{t}`'
def probe(port):
 try:
  with socket.create_connection((cfg.get('probe_host','127.0.0.1'),port),.5):return True
 except OSError:return False
con=pymysql.connect(unix_socket=cfg.get('socket','/run/mysqld/mysqld.sock'),read_default_file=cfg.get('defaults'),charset='utf8mb4',connect_timeout=3,read_timeout=6,autocommit=True,cursorclass=pymysql.cursors.DictCursor)
con.cursor().execute('SET SESSION TRANSACTION READ ONLY')
con.cursor().execute('SET SESSION max_statement_time=4')
def rows(sql,args=()):
 with con.cursor() as cur:
  cur.execute(sql,args);return cur.fetchall()
C=table('characters','characters');U=table('realmd','account')
row,=rows("select * from "+table('portal','portal_status'))
auth,world=probe(cfg.get('auth_port',3724)),probe(cfg.get('world_port',8085))
state=classify(row,auth,world);up=uptime_seconds(row,world)
counts=[None]*4
if state=='Online':
 stats,=rows(f"""select count(*) n, count(case when race in (1,3,4,7,11) then 1 end) a,count(case when race in (2,5,6,8,10) then 1 end) h from {C} where online=1 and deleteDate is null""")
 if stats['n']==row['population']+row['bots']:counts=[int(row['population']),int(row['bots']),stats['a'],stats['h']]
x('insert or ignore into sample values(?,?,?,?,?,?,?,?)',(rid,now,state,*counts,up))
x('delete from sample where realm=? and stamp<?',(rid,now-86400*max(1,min(3650,int(cfg.get('retention',365))))))
x("insert or ignore into snapshot values(?,'start',?,'{}')",(rid,now))
put('heartbeat',{'state':state,'up':up,'counts':counts})
db.commit()
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import logging
def optional(fn):
 try:
  with db:fn()
 except Exception as exc:logging.warning('%s unavailable (%s)',fn.__name__,type(exc).__name__)
def fields(file,keys):
 result={}
 if cfg.get('config') and (path:=Path(cfg['config'])/file).is_file():
  for line in path.read_text(errors='replace').splitlines():
   k,_,v=line.partition('=')
   k=k.strip();v=v.split('#')[0].strip()
   if k in keys and re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,8})?',v):result[k]=float(v)
 return result
xp=['Rate.'+n for n in ['XP.Kill','XP.Quest','XP.Explore','Pet.XP.Kill']]
allowed='GameType CharactersPerRealm StartPlayerLevel StartPlayerMoney MaxPlayerLevel MinPetitionSigns MailDeliveryDelay AllowTwoSide.Accounts MaxPrimaryTradeSkill Rate.Reputation.Gain Rate.Reputation.LowLevel.Kill Rate.Reputation.LowLevel.Quest Rate.Drop.Money Rate.Rest.InGame Rate.Rest.Offline.InTavernOrCity Rate.Rest.Offline.InWilderness SkillGain.Crafting SkillGain.Gathering SkillGain.Weapon SkillGain.Defense'.split()+[k+s for k in xp for s in ('','.Vanilla','.BC')]+['Rate.Drop.Item.'+s for s in 'Poor Normal Uncommon Rare Epic Legendary Artifact Referenced Quest'.split()]
rates=fields('mangosd.conf',allowed)
rates.update({k:v for k,v in cfg.get('rates',{}).items() if k in allowed and isinstance(v,(float,int))})
cap=int(rates.get('MaxPlayerLevel',cfg.get('max_level',70)))
ext=[]
for file,key,label in [('achievements','Achievements.Enable','Achievements'),('ahbot','AhBot.Enabled','Auction house bot module'),('aiplayerbot','AiPlayerbot.Enabled','PlayerBots'),('barber','Barber.Enable','Barber services'),('trainingdummies','Trainingdummies.Enable','Training dummies'),('dualspec','Dualspec.Enable','Dual specialization'),('transmog','Transmog.Enable','Transmogrification')]:
 if fields(file+'.conf',[key]).get(key)==1:ext.append(label)
put('meta',dict(name=cfg['name'],client=cfg['client'],expansion=cfg['expansion'],zone=cfg.get('zone','UTC'),retention=cfg.get('retention',365),cap=cap,rates=rates,extensions=cfg.get('extensions',ext),bots=bool(cfg.get('bot_prefix')),description=cfg.get('description','')))
db.commit()
skills=(171,164,333,202,755,165,197,182,186,393,185,129,356)
schools=(9787,9788,10656,10658,10660,17039,17040,17041,20219,20222,26797,26798,26801,28672,28675,28677)
prefix=cfg.get('bot_prefix','')
if not re.fullmatch('[a-zA-Z0-9]*',prefix):raise ValueError('prefix')
elig=f"c.deleteDate is null and c.name<>'' and a.gmlevel=0"
if prefix:elig+=f" and left(a.username,{len(prefix)})<>'{prefix}'"
if cfg.get('registry',False):elig+=f" and not exists(select 1 from {table('characters','ai_playerbot_random_bots')} b where b.bot=c.guid and b.event='add' and b.value>0)"
G=table('characters','guild_member');F=table('characters','guild')
limit=max(100,min(100000,int(cfg.get('limit',20000))))
def bounded(sql):
 result=rows(sql+f' limit {limit+1}')
 if len(result)>limit:raise ValueError('collection limit')
 return result
def characters():
 chars={r['guid']:r for r in bounded(f"""select c.guid,c.race,c.class,c.level,c.online,c.logout_time,g.guildid from {C} c join {U} a on a.id=c.account left join {G} g on g.guid=c.guid where {elig}""")}
 prof=defaultdict(dict);spec=defaultdict(list)
 for r in bounded(f"select guid,skill,value from {table('characters','character_skills')} where skill in {skills}"):
  if r['guid'] in chars:prof[r['guid']][r['skill']]=r['value']
 for r in bounded(f"select guid,spell from {table('characters','character_spell')} where spell in {schools} and disabled=0"):
  if r['guid'] in chars:spec[r['guid']].append(r['spell'])
 groups=defaultdict(lambda:defaultdict(Counter));marks={};guilds={}
 for g,r in chars.items():
  lev=r['level'];guild=r['guildid'];side='Alliance' if r['race'] in (1,3,4,7,11) else 'Horde' if r['race'] in (2,5,6,8,10) else 'Other'
  if guild:
   v=guilds.setdefault(guild,[0,0,side]);v[0]+=1;v[1]+=int(lev==cap)
  for cohort,ok in [('Existing',True),('Online',r['online']),('Active',r['online'] or r['logout_time']>=now-30*86400),('Maximum',lev==cap)]:
   if not ok:continue
   a=groups[cohort]
   for field,value in [('Faction',side),('Race',r['race']),('Class',r['class']),('Level',lev),('Guild','Member' if guild else 'Unaffiliated'),('Range',str(cap) if lev==cap else f'{max(1,lev//10*10)}–{min(cap-1,lev//10*10+9)}')]:a[field][value]+=1
   for sk,v in prof[g].items():
    a['Secondary' if sk in (185,129,356) else 'Primary'][sk]+=1
    if v>=300:a['Skill 300+'][sk]+=1
   for sp in spec[g]:a['Schools'][sp]+=1
  marks[g]=[lev,[k for k,v in prof[g].items() if v>=375]]
 put('census',groups)
 public={}
 for r in bounded(f'select guildid,name,leaderguid from {F}'):
  gid=r['guildid']
  if gid in guilds and r['leaderguid'] in chars:public[gid]=[r['name'],*guilds[gid],r['leaderguid']]
 put('guilds',public)
 x('create table if not exists progress(realm int,kind text,who int,value int,stamp int,primary key(realm,kind,who,value))')
 def mark(kind,g,v):x('insert or ignore into progress values(?,?,?,?,?)',(rid,kind,g,v,now))
 last=x("select data from snapshot where realm=? and k='baseline'",(rid,)).fetchone()
 if last:
  old=json.loads(last[0])
  for g,(lev,master) in marks.items():
   prev=old['m'].get(str(g))
   if prev:
    if prev[0]<lev and (lev==cap or lev in (20,40,60)):mark('Level',g,lev)
    for k in set(master)-set(prev[1]):mark('Profession',g,k)
  for gid in public:
   if gid not in old['g']:mark('Guild',gid,0)
 put('baseline',dict(m=marks,g=list(public)))
 x("delete from progress where realm=? and stamp<?",(rid,now-86400*int(cfg.get('retention',365))))
def awards():
 if not cfg.get('awards'):return
 last=x("select stamp from snapshot where realm=? and k='awards'",(rid,)).fetchone()
 if last and state=='Online':
  for r in bounded(f"""select t.guid,t.achievement,t.date from {table('characters','character_achievement')} t join {C} c on c.guid=t.guid join {U} a on a.id=c.account where t.date>{int(last[0])} and t.date<={now} and {elig}"""):
   x('insert or ignore into progress values(?,?,?,?,?)',(rid,'Achievement',r['guid'],r['achievement'],r['date']))
 put('awards',{})
def calendar_sync():
 W=lambda t:table('world',t)
 active={r['event'] for r in rows('select event from '+table('characters','game_event_status'))} if state=='Online' else set()
 zone=ZoneInfo(cfg.get('zone','UTC'));today=datetime.fromtimestamp(now,zone)
 start=now-40*86400;end=now+370*86400
 holidays=[];links=defaultdict(list)
 for r in rows(f"select event,quest from {W('game_event_quest')} where event>0 limit 3000"):
  if len(links[r['event']])<4:links[r['event']].append(r['quest'])
 if cfg.get('implementation')=='one':
  events=f"select entry,1 t,occurence freq,length minutes,description title,start_time,end_time from {W('game_event')} where holiday>0 limit 150"
 else:
  events=f"""select e.entry,e.schedule_type t,e.occurence freq,e.length minutes,e.description title,s.start_time,s.end_time from {W('game_event')} e left join {W('game_event_time')} s using(entry) where e.holiday>0 and e.linkedTo=0 and e.EventGroup=0 limit 150"""
 for r in rows(events):
  i=r['entry'];t=r['t'];times=[];days=r['minutes']*60
  if t==1 and r['start_time'] and r['freq']>=1440:
   first=int(r['start_time'].replace(tzinfo=zone).timestamp());until=int(r['end_time'].replace(tzinfo=zone).timestamp());freq=r['freq']*60
   for v in range(first+max(0,(start-first)//freq)*freq,min(end,until),freq):times.append([v,min(until,v+days)])
  elif t==11 and r['start_time']:
   for year in range(today.year-1,today.year+3):
    v=int(r['start_time'].replace(year=year,tzinfo=zone).timestamp());until=int(r['end_time'].replace(year=year,tzinfo=zone).timestamp())
    times.append([v,min(v+days,until)])
  elif t in (2,3,4):
   for year in range(today.year-1,today.year+3):
    for month in range(t-1,13,3):
     d=datetime(year,month,1,tzinfo=zone);d+=timedelta(days=(-d.weekday())%7)
     times.append([int(d.timestamp()),min(int(d.timestamp())+days,int((d+timedelta(days=7)).timestamp()))])
  elif t==13:
   for y in range(today.year,today.year+2):
    a=y%19;b=y//100;c=y%100;h=(19*a+b-b//4-(b-(b+8)//25+1)//3+15)%30;l=(32+2*(b%4)+2*(c//4)-h-c%4)%7
    j=h+l-7*((a+11*h+22*l)//451)+114
    v=int(datetime(y,j//31,j%31+1,tzinfo=zone).timestamp());times.append([v,v+min(days,604800)])
  times=[pair for pair in times if start<pair[1] and pair[0]<end and pair[0]<pair[1]]
  holidays.append(dict(id=i,title=r['title'].strip(),times=times,active=i in active,links=links[i]))
 put('events',holidays)
optional(characters)
optional(awards)
optional(calendar_sync)
def school_names():
 if cfg.get('implementation')=='one':
  with sqlite3.connect((Path(cfg['index'])/'library.db').as_uri()+'?mode=ro',uri=True) as lib:
   put('schools',dict(lib.execute(f"select id,n from book where t='spell' and id in {schools}")))
  return
 put('schools',{r['Id']:r['SpellName'] for r in rows(f"select Id,SpellName from {table('world','spell_template')} where Id in {schools}")})
optional(school_names)
