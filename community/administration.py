"""Royal Administration. Read-only projections, with writes left to their original handlers."""
from contextlib import closing
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import parse_qsl, quote
import re
import sqlite3
import time

import chronicle
import realm_modules as modules
import forums
import gate
import hall
import ledger
import library
import observatory
import portraits
import post
import security
from forum_connection import portal_connection

ROOT = '/administration/'
STYLE = '/login/administration.css'
NAME = 'Royal Administration'
F = forums.ROOT
OPEN = ('Pending', 'Assigned', 'Investigating')


def e(value):
    return escape(str(value))


def url(key):
    return ROOT + (key + '/' if key else '')


def link(path, label):
    if not modules.allowed(path):return ''
    return f'<a href="{e(path)}">{e(label)}</a>' 


def actions(*items):
    return '<div class="ra-actions">' + ''.join(link(*item) for item in items) + '</div>'


def icon(name):
    return f'<svg class="icon" aria-hidden="true"><use href="/icons.svg#{name}"/></svg>'


def panel(title, symbol, body, wide=False):
    size = ' ra-wide' if wide else ''
    return (f'<section class="ra-panel{size}"><h3>{icon(symbol)}{e(title)}</h3>'
            f'<div class="ra-content">{body}</div></section>')


def row(label, value, path=None):
    text = link(path, label) if path else e(label)
    return f'<div class="ra-row"><span>{text}</span><strong>{e(value)}</strong></div>'


def stamp(t):
    return time.strftime('%d %b %Y · %H:%M UTC',time.gmtime(int(t))) if t else 'Not recorded'


def readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=.4)


@dataclass(frozen=True)
class Access:
    owner: bool
    forum: object

    def allows(self, capability):
        if capability == 'owner':
            return self.owner
        if capability == 'community':
            return self.forum is not None
        if capability == 'admin':
            return bool(self.forum and self.forum.admin and self.forum.grade >= 5)
        if capability == 'staff':
            return self.owner or self.forum is not None
        return False

    @property
    def title(self):
        return 'Owner' if self.owner else hall.ROLES[self.forum.grade]


def access(account, forum):
    """Accept only a Gate principal and a matching, current forum decision."""
    if not account:
        return Access(False, None)
    owner = post.owner(account)
    if forum is not None and (forum.uid != account['id'] or forum.limited
                              or not 2 <= forum.grade <= 6 or (forum.grade == 6 and not owner)):
        forum = None
    return Access(owner, forum)


def cases(f):
    # Match Tribunal.reports, including board scope and letter evidence access.
    sql = f"""SELECT c.stage,COUNT(*) n FROM forum_cases c
              LEFT JOIN forum_posts p ON c.kind='post' AND c.ref=p.id
              LEFT JOIN forum_threads t ON t.id=p.thread_id
              WHERE c.stage IN ('Pending','Assigned','Investigating')
                AND ((c.kind='post' AND t.board_id IN {hall.ids(f.mod)})
                     OR (c.kind='letter' AND %s)) GROUP BY c.stage"""
    counts = {r['stage']: r['n'] for r in f.rows(sql, int(f.staff))}
    out = ''.join(row(k, counts.get(k, 0), F+'reports/?stage='+k) for k in OPEN)
    if f.staff:
        appeals = f.one('SELECT COUNT(*) n FROM forum_penalties WHERE appeal IS NOT NULL AND verdict IS NULL AND revoked=0')
        out += row('Awaiting appeal review', appeals['n'], F+'tribunal/')
    return panel('Tribunal docket', 'shield', out + actions((F+'tribunal/', 'Enter Tribunal')))


def activity(f):
    counts = f.one('SELECT COUNT(DISTINCT t.id) threads, COUNT(*) posts FROM forum_posts p '
                   'JOIN forum_threads t ON t.id=p.thread_id WHERE '+f.visible+' AND p.created>=%s',f.now-604800)
    out = row('Active discussions', counts['threads']) + row('Posts', counts['posts'])
    out += '<p>Last seven days across boards you can read. Hidden posts are excluded.</p>'
    return panel('Community activity', 'book', out + actions((F+'latest/', 'Latest discussions'), (F+'dispatch/', 'Royal Dispatch')))


