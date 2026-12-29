"""Read-only extensions to the public Armory."""
from html import escape as e
from pathlib import Path
from urllib.parse import urlencode,quote
from datetime import datetime,timezone
from collections import Counter,defaultdict
from functools import lru_cache
import os,time,re,json
import sheet,equipment as gear
from sheet import row,heading,inspect_button,inspect_panel,bar

HERE=Path(__file__).parent
import settings
CAT=settings.metadata('asc',{})
ICONS={p.stem for p in (Path(os.environ['FERNWEH_CONFIG']).parent/'packs/icons').glob('*.png')}
import realm_config, realm_modules as modules
def realm():return e(realm_config.get('realm'))
SLOTS=['Head','Neck','Shoulders','Shirt','Chest','Waist','Legs','Feet','Wrists','Hands','Ring I','Ring II','Trinket I','Trinket II','Back','Main hand','Off hand','Ranged / relic','Tabard']
METHOD='Mean of occupied combat slots. Shirt, tabard and empty slots are excluded. Each weapon counts once, including a two-hander. Unresolved slots suppress the average.'
NAV='<nav class="ascnav"><a href="/armory/">⚜ Search</a><a href="/armory/champions/">♛ Hall of Champions</a><a href="/armory/compare/">⚔ Compare</a></nav>'
def optional(query,sql,args=()):
    try:return query(sql,args)
    except Exception:return []

def equipped(query,guid):
    try:return query('SELECT * FROM asc_gear WHERE guid=%s LIMIT 19',(guid,))
    except Exception:return query('SELECT * FROM portal_gear_i5 WHERE guid=%s LIMIT 19',(guid,))

def average(items):
    scores=[r.get('ItemLevel') for s,r in items.items() if s not in (3,18)]
    return round(sum(scores)/len(scores),2) if scores and all(scores) else None

def art(key):
    n=CAT.get('icons',{}).get(str(key),'')
    return f'<img alt="" class="sigil" src="/armory/_icons/{n}.png">' if n in ICONS and re.fullmatch('[a-z0-9_-]+',n) else '<span aria-hidden="true">✦ </span>'

def item_name(r):
    prop=CAT.get('random',{}).get(str(r.get('randomPropertyId')),'')
    return ((r.get('name') or 'Unresolved item')+' '+prop).strip()

def enrich(items):
    sets=Counter(r.get('itemset') for r in items.values())
    for r in items.values():
        r['pieces']=sets[r.get('itemset')]
        r['full_name']=item_name(r)
        r['trade']=sheet.D['skills'].get(str(r.get('RequiredSkill')),[''])[0]
        ids=gear.enchants(r)
        if ids and r.get('socketBonus'):
            r['applied']=ids[5]==r['socketBonus']
        if ids:
            for i,key in enumerate(ids[2:5],1):
                color=CAT.get('gems',{}).get(str(key))
                if color and r.get('socketColor_'+str(i)):
                    r['match'+str(i)]='matches' if color&r['socketColor_'+str(i)] else 'off color'

def item(r,s,classes,gems):
    if not r:return '—'
    icon=gear.DATA['icons'].get(str(r.get('displayid')))
    img=f'<img class="sigil" alt="" src="/armory/_icons/{icon}.png">' if icon in ICONS and re.fullmatch('[a-z0-9_-]+',icon) else ''
    name=e(item_name(r))
    lines=[*gear.template(r,SLOTS[s],classes),*gear.effects(r),*gear.instance(r,gems)]
    info=''.join('<div>'+e(x)+'</div>' for x in lines)
    face=f'{img}<span>{name} · {r.get("ItemLevel") or "—"}</span>'
    ench=[e(x) for x in gear.instance(r,gems) if x.startswith(('Enchant ·','Gem ','Applied bonus'))]
    ident=int(r.get('entry') or 0)
    reference=f' <a data-key="item{ident}" href="/database/item/{ident}/">Details</a>' if ident else ''
    return reference+inspect_button('ascitem q'+str(r.get('Quality')),name,face,info)+('<small>'+'<br>'.join(ench)+'</small>' if ench else '')

