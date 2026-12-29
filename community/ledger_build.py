"""Build a web-only projection of the operator's existing encyclopedia."""
import sqlite3,json,re,sys,struct,os
from pathlib import Path
from collections import defaultdict
cfg=json.load(open(sys.argv[1]))
root=Path(cfg['output'])
db=sqlite3.connect((root/'library.db').as_uri()+'?mode=ro&immutable=1',uri=True)
x=db.execute
P={int(i):n for i,n in x("select id,n from book where t='profession'")}
rank='Apprentice Journeyman Expert Artisan Master'.split()
T=defaultdict(dict);R={};I={};A={};nodes=defaultdict(list)
S={9787:164,9788:164,10656:165,10658:165,10660:165,17039:164,17040:164,17041:164,20219:202,20222:202,26797:197,26798:197,26801:197,28672:171,28675:171,28677:171}
def record(k):
 row=x('select n,d from book where k=?',(k,)).fetchone()
 return (row[0],json.loads(row[1])) if row else ('',{})
def related(k,reverse=False,limit=500):
 a,b=('b','a') if reverse else ('a','b')
 return x(f'select {b},r,v from edge where {a}=? limit ?',(k,limit))
def name(k):
 row=x('select n from book where k=?',(k,)).fetchone()
 if row:A[k]=row[0];return row[0]
def sample(k,rels):
 out={}
 for key,r,v in related(k,True):
  if r in rels and r not in out and name(key):out[r]=key
 return list(out.values())
icons=json.load(open(cfg['catalog'])).get('icons',{}) if cfg.get('catalog') else {}
def item(k):
 if k not in I:
  n,d=record(k);src=sample(k,('Sells','Drops','Object loot','Skinning','Fishing','Prospecting','Pool','Rewards','Disenchants','Contains'))
  icon=icons.get(str(d.get('displayid')),'')
  if not re.fullmatch('[a-z0-9_-]+',icon or '') or not (Path(cfg.get('icons',''))/(icon+'.png')).is_file():icon=''
  I[k]=dict(n=n or k,size=d.get('stackable',1),src=src,icon=icon,price=d.get('BuyPrice',0) if any(a.startswith('creature') and x("select 1 from edge where a=? and b=? and r='Sells' and v not like 'Cost%'",(a,k)).fetchone() for a in src) else 0,bundle=d.get('BuyCount',1),quality=d.get('Quality',0))
def source(k,p):
 a={}
 for key,r,v in related(k,True):
  if r=='Trains' and not a.get('trainer') and name(key):
   a.update(trainer=key,terms=v,cost=sum(int(i)*{'g':10000,'s':100,'c':1}[u] for i,u in re.findall(r'(\d+)([gsc])\b',v)))
   m=re.search(r'(?:'+re.escape(P[p])+r'|First-aid) (\d+)',v,re.I)
   if m:a['need']=int(m[1])
   for sp in re.findall(r'requires spell (\d+)',v):
    if int(sp) in S:a['spec']=int(sp)
  elif r=='Learn' and key.startswith('item') and not a.get('book'):
   n,d=record(key)
   if not n:continue
   item(key);a.update(book=key)
   if d.get('RequiredSkillRank'):a['need']=d['RequiredSkillRank']
   if d.get('requiredspell') in S:a['spec']=d['requiredspell']
   if d.get('RequiredReputationFaction'):
    f='faction'+str(d['RequiredReputationFaction']);name(f);a['rep']=f
  elif r in ('RewSpell','RewSpellCast') and name(key):a['quest']=key
 return a
