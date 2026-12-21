import settings
"""Fernweh server-rendered portal. Serve only behind the supplied Caddy route."""
import declaration
import gate
import security
import recovery
import post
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

ROOT = settings.ROOT
ORIGIN = settings.ORIGIN
PAGES = {"/" + p.relative_to(ROOT).as_posix()[:-10]: p
         for p in ROOT.rglob("index.html") if not p.is_symlink()}
BASE = PAGES["/armory/"].read_text()
SHEET = PAGES["/armory/Vaelor/"].read_text().split('<div class="equipment frame">')[1].split('<small>')[0]
SLOTS = (0, 1, 2, 14, 4, 3, 18, 8, 9, 5, 6, 7, 10, 11, 12, 13, 15, 16, 17)
RACES = {1:"Human", 2:"Orc", 3:"Dwarf", 4:"Night elf", 5:"Undead", 6:"Tauren",
         7:"Gnome", 8:"Troll", 10:"Blood elf", 11:"Draenei"}
CLASSES = {1:"Warrior", 2:"Paladin", 3:"Hunter", 4:"Rogue", 5:"Priest",
           7:"Shaman", 8:"Mage", 9:"Warlock", 11:"Druid"}
CLOCK = Path(__file__).with_name('uptime.js').read_text()
lock = threading.Lock()
attempts = OrderedDict()
cached = (0, None)


def query(sql, params=()):
    import pymysql
    with pymysql.connect(**settings.connection(), charset="utf8mb4", autocommit=True,
                         connect_timeout=2, read_timeout=3, write_timeout=3,
                         cursorclass=pymysql.cursors.DictCursor) as db:
        with db.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def listening(port):
    try:
        with socket.create_connection((settings.realm["probe_host"], port), timeout=0.4):
            return True
    except OSError:
        return False


def uptime_seconds(row, world):
    age = row.get("seconds_up")
    heartbeat = row.get("heartbeat")
    if (not world or row["realmflags"] & 3 or age is None or heartbeat is None
            or not 0 <= heartbeat <= age or age - heartbeat > 720):
        return -1
    return int(age)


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
            auth, world = listening(settings.realm["auth_port"]), listening(settings.realm["world_port"])
            online = auth and world and not (row["realmflags"] & 3)
            state = "Offline" if not online else "Restricted" if row["allowedSecurityLevel"] else "Online"
            result = (state, str(row["population"]) if online else "—",
                      datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
                      "Reachable" if auth else "Unreachable", "Reachable" if world else "Unreachable", str(row["bots"]) if online else "—", uptime_seconds(row, world))
        except Exception:
            result = ("Unavailable", "—", "Unavailable", "Unknown", "Unknown", "—", -1)
        cached = time.monotonic() + 5, result
        return result


def chrome(page, info):
    state, count, checked, _, _, bots, seconds = info
    if not settings.site["brand"]:
        page=page.replace("<strong>Fernweh</strong><span>Development","<strong>"+settings.site["name"]+"</strong><span>Development")
    if settings.site["registration"] is not True:
        page=page.replace('href="/client/">Game access closed','href="/login/">Log In')
    return (page.replace('href="/client/">Game access closed', 'href="/account/">Create account')
            .replace('The Age of Nostalgia · Game access closed', 'The Age of Nostalgia · <a href="/realmstatus/">Realm Status</a>')
            .replace('<strong>'+settings.site["name"]+'</strong><span>Development', f'<strong><a href="/realmstatus/">Fernweh</a></strong><span data-realm="state" data-state="{state}">{state}')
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
                     '<code>set realmlist @address@</code></li>'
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
                     'Anyone who knows a character’s full name can look up its Armory profile. It shows character names, levels, races, classes and equipment. Realm status shows aggregate activity. Registration stores your account name, creation time, salt and password verifier in the game database for the life of the account. Optional pending and verified addresses are stored privately for account services. Contact support about removal.'))


def render(path, title, content):
    page = BASE.replace('<title>Armory · ', '<title>'+escape(title)+' · ',1)
    page = page.replace(ORIGIN + '/armory/', ORIGIN + path)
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
import sheet
import directory7
import discovery
import skills7

ARMORY_JS = Path(__file__).with_name('armory.js').read_text()
ARMORY_CSS = Path(__file__).with_name('armory.css').read_bytes()


def equipment(items, gems=None):
    return gear_ui.equipment(items,SHEET,SLOTS,CLASSES,gems or {})


def gear_assets(path, env, start_response):
    icon = re.fullmatch(r"/armory/_icons/([a-z0-9_-]{1,127}\.png)",path)
    if path == '/armory/_gear.css':
        data, mime = ARMORY_CSS, 'text/css'
    elif icon:
        try:
            data = (Path(__file__).parent/'icons'/icon[1]).read_bytes()
        except FileNotFoundError:
            data=(ROOT/'media/medal.webp').read_bytes()
            start_response('200 OK',[('Content-Type','image/webp'),('Content-Length',str(len(data)))])
            return [b'' if env['REQUEST_METHOD']=='HEAD' else data]
        mime = 'image/png'
    else:
        return None
    start_response('200 OK', [('Content-Type',mime),('Content-Length',str(len(data))),
                              ('Cache-Control','public, max-age=3600')])
    return [b'' if env['REQUEST_METHOD']=='HEAD' else data]


DISCOVERY_JS=Path(__file__).with_name('discovery.js').read_text()

def armory_page(page):
    page=page.replace('</head>','<link rel="stylesheet" href="/armory/_gear.css?v=73"></head>')
    return 200,page.replace('</body>',f'<script>{DISCOVERY_JS}</script></body>')

