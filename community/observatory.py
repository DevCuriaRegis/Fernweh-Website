"""Realm companion. Public data comes from the scheduled read-only projection."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import parse_qsl,quote,urlencode
from contextlib import closing
from functools import lru_cache
from collections import defaultdict
import os,time,json,re,sqlite3,calendar,secrets
import library,portraits
from trades_text import P,slug
e=library.e
num=library.num
DIR=Path(__file__).parent
import realm_config as config, realm_modules as modules
RID=config.RID
FILE=Path(os.environ['OBS_ROOT'])/'realm.sqlite'
BASE='/realm/'
ADMIN='/account/realm/'
NAV={'status':'Observatory','census':'Census','history':'History','chronicle':'Chronicle','calendar':'Calendar','guilds':'Guilds','information':'Realm guide','firsts':'Firsts','notices':'Notices'}
ALIASES={'':'status','events':'calendar','rates':'information','rules':'information','maintenance':'notices'}
KINDS=['Planned maintenance','Emergency maintenance','Website maintenance','Realm interruption','Authentication interruption','Scheduled restart','Gameplay update','Celebration','Community event','Historical record','Featured information','Realm rules']
MODES=['Draft','Published','Resolved']
FLAGS=['Population','PlayerBots','Census','History','Level','Profession','Guild','Achievement','Recruitment','Calendar']
def ts():return int(time.time())
def utc(stamp):return datetime.fromtimestamp(stamp,timezone.utc)
def when(stamp):
 if not stamp:return 'No observation yet'
 return f'<time datetime="{utc(stamp).isoformat()}">{e(config.stamp(stamp))}</time>'
def obs():
 c=sqlite3.connect(FILE.as_uri()+'?mode=ro',uri=True,timeout=.4)
 c.row_factory=sqlite3.Row
 return c
@lru_cache(maxsize=4)
def snapshots(mtime):
 with closing(obs()) as db:
  return {k:(stamp,json.loads(data)) for k,stamp,data in db.execute("select k,stamp,data from snapshot where realm=? and k!='baseline'",(RID,))}
def snap():
 try:return snapshots(FILE.stat().st_mtime_ns)
 except (OSError,sqlite3.Error):return {}
def part(k,default=None):return snap().get(k,(0,default if default is not None else {}))[1]
def stamp(k):return snap().get(k,(0,None))[0]
def fresh(k):return ts()-stamp(k)<int(os.getenv('OBS_STALE','720'))
def meta():return part('meta')
def statefile():return library.state()/f'observatory-{RID}.sqlite'
def site():
 c=sqlite3.connect(statefile(),timeout=2)
 c.row_factory=sqlite3.Row
 c.executescript("""create table if not exists settings(k text primary key,v text);
 create table if not exists posts(id integer primary key,kind text,title text,body text,service text,beg int,fin int,mode text,updated int);
 create table if not exists boards(gid int primary key,master int,owner int,body text,changed int);
 create table if not exists muted(gid int primary key);
 create table if not exists quiet(guid int primary key);""")
 return c
@lru_cache(maxsize=3)
def public(version):
 with closing(site()) as db:
  return dict(db.execute('select k,v from settings')),list(db.execute("select * from posts where mode!='Draft' order by beg desc limit 300"))
def settings():
 try:return public(statefile().stat().st_mtime_ns)
 except (OSError,sqlite3.Error):return {},[]
def on(k):
 module={'PlayerBots':'bots','Census':'census','History':'history','Calendar':'calendar','Achievement':'achievements','Guild':'guilds','Recruitment':'guilds'}.get(k)
 return modules.enabled(module) and settings()[0].get(k,'1')=='1' and (k!='PlayerBots' or meta().get('bots',True))
def population(info):
 state,count,checked,auth,world,bots,age=info
 if not on('Population'):count=bots='—'
 elif not on('PlayerBots'):
  if str(count).isdigit() and str(bots).isdigit():count=str(int(count)+int(bots))
  bots='—'
 return state,count,checked,auth,world,bots,age
def combined(info):
 if not str(info[1]).isdigit():return '—'
 return str(int(info[1])+(int(info[5]) if str(info[5]).isdigit() else 0))
def active(r):return r['mode']=='Published' and r['beg']<=ts() and (not r['fin'] or ts()<r['fin'])
def notices():return [r for r in settings()[1] if r['kind'] in KINDS[:7]]
def maintenance():return next((r for r in notices() if active(r) and r['kind'] in KINDS[:3]),None)
def factions(raw,visible):
 # The live view owns eligibility and totals. The Observatory heartbeat
 # carries [others, bots, Alliance, Horde] from one race projection.
 missing=dict(horde='—',alliance='—')
 if raw[0]!='Online' or combined(visible)=='—':return missing
 if combined(visible)=='0':return dict(horde='0',alliance='0')
 sampled,beat=snap().get('heartbeat',(0,{}))
 if not 0<=ts()-sampled<int(os.getenv('OBS_STALE','720')) or beat.get('state')!='Online':return missing
 counts=beat.get('counts')
 if not isinstance(counts,list) or len(counts)!=4 or any(type(v)!=int or v<0 for v in counts):return missing
 others,bots,alliance,horde=counts
 if (str(others),str(bots))!=(raw[1],raw[5]) or alliance+horde>others+bots:return missing
 # Unsupported races are included only in the independently measured total.
 return dict(horde=str(horde),alliance=str(alliance))

def public_info(info):
 v=population(info)
 result=dict(zip(('state','count','checked','auth','world','bots','seconds'),v),total=combined(v),**factions(info,v))
 for k in ('count','bots','total','horde','alliance'):result[k]=config.number(result[k])
 return result
def note(r):
 status='Resolved' if r['mode']=='Resolved' else 'Scheduled' if r['beg']>ts() else 'Current' if active(r) else 'Window ended'
 return f'<article class="rwentry"><b>{e(r["title"])}</b><div>{e(r["kind"])} · {status} · {e(r["service"])}</div>{when(r["beg"])}'+(' → '+when(r['fin']) if r['fin'] else '')+'<p>'+library.refs(e(r['body'])).replace('\n','<br>')+'</p><small>Updated '+when(r['updated'])+'</small></article>'
def pic(view):
 k={'history':'status','information':'census','firsts':'chronicle','notices':'watch'}.get(view,view)
 return f'<img class="rwimage" width="150" height="150" alt="" src="/realm/art/{k}/">' if (DIR/f'keepers/{k}.webp').exists() else ''
def assets(env,start):
 k=env['PATH_INFO'].split('/')[-2];f=DIR/'realm.css' if k=='style' else DIR/f'keepers/{k}.webp'
 b=f.read_bytes() if f.exists() else b''
 start('200 OK' if b else '404 Not Found',[('Content-Type','text/css' if k=='style' else 'image/webp'),('Content-Length',str(len(b))),('Cache-Control','public,max-age=86400')])
 return [b if env['REQUEST_METHOD']=='GET' else b'']
def link(k,label=None):return f'<a href="{BASE}{k}/">{e(label or NAV[k])}</a>'
def stat(label,value):return '<div><small>'+e(label)+'</small><strong>'+value+'</strong></div>'
def table(head,rows):
 return '<div class="rwscroll"><table><thead><tr>'+''.join('<th scope="col">'+e(i)+'</th>' for i in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(v)+'</td>' for v in r)+'</tr>' for r in rows)+'</tbody></table></div>'
def identity():
 m=meta();kind={0:'Normal',1:'PvP',6:'Roleplay',8:'Roleplay PvP'}.get(m.get('rates',{}).get('GameType'),'')
 if config.get('type')!='Observed':kind=config.get('type')
 return ' · '.join(e(v) for v in [config.get('realm'),kind,m.get('expansion') or 'The Burning Crusade',m.get('client') or '2.4.3 · 8606','Level cap '+str(config.get('cap') or m.get('cap','—'))] if v)
def observed():
 if not FILE.exists():return None
 with closing(obs()) as db:return db.execute('select * from sample where realm=? and others is not null order by stamp desc limit 1',(RID,)).fetchone()
def overview(info,clock):
 state,count,checked,auth,world,bots,age=info
 h='<p>'+identity()+'</p><div class="rwgrid">'
 for label,key,v in [('Realm Status','state',state),('Total Online','total',combined(info)),('Players','count',count),('AI Citizens','bots',bots)]:
  if key in ('bots','count') and not on('PlayerBots'):continue
  if key!='state' and not on('Population'):continue
  h+=stat(label,f'<span data-realm="{key}">{e(config.number(v))}</span>')
 h+='</div><dl class="stats"><dt>World uptime</dt>'+clock(age)+f'<dt>Last check</dt><dd data-realm="checked">{checked}</dd></dl><p>Login service · {auth} &nbsp; World service · {world} · {link("status","Refresh")}</p>'
 if maintenance():h+='<p><b>Maintenance notice in effect</b> · '+link('notices')+'</p>'
 if state=='Unavailable':h+='<p>Current service check unavailable. Last observed state · '+e(part('heartbeat').get('state','Unknown'))+' '+when(stamp('heartbeat'))+'</p>'
 if on('Population'):
  if on('PlayerBots'):
   h+=('<p>Total Online includes Players and AI Citizens, including staff characters. '
       'The realm’s PlayerBot system identifies AI Citizens. All other online characters count as Players, '
       'even when human control cannot be verified.</p>')
  else:h+='<p>Total Online counts characters, including staff. One person may control several characters.</p>'
 if on('Population') and (r:=observed()):
  total=r['others']+r['bots']
  warning='Last known population · stale' if ts()-r['stamp']>720 or state!='Online' else 'Latest population sample'
  h+='<h3>'+warning+'</h3>'+when(r['stamp'])+f'<p>Total Online {config.number(total)} · Alliance {config.number(r["alliance"])} · Horde {config.number(r["horde"])}</p>'
  if total:h+=bars({'Alliance':r['alliance'],'Horde':r['horde']},total)
  if on('History'):
   with closing(obs()) as db:
    peaks=db.execute("select max(case when stamp>=? then others+bots end),max(others+bots) from sample where realm=? and stamp>=?",(ts()//86400*86400,RID,cutoff())).fetchone()
   h+='<p>Recorded peaks · today (UTC) '+show(peaks[0])+' · retained history '+show(peaks[1])+'</p>'
 elif on('Population'):h+='<p>No valid population sample yet.</p>'
 h+='<h3>Royal Watch</h3>'+(''.join(note(r) for r in [r for r in notices() if active(r) or r['mode']=='Published' and r['beg']>ts()][:3]) or '<p>No current or scheduled service notices.</p>')+'<a href="/news/">Official news</a> · '+link('calendar')
 if not modules.enabled("news"):return h
 try:
  import chronicle
  with closing(chronicle.connect()) as db:
   stories=db.execute("select title,slug from stories where "+chronicle.PUBLIC+" and category='announcements' order by day desc limit 3").fetchall()
   if stories:h+='<h3>Official announcements</h3>'+''.join('<p><a href="/news/'+quote(a['slug'])+'/">'+e(a['title'])+'</a></p>' for a in stories)
 except (ImportError,sqlite3.Error):pass
 return h
def show(v):return '—' if v is None else str(v)
def bars(counts,total=0):
 high=total or max(counts.values(),default=1) or 1
 return ''.join(f'<div class="rwbar"><span>{e(k)}</span><progress class="rw{re.sub("[^a-zA-Z]","",str(k))}" aria-label="{e(k)}" max="{high}" value="{v}"></progress><b>{v}'+(f' · {100*v/total:.0f}%' if total else '')+'</b></div>' for k,v in counts.items())
def tabs(key,choices,p):
 return '<div class="rwtabs">'+''.join('<a href="?'+e(urlencode({**p,key:k}))+'">'+e(v)+'</a>' for k,v in choices.items())+'</div>'
def census(p):
 if not on('Census') or not on('Population'):return '<p>Census publication is disabled.</p>'
 cohorts={'Existing':'All eligible','Online':'Online','Active':'Active in 30 days','Maximum':'At level cap'}
 which=p.get('group','Existing')
 if which not in cohorts:which='Existing'
 data=part('census').get(which,{})
 floor=max(1,num(settings()[0].get('minimum','3')))
 h='<p>The census excludes deleted characters, staff and AI Citizens. Active characters are online now or logged out within the last 30 days. A player may have several characters.</p>'+tabs('group',cohorts,p)+'<h3>'+cohorts[which]+'</h3>'+when(stamp('census'))
 if not fresh('census'):h+='<p>Stale or unavailable observation.</p>'
 total=sum(data.get('Faction',{}).values())
 if not stamp('census'):return h
 if which=='Online' and part('heartbeat').get('state')!='Online':return h+'<p>Online population unavailable.</p>'
 h+=f'<p>{total} characters · cells below {floor} are withheld.</p>'
 if which=='Online' and on('PlayerBots') and fresh('heartbeat'):
  b=part('heartbeat').get('counts',[None,None])[1];h+='<p>AI Citizens online (counted separately) · '+show(b)+'</p>'
 groups=['Faction','Race','Class','Range','Level','Guild','Primary','Secondary','Skill 300+','Schools']
 h+=tabs('by',{v:v for v in ['All',*groups]},p)
 for key in groups:
  if p.get('by','All') not in (key,'All'):continue
  values=data.get(key,{})
  if not values:continue
  def label(i):
   if key=='Schools':return part('schools').get(i,'School '+i)
   if key in ('Primary','Secondary','Skill 300+'):return P.get(int(i),(i,))[0]
   return {'Class':portraits.CLASSES,'Race':portraits.RACES}.get(key,{}).get(num(i),i)
  safe={label(k):v for k,v in values.items() if v>=floor}
  if not safe:continue
  h+='<h3>'+key+'</h3>'+bars(safe,total)
  h+='<details><summary>Table</summary>'+table([key,'Characters'],[(e(n),v) for n,v in safe.items()])+'</details>'
 return h+('<p>No breakdown meets the publication threshold.</p>' if total<floor else '')
def cutoff():return ts()-min(int(meta().get('retention',365)),max(1,num(settings()[0].get('days','3650'))))*86400
def history(p):
 if not on('History') or not on('Population'):return 'History is hidden.'
 if not FILE.exists():return 'Waiting for the first sample.'
 days=num(p.get('days',1));days=days if days in (1,7,30,0) else 1
 start=max(cutoff(),ts()-days*86400) if days else cutoff()
 unit={1:1800,7:10800,30:43200,0:86400}[days]
 series={'total':'Total Online'}
 if on('PlayerBots'):series.update(others='Players',bots='AI Citizens')
 key=p.get('series','total');key=key if key in series else 'total'
 field={'total':'others+bots','others':'others','bots':'bots'}[key]
 with closing(obs()) as db:
  n,valid,peak,avg,bal,up,measured=db.execute(f"""select count(*),count(others),max({field}),avg({field}),avg(alliance*100.0/nullif(aff,0)),sum(state='Online'),sum(state in ('Online','Offline')) from (select *,alliance+horde aff from sample where realm=? and stamp>=?)""",(RID,start)).fetchone()
  points=list(db.execute(f'select stamp/? bucket,min(stamp),avg({field}),max({field}),count(others),avg(alliance),avg(horde) from sample where realm=? and stamp>=? group by bucket order by bucket desc limit 370',(unit,RID,start)))
  peaks=list(db.execute(f"select strftime(?,stamp,'unixepoch') bucket,max({field}) from sample where realm=? and stamp>=? group by bucket order by bucket desc limit 60",({'week':'%Y W%W','month':'%Y-%m'}.get(p.get('period'),'%Y-%m-%d'),RID,cutoff())))
 def fmt(v):return '—' if v is None else f'{v:.1f}'
 h='<p>Tracking began '+when(stamp('start'))+'. Gaps are unobserved. Availability is the fraction of conclusive service checks online, independent of world process uptime.</p>'+tabs('days',{1:'24 hours',7:'7 days',30:'30 days',0:'Retained history'},p)+tabs('series',series,p)
 h+='<h3>'+series[key]+'</h3><div class="rwgrid">'+stat('Peak',show(peak))+stat('Mean',fmt(avg))+stat('Mean Alliance share',fmt(bal)+'%')+stat('Observed availability',fmt(up*100/measured if measured else None)+'%')+'</div>'
 h+=f'<p>{valid} population observations · {n} service checks · chart intervals in UTC. Chart bars show interval means.</p>'
 if points:
  width=min(370,points[0][0]-points[-1][0]+1)
  h+=f'<svg class="rwchart" viewBox="0 0 {width*10} 104" preserveAspectRatio="none" role="img" aria-label="Population by observation interval">'
  for b,t,v,m,c,a,horde in points:
   if v is None or points[0][0]-b>=width:continue
   height=1+v*99/(peak or 1)
   h+=f'<rect x="{(width-1-points[0][0]+b)*10}" y="{102-height}" width="8" height="{height}"><title>{utc(t):%d %b %H:%M UTC} · {fmt(v)} mean · {m} peak</title></rect>'
  h+='</svg><small>'+when(points[-1][1])+' → '+when(points[0][1])+'</small><details><summary>Observation table · newest first</summary>'+table(['First sample','Mean','Peak','Alliance μ','Horde μ','Valid'],[(when(t),fmt(v),show(m),fmt(a),fmt(horde),c) for b,t,v,m,c,a,horde in points])+'</details>'
 return h+'<h3>Recorded peaks</h3>'+tabs('period',{'day':'Daily','week':'Weekly','month':'Monthly'},p)+table(['UTC period','Peak'],[(a,show(b)) for a,b in peaks])
def guide():
 m=meta();manual={k[5:]:v for k,v in config.current().values.items() if k.startswith('rate.') and v!=''}
 r=m.get('rates',{})|manual
 h='<p>'+identity()+'</p><p>'+e(config.get('description') or m.get('description',''))+'</p>'
 h+='<p>Realm export · '+when(stamp('meta'))+('. Values marked † are published by the operator.' if manual else '.')+'</p>'
 for a in settings()[1]:
  if a['kind'] in KINDS[10:] and active(a):h+=note(a)
 h+='<h3>Experience by map</h3><p>The map’s expansion selects the multiplier. Traveling between maps can change your rate at the same character level. A multiplier of 1× leaves the base award unchanged.</p>'
 def mult(k,s):
  if k+s in manual:return f'{manual[k+s]:g}× †'
  if k not in r:return '—'
  return f'{r[k]*r.get(k+s,1):g}×'
 h+=table(['Award','Original maps','BC maps'],[(v,mult(k,'.Vanilla'),mult(k,'.BC')) for k,v in [('Rate.XP.Kill','Creature kill'),('Rate.XP.Quest','Quest'),('Rate.XP.Explore','Exploration'),('Rate.Pet.XP.Kill','Hunter pet kill')]])
 for title,fields,note_ in [
 ('Starting out',{'StartPlayerLevel':'Starting level','StartPlayerMoney':'Starting funds','CharactersPerRealm':'Character slots','AllowTwoSide.Accounts':'Cross-faction accounts','MailDeliveryDelay':'Mail delay in seconds','MinPetitionSigns':'Guild charter signatures'},'See the <a href="/start/">new player guide</a> and <a href="/client/">client instructions</a>.'),
 ('Learning a trade',{'MaxPrimaryTradeSkill':'Primary professions','SkillGain.Crafting':'Crafting','SkillGain.Gathering':'Gathering','SkillGain.Weapon':'Weapon','SkillGain.Defense':'Defense'},'Skill gains are points per successful increase. They do not multiply output. Fishing follows a separate counter. <a href="/guide/professions/ledger/">Plan a trade</a>.'),
 ('Rest and reputation',{'Rate.Rest.InGame':'Rest while playing','Rate.Rest.Offline.InTavernOrCity':'Offline in town or inn','Rate.Rest.Offline.InWilderness':'Offline in wilderness','Rate.Reputation.Gain':'Reputation gain','Rate.Reputation.LowLevel.Kill':'Low-level kill factor','Rate.Reputation.LowLevel.Quest':'Low-level quest factor'},'Rest rates affect accumulation. Low-level factors can reduce the base reputation award.'),
 ('Treasures',{'Rate.Drop.Money':'Money drops',**{'Rate.Drop.Item.'+s:s for s in 'Poor Normal Uncommon Rare Epic Legendary Artifact Referenced Quest'.split()}},'These are configured factors. Loot groups, conditions and shared tables affect actual chances. <a href="/database/loot/">Browse sources</a>.')]:
  lines=[]
  for key,label in fields.items():
   if key not in r:continue
   v=r[key]
   shown=library.money(int(v)) or '0c' if key=='StartPlayerMoney' else ('Yes' if v else 'No') if key=='AllowTwoSide.Accounts' else f'{v:g}'+('×' if key.startswith('Rate.') else '')
   lines.append((label,shown+(' †' if key in manual else '')))
  if lines:h+=f'<h3>{title}</h3>'+table(['Setting','Realm'],lines)+'<p>'+note_+'</p>'
 return h+'<h3>Configured extensions</h3><p>'+(' · '.join(map(e,m.get('extensions',[]))) or 'No published module list.')+'</p><p>Enabled modules may have additional conditions. Auction listings do not establish demand. <a href="/extensions/">Extension guides</a></p>'
def events():
 if not modules.enabled('calendar'):return []
 result=[]
 if on('Calendar'):
  for row in part('events',[]):
   for a,b in row['times']:result.append((a,b,row['title'],row))
 for r in settings()[1]:
  if r['kind'] in KINDS[:9] and r['mode']=='Published' and r['fin']:result.append((r['beg'],r['fin'],r['title'],None))
 return sorted(result,key=lambda a:a[0])
def event_card(ev):
 a,b,title,r=ev
 live=r and fresh('events') and r['active'] and a<=ts()<b
 label='Reported active' if live else 'Scheduled' if r else 'Official calendar'
 h=f'<article class="rwentry"><b>{e(title)}</b><br>{label} · {when(a)} → {when(b)} · {(b-a)/3600:g} hours'
 if r:
  i=r['id']
  hint={4:'Cast along the Stranglethorn coast and check the turn-in window in Booty Bay.',2:'Look for seasonal visitors and festive errands in the capitals.',1:'Look for holiday fires and seasonal quests.',26:'Visit the festival grounds outside the capitals.',12:'Seek out inns and seasonal visitors during the festivities.'}.get(i,'')
  if i in (78,81,84):hint='The travelling fair rotates between three grounds. Check the location before traveling.'
  if i in (18,19,20,21):hint='Visit a battlemaster to queue for the featured battleground.'
  if hint:h+='<p>'+hint+'</p>'
  if modules.enabled('library') and r['links'] and library.INDEX.exists():
   with closing(library.connect()) as c:
    h+='<p>'+' · '.join(library.link(q) for n in r['links'] if (q:=library.get(c,'quest'+str(n))))+'</p>'
  h+=' <a href="/database/?q='+quote(title.split(' - ')[0])+'">Related entries</a>'
 else:h+=' '+link('notices','Details')
 return h+'</article>'
def calendar_page(p):
 now=utc(ts());y,m=now.year,now.month
 if re.fullmatch(r'20\d\d-(0[1-9]|1[012])',p.get('month','')):y,m=map(int,p['month'].split('-'))
 start=datetime(y,m,1,tzinfo=timezone.utc);end=(start+timedelta(days=32)).replace(day=1)
 h='<p><a href="/realm/calendar/export/">Download upcoming calendar (.ics)</a></p><p>Game schedules use '+e(meta().get('zone','UTC'))+'. Calendar days are grouped by UTC. Only a recent game event status record confirms activity. Last sync '+when(stamp('events'))+'.</p>'
 if not fresh('events'):h+='<p>Event observations are stale or unavailable.</p>'
 if on('Calendar'):
  active_names=[e(r['title']) for r in part('events',[]) if r['active'] and fresh('events')]
  h+='<h3>Reported active</h3>'+(' · '.join(active_names) or 'No current confirmation.')
 h+='<div class="rwtabs"><a href="?month='+(start-timedelta(days=1)).strftime('%Y-%m')+'">‹ Previous</a><a href="?month='+start.strftime('%Y-%m')+'">'+start.strftime('%B %Y')+'</a><a href="?month='+end.strftime('%Y-%m')+'">Next ›</a><a href="?list=1">Upcoming list</a></div>'
 all_=events()
 if p.get('list')=='1':items=[v for v in all_ if v[1]>ts()][:40]
 else:
  items=[v for v in all_ if v[0]<end.timestamp() and v[1]>start.timestamp()]
  h+='<div class="rwmonth">'+''.join('<b>'+day+'</b>' for day in 'Mo Tu We Th Fr Sa Su'.split())
  for week in calendar.monthcalendar(y,m):
   for d in week:
    if not d:h+='<span></span>';continue
    day=int(start.replace(day=d).timestamp());matches=[(j,v[2]) for j,v in enumerate(items) if v[0]<day+86400 and v[1]>day]
    h+=f'<div>{d}'+''.join(f'<a href="#evt{j}" title="{e(t)}" aria-label="{e(t)}">◆</a>' for j,t in matches)+'</div>'
  h+='</div>'
 return h+(''.join(f'<div id="evt{j}">'+event_card(v)+'</div>' for j,v in enumerate(items)) or '<p>No supported dates for this window.</p>')+'<p>Forecasts cover approximately one year ahead. Lunar Festival dates are withheld until confirmed by the realm.</p>'
def activity(query,first=False,short=False,category=''):
 h=''
 if not FILE.exists() or not config.current().deps.get('milestones'):return h
 with closing(obs()) as c:
  if not c.execute("select 1 from sqlite_master where name='progress'").fetchone():return h
  rows=list(c.execute('select * from progress where realm=? and stamp>=? '+('and kind=? ' if category else '')+'order by stamp '+('asc' if first else 'desc')+' limit 120',(RID,cutoff(),category) if category else (RID,cutoff())))
 rows=[r for r in rows if on(r['kind'])]
 if not rows:return h
 with closing(site()) as db:quiet={r[0] for r in db.execute('select guid from quiet')}
 ids=tuple({r['who'] for r in rows if r['kind']!='Guild' and r['who'] not in quiet})
 chars={};titles={}
 if ids:
  chars={v['guid']:v for v in query("SELECT f.guid,f.name,f.race,f.class,f.gender,f.level FROM forum_roster f JOIN asc_identity i ON i.guid=f.guid WHERE i.eligible=1 AND i.registered_bot=0 AND f.guid IN %s LIMIT 120",(ids,))}
  awards=tuple({r['value'] for r in rows if r['kind']=='Achievement'})
  if awards:
   try:titles={(v['guid'],v['ID']):v['title'] for v in query('SELECT guid,ID,title FROM asc_awards WHERE guid IN %s AND ID IN %s LIMIT 500',(ids,awards))}
   except Exception:pass
 seen=set();count=0
 for r in rows:
  k,g,v=r['kind'],r['who'],r['value'];label='First observed'
  if first and (k,v) in seen:continue
  if first and k=='Level' and v!=meta().get('cap'):continue
  if k=='Guild':
   guild=part('guilds').get(str(g))
   if not guild:continue
   text=f'<a href="/armory/guild/{g}/">{e(guild[0])}</a> joined the public guild rolls.'
  else:
   a=chars.get(g)
   if not a:continue
   url='/armory/'+quote(a['name'])+'/'
   text=portraits.face(a,'list')+f' <a class="rwc{a["class"]}" href="{url}">{e(a["name"])}</a> '
   if k=='Level':text+=f'was recorded at level {v}.'
   elif k=='Profession' and v in P:text+=f'was recorded at 375 in <a href="/guide/professions/{slug(v)}/">{P[v][0]}</a>.'
   elif k=='Achievement' and (g,v) in titles:
    label='Recorded completion';text+=f'earned <a href="{url}?section=achievements">{e(titles[g,v])}</a>.'
   else:continue
  seen.add((k,v));count+=1
  h+='<article class="rwentry">'+text+'<br><small>'+label+' · '+when(r['stamp'])+'</small></article>'
  if count>=(2 if short else 30):break
 return h
def form(env,action,fields):
 import gate
 token=gate.csrf(gate.cookie(env,gate.COOKIE),'observatory')
 return '<form class="rwform" method="post"><input type="hidden" name="csrf" value="'+token+'"><input type="hidden" name="action" value="'+action+'">'+fields+'</form>'
def field(key,label,value='',n=64,typ='text'):
 return f'<label>{e(label)}<input type="{typ}" name="{key}" maxlength="{n}" value="{e(value)}"></label>'
def select(key,label,items,value):
 return f'<label>{e(label)}<select name="{key}">'+''.join(f'<option {"selected" if v==value else ""}>{e(v)}</option>' for v in items)+'</select></label>'
def leaders(query,user):
 if not user:return {}
 return {v['guildid']:v for v in query('SELECT d.guildid,d.guild,d.guid FROM sheet_directory d JOIN forum_roster f ON d.guid=f.guid JOIN asc_identity i ON i.guid=f.guid WHERE f.owner_id=%s AND d.master=1 AND i.eligible=1 AND i.registered_bot=0 LIMIT 50',(user['id'],))}
RECRUIT={'status':'Recruitment','activities':'Interests, roles and classes','language':'Language','schedule':'Schedule and time zone','intro':'Introduction and how to apply'}
def guilds(env,user,query,p):
 h='<p>Public eligible members only. Guild masters can sign in to publish a listing. Use <a href="/forums/">Community Forums</a> · <a href="/forums/courier/">Royal Courier</a> · <a href="/guide/professions/directory/">Find artisans</a> for introductions.</p>'
 listings={};masters=leaders(query,user)
 with closing(site()) as db:
  muted={v[0] for v in db.execute('select gid from muted')}
  ads=list(db.execute('select * from boards limit 1000'))
 if ads and on('Recruitment'):
  valid={(r['guildid'],r['guid'],r['owner_id']) for r in query("select d.guildid,d.guid,f.owner_id from sheet_directory d join forum_roster f on f.guid=d.guid where d.master=1 and d.guildid in %s",(tuple(a['gid'] for a in ads),))}
  listings={a['gid']:json.loads(a['body']) for a in ads if a['gid'] not in muted and (a['gid'],a['master'],a['owner']) in valid}
 for gid,m in masters.items():
  if not on('Recruitment') or gid in muted:continue
  a=listings.get(gid,{})
  inputs=f'<input type="hidden" name="gid" value="{gid}">'+select('status','Recruitment',['Open','Selective','Closed','Withdraw'],a.get('status'))
  inputs+=''.join(field(k,n,a.get(k,''),220 if k=='intro' else 64) for k,n in RECRUIT.items() if k!='status')
  h+='<details><summary>Manage '+e(m['guild'])+'</summary>'+form(env,'board',inputs+'<button>Publish changes</button>')+'</details>'
 h+='<form class="rwform">'+field('q','Name, interest, language or schedule',p.get('q',''))+select('side','Faction',['Both','Alliance','Horde'],p.get('side'))+select('status','Recruitment',['Any','Open','Selective','Closed'],p.get('status'))+select('order','Sort',['Name','Members','At cap'],p.get('order'))+'<button>Browse</button></form>'
 found=[]
 for key,(name,n,cap,side,leader) in part('guilds').items():
  a=listings.get(int(key),{})
  if p.get('side','Both') not in ('Both',side) or p.get('status','Any') not in ('Any',a.get('status')) or p.get('q','').casefold() not in ' '.join([name,*a.values()]).casefold():continue
  card=f'<h3><a href="/armory/guild/{key}/">{e(name)}</a></h3>{side} · {n} members · {cap} at cap'
  if a:card+=''.join('<p><b>'+label+'</b> · '+e(a[k])+'</p>' for k,label in RECRUIT.items() if a.get(k))
  found.append(({'Members':-n,'At cap':-cap}.get(p.get('order'),0),name,card))
 off=min(20000,num(p.get('offset')))
 return h+(''.join(v for _,_,v in sorted(found)[off:off+30]) or '<p>No matching public guilds.</p>')+tabs('offset',{i:n for i,n in [(off-30,'Previous'),(off+30,'Next')] if 0<=i<len(found)},p)
def controls(env,user,query):
 if not config.current().deps.get('roster'):return ''
 if not user:return '<p><a href="/login/">Sign in</a> to manage character visibility.</p>'
 with closing(site()) as db:hidden={i[0] for i in db.execute('select guid from quiet')}
 chars=query('select guid,name from forum_roster where owner_id=%s limit 50',(user['id'],))
 return '<details><summary>My public milestones</summary>'+''.join(form(env,'quiet',f'<input type="hidden" name="guid" value="{c["guid"]}"><button>'+('Show' if c['guid'] in hidden else 'Hide')+' '+e(c['name'])+'</button>') for c in chars)+'</details>'
def postform(env,r):
 def timevalue(t):return utc(t).strftime('%Y-%m-%dT%H:%M') if t else ''
 inputs=f'<input type="hidden" name="id" value="{r.get("id",0)}">'
 inputs+=select('kind','Type',KINDS,r.get('kind'))+select('mode','Publication',MODES,r.get('mode'))
 inputs+=field('title','Headline',r.get('title',''),80)+field('service','Service or location',r.get('service',''),52)
 inputs+=field('beg','Start or historical date UTC',timevalue(r.get('beg',ts())),16,'datetime-local')+field('fin','End UTC',timevalue(r.get('fin')),16,'datetime-local')
 inputs+='<label>Public description, updates and resolution<textarea maxlength="320" rows="5" name="body">'+e(r.get('body',''))+'</textarea></label><button>Save entry</button>'
 return form(env,'entry',inputs)
def admin(env,p):
 with closing(site()) as db:
  r=db.execute('select * from posts where id=?',(num(p.get('edit')),)).fetchone()
  entries=list(db.execute('select id,title,mode from posts order by updated desc limit 60'))
  boards=list(db.execute('select gid,body from boards limit 100'))
  muted={v[0] for v in db.execute('select gid from muted')}
 h='<p>Communication only. No game controls. Server and calendar times use UTC.</p>'
 if FILE.exists():
  with closing(obs()) as db:n=db.execute('select count(*) from sample where realm=?',(RID,)).fetchone()[0]
  h+=f'<p>{n} observations · operator retention {meta().get("retention","—")} days</p>'
 h+=table(['Provider','Last sync'],[(n,when(stamp(k))) for k,n in [('heartbeat','Services'),('census','Census'),('events','Game calendar'),('baseline','Chronicle'),('awards','Achievements'),('guilds','Guild rolls'),('meta','Published rates')]])
 h+='<p>Unavailable providers include historical encounter order, loot acquisition and verified human control.</p><h3>Publication</h3>'
 inputs=''.join(select(k,k,['Visible','Hidden'],'Visible' if on(k) else 'Hidden') for k in FLAGS)
 cfg=settings()[0]
 inputs+=field('minimum','Minimum census cell',cfg.get('minimum',3),3,'number')+field('days','Public history window in days',cfg.get('days',meta().get('retention',365)),4,'number')
 h+=form(env,'settings',inputs+'<button>Apply visibility</button>')
 h+='<h3>Royal Watch &amp; calendar</h3><p>Publishing makes scheduled entries visible immediately. Include an end for calendar placement. Keep operational details private. Historical records are marked editorial.</p>'+postform(env,dict(r) if r else {})
 h+='<a href="/account/realm/">New entry</a>'+''.join(f'<p>{e(mode)} · <a href="?edit={i}">{e(title)}</a></p>' for i,title,mode in entries)
 h+='<h3>Recruitment moderation</h3>'
 return h+(''.join(form(env,'mute',f'<input type="hidden" name="gid" value="{gid}">Guild #{gid} · '+e(json.loads(body)['intro'])+'<button>'+('Restore' if gid in muted else 'Hide')+'</button>') for gid,body in boards) or 'No listings.')
def update(view,env,user,query):
 import gate,post
 if not user:return 403,'Sign in required.'
 base={'csrf','action'}
 forms={'admin':[base|set(FLAGS)|{'days','minimum'},base|set('id kind mode title service beg fin body'.split()),base|{'gid'}],'guilds':[base|{'gid'}|set(RECRUIT)],'chronicle':[base|{'guid'}]}
 if view not in forms or (view=='admin' and not post.owner(user)):return 403,'Unavailable.'
 choices=forms[view];a=gate.posted(env,max(choices,key=len),tuple(choices))
 if not gate.valid(a.get('csrf',''),gate.cookie(env,gate.COOKIE),'observatory'):return 403,'Request expired or too long. Reload and try again.'
 action=a['action']
 with closing(site()) as db,db:
  if view=='admin':
   if action=='settings' and set(FLAGS)<=a.keys():
    values={k:int(a[k]=='Visible') for k in FLAGS}
    values.update(minimum=max(1,min(999,num(a['minimum']))),days=max(1,min(3650,num(a['days']))))
    db.executemany('replace into settings values(?,?)',values.items())
   elif action=='entry' and a.get('kind') in KINDS and a.get('mode') in MODES:
    def read(v):return int(datetime.strptime(v,'%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc).timestamp()) if v else 0
    start,end=read(a['beg']),read(a['fin'])
    if not a['title'].strip() or not start or (end and end<=start) or (a['kind'] in KINDS[7:9] and not end):return 400,'Check title and UTC dates.'
    vals=(a['kind'],a['title'][:80],a['body'][:320],a['service'][:52],start,end,a['mode'],ts())
    if num(a['id']):db.execute('update posts set kind=?,title=?,body=?,service=?,beg=?,fin=?,mode=?,updated=? where id=?',(*vals,num(a['id'])))
    else:db.execute('insert into posts values(null,?,?,?,?,?,?,?,?)',vals)
   elif action=='mute' and 'gid' in a:
    gid=num(a['gid'])
    if not db.execute('delete from muted where gid=?',(gid,)).rowcount:db.execute('insert into muted values(?)',(gid,))
   else:return 400,'Invalid entry.'
  elif view=='guilds' and action=='board':
   gid=num(a['gid']);m=leaders(query,user).get(gid)
   if not m or not on('Recruitment') or db.execute('select 1 from muted where gid=?',(gid,)).fetchone():return 403,'Guild authority required.'
   if a['status']=='Withdraw':db.execute('delete from boards where gid=?',(gid,))
   elif a['status'] in ('Open','Selective','Closed'):db.execute('replace into boards values(?,?,?,?,?)',(gid,m['guid'],user['id'],json.dumps({k:a[k][:220] for k in RECRUIT}),ts()))
   else:return 400,'Unknown listing state.'
  elif view=='chronicle' and action=='quiet':
   g=num(a['guid'])
   if not query('select guid from forum_roster where owner_id=%s and guid=%s',(user['id'],g)):return 403,'Character unavailable.'
   if not db.execute('delete from quiet where guid=?',(g,)).rowcount:db.execute('insert into quiet values(?)',(g,))
  else:return 400,'Invalid action.'
 public.cache_clear()
 return 303,''
def route(path,env,user,render,query,info,clock,headers):
 import post
 p=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=12))
 v=path[len(BASE):].strip('/')
 if path==ADMIN:
  if not user or not post.owner(user):return 404,render(ADMIN,'Page unavailable','')
  v='admin'
 elif v=='admin':return 404,render(BASE,'Page unavailable','')
 else:v=ALIASES.get(v,v)
 if v in NAV and not modules.allowed(BASE+v+'/'):return 404,render(BASE,'Page unavailable','')
 if v not in NAV and v!='admin':return 404,render(BASE,'Page unavailable','')
 if env['REQUEST_METHOD']=='POST':
  code,text=update(v,env,user,query)
  if code==303:headers.append(('Location',ADMIN if v=='admin' else BASE+v+'/'))
  return code,render(BASE,'Observatory',e(text))
 if env['REQUEST_METHOD'] not in ('GET','HEAD'):return 405,''
 title={'status':'Royal Realm Observatory','chronicle':'Living Realm Chronicle','history':'The River of Time','census':'The Great Census','guilds':'Hall of Guilds','information':'Laws of the Realm','firsts':'Hall of Firsts','calendar':'Royal Calendar','notices':'Royal Watch','admin':'Observatory Administration'}[v]
 h='<section class="lib rw"><nav class="rwtabs">'+''.join(link(k) for k in NAV if modules.allowed(BASE+k+'/'))+'</nav>'+pic(v)
 if v=='status':h+=overview(info,clock)
 elif v=='information':h+=guide()
 elif v=='history':h+=history(p)
 elif v=='census':h+=census(p)
 elif v=='calendar':h+=calendar_page(p)
 elif v=='guilds':h+=guilds(env,user,query,p)
 elif v=='admin':h+=admin(env,p)
 elif v=='notices':h+='<p><a href="/news/topics/maintenance/">Editorial maintenance archive</a></p>'+(''.join(note(r) for r in settings()[1] if r['kind'] in KINDS[:9]) or 'No published service notices or events.')
 else:
  first=v=='firsts'
  if first:
   h+='<p>These are the earliest visible records retained since tracking began. They cannot establish an all-time realm first. Records in the same sample have no known order.</p><h3>Official recognition · editorial</h3>'+(''.join(note(r) for r in settings()[1] if r['kind']=='Historical record') or 'No historical award has been published.')+'<h3>Earliest observations</h3>'
  else:h+='<p>Automatic records · '+link('firsts')+' · <a href="/news/">Official articles</a></p>'+controls(env,user,query)
  h+='<p>New milestones are compared with a quiet baseline. Observation time may follow the accomplishment. Guild entries record first visibility. AI Citizens and staff are excluded.</p>'+tabs('kind',{k:k or 'All' for k in ('','Level','Achievement','Guild','Profession') if not k or on(k)},p)
  h+=activity(query,first,category=p.get('kind','')) or '<p>No qualifying records yet.</p>'
 return 200,render(path,title,h+'</section>')
def chrome(page,path,user,info,raw_status):
 import post
 nav='<details class="navbox"><summary><svg class="icon" aria-hidden="true"><use href="/icons.svg#globe"/></svg>Living Realm</summary><ul>'+''.join('<li>'+link(k)+'</li>' for k in NAV if modules.allowed(BASE+k+'/'))+'</ul></details>'
 if modules.enabled('observatory'):page=page.replace('<nav aria-label="Portal">','<nav aria-label="Portal">'+nav)
 scheduled=next((r for r in reversed(notices()) if r['kind'] in KINDS[:3] and r['beg']>ts() and r['mode']=='Published'),None)
 watch=maintenance() or scheduled
 page=page.replace('<p>No verified schedule.</p>',('<p>'+e(watch['title'])+' · '+when(watch['beg'])+'</p>') if watch else '<p>No scheduled maintenance.</p>').replace('class="notice" href="/news/topics/maintenance/"','class="notice" href="/realm/notices/"')
 page=page.replace('href="/realmstatus/"','href="/realm/"')
 if user and post.owner(user):page=page.replace('<a href="/account/professions/">','<a href="/account/realm/">Observatory</a><a href="/account/professions/">',1)
 if path.startswith(BASE) or path in (ADMIN,'/realmstatus/','/realm'):
  page=page.replace('</head>','<link rel="stylesheet" href="/realm/style/?v=7d"></head>',1)
 if modules.enabled('observatory') and path in ('/news/','/forums/','/armory/','/account/dashboard/','/guide/','/database/','/guide/professions/','/extensions/'):
  page=page.replace('</main>','<p class="lib">'+link('status','Living Realm')+' · '+link('information','Rates and rules')+' · '+link('guilds','Find a guild')+'</p></main>',1)
 if path=='/armory/champions/':page=page.replace('Registered random bots are excluded.','The configured bot pool and registered random bots are excluded.')
 page=page.replace('<dt>Client</dt><dd>2.4.3 · 8606</dd>','<dt>Client</dt><dd>'+e(meta().get('client','2.4.3 · 8606'))+'</dd>')
 if '<dt>Online</dt><dd data-realm="count">' in page:
  sides=factions(raw_status,info)
  widget=(f'<dt class="realm-horde">Horde</dt><dd class="realm-horde" data-realm="horde">{config.number(sides["horde"])}</dd>'
          f'<dt class="realm-alliance">Alliance</dt><dd class="realm-alliance" data-realm="alliance">{config.number(sides["alliance"])}</dd>'
          '<dt><details class="realm-total"><summary>Total online</summary>'
          '<span>Total online includes both player-controlled characters and AI-controlled citizens. '
          'Faction counts are sampled every five minutes.</span></details></dt>'
          f'<dd data-realm="total">{config.number(combined(info))}</dd>')
  page=re.sub(r'<dt>Online</dt><dd data-realm="count">[^<]*</dd>\s*<dt>PlayerBots</dt><dd data-realm="bots">[^<]*</dd>',widget,page)
 page=page.replace('<dt>Maintenance</dt><dd>Unknown</dd>','<dt>Maintenance</dt><dd>'+link('notices','Notice active' if maintenance() else 'Notices')+'</dd>')
 if not modules.enabled('observatory'):return page
 if path=='/' or path.startswith(('/support/','/start/','/client/')):
  brief=next((r for r in notices() if active(r) or r['mode']=='Published' and r['beg']>ts()),None)
  h='<section class="box quick"><h2>Living Realm</h2><ul>'
  if brief:h+='<li>'+link('notices',brief['title'])+'</li>'
  if path=='/':
   h=h.replace('class="box quick"','class="box quick realm-gateway"',1)
   feature=next((r for r in settings()[1] if r['kind']=='Featured information' and active(r)),None)
   if feature:h+='<li>'+link('information',feature['title'])+'</li>'
   ev=next((v for v in events() if v[1]>ts()),None)
   if ev:h+='<li>'+link('calendar',ev[2])+'</li>'
   if on('Population') and fresh('heartbeat') and part('heartbeat').get('counts',[None])[0]!=None:
    _,_,a,b=part('heartbeat')['counts']
    sides=' · '.join(f'{label} {value}' for label,value in [('Alliance',a),('Horde',b)] if value is not None)
    if sides:h+=f'<li class="realm-sample">{sides}<small>{when(stamp("heartbeat"))}</small></li>'
  separator='</li><li>' if path=='/' else ' · '
  h+='<li>'+link('chronicle','Milestones')+separator+link('history')+'</li><li>'+link('guilds','Guild recruitment')+separator+link('status')+'</li></ul></section>'
  page=page.replace('</aside>',h+'</aside>',1)
 return page

def ical(env,start):
 import hashlib
 def date(v):return utc(v).strftime('%Y%m%dT%H%M%SZ')
 def fold(line):
  chunks=['']
  for c in line:
   if len((chunks[-1]+c).encode())>74:chunks.append(' ')
   chunks[-1]+=c
  return '\r\n'.join(chunks)
 lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Living Realm//Public calendar//EN','CALSCALE:GREGORIAN']
 for a,b,title,r in events():
  if b<=ts():continue
  token=hashlib.sha256(f'{RID}:{a}:{title}'.encode()).hexdigest()[:28]
  safe=title.replace('\\','\\\\').replace(';','\\;').replace(',','\\,').replace('\n',' ').replace('\r',' ')
  lines+=['BEGIN:VEVENT','UID:'+token+'@realm-calendar','DTSTAMP:'+date(ts()),'DTSTART:'+date(a),'DTEND:'+date(b),'SUMMARY:'+safe,'END:VEVENT']
 lines.append('END:VCALENDAR')
 body=('\r\n'.join(map(fold,lines))+'\r\n').encode()
 start('200 OK',[('Content-Type','text/calendar; charset=utf-8'),('Content-Disposition','attachment; filename="realm-calendar.ics"'),('Content-Length',str(len(body))),('Cache-Control','no-store')])
 return [body if env['REQUEST_METHOD']=='GET' else b'']
