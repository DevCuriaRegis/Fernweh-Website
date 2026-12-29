"""Fernweh server-rendered portal. Serve only behind the supplied Caddy route."""
import portraits,library,ledger,observatory,realm_common
import declaration
import realm_config as config, realm_modules as modules, realm_brand
import gate
from realm_adapter import adapter
import security
import recovery
import post,lost
import chronicle
import hashlib
import json
import os
import re
import secrets
import socket
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from html import escape
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, quote

ROOT = Path(os.environ["FERNWEH_SITE"])
ORIGIN = config.ORIGIN
PAGES = {"/" + p.relative_to(ROOT).as_posix()[:-10]: p
         for p in ROOT.rglob("index.html") if not p.is_symlink()}
BASE = PAGES["/armory/"].read_text()
SHEET = Path(__file__).with_name('slots.html').read_text()
SLOTS = (0, 1, 2, 14, 4, 3, 18, 8, 9, 5, 6, 7, 10, 11, 12, 13, 15, 16, 17)
RACES = {1:"Human", 2:"Orc", 3:"Dwarf", 4:"Night elf", 5:"Undead", 6:"Tauren",
         7:"Gnome", 8:"Troll", 10:"Blood elf", 11:"Draenei"}
CLASSES = {1:"Warrior", 2:"Paladin", 3:"Hunter", 4:"Rogue", 5:"Priest",
           7:"Shaman", 8:"Mage", 9:"Warlock", 11:"Druid"}
CLOCK = Path(__file__).with_name('uptime.js').read_text()
lock = threading.Lock()
attempts = OrderedDict()
cached = (0, None)


from forum_connection import portal_connection

