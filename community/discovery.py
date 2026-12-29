from html import escape as e
from urllib.parse import parse_qsl,urlencode,quote
from datetime import datetime,timezone
import re
import directory7 as directory

KINDS={'characters':'Characters','guilds':'Guilds','arena':'Arena teams'}
ORDER={'characters':{'name':'c.name','level':'c.level','class':'class_name','guild':'g.guild'},
       'guilds':{'name':'guild','members':'members','founded':'createdate'},
       'arena':{'name':'team','rating':'rating','bracket':'type'}}
ALLIANCE=(1,3,4,7,11)
SIZE=20
import realm_modules as modules
import realm_config
def kinds():
    return {k:v for k,v in KINDS.items() if modules.enabled({'guilds':'guilds','arena':'pvp'}.get(k))}

def fields(raw,classes,races):
    a=dict(parse_qsl(raw,max_num_fields=24))
    kind=a.get('kind','characters')
    if kind not in kinds():raise ValueError
    if not modules.enabled('guilds') and ('guild' in a or a.get('sort')=='guild'):raise ValueError
    result={'kind':kind}
    def choice(key,allowed):
        if a.get(key):
            if a[key] not in allowed:raise ValueError
            result[key]=a[key]
    def number(key,lo,hi):
        v=a.get(key,'')
        if not v:return
        if not re.fullmatch('[0-9]{1,6}',v) or not lo<=int(v)<=hi:raise ValueError
        result[key]=str(int(v))
    for key in (['q','guild'] if kind=='characters' else ['q']):
        v=a.get(key,'').strip()
        if len(v)>48 or any(ord(x)<32 for x in v):raise ValueError
        if v:result[key]=v
    if kind!='arena':choice('faction',('Alliance','Horde'))
    if kind=='characters':
        choice('race',set(map(str,races)))
        choice('class',set(map(str,classes)))
        number('min',1,70)
        number('max',1,70)
    if kind=='arena':
        choice('bracket',('2','3','5'))
        number('rating',0,65535)
        number('top',0,65535)
    number('page',1,500)
    choice('sort',ORDER[kind])
    choice('dir',('asc','desc'))
    return result

def form(a,classes,races):
    kind=a['kind']
    def select(key,label,options,blank=''):
        opts={'':blank,**options} if blank else options
        return f'<label>{label}<select name="{key}">'+''.join(f'<option value="{k}" {"selected" if str(k)==a.get(key) else ""}>{e(v)}</option>' for k,v in opts.items())+'</select></label>'
    def field(key,title,limits=''):
        attrs='type="number" '+limits if limits else 'type="search" maxlength="48" autocomplete="off"'
        return f'<label>{title}<input name="{key}" {attrs} value="{e(a.get(key,""))}"></label>'
    out='<form class="find7" action="/armory/" method="get"><div class="line7">'+select('kind','Search for',kinds())+field('q','Name or part of a name')+'<button>Search</button></div>'
    opened=any(k in a for k in ('faction','race','class','min','max','guild','bracket','rating','top',)) or a.get('sort','name')!='name' or a.get('dir','asc')!='asc'
    out+='<details'+(' open' if opened else '')+'><summary>Advanced Search</summary><div class="options7">'
    out+='<div data-for="characters guilds">'+select('faction','Faction',{'Alliance':'Alliance','Horde':'Horde'},'Both factions')+'</div>'
    out+='<div data-for="characters">'+select('race','Race',races,'All races')+select('class','Class',classes,'All classes')+field('min','Minimum level','min="1" max="70"')+field('max','Maximum level','min="1" max="70"')+(field('guild','Guild name') if modules.enabled('guilds') else '')+'</div>'
    if modules.enabled("pvp"):out+='<div data-for="arena">'+select('bracket','Bracket',{str(i):f'{i}v{i}' for i in (2,3,5)},'All brackets')+field('rating','Minimum rating','min="0" max="65535"')+field('top','Maximum rating','min="0" max="65535"')+'</div>'
    out+=select('sort','Sort by',{k:k.title() for k in ORDER[kind] if k!='guild' or modules.enabled('guilds')})+select('dir','Direction',{'asc':'Ascending','desc':'Descending'})+'</div></details>'
    return out+'<a class="reset7" href="/armory/">Reset filters</a></form>'

