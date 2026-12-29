"""Build a guide selector from the local world's playercreateinfo projection."""
from pathlib import Path
import sys,os,json
os.umask(0o077)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'community'))
from talent_pack import CLASSES
names={1:'Human',3:'Dwarf',4:'Night Elf',7:'Gnome',11:'Draenei',2:'Orc',5:'Undead',6:'Tauren',8:'Troll',10:'Blood Elf'}
out={i:dict(id=i,name=n,side='Alliance' if i in (1,3,4,7,11) else 'Horde',classes=[],traits=[],priest=[]) for i,n in names.items()}
for line in Path(sys.argv[1]).read_text().splitlines():
    race,job=map(int,line.split('\t'))
    if race not in out or job not in CLASSES:raise ValueError('Expected build 8606 race and class IDs')
    out[race]['classes'].append(CLASSES[job].lower())
if any(not v['classes'] for v in out.values()):raise ValueError('Missing race')
with Path(sys.argv[2]).open('x') as f:
    json.dump({v['name'].lower().replace(' ','-'):v for v in out.values()},f)
