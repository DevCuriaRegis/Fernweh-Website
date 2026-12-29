"""Realm Foundry contract v1. Public settings only. Request-scoped immutable snapshots."""
import fcntl
import json
import os
import re
import stat
import tempfile
import time
import tomllib
import unicodedata
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from zoneinfo import ZoneInfo, available_timezones
from realm_modules import FEATURES, reasons

HERE = Path(__file__).parent
SCHEMA = 'realm-presentation/1'
STATE = Path(os.environ['STATE_DIRECTORY'])/'foundry'
PORTABLE = 'FERNWEH_CONFIG' in os.environ
PINS = tomllib.loads(Path(os.environ.get('FERNWEH_CONFIG', HERE/'foundry.install.toml')).read_text())
SITE, REALM, MAIL = PINS['site'], PINS['realm'], PINS['mail']
HOST = SITE['domain']
ADDRESS = REALM['address']
RID = int(REALM['id'])
IMPLEMENTATION=REALM.get("implementation","cmangos")
if IMPLEMENTATION not in ('one','cmangos'):raise ValueError("Unknown realm implementation")
if RID!=1:raise ValueError("Preview schema is pinned to realm 1")
OWNER_ID=int(REALM["owner_id"])
OWNER_NAME=REALM["owner_name"]
OWNER_DATE=REALM["owner_date"]
AUTH_PORT = int(REALM.get('auth_port',3724))
WORLD_PORT = int(REALM.get('world_port',8085))
MAIL_ENABLED = MAIL.get('enabled') if PORTABLE else None
if not 1<=AUTH_PORT<=65535 or not 1<=WORLD_PORT<=65535 or REALM.get('probe_host','127.0.0.1')!='127.0.0.1':
    raise ValueError('Use local service bindings')
if PORTABLE and type(MAIL_ENABLED) is not bool:raise ValueError('Check the deployment mail switch')
HOST_RE = r'(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z0-9-]{1,63}'
if not re.fullmatch(HOST_RE,HOST) or not re.fullmatch(HOST_RE,ADDRESS) or not 1<=RID<=255:
    raise ValueError('Invalid public realm binding')
ORIGIN = 'https://'+HOST
# Never retain the database, SMTP or private service sections here.
REPLY = MAIL['reply']
SENDER = MAIL['identity']
if not re.fullmatch(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9.-]+',REPLY):
    raise ValueError('Invalid correspondence address')
SEED = PINS.get('presentation',{})
del PINS, MAIL, REALM

class Invalid(ValueError): pass
class Conflict(Exception): pass

def required(condition, message='Check the format, keys and version of the proposed settings.'):
    if not condition: raise Invalid(message)

def unique(pairs):
    result = dict(pairs)
    required(len(result)==len(pairs),'Duplicate fields are not allowed.')
    return result

def parse(raw):
    required(len(raw)<=65536,'This document exceeds the size limit.')
    try:
        return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:required(False))
    except (RecursionError,ValueError,OverflowError):
        raise Invalid('Use a valid, unambiguous JSON document.') from None

def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))

manifest = parse((HERE/'heraldry.json').read_text())
required(manifest['version']==1)
ART = manifest['assets']
SLOTS = manifest['slots']
for key,(name,url,rights,credit) in ART.items():
    required(re.fullmatch('[a-z][a-z0-9-]{0,39}',key) and rights in
             ('operator-private','original-redistributable','third-party-licensed') and credit.strip())
    required(re.fullmatch(r'/media/[a-zA-Z0-9_-]+\.(?:webp|png|jpg|jpeg)',url)
             or url in ('/login/guardians.png','/login/ornament.png'))
for slot,(_,first,*others) in SLOTS.items():
    required(all(k in ART or k=='crown' and slot=='organization' for k in [first,*others]))

@dataclass(frozen=True)
class Field:
    section: str
    label: str
    default: object
    kind: str = 'text'
    limit: int = 72
    options: tuple = ()

FIELDS = {}
def field(section,key,label,default,kind='text',limit=72,options=()):
    FIELDS[key]=Field(section,label,default,kind,limit,tuple(options))