def equipment_page(items,query,classes):
    gems=gear.gem_names(query,list(items.values()))
    rows=''.join(f'<div class="kit"><b>{label}</b><div>{item(items.get(s),s,classes,gems)}</div></div>' for s,label in enumerate(SLOTS))
    return inspect_panel(f'<p>{METHOD}</p><div class="kitgrid">{rows}</div>')

def awards(query,c,env):
    from directory7 import pager,parameters
    page=bounded(parameters(env).get('page'))
    path='/armory/'+quote(c['name'])+'/'
    summary=optional(query,'SELECT COUNT(*) n,SUM(Points) score FROM asc_awards WHERE guid=%s',(c['guid'],))
    if not summary:return '<p>Achievement data unavailable.</p>'
    r=summary[0]
    out=heading(f'{r["n"]} resolved achievements · {r["score"] or 0} points')
    rows=optional(query,'SELECT * FROM asc_awards WHERE guid=%s ORDER BY earned DESC,ID LIMIT 21 OFFSET %s',(c['guid'],(page-1)*20))
    for a in rows[:20]:
        date=datetime.fromtimestamp(a['earned'],timezone.utc).strftime('%d %b %Y')
        category=e(a['category'] or '')
        out+=f'''<article class="award">{art(a['IconID'])}<div><strong>{e(a['title'])}</strong> · {date}
        <div>{e(a['description'] or '')}</div><small>{category}</small></div><b>{a['Points']} pts</b></article>'''
    return out+pager(path,{'section':'achievements'},'page',page,len(rows)>20)

def collections(query,c,x,extra):
    if not CAT.get('collections') or not sheet.D['titles']:return '<p>Collection catalogs unavailable.</p>'
    found=defaultdict(set);known={}
    for r in query('SELECT spell FROM sheet_spell WHERE guid=%s',(c['guid'],)):
        entry=CAT.get('collections',{}).get(str(r['spell']))
        if entry:
            found[entry[0]].add((entry[1],entry[2]))
            known[entry[0],entry[1]]=int(r['spell'])
    for i,v in enumerate(str(extra.get('knownTitles') or '').split()):
        if not v.isdigit():continue
        for bit in range(32):
            key=i*32+bit
            if key and int(v)&(1<<bit):
                t=sheet.D['titles'].get(str(key),['',''])[x['gender']]
                if t:found['Titles'].add((t.replace('%s',c['name']),0))
    out='<p>Learned spells and unlocked titles for this character. Item-only pets and mounts are not counted.</p>'
    def collection_link(group,label):
        i=known.get((group,label))
        return f'<a data-key="spell{i}" href="/database/spell/{i}/">{e(label)}</a>' if i else e(label)
    for group in ('Mounts','Companions','Titles'):
        rows=sorted(found[group])
        out+=heading(f'{group} · {len(rows)}')+'<div class="ascgrid">'+''.join('<div>'+art(icon)+collection_link(group,label)+'</div>' for label,icon in rows)+'</div>'
    return out

def bounded(v):
    return min(500,max(1,int(v))) if v and re.fullmatch('[0-9]{1,6}',v) else 1

def herald(query,kind,key):
    field='guildid' if kind=='guild' else 'arenateamid'
    data=optional(query,f'SELECT * FROM asc_{kind} WHERE {field}=%s',(key,))
    if not data:return ''
    m=data[0]
    def color(n):
        if kind=='arena_team':return f'#{int(n)&0xffffff:06x}'
        return ['#154536','#8b3022','#243858','#a77c37','#351d45','#e8d59f','#101f24'][int(n)%7]
    bg,edge,ink=[color(m[k]) for k in ('BackgroundColor','BorderColor','EmblemColor')]
    symbol=['✦','⚜','✥','✠','◆','♜','☀','☽'][m['EmblemStyle']%8]
    return f'''<svg width="65" height="77" viewBox="0 0 64 76" role="img" aria-label="Stylized heraldry"><title>Original interpretation of the registered emblem</title>
    <path d="M4 4H60V40Q60 60 32 72Q4 60 4 40Z" stroke="#e4bb73" stroke-width="4" fill="{bg}"/>
    <path d="M9 9H55V40Q55 56 32 66Q9 56 9 40Z" stroke="{edge}" stroke-width="{2+m['BorderStyle']%4}" fill="none"/>
    <text x="32" y="46" text-anchor="middle" font-size="32" stroke="#d8b77a" stroke-width=".6" fill="{ink}">{symbol}</text></svg>'''

