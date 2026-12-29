"""Shared forum authorization, personal settings and community views."""
import portraits
from forums import ROOT,link,target,stamp,esc,require,format_post,number,Stop,TITLE,DELAY,LIMIT
from contextlib import closing
import json,time,re,post,gate,hashlib
ROLES=['Guest','Registered Member','Board Moderator','Global Moderator','Community Manager','Administrator','Owner']
TITLES={0:'Traveler',10:'Adventurer',50:'Explorer',100:'Veteran',250:'Champion',500:'Hero',1000:'Legend',2500:'Loremaster',5000:'Chronicler',10000:'Immortal'}
BOUNDS={'cooldown':(DELAY,1,3600),'minimum':(1,1,500),'length':(LIMIT,200,12000),'title_length':(120,5,128),'signature_length':(250,10,1000),'posts':(15,5,50),'threads':(15,5,50),'results':(15,5,50),'inbox':(100,5,2000),'message_delay':(20,1,3600),'mail_delay':(1800,300,86400)}
RIGHTS={'view':0,'read':0,'create':1,'reply':1,'edit':1,'format':1,'report':1,'moderate':2}
SWITCHES={'verified':False,'acknowledge':False,'signatures':True,'courier':True,'email':True,'profiles':True,'subscriptions':True,'members_only':False,'titles_enabled':True}
DEFAULT=dict(name=TITLE,description='',rules='',titles=TITLES,message=1,administration=5,**SWITCHES,**RIGHTS,**{k:v[0] for k,v in BOUNDS.items()})
EVENTS={'message':'Private correspondence','reply':'Discussion reply','quote':'Quoted post','board':'Board update','announcement':'Community announcement','notice':'Tribunal notice'}
def ids(values):return '('+(','.join(str(int(k)) for k in values) or '0')+')'
def check(name,label,on=False):
    return f'<label><input type="checkbox" name="{name}" value="1" {"checked" if on else ""}> {esc(label)}</label>'
def field(key,label,value='',limit=120,area=False,required=True):
    attrs=f'name="{key}" maxlength="{limit}"'+(' required' if required else '')
    val=esc(str(value or ''))
    entry=f'<textarea {attrs} rows="4">{val}</textarea>' if area else f'<input {attrs} value="{val}">'
    return f'<label>{esc(label)} {entry}</label>'
def pick(key,label,values,value=''):
    return f'<label>{esc(label)} <select name="{key}">'+''.join(f'<option value="{esc(str(k))}" {"selected" if str(k)==str(value) else ""}>{esc(str(v))}</option>' for k,v in values.items())+'</select></label>'
def end(label,reason=False):
    return (field('reason','Reason',limit=500) if reason else '')+f'<button>{esc(label)}</button></form>'
def title(s):return s.replace('_',' ').title()
def ruleshash(cfg):return hashlib.sha256(cfg['rules'].encode()).hexdigest()
def authorized(uid,row):
    return 6 if uid and uid==post.OWNER_ID else row.get('grade',1) if uid else 0

