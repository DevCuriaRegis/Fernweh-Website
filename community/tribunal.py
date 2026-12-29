import portraits
from hall import *
from datetime import datetime,timezone

class Tribunal:
    def log(self,verb,subject,before,after,reason=None):
        actor=self.current['name'] if self.current else ROLES[self.grade]
        self.execute('INSERT INTO forum_log(actor,alias,verb,subject,stamp,reason,changes) VALUES(%s,%s,%s,%s,%s,%s,%s)',self.uid,actor,verb,str(subject),self.now,reason or self.text('reason'),json.dumps([before,after],default=str,ensure_ascii=False))

    def report(self,kind,n):
        if kind=='letter':require(self.grade>=self.cfg['report'],403)
        self.throttle(True)
        self.execute("INSERT IGNORE INTO forum_cases(kind,ref,reporter,reason,created,stage) VALUES(%s,%s,%s,%s,%s,'Pending')",kind,n,self.uid,self.text('reason'),self.now)

    def reports(self):
        require(self.grade>=2,403)
        options=['Pending','Assigned','Investigating','Resolved','Dismissed']
        stage=self.args.get('stage','Pending')
        require(stage in options)
        out='<nav>'+''.join(f'<a href="?stage={v}">{v}</a>' for v in options)+'</nav>'
        sql=f""" FROM forum_cases c LEFT JOIN forum_posts p ON c.kind='post' AND c.ref=p.id
          LEFT JOIN forum_threads t ON t.id=p.thread_id WHERE c.stage=%s AND ((c.kind='post' AND t.board_id IN {ids(self.mod)}) OR (c.kind='letter' AND %s))"""
        total=self.one('SELECT COUNT(*) n'+sql,stage,int(self.staff))['n']
        for r in self.rows('SELECT c.*'+sql+' ORDER BY c.id DESC LIMIT %s OFFSET %s',stage,int(self.staff),self.size,self.offset):
            out+='<article>'+link('case',r['id'],r['kind'].title()+' report #'+str(r['id']))+' · '+stamp(r['created'])+(' · Assigned to you' if r['handler']==self.uid else '')+'</article>'
        return self.page('Report ledger',out+(self.pages(total) if total else '<p>No reports in this state.</p>'))

    def evidence(self,n):
        r=self.one('SELECT * FROM forum_cases WHERE id=%s'+(' FOR UPDATE' if self.write else ''),n)
        require(r)
        if r['kind']=='post':
            p=self.message(r['ref'])
            require(self.thread(p['thread_id'])['board_id'] in self.mod,403)
            return r,p['owner_id'],json.loads(p['portrait'])['name'],portraits.author(p)+link('post',p['id'],'View reported post')
        require(self.staff,403)
        m=self.one('''SELECT l.sender,l.label,l.body,l.hero FROM forum_letters l JOIN forum_boxes b ON b.id=l.dialog
          WHERE l.id=%s AND b.owner_id=%s AND l.sender<>b.owner_id''',r['ref'],r['reporter'])
        require(m)
        return r,m['sender'],m['label'],portraits.correspondent(m['hero'],m['sender'])+'<div class="words">'+esc(m['body'])+'</div>'

    def case(self,n):
        r,uid,label,evidence=self.evidence(n)
        options=['Assigned','Investigating','Resolved','Dismissed']
        if self.write:
            require(r['stage'] not in ('Resolved','Dismissed'),409)
            stage=self.data.get('stage')
            require(stage in options and (not r['handler'] or r['handler']==self.uid or self.grade>=4),403)
            notes=self.text('reason')
            self.execute('UPDATE forum_cases SET handler=%s,stage=%s,notes=%s WHERE id=%s',self.uid,stage,notes,n)
            self.log('Report',n,r['stage'],stage,notes)
            return self.go(target('reports')+'?stage='+stage)
        out=f'<article>Reported author · {esc(label)}<p>{esc(r["reason"])}</p>{evidence}<p>{esc(r["notes"] or "")}</p>'
        if r['stage'] not in ('Resolved','Dismissed'):out+=self.form('case',n)+pick('stage','Review status',{k:k for k in options})+field('reason','Assignment or resolution notes',limit=500,area=True)+end('Assign to me and update')
        if self.grade>=3:out+=link('discipline',n,'Review author · Tribunal')
        for log in self.rows("SELECT alias,reason,stamp,changes FROM forum_log WHERE verb='Report' AND subject=%s ORDER BY id DESC LIMIT 30",str(n)):
            out+='<p>'+esc(log['alias'])+' · '+stamp(log['stamp'])+' · '+esc(log['changes'])+'<br>'+esc(log['reason'])+'</p>'
        return self.page('Report #'+str(n),out+'</article>')

    def lower(self,uid):
        require(uid and uid!=self.uid and uid!=post.OWNER_ID,403,'Protected identity.')
        r=self.one('SELECT * FROM forum_people WHERE owner_id=%s'+(' FOR UPDATE' if self.write else ''),uid)
        require(authorized(uid,r)<self.grade,403,'Outside your authority.')
        return r

    def discipline(self,n):
        require(self.staff,403)
        if n:
            _,uid,label,_=self.evidence(n)
            url=target('discipline',n)
            hidden=''
        else:
            name=(self.data if self.write else self.args).get('name','').strip()
            c=self.one('SELECT * FROM forum_roster WHERE name=%s',name)
            require(c and c['name'].casefold()==name.casefold())
            uid,label=c['owner_id'],c['name']
            url=target('discipline')+'?name='+quote(label)
            seal=gate.mac('case/'+str(uid)+'/'+label)
            if self.write:require(self.data.get('seal')==seal,409)
            hidden=f'<input type="hidden" name="name" value="{esc(label)}"><input type="hidden" name="seal" value="{seal}">'
        self.lower(uid)
        choices=['Warning','Restrict','Suspend','Staff note']
        if self.write:
            kind=self.data.get('kind')
            require(kind in choices,400)
            until=self.data.get('until','')
            expiry=int(datetime.fromisoformat(until).replace(tzinfo=timezone.utc).timestamp()) if until else 0
            require((not expiry or expiry>self.now) and (kind!='Restrict' or expiry),400,'Choose a future expiration for a restriction.')
            if kind=='Suspend' and not expiry:require(self.grade>=4 and self.data.get('confirm')=='1',403,'Permanent suspension requires a community manager and confirmation.')
            reason=self.text('reason')
            key=self.execute('INSERT INTO forum_penalties(owner_id,actor,label,kind,reason,created,until_at) VALUES(%s,%s,%s,%s,%s,%s,%s)',uid,self.uid,label,kind,reason,self.now,expiry)
            if kind!='Staff note':self.event(uid,'notice',key)
            self.log(kind,label,None,dict(record=key,until=expiry),reason if kind!='Staff note' else 'Confidential note recorded')
            return self.go(url)
        out=self.form('discipline',n)+hidden+pick('kind','Action',{x:x for x in choices})+'<label>Expires in UTC<input type="datetime-local" name="until"></label>'+check('confirm','Confirm permanent suspension if no expiry')+end('Record action',True)
        return self.page('Tribunal · '+label,out+self.record(uid,True))

    def record(self,uid,staff=False):
        out=''
        for r in self.rows('SELECT * FROM forum_penalties WHERE owner_id=%s'+('' if staff else " AND kind!='Staff note'")+' ORDER BY id DESC LIMIT 100',uid):
            status='Revoked' if r['revoked'] else ('Expired' if r['until_at']<=self.now else 'Until '+stamp(r['until_at'])) if r['until_at'] else 'On record'
            out+=f'<article><b>{r["kind"]}</b> · {status} · {stamp(r["created"])}<p>{esc(r["reason"])}</p>'
            if r['appeal']:out+='<p>Appeal · '+esc(r['appeal'])+'</p><p>'+esc(r['verdict'] or 'Awaiting review')+'</p>'
            if not r['revoked'] and r['kind']!='Staff note':
                if staff:out+=link('review',r['id'],'Review or revoke')
                elif not r['appeal']:out+=self.form('appeal',r['id'])+field('appeal','Your appeal',limit=1500,area=True)+end('Submit appeal')
            out+='</article>'
        return out or '<p>No disciplinary notices.</p>'

    def review(self,n):
        require(self.staff,403)
        r=self.one("SELECT * FROM forum_penalties WHERE id=%s AND kind!='Staff note' AND revoked=0"+(' FOR UPDATE' if self.write else ''),n)
        require(r)
        self.lower(r['owner_id'])
        if self.write:
            revoke=self.data.get('revoke')=='1'
            require(revoke or (r['appeal'] and not r['verdict']),400)
            verdict=self.text('reason')
            self.execute('UPDATE forum_penalties SET revoked=%s,verdict=%s WHERE id=%s',self.now if revoke else 0,verdict,n)
            self.execute("UPDATE forum_events SET seen=0,batch=0,created=%s WHERE kind='notice' AND ref=%s",self.now,n)
            self.log('Appeal decision',n,r['kind'],'Revoked' if revoke else 'Upheld',verdict)
            return self.go(target('tribunal'))
        out='<article>'+esc(r['label'])+' · '+r['kind']+'<p>'+esc(r['reason'])+'</p><p>'+esc(r['appeal'] or '')+'</p>'+self.form('review',n)+check('revoke','Revoke action')+end('Record decision',True)+'</article>'
        return self.page('Review action',out)

    def tribunal(self):
        require(self.grade>=2,403)
        out='<nav>'+link('reports',0,'Review reports')+'</nav>'
        if self.staff:
            out+='<form method="get" action="/forums/discipline/">'+field('name','Find account by character',limit=12)+'<button>Disciplinary history</button></form><h2>Pending appeals</h2>'
            for r in self.rows("SELECT id,label FROM forum_penalties WHERE appeal IS NOT NULL AND verdict IS NULL AND revoked=0 ORDER BY id LIMIT 100"):
                out+='<p>'+link('review',r['id'],r['label'])+'</p>'
        if self.admin:out+=link('audit',0,'Audit trail')
        return self.page('The Royal Tribunal',out)

    def modthread(self,n):
        t=self.thread(n)
        b=self.board(t['board_id'])
        require(b['id'] in self.mod and not t['merged'],403)
        dest={i:self.boards[i]['label'] for i in self.mod if self.same_scope(b,self.boards[i])}
        choices={'rename':'Rename','locked':'Unlock' if t['locked'] else 'Lock','pinned':'Unpin' if t['pinned'] else 'Pin','hidden':'Restore' if t['hidden'] else 'Hide','move':'Move','merge':'Merge into thread ID','split':'Split selected post IDs'}
        if self.grade>=4 and b['id'] in self.public:choices['global_news']='Remove announcement' if t['global_news'] else 'Announce globally'
        if t['global_news']:require(self.grade>=4,403)
        if not self.write:
            out='<article>'+link('thread',n,'Thread #'+str(n)+' · '+t['title'])+self.form('manage',n)+pick('verb','Action',choices)+field('title','Title for rename or split',t['title'],128)+pick('board','Move or split destination',dest,b['id'])+field('other','Merge into thread number',required=False)+field('posts','Post numbers to split, separated by commas',limit=500,required=False)+check('confirm','Confirm hide, move, merge, split or announcement')+end('Apply change',True)+'</article>'
            return self.page('Manage discussion',out)
        verb=self.data.get('verb')
        require(verb in choices,403)
        if verb in ('hidden','merge','split','move','global_news'):require(self.data.get('confirm')=='1',400,'Confirm this action first.')
        after=None
        if verb in ('locked','pinned','hidden','global_news'):
            after=1-t[verb]
            self.execute(f'UPDATE forum_threads SET {verb}=%s WHERE id=%s',after,n)
            if verb=='global_news' and after:
                require(not t['hidden'],400)
                first=self.one('SELECT MIN(id) id FROM forum_posts WHERE thread_id=%s AND hidden=0',n)['id']
                self.publish(n,b,first,announcement=True)
        if verb=='rename':
            after=self.text('title',self.cfg['title_length'])
            self.execute('UPDATE forum_threads SET title=%s WHERE id=%s',after,n)
        redirect=n
        if verb in ('move','split'):
            to=self.integer('board',1)
            require(to in dest,403)
            after=to
            if verb=='move':self.execute('UPDATE forum_threads SET board_id=%s WHERE id=%s',to,n)
            else:
                picks=tuple(set(number(v.strip()) for v in self.text('posts').split(',')))
                first=self.one('SELECT MIN(id) id FROM forum_posts WHERE thread_id=%s',n)['id']
                require(first not in picks and self.one('SELECT COUNT(*) n FROM forum_posts WHERE id IN %s AND thread_id=%s AND hidden=0',picks,n)['n']==len(picks),400,'Select visible replies from this thread.')
                redirect=self.execute('INSERT INTO forum_threads(board_id,title,locked,hidden) VALUES(%s,%s,%s,%s)',to,self.text('title',self.cfg['title_length']),t['locked'],t['hidden'])
                self.execute('UPDATE forum_posts SET thread_id=%s WHERE id IN %s AND thread_id=%s',redirect,picks,n)
                after=[redirect,picks]
        if verb=='merge':
            other=self.thread(self.integer('other',1))
            require(other['id']!=n and other['board_id']==b['id'] and not other['merged'] and not (other['hidden'] or t['hidden'] or t['global_news']),400,'Choose a different visible discussion on this board.')
            require(self.one('SELECT thread_id FROM forum_posts WHERE thread_id IN %s ORDER BY id LIMIT 1',(n,other['id']))['thread_id']==other['id'],400,'Merge the newer discussion into the older one to preserve the opening post.')
            redirect=after=other['id']
            self.execute('UPDATE forum_posts SET thread_id=%s WHERE thread_id=%s',redirect,n)
            self.execute('UPDATE forum_threads SET merged=%s,global_news=0 WHERE id=%s',redirect,n)
            self.execute('UPDATE forum_threads SET merged=%s WHERE merged=%s',redirect,n)
            self.execute("INSERT IGNORE INTO forum_marks SELECT owner_id,kind,%s,marker FROM forum_marks WHERE ref=%s AND kind IN ('thread','bookmark')",redirect,n)
            self.execute("DELETE FROM forum_marks WHERE ref=%s AND kind IN ('thread','bookmark')",n)
        self.log(verb,n,t,after)
        return self.go(target('thread',redirect))

    def same_scope(self,b,c):
        return all(b[k]==c[k] for k in ('private','official','readonly_mode')) and all(b['policy_full'][k]==c['policy_full'][k] for k in ('view','read'))

    def modpost(self,n):
        p=self.message(n)
        t=self.thread(p['thread_id'])
        require(t['board_id'] in self.mod and (not t['global_news'] or self.grade>=4),403)
        if p['owner_id']!=self.uid:self.lower(p['owner_id'])
        first=self.one('SELECT MIN(id) original FROM forum_posts WHERE thread_id=%s',p['thread_id'])['original']
        if not self.write:
            out=self.form('moderate',n)+field('body','Post text',p['body'],self.limit,True)+field('reason','Public edit notice or reason for removal',limit=500)
            if first!=n:out+=check('toggle','Confirm restore' if p['hidden'] else 'Confirm soft deletion')
            return self.page('Moderate post',out+end('Apply moderation'))
        if self.data.get('toggle'):
            require(first!=n,400)
            self.execute('UPDATE forum_posts SET hidden=1-hidden WHERE id=%s',n)
            self.log('Visibility',n,p['hidden'],1-p['hidden'])
        else:
            body=self.text('body',self.limit)
            self.execute('UPDATE forum_posts SET body=%s,edited=%s,mod_edit=%s WHERE id=%s',body,self.now,self.text('reason'),n)
            self.log('Moderator edit',n,post.digest(p['body']),post.digest(body))
        return self.go(target('post',n))

from urllib.parse import quote
