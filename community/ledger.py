"""The Artisan's Ledger. No character data in public assets."""
import json,re,sqlite3,os,secrets,hashlib,base64
from contextlib import closing
from pathlib import Path
from urllib.parse import parse_qsl,quote
from html import escape
from functools import lru_cache
import library as lib,portraits
from trades_text import P,FIELD,SCHOOLS,RANKS,slug
BASE='/guide/professions/'
ADMIN='/account/professions/'
HOME=Path(__file__).parent
PACK=lib.INDEX.with_name('ledger.json')
TOOLS={'ledger':"The Artisan’s Ledger",'shopping-list':'Master Shopping List','calculator':'Crafting Calculator','pairings':'Profession Pairings','journal':'Artisan’s Journal','directory':'Royal Guild of Artisans'}
e=lib.e
@lru_cache(maxsize=1)
def load(version):return json.loads(PACK.read_bytes())
def data():return load(PACK.stat().st_mtime_ns) if PACK.exists() else {}
def hidden():
 f=lib.state()/'ledger.hidden'
 return f.read_text().split() if f.exists() else []
def image(i,size=96):
 return f'<img alt="" width="{size}" height="{size}" src="{BASE}art/{i}-{size}/">' if (HOME/f'artisans/{i}-{size}.webp').exists() else ''
def asset(env,start):
 m=re.fullmatch(BASE+r'art/(\d{3}|journal|merchant|guild)-(96|300)/',env['PATH_INFO'])
 if m:f=HOME/f'artisans/{m[1]}-{m[2]}.webp';mime='image/webp'
 else:
  f,mime={'script':(HOME/'ledger.js','application/javascript'),'style':(HOME/'ledger.css','text/css'),'data':(PACK,'application/json')}[env['PATH_INFO'].split('/')[-2]]
 b=f.read_bytes() if f.is_file() else b''
 start('200 OK' if b else '404 Not Found',[('Content-Type',mime),('Cache-Control','public,max-age=300'),('Content-Length',str(len(b))),('X-Content-Type-Options','nosniff')])
 return [b if env['REQUEST_METHOD']=='GET' else b'']
def link(k,n=None):
 m=re.fullmatch(r'([a-z]+)(\d+)',k)
 if not m:return ''
 return f'<a data-key="{k}" href="/database/{m[1]}/{m[2]}/">{e(n or data().get("A",{}).get(k,k))}</a>'
def guide(i):
 n,intro,advice,tools,pair,q,answer=P[i];p=str(i);d=data()
 h=f'<div class="craftIntro">{image(i,300)}<p>{intro}</p><p>{advice}</p></div><p><b>Pack</b> · {tools}</p><p><b>Pair with</b> · {pair}</p><p>'+link('profession'+p,'Browse '+n+' records')+f' · <a href="{BASE}ledger/?p={p}">Plan {n}</a> · <a href="#routes">Leveling guide ↓</a></p><h3>Training the trade</h3><p>Train as soon as you qualify or before reaching your cap. Each trainer shown is one example. Check faction access and alternate teachers on the rank page.</p>'
 for step,title in enumerate(RANKS,1):
  r=d.get('T',{}).get(p,{}).get(str(step),{})
  a=link('spell'+str(r['id']),title) if r else title
  h+=f'<div class="craftLine"><b>{a} · cap {75*step}</b> '
  if r.get('terms'):h+=e(r['terms'])+' · '
  elif r.get('need'):h+=f"Skill {r['need']} · "
  if i in (185,129,356) and step==4:h+='Level 35 · skill 225 · '
  for key in ('trainer','book','quest'):
   if k:=r.get(key):h+=link(k,d['I'][k]['n'] if key=='book' else None)+' '
  if i==129 and step==4:h+=' / '+link('quest6622','Alliance triage')
  h+='</div>'
 if i in SCHOOLS:
  text,quests=SCHOOLS[i];h+='<h3>Specializations</h3><p>'+text+'</p>'+' · '.join(link('spell'+s) for s,j in d.get('S',{}).items() if j==i)+'<p>'+' · '.join(link('quest'+str(j)) for j in quests if 'quest'+str(j) in d.get('A',{}))+'</p>'
 h+='<h3 id="routes">From apprentice to master</h3>'
 if i in FIELD:
  for j,t in enumerate(FIELD[i]):h+=f'<p><b>{j*75+1}–{(j+1)*75}</b> · {t}</p>'
  h+='<p>These are suggested regions. Check each target against your skill. Samples show terrain records, never live spawns.</p>'
 h+=f'<div id="viapp" data-mode="guide" data-p="{i}"></div><h3>{q}</h3><p>{answer}</p>'
 return h