for k,n,d,v,b in x("select k,n,d,v,b from edge join book on a=k where r='Profession'"):
 p=int(b[10:]);i=int(k[5:]);d=json.loads(d)
 if p not in P:continue
 if d.get('Rank1') in rank:
  T[p][rank.index(d['Rank1'])+1]=dict(id=i,**source(k,p));continue
 mats={};tools=[];out='';qty=0
 for key,r,val in related(k):
  if r=='Reagent':item(key);mats[key]=int(val or 1)
  if r=='Tool':item(key);tools.append(key)
  if r=='Creates':out=key;qty=int(val or 0);item(key)
 if not mats or not (out or any(d.get('Effect'+j) in (53,54) for j in '123')):continue
 def number(s):
  m=re.search(s+r' (\d+)',v);return int(m[1]) if m else 0
 a=source(k,p)
 if not a.get('need') and number('Skill')>1:a['need']=number('Skill')
 if not a.get('need') and number('Yellow')==1:a['need']=1
 R[i]=dict(n=n,p=p,y=number('Yellow'),g=number('Grey'),m=mats,out=out,qty=qty,cd=max(d.get('RecoveryTime',0),d.get('CategoryRecoveryTime',0))//1000,tools=tools,focus=d.get('RequiresSpellFocus',0),**a)
for i,need in {2330:1,2329:1,7183:1,2660:1,2663:1,12260:1,7418:1,7421:1,7428:1,3918:1,3919:1,3920:1,25255:1,26925:1,26926:1,2149:1,2152:1,2881:1,2963:1,2387:1,2393:1,2538:1,2540:1,818:1,3275:1,10840:210,10841:240,18629:260,18630:290,2657:1}.items():
 if i in R and not R[i].get('need'):R[i].update(need=need,hint='Triage instructor' if need>1 else 'Starter technique')
for p,ids in {185:[16072,27736],129:[16084,22012],356:[16083,27532]}.items():
 for step,i in zip((3,5),ids):
  k='item'+str(i);n,d=record(k)
  if n and step in T[p]:item(k);T[p][step].update(book=k,need=d.get('RequiredSkillRank'))
for i,a in cfg.get('overrides',{}).items():
 if int(i) in R:R[int(i)].update(a)
for i in S:name('spell'+str(i))
for i in [5141,5143,5144,5145,5146,5148,5283,5284,5301,5302,6607,6610,6622,6624,10831,10832,10833,10897,10899,10902,3526,3630,3632,3633]:name('quest'+str(i))
locks={}
if cfg.get('dbc'):
 f=Path(cfg['dbc'])/'Lock.dbc'
 if f.exists():
  with f.open('rb') as h:
   magic,c,n,w,_=struct.unpack('<4s4I',h.read(20))
   if magic==b'WDBC' and n==33:
    for _ in range(c):
     row=struct.unpack('<33I',h.read(w))
     for j in range(1,9):
      if row[j]==2 and row[j+8] in (2,3):locks[row[0]]=(182 if row[j+8]==2 else 186,row[j+16])
seen=set()
for k,n,l in x("select k,n,json_extract(d,'$.data0') from book where t='object' and json_extract(d,'$.type')=3"):
 if l not in locks:continue
 p,req=locks[l]
 for z,r,v in related(k):
  if r=='Terrain zone' and (z,n) not in seen and name(z):
   seen.add((z,n));nodes[p].append([k,n,z,v,req])
for r,p in [('Skinning',393),('Fishing',356)]:
 for k,n,b in x("select distinct a,n,b from edge join search on a=k where r=? and b like 'item%' order by l",(r,)):
  if k in seen:continue
  z=next((a for a,t,v in related(k) if t=='Terrain zone'),None) if p==393 else k
  if z and name(z) and name(b):nodes[p].append([k,n,z,A[b],0]);seen.add(k)
data=dict(P=P,R=R,T=T,I=I,A=A,S=S,nodes=nodes,rules=cfg.get('rules',{}))
print('Records',len(R),'materials/products',len(I),'field entries',{k:len(v) for k,v in nodes.items()})
for p in P:
 rs=[a for a in R.values() if a['p']==p and a.get('need') and a['g']]
 print(P[p],len(rs),'gaps', [j for j in range(1,375) if not any(a['need']<=j<a['g'] for a in rs)][:3])
target=root/'ledger.json'
path=root/'ledger.tmp'
path.write_text(json.dumps(data,separators=(',',':'),ensure_ascii=False));path.chmod(0o644);os.replace(path,target)
