"""Participant-only letters, subscription events and delivery eligibility."""
import portraits
from hall import *
from urllib.parse import quote

class Desk:
    def blocked(self,a,b,types=('block',)):
        return self.one('SELECT 1 FROM forum_mutes WHERE ((owner_id=%s AND person=%s) OR (owner_id=%s AND person=%s)) AND kind IN %s',a,b,b,a,types)

    def event(self,uid,kind,ref):
        if uid!=self.uid or kind=='notice':
            self.execute('INSERT IGNORE INTO forum_events(owner_id,kind,ref,sender,created) VALUES(%s,%s,%s,%s,%s)',uid,kind,ref,self.uid,self.now)

    def publish(self,tid,b,pid,quoted=None,announcement=False):
        if not announcement:
            self.execute('UPDATE forum_posts SET badge=%s,rich=%s WHERE id=%s',self.grade if b['id'] in self.mod else 0,int(self.can('format',b)),pid)
            if self.cfg['subscriptions'] and self.pref.get('auto'):self.save_mark('thread',tid)
            self.save_mark('read',tid,pid)
            if quoted:self.event(quoted['owner_id'],'quote',pid)
            if not self.cfg['subscriptions']:return
            self.execute("""INSERT IGNORE INTO forum_events(owner_id,kind,ref,sender,created)
              SELECT owner_id,IF(MAX(kind='thread'),'reply','board'),%s,%s,%s FROM forum_marks WHERE owner_id<>%s AND owner_id<>%s
              AND ((kind='thread' AND ref=%s) OR (kind='board' AND ref=%s)) GROUP BY owner_id""",pid,self.uid,self.now,self.uid,quoted['owner_id'] if quoted else 0,tid,b['id'])
        else:
            self.execute("""INSERT IGNORE INTO forum_events(owner_id,kind,ref,sender,created)
              SELECT owner_id,'announcement',%s,%s,%s FROM forum_people WHERE owner_id<>%s""",pid,self.uid,self.now,self.uid)

    def eligible(self,r,mail=False):
        k,i=r['kind'],r['ref']
        if r['owner_id']!=self.uid or k not in EVENTS:return ''
        if mail and (not self.cfg['email'] or not self.pref.get(k) or r['seen']):return ''
        if k=='notice':return target('notices') if self.one("SELECT 1 FROM forum_penalties WHERE id=%s AND owner_id=%s AND kind!='Staff note'",i,self.uid) else ''
        if self.banned or self.blocked(self.uid,r['sender'],('ignore','block')):return ''
        if k=='message':
            rec=self.one("""SELECT b.id FROM forum_letters l JOIN forum_boxes b ON b.id=l.dialog
                WHERE l.id=%s AND b.owner_id=%s AND b.folder!='deleted' AND l.id>b.cut""",i,self.uid)
            return target('dialog',rec['id']) if rec and self.cfg['courier'] else ''
        p=self.one('SELECT t.id,t.board_id,t.global_news FROM forum_threads t JOIN forum_posts p ON p.thread_id=t.id WHERE '+self.visible+' AND p.id=%s',i)
        if not p or (k=='announcement' and not p['global_news']):return ''
        if self.person.get('joined') and r['created']<self.person['joined']:return ''
        if k in ('reply','board'):
            if not self.cfg['subscriptions'] or not (self.marker('thread',p['id']) if k=='reply' else self.marker('board',p['board_id'])):return ''
        return target('post',i)

    def alerts(self,n):
        if self.write:
            self.execute('UPDATE forum_events SET seen=1 WHERE owner_id=%s AND (%s=0 OR id=%s)',self.uid,n,n)
            return self.go(target('alerts'))
        out=self.button('alerts',0,'Mark all notifications read')+link('settings',0,'Email preferences')
        total=self.one('SELECT COUNT(*) n FROM forum_events WHERE owner_id=%s',self.uid)['n']
        for r in self.rows("""SELECT ev.*,p.hero,p.portrait,p.owner_id author_id,p.official,l.hero letterhero FROM forum_events ev
            LEFT JOIN forum_posts p ON ev.kind IN ('reply','board','quote','announcement') AND ev.ref=p.id
            LEFT JOIN forum_letters l ON ev.kind='message' AND l.id=ev.ref AND l.sender=ev.sender
            WHERE ev.owner_id=%s ORDER BY ev.id DESC LIMIT %s OFFSET %s""",self.uid,self.size,self.offset):
            url=self.eligible(r)
            if not url:continue
            avatar=portraits.author(dict(r,owner_id=r['author_id'])) if r['hero'] else portraits.correspondent(r['letterhero'],r['sender']) if r['letterhero'] else ''
            out+=f'<article>{avatar}<a href="{url}">{EVENTS[r["kind"]]}</a> · {stamp(r["created"])}'+(' · Read' if r['seen'] else self.button('alerts',r['id'],'Mark read'))+'</article>'
        return self.page('Notifications',out+self.pages(total))

    def box(self,n):
        b=self.one("""SELECT b.*,d.subject,d.updated,r.owner_id recipient,r.label recipient_name,r.hero recipient_hero
        FROM forum_boxes b JOIN forum_dialogs d ON d.id=b.id JOIN forum_boxes r ON b.id=r.id AND r.owner_id<>b.owner_id
        WHERE b.id=%s AND b.owner_id=%s AND b.folder!='deleted'"""+(' FOR UPDATE' if self.write else ''),n,self.uid)
        require(b)
        return b

    def send(self,c,to,dialog=None):
        self.require_writer()
        require(self.grade>=self.cfg['message'] and self.cfg['courier'],403)
        require(self.now-self.person['last_pm']>=self.cfg['message_delay'],429,'Please wait before sending another letter.')
        uid=to['owner_id']
        require(uid!=self.uid and not self.blocked(self.uid,uid) and 'Suspend' not in self.restrictions(uid),403,'This recipient is unavailable.')
        body=self.text('body',self.limit)
        if dialog:
            remote=self.one('SELECT folder FROM forum_boxes WHERE id=%s AND owner_id=%s',dialog,uid)
            if remote.get('folder')=='deleted':
                require(self.one("SELECT COUNT(*) n FROM forum_boxes WHERE owner_id=%s AND folder!='deleted'",uid)['n']<self.cfg['inbox'],409,'Mailbox unavailable.')
        if not dialog:
            for who in (uid,self.uid):
                count=self.one("SELECT COUNT(*) n FROM forum_boxes WHERE owner_id=%s AND folder!='deleted'",who)['n']
                require(count<self.cfg['inbox'],409,'A mailbox has reached its conversation limit.')
            dialog=self.execute('INSERT INTO forum_dialogs(subject,updated) VALUES(%s,%s)',self.text('subject',120),self.now)
            for hero in (c,to):
                self.execute("INSERT INTO forum_boxes(id,owner_id,hero,label,folder) VALUES(%s,%s,%s,%s,'inbox')",dialog,hero['owner_id'],hero['guid'],hero['name'])
        else:self.execute('UPDATE forum_dialogs SET updated=%s WHERE id=%s',self.now,dialog)
        mid=self.execute('INSERT INTO forum_letters(dialog,sender,hero,label,body,created) VALUES(%s,%s,%s,%s,%s,%s)',dialog,self.uid,c['guid'],c['name'],body,self.now)
        self.execute('UPDATE forum_boxes SET last_out=%s,seen=%s WHERE id=%s AND owner_id=%s',mid,mid,dialog,self.uid)
        self.execute("UPDATE forum_boxes SET last_in=%s,folder='inbox' WHERE id=%s AND owner_id=%s",mid,dialog,uid)
        self.execute('UPDATE forum_people SET last_pm=%s WHERE owner_id=%s',self.now,self.uid)
        self.event(uid,'message',mid)
        return self.go(target('dialog',dialog))

    def mailbox(self,op,n):
        if op=='unmute':
            require(self.write,405)
            self.execute('DELETE FROM forum_mutes WHERE owner_id=%s AND id=%s',self.uid,n)
            return self.go(target('settings'))
        if op=='mute':
            require(self.write,405)
            if self.data.get('dialog'):
                b=self.box(n)
                uid,label=b['recipient'],b['recipient_name']
            else:
                c=self.hero(n)
                uid,label=c['owner_id'],c['name']
            require(uid!=self.uid,400)
            self.execute('INSERT IGNORE INTO forum_mutes(owner_id,person,kind,label) VALUES(%s,%s,%s,%s)',self.uid,uid,'block' if 'block' in self.data else 'ignore',label)
            return self.go(target('settings'))
        require(self.cfg['courier'],403,'Royal Courier is currently disabled.')
        nav='<nav class="hallnav">'+''.join(f'<a href="/forums/courier/?folder={k}">{k.title()}</a>' for k in ('inbox','sent','archive'))+link('compose',0,'✎ Compose')+link('settings',0,'Blocked members')+'</nav>'
        if op=='courier':
            folder=self.args.get('folder')
            where={'archive':"b.folder='archive'",'sent':"b.last_out>b.cut AND b.folder!='deleted'"}.get(folder,"b.folder='inbox' AND b.last_in>b.cut")
            base=f""" FROM forum_boxes b JOIN forum_dialogs d ON d.id=b.id JOIN forum_boxes r ON r.id=b.id AND r.owner_id<>b.owner_id
                WHERE b.owner_id=%s AND {where}"""
            total=self.one('SELECT COUNT(*) n'+base,self.uid)['n']
            out=''
            for r in self.rows('SELECT b.*,d.subject,d.updated,r.label other,r.hero other_hero,r.owner_id other_owner'+base+' ORDER BY d.updated DESC,b.id DESC LIMIT %s OFFSET %s',self.uid,self.size,self.offset):
                state='✉ Unread' if r['last_in']>r['seen'] else 'Read'
                out+=f'<article>{portraits.correspondent(r["other_hero"],r["other_owner"])}{link("dialog",r["id"],r["subject"])} · {esc(r["other"])}<small>{state} · {stamp(r["updated"])}</small></article>'
            return self.page('The Royal Courier',nav+(out or '<p>No letters here yet.</p>')+self.pages(total))
        if op=='mailreport':
            require(self.write,405)
            r=self.one('SELECT dialog,sender FROM forum_letters WHERE id=%s',n)
            require(r and r['sender']!=self.uid and self.box(r['dialog'])['cut']<n)
            self.report('letter',n)
            return self.go(target('courier'))
        if op=='letter':
            require(self.write,405)
            b=self.box(n)
            kind=self.data.get('set')
            require(kind in ('archive','inbox','read','unread','deleted'),400)
            if kind in ('read','unread'):
                self.execute('UPDATE forum_boxes SET seen=%s WHERE owner_id=%s AND id=%s',b['last_in'] if kind=='read' else b['cut'],self.uid,n)
                if kind=='read':self.execute("UPDATE forum_events e JOIN forum_letters l ON e.ref=l.id SET e.seen=1 WHERE e.kind='message' AND e.owner_id=%s AND l.dialog=%s",self.uid,n)
            else:
                require(kind!='deleted' or self.data.get('confirm')=='1',400,'Confirm removal from your mailbox.')
                self.execute('UPDATE forum_boxes SET folder=%s,cut=%s WHERE owner_id=%s AND id=%s',kind,max(b['last_in'],b['last_out']) if kind=='deleted' else b['cut'],self.uid,n)
            return self.go(target('courier'))
        if op=='compose':
            require(self.current,403,'Select a character to send a letter.')
            require(self.grade>=self.cfg['message'],403)
            if self.write:
                c=self.hero(n)
                require(self.data.get('recipient')==c['name'] and self.data.get('hero')==str(self.current['guid']) and self.data.get('seal')==gate.mac(f"{n}/{c['owner_id']}"),409,'The recipient or your character changed. Reopen the letter.')
                return self.send(self.current,c)
            out='<form method="get" action="/forums/compose/">'+field('q','Find a character',limit=12)+'<button>Search</button></form>'
            q=self.args.get('q','').strip()
            if 2<=len(q)<=12:
                for r in self.rows('SELECT guid,name,race,gender,class,level FROM forum_roster WHERE LOCATE(LOWER(%s),LOWER(name))>0 ORDER BY name LIMIT 20',q):
                    out+='<p>'+portraits.face(r)+link('compose',r['guid'],r['name'])+'</p>'
            if n:
                c=self.hero(n)
                seal=gate.mac(f"{n}/{c['owner_id']}")
                out+=f'<article>From {portraits.face(self.current)}{esc(self.current["name"])} to {portraits.face(c)}{esc(c["name"])}'+self.form('compose',n)+f'<input type="hidden" name="seal" value="{seal}"><input type="hidden" name="hero" value="{self.current["guid"]}"><input type="hidden" name="recipient" value="{esc(c["name"])}">'+field('subject','Subject')+field('body','Letter',limit=self.limit,area=True)+end('Send letter')+'</article>'
            return self.page('Compose a letter',nav+out)
        b=self.box(n)
        if self.write:
            require(b['hero'] in self.heroes,403,'The original sender is no longer available.')
            to=self.hero(b['recipient_hero'])
            require(to['owner_id']==b['recipient'],403,'The recipient is no longer available.')
            return self.send(self.heroes[b['hero']],to,n)
        out=nav+'<article>With '+esc(b['recipient_name'])+self.form('letter',n)
        for label in ['read','unread','archive','inbox']:out+=f'<button name="set" value="{label}">{label.title()}</button>'
        out+=check('confirm','Remove my copy permanently')+'<button name="set" value="deleted">Delete my copy</button></form>'+self.form('mute',n)+'<input type="hidden" name="dialog" value="1"><button name="block" value="1">Block correspondent</button></form></article>'
        base=' FROM forum_letters WHERE dialog=%s AND id>%s'
        total=self.one('SELECT COUNT(*) n'+base,n,b['cut'])['n']
        for m in self.rows('SELECT *'+base+' ORDER BY id DESC LIMIT %s OFFSET %s',n,b['cut'],self.size,self.offset):
            out+=f'<article>{portraits.correspondent(m["hero"],m["sender"])}<b>{esc(m["label"])}</b> · {stamp(m["created"])}<div class="words">{format_post(m["body"])}</div>'
            if m['sender']!=self.uid:out+='<details><summary>Report this letter to staff</summary>'+self.form('mailreport',m['id'])+field('reason','Reason',limit=500)+end('Share only this letter with moderators')+'</details>'
            out+='</article>'
        out+=self.pages(total)
        if b['hero'] in self.heroes:out+=self.form('dialog',n)+field('body','Reply as '+self.heroes[b['hero']]['name'],limit=self.limit,area=True)+end('Reply')
        return self.page(b['subject'],out)
