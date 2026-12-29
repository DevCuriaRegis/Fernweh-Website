"""Extract compact lookup tables from the operator's own TBC data."""
import struct,json,sys,re
from pathlib import Path
def records(name,n):
    with (Path(sys.argv[1])/(name+'.dbc')).open('rb') as f:
        magic,count,cols,width,size=struct.unpack('<4s4I',f.read(20))
        if (magic,cols,width)!=(b'WDBC',n,n*4):raise ValueError('Unexpected data layout')
        f.seek(20+count*width)
        strings=f.read(size)
        def text(offset):
            return strings[offset:strings.index(b'\0',offset)].decode().strip()
        f.seek(20)
        for _ in range(count):yield struct.unpack(f'<{n}I',f.read(width)),text
out={'bonuses':{},'random':{},'collections':{},'racial':{}}
for name,n,idx,sign in [('ItemRandomProperties',24,7,1),('ItemRandomSuffix',25,1,-1)]:
    for r,text in records(name,n):
        if r[idx]:out['random'][r[0]*sign]=text(r[idx])
pets={r[0] for r,_ in records('SummonProperties',6) if r[3]==5}
for r,text in records('Spell',216):
    for i,eff in enumerate(r[65:68]):
        aura=r[95+i]
        if eff==6 and aura in (13,85,123,135) and r[86+i]==1 and r[68+i]<=1 and r[71+i]<=1 and not r[74+i] and not r[77+i]:
            base=r[80+i]
            amount=(base if base<2**31 else base-2**32)+r[71+i]
            if amount:out['bonuses'].setdefault(r[0],[]).append([aura,r[110+i],amount])
        kind='Mounts' if eff==6 and r[95+i]==78 else 'Companions' if eff==28 and r[113+i] in pets else ''
        if kind and r[127]:out['collections'][r[0]]=[kind,text(r[127]),r[124]]
        if r[0] in (20552,20593,28875) and r[95+i]==98:out['racial'][r[0]]=[r[110+i],r[80+i]+r[71+i]]
out['gems']={r[1]:r[4] for r,_ in records('GemProperties',5)}
out['icons']={r[0]:text(r[1]).replace('\\','/').split('/')[-1].lower() for r,text in records('SpellIcon',2)}
if len(sys.argv)>2:
    for line in Path(sys.argv[2]).read_text().splitlines():
        limit=re.match(r'^\s*MaxPrimaryTradeSkill\s*=\s*(\d+)',line)
        if limit:out['primary_limit']=int(limit[1])
print(json.dumps(out,ensure_ascii=False))