def token(env):
 import gate
 return gate.csrf(gate.cookie(env,gate.COOKIE),'ledger')
def personal(query,user,g):
 import realm_config
 if not realm_config.current().deps.get('artisan_views'):return '<p>Character assistance is unavailable. Guest planning is open.</p>',{}
 if not user:return '<p><a href="/login/">Sign in</a> for character assistance, or plan here as a guest.</p>',{}
 chars=query('SELECT * FROM forum_roster WHERE owner_id=%s LIMIT 50',(user['id'],))
 h='<details '+('open' if g else '')+'><summary>My characters</summary>'
 for c in chars:h+=f'<a class="vihero" href="{BASE}ledger/?hero={c["guid"]}">'+portraits.face(c,'account')+e(c['name'])+'</a> '
 c=next((r for r in chars if r['guid']==g),None)
 if not c:return h+'</details>',{}
 def own(table,fields,cond=''):
  return query(f'SELECT {fields} FROM {table} s JOIN forum_roster f ON f.guid=s.guid WHERE f.owner_id=%s AND s.guid=%s '+cond+' LIMIT 3000',(user['id'],g))
 skills={r['skill']:[r['value'],r['max']] for r in own('sheet_skills','s.skill,s.value,s.max') if r['skill'] in P}
 known=[r['spell'] for r in own('sheet_spell','s.spell','AND s.disabled=0') if str(r['spell']) in data().get('R',{}) or str(r['spell']) in data().get('S',{})]
 race=c['race'];side='Alliance' if race in (1,3,4,7,11) else 'Horde'
 h+=f'<p>{e(c["name"])} · {c["level"]} · {portraits.RACES.get(race,"")} {portraits.CLASSES.get(c["class"],"")} · {side}</p>'
 for p,(v,m) in skills.items():
  h+=f'<div><a href="{BASE}ledger/?hero={g}&amp;p={p}">Continue {P[p][0]} · {v}/{m}</a> · <a href="{BASE}{slug(p)}/">Training &amp; schools</a></div>'
 h+=f'<p>{len(known)} matching recipes and school spells · '+', '.join(e(data()['A'].get('spell'+str(i),'')) for i in known if str(i) in data()['S'])+'</p>'
 rep=[r for r in own('sheet_reputation','s.faction,s.standing') if 'faction'+str(r['faction']) in data().get('A',{})]
 if rep:h+='<details><summary>Reputation changes from starting values</summary>'+''.join('<div>'+link('faction'+str(r['faction']))+' '+str(int(r['standing']))+'</div>' for r in rep)+'</details>'
 return h+'</details>',dict(g=g,skills=skills,known=known,race=race,level=c['level'],side=side)
def store():
 db=sqlite3.connect(lib.state()/'artisans.sqlite',timeout=2)
 db.executescript('create table if not exists plans(id text primary key,owner int,hero int,title text,body text);create table if not exists directory(g int,p int,owner int,primary key(g,p));')
 return db
