"""Native community discussions. Each request uses a portal transaction."""
import portraits
from html import escape as esc
from pathlib import Path
import json,os,re,time
from urllib.parse import quote,parse_qsl
import gate,post,security,sheet

ROOT='/forums/'
TITLE=os.getenv('FORUM_TITLE','Community Forums')
SIZE=15
LIMIT=min(12000,max(200,int(os.getenv('FORUM_LENGTH','6000'))))
DELAY=max(1,int(os.getenv('FORUM_COOLDOWN','20')))
SCRIPT=Path(__file__).with_suffix('.js').read_text()
TAGS={'b':'strong','i':'em','u':'u','quote':'blockquote','code':'pre','list':'ul','li':'li','url':'a'}
MARK=re.compile(r'\[(/?)(b|i|u|quote|code|list|li|url)(?:=([^\]\s]{1,512}))?\]',re.I)
LINK=re.compile(r"https://(?:[a-zA-Z0-9-]+\.)+[a-zA-Z]{2,63}(?:[/?#][^\s<>\\\"']*)?")
FACES={':)':'🙂',':D':'😄',';)':'😉',':(':'🙁'}

def format_post(text):
    stack=[]
    out=[]
    def literal(s):
        s=esc(s)
        if 'code' not in stack:
            for k,v in FACES.items():s=s.replace(k,v)
        if 'code' not in stack and 'url' not in stack and '[' in s:
            import library
            s=library.refs(s)
        out.append(s)
    pos=0
    for match in MARK.finditer(text):
        literal(text[pos:match.start()])
        pos=match.end()
        closing,key,url=match.groups()
        key=key.lower()
        if closing and stack and stack[-1]==key and not url:
            out.append('</'+TAGS[stack.pop()]+'>')
        elif closing or 'code' in stack or len(stack)>=10 or (key=='li' and stack[-1:]!=['list']):
            literal(match[0])
        elif key=='url' and LINK.fullmatch(url or '') and key not in stack:
            out.append(f'<a rel="nofollow noopener noreferrer ugc" href="{esc(url)}">')
            stack.append(key)
        elif key!='url' and not url:
            stack.append(key)
            out.append('<'+TAGS[key]+'>')
        else:literal(match[0])
    literal(text[pos:])
    return ''.join(out)+''.join('</'+TAGS[k]+'>' for k in reversed(stack))

def stamp(t):
    import realm_config
    return realm_config.stamp(t)

def target(kind,n=0):
    return ROOT+kind+'/'+(str(n)+'/' if n else '')

def link(kind,n,label):
    return f'<a href="{target(kind,n)}">{esc(label)}</a>'

def number(s):
    if not re.fullmatch('[1-9][0-9]{0,14}',s):raise ValueError
    return int(s)

class Stop(Exception):pass

def require(condition,status=404,msg='This page is unavailable.'):
    if not condition:raise Stop(status,msg)

def read(env):
    require(env.get('HTTP_ORIGIN')==gate.ORIGIN and env.get('HTTP_SEC_FETCH_SITE','same-origin')=='same-origin',403)
    size=int(env.get('CONTENT_LENGTH') or 0)
    require(0<size<=160000 and env.get('CONTENT_TYPE','').split(';')[0]=='application/x-www-form-urlencoded',400)
    items=parse_qsl(env['wsgi.input'].read(size).decode('ascii'),keep_blank_values=True,strict_parsing=True,errors='strict',max_num_fields=80)
    require(len(items)==len(dict(items)),400)
    return {k:v.replace('\r\n','\n').strip() for k,v in items}