def lookup(query,a,classes):
    kind=a['kind']
    if kind=='characters':
        # Class labels are constants, independent of request values.
        labels='CASE c.class '+''.join(f"WHEN {k} THEN '{v}' " for k,v in classes.items())+'END'
        select=f'SELECT c.guid,c.name,c.class,c.level,c.race,i.gender,g.guildid,g.guild,{labels} AS class_name FROM portal_characters c JOIN sheet_identity i ON c.guid=i.guid LEFT JOIN sheet_guild g ON c.guid=g.guid'
        if not modules.enabled('guilds'):
            select=select.replace('g.guildid,g.guild','NULL AS guildid,NULL AS guild').split(' LEFT JOIN sheet_guild')[0]
        name='c.name'
        group=''
        filters={'race':'c.race=','class':'c.class=','min':'c.level>=','max':'c.level<='}
    elif kind=='guilds':
        select='SELECT guildid,guild,MIN(race) AS race,createdate,COUNT(*) AS members,MAX(IF(master,name,NULL)) AS leader FROM sheet_directory'
        name='guild'
        group=' GROUP BY guildid,guild,createdate'
        filters={}
    else:
        select='SELECT DISTINCT arenateamid,team,type,rating,games_season,wins_season FROM sheet_competition'
        name='team'
        group=''
        filters={'bracket':'type=','rating':'rating>=','top':'rating<='}
    cond=[]
    params=[]
    for key,op in filters.items():
        if key in a:
            cond.append(op+'%s')
            params.append(int(a[key]))
    if 'faction' in a:
        race='c.race' if kind=='characters' else 'race'
        cond.append(race+(' IN ' if a['faction']=='Alliance' else ' NOT IN ')+'%s')
        params.append(ALLIANCE)
    if 'guild' in a:
        cond.append('LOCATE(%s,g.guild)>0')
        params.append(a['guild'])
    priority=''
    if 'q' in a:
        cond.append(f'LOCATE(LOWER(%s),LOWER({name}))>0')
        params.append(a['q'])
        priority=f'({name}=%s) DESC,'
    sort=ORDER[kind][a.get('sort','name')]
    direction='DESC' if a.get('dir')=='desc' else 'ASC'
    sql=select+(' WHERE '+' AND '.join(cond) if cond else '')+group
    sql+=f' ORDER BY {priority}{sort} {direction},{name} ASC LIMIT %s OFFSET %s'
    if priority:params.append(a['q'])
    return query(sql,(*params,SIZE+1,(int(a.get('page',1))-1)*SIZE))

def banner(race):
    n,side=(2,'Alliance') if race in ALLIANCE else (1,'Horde')
    return f'<img class="sigil" src="/armory/_icons/inv_bannerpvp_0{n}.png" alt="{side}" title="{side}">'

def guild_link(m):
    return f'<a href="/armory/guild/{m["guildid"]}/">{e(m["guild"])}</a>'

def page(query,raw,classes,races):
    try:a=fields(raw,classes,races)
    except ValueError:return form({'kind':'characters'},classes,races)+'<p>Check your filters and try again.</p>'
    kind=a['kind']
    out=form(a,classes,races)
    if kind=='characters' and 'q' not in a:
        return out
    if int(a.get('min',1))>int(a.get('max',70)) or int(a.get('rating',0))>int(a.get('top',65535)):
        return out+'<p>The minimum must be no higher than the maximum.</p>'
    rows=lookup(query,a,classes)
    page_no=int(a.get('page',1))
    more=len(rows)>SIZE and page_no<500
    rows=rows[:SIZE]
    extra=directory.expertise(query,rows) if kind=='characters' else {}
    count=len(rows)
    out+=f'<h2 class="gilt">{KINDS[kind]} · {count} result{"s" if count!=1 else ""} on this page</h2>'
    if not rows:
        out+='<p class="empty7">'+('No public arena teams to display.' if kind=='arena' else 'No matches. Try a shorter name or fewer filters.')+'</p>'
    body=''
    for m in rows:
        if kind=='characters':
            guild=guild_link(m) if m['guildid'] else ''
            left=directory.person(m,classes,races)
            right=banner(m['race'])+' '+guild+'<div>'+e(extra[m['guid']])+'</div>'
        elif kind=='guilds':
            left=directory.crest('⚜')+'<div>'+guild_link(m)+'<br>'+e(realm_config.get('realm'))+' · '+str(m['members'])+' public member'+('s' if m['members']!=1 else '')+'</div>'
            right=banner(m['race'])+(' Master · '+directory.link({'name':m['leader']}) if m['leader'] else '')
            if 0<m['createdate']<253402300800:right+='<div>Founded '+datetime.fromtimestamp(m['createdate'],timezone.utc).strftime('%d %b %Y')+'</div>'
        else:
            n=m['type']
            left=directory.crest(f'{n}v{n}')+f'<a href="/armory/arena/{m["arenateamid"]}/">{e(m["team"])}</a>'
            right='Rating · '+str(m['rating'] if m['rating'] is not None else '—')
            if m['games_season'] is not None and m['wins_season'] is not None:right+=f'<div>Season · {m["wins_season"]} won / {m["games_season"]} played</div>'
        body+=f'<div class="match7"><div>{left}</div><div>{right}</div></div>'
    return out+carry(body,urlencode(a))+directory.pager('/armory/',a,'page',page_no,more)

def carry(body,context):
    if not context:return body
    def attach(m):
        url=m[1]
        dest,sep,fragment=url.partition('#')
        return 'href="'+dest+('&amp;' if '?' in dest else '?')+'results='+quote(context,safe='')+sep+fragment+'"'
    body=re.sub(r'href="(/armory/[^"]+)"',attach,body)
    return body.replace('"><label>Member<input', '"><input type="hidden" name="results" value="'+e(context)+'"><label>Member<input')

def profile(body,canonical,raw,classes,races):
    args=dict(parse_qsl(raw,max_num_fields=24))
    context=''
    if 'results' in args:
        try:context=urlencode(fields(args['results'],classes,races))
        except ValueError:pass
    back='/armory/'+('?'+e(context) if context else '')
    title='Back to results' if context else 'Armory search'
    tools=f'<div class="tools7"><a href="{back}">‹ {title}</a><button type="button" data-copy="{e(canonical)}">Copy profile link</button><span role="status"></span></div>'
    return tools+carry(body,context)