class Hall:
    def execute(self,sql,*args):
        self.cur.execute(sql,args)
        return self.cur.lastrowid

    def text(self,key,limit=500,required=True):
        v=self.data.get(key,'')
        require((v or not required) and len(v)<=limit and '\x00' not in v,400,'Check the required fields and lengths.')
        return v

    def integer(self,key,lo=0,hi=2147483647):
        s=self.data.get(key,'')
        require(re.fullmatch(r'\d{1,15}',s) and lo<=int(s)<=hi,400,'Check the numeric fields.')
        return int(s)

    def setup(self,a):
        self.account=a
        self.now=int(time.time())
        self.cfg={**DEFAULT,**json.loads(self.one('SELECT prefs FROM forum_config WHERE id=1')['prefs'])}
        if self.write:
            self.execute('INSERT INTO forum_people(owner_id,joined,active_at) VALUES(%s,%s,%s) ON DUPLICATE KEY UPDATE joined=COALESCE(joined,VALUES(joined)),active_at=VALUES(active_at)',self.uid,self.now,self.now)
        self.person=self.one('SELECT * FROM forum_people WHERE owner_id=%s',self.uid) if self.uid else {}
        self.grade=authorized(self.uid,self.person)
        if self.grade==6 and a:require(post.owner(a),403)
        if self.write and self.grade>=2:
            # Serialize authorization changes with staff actions.
            self.one('SELECT id FROM forum_config WHERE id=1 FOR UPDATE')
        self.pref=json.loads(self.person.get('prefs') or '{}')
        self.staff=self.grade>=3
        self.admin=self.grade>=self.cfg['administration']
        self.penalties=self.restrictions(self.uid)
        self.banned='Suspend' in self.penalties
        self.limited=self.banned or 'Restrict' in self.penalties
        self.sections=self.rows('SELECT * FROM forum_sections ORDER BY sort_key,id')
        self.allboards={r['id']:r for r in self.rows("""SELECT b.*,s.label section,s.private secret,s.archived removed FROM forum_boards b JOIN forum_sections s ON b.section_id=s.id ORDER BY s.sort_key,s.id,b.sort_key,b.id""")}
        self.boards={}
        self.public=[]
        self.mod=[]
        self.readable=[]
        for n,b in self.allboards.items():
            b['rules']=json.loads(b['policy'] or '{}')
            b['policy_full']={k:b['rules'].get(k,self.cfg[k]) for k in RIGHTS}
            b['private']=max(b['private'],b['secret'])
            b['archived']=max(b['archived'],b['removed'])
        for n,b in self.allboards.items():
            parent=b['parent_id']
            seen={n}
            while parent:
                if parent in seen or parent not in self.allboards:
                    b['archived']=1
                    break
                seen.add(parent)
                p=self.allboards[parent]
                for k in ('private','archived','official','readonly_mode'):b[k]=max(b[k],p[k])
                for k in ('view','read'):b['policy_full'][k]=max(b['policy_full'][k],p['policy_full'][k])
                parent=p['parent_id']
            if b['archived']:continue
            if not b['private'] and not max(b['policy_full']['view'],b['policy_full']['read']):self.public.append(n)
            if b['private'] and not self.staff:continue
            if not self.can('view',b):continue
            self.boards[n]=b
            if self.can('read',b):
                self.readable.append(n)
                if self.can('moderate',b):self.mod.append(n)
        self.scope='t.board_id IN '+ids(self.readable)
        self.visible=self.scope+' AND t.hidden=0 AND p.hidden=0'
        self.allowed=self.scope+' AND (t.hidden=0 OR t.board_id IN '+ids(self.mod)+') AND (p.hidden=0 OR t.board_id IN '+ids(self.mod)+')'
        self.published='t.board_id IN '+ids(self.public)+' AND t.hidden=0 AND p.hidden=0'
        self.countable='t.board_id IN '+ids(i for i in self.public if self.boards.get(i,{}).get('counted'))+' AND t.hidden=0 AND p.hidden=0'
        self.muted={m['person'] for m in self.rows("SELECT person FROM forum_mutes WHERE owner_id=%s AND kind='ignore'",self.uid)} if self.uid else set()
        self.limit=self.cfg['length']
        self.size=self.cfg['posts' if self.path.startswith(('/forums/thread/','/forums/post/','/forums/dialog/')) else 'results' if self.path=='/forums/search/' else 'threads']

    def restrictions(self,uid):
        if not uid or uid==post.OWNER_ID:return set()
        return {r['kind'] for r in self.rows("SELECT kind FROM forum_penalties WHERE owner_id=%s AND revoked=0 AND (until_at=0 OR until_at>UNIX_TIMESTAMP()) AND kind IN ('Suspend','Restrict')",uid)}

    def can(self,k,b):
        grade=1 if self.grade==2 and self.person.get('board')!=b['id'] else self.grade
        if k in ('create','reply','edit') and b['readonly_mode'] and grade<max(2,b['policy_full']['moderate']):return False
        if k=='create' and b['official'] and grade<max(2,b['policy_full']['moderate']):return False
        return grade>=b['policy_full'][k]

    def require_writer(self):
        require(self.uid and not self.limited,403,'Posting privileges are restricted. See Tribunal notices.')
        if self.cfg['verified']:
            with closing(post.connect()) as db:require(post.row(db,self.account)['verified'],403,'Verify your address through the Royal Post first.')
        if self.cfg['acknowledge']:require(self.person.get('acknowledged')==ruleshash(self.cfg),403,'Read and acknowledge the Community Rules before posting.')

    def navigate(self,op,n):
        if self.write and op in ('role','roles','admin','structure','configuration','titles','audit','manage','moderate','review','case','discipline'):
            require(not self.limited,403)
        if self.banned and op not in ('notices','appeal','rules','settings'):return self.go(target('notices'))
        if not self.uid and self.cfg['members_only'] and op!='rules':return self.go('/login/')
        if op=='rules':
            if self.write:
                require(self.cfg['acknowledge'] and self.data.get('revision')==ruleshash(self.cfg),409)
                self.execute('UPDATE forum_people SET acknowledged=%s WHERE owner_id=%s',ruleshash(self.cfg),self.uid)
                return self.go(ROOT)
            out='<article class="words">'+esc(self.cfg['rules'] or 'No community rules have been published.')+'</article>'
            import realm_config
            extra=realm_config.get('guidance')
            if extra:out+='<p>'+esc(extra)+'</p>'
            if self.uid and self.cfg['acknowledge']:
                out+=self.form('rules')+f'<input type="hidden" name="revision" value="{ruleshash(self.cfg)}">'+end('Acknowledge current rules')
            return self.page('Community Rules',out)
        if op=='dispatch' and not self.write:return self.dispatch()
        if op=='member' and not self.write:return self.community(n)
        if op in ('board','new'):require(n in self.readable)
        if op=='thread' and not self.write:
            t=self.thread(n)
            if t.get('merged'):return self.go(target('thread',t['merged']))
        if op in ('courier','compose','dialog','letter','mute','unmute','mailreport','alerts','settings','shelf','watch','mark','unread','first','notices','appeal','tribunal','reports','case','discipline','review','moderate','manage','admin','structure','roles','audit','titles','configuration'):
            if not self.uid:return self.go('/login/')
            return self.extra(op,n)
        return None

    def navextra(self):
        tabs=[('dispatch','Royal Dispatch'),('rules','Rules')]
        council=[]
        if self.uid:
            tabs.extend([('unread','Unread'),('shelf','Bookmarks & subscriptions')])
            if self.cfg['courier']:tabs.append(('courier','Royal Courier'))
            tabs.extend([('alerts','Notifications'),('settings','Preferences')])
            council.append(('notices','Tribunal notices'))
            if self.grade>=2:council.append(('tribunal','Tribunal'))
            if self.admin:council.append(('admin','Administration'))
        captions={'rules':'Community Rules','unread':'Unread discussions','shelf':'Bookmarks'}
        out='<div class="command-strip"><nav class="hallnav commands" aria-label="Community">'
        for key,label in tabs:
            if key in captions:
                out+=(f'<a href="{target(key)}"><span class="narrow-only">{esc(label)}</span>'
                      f'<span class="wide-only">{captions[key]}</span></a>')
            else:out+=link(key,0,label)
        if council:
            links=''.join(link(k,0,v) for k,v in council)
            if len(council)>1:
                out+=('<details class="council"><summary>Staff</summary><div>'+links+'</div></details>'
                      +''.join(f'<a class="narrow-only" href="{target(k)}">{v}</a>' for k,v in council))
            else:out+=links
        out+='</nav>'
        if self.path in (ROOT,target('unread')):out+=self.tools('all',0)
        out+='</div>'
        if self.limited:out+='<p role="alert">Forum access restricted. '+link('notices',0,'Review or appeal')+'</p>'
        if self.uid and self.cfg['acknowledge'] and self.person.get('acknowledged')!=ruleshash(self.cfg):out+='<p>'+link('rules',0,'Acknowledge the community rules to post')+'</p>'
        return out

    def feed(self,dispatch=False,hero=None):
        where=self.published
        params=[]
        form=''
        if dispatch:
            where+=' AND (p.official=1 OR (t.global_news=1 AND p.id=(SELECT MIN(id) FROM forum_posts WHERE thread_id=t.id)))'
            form='<form method="get">'
            for key,label,opts,col in [('board','Board',{i:self.boards[i]['label'] for i in self.public if i in self.boards},'t.board_id'),('role','Staff role',dict(enumerate(ROLES[2:],2)),'p.badge')]:
                choice=self.args.get(key,'')
                if choice.isdigit() and len(choice)<10 and int(choice) in opts:
                    where+=' AND '+col+'=%s'
                    params.append(int(choice))
                form+=pick(key,label,{'':'All',**opts},choice)
            stream=self.args.get('stream','')
            if stream=='news':where+=' AND t.global_news=1'
            if stream=='team':where+=' AND p.official=1 AND t.global_news=0'
            form+=pick('stream','Dispatches',{'':'All','news':'Global announcements','team':'Staff discussions'},stream)+'<button>Filter</button></form>'
        elif hero:
            where+=' AND p.hero=%s AND p.owner_id=%s'
            params.extend([hero['guid'],hero['owner_id']])
        sql=' FROM forum_posts p JOIN forum_threads t ON t.id=p.thread_id WHERE '+where
        total=self.one('SELECT COUNT(*) n'+sql,*params)['n']
        rows=self.rows('SELECT p.*,t.title,t.board_id'+sql+' ORDER BY p.id DESC LIMIT %s OFFSET %s',*params,self.size,self.offset)
        for p in rows:
            label=portraits.author(p,'mini')+esc(json.loads(p['portrait'])['name'])
            role=ROLES[p['badge']] if p['badge'] else ''
            form+=f'<article>{link("post",p["id"],p["title"])} · {esc(self.allboards[p["board_id"]]["label"])}<small>{label} · {role} · {stamp(p["created"])}</small>'
            if p['owner_id'] not in self.muted or p['official']:form+='<p>'+esc(p['body'][:260])+'</p>'
            form+='</article>'
        return form+self.pages(total) if rows else form+'<p>No public posts to show.</p>'

    def dispatch(self):return self.page('The Royal Dispatch',self.feed(True))

    def standing(self,c):
        info=self.one('SELECT * FROM forum_people WHERE owner_id=%s',c['owner_id'])
        count=self.one('SELECT COUNT(*) n FROM forum_posts p JOIN forum_threads t ON t.id=p.thread_id WHERE '+self.countable+' AND p.owner_id=%s AND p.hero=%s',c['owner_id'],c['guid'])['n']
        label=max(((int(k),v) for k,v in self.cfg['titles'].items() if count>=int(k)),default=(0,''))[1] if self.cfg['titles_enabled'] else ''
        signature=''
        if self.cfg['signatures'] and not info.get('signature_off') and not self.pref.get('hide'):
            r=self.one('SELECT signature FROM forum_profiles WHERE owner_id=%s AND hero=%s AND visible=1',c['owner_id'],c['guid'])
            if r and r['signature']:signature='<footer class="signature">'+format_post(r['signature'])+'</footer>'
        return f'<small>{esc(label)} · {count} posts</small>',signature,info

    def hero(self,n):
        c=self.one('SELECT f.*,g.guildid FROM forum_roster f LEFT JOIN sheet_guild g ON f.guid=g.guid WHERE f.guid=%s',n)
        require(c)
        return c

    def community(self,n):
        require(self.cfg['profiles'])
        c=self.hero(n)
        label,sig,info=self.standing(c)
        role=authorized(c['owner_id'],info)
        badge=f'<strong class="badge">♛ {ROLES[role]}</strong>' if role>=2 else ''
        joined=time.strftime('%b %Y',time.gmtime(info['joined'])) if info.get('joined') else 'Not recorded'
        out='<article>'+self.profile(c,staff=role>=2)+badge+label+'Forum member since '+joined+sig
        if self.uid and self.cfg['courier']:
            out+='<nav>'+link('compose',n,'Write a letter')+self.button('mute',n,'Ignore posts')+self.form('mute',n)+'<button name="block" value="1">Block mail</button></form></nav>'
        return self.page(c['name'],out+'</article><h2>Public posts</h2>'+self.feed(hero=c))

    def settings(self):
        pref=self.pref
        c=self.current
        sig=self.one('SELECT * FROM forum_profiles WHERE owner_id=%s AND hero=%s',self.uid,c['guid']) if c else {}
        preview=''
        import realm_modules
        delivery=realm_modules.enabled('post') and self.cfg['email']
        length=self.cfg['signature_length']
        if self.write:
            pref={k:True for k in [*EVENTS,'auto','hide','digest'] if self.data.get(k)=='1'}
            if not delivery:
                pref.update({k:True for k in [*EVENTS,'digest'] if self.pref.get(k)})
            if c and not self.limited and self.cfg['signatures'] and not self.person['signature_off']:
                require(str(c['guid'])==self.data.get('hero'),409)
                sig=dict(signature=self.text('signature',length,False),visible=int('visible' in self.data))
                if self.data.get('preview'):preview='<article>'+format_post(sig['signature'])+'</article>'
                else:
                    if sig['signature'] and sig['signature']!=self.one('SELECT signature FROM forum_profiles WHERE owner_id=%s AND hero=%s',self.uid,c['guid']).get('signature'):self.require_writer()
                    self.execute('INSERT INTO forum_profiles VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE signature=VALUES(signature),visible=VALUES(visible)',self.uid,c['guid'],sig['signature'],sig['visible'])
            if not preview:
                key=post.digest(post.identity(self.account)) if any(k in pref for k in EVENTS) else None
                for kind in EVENTS:
                    if kind not in self.pref or kind not in pref:
                        self.execute('UPDATE forum_events SET batch=-1 WHERE owner_id=%s AND kind=%s AND batch>=0',self.uid,kind)
                self.execute('UPDATE forum_people SET prefs=%s,mail_key=%s WHERE owner_id=%s',json.dumps(pref),key,self.uid)
                return self.go(target('settings')+'?saved=1')
        out=('<p>Preferences saved.</p>' if self.args.get('saved') else '')+preview+self.form('settings')
        if c and not self.limited and self.cfg['signatures'] and not self.person.get('signature_off'):
            out+=f'<input type="hidden" name="hero" value="{c["guid"]}">'+field('signature','Signature for '+c['name'],sig.get('signature'),length,True,False)+check('visible','Show signature',sig.get('visible',1))+'<button name="preview" value="1">Preview signature</button>'
        out+=check('auto','Subscribe after posting',pref.get('auto'))+check('hide','Hide signatures',pref.get('hide'))
        if delivery:
            out+='<fieldset><legend>Royal Post · verified address required</legend><p>Clear a box to unsubscribe. Email contains a link to your notifications.</p>'
            for k,v in {**EVENTS,'digest':'Batch into a daily digest'}.items():out+=check(k,v,pref.get(k))
            out+='</fieldset>'
        else:out+='<p>Community email is paused. Saved choices will be retained.</p>'
        out+=end('Save preferences')+'<h2>Ignored and blocked</h2>'
        for m in self.rows('SELECT * FROM forum_mutes WHERE owner_id=%s',self.uid):
            out+='<article>'+esc(m['label'])+' · '+m['kind']+self.button('unmute',m['id'],'Remove')+'</article>'
        return self.page('Community preferences',out)

    def marker(self,kind,n):
        return self.one('SELECT marker FROM forum_marks WHERE owner_id=%s AND kind=%s AND ref=%s',self.uid,kind,n).get('marker',0)

    def save_mark(self,kind,n,value=1):
        self.execute('INSERT INTO forum_marks VALUES(%s,%s,%s,%s) ON DUPLICATE KEY UPDATE marker=GREATEST(marker,VALUES(marker))',self.uid,kind,n,value)

    def unread(self,t):
        if not self.uid:return {}
        marker=max(self.marker('all',0),self.marker('readboard',t['board_id']),self.marker('read',t['id']))
        return self.one('SELECT MIN(id) first_id,COUNT(*) amount FROM forum_posts WHERE thread_id=%s AND id>%s AND hidden=0',t['id'],marker)

    def tools(self,kind,n):
        if not self.uid:return ''
        out='<nav>'
        if kind=='thread':out+=self.button('watch',n,'Remove bookmark' if self.marker('bookmark',n) else 'Bookmark')
        if kind!='all' and self.cfg['subscriptions']:
            out+=self.form('watch',n)+f'<button name="kind" value="{kind}">{"Unsubscribe" if self.marker(kind,n) else "Subscribe"}</button></form>'
        return out+self.form('mark',n)+f'<button name="kind" value="{kind}">Mark {kind} read</button></form></nav>'

    def library(self,op,n):
        if op in ('watch','mark'):
            require(self.write,405)
            k=self.data.get('kind','bookmark')
            require(k in ('thread','board','bookmark','all'),400)
            url=ROOT
            if k=='board':
                require(n in self.readable)
                url=target('board',n)
            elif k!='all':
                self.thread(n)
                url=target('thread',n)
            if op=='watch':
                require(k!='all' and (self.cfg['subscriptions'] or k=='bookmark'),403)
                if self.marker(k,n):self.execute('DELETE FROM forum_marks WHERE owner_id=%s AND kind=%s AND ref=%s',self.uid,k,n)
                else:self.save_mark(k,n)
            else:
                require(k in ('all','board','thread'),400)
                self.save_mark({'all':'all','board':'readboard','thread':'read'}[k],n if k!='all' else 0,self.one('SELECT COALESCE(MAX(id),0) n FROM forum_posts')['n'])
            return self.go(url)
        if op=='first':
            first=self.unread(self.thread(n)).get('first_id')
            return self.go(target('post',first) if first else target('thread',n))
        if op=='unread':
            sql=f""" FROM forum_threads t JOIN forum_posts p ON p.thread_id=t.id
             LEFT JOIN forum_marks m ON m.owner_id=%s AND m.kind='read' AND m.ref=t.id
             LEFT JOIN forum_marks b ON b.owner_id=%s AND b.kind='readboard' AND b.ref=t.board_id
             WHERE {self.visible} AND p.id>GREATEST(COALESCE(m.marker,0),COALESCE(b.marker,0),%s)"""
            params=(self.uid,self.uid,self.marker('all',0))
            total=self.one('SELECT COUNT(DISTINCT t.id) n'+sql,*params)['n']
            out=''
            for t in self.rows('SELECT t.id,t.title,MIN(p.id) first_id,MAX(p.id) newest'+sql+' GROUP BY t.id,t.title ORDER BY newest DESC LIMIT %s OFFSET %s',*params,self.size,self.offset):
                out+='<article>'+link('post',t['first_id'],t['title'])+' · '+link('post',t['newest'],'Latest post')+'</article>'
            return self.page('Unread discussions',out+(self.pages(total) if total else '<p>All caught up.</p>'))
        out=''
        for r in self.rows("SELECT * FROM forum_marks WHERE owner_id=%s AND kind IN ('bookmark','thread','board') ORDER BY kind,ref DESC",self.uid):
            k,i=r['kind'],r['ref']
            if k=='board':
                if i not in self.readable:continue
                label=self.boards[i]['label']
            else:
                t=self.one('SELECT title FROM forum_threads t WHERE '+self.scope+' AND t.hidden=0 AND t.id=%s',i)
                if not t:continue
                label=t['title']
            out+='<article>'+k.title()+' · '+link('board' if k=='board' else 'thread',i,label)+self.form('watch',i)+f'<button name="kind" value="{k}">Remove</button></form></article>'
        return self.page('Bookmarks and subscriptions',out or '<p>Bookmark a discussion or subscribe to a board to keep it here.</p>')
