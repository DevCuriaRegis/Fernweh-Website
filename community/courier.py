"""One systemd process. Only a definite refusal is safe to retry after DATA."""
import json,os,secrets,time
from contextlib import closing
import post,gate,letter,mailqueue
import realm_config as config, realm_modules as modules
import sqlite3
from pathlib import Path

def prepare(db,r,now):
    uid,kind,to=r['uid'],r['kind'],r['recipient']
    a=db.execute('SELECT * FROM addresses WHERE uid=?',(uid,)).fetchone()
    token=secrets.token_hex(32)
    link=''
    names=[]
    if kind in letter.VERIFY:
        if not a or a['pending']!=to or a['revision']!=r['rev']:return
        db.execute('UPDATE addresses SET digest=?,expiry=? WHERE uid=?',(post.digest(token),now+3600,uid))
        link=gate.ORIGIN+post.VERIFY+'#'+token
    elif kind=='reset':
        if not a or a['verified']!=to or now-r['created']>=1800:return
        db.execute('REPLACE INTO resets VALUES(?,?,?,?)',(uid,post.digest(token),now+1800,r['version']))
        link=gate.ORIGIN+post.RESET+'#'+token
    elif kind=='names':
        for member in json.loads(r['members']):
            if db.execute('SELECT 1 FROM addresses WHERE uid=? AND verified=?',(member,to)).fetchone():
                names.append(member.split(':',2)[1])
        if not names:return
    elif kind=='community':
        if not a or a['verified']!=to:return
        import forum_events
        try:
            names=forum_events.valid(r)
            if not names:return
        except Exception:
            return
        link=gate.ORIGIN+'/forums/alerts/'
    elif kind!='changed' and (not a or a['verified']!=to):return
    return letter.letter(kind,link,names)

def tick(db,cfg):
    now=int(time.time())
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('REPLACE INTO pulse VALUES(1,?)',(now,))
        r=db.execute("""SELECT * FROM mail WHERE state='pending' AND due<=? AND (? OR kind!='community')
          ORDER BY kind IN ('password','changed','reset') DESC,id LIMIT 1""",(now,int(modules.enabled("post")))).fetchone()
        if not r:return 5
        ledger=Path(os.environ["STATE_DIRECTORY"])/"post.db"
        with closing(sqlite3.connect(ledger)) as attempts:
            attempts.execute("CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, stamp INTEGER, accepted INTEGER DEFAULT 0)")
            for window,limit in ((3600,cfg.hourly),(86400,cfg.daily)):
                if attempts.execute("SELECT count(*) FROM attempts WHERE stamp>?",(now-window,)).fetchone()[0]>=limit:
                    return 30
        msg=prepare(db,r,now) if now-r['created']<86400 else None
        if not msg:
            db.execute("UPDATE mail SET state='obsolete',recipient='',members='',version='' WHERE id=?",(r['id'],))
            return 1
        db.execute("UPDATE mail SET state='sending',tries=tries+1 WHERE id=?",(r['id'],))
    kind=r['kind']
    result=post.royal.deliver(kind,f"{r['id']}-{r['created']}-{r['tries']}",r['recipient'],
        letter.name()+' · '+letter.subject(kind),*msg,cfg=cfg)
    now=int(time.time())
    reason={'connection failed':'Connection unavailable','authentication failed':'Authentication unavailable',
            'temporary':'Temporary rejection','permanent':'Rejected by server','credential unavailable':'Authentication unavailable',
            'state unavailable':'Worker error','limit':'Rate limit','accepted':''}.get(result,'Check submission manually')
    state='failed'
    due=now
    if result.startswith('accepted'):state,reason='accepted',''
    elif result=='limit':state,due='pending',now+60
    elif result in ('submission uncertain','duplicate'):state='unknown'
    elif result!='permanent' and r['tries']<3 and reason!='Check submission manually':
        state,due='pending',now+(60,240,600)[r['tries']]
    with db:
        db.execute("""UPDATE mail SET state=?,reason=?,due=?,submitted=?,tries=tries-?,
         recipient=CASE WHEN ? THEN '' ELSE recipient END,members=CASE WHEN ? THEN '' ELSE members END,
         version=CASE WHEN ? THEN '' ELSE version END WHERE id=?""",
         (state,reason,due,now if state=='accepted' else None,int(result=='limit'),*([state in ('accepted','unknown')]*3),r['id']))
    return 2

def main():
    if config.MAIL_ENABLED is False:return
    cfg=post.royal.Settings(name=config.SENDER,reply=config.REPLY,hourly=int(os.getenv('POST_HOURLY','20')),daily=int(os.getenv('POST_DAILY','300')))
    with closing(post.connect()) as db:
        with db:
            db.execute("UPDATE mail SET state='unknown',reason='Check submission manually' WHERE state='sending'")
        clean=0
        collect=0
        deps={'delivery':True}
        while True:
            if time.time()>clean:
                clean=int(time.time())+3600
                with closing(sqlite3.connect(Path(os.environ["STATE_DIRECTORY"])/"post.db")) as ledger,ledger:
                    ledger.execute("CREATE TABLE IF NOT EXISTS attempts(id TEXT PRIMARY KEY, stamp INTEGER, accepted INTEGER DEFAULT 0)")
                    ledger.execute("DELETE FROM attempts WHERE stamp<?",(int(time.time())-2592000,))
                with db:
                    db.execute("DELETE FROM mail WHERE created<?",(int(time.time())-2592000,))
                    db.execute("UPDATE mail SET recipient='',members='',version='' WHERE created<? AND state!='pending'",(int(time.time())-86400,))
                    db.execute("DELETE FROM resets WHERE expiry<=?",(int(time.time()),))
            due=time.time()>=collect
            if due:
                collect=time.time()+90
                from forum_connection import portal_connection
                def catalog(sql):
                    with portal_connection() as conn,conn.cursor() as cur:
                        cur.execute(sql)
                        return cur.fetchall()
                deps.update(modules.table_state(catalog))
            with config.bind(deps):
                if due and modules.enabled('post'):
                    try:
                        import forum_events
                        forum_events.collect(db)
                    except Exception:
                        import syslog
                        syslog.syslog(syslog.LOG_WARNING,'Community notification collection deferred')
                delay=tick(db,cfg)
            time.sleep(delay)

if __name__=='__main__':main()
