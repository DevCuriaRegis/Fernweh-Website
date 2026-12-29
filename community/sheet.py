"""Character inspection from public views, TBC client tables and equipped templates."""
import portraits
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from html import escape as e
from urllib.parse import quote, parse_qs
from collections import defaultdict
from bisect import bisect_right

import settings
import talent_resolution
import talent_pack

def _optional(name, default):
    try:
        data=settings.metadata(name,default)
        if not all(type(data[k]) is type(v) for k,v in default.items()):
            raise ValueError('Catalog structure')
        return data
    except (OSError,TypeError,ValueError,RecursionError):
        import logging
        logging.getLogger(__name__).warning('Check local %s.json catalog.',name)
        return default

D=_optional('sheet',{'icons':[],'trees':{},'titles':{},'skills':{},'talents':{},'fac':{}})
I=_optional('inspect7',{'ratios':[0]*4000,'nodes':{},'flags':{},'effects':{}})
ALIASES,TALENT_ISSUE=talent_pack.load(D,I,settings.metadata)
N={} if TALENT_ISSUE else {int(k):v for k,v in I['nodes'].items()}
TALENT_UNAVAILABLE='Talent details unavailable for this realm.'

def talent_ready(cl):
    return not TALENT_ISSUE and sum(bool(v[1] & (1<<(cl-1))) for v in D['trees'].values())==3

def talent_ranks(spells):
    return talent_resolution.resolve(D['talents'], ALIASES, spells)

TABS=dict(profile='Overview',equipment='Equipment',statistics='Statistics',talents='Talents',skills='Professions &amp; Skills',reputation='Reputation',arena='PvP',guild='Guild',achievements='Achievements',collections='Collections')
RACE={1:0,3:1,7:2,4:3,11:4,6:8,5:9,8:10,2:11,10:12}

def icon(n):
    return f'<img class="sigil" src="/armory/_icons/i6{n}.png" alt="">' if n in D['icons'] else ''

def row(k,v):
    return f'<div class="pair"><span>{k}</span><b>{v if v is not None else "—"}</b></div>'

def bar(value,cap):
    return f'<progress value="{max(0,min(cap,value))}" max="{cap}" aria-label="{value} / {cap}"></progress>' if cap else ''

def heading(x):
    return '<h3 class="gilt">'+e(x)+'</h3>'

