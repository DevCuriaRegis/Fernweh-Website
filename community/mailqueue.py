import time,sqlite3,syslog
from contextlib import closing
import gate,security,letter

def migrate(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS mail(
      id INTEGER PRIMARY KEY, uid TEXT, kind TEXT, recipient TEXT, created INTEGER,
      due INTEGER, state TEXT DEFAULT 'pending', tries INTEGER DEFAULT 0,
      reason TEXT DEFAULT '', rev INTEGER, version TEXT, submitted INTEGER,
      members TEXT DEFAULT '');
    CREATE INDEX IF NOT EXISTS mail_ready ON mail(state,due);
    CREATE INDEX IF NOT EXISTS mail_owner ON mail(uid,created);
    CREATE TABLE IF NOT EXISTS resets(uid TEXT PRIMARY KEY, digest TEXT UNIQUE, expiry INTEGER, version TEXT);
    CREATE TABLE IF NOT EXISTS alerts(uid TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS pulse(id INTEGER PRIMARY KEY, stamp INTEGER);
    CREATE INDEX IF NOT EXISTS verified_mail ON addresses(verified);
    """)

def enqueue(db,uid,kind,to,rev=0,version='',members=''):
    now=int(time.time())
    if not to:return False
    if kind in (*letter.VERIFY,'reset','names','login','alert'):
        interval=120 if kind in letter.VERIFY else 600
        n,last=db.execute('SELECT count(*),max(created) FROM mail WHERE recipient=? COLLATE NOCASE AND created>? AND kind=?',(to,now-3600,kind)).fetchone()
        if n>=6 or (last and now-last<interval):return False
    if kind in ('names','reset'):
        db.execute("UPDATE mail SET state='obsolete',recipient='',members='',version='' WHERE uid=? AND kind=? AND state IN ('pending','failed')",(uid,kind))
    db.execute('INSERT INTO mail(uid,kind,recipient,created,due,rev,version,members) VALUES(?,?,?,?,?,?,?,?)',
               (uid,kind,to,now,now,rev,version,members))
    return True

def notify(a,kind):
    try:
        _notify(a,kind)
    except sqlite3.Error:
        syslog.syslog(syslog.LOG_ERR,'Royal Post notification storage unavailable')

def _notify(a,kind):
    import post
    if not post.LIVE:return
    with closing(post.connect()) as db,db:
        db.execute('BEGIN IMMEDIATE')
        uid=post.identity(a)
        if kind=='login' and not db.execute('SELECT 1 FROM alerts WHERE uid=?',(uid,)).fetchone():return
        if kind=='password':
            db.execute("UPDATE mail SET state='obsolete',recipient='',version='' WHERE uid=? AND kind='reset' AND state='pending'",(uid,))
            db.execute('DELETE FROM resets WHERE uid=?',(uid,))
            db.execute("UPDATE addresses SET pending='',digest='',expiry=0,revision=revision+1 WHERE uid=? AND pending<>''",(uid,))
        enqueue(db,uid,kind,post.row(db,a)['verified'])

def history(db,uid=None):
    out='<p>Times in UTC. SMTP acceptance means the outgoing server accepted the letter. Inbox delivery is unconfirmed.</p>'
    sql='SELECT id,kind,state,created,reason,tries,due FROM mail'
    rows=db.execute(sql+(' WHERE uid=?' if uid else '')+' ORDER BY id DESC LIMIT '+('12' if uid else '100'),(uid,) if uid else ())
    for r in rows:
        out+=record(r)
    return out

def record(r):
    state={'accepted':'SMTP accepted','sending':'Submitting','pending':'Queued','failed':'Failed','obsolete':'Superseded or expired','unknown':'Submission uncertain'}[r['state']]
    return f'<p class="event7">{letter.SEALS[r["kind"]][0]} · {state} · {r["reason"]}<br><small>{security.stamp(r["created"])} · Attempts {r["tries"]}</small></p>'

def admin(db,form):
    now=int(time.time())
    pulse=db.execute('SELECT stamp FROM pulse WHERE id=1').fetchone()
    live='🟢 Worker online' if pulse and now-pulse[0]<100 else '🔴 Worker unavailable'
    out=f'<h2 class="gilt">Royal Postmaster</h2><p>{live}</p>'
    for state,count in db.execute('SELECT state,count(*) FROM mail GROUP BY state'):
        out+=f' · {state} {count}'
    for days in (1,7):
        n=db.execute('SELECT count(*) FROM mail WHERE submitted>?',(now-days*86400,)).fetchone()[0]
        out+=f'<p>SMTP accepted in {days*24} hours · {n}</p>'
    out+='<h2 class="gilt">Pending and failed letters</h2>'
    for r in db.execute("SELECT * FROM mail WHERE state IN ('failed','pending','unknown','sending') ORDER BY id DESC LIMIT 100"):
        out+=record(r)
        if r['state']=='failed' and eligible(r,now):
            out+=form('retry',str(r['id']))+'<button>Retry this letter</button></form>'
    out+='<h2 class="gilt">Recent correspondence</h2>'+history(db)
    out+='<h2 class="gilt">Sample letters · inactive seals</h2>'
    for kind,(title,_,_) in letter.SEALS.items():
        out+=f'<details><summary>{title}</summary>'+letter.preview(kind)[0]+'</details>'
    return out

def eligible(r,now):
    return r['reason'] in ('Connection unavailable','Temporary rejection','Authentication unavailable','Worker error') and r['tries']<7 and now-r['created']<(1800 if r['kind']=='reset' else 86400)
