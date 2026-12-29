"""The Living Chronicle. Public pages read only released editions."""
from pathlib import Path
from html import escape as e, unescape
from datetime import datetime, timezone, date
from urllib.parse import parse_qsl, urlsplit
from contextlib import closing
import re,sqlite3,unicodedata
import gate,post

from pathlib import Path
DB=str(Path(post.DB).with_name('chronicle.sqlite'))
DESK='/account/scriptorium/'
CATS={'realm-news':'Realm News','development':'Development Updates','patch-notes':'Patch Notes','announcements':'Announcements','community':'Community News','events':'Events'}
OLD={'project-updates':'development','engineering':'development','maintenance':'announcements','seasonal-events':'events','game-guides':'community','screenshots':'community','server-patches':'patch-notes','client-patches':'patch-notes'}
ART={'':'No artwork','crossing':'The crossing','warden':'The wayfinder','grove':'The grove','spire':'The spire'}
FIELDS='title author category day art summary body'.split()
ACTIONS={'preview':'Preview','draft':'Save draft','publish':'Publish','unpublish':'Unpublish','archive':'Archive'}
PUBLIC="state='published' AND day<=date('now')"
ORDER=' ORDER BY pin DESC,day DESC,id DESC'
def today():return datetime.now(timezone.utc).date().isoformat()
def connect():
    db=sqlite3.connect(DB,timeout=3)
    db.row_factory=sqlite3.Row
    return db

def migrate():
    with closing(connect()) as db,db:
        db.execute('''CREATE TABLE IF NOT EXISTS stories(
        id INTEGER PRIMARY KEY, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL,
        author TEXT NOT NULL, category TEXT NOT NULL, day TEXT NOT NULL,
        art TEXT NOT NULL, summary TEXT NOT NULL, body TEXT NOT NULL,
        pin INTEGER DEFAULT 0, state TEXT DEFAULT 'draft', revision INTEGER DEFAULT 1)''')
        if db.execute('SELECT count(*) FROM stories').fetchone()[0]:return
        for slug in 'portal preservation curia workshop ascension companions founding'.split():
            html=(Path(__file__).parent/'templates/news'/slug/'index.html').read_text().split('<main')[1].split('</main>')[0]
            def find(pattern):return unescape(re.search(pattern,html)[1])
            cat=find('topics/([^/]+)/')
            paragraphs=[unescape(x) for x in re.findall('<p[^>]*>(.*?)</p>',html,re.S)]
            db.execute("""INSERT INTO stories(slug,title,author,category,day,art,summary,body,state)
                VALUES(?,?,'Curia Regis',?,?,?,?,?,'published')""",(slug,find('<h1[^>]*>(.*?)</h1>'),OLD.get(cat,cat),find('datetime="(.*?)"'),find('/media/(.*?).webp'),paragraphs[0],'\n\n'.join(paragraphs[1:])))
        db.execute("""INSERT INTO stories(slug,title,author,category,day,art,summary,body,pin,state)
        VALUES('beyond-our-gates','Beyond Our Gates: Fernweh Website v0.3.0 Released','Curia Regis','development','2026-12-21','spire',?,?,1,'published')""",(SUMMARY,ANNOUNCEMENT))

def url(r):return '/news/'+r['slug']+'/'
def topic(k):return '/patches/' if k=='patch-notes' else '/news/topics/'+k+'/'
def metadata(r):
    k=r['category']
    stamp=date.fromisoformat(r['day']).strftime('%d %B %Y')
    pin='<strong class="royalseal">◆ Featured</strong> · ' if r['pin'] else ''
    return f'''<small>{pin}<time datetime="{r['day']}">{stamp}</time> · {e(r['author'])} · <a href="{topic(k)}">{CATS[k]}</a></small>'''

def picture(r):
    return f'<img class="plate" src="/media/{r["art"]}.webp" alt="{ART[r["art"]]}">' if r['art'] else ''

def cards(rows):
    out=''
    for i,r in enumerate(rows):
        path=url(r)
        thumb=f'<a class="thumb" href="{path}">{picture(r)}</a>' if r['art'] else ''
        out+=f'''<article><div class="storyhead"><div class="seal s{i%5}"><svg class="icon" aria-hidden="true"><use href="/icons.svg#scroll"/></svg></div>
        <div><h3><a href="{path}">{e(r['title'])}</a></h3>{metadata(r)}</div></div>
        <div class="excerpt">{thumb}<p>{e(r['summary'])}</p><a class="more" href="{path}">Read More ›</a></div></article>'''
    return out or '<p>No dispatches have been published here yet.</p>'