def query(sql, params=()):
    with portal_connection() as db:
        with db.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def listening(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


uptime_seconds=realm_common.uptime_seconds

def clock_html(seconds):
    value = "Unavailable"
    if seconds >= 0:
        value = f"{seconds//86400}d {seconds//3600%24:02}:{seconds//60%60:02}:{seconds%60:02}"
    return f'<dd role="timer" data-uptime="{seconds}">{value}</dd>'


def status():
    global cached
    with lock:
        if time.monotonic() < cached[0]:
            data = cached[1]
            elapsed = int(time.monotonic() - (cached[0] - 5))
            return data[:-1] + (data[-1] + elapsed if data[-1] >= 0 else -1,)
        try:
            row, = query("SELECT * FROM portal_status")
            auth, world = listening(config.AUTH_PORT), listening(config.WORLD_PORT)
            online = auth and world and not (row["realmflags"] & 3)
            state = realm_common.classify(row,auth,world)
            result = (state, str(row["population"]) if online else "—",
                      datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
                      "Reachable" if auth else "Unreachable", "Reachable" if world else "Unreachable", str(row["bots"]) if online else "—", uptime_seconds(row, world))
        except Exception:
            result = ("Unavailable", "—", "Unavailable", "Unknown", "Unknown", "—", -1)
        cached = time.monotonic() + 5, result
        return result


def chrome(page, info):
    state, count, checked, _, _, bots, seconds = info
    return (page.replace('href="/client/">Game access closed', 'href="/account/">Create account')
            .replace('The Age of Nostalgia · Game access closed', 'The Age of Nostalgia · <a href="/realmstatus/">Realm Status</a>')
            .replace('<strong>Fernweh</strong><span>Development', f'<strong><a href="/realmstatus/">Fernweh</a></strong><span data-realm="state" data-state="{state}">{state}')
            .replace('<dt>Players</dt><dd>Unavailable', f'<dt>Online</dt><dd data-realm="count">{count}')
            .replace('<dt>PlayerBots</dt><dd>Unavailable</dd>', f'<dt>PlayerBots</dt><dd data-realm="bots">{bots}</dd><dt>Uptime</dt>{clock_html(seconds)}')
            .replace('<dd>Never</dd>', f'<dd data-realm="checked">{checked}</dd>')
            .replace('</body>', f'<script>{CLOCK}</script></body>')
            .replace('Visit <a href="/armory/Vaelor/">Vaelor</a> in the sample Armory. Select a slot to inspect his gear.',
                     'Find a character in the <a href="/armory/">Armory</a> and select a slot to inspect equipment.')
            .replace('The development realm is closed. Registration and game connections are unavailable.',
                     '<a href="/account/">Create an account</a> and follow the <a href="/client/">connection instructions</a>.')
            .replace('The development realm is separate. No connection details, downloads or game files are provided.',
                     '</p><h2>Connect to Fernweh</h2><ol><li><a href="/account/">Create your account</a>.</li>'
                     '<li>Close the game and back up <code>realmlist.wtf</code> in your game folder.</li>'
                     '<li>Open the file in a text editor and replace the realm line with<br>'
                     '<code>set realmlist fernweh.test</code></li>'
                     '<li>Save the file, run <code>Wow.exe</code> and sign in with your account name and password.</li></ol>'
                     '<p><a href="/realmstatus/">Check realm status</a>.')
            .replace('sample Armory', 'Armory')
            .replace('Explore fictional character sheets and compare proposed extensions. Live standings and realm populations are unavailable.',
                     'Inspect character equipment in the Armory and check realm availability.')
            .replace('This is a read-only publication. It sets no cookies and has no account forms, analytics, advertising or third-party embeds.',
                     'A first-party session cookie remembers that you entered the realm across tabs. Separate secure cookies protect the login form and keep you signed in for up to eight hours, with a 30-minute idle timeout. The declaration cookie contains only the declaration version. The Security page shows recent login and sign-out events, password changes and estimated browser and system names. Website security history is retained for up to 30 days by default. This site uses no analytics, advertising or third-party embeds.')
            .replace('This publication keeps no visitor database or site access log.',
                     'To limit registration attempts, the portal keeps recent IP addresses in memory for up to ten minutes during active use.')
            .replace('The Armory shows fictional characters. No player accounts, private messages or live activity appear here.',
                     'Anyone who knows a character’s full name can look up its Armory profile. It shows character names, levels, races, classes and equipment. Realm status shows aggregate activity. Registration stores your account name, creation time, salt and password verifier in the game database for the life of the account. Optional pending and verified addresses are stored privately for account services. The Royal Post keeps correspondence history for 30 days. Contact support about removal.'))


def render(path, title, content):
    page = BASE.replace('Armory · Fernweh Realms', escape(title) + ' · Fernweh Realms')
    page = page.replace('https://fernweh.test/armory/', ORIGIN + path)
    if path == "/account/":
        # A no-referrer form POST sends Origin: null. Retain the origin only on-site.
        page = page.replace("</head>", '<meta name="referrer" content="same-origin"></head>', 1)
    if not path.startswith('/armory/'):
        page = page.replace(' aria-current="page"', '')
    body = f'<div class="paper inside"><h1 class="section">{escape(title)}</h1>{content}</div>'
    return re.sub(r'(<main [^>]+>).*?</main>', lambda m: m[1] + body + '</main>', page, flags=re.S)


def summary(c):
    return f'Level {int(c["level"])} {RACES.get(c["race"], "")} {CLASSES.get(c["class"], "")}'


import equipment as gear_ui
import sheet,ascension
import directory7
import discovery
import skills7

ARMORY_JS = Path(__file__).with_name('armory.js').read_text()
ARMORY_CSS = Path(__file__).with_name('armory.css').read_bytes()


def equipment(items, gems=None):
    return gear_ui.equipment(items,SHEET,SLOTS,CLASSES,gems or {})


import classbook,racebook
def handbooks(book):
    if classbook.RACES and classbook.DATA and book.BASE in PAGES:
        try:return book.pages(PAGES[book.BASE].read_text())
        except (KeyError,TypeError,ValueError,AttributeError,IndexError,StopIteration):
            import logging
            logging.warning('Check optional English guide catalogs')
    return {}
RACE_GUIDES=handbooks(racebook)
CLASS_GUIDES=handbooks(classbook)
try:
    CALC_HTML=Path(__file__).with_name('talents.html').read_text() if '/guide/talents/' in PAGES else ''
    CALC_JS=Path(__file__).with_name('talents.js').read_text()
    CALC_CSS=Path(__file__).with_name('talents.css').read_bytes()
    if sheet.TALENT_ISSUE:raise ValueError
    expected=sheet.talent_pack.calculator(sheet.D,sheet.I)
    if classbook.DATA!=expected:raise ValueError
    CALC_DATA=json.dumps(expected,separators=(',',':')).encode()
except (ValueError,OSError,KeyError,IndexError,TypeError):
    CALC_HTML=CALC_JS=''
    CALC_CSS=CALC_DATA=b''

def gear_assets(path, env, start_response):
    icon = re.fullmatch(r"/armory/_icons/([a-z0-9_-]{1,127}\.png)",path)
    if path == '/armory/_gear.css':
        data, mime = ARMORY_CSS, 'text/css'
    elif path=='/armory/_talents.json':
        data,mime=CALC_DATA,'application/json'
    elif path=='/armory/_races.css':
        data,mime=racebook.CSS,'text/css'
    elif path=='/armory/_classes.css':
        data,mime=classbook.CSS,'text/css'
    elif path=='/armory/_talents.css':
        data,mime=CALC_CSS,'text/css'
    elif icon:
        try:
            data = (Path(os.environ['FERNWEH_CONFIG']).parent/'packs/icons'/icon[1]).read_bytes()
            mime = 'image/png'
        except FileNotFoundError:
            data = (Path(__file__).resolve().parents[1]/'public/media/frame.webp').read_bytes()
            mime = 'image/webp'
    else:
        return None
    start_response('200 OK', [('Content-Type',mime),('Content-Length',str(len(data))),
                              ('Cache-Control','public, max-age=3600')])
    return [b'' if env['REQUEST_METHOD']=='HEAD' else data]


DISCOVERY_JS=Path(__file__).with_name('discovery.js').read_text()

def armory_page(page):
    page=page.replace('<div class="paper inside">','<div class="paper inside">'+ascension.NAV,1)
    page=page.replace('</head>','<link rel="stylesheet" href="/armory/_gear.css?v=310"></head>')
    return 200,page.replace('</body>',f'<script>{DISCOVERY_JS}</script></body>')

def search_page(raw):
    body=discovery.page(query,raw,CLASSES,RACES)
    return armory_page(render('/armory/','Living Armory','<div class="sheet6 discover7">'+body+'</div>'))

def armory(path, env):
    direct = path[len('/armory/'):].rstrip('/')
    raw=env.get('QUERY_STRING','')
    args=dict(discovery.parse_qsl(raw,max_num_fields=24))
    if direct in ('champions','compare') and path.endswith('/'):
        compare=direct=='compare'
        body=ascension.compare(query,args,CLASSES,RACES,ORIGIN) if compare else ascension.champions(query,args,CLASSES,RACES)
        page=render(path,'Comparison Chamber' if compare else 'Hall of Champions','<div class="sheet6 discover7">'+body+'</div>')
        return armory_page(page.replace('</body>',f'<script>{ARMORY_JS}</script></body>'))
    if not direct and (not args.get('q','').strip() or set(args)-{'q','section','__enter','__read','roster'}):
        return search_page(raw)
    group = re.fullmatch(r'(guild|arena)/([1-9][0-9]{0,9})',direct)
    if group:
        key=int(group[2])
        result=(directory7.guild_page(query,key,env,CLASSES,RACES) if group[1]=='guild'
                else directory7.arena_page(query,key,CLASSES,RACES))
        if result is None:
            return 404, render(path,'Armory','<p>No public profile found.</p><a href="/armory/">Armory search</a>')
        title,content=result
        path='/armory/'+direct+'/'
        content=discovery.profile(content,ORIGIN+path,raw,CLASSES,RACES)
        page=render(path,title,'<div class="sheet6 directory7">'+content+'</div>')
        page=page.replace(f'<h1 class="section">{escape(title)}</h1>','',1)
        return armory_page(page)
    name=direct or args['q'].strip()
    if not name.isalpha() or len(name)>12:
        return (404,not_found()) if direct else search_page(raw)

    rows = query("SELECT * FROM portal_characters WHERE name=%s LIMIT 1", (name,))
    # The database collation also ignores accents. Require a full spelling match.
    if not rows or rows[0]["name"].casefold() != name.casefold():
        return (404,not_found()) if direct else search_page(raw)
    c = rows[0]
    body = f'<p class="center">{summary(c)}</p>'
    try:
        gear = ascension.equipped(query,c['guid'])
    except Exception:
        try:
            gear = query("SELECT * FROM portal_gear WHERE guid=%s LIMIT 19", (c["guid"],))
        except Exception:
            gear = None
    if gear is None:
        body += '<p>Equipment temporarily unavailable.</p>'
    else:
        try:
            gems = gear_ui.gem_names(query,gear)
        except Exception:
            gems = {}
        ascension.enrich({i["slot"]:i for i in gear})
        body += equipment({i["slot"]:i for i in gear},gems)
    if gear is not None:
        try:
            body = sheet.profile(c,env,{i["slot"]:i for i in gear},body.split('</p>',1)[1],query,CLASSES,RACES)
        except Exception:
            pass  # Keep the I-5 inspection available during database outages.
    path='/armory/'+quote(c['name'])+'/'
    body=discovery.profile(body,ORIGIN+path,raw,CLASSES,RACES)
    page=render(path,c['name'],body)
    if 'class="sheet6"' in body:
        page = page.replace(f'<h1 class="section">{escape(c["name"])}</h1>', '', 1)
    return armory_page(page.replace('</body>',f'<script>{ARMORY_JS}</script></body>'))


def verifier(user, password):
    # Match the installed CMaNGOS SRP6::CalculateVerifier and BigNumber byte order.
    modulus = 0x894B645E89E1535BBDAD5B8B290650530801B18EBFBF5E8FAB3C82872A3E9BB7
    salt = (secrets.randbits(256) | (1 << 255) | 1).to_bytes(32, "little")
    identity = hashlib.sha1(f"{user}:{password}".upper().encode("ascii")).digest()
    exponent = int.from_bytes(hashlib.sha1(salt + identity).digest(), "little")
    return salt[::-1].hex().upper(), format(pow(7, exponent, modulus), "064X")


def allowed(address):
    now = time.monotonic()
    with lock:
        while attempts and next(iter(attempts.values()))[0] <= now-600:
            attempts.popitem(last=False)
        if address not in attempts:
            if len(attempts) >= 4096:
                return False
            attempts[address] = [now, 0]
        attempts[address][1] += 1
        return attempts[address][1] <= 5


FORM = '''<form action="/account/" method="post">
<p><label>Account name<br><input name="user" autocomplete="username" autocapitalize="none" spellcheck="false" aria-describedby="user-help" required></label><br>
<small id="user-help">3–16 characters. Use English letters, numbers, dots, underscores or hyphens. Start with a letter or number.</small></p>
<p><label>Password<br><input name="password" type="password" autocomplete="new-password" aria-describedby="pass-help" required></label><br>
<small id="pass-help">6–16 characters. English letters, numbers and keyboard symbols are allowed. No spaces. The game ignores capitalization. Choose a unique password.</small></p>
<p><label>Confirm password<br><input name="confirm" type="password" autocomplete="new-password" required></label></p>
<h2 class="gilt">✉ The Royal Post</h2>
<p><label>Email address (optional)<br><input type="email" name="email" autocomplete="email" maxlength="254"></label><br>
<small>Save a pending address for My Account → Royal Post. ''' + ('We’ll request a verification letter when you register.' if post.LIVE else 'Verification letters are paused.') + ''' You can play without verifying.</small></p>
<button class="button">Create account</button></form>
<p>Anyone who knows your character’s full name can view their equipment in the Armory. See <a href="/privacy/">Privacy</a>.</p>'''


def register(env):
    if env.get("HTTP_ORIGIN") != ORIGIN or env.get("HTTP_SEC_FETCH_SITE", "same-origin") != "same-origin":
        return 403, "Reload the account page in your browser and try again. No account was created."
    if env.get("CONTENT_TYPE", "").split(";")[0] != "application/x-www-form-urlencoded":
        return 415, "Use the registration form."
    length = int(env.get("CONTENT_LENGTH") or "0")
    if not 0 < length <= 1024:
        return 413, "Invalid form size."
    form = parse_qs(env["wsgi.input"].read(length).decode("ascii"), strict_parsing=True, max_num_fields=4)
    email=form.pop("email",[""])[0].strip()
    if email and not post.address(email):
        return 400,"Check the email address or leave it blank."
    if set(form) != {"user", "password", "confirm"}:
        return 400, "Complete all three account fields."
    user, password, confirm = (form.get(k, [""])[0] for k in ("user","password","confirm"))
    user = user.strip()
    if user.upper().startswith("FWBOT"):
        return 400, "That account prefix is reserved. Choose another name."
    if not 3 <= len(user) <= 16:
        return 400, "Your account name must be 3–16 characters long."
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9._-]*", user):
        return 400, "Start your account name with an English letter or number. Only letters, numbers, dots, underscores and hyphens are allowed."
    if not 6 <= len(password) <= 16:
        return 400, "Your password must be 6–16 characters long."
    if not re.fullmatch("[!-~]+", password):
        return 400, "Your password contains a space or unsupported character. Use English letters, numbers or standard keyboard symbols."
    if password != confirm:
        return 400, "Passwords did not match. Enter the same password twice."
    if not allowed(env.get("HTTP_X_REAL_IP", "unknown")):
        return 429, "Too many attempts. Try again in ten minutes."
    salt, value = verifier(user, password)
    try:
        adapter.register(query,user,password,salt,value)
    except Exception as error:
        if error.args[:1] == (1062,):
            return 409, "Account could not be created. Try a different name."
        raise
    if email:
        try:
            saved=post.register(query,user,post.address(email),env)
        except Exception:
            saved=False
        note=saved or "Review your address after signing in."
        return 201, 'Your account is ready. '+note+' <a href="/login/">Sign in</a> and open My Account → Royal Post. You can play now.'
    return 201, 'Your Burning Crusade account is ready. Sign in with your account name and password. <a href="/client/">Connect to Fernweh</a>.'