# Original linework for the class seals, keyed to the portal's class IDs.
SIGILS={
    1:'M4 3l4 1 11 13-2 2L4 7zM13 19l6-6m-2 5 4 4M15 8l4-5h3l-1 4-4 4M9 15l-6 7m1-9 6 6',
    2:'M3 6l9-4 9 4c0 9-4 13-9 16-5-3-9-7-9-16zM12 6v11M7 10h10',
    3:'M3 4q17-1 17 17L3 4zM4 20L21 3m-6 0h6v6M3 16v5h5',
    4:'M3 21l6-6m-4-2 6 6m-4-5L21 2q-1 10-11 15M3 6l5 2M6 2l4 3',
    5:'M12 3l2 7-2 11-2-11zM9 10L2 6q1 8 7 9m6-5 7-4q-1 8-7 9M7 4q5-4 10 0',
    7:'M15 2L4 14h7l-2 8 11-13h-7zM3 9l5-6m8 18 5-6',
    8:'M12 2v20M3 7l18 10M3 17 21 7M9 4l3 3 3-3M9 20l3-3 3 3M4 11l3-2-1-4m12 14-1-4 3-2M4 13l3 2-1 4M18 5l-1 4 3 2',
    9:'M2 3q0 7 7 6l3-5 3 5q7 1 7-6-1 10-6 13l-1 5H9l-1-5Q3 13 2 3zM7 12l3 2m7-2-3 2m-2 4v3',
    11:'M5 19Q0 6 21 3q0 19-16 16zM3 22L17 7M9 15V9m0 6h6'
}
# The first matching theme supplies artwork only. Board identity and order
# always come from the visible directory. Each engraving uses a 24-unit die.
ENGRAVINGS=(
    ('announcement|proclamation', 'M3 7l5 4 4-7 4 7 5-4-2 10H5zM5 20h14M10.5 13l1.5-2 1.5 2-1.5 2z'),
    ('patch|changelog', 'M6 3h13q3 0 3 4h-5M5 17V6q0-3 3-3m12 0q-3 0-3 4v11q0 3-3 3H5q-3 0-3-4h10q0 4 3 4M8 7h5m-5 3h3m-3 3h6'),
    ('maintenance|downtime', 'M9 2h6m-3 0v3M5 6 3 4m16 2 2-2M12 5a8 8 0 1 0 .01 0M12 8v5l4 2M6 13h1m10 0h1m-6 5v1'),
    ('introduc|welcome', 'M3 21h18M5 21V10a7 7 0 1 1 14 0v11M9 21V9l7-2v14M11 15h.1M2 10h4m12 0h4'),
    ('suggest|feedback', 'M5 19Q4 4 22 2l-2 6-5 2 3 1-5 5-6 1M2 22 15 9M10 21h11'),
    ('profession|trade skill', 'M3 4h11l3 3-4 3H3zm5 6v10q2 3 4 0V10m3 6h7l-4 5h-3'),
    ('quest|explor', 'M2 5l6-2 8 3 6-2v15l-6 2-8-3-6 2zM8 3v6m0 5v4m8-12v4m0 6v5M11 9l5 5m0-5-5 5'),
    ('gameplay|adventur', 'M12 2l3 5 6 1-4 8-5 6-5-6-4-8 6-1zM3 8h18M9 8l3 14 3-14'),
    ('dungeon|vault', 'M8 3a5 5 0 1 0 .01 0M8 7v2M12 11l10 10m-6-6-3 3 2 2 2-2 2 2-2 2'),
    ('raid recruit|looking for group', 'M4 21V3m0 1h15l-4 4 4 4H4m11 3v8m-4-4h8'),
    ('raid|fortress', 'M3 21V7h5v5h8V7h5v14zM3 7V4m5 3V4m8 3V4m5 3V4M10 21v-4a2 2 0 0 1 4 0v4M12 9V2l3 2-3 1'),
    ('battle|warfront', 'M4 3l16 19M20 3 4 22M4 4l-2 9 6-3M20 4l2 9-6-3M9 20h6'),
    ('arena|gladiat', 'M5 13V9a7 7 0 0 1 14 0v4l-5 1v5l4-2v-4M5 13l5 1v5l-4-2v-4M3 11Q12 6 21 11M12 10v11M12 2v4'),
    ('world pvp|territor', 'M12 3a9 9 0 1 0 .01 0M13 3l-4 7 5 3-4 8M3 12h4m10 0h4M4 6l4 1m8 10 4 1'),
    ('looking for guild|invitation', 'M2 6h20v14H2zM2 7l8 6m4 0 8-6M3 19l6-6m6 0 6 6M12 10l3 3-3 4-3-4zM8 3h8'),
    ('guild|recruit', 'M2 4h20M12 2v2M5 5v12l7 5 7-5V5M12 7l3 5-3 5-3-5z'),
    ('trad|market|auction', 'M12 2v18m-5 1h10M3 6l9-2 9 2M5 6l-4 8h8zM19 6l-4 8h8zM1 14q4 6 8 0m6 0q4 6 8 0'),
    ('craft|artisan', 'M2 8l6-6 5 5-6 6zM10 10l11 10-2 2-11-10M3 21l6-6m6-6 2-5 5-2-2 5z'),
    ('technical|support', 'M10 2h4l1 3 3-1 2 2-1 3 3 1v4l-3 1 1 3-2 2-3-1-1 3h-4l-1-3-3 1-2-2 1-3-3-1v-4l3-1-1-3 2-2 3 1zM12 8a4 4 0 1 0 .01 0'),
    ('bug|defect', 'M8 8a4 4 0 0 1 8 0M7 8h10q4 12-5 13Q3 20 7 8zM12 9v11M9 5 7 2m8 3 2-3M6 11 2 8m4 6H2m5 3-4 3m15-9 4-3m-4 6h4m-5 3 4 3'),
    ('off topic|tavern', 'M4 8v12h12V8m0 2h3q5 0 1 7h-4M4 8q-4-5 3-4 3-5 7 0 6-1 2 4zM8 11v6m4-6v6'),
    ('screen|gallery', 'M2 4h20v16H2zM3 17l6-7 5 6 3-3 5 5M16 7a1.5 1.5 0 1 0 .01 0'),
    ('creation|artwork', 'M21 10C20 0 5 0 3 10S12 24 14 20s-5-5 2-6q6 0 5-4zM7 10h1m2-4h1m4 1h1m-9 8h1'),
    ('staff|council', 'M5 8 3 4l5 2 4-4 4 4 5-2-2 4zM12 11a3 3 0 1 0 .01 0M6 22q6-9 12 0M3 13h1m16 0h1M2 19q1-4 4-2m12 0q3-2 4 2'),
    ('admin|royal', 'M12 2a7 7 0 1 0 .01 0M6 13l-3 8 5-2 2 3 2-6 2 6 2-3 5 2-3-8M12 5l3 4-3 4-3-4z'),
    ('discussion|community', 'M12 3a3 3 0 1 0 .01 0M6 20v-3a6 6 0 0 1 12 0v3zM5 6a2.5 2.5 0 0 0 0 5M19 6a2.5 2.5 0 0 1 0 5M5 13q-3 0-3 5h2m15-5q3 0 3 5h-2'),
)
SCENES=(
    ('royal chamber|staff|administrat','council'),('announcement|decree','tower'),
    ('community','scribe'),('gameplay','forest'),('class','warden'),
    ('versus environment|pve','crossing'),('versus player|pvp','watch'),
    ('guild','standards'),('market|trad','merchant'),('support','clockwork'),('tavern','hearth')
)