INLINE=re.compile(r'\[([^\]\n]{1,150})\]\((https://[^\s()<>"]{1,1500})\)|\*\*([^*\n]+)\*\*|\*([^*\n]+)\*')
def inline(s,button=False):
    import library
    out=[]; pos=0
    for m in INLINE.finditer(s):
        out.append(library.refs(e(s[pos:m.start()])))
        label,href,bold,em=m.groups()
        if href:
            u=urlsplit(href)
            if not u.hostname or u.username or '\\' in href:raise ValueError
            cls=' class="button"' if button else ''
            out.append(f'<a{cls} href="{e(href)}" rel="noreferrer">{e(label)}</a>')
        elif bold:out.append('<strong>'+e(bold)+'</strong>')
        else:out.append('<em>'+e(em)+'</em>')
        pos=m.end()
    return ''.join(out)+library.refs(e(s[pos:]))

def story(r):
    html=metadata(r)+'<p class="lead">'+e(r['summary'])+'</p>'+picture(r)
    lines=r['body'].splitlines()
    group=''
    for raw in lines+['']:
        line=raw.strip()
        kind='ul' if line.startswith('- ') else ('div' if INLINE.fullmatch(line) and line.startswith('[') else '')
        if group!=kind:
            if group:html+='</'+group+'>'
            group=kind
            if kind:html+='<ul>' if kind=='ul' else '<div class="charterlinks">'
        if not line:continue
        if kind=='ul':html+='<li>'+inline(line[2:])+'</li>'
        elif kind:html+=inline(line,True)
        elif line.startswith('## '):html+='<h2>'+inline(line[3:])+'</h2>'
        else:html+='<p>'+inline(line)+'</p>'
    return '<div class="royalstory">'+html+'</div>'

def public(path,env,render,home):
    args=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=24))
    with closing(connect()) as db:
        if path=='/':
            feed=cards(db.execute('SELECT * FROM stories WHERE '+PUBLIC+ORDER+' LIMIT 5'))
            start=home.index('<article>')
            return 200,home[:start]+feed+home[home.rindex('</article>')+10:]
        if path=='/news/':cat=''
        elif path=='/patches/':cat='patch-notes'
        elif path.startswith('/news/topics/'):
            cat=path[len('/news/topics/'):].rstrip('/')
            cat=OLD.get(cat,cat)
            if cat not in CATS:return 404,render('/news/','Unknown category','<a href="/news/">News Archive</a>')
        else:
            slug=path[len('/news/'):].rstrip('/')
            r=db.execute('SELECT * FROM stories WHERE slug=? AND '+PUBLIC,(slug,)).fetchone()
            if not r:return 404,render('/news/','Story unavailable','<a href="/news/">News Archive</a>')
            return 200,render(url(r),r['title'],story(r)+'<a href="/news/">‹ News Archive</a>')
        n=args.get('page','1')
        if not re.fullmatch('[1-9][0-9]{0,5}',n):raise ValueError
        n=int(n)
        rows=db.execute('SELECT * FROM stories WHERE '+PUBLIC+' AND (?="" OR category=?)'+ORDER+' LIMIT 6 OFFSET ?',(cat,cat,5*(n-1))).fetchall()
        nav='<nav class="chronnav" aria-label="Chronicle categories">'
        for key,label in {'':'All news',**CATS}.items():
            dest=topic(key) if key else '/news/'
            active=' aria-current="page"' if key==cat else ''
            nav+=f'<a{active} href="{dest}">{label}</a>'
        body=nav+'</nav>'+cards(rows[:5])+'<nav class="chronnav">'
        if n>1:body+=f'<a href="?page={n-1}">‹ Newer stories</a>'
        if len(rows)>5:body+=f'<a href="?page={n+1}">Older stories ›</a>'
        return 200,render(path,CATS.get(cat,'News Archive'),body+'</nav>')

