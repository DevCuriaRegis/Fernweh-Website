import settings
"""Private Fernweh website sessions. The production portal uses one threaded worker."""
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
ZONES=settings.metadata('zones',{})
LOGIN=(ROOT/'gate.html').read_text().replace('@origin@',settings.ORIGIN)
TOGGLE=(ROOT/'gate.js').read_text()
ORIGIN=settings.ORIGIN
DASH='/account/dashboard/'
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

def match(user,password,account):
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

def navigation(page,env,a):
    if not page:return page
    if a:
        token=csrf(cookie(env,COOKIE),'logout')
        nav=f'<a href="{DASH}">My Account</a><form method="post" action="/logout/"><input type="hidden" name="csrf" value="{token}"><button>Log Out</button></form>'
    else:nav='<a href="/login/">Log In</a><a href="/account/">Create Account</a>'
    panel='<div class="join frame"><a class="button" href="/start/">Getting Started</a><a class="signin" href="/account/">Create account</a></div>'
    updated='<div class="join frame"><a class="button" href="/account/dashboard/">My Account</a><a class="signin" href="/account/characters/">Manage Characters</a></div>' if a else panel.replace('Create account','Create Account')
    page=page.replace(panel,updated)
    return page.replace('<div class="utility">','<div class="utility">'+nav,1).replace('</head>','<link rel="stylesheet" href="/login/gate.css?v=74"></head>',1)

def duration(seconds):
    m=int(seconds or 0)//60
    return f'{m//60}h {m%60:02d}m'

def dashboard(a,query,render,classes,races):
    chars=query('CALL gate_roster(%s,%s)',(a['id'],a['username'].upper()))
    expansion={0:'Classic',1:'The Burning Crusade'}.get(a['expansion'],'—')
    created=a['created'].strftime('%d %B %Y') if a['created'] else '—'
    values=[('Account name',esc(a['username'])),('Created',created),('Status','Active'),('Expansion',expansion),('Characters',len(chars)),('Total playtime',duration(sum(c['totaltime'] or 0 for c in chars)))]
    out='<h2 class="gilt">Account overview</h2><div class="ledger">'+''.join(sheet.row(k,v) for k,v in values)+'</div><h2 class="gilt">My characters</h2>'
    import post
    out=out.replace('<h2 class="gilt">My characters',post.dashboard(a)+'<h2 class="gilt">My characters')
    if not chars:out+='<p>Your first adventure awaits. Create a character in the game to see it here.</p>'
    out+='<nav class="paths7"><a href="/account/characters/">Character Services ›</a><a href="/account/characters/#history">Recovery History</a></nav>'
    for c in chars:out+=character_panel(c,classes,races)
    return account_page(DASH,'Welcome back, adventurer.',out,render)

def account_page(path,title,body,render):
    active='/account/characters/' if path=='/account/characters/recovery/' else path
    tabs='<nav class="folio" aria-label="Account sections">'
    for url,label in ((DASH,'Account Overview'),('/account/characters/','Characters'),('/account/email/','Email'),(security.PATH,'Security'),(security.HISTORY,'Recovery History')):
        marker=' aria-current="page"' if active==url else ''
        tabs+=f'<a href="{url}"{marker}>{label}</a>'
    return render(path,title,'<div class="sheet6 gate-account">'+tabs+'</nav>'+body+'</div>').replace('</head>','<link rel="stylesheet" href="/armory/_gear.css?v=73"></head>')

def character_panel(c,classes,races,services=False):
    race,cl=c['race'],c['class']
    face=sheet.RACE[race]+16*c['gender']
    side='Alliance' if race in (1,3,4,7,11) else 'Horde'
    zone=ZONES.get(str(c['zone']))
    name=esc(c['name'])
    link=f'<a href="/armory/{quote(c["name"],safe="")}/">View Armory ›</a>' if c['listed'] else ''
    out=f'<section class="player7 class{cl}"><div class="person7"><i class="face pos{face}" aria-hidden="true"></i><div><strong>{name}</strong><br><i class="cicon7"></i> Level {c["level"]} {races[race]} {classes[cl]} · {side}</div>{link}</div>'
    out+=sheet.row('Guild',esc(c['guild'] or 'No guild'))
    if zone:out+=sheet.row('Last saved area',esc(zone))
    out+=sheet.row('Realm','Online' if c['online'] else 'Offline')+sheet.row('Playtime',duration(c['totaltime']))
    encoded=quote(c['name'],safe='')
    service=f'<a href="/account/characters/#hero-{encoded}">Character Services</a>' if not services else ''
    out+=f'<div class="paths7">{service}<a href="/account/characters/recovery/?character={encoded}">Recover Character · Check only ›</a></div></section>'
    return out.replace('<section ',f'<section id="hero-{esc(c["name"])}" ',1)