def profile(c,env,items,html,query,classes,races):
    import directory7 as directory,ascension as asc
    from skills7 import skills_page
    def fetch(view):
        return query('SELECT * FROM sheet_'+view+' WHERE guid=%s',(c['guid'],))
    x=fetch('identity')[0]
    path='/armory/'+quote(c['name'])+'/'
    tab=parse_qs(env.get('QUERY_STRING',''),max_num_fields=8).get('section',['profile'])[0]
    import realm_modules as modules
    tabs={k:v for k,v in TABS.items() if modules.enabled({'arena':'pvp','guild':'guilds','achievements':'achievements','collections':'ascension'}.get(k))}
    if tab not in tabs:tab='profile'
    links=''
    for key,title in tabs.items():
        current=' aria-current="page"' if key==tab else ''
        links+=f'<a href="{path}?section={key}"{current}>{title}</a>'
    guild=next(iter(fetch('guild')),None) if modules.enabled('guilds') else None
    glink=f'<a href="/armory/guild/{guild["guildid"]}/">〈{e(guild["guild"])}〉</a>' if guild else ''
    race,cl=c['race'],c['class']
    faction=portraits.PACK.sides.get(race,'neutral').title()
    portrait=portraits.face({**c,**x},'profile')
    title=D['titles'].get(str(x['chosenTitle']),['',''])[x['gender']] if x['gender'] in (0,1) else ''
    name=title.replace('%s',c['name']) if '%s' in title else c['name']
    top=f'''<nav class="folio" aria-label="Character sections">{links}</nav>
    <header class="hero6 frame">{portrait}
    <div><h1>{e(name)}</h1>{glink}<div>Level {c['level']} {races.get(race,"Unknown race")} {classes.get(cl,"Adventurer")}</div></div>
    <div class="realm6">{asc.realm()}<br>{faction}</div></header>'''
    extra=next(iter(asc.optional(query,'SELECT * FROM asc_identity WHERE guid=%s',(c['guid'],))),{})
    x.update(extra)
    rank=' · '+e(guild['rname']) if guild and guild.get('rname') else ''
    gender={0:'Male',1:'Female'}.get(x['gender'],'')
    avg=asc.average(items)
    badge=faction
    import discovery
    if faction!='Neutral':top=top.replace(f'<br>{faction}',f'<br>{discovery.banner(race)} {faction}')
    top=top.replace('class="hero6 frame"',f'class="hero6 frame class{cl} {badge}"').replace('Fernweh<br>',asc.realm()+'<br>')
    top+=f'''<div class="ascmeta"><span>{gender}{rank}</span><strong title="{asc.METHOD}">Equipped item level · {avg if avg is not None else "—"}</strong>
       <a href="{path}?section=talents">View talents</a><a href="/armory/compare/?left={quote(c['name'])}">Compare ›</a></div>'''
    body=''
    if tab=='equipment':body=asc.equipment_page(items,query,classes)
    elif tab=='achievements':body=asc.awards(query,c,env)
    elif tab=='collections':body=asc.collections(query,c,x,extra)
    elif tab=='guild':
        if guild:
            profile_data=directory.guild_page(query,guild['guildid'],env,classes,races,c['name'])
        else:profile_data=None
        body=profile_data[1] if profile_data else f'<section class="bracket7"><h3>{directory.crest("⚜")}Guild membership</h3><p>{e(c["name"])} has not joined a guild.</p></section>'
    elif tab=='arena':
        body=row('Lifetime honorable kills',extra.get('totalKills'))+directory.arena_tab(fetch('competition'))
    elif tab=='reputation':
        body=reputation(fetch('reputation'),race,cl)
    elif tab in ('profile','skills','talents','statistics'):
        skills=defaultdict(list)
        learned=fetch('skills')
        known=fetch('spell')
        for sk in learned:
            desc=D['skills'].get(str(sk['skill']))
            if desc:skills[desc[1]].append((*desc,sk['value'],sk['max']))
        if tab=='skills':
            body=skills_page(learned,known)
        else:
            trees=[] if TALENT_ISSUE else sorted([(int(k),v) for k,v in D['trees'].items() if v[1] & (1<<(cl-1))],key=lambda z:z[1][2])
            active=x['active_spec'] or 0
            specs={active:known} if talent_ready(cl) and x['spec_count'] in (1,2) and active in range(x['spec_count']) else {}
            if specs and (x['spec_count'] or 1)>1:
                specs[1-active]=[t for t in query('SELECT * FROM sheet_talent WHERE guid=%s',(c['guid'],)) if t['spec']==1-active]
            talent='' if specs else '<p>'+TALENT_UNAVAILABLE+'</p>'
            preferred=''
            for spec,spells in specs.items():
                ranks=defaultdict(dict)
                for t in talent_ranks(spells).values():
                    ranks[t[1]][t[0]]=t
                pts=[sum(t[2] for t in ranks[k].values()) for k,_ in trees]
                label='Active' if spec==active else 'Secondary'
                dual=tab=='talents' and len(specs)>1
                if dual:
                    expanded=' open' if spec==active else ''
                    talent+=f'<details name="specialization"{expanded}><summary>{label} specialization · {" / ".join(map(str,pts))}</summary>'
                else:talent+=heading(label+' specialization')
                if pts and max(pts) and pts.count(max(pts))==1:
                    tree=trees[pts.index(max(pts))][1]
                    talent+=icon(tree[3])+e(tree[0])
                    if spec==active:preferred=tree[0]
                elif not sum(pts):talent+='No points allocated'
                else:talent+='Hybrid'
                talent+='<div class="trees">'+''.join(f'<span>{icon(v[3])}{e(v[0])} <b>{p}</b></span>' for (_,v),p in zip(trees,pts))+'</div>'
                talent+=f'<p>{sum(pts)} points allocated</p>'
                if tab=='talents':
                    if modules.enabled('talents') and 1<=c['level']<=70 and sum(pts)<=max(c['level']-9,0):
                        codes=[]
                        for k,_ in trees:
                            data=sorted(((v[1],v[2],tid) for tid,v in N.items() if v[0]==k))
                            codes.append(''.join(str(ranks[k].get(tid,[0,0,0])[2]) for _,_,tid in data).rstrip('0') or '0')
                        link='.'.join([classes[cl].lower(),str(c['level']),*codes])
                        talent+=f'<p><a class="button" href="/guide/talents/#{link}">Open in Talent Calculator</a> <button type="button" data-build="/guide/talents/#{link}">Copy build link</button><span role="status"></span></p>'
                    talent+=f'<p><a href="/armory/compare/?left={quote(c["name"])}">Compare talent builds ›</a></p>'
                    talent+=forest(trees,ranks,pts,spec,c['level'])
                    if dual:talent+='</details>'
            if tab=='talents':body=inspect_panel(talent)
            else:
                panel=stats(cl,x,items,skills,talent,skills_page(learned,known,path),preferred,c['level'],next(iter(fetch('snapshot')),{}),tab=='statistics')
                if tab=='statistics':
                    return f'<div class="sheet6">{top}<section class="page6">'+panel+'</section></div>'
                body=re.sub(r'<img class="avatar mage"[^>]*>',lambda m:panel,html)
                body+='<div class="origin6">Saved values · Base and gear shown separately. Gear ratings and weapon values exclude enhancements and effects. Inspect underlined values for details. — Unavailable.</div>'
                if guild:
                    aside=directory.sidebar(query,guild,c,path,env,classes)
                    body=f'<div class="withguild"><div>{body}</div>{aside}</div>'
    return f'<div class="sheet6">{top}<section class="page6">{body}</section></div>'

