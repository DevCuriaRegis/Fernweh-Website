import portraits
from collections import defaultdict
from datetime import datetime,timezone
from html import escape as e
from urllib.parse import quote,urlencode,parse_qsl
from sheet import D,RACE,heading,row,ALIASES,talent_ranks

def parameters(env):
    return dict(parse_qsl(env.get('QUERY_STRING',''),max_num_fields=12))

def number(value,default=1):
    return int(value) if value and len(value)<=6 and value.isascii() and value.isdigit() else default

def link(m):
    return f'<a href="/armory/{quote(m["name"])}/">{e(m["name"])}</a>'

def crest(text):
    return f'<span class="crest7" aria-hidden="true">{text}</span>'

def person(m,classes,races):
    cl=m['class']
    face=portraits.face(m,'roster')
    return f'<div class="person7 class{cl}">{face}<div>{link(m)}<br><i class="cicon7"></i>{m["level"]} {e(races.get(m["race"],"Unknown race"))} {e(classes.get(cl,"Adventurer"))}</div></div>'

def pager(url,params,key,page,more):
    def go(n,label):
        href=url+'?'+urlencode({**params,key:n})
        return f'<a href="{e(href)}">{label}</a>'
    return '<div class="pager7">'+(go(page-1,'‹ Previous') if page>1 else '')+f' Page {page} '+(go(page+1,'Next ›') if more else '')+'</div>' if more or page>1 else ''

def sidebar(query,guild,c,path,env,classes):
    page=max(1,number(parameters(env).get('roster')))
    members=query('SELECT guid,name,race,gender,class,level FROM sheet_directory WHERE guildid=%s ORDER BY name LIMIT 9 OFFSET %s',(guild['guildid'],8*(page-1)))
    url=f'/armory/guild/{guild["guildid"]}/'
    out=f'<section class="mini7"><a href="{url}">{e(guild["guild"])}</a>'
    for m in members[:8]:
        current=' selected7' if m['name']==c['name'] else ''
        out+=f'<div class="class{m["class"]}{current}">{portraits.face(m,"mini")}{link(m)} <span>{m["level"]} <i class="cicon7" role="img" aria-label="{classes.get(m["class"],"Adventurer")}"></i></span></div>'
    return out+pager(path,{},'roster',page,len(members)>8)+f'<a href="{url}">Full guild roster</a></section>'

def expertise(query,members):
    if not members:return {}
    ids=tuple(m['guid'] for m in members)
    profs=defaultdict(list)
    for r in query('SELECT guid,skill FROM sheet_skills WHERE guid IN %s AND skill IN (164,165,171,182,186,197,202,333,393,755) ORDER BY skill',(ids,)):
        profs[r['guid']].append(D['skills'][str(r['skill'])][0])
    learned=defaultdict(list)
    relevant=tuple(sorted(map(int, D['talents'].keys() | ALIASES.keys())))
    if relevant:
        for r in query('SELECT guid,spell FROM sheet_spell WHERE guid IN %s AND spell IN %s',(ids,relevant)):
            learned[r['guid']].append(r)
    out={}
    for m in members:
        guid=m['guid']
        pts=defaultdict(int)
        for v in talent_ranks(learned[guid]).values():
            if D['trees'][str(v[1])][1] & (1<<(m['class']-1)):pts[v[1]]+=v[2]
        leader=''
        if pts and list(pts.values()).count(max(pts.values()))==1:
            leader=D['trees'][str(max(pts,key=pts.get))][0]
        out[guid]=' · '.join(filter(None,[leader,*profs[guid]]))
    return out

