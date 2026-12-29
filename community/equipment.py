"""Presentation of equipped items only. All client strings are plain text."""
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).parent
import settings
DATA=settings.metadata('catalog',{'icons':{},'enchants':{},'sets':{},'spells':{}})
QUALITY = 'Poor Common Uncommon Rare Epic Legendary Artifact'.split()
STATS = {0:'Mana',1:'Health',3:'Agility',4:'Strength',5:'Intellect',6:'Spirit',7:'Stamina'}
RATINGS = ['Defense','Dodge','Parry','Block']
RATINGS += [f'{school} {kind}' for kind in ('Hit','Crit','Hit Taken','Crit Taken','Haste')
            for school in ('Melee','Ranged','Spell')]
RATINGS += ['Hit','Crit','Hit Taken','Crit Taken','Resilience','Haste','Expertise']
STATS.update({i:name+' Rating' for i,name in enumerate(RATINGS,12)})
SCHOOLS = ['Physical','Holy','Fire','Nature','Frost','Shadow','Arcane']
ARMOR = {1:'Cloth',2:'Leather',3:'Mail',4:'Plate',6:'Shield',7:'Libram',8:'Idol',9:'Totem'}
WEAPONS = {0:'Axe',1:'Two-handed axe',2:'Bow',3:'Gun',4:'Mace',5:'Two-handed mace',
           6:'Polearm',7:'Sword',8:'Two-handed sword',10:'Staff',13:'Fist weapon',
           15:'Dagger',16:'Thrown',18:'Crossbow',19:'Wand',20:'Fishing pole'}
COLORS = {1:'Meta',2:'Red',4:'Yellow',8:'Blue'}


def enchants(row):
    parts = (row.get('enchantments') or '').split()
    if len(parts)==33 and all(re.fullmatch('[0-9]{1,10}',x) for x in parts):
        return list(map(int,parts[::3]))


def enchant(key):
    return DATA['enchants'].get(str(key),['',0])


def gem_names(query, rows):
    ids = {enchant(k)[1] for row in rows for k in (enchants(row) or [])[2:5]} - {0}
    if not ids:
        return {}
    gems = query('SELECT entry,name FROM portal_gems_i5 WHERE entry IN %s',(tuple(ids),))
    return {r['entry']:r['name'] for r in gems}


def effect(key):
    name,desc = DATA['spells'].get(str(key),['',''])
    return desc or name or f'Spell #{key}'


def template(row, label, classes):
    kind = {2:WEAPONS,4:ARMOR}.get(row.get('class'),{}).get(row.get('subclass'))
    grip = {13:'One-hand',17:'Two-handed',23:'Held in off hand'}.get(row.get('InventoryType'))
    yield ' · '.join(filter(None,(label,grip,kind)))
    if row.get('ItemLevel') is not None:
        yield f"Item level {row['ItemLevel']}"
    if row.get('bonding'):
        yield {1:'Binds when picked up',2:'Binds when equipped',3:'Binds when used',4:'Quest item',5:'Quest item'}.get(row['bonding'],'Binding rule unavailable')
    if row.get('RequiredSkill'):
        yield 'Requires '+(row.get('trade') or 'skill #'+str(row['RequiredSkill']))+' '+str(row.get('RequiredSkillRank') or '')
    for key in ('armor','block'):
        if row.get(key):
            yield f'{row[key]} {key.title()}'
    total = 0
    for i in range(1,6):
        low,high = row.get(f'dmg_min{i}'),row.get(f'dmg_max{i}')
        if high and low is not None:
            school = row.get(f'dmg_type{i}')
            tag = SCHOOLS[school]+' ' if school in range(1,7) else ''
            yield f'{low:g}–{high:g} {tag}Damage'
            total += (low+high)/2
    if row.get('delay') and row['delay']>0 and total:
        speed = row['delay']/1000
        yield f'Speed {speed:.2f} · {total/speed:.1f} DPS'
    for i in range(1,11):
        stat,value = STATS.get(row.get(f'stat_type{i}')),row.get(f'stat_value{i}')
        if stat and value:
            yield f'{value:+d} {stat}'
    for school in SCHOOLS[1:]:
        value = row.get(school.lower()+'_res')
        if value:
            yield f'{value:+d} {school} Resistance'
    mask = row.get('AllowableClass')
    if mask and mask>0:
        allowed = [name for k,name in classes.items() if mask & (1<<(k-1))]
        if 0<len(allowed)<len(classes):
            yield 'Classes · '+', '.join(allowed)
    if row.get('RequiredLevel'):
        yield f"Requires level {row['RequiredLevel']}"
    for i in range(1,4):
        key = row.get(f'socketColor_{i}')
        if key:
            yield f"Socket {i} · {COLORS.get(key,'Color unavailable')}"
    if row.get('socketBonus'):
        key = row['socketBonus']
        yield ('Socket bonus · '+('active · ' if row['applied'] else 'inactive · ') if 'applied' in row else 'Socket bonus · ')+(enchant(key)[0] or f'#{key}')