def stats(cl,x,items,skills,talent,prof,tree,level,saved,expanded=False):
    def total(k):return sum(i.get(k) or 0 for i in items.values()) if all(i.get(k) is not None for i in items.values()) else None
    power,key={1:('Rage','power2'),4:('Energy','power4')}.get(cl,('Mana','power1'))
    resources=''
    for n,v in [('Health',x['health']),(power,x[key]/10 if cl==1 else x[key])]:
        resources+=f'<div class="vital {n}">{n} <b>{v:g}</b></div>'
    defense=next((s[3] for s in skills[6] if s[0]=='Defense'),None)
    def weapon(slot):
        w=items.get(slot,{})
        dmg=' + '.join(f'{w["dmg_min"+str(j)]:g}–{w["dmg_max"+str(j)]:g}' for j in range(1,6) if w.get(f'dmg_max{j}'))
        return row('Damage',dmg or None)+row('Speed',f"{w['delay']/1000:.2f} s" if w.get('delay') else None)
    def rating(*ids):
        if any('stat_type1' not in i or not i.get('entry') for i in items.values()):return None
        return sum(i[f'stat_value{j}'] for i in items.values() for j in range(1,11) if i.get(f'stat_type{j}') in ids)
    def snapshot(field):
        v=saved.get(field)
        if v is None:return None
        return f'{v:.2f}%' if field.endswith('Pct') else v
    def stat(label,val,detail):
        return inspect_button('reading',e(label)+' · '+str(val if val is not None else 'Unavailable'),f'<span>{e(label)}</span><strong>{val if val is not None else "—"}</strong>',detail)
    base=''
    for name,key,num in zip(['Strength','Agility','Stamina','Intellect','Spirit'],['str','agi','sta','inte','spi'],[4,3,7,5,6]):
        v=snapshot(name.lower())
        gear=rating(num)
        detail=row('Race &amp; level',x[key])+row('Gear templates',gear)+row('Saved total',v)
        base+=stat(('Base ' if v is None else '')+name,x[key] if v is None else v,detail)
    armor=stat('Armor' if saved else 'Gear armor',snapshot('armor') if saved else total('armor'),row('Gear templates',total('armor'))+row('Saved armor',snapshot('armor')))
    base+=armor
    def rated(label,cr,*ids):
        v=rating(*ids)
        detail=row('Gear rating',v)
        if v is not None and cr is not None:
            index=100*cr+min(level,100)-1
            ratio=I['ratios'][index] if 0<=index<len(I['ratios']) else None
            if type(ratio) in (int,float) and ratio>0:detail+=row(f'At level {level}',f'{v/ratio:.2f}%')
        return stat(label+' rating',v,detail+'Item templates only. Excludes gems, enchants and effects.')
    def combat(i):

        return ''.join(rated(n,k+i,j+i,*([z] if i!=2 else [])) for n,k,j,z in [('Hit',5,16,31),('Crit',8,19,32),('Haste',17,28,36)])
    resist=''.join(row(('' if saved else 'Gear ')+s,snapshot('res'+s) if saved else total(s.lower()+'_res')) for s in ('Arcane','Fire','Nature','Frost','Shadow'))
    def hand(slot,label):
        return weapon(slot).replace('Damage',label).replace('Speed',label+' speed') if items.get(slot,{}).get('class')==2 else ''
    groups={'Base Stats':base,
            'Melee':hand(15,'Main hand')+hand(16,'Off hand')+row('Base attack power',snapshot('attackPower'))+row('Crit chance',snapshot('critPct'))+combat(0)+rated('Expertise',None,37),
            'Ranged':hand(17,'Ranged')+row('Base ranged AP',snapshot('rangedAttackPower'))+row('Crit chance',snapshot('rangedCritPct'))+combat(1),
            'Spell':row('Healing bonus',snapshot('spellPower'))+combat(2)+row('More detail','Statistics tab'),
            'Defense':armor+row('Defense skill',defense)+rated('Defense',None,12)+''.join(row(n,snapshot(n.lower()+'Pct'))+rated(n,j,j+11) for j,n in enumerate(['Dodge','Parry','Block'],2))+row('Gear block value',total('block'))+rated('Resilience',None,35),
            'Resistances':resist,'Resources':resources+(row('Max health',snapshot('maxhealth'))+row('Max '+power,snapshot('max'+key)) if saved and cl!=1 else row('Max health',snapshot('maxhealth')))}
    if expanded:
        groups['Spell']=row('Saved spell crit field',f"{x['spellCritPct']:.2f}%" if x.get('spellCritPct') is not None else None)+row('Healing bonus',snapshot('spellPower'))+combat(2)
        import ascension
        groups['Spell']+=ascension.spell_gear(items)
        if saved and saved.get('armor') is not None and 1<=level<=70:
            # Equal-level TBC attacker, armor before penetration.
            armor_value=max(0,saved['armor'])
            constant=400+85*level+max(0,level-59)*382.5
            mitigation=min(.75,armor_value/(armor_value+constant))
            groups['Defense']+=row('Estimated physical reduction',f'{mitigation:.2%}')
        note='Saved totals where available. Ratings, weapon damage, speed and block value use equipment templates only, excluding enchants, gems and triggered effects. Armor reduction assumes an equal-level attacker before penetration. The saved spell crit field is not school-specific.'
        return inspect_panel('<p>'+note+'</p><div class="ascgrid">'+''.join('<article>'+heading(n)+content+'</article>' for n,content in groups.items())+'</div>')
    def column(default,side):
        options=panels=''
        for i,(n,content) in enumerate(groups.items()):
            options+=f'<option value="{i}"{" selected" if n==default else ""}>{n}</option>'
            panels+=f'<div class="stat{i}">{content}</div>'
        return f'<div class="choices"><select aria-label="{side} statistics">{options}</select>{panels}</div>'
    right='Defense' if tree=='Protection' else 'Ranged' if cl==3 else 'Melee' if cl in (1,4) or tree in ('Enhancement','Feral Combat','Retribution') else 'Spell'
    return f'''<div class="middle6"><div class="summary6"><div>{talent}{heading("Primary professions")}{prof or "None learned"}</div><div class="res6">{heading("Resistance")}{resist}</div></div>
    <div class="vitals">{resources}</div><div class="twins">{column("Base Stats","Left")}{column(right,"Right")}</div></div>'''

