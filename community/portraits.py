"""Immutable local artwork and a request-scoped batch of public character features."""
import hashlib,json,os,re,secrets,struct,zlib
from contextvars import ContextVar
from dataclasses import dataclass
from html import escape as e
from pathlib import Path
from urllib.parse import parse_qsl

HERE=Path(__file__).resolve().parent
PREFIX='/armory/_portraits/'
GALLERY='/account/portraits/'
SIZES=(24,32,48,64,96,128,256)
CONTEXT={'mini':24,'list':32,'account':48,'roster':48,'author':96,'profile':96,'community':128}
FRAMES=('alliance','horde','neutral','staff')
CLASSES={1:'Warrior',2:'Paladin',3:'Hunter',4:'Rogue',5:'Priest',7:'Shaman',8:'Mage',9:'Warlock',11:'Druid'}
RACES={1:'Human',3:'Dwarf',4:'Night Elf',7:'Gnome',11:'Draenei',2:'Orc',5:'Undead',6:'Tauren',8:'Troll',10:'Blood Elf'}
FEATURES=('skin','face','hairstyle','hair_color','facial_hair')
REQUEST=ContextVar('portrait_batch',default=None)

def numeric(x,default=-1):
    return int(x) if str(x).isascii() and str(x).isdigit() and len(str(x))<=10 else default

def local(root,filename,cap):
    if not isinstance(filename,str) or not re.fullmatch(r'[a-zA-Z0-9_-]+(?:[./-][a-zA-Z0-9_-]+)*',filename):raise ValueError
    p=root/filename
    if not p.resolve(strict=True).is_relative_to(root) or not p.is_file() or p.stat().st_size>cap:raise ValueError
    return p.read_bytes()

def validate(data,suffix):
    if suffix=='webp':
        if data[:4]!=b'RIFF' or data[8:16]!=b'WEBPVP8 ' or data[23:26]!=b'\x9d\x01\x2a':raise ValueError
        if int.from_bytes(data[4:8],'little')+8!=len(data) or ((int.from_bytes(data[16:20],'little')+1)&~1)+20!=len(data):raise ValueError
        w,h=struct.unpack_from('<HH',data,26)
    elif suffix=='png':
        if data[:8]!=b'\x89PNG\r\n\x1a\n' or data[12:16]!=b'IHDR':raise ValueError
        w,h=struct.unpack_from('>II',data,16)
        at=8
        while at<len(data):
            n=int.from_bytes(data[at:at+4],'big')
            tag=data[at+4:at+8]
            end=at+8+n
            if tag not in (b'IHDR',b'IDAT',b'tRNS',b'PLTE',b'IEND',b'sRGB',b'gAMA',b'pHYs',b'cHRM'):raise ValueError
            if end+4>len(data) or zlib.crc32(data[at+4:end])!=int.from_bytes(data[end:end+4],'big'):raise ValueError
            at=end+4
            if tag==b'IEND':break
        if at!=len(data) or tag!=b'IEND' or n or b'IDAT' not in data:raise ValueError
    else:raise ValueError
    if not 24<=w==h<=1024:raise ValueError

@dataclass(frozen=True)
class Asset:
    url:str
    small:str
    status:str
    pack:str

@dataclass(frozen=True)
class Portrait:
    asset:Asset
    frame:str
    label:str
    match:str
    layers:tuple