def insignia(board,classes):
    name=board['label'].casefold()
    cid=next((i for i,label in classes.items() if label.casefold()==name),0)
    path=SIGILS.get(cid) or next((d for pattern,d in ENGRAVINGS if re.search(pattern,name)),None)
    fallback='crown' if board['official'] else 'book'
    drawing=f'<path d="{path}"/>' if path else f'<use href="/icons.svg#{fallback}"/>'
    return cid,f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">{drawing}</svg>'

def assembly(page):
    styles=('<link rel="stylesheet" href="/armory/_gear.css?v=310">'
            '<link rel="stylesheet" href="/forums/forums.css?v=49">')
    return (page.replace('<div class="wrap mast">','<div class="wrap mast assembly-mast">',1)
            .replace('<div class="wrap columns">','<div class="wrap columns assembly">',1)
            .replace('class="paper inside"','class="forum-shell"',1)
            .replace('</head>',styles+'</head>',1))

class Core:
    def rows(self,sql,*args):
        self.cur.execute(sql,args)
        return self.cur.fetchall()

    def one(self,sql,*args):
        rows=self.rows(sql,*args)
        return rows[0] if rows else {}

    def run(self,path,env,a,headers,render,cur,classes,races):
        self.cur,self.render,self.classes,self.races=cur,render,classes,races
        self.path,self.headers=path,headers
        self.raw=gate.cookie(env,gate.COOKIE)
        self.uid=a['id'] if a else 0
        self.write=env['REQUEST_METHOD']=='POST'
        self.data={}
        if self.write:
            require(a,403,'Sign in again to continue.')
            self.data=read(env)
            require(gate.valid(self.data.get('csrf',''),self.raw,path),403,'Your form expired. Refresh and try again.')
            require(gate.mac(self.raw) in security.snapshot(self.uid,gate.mac(a['version_tag'])),403)
            self.cur.execute('INSERT IGNORE INTO forum_members(owner_id) VALUES(%s)',(self.uid,))
        self.member=self.one('SELECT * FROM forum_members WHERE owner_id=%s'+(' FOR UPDATE' if self.write else ''),self.uid) if a else {}
        self.setup(a)
        self.heroes={c['guid']:c for c in self.rows('SELECT f.*,g.guildid FROM forum_roster f LEFT JOIN sheet_guild g ON f.guid=g.guid WHERE f.owner_id=%s ORDER BY f.level DESC,f.name',self.uid)} if a else {}
        self.current=self.heroes.get(self.member.get('preferred')) or next(iter(self.heroes.values()),None)
        self.args=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=5))
        self.pg=min(number(self.args.get('page','1')),100000)
        self.offset=(self.pg-1)*self.size
        if path==ROOT and not self.write:
            response=self.navigate('',0)
            if response:return response
            out='<p>'+esc(self.cfg['description'])+'</p>'
            for t in self.rows('SELECT t.* FROM forum_threads t WHERE '+self.scope+' AND t.global_news=1 AND t.hidden=0 AND t.merged=0 ORDER BY t.id DESC LIMIT 10'):
                out+='<article class="blue decree">♛ <b class="wide-only">Announcement</b> '+link('thread',t['id'],t['title'])+'</article>'
            return self.page(self.cfg['name'],out+self.index(None))
        m=re.fullmatch('/forums/([a-z]+)/(?:([1-9][0-9]{0,14})/)?',path)
        require(m)
        op=m[1]
        n=int(m[2] or 0)
        result=self.navigate(op,n)
        if result:return result
        if op=='characters':return self.characters()
        if op in ('new','reply','quote','edit'):return self.editor(op,n)
        if self.write:return self.action(op,n)
        if op=='board':return self.listing(self.board(n))
        if op=='latest':return self.listing()
        if op=='search':return self.search()
        if op=='thread':return self.discussion(self.thread(n))
        if op=='post':
            p=self.message(n)
            count=self.one('SELECT COUNT(*) AS total FROM forum_posts WHERE thread_id=%s AND id<%s'+('' if self.thread(p['thread_id'])['board_id'] in self.mod else ' AND hidden=0'),p['thread_id'],n)['total']
            return self.go(target('thread',p['thread_id'])+f'?page={1+count//self.size}#p{n}')
        raise Stop(404,'This page is unavailable.')

    def go(self,url):
        return gate.redirect(self.headers,url)

    def form(self,op,n=0):
        url=target(op,n)
        return f'<form method="post" action="{url}"><input type="hidden" name="csrf" value="{gate.csrf(self.raw,url)}">'

    def button(self,op,n,label):
        return self.form(op,n)+f'<button>{esc(label)}</button></form>'

    def board(self,n):
        require(n in self.boards)
        return self.boards[n]

    def thread(self,n):
        row=self.one('SELECT t.* FROM forum_threads t WHERE t.id=%s AND '+self.scope+' AND (t.hidden=0 OR t.board_id IN '+ids(self.mod)+')'+(' FOR UPDATE' if self.write else ''),n)
        require(row)
        return row

    def message(self,n):
        row=self.one('SELECT p.* FROM forum_posts p JOIN forum_threads t ON t.id=p.thread_id WHERE p.id=%s AND '+self.allowed+(' FOR UPDATE' if self.write else ''),n)
        require(row)
        return row

    def page(self,title,body,b=None):
        emblem=insignia(b,self.classes)[1] if b else '<img src="/media/seer.webp" alt="">'
        trail=[]
        while b:
            trail.insert(0,link('board',b['id'],b['label']))
            if not b['parent_id']:
                trail.insert(0,esc(b['section']))
                break
            b=self.board(b['parent_id'])
        nav=f'<a href="{ROOT}"><span class="narrow-only">Forums</span><span class="wide-only">Forum Index</span></a> · '+link('latest',0,'Latest discussions')
        if self.uid:
            nav+=' · <span class="posting">'+(portraits.face(self.current,'mini',staff=self.grade>=2) if self.current else '')+link('characters',0,'Posting as '+self.current['name'] if self.current else 'Choose character')+'</span>'
            if self.current and self.cfg['profiles']:nav+=' · '+link('member',self.current['guid'],'My profile')
        else:nav+=' · <a href="/login/">Log in to post</a>'
        q=esc(self.args.get('q','')[:80])
        search=f'<form method="get" action="/forums/search/"><input type="search" name="q" maxlength="80" aria-label="Search discussions" placeholder="Threads and posts" value="{q}"><button>Search</button></form>'
        crumb=(' › '.join([f'<a href="{ROOT}">Forums</a>']+trail)) if trail else ''
        extra=self.navextra()
        current=f'<a href="{esc(self.path)}">'
        active=current[:-1]+' aria-current="page">'
        nav=nav.replace(current,active)
        extra=extra.replace(current,active)
        html=f'<div class="forums"><nav class="wayfinder" aria-label="Forum navigation">{nav}{search}</nav>{extra}<div class="crumb">{crumb}</div>{body}</div>'
        heading=f'<h1 class="section"><span class="assembly-mark" aria-hidden="true">{emblem}</span><span>{esc(title)}</span></h1>'
        page=self.render(self.path,title,html)
        return 200,assembly(page.replace(f'<h1 class="section">{esc(title)}</h1>',heading,1))

    def pages(self,total):
        last=max(1,(total+self.size-1)//self.size)
        if last==1:return ''
        q=esc(urlencode({k:v[:80] for k,v in self.args.items() if k in ('q','folder','role','board','stream','stage','name')}))
        nums=sorted({1,last,*range(max(1,self.pg-2),min(last,self.pg+2)+1)})
        return '<nav aria-label="Pages">Page '+''.join(f'<strong>{i}</strong>' if i==self.pg else f'<a href="?page={i}&amp;{q}">{i}</a>' for i in nums)+'</nav>'

    def index(self,parent):
        stats={r['board_id']:r for r in self.rows(f"""SELECT t.board_id,COUNT(DISTINCT t.id) topics,COUNT(*) amount,MAX(p.id) newest
          FROM forum_threads t JOIN forum_posts p ON p.thread_id=t.id WHERE {self.visible} GROUP BY t.board_id""")}
        groups={}
        for b in self.boards.values():
            if b['parent_id']!=parent:continue
            last=b['section_id']
            label='Subforums' if parent else b['section']
            rows=groups.setdefault((last,label),[])

            n=b['id']
            s=stats.get(n,{})
            indicator=''
            if self.uid and s:
                latest_seen=max(self.marker('all',0),self.marker('readboard',n))
                if s['newest']>latest_seen:
                    seen=self.one("SELECT 1 FROM forum_posts p LEFT JOIN forum_marks m ON m.ref=p.thread_id AND m.kind='read' AND m.owner_id=%s WHERE p.id=%s AND COALESCE(m.marker,0)<p.id",self.uid,s['newest'])
                    if seen:indicator='<span class="unseen" aria-label="Unread">◆ </span>'
            latest='No posts yet' if n in self.readable else 'Restricted reading'
            if s:
                r=self.message(s['newest'])
                latest=portraits.author(r,'mini')+link('post',r['id'],self.thread(r['thread_id'])['title'])+'<br>'+esc(json.loads(r['portrait'])['name'])+' · '+stamp(r['created'])
            subs=' · '.join(link('board',c['id'],c['label']) for c in self.boards.values() if c['parent_id']==n)
            if subs:subs='<span class="branches">'+subs+'</span>'
            icon='♛' if b['official'] else ('⚔','✦','⚒','❖','⚜','✥')[last%6]
            cid,art=insignia(b,self.classes)
            activity='active' if s else 'empty' if n in self.readable else 'restricted'
            if activity=='empty':
                latest='<span class="narrow-only">No posts yet</span><span class="wide-only silence" title="No posts yet" aria-label="No posts yet" role="img">—</span>'
            row=f'''<div class="frow board cls{cid} {activity}"><span class="seal" aria-hidden="true"><span class="narrow-only">{icon}</span>{art}</span><div><strong>{indicator}{link('board',n,b['label'])}</strong><small>{esc(b['summary'])}</small>
            <small class="totals">{s.get('topics',0)} threads · {s.get('amount',0)} posts</small>{subs}</div><small>{latest}</small></div>'''
            rows.append((cid,row))
        if not groups:return ''
        panels=[]
        for (key,label),rows in groups.items():
            orders=all(cid for cid,_ in rows)
            depth=(len(rows)+2)//3 if orders else len(rows)
            scene=next((v for pattern,v in SCENES if re.search(pattern,label.casefold())), '')
            kind=' orders' if orders else ''
            banner=f'<h2 class="banner art{key%4} {scene}">{esc(label)}</h2>'
            content=banner+'<div class="boards">'+''.join(row for _,row in rows)+'</div>'
            panels.append((depth,kind,content))

        # Keep the administrator's order. Share the row for comparable groups,
        # otherwise let each use both columns and split its own board list.
        out=[]
        for i in range(0,len(panels),2):
            pair=panels[i:i+2]
            depths=[depth for depth,_,_ in pair]
            span=' broad' if len(pair)==1 or max(depths)>2*min(depths) else ''
            for _,kind,content in pair:
                out.append(f'<section class="province{kind}{span}">{content}</section>')
        import realm_config
        intro=realm_config.get('introduction')
        greeting='<p>'+esc(intro)+'</p>' if intro and not parent else ''
        return greeting+'<div class="directory">'+''.join(out)+'</div>'

    def listing(self,b=None):
        title=b['label'] if b else 'Latest discussions'
        out=self.index(b['id']) if b else ''
        if b:out+='<p>'+esc(b['summary'])+'</p>'+self.tools('board',b['id'])
        if b and self.uid and not self.limited and self.can('create',b):out+='<nav class="start">'+link('new',b['id'],'✎ New thread')+'</nav>'
        elif b and b['official']:out+='<p>Only staff may start announcements here.</p>'
        cond=self.allowed
        if b:cond+=' AND t.board_id='+str(b['id'])
        sql=f""" FROM forum_threads t JOIN forum_posts p ON t.id=p.thread_id WHERE {cond}"""
        total=self.one('SELECT COUNT(DISTINCT t.id) total'+sql)['total']
        rows=self.rows('SELECT t.*,COUNT(*) amount,MAX(p.id) newest,MIN(p.id) first_id'+sql+' GROUP BY t.id ORDER BY '+('t.pinned DESC,' if b else '')+' newest DESC LIMIT %s OFFSET %s',self.size,self.offset)
        if rows:out+='<div class="register wide-only"><span>Discussion</span><span>Replies</span><span>Latest post</span></div>'
        for t in rows:
            p=self.message(t['newest'])
            first=self.message(t['first_id'])
            unread=self.unread(t)
            jump=link('first',t['id'],'◆ New thread' if unread['first_id']==t['first_id'] else '◆ Unread replies') if unread.get('first_id') else ''
            flags=('Hidden · ' if t['hidden'] else '')+('Sticky · ' if t['pinned'] else '')+('Locked · ' if t['locked'] else '')
            official=first['official'] or t['global_news']
            mode=(' pinned' if t['pinned'] else '')+(' official' if official else '')+(' fresh' if jump else '')
            if official:flags=('Announcement · ' if t['global_news'] else 'Official · ')+flags
            glyph='♛' if official else '⚑' if t['pinned'] else '✉'
            out+=f'''<div class="frow topic{mode}"><span class="seal" aria-hidden="true">{glyph}</span><div>{jump} <span class="flags">{flags}</span><strong>{link('thread',t['id'],t['title'])}</strong>
             <small>{esc(self.board(t['board_id'])['label'])} · {esc(json.loads(first['portrait'])['name'])}<span class="narrow-only"> · {t['amount']} posts</span></small></div>
             <span class="wide-only replies">{t['amount']-1}</span>
             <small>{portraits.author(p,'mini')}{link('post',p['id'],json.loads(p['portrait'])['name'])}<br>{stamp(p['created'])}</small></div>'''
        if not rows:out+='<p>No discussions here yet.</p>'
        return self.page(title,out+self.pages(total),b)

    def search(self):
        q=self.args.get('q','').strip()[:80]
        if len(q)<2:return self.page('Search','<p>Enter at least two characters to search threads and posts.</p>')
        sql=f""" FROM forum_posts p JOIN forum_threads t ON p.thread_id=t.id WHERE {self.visible}
          AND (LOCATE(%s,p.body)>0 OR (LOCATE(%s,t.title)>0 AND p.id=(SELECT MIN(id) FROM forum_posts WHERE thread_id=t.id AND hidden=0)))"""
        total=self.one('SELECT COUNT(*) total'+sql,q,q)['total']
        rows=self.rows('SELECT p.*,t.title'+sql+' ORDER BY p.id DESC LIMIT %s OFFSET %s',q,q,self.size,self.offset)
        out=''.join(f'<article>{portraits.author(p,"mini")}{link("post",p["id"],p["title"])} · {esc(json.loads(p["portrait"])["name"])}<p>{esc(p["body"][:240])}</p></article>' for p in rows)
        return self.page('Search results',(out or '<p>No matching discussions.</p>')+self.pages(total))

    def profile(self,c,active=True,staff=False):
        name=esc(c['name'])
        if active:name=f'<a href="/armory/{quote(c["name"],safe="")}/">{name}</a>'
        else:name+=' · archived'
        guild=esc(c['guild'] or 'No guild')
        if active and c.get('guildid'):guild=f'<a href="/armory/guild/{c["guildid"]}/">{guild}</a>'
        avatar=portraits.face(c,'author',staff=staff)
        return f'''<aside class="hero cls{c["class"]}">{avatar}
          <strong>{name}</strong><small>Level {c["level"]} · {esc(self.races.get(c["race"],""))} {esc(self.classes.get(c["class"],""))}<br>{guild}</small></aside>'''

    def characters(self):
        require(self.uid,403,'Log in through Guardian Gate to choose a character.')
        if self.write:
            n=number(self.data.get('hero',''))
            require(n in self.heroes,403)
            self.cur.execute('UPDATE forum_members SET preferred=%s WHERE owner_id=%s',(n,self.uid))
            return self.go(ROOT)
        out='<div class="roster">'
        for n,c in self.heroes.items():
            label='Selected' if c==self.current else 'Choose character'
            out+=f'<article>{self.profile(c,staff=self.grade>=2)}{self.form("characters")}<button name="hero" value="{n}">{label}</button></form></article>'
        if not self.heroes:out+='<p>No eligible characters. Create a character in game before posting.</p>'
        return self.page('Choose your character',out+'</div>')

    def discussion(self,t):
        n=t['id']
        b=self.board(t['board_id'])
        out='<nav class="start">'
        if self.uid and not self.limited and self.can('reply',b) and not t['locked'] and not t['hidden']:out+=link('reply',n,'✎ Reply')
        if t['locked']:out+=' Locked'
        if t['pinned']:out+=' Sticky'
        if b['id'] in self.mod:out+=link('manage',n,'Manage thread')
        out+='</nav>'+self.tools('thread',n)+'<nav>'
        sql=' FROM forum_posts WHERE thread_id=%s'+('' if b['id'] in self.mod else ' AND hidden=0')
        total=self.one('SELECT COUNT(*) total'+sql,n)['total']
        pages=self.pages(total)
        out+='</nav>'+pages
        posts=self.rows('SELECT *'+sql+' ORDER BY id LIMIT %s OFFSET %s',n,self.size,self.offset)
        roster={m['guid']:m for m in self.rows('SELECT f.*,g.guildid FROM forum_roster f LEFT JOIN sheet_guild g ON f.guid=g.guid WHERE f.guid IN %s',tuple({p['hero'] for p in posts} or {0}))}
        for p in posts:
            pid=p['id']
            c=roster.get(p['hero'])
            if c and c['owner_id']!=p['owner_id']:c=None
            profile=self.profile(c or json.loads(p['portrait']),bool(c),bool(p['official']))
            label,sig,_=self.standing(c) if c else ('<small>Archived author</small>','',{})
            if c and self.cfg['profiles']:profile+=link('member',c['guid'],'Community profile')
            flag='<strong class="badge">♛ '+(ROLES[p['badge']] if p['badge'] else 'Realm Staff')+'</strong>' if p['official'] else ''
            words=(format_post(p['body']) if p['rich'] else esc(p['body']))+sig
            if p['mod_edit']:words+='<small>Moderator edit · '+esc(p['mod_edit'])+'</small>'
            if p['owner_id'] in self.muted and not p['official']:words='<details><summary>Ignored post · show</summary>'+words+'</details>'
            state='Hidden · ' if p['hidden'] else ''
            updated=' · Edited '+stamp(p['edited']) if p['edited'] else ''
            toolbar=''
            if self.uid and not t['hidden'] and not p['hidden']:
                if not self.limited and not t['locked'] and self.can('reply',b):
                    toolbar+=link('quote',pid,'Quote')
                    if p['owner_id']==self.uid and p['hero'] in self.heroes and self.can('edit',b) and (not p['official'] or b['id'] in self.mod):toolbar+=link('edit',pid,'Edit')
                if self.uid!=p['owner_id'] and self.can('report',b):
                    toolbar+='<details><summary>Report</summary>'+self.form('report',pid)+'<input name="reason" aria-label="Reason" placeholder="Reason" required maxlength="500"><button>Send report</button></form></details>'
            if b['id'] in self.mod:toolbar+=link('moderate',pid,'Moderate')
            out+=f'''<article id="p{pid}" class="message {'blue' if p['official'] else ''}">
              <div>{profile}{flag}{label}</div><div><small>{state}{link('post',pid,'#'+str(pid))} · {stamp(p['created'])}{updated}</small>
              <div class="words">{words}</div><nav>{toolbar}</nav></div></article>'''
        if self.args.get('reported'):out='<p role="status">Report sent for staff review.</p>'+out
        if self.uid and not self.limited and self.can('reply',b) and not t['locked'] and not t['hidden']:out+='<nav>'+link('reply',n,'Reply to this thread')+'</nav>'
        if self.uid:out+=self.form('mark',n)+'<button name="kind" value="thread">Mark discussion read</button></form>'
        return self.page(t['title'],out+pages,b)

    def editor(self,op,n):
        require(self.uid,403,'Log in through Guardian Gate to write a post.')
        p=self.message(n) if op in ('edit','quote') else None
        t=None if op=='new' else self.thread(p['thread_id'] if p else n)
        b=self.board(t['board_id'] if t else n)
        self.require_writer()
        require(self.can('create' if not t else 'edit' if op=='edit' else 'reply',b),403,'This board does not permit that action.')
        require(not t or not t['merged'])
        require(not t or not(t['locked'] or t['hidden']),403,'This discussion is closed.')
        require(not p or not p['hidden'])
        if op=='edit':
            require(p['owner_id']==self.uid and self.can('edit',b) and (not p['official'] or b['id'] in self.mod),403)
        if not self.current:return self.characters() if not self.write else self.go(target('characters'))
        c=self.heroes.get(p['hero']) if op=='edit' else self.current
        require(c,403,'The original character is no longer available.')
        body=title=preview=''
        if op=='edit':body=p['body']
        if op=='quote':
            body='[quote]'+json.loads(p['portrait'])['name']+' wrote:\n'+p['body'][:self.limit//2]+'[/quote]\n'
        if self.write:
            require(self.data.get('hero')==str(c['guid']),409,'Character changed. Reopen the editor.')
            body=self.data.get('body','')
            title=self.data.get('title','')
            require(self.cfg['minimum']<=len(body)<=self.limit and (op!='new' or 0<len(title)<=self.cfg['title_length']),400,'Check your subject and message length.')
            require(not re.search('[\x00-\x08\x0b-\x1f\x7f]',body+title),400)
            if self.data.get('submit')=='publish':
                self.throttle()
                if op=='edit':
                    self.cur.execute('UPDATE forum_posts SET body=%s,rich=%s,edited=UNIX_TIMESTAMP() WHERE id=%s',(body,int(self.can('format',b)),n))
                    pid=n
                else:
                    if not t:
                        self.cur.execute('INSERT INTO forum_threads(board_id,title) VALUES(%s,%s)',(n,title))
                        tid=self.cur.lastrowid
                    else:tid=t['id']
                    snapshot={k:c[k] for k in ('name','class','race','gender','level','guild')}
                    self.cur.execute('''INSERT INTO forum_posts(thread_id,owner_id,hero,portrait,official,body,created)
                        VALUES(%s,%s,%s,%s,%s,%s,UNIX_TIMESTAMP())''',(tid,self.uid,c['guid'],json.dumps(snapshot),int(b['id'] in self.mod),body))
                    pid=self.cur.lastrowid
                    self.publish(tid,b,pid,p if op=='quote' else None)
                return self.go(target('post',pid))
            preview='<h2>Preview · '+esc(title)+'</h2><article class="words">'+(format_post(body) if self.can('format',b) else esc(body))+'</article>'
        label='New thread' if not t else ('Edit · ' if op=='edit' else 'Reply · ')+t['title']
        out=preview+(portraits.author(p) if op=='quote' else '')+'<article>'+portraits.face(c)+'Writing as '+esc(c['name'])+' · '+link('characters',0,'Change character')
        if t:out+=' · '+link('thread',t['id'],'Back to thread')
        out+=self.form(op,n)+f'<input type="hidden" name="hero" value="{c["guid"]}">'
        if not t:out+=f'<label>Subject <input name="title" maxlength="{self.cfg["title_length"]}" value="{esc(title)}" required></label>'
        out+='<div class="tools">'
        for k,v in [('b','Bold'),('i','Italic'),('u','Underline'),('quote','Quote'),('code','Code'),('list','List'),('url','Link')]+list(FACES.items()):
            out+=f'<button type="button" data-mark="{k}">{v}</button>'
        out+=f'''</div><label>Message<textarea name="body" rows="12" required maxlength="{self.limit}">{esc(body)}</textarea></label>
          <small>Up to {self.limit} characters · [b]bold[/b] · [url=https://example.org]link[/url] · [list][li]item[/li][/list]</small>
          <nav><button name="submit" value="preview">Preview</button><button name="submit" value="publish">{"Save edit" if op=="edit" else "Publish"}</button></nav></form></article><script>{SCRIPT}</script>'''
        return self.page(label,out,b)

    def throttle(self,report=False):
        field='last_report' if report else 'last_write'
        interval=60 if report else self.cfg['cooldown']
        require(time.time()-self.member[field]>=interval,429,f'Please allow {interval} seconds between submissions. Use Back to return to your draft.')
        self.cur.execute('UPDATE forum_members SET '+field+'=UNIX_TIMESTAMP() WHERE owner_id=%s',(self.uid,))

    def action(self,op,n):
        require(op=='report')
        p=self.message(n)
        require(self.uid!=p['owner_id'] and self.can('report',self.board(self.thread(p['thread_id'])['board_id'])),403)
        self.report('post',n)
        return self.go(target('thread',p['thread_id'])+'?reported=1')

from hall import Hall,ROLES,ids
from desk import Desk
from chambers import Chambers
from tribunal import Tribunal
from urllib.parse import urlencode

class Forum(Hall,Desk,Chambers,Tribunal,Core):
    def extra(self,op,n):
        if op=='settings':return self.settings()
        if op=='alerts':return self.alerts(n)
        if op in ('shelf','watch','mark','unread','first'):return self.library(op,n)
        if op in ('compose','courier','dialog','letter','mute','unmute','mailreport'):return self.mailbox(op,n)
        if op=='notices':return self.page('Tribunal notices',self.record(self.uid))
        if op=='appeal':
            require(self.write,405)
            self.execute("UPDATE forum_penalties SET appeal=%s WHERE id=%s AND owner_id=%s AND appeal IS NULL AND revoked=0 AND kind!='Staff note'",self.text('appeal',1500),n,self.uid)
            require(self.cur.rowcount,403)
            return self.go(target('notices'))
        require(self.grade>=2,403)
        if op=='tribunal':return self.tribunal()
        if op=='manage':return self.modthread(n)
        if op=='moderate':return self.modpost(n)
        if op=='reports':return self.reports()
        if op=='case':return self.case(n)
        if op=='discipline':return self.discipline(n)
        if op=='review':return self.review(n)
        require(self.admin,403)
        if op=='audit':
            total=self.one('SELECT COUNT(*) n FROM forum_log')['n']
            return self.page('Audit trail',self.audit(self.size)+self.pages(total))
        if op=='structure':return self.structure(n)
        if op=='roles':return self.roles(n)
        if op in ('configuration','titles'):return self.configure(op)
        require(op=='admin')
        return self.dashboard()

def route(path,env,a,headers,render,connect,classes,races):
    try:
        with connect() as db:
            db.begin()
            with db.cursor() as cur:
                result=Forum().run(path,env,a,headers,render,cur,classes,races)
            db.commit()
            return result
    except Stop as err:
        status,msg=err.args
        return status,assembly(render(ROOT,TITLE,'<div class="forums"><p>'+esc(msg)+'</p><a href="/forums/">Return to Forums</a></div>'))
