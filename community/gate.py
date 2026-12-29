"""Private Fernweh website sessions. The production portal uses one threaded worker."""
import portraits
from pathlib import Path
from collections import OrderedDict
from threading import Lock
from html import escape as esc
from urllib.parse import parse_qsl,quote
from ipaddress import ip_address
import hashlib,hmac,json,re,secrets,time
import sheet
import security

ROOT=Path(__file__).parent
import settings
ZONES=settings.metadata('zones',{})
LOGIN=(ROOT/'gate.html').read_text()
TOGGLE=(ROOT/'gate.js').read_text()
import realm_config as config, realm_modules as modules
ORIGIN=config.ORIGIN
DASH='/account/dashboard/'
PREFERENCES='/account/preferences/'
COOKIE='__Host-fernweh-gate'
PRE='__Host-fernweh-visit'
ABSOLUTE=8*3600
IDLE=1800
SECRET=secrets.token_bytes(32)
sessions=OrderedDict()
attempts=OrderedDict()
mutex=Lock()
FAIL='Unable to log in. Check your account details and try again.'
ASSETS={'/login/gate.css':('gate.css','text/css')}

def asset(path,start):
    name,mime=ASSETS[path]
    data=(ROOT/name).read_bytes()
    start('200 OK',[('Content-Type',mime),('Cache-Control','public, max-age=3600'),('Content-Length',str(len(data)))])
    return [data]

def mac(text):
    return hmac.new(SECRET,text.encode(),hashlib.sha256).hexdigest()

def csrf(key,action):
    nonce=secrets.token_hex(16)
    return nonce+mac(action+key+nonce)

def valid(token,key,action):
    return bool(key and re.fullmatch('[0-9a-f]{96}',token) and hmac.compare_digest(token[32:],mac(action+key+token[:32])))

def cookie(env,name):
    values=[s.strip().partition('=')[2] for s in env.get('HTTP_COOKIE','').split(';') if s.strip().partition('=')[0]==name]
    return values[0] if len(values)==1 and re.fullmatch('[0-9a-f]{64}',values[0]) else ''

def set_cookie(headers,name,value='',age=0):
    headers.append(('Set-Cookie',f'{name}={value}; Path=/; Max-Age={age}; Secure; HttpOnly; SameSite=Lax'))

def permit(ip,user):
    now=time.monotonic()
    with mutex:
        while attempts and next(iter(attempts.values()))[0]<=now-600:
            attempts.popitem(last=False)
        for key,limit in [('global',600),('ip'+ip,15),('name'+mac(user),6)]:
            start,n=attempts.setdefault(key,(now,0))
            if n>=limit:return False
            attempts[key]=(start,n+1)
        return True

from realm_adapter import adapter

def match(user,password,account):
    return adapter.match(user,password,account,srp_match)