def journal(f, full=False, before=0):
    args = (before,) if before else ()
    where = ' WHERE id < %s' if before else ''
    size = 25 if full else 5
    entries = f.rows('SELECT id,stamp,alias,actor,verb,subject FROM forum_log'+where+
                     ' ORDER BY id DESC LIMIT %s', *args, size+1)
    out = ''
    for item in entries[:size]:
        actor = e(item['alias'])
        if full:
            actor += ' · #'+e(item['actor'])
        out += (f'<div class="ra-record"><strong>{e(item["verb"])}</strong> {e(item["subject"])}'
                f'<small>{actor} · {e(stamp(item["stamp"]))}</small></div>')
    out = out or '<p>No entries in this range.</p>'
    if full:
        if len(entries)>size:
            out += actions((url('archives')+'?before='+str(entries[size-1]['id']), 'Earlier records'))
        out += actions((url('archives'), 'Newest records'), (F+'audit/', 'Review reasons and changes'))
    else:
        out += actions((url('archives'), 'Royal Archives'))
    return panel('Community audit trail', 'scroll', out, full)


def post_room(detail=False):
    try:
        with closing(readonly(post.DB)) as db:
            heartbeat = db.execute('SELECT stamp FROM pulse WHERE id=1').fetchone()
            states = dict(db.execute('SELECT state,COUNT(*) FROM mail GROUP BY state'))
            out = row('Delivery', 'Enabled' if post.LIVE else 'Paused')
            out += row('Worker heartbeat', 'Recent' if heartbeat and heartbeat[0] and 0 <= time.time()-heartbeat[0]<100 else 'Unavailable')
            for key,label in [('pending','Queued'),('failed','Failed'),('unknown','Unconfirmed')]:
                out += row(label, states.get(key,0))
            if detail:
                out += row('Submitting',states.get('sending',0))
                out += row('Last heartbeat',stamp(heartbeat[0] if heartbeat else None))
                accepted = db.execute('SELECT COUNT(*) FROM mail WHERE submitted>?',(int(time.time())-86400,)).fetchone()[0]
                out += row('SMTP accepted in 24 hours', accepted)
                out += '<p>Acceptance by the mail server does not confirm inbox delivery. Review individual retries at the Postmaster’s desk.</p>'
    except (sqlite3.Error,OSError):
        out = '<p>Delivery records unavailable.</p>'
    return panel('Royal Post','scroll',out+actions((post.PREVIEW,'Open Postmaster' ) if detail else (url('post'),'Review delivery')),detail)


def watch(detail=False):
    if not modules.enabled('observatory'):return ''
    try:
        records = sorted((r for r in observatory.notices() if observatory.active(r) or
                          (r['mode']=='Published' and r['beg']>observatory.ts())),key=lambda r:r['beg'])
        out = ''
        for r in records[:12 if detail else 3]:
            out += row(r['title'], 'In effect' if observatory.active(r) else stamp(r['beg']))
        out = out or '<p>No active or upcoming notices.</p>'
        if detail:
            for k,label in [('heartbeat','Service observation'),('census','Census'),('events','Calendar')]:
                if k=='heartbeat' or modules.enabled('calendar' if k=='events' else k):out += row(label,stamp(observatory.stamp(k)))
    except (sqlite3.Error,OSError):
        out = '<p>Watch records unavailable.</p>'
    return panel('Royal Watch','globe',out+actions((observatory.ADMIN,'Manage notices and visibility'),('/realm/calendar/','Calendar')))


def overview(ctx, args, info):
    out = panel('Realm and website','crown',
        row('Website','Serving this request')+row('Realm status',info[0],'/realm/')+
        row('Total online',observatory.combined(info))+row('Last realm check',info[2]))
    if ctx.forum:
        out += cases(ctx.forum) + activity(ctx.forum)
    elif ctx.owner and modules.enabled('forums'):
        out += panel('Community','book','<p>Forum access unavailable. Community records are withheld.</p>')
    if ctx.owner:
        out += post_room()+watch()
        out += panel('Realm Foundry','crown','<p>Shape the realm’s heraldry, public rules and workshops. Review configuration history and seal changes.</p>'+actions((url('foundry'),'Enter the Foundry')),True)
    if ctx.allows('admin'):
        out += journal(ctx.forum)+rolls(ctx)
    return out


def community(ctx,args,info):
    f = ctx.forum
    out = cases(f)+activity(f)
    boards = ''.join(row(b['label'],b['section'],forums.target('board',i))
                     for i,b in f.boards.items() if i in f.mod)
    out += panel('Boards under your care','shield',boards or '<p>No board assignments.</p>')
    if ctx.allows('admin'):
        out += panel('Forum government','gear',actions(
            (F+'admin/','Community ledger'),(F+'structure/','Boards and categories'),
            (F+'configuration/','Posting rules and permissions'),(F+'titles/','Participation titles'),
            (F+'roles/','Staff and signatures'),(F+'audit/','Audit history')))
    return out