def inspect_panel(body):
    return '<div class="equipment inspection">'+body+'</div>'

def inspect_button(kind,title,face,detail):
    return f'<button type="button" class="slot {kind}" aria-label="{title}">{face}</button><div class="tooltip" role="tooltip" popover><strong>{title}</strong>{detail}</div>'

def forest(trees,ranks,pts,spec,level):
    out='<div class="forest">'
    for idx,(k,v) in enumerate(trees):
        uid=f'tree{spec}-{idx}'
        out+=f'<input type="radio" id="{uid}" name="tree{spec}" value="{idx}" {"checked" if not idx else ""}><label for="{uid}">{e(v[0])}</label>'
    for idx,((k,v),points) in enumerate(zip(trees,pts)):
        def rank(t):return ranks[k].get(t,[0,0,0])[2]
        nodes=paths=''
        for tid,(tab,y,x,dep,need,ids) in N.items():
            if tab!=k:continue
            r=rank(tid)
            maximum=len(ids)
            spell=D['talents'][str(ids[0])]
            name=e(spell[4])
            art=icon(spell[5])
            req=f'{y*5} points in {e(v[0])}' if y else 'Level 10'
            if dep:
                _,dy,dx,_,_,dids=N[dep]
                req+=f' · {e(D["talents"][str(dids[0])][4])} {need}/{len(dids)}'
                paths+=f'<path d="M{dx*100+50} {dy*100+50} H{x*100+50} V{y*100+50}" class="line{int(rank(dep)>=need)}"/>'
            state='full' if r==maximum else 'partial' if r else 'locked' if level<10 or points<y*5 or rank(dep)<need and dep else 'open'
            detail=art+f' Rank {r} / {maximum}'
            for i,label in [(r,'Current rank'),(r+1,'Next rank' if r else 'First rank')]:
                if 1<=i<=maximum:
                    desc,meta=I['effects'][str(ids[i-1])]
                    detail+=f'<h3>{label} · {e(meta)}</h3>{e(desc) or "Effect unavailable."}'
            detail+='<h3>Requires</h3>'+req
            face=art+f'<small>{r}/{maximum}</small>'
            nodes+=inspect_button(f'node {state} x{x} y{y}',f'{name} · {r}/{maximum} · {state}',face,detail)
        out+=f'<section class="branch branch{idx}"><div>{icon(v[3])}{e(v[0])} · {points}</div><div class="canopy"><svg viewBox="0 0 400 900" preserveAspectRatio="none" aria-hidden="true">{paths}</svg>{nodes}</div></section>'
    return out+'</div>'

