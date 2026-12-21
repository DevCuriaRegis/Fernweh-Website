import settings
import hashlib,hmac,os,re,secrets,sqlite3,sys,time,syslog
from pathlib import Path
from contextlib import closing
from html import escape
import gate,security,letter

import royal_post as royal
PATH='/account/email/'
VERIFY=PATH+'verify/'
PREVIEW=PATH+'preview/'
DB=settings.STATE/'addresses.sqlite'
LIVE=settings.LIVE
SCRIPT=Path(__file__).with_name('post.js').read_text()
PAUSE='Automatic delivery is paused. No letter will be sent yet. You can save an address now and request a letter here when delivery opens. Gameplay is unaffected.'

def owner(a):
    return a['id']>0 and a['id']==settings.site['preview_account_id']

def identity(a):
    return f"{a['id']}:{a['username'].upper()}:{a['created']}"

def address(s):
    try:
        local,domain=s.strip().rsplit('@',1)
        if len(local)>64 or any(not re.fullmatch('[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?',p) for p in domain.split('.')):
            return ''
        return str(royal.mailbox(local+'@'+domain.lower()))
    except ValueError:return ''

def connect():
    db=sqlite3.connect(DB,timeout=3)
    db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS addresses(
        uid TEXT PRIMARY KEY, verified TEXT DEFAULT '', pending TEXT DEFAULT '',
        digest TEXT DEFAULT '', expiry INTEGER DEFAULT 0, last INTEGER DEFAULT 0,
        revision INTEGER DEFAULT 0)""")
    return db

def row(db,a):
    return db.execute('SELECT * FROM addresses WHERE uid=?',(identity(a),)).fetchone() or dict(verified='',pending='',digest='',last=0,expiry=0,revision=0)

def register(query,user,email,env):
    a=gate.account(query,user.upper(),gate.addr(env))
    if not a:return False
    with closing(connect()) as db,db:
        db.execute('INSERT OR IGNORE INTO addresses(uid,pending) VALUES (?,?)',(identity(a),email))
    return True

def mask(s):
    if not s:return 'No email registered'
    local,domain=s.split('@')
    return escape(local[0]+'•••@'+domain[0]+'•••.'+domain.split('.')[-1])

def card(r):
    v,p=r['verified'],r['pending']
    status='✓ Verified' if v else '◇ Unverified'
    note=('Your current address stays in place until you confirm the new one.' if v else 'Confirm your address with a letter from the Royal Post.') if p else ('Your seal is intact. You can change your address below.' if v else 'Add an address to receive a verification letter when delivery is available.')
    pending=f'<br>Pending verification · {mask(p)}' if p else ''
    return f'<section class="player7 return7 post7"><h2>✉　The Royal Post</h2><strong>{mask(v)}　·　{status}</strong>{pending}<p>{note}</p></section>'

def dashboard(a):
    try:
        with closing(connect()) as db:body=card(row(db,a))
    except sqlite3.Error:body='<p>Email details are temporarily unavailable.</p>'
    return body+f'<p hidden id="resume-post"><a href="{VERIFY}">Continue verification ›</a></p><script>{SCRIPT}</script><div class="paths7"><a href="{PATH}">Manage Email ›</a></div>'

def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()

def check(r,token,now):
    if not r['pending'] or not r['digest'] or not hmac.compare_digest(r['digest'],digest(token)):
        return 'Invalid verification link'
    if r['expiry']<=now:return 'Expired verification link'
    return ''

def update(db,a,data,now):
    db.execute('BEGIN IMMEDIATE')
    uid=identity(a)
    db.execute('INSERT OR IGNORE INTO addresses(uid) VALUES (?)',(uid,))
    r=row(db,a)
    action=data['action']
    if action=='verify':
        error=check(r,data['token'],now)
        if error:return error,None
        db.execute("UPDATE addresses SET verified=pending,pending='',digest='',expiry=0,revision=revision+1 WHERE uid=?",(uid,))
        return ('Email address successfully changed' if r['verified'] else 'Email verified'),None
    if data['rev']!=str(r['revision']):return 'This page is out of date. Review the current address.',None
    if action=='cancel':
        db.execute("UPDATE addresses SET pending='',digest='',expiry=0,revision=revision+1 WHERE uid=?",(uid,))
        return 'Pending changes cancelled.',None
    p=r['pending']
    if action=='save':
        p=address(data['email'])
        if not p or p.lower()==r['verified'].lower():return 'Enter a valid new address.',None
    if not p:return 'Add an address first.',None
    if LIVE and now-r['last']<120:return 'Wait two minutes between letters. No changes were made.',None
    token=secrets.token_hex(32) if LIVE else ''
    db.execute('UPDATE addresses SET pending=?,digest=?,expiry=?,last=?,revision=revision+1 WHERE uid=?',
               (p,digest(token) if token else '',now+3600 if token else 0,now if token else r['last'],uid))
    return 'Pending verification',(p,token) if token else None

def change(a,data,env,query):
    user=a['username'].upper()
    ip=gate.addr(env)
    if not gate.permit(ip,'email:'+user):return 'Too many requests. Try again in ten minutes.'
    with security.guard(user):
        if data['action']=='save':
            fresh=gate.account(query,user,ip,True)
            pw=data['current']
            if not fresh or fresh['id']!=a['id'] or fresh['version_tag']!=a['version_tag'] or not re.fullmatch('[!-~]{1,16}',pw) or not gate.match(user,pw,fresh):
                return 'The current password could not be verified.'
        with closing(connect()) as db,db:
            msg,job=update(db,a,data,int(time.time()))
    if job:
        p,token=job
        plain,html=letter.letter(a['username'],gate.ORIGIN+VERIFY+'#'+token)
        result=royal.deliver('verification',digest(token),p,letter.SUBJECT,plain,html)
        syslog.syslog('Royal Post verification - '+result)
        return 'Letter accepted for delivery. Check your inbox.' if result=='accepted' else 'Delivery could not be confirmed. Please try again later.'
    return msg

def route(path,env,a,query,headers,render):
    if path==PREVIEW and (not a or not owner(a)):
        return 404,render(PATH,'Page unavailable','<p>This page is unavailable.</p>')
    if not a and path!=VERIFY:return gate.redirect(headers,'/login/')
    raw=gate.cookie(env,gate.COOKIE)
    def page(title,body):
        return gate.account_page(PATH,title,'<div class="security7">'+body+'</div>',render)
    def start(action,rev=''):
        csrf=gate.csrf(raw,'post:'+action+':'+rev)
        return f'<form class="changes7" method="post" action="{path}"><input type="hidden" name="action" value="{action}"><input type="hidden" name="rev" value="{rev}"><input type="hidden" name="csrf" value="{csrf}">'
    if path==PREVIEW:
        return 200,page('The Royal Post · Letter preview','<p>Owner preview · The seal is inactive. No letter is sent.</p>'+letter.preview(a['username'])[0])
    msg=''
    if env['REQUEST_METHOD']=='POST':
        base={'action','csrf','rev'}
        data=gate.posted(env,base|{'email','current'},(base,base|{'token'}))
        action=data.get('action','')
        fields={'verify':base|{'token'}} if path==VERIFY else {'save':base|{'email','current'},'cancel':base,'resend':base}
        if not a or set(data)!=fields.get(action) or not gate.valid(data['csrf'],raw,'post:'+action+':'+data['rev']):
            return 403,page('Seal unavailable',f'<p>Refresh <a href="{PATH}">Manage Email</a> and try again.</p>')
        msg=change(a,data,env,query)
    if path==VERIFY:
        back=f'<div class="paths7"><a href="{PATH}">Manage Email ›</a></div>'
        if msg:
            ok=msg in ('Email verified','Email address successfully changed')
            detail='Your confirmed address is now on record.' if ok else ('This seal has passed its one-hour limit.' if msg.startswith('Expired') else 'Use the latest letter and sign in to the account that requested it.')
            return 200,page(msg,f'<section class="player7 return7"><h2>{"✓ Royal seal confirmed" if ok else "◇ Seal unavailable"}</h2><p>{detail}</p></section>'+back)
        token='<input type="hidden" name="token" id="royal-token">'
        broken='<section hidden id="broken"><h2 class="gilt">Invalid verification link</h2><p>Open the complete link from your latest letter.</p></section>'
        if not a:
            return 200,render(VERIFY,'Confirm email address',broken+f'<p id="seal">{token}<a href="/login/">Sign in</a> in this tab, then choose Continue verification on your dashboard.</p><script>{SCRIPT}</script>')
        with closing(connect()) as db:r=row(db,a)
        return 200,page('Confirm email address',broken+'<div id="seal">'+card(r)+start('verify')+token+'<p>Confirm only if you requested this address. This will replace any previous address.</p><button class="button">Confirm Email Address</button></form></div>'+back+f'<script>{SCRIPT}</script>')
    with closing(connect()) as db:r=row(db,a)
    rev=str(r['revision'])
    out=(f'<p class="aid7" role="status">{escape(msg)}</p>' if msg else '')+card(r)
    if not LIVE:out+=f'<p class="aid7">{PAUSE}</p>'
    if r['pending']:
        wait=max(0,120+int(r['last'])-int(time.time()))
        disabled=' disabled' if wait or not LIVE else ''
        label='Resend verification' if r['digest'] or not LIVE else 'Send verification'
        out+='<h2 class="gilt">Pending verification</h2><p>Open the newest letter, sign in and confirm the address. Each seal lasts one hour. A new letter invalidates the previous seal.</p>'
        if LIVE and wait:out+=f'<p>Refresh in {wait} seconds to request another letter.</p>'
        out+='<div class="paths7">'+start('resend',rev)+f'<button class="button"{disabled}>{label}</button></form>'+start('cancel',rev)+'<button class="button">Cancel pending changes</button></form></div>'
    title='Change email address' if r['verified'] or r['pending'] else 'Add email address'
    out+=f'<h2 class="gilt">{title}</h2><section class="player7 post7">'+start('save',rev)+'''
<label>Email address<span class="pass7"><input name="email" type="email" autocomplete="email" maxlength="254" required></span></label>
<label>Current password<span class="pass7"><input name="current" type="password" autocomplete="current-password" maxlength="16" required></span></label>
<div class="paths7"><button class="button">'''+('Save and request verification' if LIVE else 'Save pending address')+'</button></div></form></section>'
    if owner(a):out+=f'<div class="paths7"><a href="{PREVIEW}">✉ Preview the verification letter ›</a></div>'
    return 200,page('Manage Email',out)