def accounts(ctx,args,info):
    f = ctx.forum
    name = args.get('name','').strip()
    if name and (len(name)>12 or not name.isalpha()):
        raise ValueError
    content = (f'<form method="get" action="{url("accounts")}"><label>Exact character name'
               f'<input type="search" name="name" value="{e(name)}" required maxlength="12"></label>'
               '<button>Find character</button></form>')
    if name:
        hero = f.one('SELECT guid,name,owner_id FROM forum_roster WHERE name=%s LIMIT 1',name)
        if not hero or hero['name'].casefold()!=name.casefold():
            content += '<p>No matching character in the website roster.</p>'
        else:
            uid = hero['owner_id']
            profile = f.one('SELECT grade,joined FROM forum_people WHERE owner_id=%s',uid)
            grade = hall.authorized(uid,profile)
            content += row(hero['name'],hall.ROLES[grade],'/armory/'+quote(hero['name'],safe='')+'/')
            if uid != f.uid and uid != post.OWNER_ID and grade < f.grade:
                restrictions = sorted(f.restrictions(uid) & {'Restrict','Suspend'})
                content += row('Forum access',', '.join(restrictions) or 'No active restrictions')
                content += row('Forum participation since',stamp(profile.get('joined')))
                content += actions((forums.target('roles',hero['guid']),'Review role and signature'),
                                   (F+'discipline/?name='+quote(hero['name'],safe=''),'Disciplinary history'))
            else:
                content += '<p>Protected identity. No role or disciplinary controls are available here.</p>'
            if ctx.owner:
                content += '<h4>Characters on this account</h4>'
                for c in f.rows('SELECT name,level FROM forum_roster WHERE owner_id=%s ORDER BY level DESC,name LIMIT 50',uid):
                    content += row(c['name'],'Level '+str(c['level']),'/armory/'+quote(c['name'],safe='')+'/')
    return panel('Account register','key',content)+rolls(ctx)


def rolls(ctx):
    stats = ctx.forum.one('SELECT COUNT(*) members,COUNT(CASE WHEN grade>1 THEN 1 END) assigned FROM forum_people')
    roll = row('Community records',stats['members'])+row('Assigned staff records',stats['assigned'])
    if ctx.owner and modules.enabled('census'):
        census = observatory.part('census').get('Existing',{}).get('Faction')
        roll += row('Census-eligible characters', sum(census.values()) if census is not None else 'Unavailable')
        if census is not None:
            roll += row('Census taken',stamp(observatory.stamp('census')))
    roll += '<p>Community records count accounts recorded by the forums. Game logins and contact details remain private.</p>'
    return panel('Community rolls','book',roll+actions((url('accounts'),'Account register'),(F+'roles/','Assigned staff')))