class Collection:
    def __init__(self):
        self.assets={}
        self.files={}
        self.bytes=0
        self.base={}
        self.fallback={}
        self.frames={}
        self.variants=[]
        self.names=dict(RACES)
        self.genders={0:'Male',1:'Female'}
        self.sides={i:('alliance' if i in (1,3,4,7,11) else 'horde') for i in RACES}
        self.neutral=Asset('/media/seer.webp','','emergency fallback','Site')
        self.packs=[]
        self.warnings=[]
        self.load(HERE/'portraits')
        if os.getenv('PORTRAIT_PACK'):self.load(Path(os.environ['PORTRAIT_PACK']))
        self.variants.sort(key=lambda v:('guid' in v[0],len(v[0])),reverse=True)
        self.css=self.add((HERE/'portraits.css').read_bytes(),'css')

    def add(self,data,ext):
        code=hashlib.sha256(data).hexdigest()[:32]+'.'+ext
        if code not in self.assets:
            if ext!='css' and self.bytes+len(data)>12*1024*1024:raise ValueError
            self.bytes+=len(data)
            self.assets[code]=(data,'text/css' if ext=='css' else 'image/'+ext)
        return PREFIX+code

    def load(self,path):
        try:
            root=path.resolve(strict=True)
            doc=json.loads(local(root,'manifest.json',65536))
            pack=str(doc['name'])[:70]+' · '+str(doc['version'])[:30]
            self.packs.append(pack)
            def file(name):
                ext=name.rsplit('.',1)[-1]
                key=(root,name)
                if key not in self.files:
                    data=local(root,name,1024*1024)
                    validate(data,ext)
                    self.files[key]=self.add(data,ext)
                return self.files[key]
            def asset(value):
                try:
                    if isinstance(value,str):value={'file':value}
                    url=file(value['file'])
                    small=''
                    if value.get('small'):
                        try:small=file(value['small'])
                        except (OSError,ValueError,struct.error):self.warnings.append(pack+' · Missing thumbnail')
                    return Asset(url,small,'interim' if value.get('interim') else 'available',pack)
                except (KeyError,AttributeError,TypeError,OSError,ValueError,struct.error):
                    self.warnings.append(pack+' · Missing or rejected asset '+str(value)[:100])
            if 'neutral' in doc:self.neutral=asset(doc['neutral']) or self.neutral
            for k,v in doc.get('genders',{}).items():
                if numeric(k)>=0:self.genders[int(k)]=str(v)[:32]
            for k,v in doc.get('races',{}).items():
                rid=numeric(k)
                if rid<0:continue
                self.names[rid]=str(v.get('name',self.names.get(rid,'Custom race')))[:48]
                if v.get('faction') in FRAMES[:3]:self.sides[rid]=v['faction']
                if 'fallback' in v:
                    a=asset(v['fallback'])
                    if a:self.fallback[rid]=a
                for g,spec in v.get('portraits',{}).items():
                    a=asset(spec)
                    if a and numeric(g)>=0:self.base[rid,int(g)]=a
            for k,v in doc.get('frames',{}).items():
                if k in FRAMES:
                    a=asset(v)
                    if a:self.frames[k]=a
            for spec in doc.get('variants',[]):
                match=spec['match']
                if not {'race','gender'}<=match.keys()<=set(FEATURES+('race','gender','class','guid')) or any(numeric(i)<0 for i in match.values()):raise ValueError
                if 'guid' in match and not set(FEATURES)<=match.keys():raise ValueError
                a=asset(spec)
                if a:self.variants.append(({k:int(v) for k,v in match.items()},a,bool(spec.get('overlay'))))
        except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError,RuntimeError):
            self.warnings.append('Pack configuration incomplete or unavailable.')

    def resolve(self,c,staff=False,frame=None,foundation=False):
        r,g=numeric(c.get('race')),numeric(c.get('gender'))
        chosen=self.base.get((r,g))
        match='Foundation' if chosen else 'Race fallback' if r in self.fallback else 'Neutral fallback'
        layers=[]
        if not foundation:
            for test,art,overlay in self.variants:
                if all(numeric(c.get(k))==v for k,v in test.items()):
                    if overlay:
                        layers.append(art.url)
                        continue
                    chosen=art
                    match='Exact' if 'guid' in test else 'Variant'
                    break
        if not chosen:chosen=self.fallback.get(r,self.neutral)
        side=self.sides.get(r,'neutral')
        border='staff' if staff else frame if frame in FRAMES[:3] else side
        label=' · '.join(filter(None,[self.names.get(r,'Adventurer'),self.genders.get(g,''),CLASSES.get(numeric(c.get('class')),''),side.title(), 'Official staff' if staff else '']))
        if match.endswith('fallback'):label+=' · '+match
        layers.reverse()
        if border in self.frames:layers.append(self.frames[border].url)
        return Portrait(chosen,border,label,match,tuple(layers))