def not_found():
    return (ROOT / "404.html").read_text()


def route(path, env, info):
    method = env["REQUEST_METHOD"]
    if method not in ("GET", "HEAD") and not (method == "POST" and path == "/account/"):
        return 405, not_found()
    if path == "/account/" and not config.get("registration"):
        return (403 if method=="POST" else 200),render(path,"Registration closed",
            '<p>'+escape(config.get("closure"))+'</p><a href="/login/">Sign in</a>')
    if path == "/account/":
        code, message = register(env) if method == "POST" else (200, "")
        body = f'<p role="alert">{message}</p>' if message else ""
        return code, render(path, "Account created" if code == 201 else "Create account",
                            body if code == 201 else body + FORM)
    if path == "/realmstatus/":
        state, count, checked, auth, world, bots, elapsed = info
        body = f'''<h2>Fernweh · <span data-realm="state">{state}</span></h2><dl class="stats"><dt>Login service</dt><dd data-realm="auth">{auth}</dd>
        <dt>World service</dt><dd data-realm="world">{world}</dd><dt>World uptime</dt>{clock_html(elapsed)}<dt>Players online</dt><dd data-realm="count">{count}</dd><dt>PlayerBots</dt><dd data-realm="bots">{bots}</dd>
        <dt>Client</dt><dd>2.4.3 · 8606</dd><dt>Last checked</dt><dd data-realm="checked">{checked}</dd></dl>
        <p>Uptime ticks every second. Realm data refreshes every 10 seconds. Players include staff. PlayerBots are counted separately. The character selection screen does not count.</p>
        <a href="/realmstatus/">Refresh status</a> · <a href="/news/topics/maintenance/">Maintenance notices</a>'''
        return 503 if state == "Unavailable" else 200, render(path, "Realm Status", body)
    if path.startswith("/armory/"):
        return armory(path, env)
    if path in RACE_GUIDES:
        return 200,RACE_GUIDES[path]
    if path=='/guide/' and RACE_GUIDES:
        return 200,PAGES[path].read_text().replace('href="/guide/races/">Races</a></li>', 'href="/guide/races/">Races of Azeroth</a> · Ten racial guides, abilities and the <a href="/guide/races/#lineage">race and class selector</a></li>')
    if path in CLASS_GUIDES:
        return 200,CLASS_GUIDES[path]
    if path=='/guide/talents/':
        page=PAGES[path].read_text().replace('Talent trees','Talent Calculator').replace(' A calculator is planned.','')
        page=page.replace('class="wrap columns"','class="wrap columns tcLayout"').replace('<p class="lead">',CALC_HTML+'<p class="lead">',1)
        page=page.replace('</head>','<link rel="stylesheet" href="/armory/_talents.css?v=2"></head>')
        return 200,page.replace('</body>','<script>'+CALC_JS+'</script></body>')
    if path in PAGES:
        return 200, PAGES[path].read_text()
    return 404, not_found()