def guild_summary(query,gid,classes,races):
    groups=query('''SELECT level,race,class,COUNT(*) n FROM sheet_directory WHERE guildid=%s GROUP BY level,race,class''',(gid,))
    levels,cl,ra=Counter(),Counter(),Counter()
    for g in groups:
        lo=(g['level']-1)//10*10+1
        levels[lo]+=g['n']
        cl[classes.get(g['class'],'Other')]+=g['n']
        ra[races.get(g['race'],'Other')]+=g['n']
    out='<details class="distribution" open><summary>Public membership</summary><div class="ascgrid">'
    for name,values in [('Level',levels),('Class',cl),('Race',ra)]:
        out+='<div>'+heading(name)
        for label,n in sorted(values.items()):
            text=f'{label}–{label+9}' if name=='Level' else e(label)
            out+=row(text,n)+bar(n,sum(values.values()))
        out+='</div>'
    out+='</div></details>'
    # Optional portal view must contain only public, permanent encounter completions.
    if modules.enabled('guilds') and capability(query,'asc_progress'):
        for r in optional(query,'SELECT raid,completed,bosses FROM asc_progress WHERE guildid=%s AND bosses>0 AND completed BETWEEN 0 AND bosses LIMIT 30',(gid,)):
            out+=row(e(r['raid']),f"{r['completed']} / {r['bosses']}")+bar(r['completed'],r['bosses'])
    return out

@lru_cache(maxsize=20)
def capability(query,name):
    return bool(optional(query,'SELECT 1 FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name=%s',(name,)))

def suggestions(query,args):
    q=args.get('q','').strip()
    if not modules.enabled({'arena':'pvp','guilds':'guilds'}.get(args.get('kind'))):return []
    dataset={'characters':('portal_characters','name'),'guilds':('sheet_directory','guild'),'arena':('sheet_competition','team')}
    if not 2<=len(q)<=48:return []
    table,field=dataset.get(args.get('kind'),dataset['characters'])
    return [r['label'] for r in query(f'SELECT DISTINCT {field} AS label FROM {table} WHERE LOCATE(LOWER(%s),LOWER({field}))>0 ORDER BY label LIMIT 7',(q,))]

def picker(label,key,val):
    return f'<label>{label}<input name="{key}" value="{e(val)}" required maxlength="12" type="search" autocomplete="off" data-suggest></label>'

def build(c,spells,classes):
    if not sheet.talent_ready(c['class']):return sheet.TALENT_UNAVAILABLE
    ranks=sheet.talent_ranks(spells)
    trees=sorted([(int(k),v) for k,v in sheet.D['trees'].items() if v[1] & (1<<(c['class']-1))],key=lambda z:z[1][2])
    out=''
    codes=[]
    for tid,t in trees:
        nodes=sorted((v[1],v[2],i) for i,v in sheet.N.items() if v[0]==tid)
        code=''.join(str(ranks.get(i,[0,0,0])[2]) for _,_,i in nodes)
        codes.append(code.rstrip('0') or '0')
        out+=row(sheet.icon(t[3])+e(t[0]),sum(map(int,code)))
        for _,_,i in nodes:
            if i not in ranks:continue
            data=ranks[i]
            desc=sheet.I['effects'].get(str(sheet.N[i][5][data[2]-1]),[data[6]])[0]
            title=e(data[4])+f' · {data[2]}/{data[3]}'
            out+=inspect_button('ascitem',title,sheet.icon(data[5])+'<span>'+title+'</span>',e(desc))
    if len(codes)==3 and modules.enabled('talents') and 1<=c['level']<=70 and sum(sum(map(int,v)) for v in codes)<=max(c['level']-9,0):
        out+='<a href="/guide/talents/#'+'.'.join([classes[c['class']].lower(),str(c['level']),*codes])+'">Open build</a>'
    return out or 'Talent catalog unavailable'