def authorized(a):return bool(a and post.owner(a))
def editor(r,csrf):
    def select(k,choices):
        opts=''.join(f'<option value="{v}"'+(' selected' if r[k]==v else '')+'>'+label+'</option>' for v,label in choices.items())
        return '<select name="'+k+'">'+opts+'</select>'
    checked=' checked' if r['pin'] else ''
    fields=f'''<form class="scribe" action="{DESK}" method="post">
    <input type="hidden" name="csrf" value="{csrf}"><input type="hidden" name="id" value="{r['id']}"><input type="hidden" name="revision" value="{r['revision']}">
    <label>Article title<input required name="title" maxlength="150" value="{e(r['title'])}"></label>
    <div class="inkgrid"><label>Byline<input required name="author" maxlength="64" value="{e(r['author'])}"></label>
    <label>Publication date · UTC<input type="date" required name="day" value="{r['day']}"></label>
    <label>Category{select('category',CATS)}</label><label>Featured artwork{select('art',ART)}</label></div>
    <label><input type="checkbox" name="pin" value="1"{checked}> Feature and pin above other stories</label>
    <label>Summary<textarea name="summary" required rows="3" maxlength="700">{e(r['summary'])}</textarea></label>
    <label>Manuscript<textarea id="manuscript" name="body" rows="15" maxlength="24000" required>{e(r['body'])}</textarea></label>
    <p>Start each paragraph on a new line. Use <b>## Heading</b>, **bold**, *italics*, - list item or [label](https://example.org). A link on its own line becomes a button.</p>
    <p>Preview leaves the saved edition untouched. Saving as draft, unpublishing or archiving removes the article from public view. Future dates go live at midnight UTC.</p><div class="charterlinks">'''
    for k,label in ACTIONS.items():
        if not r['id'] and k in ('archive','unpublish'):continue
        fields+=f'<button name="action" value="{k}">{label}</button>'
    return fields+'</div></form>'

def submission(env,raw):
    if env.get('HTTP_ORIGIN')!=gate.ORIGIN or env.get('HTTP_SEC_FETCH_SITE','same-origin')!='same-origin' or env.get('CONTENT_TYPE','').split(';')[0]!='application/x-www-form-urlencoded':raise ValueError
    size=int(env.get('CONTENT_LENGTH') or 0)
    if not 0<size<=320000:raise ValueError
    pairs=parse_qsl(env['wsgi.input'].read(size).decode('ascii'),strict_parsing=True,keep_blank_values=True,max_num_fields=12,errors='strict')
    data=dict(pairs)
    if len(data)!=len(pairs) or set(data)-{'pin'}!=set(FIELDS+['csrf','id','revision','action']):raise ValueError
    i,rev=int(data['id']),int(data['revision'])
    if not (0<=i<2**60 and 0<=rev<2**60):raise ValueError
    if not gate.valid(data['csrf'],raw,f'scribe:{i}:{rev}'):raise PermissionError
    action=data['action']
    if action not in ACTIONS or data['art'] not in ART or data['category'] not in CATS:raise ValueError
    if date.fromisoformat(data['day']).isoformat()!=data['day']:raise ValueError
    for k,limit in zip(FIELDS,[150,64,25,10,20,700,24000]):
        data[k]=data[k].strip().replace('\r\n','\n')
        if not data[k] or len(data[k])>limit or '\x00' in data[k]:
            if k!='art' or data[k]:raise ValueError
    data.update(id=i,revision=rev,pin=int(data.get('pin')=='1'))
    story(data)
    return data