import forums
import administration, foundry
gate.ASSETS['/login/foundry.css']=('foundry.css','text/css')
gate.ASSETS[administration.STYLE]=('administration.css','text/css')
gate.ASSETS['/forums/forums.css']=('forums.css','text/css')

def application(env, start_response):
    requested=env['PATH_INFO']
    if '//' in requested or not requested.startswith('/'):
        start_response('404 Not Found',[('Cache-Control','private, no-store')])
        return [b'']
    with config.bind(modules.detect(query)):
        writing=requested==foundry.PUBLISH and env.get('QUERY_STRING')=='foundry=1' and env['REQUEST_METHOD']=='POST'
        if not writing and not modules.allowed(requested):
            start_response('404 Not Found',[('Cache-Control','private, no-store'),('Content-Type','text/plain')])
            return [b'Page unavailable.' if env['REQUEST_METHOD']!='HEAD' else b'']
        if requested=='/login/realm-theme.css' and env['REQUEST_METHOD'] in ('GET','HEAD'):
            return realm_brand.theme(env,start_response)
        return portraits.handle(env,start_response,serve_portal)

def serve_portal(env,start_response):
    if env['REQUEST_METHOD'] in ('GET','HEAD') and env['PATH_INFO']=='/realm/calendar/export/':
        return observatory.ical(env,start_response)
    if env['REQUEST_METHOD'] in ('GET','HEAD') and re.fullmatch(r'/realm/(?:style|art/(?:status|census|chronicle|guilds|calendar|watch))/',env['PATH_INFO']):
        return observatory.assets(env,start_response)
    if env['REQUEST_METHOD'] in ('GET','HEAD') and re.fullmatch(r'/guide/professions/(?:script|style|data|art/(?:[0-9]{3}|merchant|guild|journal)-(?:96|300))/',env['PATH_INFO']):
        return ledger.asset(env,start_response)
    if env['PATH_INFO'] in ('/database/script/','/database/style/','/database/suggest/','/database/tip/') and env['REQUEST_METHOD'] in ('GET','HEAD'):
        return library.asset(env,start_response)
    if env['PATH_INFO']=='/armory/_suggest/' and env['REQUEST_METHOD'] in ('GET','HEAD'):
        try:results=ascension.suggestions(query,dict(discovery.parse_qsl(env.get('QUERY_STRING',''),max_num_fields=3)))
        except Exception:results=[]
        payload=json.dumps(results).encode()
        start_response('200 OK',[('Content-Type','application/json'),('Cache-Control','private, no-store'),('Content-Length',str(len(payload)))])
        return [payload if env['REQUEST_METHOD']=='GET' else b'']
    if env["REQUEST_METHOD"] in ("GET","HEAD") and env["PATH_INFO"].startswith("/armory/_"):
        response = gear_assets(env["PATH_INFO"],env,start_response)
        if response is not None:
            return response
    if env['PATH_INFO'] in gate.ASSETS and env['REQUEST_METHOD'] in ('GET','HEAD'):
        return gate.asset(env['PATH_INFO'],start_response)
    headers=[]
    security.trim(query)
    principal=None
    raw_status = status()
    info = observatory.population(raw_status)
    path = "/"
    try:
        path = env["PATH_INFO"].encode("latin1").decode("utf8")
        if path.endswith("/index.html"):
            path = path[:-10]
        if path in ("/realm-status/", "/realmstatus", "/realm-status"):
            path = "/realmstatus/"
        if path in ("/account", "/armory"):
            path += "/"
        if path == "/realmstatus/live/" and env["REQUEST_METHOD"] in ("GET", "HEAD"):
            payload = json.dumps(observatory.public_info(raw_status)).encode()
            start_response("200 OK", [("Content-Type","application/json"), ("Cache-Control","no-store"),
                                     ("Content-Length",str(len(payload))), ("X-Robots-Tag","noindex")])
            return [b"" if env["REQUEST_METHOD"] == "HEAD" else payload]
        method=env['REQUEST_METHOD']
        private=path.startswith(administration.ROOT) or path in (portraits.GALLERY,library.ADMIN,ledger.ADMIN,observatory.ADMIN) or path.startswith(observatory.BASE) or path.startswith(ledger.BASE) or path.startswith(forums.ROOT) or path in post.LOST or path in (chronicle.DESK,post.PATH,post.VERIFY,post.PREVIEW,'/login/','/logout/',gate.DASH,gate.PREFERENCES,recovery.SERVICES,recovery.REVIEW,security.PATH,security.HISTORY)
        secure=env.get('HTTP_X_FORWARDED_PROTO')=='https' and env.get('HTTP_HOST','').lower() in (config.HOST,config.HOST+':443')
        if private and not secure:
            code,page=403,'HTTPS required.'
        elif path=='/logout/' and method=='POST':
            code,page=gate.logout(env,headers,query)
        else:
            if secure and gate.cookie(env,gate.COOKIE):
                principal=gate.current(env,query,headers)
            if ((path==foundry.PATH and method in ('GET','HEAD')) or
                (path==foundry.PUBLISH and method=='POST' and env.get('QUERY_STRING')=='foundry=1')):
                path=foundry.PATH
                if method!='POST' and env.get('QUERY_STRING')=='export=1':
                    return foundry.export(env,principal,start_response)
                code,page=foundry.route(env,principal,query,headers,render,info)
            elif path.startswith(administration.ROOT):
                code,page=administration.route(path,env,principal,render,info)
            elif path.startswith(observatory.BASE) or path in (observatory.ADMIN,'/realmstatus/','/realm'):
                code,page=observatory.route('/realm/' if path in ('/realm','/realmstatus/') else path,env,principal,render,query,info,clock_html,headers)
            elif path.startswith(ledger.BASE) or path==ledger.ADMIN:
                code,page=ledger.route(path,env,principal,render,query)
            elif path.startswith('/database/') or path==library.ADMIN:
                code,page=library.route(path,env,principal,render)
            elif path==portraits.GALLERY:
                code,page=portraits.gallery(env,principal,render)
            elif path.startswith(forums.ROOT) and method in ('GET','HEAD','POST'):
                code,page=forums.route(path,env,principal,headers,render,portal_connection,CLASSES,RACES)
            elif path==chronicle.DESK and method in ('GET','HEAD','POST'):
                code,page=chronicle.desk(env,principal,headers,render) if principal else gate.redirect(headers,'/login/')
            elif method in ('GET','HEAD') and (path in ('/','/news','/patches','/patches/') or path.startswith('/news/')):
                if path in ('/news','/patches'):path+='/'
                if not modules.enabled('news'):
                    code,page=200,realm_brand.welcome(PAGES['/'].read_text())
                else:code,page=chronicle.public(path,env,render,PAGES['/'].read_text() if path=='/' else '')
            elif path=='/login/' and method in ('GET','HEAD','POST'):
                code,page=gate.redirect(headers,gate.DASH) if principal else gate.login(env,query,headers)
            elif path in post.LOST and method in ("GET","HEAD","POST"):
                code,page=lost.route(path,env,query,headers,render,verifier)
            elif path in (post.PATH,post.VERIFY,post.PREVIEW) and method in ('GET','HEAD','POST'):
                code,page=post.route(path,env,principal,query,headers,render)
            elif path in (security.PATH,security.HISTORY) and method in ('GET','POST','HEAD'):
                if not principal:
                    code,page=gate.redirect(headers,'/login/')
                elif path==security.PATH:
                    code,page=security.route(env,principal,query,headers,render,verifier)
                elif method=='POST':
                    code,page=405,not_found()
                else:
                    body=recovery.history(query,(principal['id'],principal['username'].upper()))
                    code,page=200,gate.account_page(path,'Recovery History',body.split('</h2>',1)[-1],render)
            elif path in (recovery.SERVICES,recovery.REVIEW) and (method in ('GET','HEAD') or (method=='POST' and path==recovery.REVIEW)):
                if principal:
                    code,page=recovery.route(path,env,principal,query,render,CLASSES,RACES,headers)
                else:
                    code,page=gate.redirect(headers,'/login/')
            elif path==gate.PREFERENCES and method in ('GET','HEAD'):
                code,page=(200,gate.preferences(principal,env,query,render)) if principal else gate.redirect(headers,'/login/')
            elif path==gate.DASH and method in ('GET','HEAD'):
                if principal:
                    code,page=200,gate.dashboard(principal,query,render,CLASSES,RACES)
                else:
                    code,page=gate.redirect(headers,'/login/')
            else:
                code,page = route(path, env, info)
    except ValueError:
        code, page = 400, render("/", "Invalid request", "<p>Please check your input.</p>")
    except Exception:
        if path == "/account/" and env["REQUEST_METHOD"] == "POST":
            code, page = 503, render(path, "Registration interrupted", "<p>Contact support before retrying. Never send your password.</p>")
        else:
            code, page = 503, render("/", "Service unavailable", "<p>We could not reach the realm database. Please try again later.</p>")
    if path == "/realmstatus/":
        page = page.replace("</head>", '<noscript><meta http-equiv="refresh" content="10"></noscript></head>')
    if code==303:
        start_response("303 See Other",headers+[("Cache-Control","private, no-store"),("Content-Length","0")])
        return [b""]
    if path==foundry.PATH:
        page=page.replace('</head>','<meta name="referrer" content="same-origin"></head>',1)
    elif path.startswith(administration.ROOT):
        page=page.replace('</head>','<meta name="referrer" content="no-referrer"></head>',1)
    elif path.startswith(forums.ROOT) or path in post.LOST or path=='/login/' or principal:
        page=page.replace('</head>','<meta name="referrer" content="same-origin"></head>',1)
    page=chrome(page,info).replace('href="/guide/talents/">Talent trees</a>','href="/guide/talents/">Talent Calculator</a>')
    if config.IMPLEMENTATION=='one' and path=='/privacy/':
        page=page.replace('salt and password verifier','salt, game credential hash and password verifier')
    page=re.sub(r'<a href="/"[^>]*>Realm News</a>', '<a href="/news/topics/realm-news/">Realm News</a>', page)
    page=page.replace('<nav aria-label="Highlights"><a href="/">News</a>', '<nav aria-label="Highlights"><a href="/">News</a><a href="/forums/">Forums</a>',1)
    page=page.replace('<li><a href="/news/">News Archive</a></li>', '<li><a href="/news/">News Archive</a></li><li><a href="/forums/">Community Forums</a></li>')
    page=page.replace('<li><a href="/achievements/">Achievements</a></li>', '<li><a href="/armory/champions/">Hall of Champions</a></li><li><a href="/armory/compare/">Compare Characters</a></li><li><a href="/achievements/">Achievements</a></li>')
    import forum_events
    if 'foundry.navigation' in env:
        member,alerts=env['foundry.navigation']
    else:
        page,member,alerts=forum_events.navigation_context(page,path,principal) if modules.enabled('forums') else (page,None,'')
    page=gate.navigation(page,env,principal,administration.access(principal,member),alerts)
    if modules.enabled('library'):page=library.chrome(page,path,principal)
    elif path.startswith(('/realm/','/guide/professions/')):page=page.replace('</head>','<link rel="stylesheet" href="/database/style/"></head>',1)
    if modules.enabled('professions'):page=ledger.chrome(page,path,principal)
    page=observatory.chrome(page,path,principal,info,raw_status)
    page=portraits.finish(page,query)
    page, entrance_headers = declaration.wrap(page, env, path)
    page=realm_brand.finish(page,path)
    page=page.replace('</footer>', '<p>Adapted from <a href="https://github.com/DevCuriaRegis/Fernweh-Website">Fernweh Website</a> by Curia Regis and contributors. Preview adaptation · <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a> · <a href="/credits.txt">Credits</a></p></footer>')
    entrance_headers+=headers
    data = page.encode()
    start_response(f"{code} {HTTPStatus(code).phrase}", entrance_headers + [
        ("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data))),
        ("Cache-Control", "private, no-store"), ("Vary","Cookie"), ("X-Robots-Tag", "noindex" if path.startswith((administration.ROOT,"/account","/armory","/login","/logout")) else "all")])
    return [b"" if env["REQUEST_METHOD"] == "HEAD" else data]