PACK=Collection()

def render(c,context='list',size=None,staff=False,decorative=False,accent=True,badge=None,frame=None,foundation=False,indicator=True):
    n=size if size in SIZES else CONTEXT.get(context,32)
    art=PACK.resolve(c,staff,frame,foundation)
    source=art.asset.small if n<=48 and art.asset.small else art.asset.url
    cl=numeric(c.get('class'),0) if accent else 0
    level=numeric(c.get('level'),0)
    desc=art.label+(f' · Level {level}' if level else '')
    attrs='aria-hidden="true"' if decorative else 'role="img" aria-label="'+e(desc)+'"'
    layers=''.join(f'<img alt="" width="{n}" height="{n}" loading="lazy" src="{u}">' for u in (source,*art.layers))
    flag=('<span class="iv-mark" aria-hidden="true">'+{'alliance':'A','horde':'H','neutral':'◆','staff':'♛'}[art.frame]+'</span>') if (indicator or staff) and n>=48 else ''
    plate=f'<span class="iv-level">{level}</span>' if level and n>=48 and (n>=64 if badge is None else badge) else ''
    return f'<span class="iv-face iv-{art.frame} iv-s{n} iv-c{cl}" {attrs} title="{e(desc)}">{layers}{flag}{plate}</span>'

def face(c,context='list',**options):
    """Enqueue an already authorized character. No database access during rendering."""
    batch=REQUEST.get()
    if batch is None:return render(c,context,**options)
    marker=f'<!--iv-{batch[0]}-{len(batch[1])}-->'
    batch[1][marker]=(c,context,options)
    return marker

def author(p,context='list'):
    return face(dict(json.loads(p['portrait']),guid=p['hero'],owner_id=p['owner_id']),context,staff=bool(p.get('official')))

def correspondent(hero,owner,context='list'):
    return face(dict(guid=hero,owner_id=owner),context)

def finish(page,query):
    pending=REQUEST.get()[1]
    if not pending and GALLERY not in page and 'iv-face' not in page:return page
    guids={numeric(c.get('guid')) for c,_,_ in pending.values()}-{-1,0}
    names={c['name'] for c,_,_ in pending.values() if not c.get('guid') and c.get('name') and c.get('listed')}
    live={}
    try:
        import realm_config
        if (guids or names) and realm_config.current().deps.get('portraits'):
            rows=query("""SELECT v.*,r.owner_id,r.name FROM portrait_features v JOIN forum_roster r ON r.guid=v.guid
              WHERE v.guid IN %s OR r.name IN %s""",(tuple(guids or {0}),tuple(names or {''})))
            for r in rows:
                live[r['guid']]=r
                live[r['name']]=r
    except Exception:
        # Racial art is independent of the optional portal migration.
        pass
    def resolve(m):
        c,context,options=pending[m[0]]
        current=live.get(c.get('guid') or c.get('name'))
        if current and ('owner_id' not in c or current['owner_id']==c['owner_id']):
            c={**c,**current}
        return render(c,context,**options)
    page=re.sub(r'<!--iv-'+REQUEST.get()[0]+r'-\d+-->',resolve,page)
    return page.replace('</head>',f'<link rel="stylesheet" href="{PACK.css}"></head>',1)

def handle(env,start,app):
    path=env['PATH_INFO']
    if path.startswith(PREFIX):
        item=PACK.assets.get(path[len(PREFIX):])
        if not item or env['REQUEST_METHOD'] not in ('GET','HEAD'):
            start('404 Not Found',[('Content-Length','0')])
            return [b'']
        data,mime=item
        start('200 OK',[('Content-Type',mime),('Content-Length',str(len(data))),('Cache-Control','public,max-age=31536000,immutable'),('X-Content-Type-Options','nosniff')])
        return [data if env['REQUEST_METHOD']=='GET' else b'']
    token=REQUEST.set((secrets.token_hex(12),{}))
    try:return app(env,start)
    finally:REQUEST.reset(token)