def change(env,user,query,admin):
 import gate,post
 if not user:return 403,'Sign in required.'
 a=gate.posted(env,{'csrf','action','value'})
 if not gate.valid(a.get('csrf',''),gate.cookie(env,gate.COOKIE),'ledger'):return 403,'Request expired.'
 if admin:
  if not post.owner(user):return 404,'Unavailable'
  if a['action']=='visibility' and lib.num(a['value']) in P:
   (lib.state()/'ledger.hidden').write_text(' '.join(set(hidden())^{a['value']}))
  return 200,'Guide visibility saved.'
 v=json.loads(a['value']);uid=user['id'];g=lib.num(v.get('hero'));p=lib.num(v.get('p'))
 if g and not query('SELECT guid FROM forum_roster WHERE guid=%s AND owner_id=%s',(g,uid)):return 403,'Character unavailable.'
 with closing(store()) as db,db:
  if a['action']=='save':
   if db.execute('select count(*) from plans where owner=?',(uid,)).fetchone()[0]>=50:return 400,'Journal full.'
   db.execute('insert into plans values(?,?,?,?,?)',(secrets.token_hex(10),uid,g,str(v.get('name','Plan'))[:48],json.dumps(v.get('plan',{}))))
  elif a['action']=='delete':db.execute('delete from plans where owner=? and id=?',(uid,str(v.get('id'))))
  elif a['action']=='remove':db.execute('delete from directory where owner=? and g=? and p=?',(uid,g,p))
  elif a['action']=='list' and g and p in P and query('SELECT f.guid FROM forum_roster f JOIN sheet_skills s ON s.guid=f.guid WHERE f.owner_id=%s AND f.guid=%s AND s.skill=%s',(uid,g,p)):
   db.execute('insert or replace into directory values(?,?,?)',(g,p,uid))
  else:return 400,'Choose an eligible trade.'
 return 200,'Saved.'
def directory(user,query,p):
 h='<p>Voluntary listings only. No recipe lists or contact details are published. Choose your character in the Ledger to list a trade.</p><form><select name="p"><option value="">All trades</option>'+''.join(f'<option value="{i}" {"selected" if i==p else ""}>{n[0]}</option>' for i,n in P.items())+'</select><button>Browse</button></form>'
 with closing(store()) as db:
  rows=list(db.execute('select g,p,owner from directory where (?=0 or p=?) limit 200',(p,p)))
 if not rows:return h+'<p>No volunteers listed yet.</p>'
 valid={(r['guid'],r['skill'],r['owner_id']):r for r in query('SELECT f.name,f.guid,f.owner_id,s.skill,s.value FROM forum_roster f JOIN sheet_skills s ON s.guid=f.guid WHERE f.guid IN %s AND s.skill IN %s',(tuple(set(r[0] for r in rows)),tuple(P)))}
 for key in rows:
  if r:=valid.get(key):h+=f'<p><a href="/armory/{quote(r["name"])}/">{e(r["name"])}</a> · {P[key[1]][0]} {r["value"]}</p>'
 return h