field('identity','organization','Organization',SITE['name'])
field('identity','organization_url','Organization destination','/','url',200)
field('identity','website','Website name',SITE['name'])
field('identity','title','Browser title suffix · blank follows website','','optional')
field('identity','realm','Realm display name',SITE['name'])
field('identity','headline','Homepage headline','Welcome to the realm','text',95)
field('identity','subtitle','Homepage introduction','Your journey begins here.','text',180)
field('identity','description','Realm description · blank follows the observation','','optional',480)
field('identity','footer','Footer inscription','A living world','text',120)
field('identity','credit','Additional copyright or attribution','','optional',180)
field('identity','motto','Correspondence motto','Our community','text',120)
field('connection','type','Realm type','Observed','choice',options=('Observed','Normal','PvP','Roleplay','Roleplay PvP'))
field('connection','cap','Level cap · blank follows the observation','','int',70)
field('community','support','Support destination','/support/','url',200)
field('community','community','Community destination','/forums/','url',200)
field('community','introduction','Welcome on the community index','','optional',300)
field('community','guidance','Supplement to community guidelines','','optional',500)
field('registration','registration','Accept registrations',SITE['registration'],'bool')
field('registration','closure','Message while closed','Registration is temporarily closed. Existing accounts can still sign in.','text',320)
field('post','letter','Public name on correspondence · blank follows website','','optional')
field('localization','language','Installed language','English','choice',options=('English',))
field('localization','zone','Realm time zone','UTC','zone')
field('localization','date','Date format','Day Month Year','choice',options=('Day Month Year','Year-Month-Day','Month Day, Year'))
field('localization','clock','Clock','24 hour','choice',options=('24 hour','12 hour'))
field('localization','number','Population grouping','Plain','choice',options=('Plain','Comma','Thin space','Period'))
field('localization','local','Public clock basis','Realm time','choice',options=('Realm time','UTC','Realm time and UTC'))
field('art','accent','Metalwork','Antique gold','choice',options=('Antique gold','Silver','Copper'))
for k,(label,*choices) in SLOTS.items():
    field('art','art.'+k,label,choices[0],'choice',options=choices)
for k,f in FEATURES.items():
    field('modules','module.'+k,f.name,True,'bool')
XP={'Rate.XP.Kill':'Kill','Rate.XP.Quest':'Quest','Rate.XP.Explore':'Exploration','Rate.Pet.XP.Kill':'Hunter pet kill'}
for region,expansion in [('Vanilla','Original maps'),('BC','Outland maps')]:
    for k,label in XP.items():
        field('rates','rate.'+k+'.'+region,expansion+' · '+label,'','factor')
for k,label,maximum in [
    ('StartPlayerLevel','Starting level',70),('StartPlayerMoney','Starting copper',2147483647),
    ('CharactersPerRealm','Character slots',255),('AllowTwoSide.Accounts','Cross-faction accounts · 0 or 1',1),
    ('MailDeliveryDelay','Mail delay in seconds',31536000),('MinPetitionSigns','Guild charter signatures',255),
    ('MaxPrimaryTradeSkill','Primary professions',255),
    *[('SkillGain.'+x,x+' skill points',65535) for x in ('Crafting','Gathering','Weapon','Defense')]]:
    field('rates','rate.'+k,label,'','int',maximum)
for k,label in [('Rest.InGame','Rest while playing'),('Rest.Offline.InTavernOrCity','Rest in town or inn'),
                ('Rest.Offline.InWilderness','Rest in the wilderness'),('Reputation.Gain','Reputation'),
                ('Reputation.LowLevel.Kill','Low level kills'),('Reputation.LowLevel.Quest','Low level quests'),
                ('Drop.Money','Money dropped'),*[('Drop.Item.'+x,x+' drops') for x in 'Poor Normal Uncommon Rare Epic Legendary Artifact Referenced Quest'.split()]]:
    field('rates','rate.Rate.'+k,label,'','factor')

ZONES = frozenset(available_timezones())
def validate(key,v):
    f=FIELDS[key]
    msg='Check '+f.label+'.'
    if f.kind=='bool':
        required(type(v) is bool,msg)
        return v
    if f.kind in ('factor','int') and v!='':
        required(type(v) is int or f.kind=='factor' and type(v) is float,msg)
        required((1 if key in ('cap','rate.StartPlayerLevel') else 0)<=v<=(100000 if f.kind=='factor' else f.limit),msg)
        required(v==round(v,6),msg)
        return v
    required(type(v) is str and len(v)<=f.limit and v.strip()==v and
             not any(unicodedata.category(c)[0]=='C' for c in v),msg)
    if f.kind=='text': required(v,msg)
    if f.kind=='choice': required(v in f.options,msg)
    if f.kind=='zone': required(v in ZONES,msg)
    if f.kind=='url':
        if v.startswith('https://'):required(re.fullmatch(HOST_RE,v.split('/')[2]),msg)
        required(re.fullmatch(r'(?:https://[a-zA-Z0-9.-]+(?:/[A-Za-z0-9/_-]*)?|/(?!/)[A-Za-z0-9/_-]*)',v),msg)
    return v

def from_form(key,s):
    kind=FIELDS[key].kind
    s=s.strip()
    if kind=='bool':
        required(s in ('0','1'))
        return s=='1'
    if kind in ('int','factor') and s:
        required(re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,6})?' if kind=='factor' else '[0-9]{1,10}',s),'Enter a nonnegative number for '+FIELDS[key].label+'.')
        s=float(s) if '.' in s else int(s)
    return validate(key,s)

def validated(data,complete=True):
    required(type(data) is dict and data.keys()<=FIELDS.keys())
    if complete: required(data.keys()==FIELDS.keys(),'This document is missing settings.')
    result={k:validate(k,v) for k,v in data.items()}
    if complete and result['cap'] and result['rate.StartPlayerLevel']:
        required(result['rate.StartPlayerLevel']<=result['cap'],'Starting level exceeds the display cap.')
    return result