def compare(query,args,classes,races,origin):
    import directory7
    names=[args.get(k,'').strip()[:12] for k in ('left','right')]
    out='<form class="filters7" action="/armory/compare/">'+picker('First character','left',names[0])+picker('Second character','right',names[1])+'<button>Compare</button></form>'
    if not all(names):return out+'<p>Choose two public characters from this realm.</p>'
    rows=query('SELECT p.*,i.gender FROM portal_characters p JOIN sheet_identity i ON p.guid=i.guid WHERE p.name IN %s LIMIT 2',(tuple(names),))
    byname={r['name'].casefold():r for r in rows}
    if any(n.casefold() not in byname for n in names):return out+'<p>Check both public character names.</p>'
    a,b=[byname[n.casefold()] for n in names]
    if a==b:return out+'<p>Select two different characters.</p>'
    url=origin+'/armory/compare/?'+urlencode(dict(zip(('left','right'),names)))
    out+=f'<button data-copy="{e(url)}">Copy comparison link</button><span role="status"></span>'
    ids=(a['guid'],b['guid'])
    def optional_reader(sql,args):return optional(query,sql,args)
    def group(view):
        result=defaultdict(list)
        reader=query if view.startswith('sheet_') else optional_reader
        for r in reader('SELECT * FROM '+view+' WHERE guid IN %s',(ids,)):result[r['guid']].append(r)
        return [result[k] for k in ids]
    def pair(label,vs,numeric=False):
        delta=''
        if numeric and None not in vs:
            diff=vs[1]-vs[0]
            if diff:delta=f'<small>Δ {diff:+.2f}</small>'
        return '<div class="duo"><b>'+e(label)+'</b>'+''.join('<div>'+str(v if v is not None else '—')+'</div>' for v in vs)+delta+'</div>'
    out+=pair('Adventurers',[directory7.person(c,classes,races) for c in (a,b)])+'<p>Δ shows the second value minus the first. A dash means no saved value.</p>'
    kits=[{r['slot']:r for r in equipped(query,k)} for k in ids]
    for kit in kits:enrich(kit)
    gems=gear.gem_names(query,[r for kit in kits for r in kit.values()])
    out+=pair('Item level',[average(k) for k in kits],True)+f'<small>{METHOD}</small>'
    out+=heading('Active talent builds')+pair('Ranks',[build(c,s,classes) for c,s in zip((a,b),group('sheet_spell'))])
    specs=group('sheet_identity')
    if any(r and (r[0].get('spec_count') or 1)>1 for r in specs):
        other=[]
        for c,identity,talents in zip((a,b),specs,group('sheet_talent')):
            info=identity[0] if identity else {}
            off=[r for r in talents if r['spec']==1-(info.get('active_spec') or 0)]
            other.append(build(c,off,classes) if info.get('spec_count')==2 and info.get('active_spec') in (0,1) else '—')
        out+='<details><summary>Secondary builds</summary>'+pair('Ranks',other)+'</details>'
    out+=heading('Equipment')
    for s,label in enumerate(SLOTS):
        out+=pair(label,[item(k.get(s),s,classes,gems) for k in kits])
    out+=heading('Saved statistics')
    for view,keys in [('sheet_snapshot','maxhealth maxpower1 strength agility stamina intellect spirit armor attackPower rangedAttackPower critPct rangedCritPct spellPower dodgePct parryPct blockPct resArcane resFire resFrost resNature resShadow'),('asc_identity','totalKills spellCritPct')]:
        saved=[(r or [{}])[0] for r in group(view)]
        for key in keys.split():
            vals=[r.get(key) for r in saved]
            if key=='maxpower1':vals=[None if c['class'] in (1,4) else v for c,v in zip((a,b),vals)]
            label={'totalKills':'Lifetime HK','maxhealth':'Max health','maxpower1':'Max mana','spellPower':'Healing bonus','spellCritPct':'Spell crit (base) %'}.get(key,re.sub('([A-Z])',r' \1',key).replace('Pct','%').capitalize())
            if any(v is not None for v in vals):out+=pair(label,vals,True)
    out+=heading('Professions')
    skills=[{s['skill']:s for s in rows} for rows in group('sheet_skills')]
    for k in sorted(set(skills[0])|set(skills[1])):
        name,cat,_=sheet.D['skills'].get(str(k),['',0,0])
        if cat==11 or k in (129,185,356):out+=pair(name,[f"{s[k]['value']} / {s[k]['max']}" if k in s else None for s in skills])
    if not modules.enabled('pvp'):return inspect_panel(out)
    teams=group('sheet_competition')
    for bracket in (2,3,5):
        out+=pair(f'{bracket}v{bracket} personal rating',[next((t['personal_rating'] for t in ts if t['type']==bracket),None) for ts in teams],True)
    return inspect_panel(out)