def srp_match(user,password,account):
    # Same ASCII normalization and byte order as portal registration and AccountMgr.
    salt=account['salt'] if account else 'F'*64
    proof=account['proof'] if account else '1'
    if not all(re.fullmatch('[0-9A-Fa-f]{1,64}',s or '') for s in (salt,proof)):return False
    n=int(salt,16)
    if not n:return False
    salt_bytes=n.to_bytes((n.bit_length()+7)//8,'little')
    identity=hashlib.sha1((user+':'+password.upper()).encode('ascii')).digest()
    x=int.from_bytes(hashlib.sha1(salt_bytes+identity).digest(),'little')
    modulus=0x894B645E89E1535BBDAD5B8B290650530801B18EBFBF5E8FAB3C82872A3E9BB7
    expected=pow(7,x,modulus).to_bytes(32,'big')
    return hmac.compare_digest(expected,int(proof,16).to_bytes(32,'big')) and bool(account)

def addr(env):
    ip=ip_address(env['HTTP_X_REAL_IP'])
    return str(getattr(ip,'ipv4_mapped',None) or ip)

def account(query,user,ip,challenge=False):
    rows=query('CALL gate_account(%s,%s,%s)',(user,ip,int(challenge)))
    return rows[0] if len(rows)==1 else None

def revoke(key):
    with mutex:sessions.pop(key,None)

def issue(a,headers,old,env):
    raw=secrets.token_hex(32)
    now=time.monotonic()
    with mutex:
        sessions.pop(old,None)
        while len(sessions)>=4096:sessions.popitem(last=False)
        sessions[mac(raw)]=(a['id'],a['username'].upper(),mac(a['version_tag']),now,now,time.time(),security.device(env),secrets.token_hex(12))
    set_cookie(headers,COOKIE,raw,ABSOLUTE)
    set_cookie(headers,PRE)

def current(env,query,headers):
    raw=cookie(env,COOKIE)
    if not raw:return None
    key=mac(raw)
    now=time.monotonic()
    with mutex:record=sessions.get(key)
    if record:
        uid,user,version,born,seen=record[:5]
        if now-born<ABSOLUTE and now-seen<IDLE:
            a=account(query,user,addr(env))
            if a and a['id']==uid and a['version_tag'] and hmac.compare_digest(version,mac(a['version_tag'])):
                with mutex:
                    if key not in sessions:return None
                    sessions[key]=(*record[:4],max(now,sessions[key][4]),*record[5:])
                    sessions.move_to_end(key)
                return a
    revoke(key)
    set_cookie(headers,COOKIE)
    return None

def posted(env,expected,choices=()):
    if env.get('HTTP_ORIGIN')!=ORIGIN or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin':return {}
    if env.get('CONTENT_TYPE','').split(';')[0]!='application/x-www-form-urlencoded':return {}
    size=int(env.get('CONTENT_LENGTH') or 0)
    if not 0<size<=1024:return {}
    try:
        pairs=parse_qsl(env['wsgi.input'].read(size).decode('ascii'),keep_blank_values=True,strict_parsing=True,max_num_fields=len(expected),errors='strict')
    except ValueError:return {}
    return dict(pairs) if len(pairs)==len(dict(pairs)) and set(dict(pairs)) in (expected,*choices) else {}

def redirect(headers,path):
    headers.append(('Location',path))
    return 303,''

def login(env,query,headers):
    pre=cookie(env,PRE)
    status=200
    message=security.notice(env,headers)
    if env['REQUEST_METHOD']=='POST':
        data=posted(env,{'user','password','csrf'})
        if not valid(data.get('csrf',''),pre,'login'):
            status,message=403,'Your login form expired. Please try again.'
        else:
            user=data['user'].strip()
            password=data['password']
            ip=addr(env)
            if not permit(ip,user.upper()):
                status,message=429,'Too many attempts. Please wait ten minutes.'
                headers.append(('Retry-After','600'))
            else:
                status,message=401,FAIL
                if re.fullmatch('[!-~]{1,16}',user) and re.fullmatch('[!-~]{1,16}',password):
                    with security.guard(user):
                        a=account(query,user.upper(),ip,True)
                        if match(user.upper(),password,a):
                            security.event(query,a['id'],'login',env)
                            import mailqueue
                            mailqueue.notify(a,'login')
                            issue(a,headers,mac(cookie(env,COOKIE)),env)
                            return redirect(headers,DASH)
                        if a:security.event(query,a['id'],'failed',env)
    if not pre or status==403:
        pre=secrets.token_hex(32)
        set_cookie(headers,PRE,pre,1200)
    return status,LOGIN.replace('@CSRF@',csrf(pre,'login')).replace('@ERROR@',f'<p role="alert">{message}</p>' if message else '').replace('@TOGGLE@',TOGGLE)

def logout(env,headers,query):
    raw=cookie(env,COOKIE)
    if raw and not valid(posted(env,{'csrf'}).get('csrf',''),raw,'logout'):
        return 403,LOGIN.replace('@ERROR@','<p role="alert">Refresh the page to log out.</p>').replace('@CSRF@','').replace('@TOGGLE@',TOGGLE)
    if raw:
        key=mac(raw)
        with mutex:previous=sessions.get(key)
        if previous:
            with security.guard(previous[1]):
                with mutex:removed=sessions.pop(key,None)
                if removed:security.event(query,removed[0],'logout',env)
    set_cookie(headers,COOKIE)
    return redirect(headers,'/')

def navigation(page,env,a,rights,alerts):
    """Compose the global utility bar once. Account tabs are an independent surface."""
    if not page:return page
    if a:
        import administration as admin
        import chronicle
        nav=admin.link(admin.F+'alerts/',alerts) if alerts else ''
        invitation=''
        if rights.allows('staff'):
            nav+=f'<a class="royal-entry" href="{admin.ROOT}">{admin.icon("crown")}{esc(admin.NAME)}</a>'
            invitation=f'<a class="personal-council" href="{admin.ROOT}">{admin.icon("crown")}{esc(admin.NAME)}</a>'
        page=page.replace('<!--personal-entrance-->',invitation,1)
        nav+=admin.link(DASH,'My Account')
        if modules.enabled('news') and chronicle.authorized(a):
            nav+=admin.link(chronicle.DESK,'Scriptorium')
        token=csrf(cookie(env,COOKIE),'logout')
        nav+=f'<form method="post" action="/logout/"><input type="hidden" name="csrf" value="{token}"><button>Log Out</button></form>'
    else:nav='<a href="/login/">Log In</a><a href="/account/">Create Account</a>'
    panel='<div class="join frame"><a class="button" href="/start/">Getting Started</a><a class="signin" href="/account/">Create account</a></div>'
    updated='<div class="join frame"><a class="button" href="/account/dashboard/">My Account</a><a class="signin" href="/account/characters/">Manage Characters</a></div>' if a else panel.replace('Create account','Create Account')
    page=page.replace(panel,updated)
    return page.replace('<div class="utility">','<div class="utility">'+nav,1).replace('</head>','<link rel="stylesheet" href="/login/gate.css?v=89"></head>',1)

def duration(seconds):
    m=int(seconds or 0)//60
    return f'{m//60}h {m%60:02d}m'

def personal_icon(key):
    return f'<svg class="icon" aria-hidden="true"><use href="/icons.svg#{key}"/></svg>'


def dashboard(a,query,render,classes,races):
    import post,ascension
    chars=query('CALL gate_roster(%s,%s)',(a['id'],a['username'].upper()))
    expansion={0:'Classic',1:'The Burning Crusade'}.get(a['expansion'],'—')
    created=a['created'].strftime('%d %B %Y') if a['created'] else '—'
    sessions=len(security.snapshot(a['id'],mac(a['version_tag'])))
    out=f'''<div class="personal">
      <div class="hearth"><div>Welcome back,</div><strong>{esc(a['username'])}</strong>
        <span>{personal_icon("shield")} Account active</span></div>
      <dl class="account-roll">
        <div><dt>Account created</dt><dd>{created}</dd></div>
        <div><dt>Expansion</dt><dd>{expansion}</dd></div>
        <div><dt>Characters</dt><dd>{len(chars)}</dd></div>
        <div><dt>Total playtime</dt><dd>{duration(sum(c['totaltime'] or 0 for c in chars))}</dd></div>
      </dl>
      <div class="personal-seals">
        <section><h2>{personal_icon("scroll")}Royal Post</h2>{post.dashboard(a)}</section>
        <section><h2>{personal_icon("key")}Guardian Gate</h2>
          <strong>{sessions} active website session{"s" if sessions!=1 else ""}</strong>
          <p>Idle timeout · {IDLE//60} minutes</p>
          <a href="{security.PATH}">Manage security</a>
        </section>
      </div>
      <!--personal-entrance-->
      <div class="roster-heading"><h2>{personal_icon("shield")}My characters</h2>
        <a href="/account/characters/">Character Services</a></div>'''
    if chars:
        selections=ascension.optional(query,"""SELECT f.name FROM forum_members m JOIN forum_roster f
            ON f.guid=m.preferred AND f.owner_id=m.owner_id WHERE m.owner_id=%s""",(a['id'],)) if modules.enabled("forums") else []
        preferred=selections[0]['name'] if selections else None
        out+='<div class="personal-gallery">'
        for c in chars:
            out+=gallery_entry(dict(c,owner_id=a['id']),classes,races,c['name']==preferred)
        out+='</div>'
    else:
        out+='''<section class="first-journey"><h3>Your first adventure awaits</h3>
          <p>Create your first character in the game. Their portrait and journey will appear here.</p>
          <a href="/start/">Getting started</a></section>'''
    out+=f'<div class="paths7"><a href="{security.HISTORY}">Recovery History</a><a href="{PREFERENCES}">Personal preferences</a></div></div>'
    return account_page(DASH,'Personal Chambers',out,render)


def gallery_entry(c,classes,races,preferred):
    name=esc(c['name'])
    race,cl=c['race'],c['class']
    encoded=quote(c['name'],safe='')
    faction=portraits.PACK.sides.get(race,'neutral').title()
    zone=ZONES.get(str(c['zone']))
    face=portraits.face(c,'account',size=64)
    armory=f'<a href="/armory/{encoded}/">Armory</a>' if c['listed'] else ''
    voice='<a class="personal-voice" href="/forums/characters/">Posting character</a>' if preferred else ''
    location=f'<div><dt>Last saved area</dt><dd>{esc(zone)}</dd></div>' if zone else ''
    return f'''<section class="gallery-entry class{int(cl)}" id="hero-{name}">
      <div class="portrait-line">{face}<div>
        <h3>{name}</h3><div>Level {int(c['level'])} · {esc(races.get(race,'Unknown race'))}</div>
        <strong>{esc(classes.get(cl,'Adventurer'))}</strong> · {esc(faction)}
      </div></div>{voice}
      <dl><div><dt>Guild</dt><dd>{esc(c['guild'] or 'No guild')}</dd></div>
        <div><dt>Playtime</dt><dd>{duration(c['totaltime'])}</dd></div>
        <div><dt>Realm</dt><dd>{"Online" if c['online'] else "Offline"}</dd></div>{location}</dl>
      <div class="gallery-links">{armory}<a href="/account/characters/#hero-{encoded}">Services</a>
        <a href="/account/characters/recovery/?character={encoded}">Recovery check</a></div>
    </section>'''


def preferences(a,env,query,render):
    import post,forums
    raw=cookie(env,COOKIE)
    out=f'''<div class="personal preferences"><section><h2>{personal_icon('scroll')}Sign-in letters</h2>
        {post.signin_preference(a,raw)}</section>
        <section><h2>{personal_icon('shield')}Posting character</h2>'''
    if not modules.enabled('forums'):
        return account_page(PREFERENCES,'Personal preferences',out.rsplit('<section>',1)[0]+'</div>',render)
    heroes=query("""SELECT f.guid,f.name,m.preferred FROM forum_roster f
        LEFT JOIN forum_members m ON m.owner_id=f.owner_id
        WHERE f.owner_id=%s ORDER BY f.level DESC,f.name""",(a['id'],))
    if heroes:
        dest=forums.target('characters')
        options=''.join(f'<option value="{int(c["guid"])}"{" selected" if c["guid"]==c["preferred"] else ""}>{esc(c["name"])}</option>' for c in heroes)
        out+=f'''<p>Choose the character who speaks for you in the community. Saving returns you to the forums.</p>
           <form method="post" action="{dest}"><input type="hidden" name="csrf" value="{csrf(raw,dest)}">
           <label>Character <select name="hero">{options}</select></label><button>Choose character</button></form>'''
    else:
        out+='<p>No characters are available for forum posting.</p>'
    out+='''</section><section><h2>Community preferences</h2>
        <p>Manage discussion subscriptions, notification emails, signatures and ignored members.</p>
        <div class="paths7"><a href="/forums/settings/">Forum preferences</a>
        <a href="/forums/shelf/">Bookmarks and subscriptions</a></div></section></div>'''
    return account_page(PREFERENCES,'Personal preferences',out,render)


def account_page(path,title,body,render):
    active='/account/characters/' if path=='/account/characters/recovery/' else path
    tabs='<nav class="folio" aria-label="Account sections">'
    for url,label in ((DASH,'Account Overview'),('/account/characters/','Characters'),('/account/email/','Royal Post'),(security.PATH,'Security'),(security.HISTORY,'Recovery History'),(PREFERENCES,'Preferences')):
        marker=' aria-current="page"' if active==url else ''
        tabs+=f'<a href="{url}"{marker}>{label}</a>'
    return render(path,title,'<div class="sheet6 gate-account">'+tabs+'</nav>'+body+'</div>').replace('</head>','<link rel="stylesheet" href="/armory/_gear.css?v=73"></head>')

def character_panel(c,classes,races,services=False):
    race,cl=c['race'],c['class']
    face=portraits.face(c,'account')
    side=portraits.PACK.sides.get(race,'neutral').title()
    zone=ZONES.get(str(c['zone']))
    name=esc(c['name'])
    link=f'<a href="/armory/{quote(c["name"],safe="")}/">View Armory ›</a>' if c['listed'] else ''
    out=f'<section class="player7 class{cl}"><div class="person7">{face}<div><strong>{name}</strong><br><i class="cicon7"></i> Level {c["level"]} {races.get(race,"Unknown race")} {classes.get(cl,"Adventurer")} · {side}</div>{link}</div>'
    out+=sheet.row('Guild',esc(c['guild'] or 'No guild'))
    if zone:out+=sheet.row('Last saved area',esc(zone))
    out+=sheet.row('Realm','Online' if c['online'] else 'Offline')+sheet.row('Playtime',duration(c['totaltime']))
    encoded=quote(c['name'],safe='')
    service=f'<a href="/account/characters/#hero-{encoded}">Character Services</a>' if not services else ''
    out+=f'<div class="paths7">{service}<a href="/account/characters/recovery/?character={encoded}">Recover Character · Check only ›</a></div></section>'
    return out.replace('<section ',f'<section id="hero-{esc(c["name"])}" ',1)