def reputation(rows,race,cl):
    if not I['flags'] or not I['flags'].keys()<=D['fac'].keys():return '<p>Reputation catalog unavailable.</p>'
    bands=[-42000,-6000,-3000,0,3000,9000,21000,42000,43000]
    names='Hated Hostile Unfriendly Neutral Friendly Honored Revered Exalted'.split()
    groups=defaultdict(list)
    records={str(r['faction']):r for r in rows}
    for k,flags in I['flags'].items():
        name,parent,m=D['fac'][k]
        rec=records.get(k,{})
        i=next((j for j in range(4) if (not m[j] or m[j]&(1<<(race-1))) and (not m[j+4] or m[j+4]&(1<<(cl-1)))),None)
        default=flags[i] if i is not None else 0
        visible=default|rec.get('flags',0)
        if not visible&1 or visible&12 or not name or re.search('test|unused|dummy',name,re.I):continue
        base=m[i+8] if i is not None else 0
        if base>=2**31:base-=2**32
        delta=rec.get('standing',0)
        if delta>=2**31:delta-=2**32
        v=min(42999,max(-42000,base+delta))
        j=bisect_right(bands,v)-1
        val,cap=v-bands[j],bands[j+1]-bands[j]
        group=D['fac'].get(str(parent),['Other factions'])[0]
        progress=f'{val:,} / {cap:,}' if j<7 else 'Complete'
        face=f'<span>{e(name)} <strong>{names[j]}</strong> · {progress}</span>'+bar(val if j<7 else cap,cap)
        info=row('Starting reputation',base)+row('Change',f'{delta:+,}')+row('Standing',f'{v:,}')
        info+=row('To '+names[j+1],f'{cap-val:,}') if j<7 else row('Maximum','42,999')
        groups[group].append((name,inspect_button(f'faction band{j}',e(name)+' · '+names[j],face,info)))
    return inspect_panel(''.join(f'<details open><summary>{e(g)} · {len(lines)}</summary>'+''.join(line for _,line in sorted(lines))+'</details>' for g,lines in sorted(groups.items())) or 'No visible standings recorded.')