def search_page(raw):
    body=discovery.page(query,raw,CLASSES,RACES)
    return armory_page(render('/armory/','Living Armory','<div class="sheet6 discover7">'+body+'</div>'))

def armory(path, env):
    direct = path[len('/armory/'):].rstrip('/')
    raw=env.get('QUERY_STRING','')
    args=dict(discovery.parse_qsl(raw,max_num_fields=24))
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
        gear = query("SELECT * FROM portal_gear_i5 WHERE guid=%s LIMIT 19", (c["guid"],))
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
<small>Save a pending address for My Account → Email. ''' + ('Sign in to request a letter.' if post.LIVE else 'Verification letters are paused.') + ''' You can play without verifying.</small></p>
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
    if user.upper().startswith(settings.realm["bot_prefix"]):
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
        query("CALL portal_register_public(%s,%s,%s)", (user.upper(), salt, value))
    except Exception as error:
        if error.args[:1] == (1062,):
            return 409, "Account could not be created. Try a different name."
        raise
    if email:
        try:
            saved=post.register(query,user,post.address(email),env)
        except Exception:
            saved=False
        note="Your address is pending verification." if saved else "Please add your address after signing in."
        return 201, 'Your account is ready. '+note+' <a href="/login/">Sign in</a> and open My Account → Email. No letter has been sent. You can play now.'
    return 201, 'Your Burning Crusade account is ready. Sign in with your account name and password. <a href="/client/">Connect to Fernweh</a>.'


def not_found():
    return (ROOT / "404.html").read_text()


def route(path, env, info):
    method = env["REQUEST_METHOD"]
    if method not in ("GET", "HEAD") and not (method == "POST" and path == "/account/"):
        return 405, not_found()
    if path == "/account/":
        if settings.site["registration"] is not True:
            return 403,render(path,"Registration closed","<p>This realm is not accepting new accounts.</p>")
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
    if path in PAGES:
        return 200, PAGES[path].read_text()
    return 404, not_found()


def application(env, start_response):
    if env["REQUEST_METHOD"] in ("GET","HEAD") and env["PATH_INFO"].startswith("/armory/_"):
        response = gear_assets(env["PATH_INFO"],env,start_response)
        if response is not None:
            return response
    if env['PATH_INFO'] in gate.ASSETS and env['REQUEST_METHOD'] in ('GET','HEAD'):
        return gate.asset(env['PATH_INFO'],start_response)
    headers=[]
    security.trim(query)
    principal=None
    info = status()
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
            payload = json.dumps(dict(zip(("state","count","checked","auth","world","bots","seconds"),info))).encode()
            start_response("200 OK", [("Content-Type","application/json"), ("Cache-Control","no-store"),
                                     ("Content-Length",str(len(payload))), ("X-Robots-Tag","noindex")])
            return [b"" if env["REQUEST_METHOD"] == "HEAD" else payload]
        method=env['REQUEST_METHOD']
        private=path in (post.PATH,post.VERIFY,post.PREVIEW,'/login/','/logout/',gate.DASH,recovery.SERVICES,recovery.REVIEW,security.PATH,security.HISTORY)
        secure=env.get('HTTP_X_FORWARDED_PROTO')=='https' and env.get('HTTP_HOST','').lower() in (settings.site['domain'],settings.site['domain']+':443')
        if private and not secure:
            code,page=403,'HTTPS required.'
        elif path=='/logout/' and method=='POST':
            code,page=gate.logout(env,headers,query)
        else:
            if secure and gate.cookie(env,gate.COOKIE):
                principal=gate.current(env,query,headers)
            if path=='/login/' and method in ('GET','HEAD','POST'):
                code,page=gate.redirect(headers,gate.DASH) if principal else gate.login(env,query,headers)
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
    if path=='/login/' or principal:
        page=page.replace('</head>','<meta name="referrer" content="same-origin"></head>',1)
    page=gate.navigation(chrome(page,info),env,principal)
    page, entrance_headers = declaration.wrap(page, env, path)
    entrance_headers+=headers
    entrance_headers.append(("Content-Security-Policy",POLICY))
    page=page.replace('@address@',settings.realm['address'])
    if settings.site['name']!='Fernweh Realms':
        page=page.replace('Fernweh Realms', settings.site['name']).replace('>Fernweh<','>'+settings.site['name']+'<')
    if settings.site['registration'] is not True:
        page=re.sub(r'<a([^>]*?)href="/account/">Create (?:an )?[Aa]ccount</a>',r'<a\1href="/login/">Log In</a>',page)
    data = page.encode()
    start_response(f"{code} {HTTPStatus(code).phrase}", entrance_headers + [
        ("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(data))),
        ("Cache-Control", "private, no-store"), ("Vary","Cookie"), ("X-Robots-Tag", "noindex" if path.startswith(("/account","/armory","/login","/logout")) else "all")])
    return [b"" if env["REQUEST_METHOD"] == "HEAD" else data]


def content_policy():
    import base64
    import hashlib
    def source(path):
        content=Path(__file__).with_name(path).read_text().encode()
        return "'sha256-"+base64.b64encode(hashlib.sha256(content).digest()).decode()+"'"
    scripts=' '.join(source(name+'.js') for name in ('uptime','armory','discovery','gate','post','security','declaration'))
    return ("default-src 'none'; img-src 'self'; font-src 'self'; style-src 'self' "
            +source('declaration.css')+"; script-src "+scripts+
            "; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

POLICY=content_policy()
