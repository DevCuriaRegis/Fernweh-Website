"""Filter web and email notifications with the same policy as the forum."""
import portraits
import time,json,syslog
from contextlib import closing
import forums,gate,post,mailqueue
from forum_connection import portal_connection

def reader(cur,uid=0):
    f=forums.Forum()
    f.cur=cur
    f.uid=uid
    f.write=False
    f.path=forums.ROOT
    f.setup(None)
    return f

def navigation_context(page,path,a):
    """Return the signed-in forum reader separately from the public homepage policy."""
    member=None
    label='Alerts'
    if not a and path!='/':return page,member,label
    try:
        with portal_connection() as db,db.cursor() as cur:
            if a:
                member=reader(cur,a['id'])
                events=member.rows('SELECT * FROM forum_events WHERE owner_id=%s AND seen=0 ORDER BY id DESC LIMIT 20',member.uid)
                if any(member.eligible(r) for r in events):label='✉ New alerts'
            if path=='/' and not reader(cur).cfg['members_only']:
                banner='<a class="community-gateway" href="/forums/latest/">Latest Discussions</a>'
                page=page.replace('</aside>',banner+'</aside>',1)
    except Exception:syslog.syslog(syslog.LOG_WARNING,'Forum navigation unavailable')
    return page,member,label

def valid(r):
    from collections import Counter
    from hall import EVENTS
    uid=int(r['uid'].split(':',1)[0])
    with portal_connection() as db,db.cursor() as cur:
        f=reader(cur,uid)
        if f.person.get('mail_key')!=post.digest(r['uid']):return False
        events=f.rows('SELECT * FROM forum_events WHERE owner_id=%s AND batch=%s AND seen=0 LIMIT 80',uid,r['rev'])
        counts=Counter(EVENTS[x['kind']] for x in events if f.eligible(x,True))
        return [f'{label} × {count}' for label,count in sorted(counts.items())]

def collect(db):
    now=int(time.time())
    with portal_connection() as conn,conn.cursor() as cur:
        conn.begin()
        cur.execute('SELECT prefs FROM forum_config WHERE id=1')
        cooldown=int(json.loads(cur.fetchone()['prefs']).get('mail_delay',1800))
        cur.execute("""SELECT p.owner_id,p.prefs,p.mail_key,p.last_mail,MIN(e.created) oldest FROM forum_people p
          JOIN forum_events e ON p.owner_id=e.owner_id AND e.batch=0 AND e.seen=0
          WHERE p.mail_key IS NOT NULL AND e.created<=%s AND e.created>%s AND p.last_mail+300<=UNIX_TIMESTAMP()
          GROUP BY p.owner_id,p.prefs,p.mail_key,p.last_mail
          HAVING IF(COALESCE(JSON_VALUE(p.prefs,'$.digest'),0)=1,
            GREATEST(p.last_mail,oldest)+86400<=UNIX_TIMESTAMP(),p.last_mail+%s<=UNIX_TIMESTAMP())
          ORDER BY p.last_mail,oldest LIMIT 24""",(now-90,now-172800,cooldown))
        for u in cur.fetchall():
            uid=u['owner_id']
            f=reader(cur,uid)
            delay=86400 if f.pref.get('digest') else f.cfg['mail_delay']
            if now-u['last_mail']<delay or (f.pref.get('digest') and now-u['oldest']<86400):continue
            events=f.rows('SELECT * FROM forum_events WHERE owner_id=%s AND batch=0 AND seen=0 AND created>%s ORDER BY id LIMIT 80',uid,now-172800)
            if not events:continue
            key=events[-1]['id']
            good=any(f.eligible(r,True) for r in events)
            addr=next((r for r in db.execute('SELECT uid,verified FROM addresses WHERE uid LIKE ?',(str(uid)+':%',)) if post.digest(r['uid'])==u['mail_key'] and r['verified']),None)
            if good and addr:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    if not db.execute("SELECT 1 FROM mail WHERE kind='community' AND uid=? AND rev=?",(addr['uid'],key)).fetchone():
                        mailqueue.enqueue(db,addr['uid'],'community',addr['verified'],rev=key)
                f.execute('UPDATE forum_people SET last_mail=%s WHERE owner_id=%s',now,uid)
            f.execute('UPDATE forum_events SET batch=%s WHERE owner_id=%s AND batch=0 AND id IN %s',key,uid,tuple(x['id'] for x in events))
        conn.commit()
