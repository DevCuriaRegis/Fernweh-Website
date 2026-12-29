import portraits
from hall import *

class Chambers:
    def dashboard(self):
        gallery='<a href="/account/portraits/">Royal Portrait Gallery</a>' if self.grade==6 else ''
        nav=gallery+'<nav class="hallnav">'+''.join(link(k,0,v) for k,v in [('structure','Boards and categories'),('configuration','Settings and permissions'),('roles','Staff and signatures'),('titles','Participation titles'),('tribunal','Tribunal'),('audit','Audit history')])+'</nav>'
        stats=self.one('SELECT COUNT(*) members,SUM(active_at>UNIX_TIMESTAMP()-604800) active,SUM(joined>UNIX_TIMESTAMP()-604800) growth FROM forum_people')
        stats.update(self.one('SELECT COUNT(DISTINCT t.id) discussions,COUNT(*) posts FROM forum_posts p JOIN forum_threads t ON t.id=p.thread_id WHERE '+self.published))
        stats['reports']=self.one("SELECT COUNT(*) n FROM forum_cases WHERE stage IN ('Pending','Assigned','Investigating')")['n']
        stats['restrictions']=self.one("SELECT COUNT(*) n FROM forum_penalties WHERE revoked=0 AND (until_at=0 OR until_at>UNIX_TIMESTAMP()) AND kind IN ('Restrict','Suspend')")['n']
        out=nav+'<h2>Community ledger</h2><article>'+''.join(f'<p>{title(k)} · {v or 0}</p>' for k,v in stats.items())+'<small>Active and growth cover seven days of recorded participation.</small></article>'
        return self.page('Royal Administration',out+self.audit(8))

    def audit(self,limit):
        out='<h2>Staff activity</h2>'
        for r in self.rows('SELECT * FROM forum_log ORDER BY id DESC LIMIT %s OFFSET %s',limit,self.offset):
            out+=f'<details><summary>{stamp(r["stamp"])} · {esc(r["alias"])} · {esc(r["verb"])} · {esc(r["subject"])}</summary><p>{esc(r["reason"])}</p><pre>{esc(r["changes"])}</pre></details>'
        return out

    def configure(self,op):
        cfg=self.cfg
        data=self.data
        changes={}
        out=self.form(op)
        if op=='titles':
            v='\n'.join(f'{n} {label}' for n,label in cfg['titles'].items())
            out+=field('levels','One threshold and title per line',v,2000,True)
            if self.write:
                tiers={}
                for line in self.text('levels',2000).splitlines():
                    match=re.fullmatch(r'([0-9]{1,8}) ([A-Za-z][A-Za-z -]{0,31})',line.strip())
                    require(match and not re.search('staff|admin|moderat|manager|owner|official|developer|tribunal|gamemaster|game master',match[2],re.I),400,'Choose a cosmetic title without staff designations.')
                    tiers[int(match[1])]=match[2]
                require(0 in tiers,400,'Include a title for zero posts.')
                changes['titles']=dict(sorted(tiers.items()))
        else:
            for k,limit in [('name',80),('description',600),('rules',6000)]:
                out+=field(k,title(k),cfg[k],limit,k!='name',k=='name')
                if self.write:changes[k]=self.text(k,limit,k=='name')
            out+='<fieldset><legend>Features and requirements</legend>'
            for k in SWITCHES:
                label={'verified':'Require verified email to post','members_only':'Require login to browse','acknowledge':'Require acknowledgment of published rules','email':'Allow optional email notifications'}.get(k,title(k))
                out+=check(k,label,cfg[k])
                if self.write:changes[k]=k in data
            out+='</fieldset><fieldset><legend>Limits · delays in seconds</legend>'
            for k,(_,lo,hi) in BOUNDS.items():
                out+=f'<label>{title(k)}<input name="{k}" type="number" min="{lo}" max="{hi}" value="{cfg[k]}" required></label>'
                if self.write:changes[k]=self.integer(k,lo,hi)
            out+='</fieldset><fieldset><legend>Minimum roles · board moderators only within assignment</legend>'
            for k,minimum in {**RIGHTS,'message':1,'administration':5}.items():
                if k=='administration' and self.grade<6:continue
                out+=pick(k,title(k),{i:ROLES[i] for i in range(minimum,7)},cfg[k])
                if self.write:changes[k]=self.integer(k,minimum,6)
            out+='</fieldset>'
        if self.write:
            require(changes.get('minimum',0)<=changes.get('length',0),400)
            require(not changes.get('acknowledge') or changes['rules'],400,'Publish rules before requiring acknowledgment.')
            before={k:cfg[k] for k in changes if cfg[k]!=changes[k]}
            self.execute('UPDATE forum_config SET prefs=%s WHERE id=1',json.dumps({**cfg,**changes}))
            self.log(op,'Community',before,{k:changes[k] for k in before})
            return self.go(target('admin'))
        return self.page('Participation titles' if op=='titles' else 'Community settings',out+end('Save changes',True))

    def structure(self,n):
        kind=(self.data if self.write else self.args).get('type','')
        if not kind:
            out='<nav><a href="?type=section">Add category</a><a href="?type=board">Add board</a></nav>'
            for s in self.sections:
                out+=f'<h2><a href="/forums/structure/{s["id"]}/?type=section">{esc(s["label"])}</a>{" · Hidden" if s["archived"] else ""}</h2>'
                for k,b in self.allboards.items():
                    if b['section_id']==s['id']:out+=f'<p><a href="/forums/structure/{k}/?type=board">{esc(b["label"])}</a>{" · Archived" if b["archived"] else ""}</p>'
            return self.page('Board registry',out)
        require(kind in ('board','section'),400)
        table='forum_'+kind+'s'
        old=self.one('SELECT * FROM '+table+' WHERE id=%s',n) if n else {}
        require(old or not n)
        out=self.form('structure',n)+f'<input type="hidden" name="type" value="{kind}">'+field('label','Name',old.get('label'),100)+field('sort','Display order',str(old.get('sort_key',10)),9)+check('private','Staff only',old.get('private'))+check('archived','Archive and hide',old.get('archived'))
        if kind=='board':
            out+=field('summary','Description',old.get('summary'),500,True,False)
            out+=pick('section','Category',{s['id']:s['label'] for s in self.sections},old.get('section_id'))+pick('parent','Parent board',{0:'Top level',**{i:r['label'] for i,r in self.allboards.items() if i!=n}},old.get('parent_id'))
            out+=check('official','Staff announcements',old.get('official'))+check('counted','Count toward titles',old.get('counted',1))+check('readonly_mode','Read only',old.get('readonly_mode'))
            policy=json.loads(old.get('policy') or '{}')
            for k,lo in RIGHTS.items():out+=pick(k,title(k),{'':'Use global setting',**{i:ROLES[i] for i in range(lo,7)}},policy.get(k,''))
        if not self.write:
            return self.page('Edit '+kind,out+check('confirm','Confirm visibility and access changes, including existing discussions')+end('Save '+kind,True))
        require(self.data.get('confirm')=='1',400,'Confirm the access changes.')
        changes=dict(label=self.text('label',100),sort_key=self.integer('sort'),private=int('private' in self.data),archived=int('archived' in self.data))
        if kind=='board':
            parent=self.integer('parent')
            trail={n}
            j=parent
            while j:
                require(j in self.allboards and j not in trail,400,'Invalid board hierarchy.')
                trail.add(j)
                j=self.allboards[j]['parent_id']
            section=self.integer('section',1)
            require(any(s['id']==section for s in self.sections),400)
            rules={k:self.integer(k,lo,6) for k,lo in RIGHTS.items() if self.data.get(k)}
            changes.update(parent_id=parent or None,section_id=section,summary=self.text('summary',500,False),policy=json.dumps(rules),**{k:int(k in self.data) for k in ('official','readonly_mode','counted')})
        if not n:
            n=self.one('SELECT COALESCE(MAX(id),0)+1 n FROM '+table)['n']
            changes['id']=n
            self.execute('INSERT INTO '+table+' ('+','.join(changes)+') VALUES ('+','.join(['%s']*len(changes))+')',*changes.values())
        else:self.execute('UPDATE '+table+' SET '+','.join(k+'=%s' for k in changes)+' WHERE id=%s',*changes.values(),n)
        self.log('Structure',kind+' '+str(n),old,changes)
        return self.go(target('structure'))

    def roles(self,n):
        if not n:
            out='<form method="get">'+field('q','Find by character',limit=12)+'<button>Find</button></form>'
            q=self.args.get('q','')
            if q:
                for c in self.rows('SELECT guid,name,race,gender,class,level FROM forum_roster WHERE name=%s LIMIT 1',q):out+=portraits.face(c)+link('roles',c['guid'],c['name'])
            out+='<h2>Assigned staff</h2>'
            for r in self.rows('SELECT p.grade,p.board,MIN(f.guid) hero FROM forum_people p JOIN forum_roster f ON p.owner_id=f.owner_id WHERE p.grade>1 GROUP BY p.owner_id,p.grade,p.board'):
                c=self.hero(r['hero'])
                out+='<p>'+portraits.face(c,staff=True)+link('roles',r['hero'],c['name'])+' · '+ROLES[r['grade']]+'</p>'
            return self.page('Staff and signatures',out)
        c=self.hero(n)
        uid=c['owner_id']
        old=self.lower(uid)
        seal=gate.mac('role/'+str(n)+'/'+str(uid))
        if self.write:
            require(self.data.get('seal')==seal and self.data.get('confirm')=='1',409,'Confirm role assignment.')
            grade=self.integer('grade',1,self.grade-1)
            board=self.integer('board') if grade==2 else 0
            require(grade!=2 or board in self.readable,400,'Choose an accessible board.')
            disabled=int('disable' in self.data)
            self.execute('INSERT INTO forum_people(owner_id,grade,board,signature_off) VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE grade=VALUES(grade),board=VALUES(board),signature_off=VALUES(signature_off)',uid,grade,board,disabled)
            self.log('Assignment',c['name'],[old.get(k) for k in ('grade','board','signature_off')],[grade,board,disabled])
            return self.go(target('roles'))
        out=self.form('roles',n)+f'<input type="hidden" name="seal" value="{seal}">'+pick('grade','Role',{i:ROLES[i] for i in range(1,self.grade)},old.get('grade',1))+pick('board','Moderator scope',{0:'None',**{i:b['label'] for i,b in self.boards.items()}},old.get('board'))+check('disable','Disable signature',old.get('signature_off'))+check('confirm','Confirm account-wide change')+end('Apply role and signature settings',True)
        return self.page('Assignment · '+c['name'],out)