def gallery(env,a,render_page):
    import gate,post
    if not a or not post.owner(a):return 404,render_page(GALLERY,'Page unavailable','<p>Page unavailable.</p>')
    if env['REQUEST_METHOD'] not in ('GET','HEAD'):return 405,''
    args=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=10))
    r=numeric(args.get('race'),1)
    g=numeric(args.get('gender'),0)
    cl=numeric(args.get('class'),1)
    level=max(1,min(255,numeric(args.get('level'),70)))
    frame=args.get('frame','auto')
    def choose(key,label,options,selected):
        return '<label>'+label+f'<select name="{key}">'+''.join(f'<option value="{k}" {"selected" if k==selected else ""}>{e(v)}</option>' for k,v in options.items())+'</select></label>'
    out='<div class="iv-gallery"><p>Illustrative previews · '+e(' / '.join(PACK.packs))+'</p>'
    for w in PACK.warnings:out+='<p role="status">'+e(w)+'</p>'
    out+=f'<form method="get" action="{GALLERY}">'+choose('race','Race',PACK.names,r)+choose('gender','Gender',PACK.genders,g)+choose('class','Class',CLASSES,cl)+choose('frame','Frame',{k:k.title() for k in ('auto',*FRAMES)},frame)+f'<label>Level<input name="level" type="number" min="1" max="255" value="{level}"></label><button>Preview</button></form>'
    c=dict(race=r,gender=g,level=level,**{'class':cl})
    out+='<div class="iv-row iv-dark">'+''.join('<figure>'+render(c,size=n,frame=frame,staff=frame=='staff',badge=True)+f'<figcaption>{n} × {n}</figcaption></figure>' for n in SIZES)+'</div>'
    out+='<h2>Frames and class accents</h2><div class="iv-row iv-dark">'
    for k in FRAMES:out+='<figure>'+render(c,size=96,frame=k,staff=k=='staff')+f'<figcaption>{k.title()}</figcaption></figure>'
    out+='</div><div class="iv-row iv-dark">'
    for i,label in CLASSES.items():out+='<figure>'+render({**c,'class':i},size=64,badge=False)+f'<figcaption>{label}</figcaption></figure>'
    out+='</div>'
    for side in FRAMES[:3]:
        tiles=''
        for rid,name in PACK.names.items():
            if PACK.sides.get(rid,'neutral')!=side:continue
            for gender,sex in PACK.genders.items():
                if gender not in (0,1) and (rid,gender) not in PACK.base:continue
                hero=dict(race=rid,gender=gender)
                art=PACK.resolve(hero,foundation=True)
                status=art.asset.status if (rid,gender) in PACK.base else 'Missing · '+art.match
                tiles+='<figure>'+render(hero,size=128,foundation=True)+f'<figcaption>{e(name)} · {e(sex)}<br>{e(status)}</figcaption></figure>'
        if tiles:out+='<h2>'+side.title()+'</h2><div class="iv-row iv-dark">'+tiles+'</div>'
    out+='<h2>Fallbacks and appearance variants</h2><div class="iv-row iv-dark"><figure>'+render({},size=128)+'<figcaption>Neutral · '+PACK.neutral.status+'</figcaption></figure>'
    for rid,asset in PACK.fallback.items():
        out+='<figure>'+render(dict(race=rid),size=96)+f'<figcaption>{e(PACK.names[rid])} fallback</figcaption></figure>'
    for test,asset,layer in PACK.variants:
        desc=' · '.join(k+' '+str(v) for k,v in test.items() if k!='guid')
        out+='<figure>'+render(test,size=128)+'<figcaption>'+('Layer' if layer else 'Exact' if 'guid' in test else 'Variant')+' · '+e(desc)+' · '+asset.status+'</figcaption></figure>'
    out+=f'</div><p>{len(PACK.variants)} configured variants. Foundation artwork represents race and gender. Individual appearance requires matching pack art.</p></div>'
    return 200,gate.account_page(GALLERY,'Royal Portrait Gallery',out,render_page)
