import json
from collections import defaultdict
from html import escape as e
from pathlib import Path
from sheet import D,icon,row,bar,inspect_button,inspect_panel

import settings
RANK,RECIPE,ITEM,SPECIAL=settings.metadata('trades',[{}, {}, {}, {}])
LABELS={11:'Primary professions',9:'Secondary professions',6:'Weapon skills',95:'Defense',8:'Armor proficiency',762:'Riding',633:'Lockpicking',7:'Class skills',220:'Racial skills',10:'Languages'}

def skills_page(records,spells,compact=''):
    if not D['skills']:return 'Skill catalog unavailable.'
    import ascension
    racial={v[0]:v[1] for spell in spells if (v:=ascension.CAT.get('racial',{}).get(str(spell['spell'])))}
    specialties=defaultdict(list)
    ranks={}
    books=defaultdict(list)
    groups=defaultdict(list)
    for spell in spells:
        key=str(spell['spell'])
        if key in SPECIAL:
            trade,specialty=SPECIAL[key]
            specialties[trade].append(specialty)
        if key in RANK:
            skill,step,title=RANK[key]
            ranks[skill]=max(ranks.get(skill,(0,'')),(step,title))
        if not compact and key in RECIPE:
            skill,needed,name,mats,product=RECIPE[key]
            books[skill].append((name,needed,mats,product))
    for sk in records:
        k=sk['skill']
        name,cat,art=D['skills'].get(str(k),('',0,0))
        if cat not in LABELS or k==769 or name.startswith('Pet -'):continue
        if k in (95,762,633):cat=k
        elif cat==9 and k not in (129,185,356):
            if 'Racial' not in name:continue
            cat=220
        if compact and cat!=11:continue
        v,m=sk['value'],sk['max']
        rank=ranks.get(k,(0,''))[1]
        detail=row('Learned',v)+row('Maximum',m)
        if k in racial:detail+=row('Learned racial bonus',f'+{racial[k]}')
        if rank:detail+=row('Training',e(rank))
        if (cat in (6,95,633) and k not in (118,473)) or k==40:
            detail+='The skill limit rises with character level.'
        elif cat in (11,9,762):detail+='The limit follows your training.'
        elif m==1:detail+='Learned proficiency.'
        label=e(name)
        if compact:
            groups[cat].append((name,f'<a class="trade7" href="{compact}?section=skills#skill{k}">'+row(icon(art)+label,f'{v} / {m}')+(e(rank) if rank else '')+bar(v,m)+'</a>'))
            continue
        face=icon(art)+f'<span>{label} <em>{e(rank)}</em></span><strong>{v} / {m}</strong>'+bar(v,m)
        html=inspect_button('skill7',f'{label} · {v} / {m}',face,detail)
        if cat in (9,11):
            html+=f'<a href="/guide/professions/ledger/?p={int(k)}&amp;start={int(v)}">Plan from {int(v)}</a>'
        if specialties[k]:html+='<p>'+e(' · '.join(sorted(specialties[k])))+'</p>'
        if books[k]:
            html+=f'<details class="recipes7"><summary>Learned recipes · {len(books[k])}</summary>'
            for title,needed,mats,product in sorted(books[k]):
                req=f' · {needed} skill' if needed else ''
                html+=f'<details><summary>{e(title)}{req}</summary>'
                if product:html+=row('Creates',e(ITEM.get(str(product),'Unknown item')))
                html+='Reagents · '+', '.join(f'{q} × {e(ITEM.get(str(a),'Unknown item'))}' for a,q in mats)+'</details>'
            html+='</details>'
        groups[cat].append((name,f'<div id="skill{k}">{html}</div>'))
    if compact:return ''.join(h for _,h in sorted(groups[11]))
    out='<p>Learned skill / current limit · Bonuses from gear and effects are excluded.</p>'
    for cat,label in LABELS.items():
        if cat==11 and ascension.CAT.get('primary_limit'):
            label+=f" · realm limit {ascension.CAT['primary_limit']}"
        if not groups[cat] and cat not in (11,9):continue
        rows=''.join(h for _,h in sorted(groups[cat])) or f'<p>No {label.lower()} learned.</p>'
        out+=f'<details open class="skillbook7"><summary>{label} · {len(groups[cat])}</summary>{rows}</details>'
    return inspect_panel(out)
