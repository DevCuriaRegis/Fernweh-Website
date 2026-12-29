"""Read local catalog inputs for talent display. No database or network access."""
import hashlib
import json
from collections import Counter
from talent_resolution import compile_aliases


def fingerprint(talents):
    data = json.dumps(talents, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def validate(talents, pack):
    if pack['format'] != 'talent-chains/1' or pack['catalog'] != fingerprint(talents):
        raise ValueError('Regenerate talent_chains.json for this sheet.json')
    rows = pack['chains']
    if not isinstance(rows, list) or len(rows) > 65536:
        raise ValueError('Invalid talent chains')
    if 'coverage' in pack and pack['coverage']!=fingerprint(rows):raise ValueError('Changed chain coverage')
    aliases = compile_aliases(talents, rows)
    if not aliases or {str(r[0]) for r in rows} != set(aliases) | set(aliases.values()):
        raise ValueError('Incomplete or unrelated talent chains')
    # Build 8606. Require the complete trained ranks for the three affected
    # one-point unlocks whenever those roots are present in the local catalog.
    required = {'20911': 5, '20925': 4, '31935': 3}
    counts = Counter(aliases.values())
    for root, last in required.items():
        if root not in talents:
            continue
        ranks = {rank for spell, _, _, rank, _ in rows if aliases.get(str(spell)) == root}
        if counts[root] != last - 1 or ranks != set(range(2, last + 1)):
            raise ValueError('Check complete TBC Protection chains and client version')
    return aliases


def load(sheet, inspect, metadata):
    """Keep unrelated profile and profession information available on pack failure."""
    try:
        talents = sheet['talents']
        if not talents:
            return {}, 'missing talent catalog in sheet.json'
        nodes = inspect['nodes']
        if not nodes:
            return {}, 'missing talent layout in inspect7.json'
        for key, (name, mask, order, icon) in sheet['trees'].items():
            if not key.isdecimal() or not isinstance(name, str) or type(mask) != int or type(order) != int:
                raise ValueError('Invalid tree')
        seen = set()
        populated = set()
        for key, (tree, y, x, depends, need, spells) in nodes.items():
            if (any(type(n)!=int for n in (tree,y,x,depends,need)) or not 0<=y<=8 or not 0<=x<=3
                or not 1<=len(spells)<=5 or any(type(s)!=int or s<=0 for s in spells)
                or depends and (nodes[str(depends)][0]!=tree or nodes[str(depends)][1]>y
                                or not 1<=need<=len(nodes[str(depends)][5]))):
                raise ValueError('Invalid talent position or requirement')
            populated.add(str(tree))
            if (not key.isdecimal() or not spells or str(tree) not in sheet['trees']
                    or (depends and str(depends) not in nodes)):
                raise ValueError('Invalid layout')
            for rank, spell in enumerate(spells, 1):
                sid = str(spell)
                value = talents[sid]
                if (sid in seen or len(value) != 7
                        or value[:4] != [int(key), tree, rank, len(spells)]
                        or len(inspect['effects'][sid]) != 2):
                    raise ValueError('Mismatched layout')
                seen.add(sid)
        # Build 8606 includes horizontal prerequisites. Reject cycles and duplicate cells.
        cells=set()
        visited=set()
        for key,(tree,y,x,*_) in nodes.items():
            if (tree,y,x) in cells:raise ValueError('Overlapping nodes')
            cells.add((tree,y,x))
            path=set()
            while key not in visited:
                if key in path:raise ValueError('Cyclic prerequisite')
                path.add(key)
                dep=nodes[key][3]
                if not dep:break
                key=str(dep)
            visited.update(path)
        if seen != set(talents) or populated != set(sheet['trees']):
            raise ValueError('Incomplete layout')
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return {}, 'check matching sheet.json and inspect7.json'
    try:
        pack = metadata('talent_chains', {'format': '', 'catalog': '', 'chains': []})
        return validate(talents, pack), ''
    except (OSError, IndexError, KeyError, TypeError, ValueError, RecursionError):
        return {}, 'rebuild talent_chains.json with tools/talent_chains.py'

CLASSES={1:'Warrior',2:'Paladin',3:'Hunter',4:'Rogue',5:'Priest',7:'Shaman',8:'Mage',9:'Warlock',11:'Druid'}

def calculator(sheet,layout):
    """Derive the exact same ordered branches used in Armory build URLs."""
    result={}
    for cid,name in CLASSES.items():
        trees=[]
        branches=sorted((v[2],int(k),v) for k,v in sheet['trees'].items() if v[1]==1<<(cid-1))
        if len(branches)!=3 or len({b[0] for b in branches})!=3:
            raise ValueError('Expected three ordered branches per class')
        for order,tid,(label,mask,_,icon) in branches:
            nodes=[]
            for key,(tree,y,x,dep,need,ids) in layout['nodes'].items():
                if tree!=tid:continue
                t=sheet['talents'][str(ids[0])]
                nodes.append(dict(id=int(key),name=t[4],icon=t[5],x=x,y=y,dep=dep,need=need,
                                  ranks=[layout['effects'][str(i)] for i in ids]))
            nodes.sort(key=lambda n:(n['y'],n['x'],n['id']))
            if not nodes:raise ValueError('Empty branch')
            trees.append(dict(name=label,icon=icon,nodes=nodes))
        result[name.lower()]=dict(name=name,id=cid,trees=trees)
    return result
