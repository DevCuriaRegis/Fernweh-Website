"""Generate optional English inspection catalogs locally from authorized 2.4.3 data."""
import argparse,json,os,re,struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'community'))
from talent_chains import select_rows
import talent_pack
os.umask(0o077)
cli=argparse.ArgumentParser(description=__doc__)
for name in ('dbc','chain_tsv','output'):cli.add_argument(name,type=Path)
args=cli.parse_args()

def table(name,n):
    with (args.dbc/(name+'.dbc')).open('rb') as f:
        magic,count,width,record,size=struct.unpack('<4s4I',f.read(20))
        if (magic,width,record)!=(b'WDBC',n,4*n) or f.seek(0,2)!=20+count*record+size:
            raise ValueError('Unexpected layout for '+name)
        f.seek(20+count*record)
        strings=f.read(size)
        def text(i):return strings[i:strings.index(b'\0',i)].decode('utf-8').strip()
        f.seek(20)
        for _ in range(count):yield list(struct.unpack('<%dI'%n,f.read(record))),text

def save(key,value):
    (args.output/(key+'.json')).write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')))

sheet=dict(icons=[],trees={},titles={},skills={},talents={},fac={})
layout=dict(ratios=[],nodes={},flags={},effects={})
catalog=dict(icons={},enchants={},sets={},spells={})
for row,t in table('SkillLine',38):
    sheet['skills'][str(row[0])]=[t(row[3]),row[1],row[37]]
for row,t in table('Faction',53):
    sheet['fac'][str(row[0])]=[t(row[19]),row[18],row[2:14]]
    if row[1]!=0xffffffff:layout['flags'][str(row[0])]=row[14:18]
for row,t in table('CharTitles',37):
    sheet['titles'][str(row[36])]=[t(row[2]),t(row[19])]
for row,t in table('gtCombatRatings',1):
    layout['ratios'].append(struct.unpack('<f',struct.pack('<I',row[0]))[0])
for row,t in table('ItemDisplayInfo',25):
    key=t(row[5]).lower()
    if re.fullmatch('[a-z0-9_-]{1,127}',key):catalog['icons'][row[0]]=key
for row,t in table('SpellItemEnchantment',34):
    catalog['enchants'][row[0]]=[t(row[13]),row[32]]
for row,t in table('ItemSet',53):
    catalog['sets'][row[0]]=[t(row[1]),sorted([qty,spell] for qty,spell in zip(row[43:51],row[35:43]) if spell)]
art={}
for row,t in table('Spell',216):
    name=t(row[127])
    if not name:continue
    art[row[0]]=row[124]
    catalog['spells'][str(row[0])]=[name,t(row[161])]
for row,t in table('TalentTab',23):
    sheet['trees'][str(row[0])]=[t(row[1]),row[20],row[21],row[18]]
for row,t in table('Talent',21):
    node,tree,y,x=row[:4]
    ranks=[s for s in row[4:9] if s]
    layout['nodes'][str(node)]=[tree,y,x,row[13],row[16]+1 if row[13] else 0,ranks]
    for rank,spell in enumerate(ranks,1):
        name,desc=catalog['spells'][str(spell)]
        sheet['talents'][str(spell)]=[node,tree,rank,len(ranks),name,art[spell],'']
        layout['effects'][str(spell)]=[desc,'']
with args.chain_tsv.open(encoding='ascii') as f:pack=select_rows(sheet['talents'],f)
aliases,issue=talent_pack.load(sheet,layout,lambda *_:pack)
if issue:raise ValueError(issue)
calc=talent_pack.calculator(sheet,layout)
recovery=dict(maps={},zones={})
for row,t in table('Map',125):
    recovery['maps'][row[0]]=[row[2],row[-1]]
zones={}
for row,t in table('AreaTable',35):
    zones[row[0]]=t(row[11])
    recovery['zones'][row[0]]=row[1]
args.output.mkdir(mode=0o700)
for key,value in dict(catalog=catalog,zones=zones,sheet=sheet,inspect7=layout,talent_chains=pack,talents=calc,recovery=recovery).items():save(key,value)
with (args.output/'asc.json').open('x') as out:
    subprocess.run([sys.executable,'-B',Path(__file__).resolve().parents[1]/'community/armory_catalog.py',args.dbc],stdout=out,check=True)
print(len(calc),'classes,',len(layout['nodes']),'talents,',len(aliases),'trained ranks')