@lru_cache(maxsize=48)
def ranking(query,sql,params,bucket):
    return query(sql,params)

def champions(query,args,classes,races):
    import directory7
    kinds={'kills':'Lifetime honorable kills','gear':'Equipped item level',**{str(n):f'{n}v{n} Arena' for n in (2,3,5)}}
    if not modules.enabled('pvp'):kinds={'gear':kinds['gear']}
    if modules.enabled('achievements') and capability(query,'asc_awards'):kinds['awards']='Resolved achievement points'
    if modules.enabled('guilds') and capability(query,'asc_progress'):kinds['progress']='Guild raid completions'
    key=args.get('ladder','kills')
    if key not in kinds:key=next(iter(kinds))
    team=key.isdigit()
    guild=key=='progress'
    page=bounded(args.get('page'))
    url='/armory/champions/'
    params={}
    def select(field,label,opts):
        opts={str(k):v for k,v in opts.items()}
        v=args.get(field,'')
        params[field]=v if v in opts else next(iter(opts))
        return f'<label>{label}<select name="{field}">'+''.join(f'<option value="{e(k)}" {"selected" if params[field]==k else ""}>{e(v)}</option>' for k,v in opts.items())+'</select></label>'
    out=f'<form class="filters7" action="{url}">'+select('ladder','Standings',kinds)
    if not guild:
        out+=select('faction','Faction',{'':'Both','Alliance':'Alliance','Horde':'Horde'})+select('class','Class',{'':'All',**classes})+select('race','Race',{'':'All',**races})
        for field,label in [('min','Min level'),('max','Max level')]:
            v=args.get(field,'')
            params[field]=v if re.fullmatch('[1-9][0-9]?',v) else ''
            out+=f'<label>{label}<input name="{field}" type="number" min="1" max="99" value="{params[field]}"></label>'
    out+='<button>Show rankings</button></form>'
    mode=os.getenv('ARMORY_RANK_MODE','exclude') if modules.enabled('bots') else 'exclude'
    note={'bots':'Only registered random bots.','mixed':'Mixed standings include registered random bots.'}.get(mode,'Registered random bots are excluded.')
    if not modules.enabled('bots'):note=''
    if not guild:
        out+=f'<p>{realm()} · Public profiles only. {note} Registration data cannot certify human play. Rankings refresh every minute.</p>'
    if key=='gear':out+='<p>'+METHOD+'</p>'
    if team:out+='<p>Filters match any public team member. Only teams with recorded season games qualify.</p>'
    if not capability(query,'asc_identity'):return out+'<p>Ranking data is unavailable.</p>'
    cond=['a.eligible=1']
    vals=[]
    if mode!='mixed':cond.append('a.registered_bot=1' if mode=='bots' else 'COALESCE(a.registered_bot,0)=0')
    exclude=tuple(int(x) for x in os.getenv('ARMORY_EXCLUDE_GUIDS','').split(',') if x.isdigit())
    if exclude:
        cond.append('p.guid NOT IN %s')
        vals.append(exclude)
    if team:
        allowed=' AND '.join(cond).replace('a.','z.').replace('p.guid','z.guid')
        cond.append(f'NOT EXISTS(SELECT 1 FROM sheet_competition y JOIN asc_identity z ON y.guid=z.guid WHERE y.arenateamid=r.arenateamid AND NOT ({allowed}))')
        if exclude:vals.append(exclude)
    for k,expr in [('class','p.class='),('race','p.race='),('min','p.level>='),('max','p.level<=')]:
        if params.get(k):
            cond.append(expr+'%s')
            vals.append(int(params[k]))
    if params.get('faction'):
        cond.append('p.race '+('IN' if params['faction']=='Alliance' else 'NOT IN')+' (1,3,4,7,11)')
    base=' FROM portal_characters p JOIN asc_identity a ON p.guid=a.guid JOIN sheet_identity i ON p.guid=i.guid '
    who='p.guid,p.name,p.level,p.class,p.race,i.gender,a.registered_bot'
    tail=''
    if guild:
        sql='SELECT d.guildid,MAX(d.guild) name,SUM(r.completed) score FROM asc_progress r JOIN (SELECT DISTINCT guildid,guild FROM sheet_directory) d ON d.guildid=r.guildid WHERE r.completed BETWEEN 0 AND r.bosses GROUP BY d.guildid'
        vals=[]
    else:
        if team:
            base+=' JOIN sheet_competition r ON p.guid=r.guid '
            cond+=['r.type=%s','r.games_season>0']
            vals.append(int(key))
            who='DISTINCT r.arenateamid,r.team name,r.games_season,r.wins_season'
            score='r.rating'
        elif key=='gear':
            base+=' JOIN portal_gear_i5 g ON p.guid=g.guid '
            cond.append('g.slot NOT IN (3,18)')
            score='ROUND(AVG(g.ItemLevel),2)'
            tail=' GROUP BY '+who+' HAVING COUNT(*)=COUNT(g.ItemLevel) AND MIN(g.ItemLevel)>0'
        elif key=='awards':
            base+=' JOIN asc_awards w ON w.guid=p.guid '
            score='SUM(w.Points)'
            tail=' GROUP BY '+who+' HAVING SUM(w.Points)>0'
        else:
            score='a.totalKills'
            cond.append('a.totalKills>0')
        sql='SELECT '+who+','+score+' AS score'+base+' WHERE '+' AND '.join(cond)+tail
    sql+=' ORDER BY score DESC,name LIMIT 21 OFFSET %s'
    rows=ranking(query,sql,tuple(vals+[(page-1)*20]),int(time.time()//60))
    out+=heading(kinds[key])
    for pos,r in enumerate(rows[:20],1+(page-1)*20):
        if team or guild:
            path='guild' if guild else 'arena'
            k=r['guildid' if guild else 'arenateamid']
            who=f'<a href="/armory/{path}/{k}/">{e(r["name"])}</a>'
            if team:who+=f' · {r["wins_season"]} wins / {r["games_season"]} games'
        else:
            who=directory7.person(r,classes,races)+(' · Registered bot' if modules.enabled('bots') and r['registered_bot'] else '')
        out+=f'<div class="match7"><div><strong>#{pos}</strong>{who}</div><b>{r["score"]}</b></div>'
    if not rows:out+='<p>No qualifying records for these filters.</p>'
    return out+directory7.pager(url,params,'page',page,len(rows)>20)

def spell_gear(items):
    """Only fixed, self-targeted equip effects. Do not infer player totals."""
    totals=Counter()
    for r in items.values():
        for i in range(1,6):
            if r.get('spelltrigger_'+str(i))!=1:continue
            key=str(r.get('spellid_'+str(i)))
            for aura,mask,amount in CAT.get('bonuses',{}).get(key,[]):
                if aura==85 and mask==0 and amount>0:totals['Mana per 5 seconds']+=amount
                if aura==135 and amount>0:totals['Healing']+=amount
                if aura not in (13,123):continue
                label=' damage' if aura==13 else ' penetration'
                for school,name in enumerate(gear.SCHOOLS[1:],1):
                    if mask & (1<<school):
                        totals[name+label]+=amount if aura==13 else -amount
    if not totals:return ''
    return heading('Fixed equip effects')+''.join(row(e(name),f'{amount:+d}') for name,amount in sorted(totals.items()))+'<small>Identified item effects only. School totals include effects covering multiple schools. Excludes gems, enchantments, bonuses from sets and temporary buffs.</small>'