def effects(row):
    for i in range(1,6):
        key = row.get(f'spellid_{i}')
        if key and key>0:
            trigger = {0:'Use',1:'Equip',2:'Chance on hit',5:'On carry'}.get(row.get(f'spelltrigger_{i}'),'Effect')
            yield trigger+' · '+effect(key)
    key = row.get('itemset')
    if key:
        name,bonuses = DATA['sets'].get(str(key),['',[]])
        yield 'Set · '+(name or f'#{key}')
        pieces=row.get('pieces',0)
        yield f'{pieces} equipped'
        for n,spell in bonuses:
            yield ('Active' if pieces>=n else 'Inactive')+f' ({n}) · '+effect(spell)


def instance(row,gems):
    maximum,current = row.get('MaxDurability'),row.get('durability')
    if maximum:
        yield f"Durability {current if current is not None else '?'}/{maximum}"
    ids = enchants(row)
    if ids is None:
        yield 'Enchantment information unavailable'
        return
    labels = ['Enchant','Temporary enchant','Gem 1','Gem 2','Gem 3','Applied bonus']+['Property']*5
    for i,key in enumerate(ids):
        if key:
            desc,gem = enchant(key)
            if '$' in desc:
                desc = ''
            title = ' · '.join(filter(None,(gems.get(gem),desc))) or f'Enchantment #{key}'
            yield labels[i]+' · '+title+(' · '+row['match'+str(i-1)] if 'match'+str(i-1) in row else '')
        elif 2<=i<=4 and row.get(f'socketColor_{i-1}'):
            yield labels[i]+' · Empty'


def equipment(items,sheet,slots,classes,gems):
    def button(match):
        idx,label = int(match[1]),match[2]
        slot = slots[idx]
        row = items.get(slot)
        quality = 'unknown'
        icon = ''
        if row:
            name = row.get('full_name') or row.get('name') or 'Unknown item'
            q = row.get('Quality')
            if q in range(7):
                quality = str(q)
            icon = 'inv_chest_fur' if row.get('displayid') == 1080 else DATA['icons'].get(str(row.get('displayid')))
            sections = [('Base item',template(row,label,classes)),('Effects and sets',effects(row)),
                        ('Equipped item',instance(row,gems))]
            if row.get('entry'):
                ident=int(row['entry'])
                sections_link=f'<a href="/database/item/{ident}/">Encyclopedia</a>'
            else:sections_link=''
            detail = QUALITY[q] if quality!='unknown' else 'Quality unavailable'
            detail+=' '+sections_link
            for title,lines in sections:
                lines = list(lines)
                if lines:
                    detail += '<h3>'+title+'</h3>'+''.join('<div>'+escape(line)+'</div>' for line in lines)
        else:
            name = 'Empty'
            detail = label
            if slot==16 and items.get(15,{}).get('InventoryType')==17:
                detail += ' · Two-handed weapon equipped'
        face = (f'<img width="40" height="40" alt="" src="/armory/_icons/{icon}.png">' if icon
                else '<b aria-hidden="true">'+('?' if row else '–')+'</b>')
        return f"""<button type="button" class="slot q{quality}" aria-label="{label} · {escape(name)}"
          popovertarget="item{idx}" aria-describedby="detail{idx}">{face}<span>{label}</span></button>
          <div class="tooltip q{quality}" id="item{idx}" popover role="dialog" aria-labelledby="title{idx}">
          <strong id="title{idx}">{escape(name)}</strong><div id="detail{idx}">{detail}</div>
          <button type="button" popovertarget="item{idx}" popovertargetaction="hide">Close</button></div>"""
    content,count = re.subn(
        r'<button type="button" class="slot [^"]+" [^>]*popovertarget="item(\d+)">.*?<span>(.*?)</span>.*?</div>',
        button,sheet,flags=re.S)
    if count!=19:
        raise ValueError('Invalid armory sheet')
    return '<div class="equipment frame">'+content+'<small>Hover, focus or tap a slot. Press Escape to close.</small>'