DEFAULTS = validated({k:f.default for k,f in FIELDS.items()} | SEED)
del SITE,SEED
def portable(values):
    # Never serialize operator records, identities from sessions, local files or asset bytes.
    return {'schema':SCHEMA,'values':{k:v for k,v in values.items()
             if not (k.startswith('art.') and v in ART and ART[v][2]=='operator-private')}}

def imported(raw,base):
    d=parse(raw)
    required(type(d) is dict and set(d)=={'schema','values'} and d['schema']==SCHEMA)
    patch=validated(d['values'],False)
    required(patch and portable(patch)['values']==patch,'Use portable asset IDs only.')
    return validated(dict(base)|patch)

def path_for(n):
    required(type(n) is int and 0<n<10**12)
    return STATE/f'{n:012d}.json'

@lru_cache(maxsize=4)
def newest(inode,mtime):
    return max((int(p.stem) for p in STATE.iterdir() if re.fullmatch(r'[0-9]{12}\.json',p.name)),default=0)

def latest():
    if not STATE.exists(): return 0
    st=STATE.lstat()
    required(stat.S_ISDIR(st.st_mode) and st.st_uid==os.geteuid() and not st.st_mode&0o077,'Unsafe vault permissions.')
    return newest(st.st_ino,st.st_mtime_ns)

def read(n):
    if not n: return dict(revision=0,actor=0,stamp=0,action='Installation defaults',values=DEFAULTS)
    p=path_for(n)
    st=p.lstat()
    required(stat.S_ISREG(st.st_mode) and not st.st_mode&0o077 and st.st_uid==os.geteuid() and st.st_size<=65536)
    return record(n,st.st_mtime_ns,st.st_ino)

@lru_cache(maxsize=36)
def record(n,mtime,ino):
    d=parse(path_for(n).read_bytes())
    required(type(d) is dict and d['schema']==SCHEMA and d['revision']==n)
    required(type(d['actor']) is int and type(d['stamp']) is int and type(d['action']) is str)
    return d | {'values':validated(DEFAULTS | validated(d['overrides'],False))}

def publish(expected,values,actor,action,*,recovery=False):
    values=validated(values)
    STATE.mkdir(mode=0o700,exist_ok=True)
    latest()
    fd=os.open(STATE,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX)
        newest.cache_clear()
        if latest()!=expected: raise Conflict
        old={} if recovery and actor==0 else read(expected)["values"]
        required(old!=values,'The proposal has no changes.')
        changes=[k for k in values if old.get(k)!=values[k]]
        doc=dict(schema=SCHEMA,revision=expected+1,stamp=int(time.time()),actor=actor,action=action,
                 changed=changes,overrides={k:v for k,v in values.items() if v!=DEFAULTS[k]})
        raw=encode(doc).encode()
        required(len(raw)<=65536)
        with tempfile.NamedTemporaryFile(dir=STATE,delete=False) as tmp:
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            os.link(tmp.name,path_for(expected+1))
            newest.cache_clear()
            os.fsync(fd)
        finally:
            os.unlink(tmp.name)
    finally:
        os.close(fd)
    return expected+1

@dataclass(frozen=True)
class Snapshot:
    revision: int
    values: object
    active: object
    deps: object
    broken: bool

_request=ContextVar('realm',default=None)
def load(deps):
    try:
        n=latest()
        values=validated(read(n)['values'])
        broken=False
    except (Invalid,ValueError,KeyError,TypeError,OSError):
        n,values,broken=0,DEFAULTS | {'registration':False},True
    active={k:values['module.'+k] and not reasons(k,values,deps) and not broken for k in FEATURES}
    return Snapshot(n,MappingProxyType(values),MappingProxyType(active),MappingProxyType(deps),broken)

@contextmanager
def bind(deps):
    token=_request.set(load(deps))
    try: yield current()
    finally: _request.reset(token)

def current():
    if _request.get() is None:
        _request.set(load({}))
    return _request.get()

def get(key):
    return current().values[key]

def stamp(t):
    utc=datetime.fromtimestamp(t,timezone.utc)
    zone='UTC' if get('local')=='UTC' else get('zone')
    when=utc.astimezone(ZoneInfo(zone))
    date={'Day Month Year':'%d %b %Y','Year-Month-Day':'%Y-%m-%d','Month Day, Year':'%b %d, %Y'}[get('date')]
    clock='%H:%M' if get('clock')=='24 hour' else '%I:%M %p'
    text=when.strftime(date+' · '+clock+' %Z')
    if get('local')=='Realm time and UTC' and zone!='UTC':
        text+=utc.strftime(' (%H:%M UTC)')
    return text

def number(n):
    if not str(n).isdigit() or get('number')=='Plain':return str(n)
    return format(int(n),',').replace(',',{'Comma':',','Period':'.','Thin space':'\u2009'}[get('number')])