def route(path,env,user,render,query):
 import post
 import realm_config,realm_modules
 admin=path==ADMIN
 if admin and (not user or not post.owner(user)):return 404,render(ADMIN,'Page unavailable','')
 view=path[len(BASE):].strip('/')
 if not realm_config.current().deps.get('artisan_views') and (view=='directory' or not admin and env['REQUEST_METHOD']=='POST'):
  return 404,render(BASE,'Character assistance unavailable','')
 if env['REQUEST_METHOD']=='POST':
  if not admin and view!='journal':return 405,''
  code,text=change(env,user,query,admin)
  if not admin or code!=200:return code,render(path,'Artisan’s Journal',text)
 if not data() and not admin and view:return 503,render(BASE,'Trades','The local recipe index is awaiting publication.')
 args=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=20));p=lib.num(args.get('p'))
 title='The Master Artisans';h='<section class="lib vi"><nav><a href="'+BASE+'">Trades</a> · '+' · '.join(f'<a href="{BASE}{v}/">{n}</a>' for v,n in zip(TOOLS,['Ledger','Shopping','Calculator','Pairings','Journal','Guild']))+'</nav>'
 if admin:
  title='Royal Master of Trades';d=data()
  h+='<p><a href="/account/database/">Royal Archivist</a> · Planner snapshot '+e(d.get('rules',{}).get('craft',1))+' crafting / '+e(d.get('rules',{}).get('gather',1))+' gathering · '+e(d.get('rules',{}).get('slots',2))+' primary slots.</p><p>Switches control the guide index. Recipes use trainer, manual and quest records where linked.</p>'
  h+=f'<form method="post"><input type="hidden" name="csrf" value="{token(env)}"><input type="hidden" name="action" value="visibility">'
  for i,a in P.items():
   rs=[r for r in d.get('R',{}).values() if r['p']==i]
   h+=f'<p>{a[0]} · {len(rs)} recipes · {sum(not r.get("need") for r in rs)} unresolved requirements · {len(d.get("T",{}).get(str(i),{}))} ranks · {list(d.get("S",{}).values()).count(i)} schools · {"art ready" if image(i) else "no art"} <button name="value" value="{i}">{"Show" if str(i) in hidden() else "Hide"}</button></p>'
  h+='</form>'
 elif not view:
  h+='<p>Choose a trade, study its teachers and plan the supplies for your next rank. <a href="'+BASE+'ledger/">Open the Artisan’s Ledger ›</a></p>'
  for label,ids in [('Primary crafts',list(P)[:7]),('Gathering',list(P)[7:10]),('Secondary skills',list(P)[10:])]:
   h+='<h3>'+label+'</h3><div class="vicards">'+''.join(f'<a href="{BASE}{slug(i)}/">{image(i)}{P[i][0]}</a>' for i in ids if str(i) not in hidden())+'</div>'
  h+='<p><a href="/database/professions/">Encyclopedia records</a> · The Master Artisans v1.0.0</p>'
 elif i:=next((i for i in P if slug(i)==view),0):title=P[i][0];h+=guide(i)
 elif view in TOOLS:
  title=TOOLS[view];profile={}
  if view=='directory':h+=directory(user,query,p)
  else:
   if view=='ledger':
    panel,profile=personal(query,user,lib.num(args.get('hero')));h+=panel
   if user and realm_config.current().deps.get('artisan_views'):
    profile['csrf']=token(env)
    if view in ('journal','ledger'):
     with closing(store()) as db:
      profile['journal']=[dict(id=i,name=n,hero=g,plan=json.loads(body)) for i,g,n,body in db.execute('select id,hero,title,body from plans where owner=? order by rowid desc limit 50',(user['id'],)) if not g or g==profile.get('g') or view=='journal']
   h+=f'<div id="viapp" data-mode="{view}" data-profile="{e(json.dumps(profile))}">Opening the workshop…</div><noscript>Enable JavaScript for calculations.</noscript>'
 else:return 404,render(BASE,'Guide unavailable','')
 if 'id="viapp"' in h:
  digest=base64.b64encode(hashlib.sha256((HOME/'ledger.js').read_bytes()).digest()).decode()
  h+=f'<script defer integrity="sha256-{digest}" src="{BASE}script/"></script>'
 return 200,render(path,title,h+'</section>')
def chrome(page,path,user):
 import post
 page=page.replace('href="/database/professions/">Professions','href="/guide/professions/">Professions')
 if path.startswith(BASE) or path==ADMIN:page=page.replace('</head>','<link rel="stylesheet" href="'+BASE+'style/"></head>',1)
 if user and post.owner(user):page=page.replace('<a href="/account/database/">','<a href="/account/professions/">Master of Trades</a><a href="/account/database/">',1)
 import realm_modules
 if not realm_modules.enabled('ledger'):return page
 if path.startswith(('/armory/','/guide/classes/','/guide/races/','/database/','/forums/','/account/dashboard/')):
  links=f'<a href="{BASE}">Profession guides</a> · <a href="{BASE}ledger/">Artisan’s Ledger</a> · <a href="{BASE}directory/">Find artisans</a>'
  m=re.fullmatch(r'/database/(spell|profession|item)/(\d+)/',path)
  if m and m[1]=='spell' and m[2] in data().get('R',{}):links+=f' · <a href="{BASE}calculator/?recipe={m[2]}">Calculate materials</a>'
  if m and m[1]=='profession' and int(m[2]) in P:links+=f' · <a href="{BASE}ledger/?p={m[2]}">Plan this profession</a>'
  if m and m[1]=='item' and 'item'+m[2] in data().get('I',{}):links+=f' · <a href="{BASE}shopping-list/?item={m[2]}">Add material</a>'
  page=page.replace('</main>','<p class="lib">'+links+'</p></main>',1)
 return page
