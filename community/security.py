"""Account security for the single, threaded Guardian Gate worker."""
from datetime import datetime,timezone
from html import escape as e
from pathlib import Path
from threading import RLock
import os,time,re,secrets,hmac
import gate,sheet

PATH='/account/security/'
HISTORY='/account/characters/history/'
NOTICE='__Host-fernweh-changed'
DAYS=max(1,min(365,int(os.getenv('FERNWEH_SECURITY_DAYS','30'))))
SCRIPT=Path(__file__).with_name('security.js').read_text()
LOCKS=[RLock() for _ in range(64)]
NEXT_PURGE=0
ACTIONS={'login':('Website login','Successful'),'failed':('Website login','Failed'),
 'password':('Password changed','Successful'),'denied':('Password change','Declined'),
 'logout':('Website session','Signed out'),'remote':('Another website session','Revoked'),
 'others':('Other website sessions','Revoked'),'all':('All website sessions','Revoked')}

def guard(user):
    return LOCKS[hash(user.upper())%len(LOCKS)]

def device(env):
    ua=env.get('HTTP_USER_AGENT','')[:512]
    browser=next((name for key,name in [('Edg/','Microsoft Edge'),('EdgiOS','Microsoft Edge'),('EdgA','Microsoft Edge'),('OPR/','Opera'),('Firefox/','Firefox'),('FxiOS','Firefox'),('Chrome/','Chrome'),('CriOS','Chrome'),('Safari/','Safari')] if key in ua),'Unknown browser')
    system=next((name for key,name in [('iPhone','iPhone'),('iPad','iPad'),('Android','Android'),('Windows','Windows'),('CrOS','ChromeOS'),('Macintosh','macOS'),('Linux','Linux')] if key in ua),'Unknown OS')
    return browser+' — '+system

def trim(query):
    global NEXT_PURGE
    now=time.monotonic()
    if now<NEXT_PURGE:return
    NEXT_PURGE=now+3600
    try:query('CALL security_trim(%s)',(DAYS,))
    except Exception:NEXT_PURGE=now+60

def event(query,uid,kind,env):
    query('CALL security_event(%s,%s,%s)',(uid,kind,device(env)))

def stamp(seconds):
    return datetime.fromtimestamp(seconds,timezone.utc).strftime('%d %b %Y · %H:%M:%S')

def snapshot(uid,tag):
    now=time.monotonic()
    with gate.mutex:
        for k,r in list(gate.sessions.items()):
            if now-r[3]>=gate.ABSOLUTE or now-r[4]>=gate.IDLE :
                gate.sessions.pop(k,None)
        return {k:r for k,r in gate.sessions.items() if r[0]==uid and r[2]==tag}

def clear(uid,keep=None):
    with gate.mutex:
        for k,r in list(gate.sessions.items()):
            if r[0]==uid and k!=keep:gate.sessions.pop(k,None)

def notice(env,headers):
    value=gate.cookie(env,NOTICE)
    if value:
        gate.set_cookie(headers,NOTICE)
        if hmac.compare_digest(value,gate.mac('changed')):
            return 'Your password has been changed successfully. Please log in again using your new password.'
    return ''

def update(a,env,data,query,headers,verifier):
    user=a['username'].upper()
    ip=gate.addr(env)
    if not gate.permit(ip,'change:'+user):return 429,'Too many attempts. Please wait ten minutes.'
    old,new=data['current'],data['new']
    if new!=data['confirm']:return 400,'The new passwords do not match.'
    if not re.fullmatch('[!-~]{6,16}',new):return 400,'Use 6–16 English letters, digits or printable ASCII symbols without spaces.'
    if new.upper()==old.upper():return 400,'Choose a different password. Capitalization alone does not change it.'
    salt,proof=verifier(user,new)
    fresh=gate.account(query,user,ip,True)
    if (not fresh or fresh['id']!=a['id'] or fresh['version_tag']!=a['version_tag']
            or not re.fullmatch('[!-~]{1,16}',old) or not gate.match(user,old,fresh)):
        event(query,a['id'],'denied',env)
        return 403,'The current password could not be verified.'
    try:
        rows=gate.adapter.change(query,fresh,user,ip,new,salt,proof,device(env))
    except Exception:
        # A lost reply after the database write is not evidence of a failed change.
        clear(a['id'])
        gate.set_cookie(headers,gate.COOKIE)
        return 503,'The result could not be confirmed. Sign in again or contact support.'
    if not rows or rows[0]['changed']!=1:return 409,'The account changed during this request. Please sign in again.'
    clear(a['id'])
    gate.set_cookie(headers,gate.COOKIE)
    import mailqueue
    mailqueue.notify(a,"password")
    gate.set_cookie(headers,NOTICE,gate.mac('changed'),120)
    return gate.redirect(headers,'/login/')