def desk(env,a,headers,render):
    if not authorized(a):return 403,render(DESK,'Private chambers','<p>Publishing access is restricted.</p>')
    raw=gate.cookie(env,gate.COOKIE)
    def page(html):return gate.account_page(DESK,'The Royal Scriptorium',html,render)
    args=dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=10))
    preview=''
    with closing(connect()) as db:
        if env['REQUEST_METHOD']=='POST':
            try:r=submission(env,raw)
            except PermissionError:return 403,page('<p>Refresh the editor before submitting this manuscript.</p>')
            except ValueError:return 400,page('<p>Check the date, fields, length and links. Use Back to review your manuscript.</p>')
            if r['action']=='preview':
                preview='<h2 class="gilt">Private preview</h2><h2>'+e(r['title'])+'</h2>'+story(r)
            else:
                state={'draft':'draft','publish':'published','archive':'archived','unpublish':'unpublished'}[r['action']]
                vals=[r[k] for k in FIELDS]+[r['pin'],state]
                with db:
                    if r['id']:
                        changed=db.execute('UPDATE stories SET title=?,author=?,category=?,day=?,art=?,summary=?,body=?,pin=?,state=?,revision=revision+1 WHERE id=? AND revision=?',(*vals,r['id'],r['revision']))
                        if not changed.rowcount:return 409,page('<p>This manuscript changed in another window. Reopen it before editing.</p>')
                        key=r['id']
                    else:
                        stem=re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',r['title']).encode('ascii','ignore').decode().lower())[:60].strip('-') or 'story'
                        key=db.execute("INSERT INTO stories(title,author,category,day,art,summary,body,pin,state,slug) VALUES(?,?,?,?,?,?,?,?,?,?||'-'||lower(hex(randomblob(4))))",(*vals,stem)).lastrowid
                return gate.redirect(headers,DESK+'?edit='+str(key)+'&saved=1')
        elif 'edit' in args:
            r=db.execute('SELECT * FROM stories WHERE id=?',(args['edit'],)).fetchone()
            if not r:return 404,page('<p>Manuscript unavailable.</p>')
        elif 'new' in args:
            r=dict(id=0,revision=0,pin=0,title='',author='Curia Regis',day=today(),art='',category='realm-news',summary='',body='')
        else:
            out=f'<div class="paths7"><a class="button" href="{DESK}?new=1">✦ New article</a><a href="/news/">Public archive ›</a></div>'
            for item in db.execute('SELECT * FROM stories'+ORDER):
                out+=f'''<div class="paths7"><a href="{DESK}?edit={item['id']}">{'◆ ' if item['pin'] else ''}{e(item['title'])}</a><small>{status(item)} · {item['day']}</small></div>'''
            return 200,page(out)
        crumb=f'<div class="paths7"><a href="{DESK}">‹ Manuscripts</a>'
        if 'state' in r.keys():
            crumb+=('Saved · ' if args.get('saved') else '')+status(r)
            if status(r)=='Published':crumb+=f'<a href="{url(r)}">View story ›</a>'
        csrf=gate.csrf(raw,f"scribe:{r['id']}:{r['revision']}")
        return 200,page(crumb+'</div>'+preview+editor(r,csrf))

def status(r):
    return 'Scheduled' if r['state']=='published' and r['day']>today() else r['state'].title()

SUMMARY='Tonight we open a different set of gates. With Fernweh Website v0.3.0, CMaNGOS administrators can take the Chronicle, the Living Armory and the Guardian Gate home to their own realms.'
ANNOUNCEMENT="""A realm begins long before the first adventurer steps through the Dark Portal. Someone sets a name above the gates, writes a welcome for strangers and makes a place where friends can find one another again.

We built Fernweh for those moments. Today we are sharing that work with the CMaNGOS community whose own work made our realm possible.

## A hearth for your own realm
The **Living Armory** brings saved characters, equipment and guild rosters together. Realm status shows who is online in numbers, with separate counts for players and PlayerBots. At the Guardian Gate, adventurers can register, sign in and manage their accounts. The **Royal Post** provides the infrastructure for optional email verification.

Administrators can download the source, choose their own colours and crest, configure their own CMaNGOS-TBC databases and run the website on their own server. The installation guide walks through the portal schema, service and HTTPS setup. No connection to our realm is required.

## Before you set out
We tested the database setup and selected account and Armory functions with synthetic records. We have yet to verify a complete installation on a fresh host or every variation of the TBC core. Registration and outgoing mail start disabled. Character recovery records checks only.

The archives exclude proprietary game artwork, client files and extracted catalogs. Local illustrations and simpler equipment details take their place until a realm keeper supplies material they have permission to use.

## Take a copy of Fernweh
[GitHub repository](https://github.com/DevCuriaRegis/Fernweh-Website)
[Official v0.3.0 release](https://github.com/DevCuriaRegis/Fernweh-Website/releases/tag/v0.3.0)
[Download ZIP](https://github.com/DevCuriaRegis/Fernweh-Website/releases/download/v0.3.0/Fernweh-Website-v0.3.0.zip)
[Download TAR.GZ](https://github.com/DevCuriaRegis/Fernweh-Website/releases/download/v0.3.0/Fernweh-Website-v0.3.0.tar.gz)
[Installation guide](https://github.com/DevCuriaRegis/Fernweh-Website/blob/v0.3.0/docs/install.md)

To the keepers of small family realms, the guilds returning after years away and the developers still tending this corner of Azeroth, thank you. May the first story on your Chronicle be the beginning of a long friendship.

**CURIA REGIS**

*Knowledge. Creation. Preservation.*"""