def guild_page(query,gid,env,classes,races,selected=''):
    info=query('SELECT guild,createdate,race FROM sheet_directory WHERE guildid=%s ORDER BY master DESC,name LIMIT 1',(gid,))
    if not info:return None
    g=info[0]
    url=f'/armory/guild/{gid}/'
    faction='Alliance' if g['race'] in (1,3,4,7,11) else 'Horde'
    founded=datetime.fromtimestamp(g['createdate'],timezone.utc).strftime('%d %b %Y') if 0<g['createdate']<253402300800 else ''
    ranks=query('SELECT `rank`,rname,COUNT(*) AS n,MAX(IF(master,name,NULL)) AS leader FROM sheet_directory WHERE guildid=%s GROUP BY `rank`,rname ORDER BY `rank`',(gid,))
    count=sum(r['n'] for r in ranks)
    leader=next((link({'name':r['leader']}) for r in ranks if r['leader']),'')
    name=e(g['guild'])
    out=f'<header class="hero6 frame banner7">{crest("⚜")}<div><h1><a href="{url}">{name}</a></h1>Fernweh · {faction} · {count} public member{"s" if count!=1 else ""}</div></header>'
    import ascension
    out=out.replace(crest("⚜"),ascension.herald(query,'guild',gid) or crest("⚜")).replace('Fernweh ·',ascension.realm()+' ·')
    out+=ascension.guild_summary(query,gid,classes,races)
    if leader:out+=row('Guild master',leader)
    if founded:out+=row('Founded',founded)
    if selected:out+=f'<p><a href="{url}">Open guild profile ›</a></p>'
    args=parameters(env)
    search=args.get('member','').strip()[:12]
    params={'member':search}
    where=' WHERE guildid=%s'
    values=[gid]
    if search:
        where+=' AND LOCATE(LOWER(%s),LOWER(name))>0'
        values.append(search)
    out+=f'<form class="filters7" method="get" action="{url}"><label>Member<input type="search" maxlength="12" name="member" value="{e(search)}"></label>'
    orders={'rank':'`rank`,name','name':'name','level':'level DESC,name','ascending':'level,name'}
    for key,label,choices in [('class','Class',{'':'All classes',**{str(k):v for k,v in classes.items()}}),('rank','Guild rank',{'':'All ranks',**{str(r['rank']):r['rname'] or str(r['rank']) for r in ranks}}),('sort','Sort by',{'rank':'Guild rank','name':'Name A–Z','level':'Highest level','ascending':'Lowest level'})]:
        choice=args.get(key,'')
        if choice not in choices:choice=next(iter(choices))
        params[key]=choice
        if choice and key!='sort':
            where+=f' AND `{key}`=%s'
            values.append(int(choice))
        out+=f'<label>{label}<select name="{key}">'+''.join(f'<option value="{k}" {"selected" if k==choice else ""}>{e(v)}</option>' for k,v in choices.items())+'</select></label>'
    out+=f'<button>Find</button><a href="{url}">Reset</a></form>'
    page=max(1,number(args.get('page')))
    members=query('SELECT guid,name,class,race,gender,level,rname FROM sheet_directory'+where+' ORDER BY '+orders[params['sort']]+' LIMIT 21 OFFSET %s',(*values,(page-1)*20))
    extra=expertise(query,members[:20])
    out+=heading('Guild roster')
    for m in members[:20]:
        active=' selected7' if selected==m['name'] else ''
        out+=f'<div class="member7{active}">{person(m,classes,races)}<div>{e(m["rname"] or "—")}<br>{e(extra[m["guid"]])}</div></div>'
    if not members:out+='<p>No public members match this selection.</p>'
    return g['guild'],out+pager(url,params,'page',page,len(members)>20)

def records(m,personal=False):
    played,won=('played_','wons_') if personal else ('games_','wins_')
    out=''
    for key,label in [('week','Week'),('season','Season')]:
        n,w=m[played+key],m[won+key]
        value='—'
        if n is not None and w is not None and 0<=w<=n:
            value=f'{n} played · {w} won · {n-w} lost'+(f' · {100*w/n:.1f}%' if n else '')
        out+=row(label,value)
    return out

def team_stats(m):
    return row('Team rating',m['rating'])+(row('Team rank',m['placing']) if m['placing'] else '')+records(m)

def arena_tab(teams):
    out=''
    for n,label in [(2,'Two versus Two'),(3,'Three versus Three'),(5,'Five versus Five')]:
        m=next((r for r in teams if r['type']==n),None)
        out+=f'<section class="bracket7"><h3>{crest(f"{n}v{n}")}{label}</h3>'
        if m:
            out+=f'<a href="/armory/arena/{m["arenateamid"]}/">{e(m["team"])} ›</a>'+team_stats(m)+heading('Personal record')+row('Personal rating',m['personal_rating'])+records(m,True)
        else:out+='<p>No team in this bracket.</p>'
        out+='</section>'
    return out

def arena_page(query,tid,classes,races):
    members=query('SELECT * FROM sheet_competition WHERE arenateamid=%s ORDER BY captain DESC,name LIMIT 10',(tid,))
    if not members:return None
    m=members[0]
    n=m['type']
    out=f'<header class="hero6 frame banner7">{crest(f"{n}v{n}")}<div><h1>{e(m["team"])}</h1>Fernweh · {n}v{n} Arena</div></header>'
    import ascension
    out=out.replace(crest(f'{n}v{n}'),ascension.herald(query,'arena_team',tid) or crest(f'{n}v{n}')).replace('Fernweh ·',ascension.realm()+' ·')
    if m['captain']:out+=row('Captain',link(m))
    out+=team_stats(m)+heading('Public roster · personal records')
    for r in members:
        out+=f'<section class="player7">{person(r,classes,races)}'+row('Personal rating',r['personal_rating'])+records(r,True)+'</section>'
    return m['team'],out