def route(env,a,query,headers,render,verifier):
    raw=gate.cookie(env,gate.COOKIE)
    key=gate.mac(raw)
    with guard(a['username']):
        live=snapshot(a['id'],gate.mac(a['version_tag']))
        if key not in live:return gate.redirect(headers,'/login/')
        status,msg=200,''
        if env['REQUEST_METHOD']=='POST':
            data=gate.posted(env,{'csrf','action','current','new','confirm','username'},({'action','csrf'},{'action','csrf','confirm'}))
            action=data.get('action','')
            if not gate.valid(data.get('csrf',''),raw,'security:'+action):
                return 403,gate.account_page(PATH,'Account Security','<p>Refresh Account Security and try again.</p>',render)
            if action=='password':
                if data.get('username')!=a['username']:return 403,gate.account_page(PATH,'Account Security','<p>Check the account name.</p>',render)
                status,msg=update(a,env,data,query,headers,verifier)
                if status==303:return status,msg
                if status==503:return status,render(PATH,'Account Security','<p>'+msg+'</p>')
            else:
                if action in ('others','all'):
                    if data.get('confirm')!='yes':
                        return 400,gate.account_page(PATH,'Account Security','<p>Confirm which website sessions to sign out.</p>',render)
                    clear(a['id'],key if action=='others' else None)
                    kind=action
                else:
                    target=next((k for k,r in live.items() if action=='end-'+r[7]),None)
                    if not target:return 409,gate.account_page(PATH,'Account Security','<p>This session is no longer available.</p>',render)
                    gate.revoke(target)
                    kind='logout' if target==key else 'remote'
                event(query,a['id'],kind,env)
                if kind in ('logout','all'):
                    gate.set_cookie(headers,gate.COOKIE)
                    return gate.redirect(headers,'/login/')
                return gate.redirect(headers,PATH+'#sessions')
        events=query('CALL security_recent(%s,%s)',(a['id'],DAYS))
        return status,view(a,raw,key,live,events,render,msg)

def view(a,raw,key,live,events,render,msg):
    def heading(title,icon):
        return f'<h2 class="gilt"><img class="sigil" alt="" src="/armory/_icons/{icon}.png">{title}</h2>'
    def form(action):
        token=gate.csrf(raw,'security:'+action)
        return f'<form method="post" action="{PATH}"><input type="hidden" name="action" value="{action}"><input type="hidden" name="csrf" value="{token}">'
    def last(kind):
        return next((stamp(r['recorded']) for r in events if r['kind']==kind),'No retained record')
    out='<div class="security7"><p>Protect your account, review recent activity and manage your access to Fernweh Realms.</p><p>All times are UTC.</p>'
    out+=heading('Security Overview','inv_shield_03')
    overview=[('Account name',e(a['username'])),('Status','Active'),('Created',a['created'].strftime('%d %B %Y') if a['created'] else '—'),('Last website login',last('login')),('This session',e(live[key][6])),('Active website sessions',len(live)),('Last website password change',last('password'))]
    out+='<div class="ledger">'+''.join(sheet.row(k,v) for k,v in overview)+'</div>'
    out+=heading('Change Password','inv_shield_06')
    out+='<p>This changes your game and website password and signs out every website session. Existing game connections and reconnects may continue.</p>'
    out+='<p id="rules">Use 6–16 characters. English letters, numbers and printable ASCII symbols are allowed. No spaces. The game ignores capitalization. Use a unique password.</p>'
    if msg:out+='<p role="alert">'+e(msg)+'</p>'
    out+='<section class="player7 changes7">'+form('password')+f'<input type="hidden" name="username" autocomplete="username" value="{e(a["username"])}">'
    for k,label in [('current','Current Password'),('new','New Password'),('confirm','Confirm New Password')]:
        ac='current-password' if k=='current' else 'new-password'
        out+=f'<label for="pass-{k}">{label}</label><div class="pass7"><input id="pass-{k}" name="{k}" required type="password" autocomplete="{ac}" aria-describedby="rules" spellcheck="false" autocapitalize="none"><button type="button" hidden aria-controls="pass-{k}" aria-label="Show {label.lower()}">Show</button></div>'
    out+='<div class="paths7"><button>Change Password</button><a href="/account/dashboard/">Cancel</a></div></form></section>'
    out+='<section id="sessions">'+heading('Active Website Sessions','inv_shield_01')+'<p>Browser and system names are estimates. These controls affect website access only.</p>'
    for k,r in sorted(live.items(),key=lambda item:item[0]!=key):
        current=k==key
        out+='<div class="player7"><strong>'+e(r[6])+(' · Current session' if current else '')+'</strong>'
        out+=sheet.row('Started',stamp(r[5]))+sheet.row('Last activity',stamp(r[5]+r[4]-r[3]))
        out+=form('end-'+r[7])+('<button>Sign out this session</button>' if current else '<button>Sign out session</button>')+'</form></div>'
    for action,title in [('others','Sign out other sessions'),('all','Sign out all website sessions')]:
        if action=='others' and len(live)<2:continue
        out+=f'<details><summary>{title}</summary>'+form(action)+'<label><input type="checkbox" name="confirm" value="yes" required> '+('Keep only this session.' if action=='others' else 'Include this session and require a new login.')+'</label><button>Confirm sign-out</button></form></details>'
    out+='</section>'+heading('Recent Login History','inv_scroll_02')+f'<p>Up to 20 website events from the last {DAYS} days. Earlier activity was not collected.</p>'
    if not events:out+='<p>No recent activity recorded.</p>'
    for r in events[:20]:
        title,result=ACTIONS[r['kind']]
        out+='<div class="event7">'+sheet.row(title,result)+'<small>'+stamp(r['recorded'])+' · '+e(r['device'])+'</small></div>'
    return gate.account_page(PATH,'Account Security',out+'</div>',render).replace('</body>',f'<script>{SCRIPT}</script></body>')