def scriptorium(ctx,args,info):
    if not modules.enabled('news'):return watch(True)
    try:
        with closing(readonly(chronicle.DB)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("""SELECT id,title,state,day FROM stories
                WHERE state='draft' OR (state='published' AND day>?)
                ORDER BY day,id LIMIT 12""",(chronicle.today(),)).fetchall()
        out = ''.join(row(r['title'],chronicle.status(r)+' · '+r['day'],chronicle.DESK+'?edit='+str(r['id'])) for r in rows)
        out = out or '<p>No drafts or scheduled articles.</p>'
    except (sqlite3.Error,OSError):
        out = '<p>Manuscript records unavailable.</p>'
    return panel('Scriptorium','scroll',actions((chronicle.DESK+'?new=1','New manuscript'),
                 (chronicle.DESK,'Edit and publish'),('/news/','Public archive'))+'<h4>Drafts and forthcoming articles</h4>'+out)+watch(True)


def collections(ctx,args,info):
    out = ''
    for label,path in [('Encyclopedia',library.INDEX),('Artisan’s Ledger',ledger.PACK)]:
        if not modules.enabled('library' if path==library.INDEX else 'professions'):continue
        try:
            value = stamp(path.stat().st_mtime)
        except OSError:
            value = 'Unavailable'
        out += row(label,value)
    if out:out += '<p>Dates show the last local file change. Opening the archive does not start an import.</p>'
    out += actions((library.ADMIN,'Encyclopedia visibility and refresh'),(ledger.ADMIN,'Profession guides'))
    gallery = row('Portrait packs',len(portraits.PACK.packs))+row('Gallery warnings',len(portraits.PACK.warnings))
    gallery += actions((portraits.GALLERY,'Inspect portraits and frames'),(chronicle.DESK,'Article illustrations'))
    return (panel('Royal Archivist','book',out) if modules.enabled('library') or modules.enabled('professions') else '')+panel('Artwork and identity','picture',gallery)


def guard(ctx,args,info):
    out = row('Website role',ctx.title)
    if ctx.forum:
        out += row('Moderated boards',len(ctx.forum.mod))+row('Forum administration','Granted' if ctx.allows('admin') else 'Not granted')
    out += '<p>Website roles confer no in-game rank. Staff assignments cannot change the owner or an equal or higher role.</p>'
    if ctx.allows('admin'):
        out += actions((F+'roles/','Staff assignments'),(F+'configuration/','Permission thresholds'))
    session = row('Idle timeout',str(gate.IDLE//60)+' min')+row('Maximum session',str(gate.ABSOLUTE//3600)+' h')
    session += actions((security.PATH,'My account security'),(security.HISTORY,'My recovery history'))
    return panel('Royal Guard','shield',out)+panel('Guardian Gate','key',session)


# One registry drives both dispatch and navigation. A future department must
# declare a capability and a read model here before a route becomes reachable.
DEPARTMENTS = (
    ('','Overview','staff',overview),
    ('community','Community','community',community),
    ('accounts','Accounts','admin',accounts),
    ('scriptorium','Scriptorium & Realm','owner',scriptorium),
    ('post','Royal Post','owner',lambda c,a,i: post_room(True)),
    ('collections','Collections','owner',collections),
    ('foundry','Realm Foundry','owner',None),
    ('guard','Royal Guard','staff',guard),
    ('archives','Royal Archives','admin',lambda c,a,i: journal(c.forum,True,int(a.get('before',0)))),
)

SEAL = '''<svg aria-hidden="true" class="ra-seal" viewBox="0 0 64 64" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round">
<circle cx="32" cy="32" r="27" fill="#0b2422"/><circle cx="32" cy="32" r="24"/>
<path d="M32 1l5 6-5 6-5-6zM32 51l5 6-5 6-5-6zM1 32l6-5 6 5-6 5zM51 32l6-5 6 5-6 5z" fill="#bb8745"/>
<path d="M16 24l9 6 7-13 7 13 9-6-5 15H21zM21 43h22M32 28l3 5-3 4-3-4z"/>
</svg>'''


def departments(ctx):
    return {url(k):(title,handler) for k,title,cap,handler in DEPARTMENTS if ctx.allows(cap)
            and modules.allowed(url(k)) and (k!='scriptorium' or modules.enabled('news') or modules.enabled('observatory'))}

def workspace(path,env,render,ctx,info):
    available = departments(ctx)
    if path not in available:
        return 404,render(ROOT,'Page unavailable','')
    title, handler = available[path]
    fields = parse_qsl(env.get('QUERY_STRING',''),max_num_fields=5,keep_blank_values=True)
    args = dict(fields)
    allowed = {'__enter','__read'}
    if path == url('accounts'):
        allowed.add('name')
    if path == url('archives'):
        allowed.add('before')
    if (len(args)!=len(fields) or set(args)-allowed or
        ('before' in args and not re.fullmatch('[1-9][0-9]{0,17}',args['before']))):
        raise ValueError
    if handler is None:return 404,''
    return frame(path,render,ctx,available,title,handler(ctx,args,info))

def frame(path,render,ctx,available,title,body):
    tabs = ''
    for href,(label,_) in available.items():
        current = ' aria-current="page"' if path==href else ''
        tabs += f'<a href="{href}"{current}>{e(label)}</a>'
    html = (f'<div class="ra"><nav aria-label="Administration departments">{tabs}</nav>'
            f'<div class="ra-title"><h2>{e(title)}</h2><span>{icon("shield")}{e(ctx.title)}</span>'
            f'{link(gate.DASH,"My account")}{link("/","Return to realm")}</div>'
            f'<div class="ra-grid">{body}</div></div>')
    page = forums.assembly(render(path,NAME,html))
    page = page.replace(f'<h1 class="section">{NAME}</h1>',
                        f'<h1 class="section ra-mast">{SEAL}<span>{NAME}</span></h1>',1)
    return 200,page.replace('</head>',f'<link rel="stylesheet" href="{STYLE}?v=1"></head>',1)


def route(path,env,account,render,info):
    if env['REQUEST_METHOD'] not in ('GET','HEAD'):
        return 405,''
    if not account:
        return 404,render(ROOT,'Page unavailable','')
    if not modules.enabled('forums'):
        if not post.owner(account):return 404,render(ROOT,'Page unavailable','')
        return workspace(path,env,render,access(account,None),info)
    with portal_connection() as db,db.cursor() as cur:
        f = forums.Forum()
        f.cur,f.path,f.uid,f.write = cur,path,account['id'],False
        try:
            f.setup(account)
        except forums.Stop:
            return 404,render(ROOT,'Page unavailable','')
        return workspace(path,env,render,access(account,f),info)
