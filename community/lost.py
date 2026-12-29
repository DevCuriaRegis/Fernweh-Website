import json,re,secrets,time
from contextlib import closing
import gate,post,security,mailqueue

def request_letter(path,data,ip,query):
    to=post.address(data['email'])
    if not to or not post.LIVE or not gate.permit(ip,'lost:'+to.lower()):return
    with closing(post.connect()) as db:
        if path==post.FORGOT:
            user=data['user'].strip().upper()
            if not re.fullmatch('[!-~]{1,16}',user):return
            a=gate.account(query,user,ip)
            if a and post.row(db,a)['verified']==to:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    mailqueue.enqueue(db,post.identity(a),'reset',to,version=a['version_tag'])
        else:
            members=[]
            for uid, in db.execute('SELECT uid FROM addresses WHERE verified=?',(to,)):
                a=gate.account(query,uid.split(':',2)[1],ip)
                if a and post.identity(a)==uid:members.append(uid)
            if members:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    mailqueue.enqueue(db,members[0],'names',to,members=json.dumps(members))

def redeem(data,ip,query,env,headers,verifier):
    invalid='This seal is unavailable. Request a fresh password letter.'
    if not gate.permit(ip,'redeem:'+ip):return 'Too many attempts. Please wait ten minutes.'
    new=data['new']
    if not re.fullmatch('[!-~]{6,16}',new) or new!=data['confirm']:
        return 'Enter matching passwords of 6–16 printable ASCII characters without spaces. Reopen the letter to try again.'
    key=post.digest(data['token'])
    with closing(post.connect()) as db:
        r=db.execute('SELECT * FROM resets WHERE digest=?',(key,)).fetchone()
        if not r:return invalid
        uid=r['uid']
        user=uid.split(':',2)[1]
        with security.guard(user):
            a=gate.account(query,user,ip,True)
            if not a or post.identity(a)!=uid or a['version_tag']!=r['version']:return invalid
            if gate.match(user,new,a):return 'Choose a different password. Reopen the letter to try again.'
            salt,proof=verifier(user,new)
            with db:
                if not db.execute('DELETE FROM resets WHERE digest=? AND expiry>?',(key,int(time.time()))).rowcount:return invalid
            try:
                rows=gate.adapter.change(query,a,user,ip,new,salt,proof,security.device(env))
            finally:
                security.clear(a['id'])
                gate.set_cookie(headers,gate.COOKIE)
            if not rows or rows[0]['changed']!=1:return invalid
            mailqueue.notify(a,'password')
            return 'Your password has changed. Sign in again with your new password.'

def route(path,env,query,headers,render,verifier):
    title={post.FORGOT:'Forgotten Password',post.NAMES:'Forgotten Username',post.RESET:'Choose a new password'}[path]
    pre=gate.cookie(env,gate.PRE)
    def page(body):
        return render(path,title,'<div class="sheet6 gate-account"><div class="security7">'+body+'<div class="paths7"><a href="/login/">Return to Guardian Gate</a></div></div></div>')
    if env['REQUEST_METHOD']=='POST':
        fields={'csrf','email'} if path==post.NAMES else {'csrf','user','email'} if path==post.FORGOT else {'csrf','token','new','confirm'}
        data=gate.posted(env,fields)
        if not gate.valid(data.get('csrf',''),pre,path):return 403,page('<p>Please reopen the form and try again.</p>')
        ip=gate.addr(env)
        if path==post.RESET:
            return 200,page('<p>'+redeem(data,ip,query,env,headers,verifier)+'</p>')
        start=time.monotonic()
        request_letter(path,data,ip,query)
        time.sleep(max(0,.3-(time.monotonic()-start)))
        return 200,page('<p>If the details match an eligible verified account, the Royal Post will send instructions. Check your spam folder before requesting another letter.</p>')
    pre=pre or secrets.token_hex(32)
    gate.set_cookie(headers,gate.PRE,pre,1800)
    out=f'<form class="changes7 player7" action="{path}" method="post"><input type="hidden" name="csrf" value="{gate.csrf(pre,path)}">'
    script=''
    if path==post.RESET:
        out+='<p>Use 6–16 printable ASCII characters without spaces. Capitalization is ignored. This changes both game and website access.</p><input type="hidden" name="token" id="royal-token">'
        for k,label in [('new','New password'),('confirm','Confirm new password')]:
            out+=f'<label>{label}<span class="pass7"><input required type="password" name="{k}" autocomplete="new-password" minlength="6" maxlength="16"></span></label>'
        out='<div id="broken" hidden>Open the complete link in your password letter.</div><div id="seal">'+out
        script='</div><script>'+post.SCRIPT+'</script>'
    else:
        if path==post.FORGOT:out+=f'<label>Account name<span class="pass7"><input name="user" required maxlength="16" autocomplete="username"></span></label><a href="{post.NAMES}">Forgotten username?</a>'
        out+='<label>Verified email address<span class="pass7"><input type="email" name="email" required maxlength="254" autocomplete="email"></span></label>'
    button='Change password' if path==post.RESET else 'Request letter'
    return 200,page(out+'<div class="paths7"><button>'+button+'</button></div></form>'+script)
