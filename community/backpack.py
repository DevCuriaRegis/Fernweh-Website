"""Private character snapshots, attached only to the authenticated roster."""
from collections import defaultdict
from html import escape
from itertools import groupby
import ascension, equipment, re

def location(item):
    slot,bag=item['slot'],item['container_slot']
    if bag is not None:
        return (f'Bag {bag-18}' if bag<23 else f'Bank bag {bag-66}',str(slot+1))
    if slot<19:return 'Equipment',ascension.SLOTS[slot]
    if slot<23:return 'Bags',str(slot-18)
    if slot<39:return 'Backpack',str(slot-22)
    if slot<67:return 'Bank',str(slot-38)
    if slot<74:return 'Bank bags',str(slot-66)
    return 'Keyring',str(slot-85)

def card(item):
    label=location(item)[1]
    durability=(f" · {item['durability']}/{item['MaxDurability']} durability"
                if item['MaxDurability'] else '')
    icon=equipment.DATA['icons'].get(str(item['displayid']),'')
    if item['entry']==6948:icon='inv_misc_rune_01'
    art=(f'<img width="36" height="36" alt="" src="/armory/_icons/{icon}.png">'
         if icon in ascension.ICONS and re.fullmatch('[a-z0-9_-]+',icon)
         else '<span aria-hidden="true">✦</span>')
    title=escape(ascension.item_name(item))
    count=f" × {item['stackCount']}" if item['stackCount']>1 else ''
    return (f'<a class="pack-item" href="/database/item/{item["entry"]}/">'
            f'{art}<span>{title}{count}'
            f'<small>{label}{durability}</small></span></a>')

def snapshots(query,identity):
    items,quests=defaultdict(list),defaultdict(list)
    for row in query('CALL saved_inventory(%s,%s)',identity):items[row['hero']].append(row)
    for row in query('CALL saved_quests(%s,%s)',identity):quests[row['hero']].append(row)
    result={}
    for name in items.keys()|quests.keys():
        body='<details class="player7 pack"><summary>Saved inventory and quest log</summary>'
        for section,records in groupby(items[name],lambda row:location(row)[0]):
            body+=f'<h3>{section}</h3><div class="pack-grid">'+''.join(map(card,records))+'</div>'
        body+='<h3>Quest log</h3>'
        if not quests[name]:body+='<p>No active quests saved.</p>'
        for q in quests[name]:
            state={1:'Complete',3:'In progress',5:'Failed'}[q['status']]
            body+=f'<p><a href="/database/quest/{q["quest"]}/">{escape(q["Title"])}</a> · {state}</p>'
        result[name]=body+'<small>Private to your account. Changes appear after a game save.</small></details>'
    return result
