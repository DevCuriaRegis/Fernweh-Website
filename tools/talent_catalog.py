"""Convert a permitted normalized 8606 talent export and matching chain TSV."""
import argparse,json,os,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'community')]
import talent_pack as tp
from talent_chains import select_rows

def need(condition):
    if not condition:raise ValueError('Invalid build or layout')

def integer(n,lo=0,hi=4294967295):
    need(type(n)==int and lo<=n<=hi)
    return n

def label(v):
    need(type(v)==str and 0<len(v)<=150 and v.isprintable() and not set('<>&"')&set(v))
    return v

def build(doc,stream):
    need(doc['build']==8606 and len(doc['trees'])==27)
    sheet=dict(icons=[],trees={},titles={},skills={},talents={},fac={})
    layout=dict(ratios=[],nodes={},flags={},effects={})
    for b in doc['trees']:
        tid=integer(b['id'],1)
        cid=integer(b['class'],1)
        need(cid in tp.CLASSES and str(tid) not in sheet['trees'])
        sheet['trees'][str(tid)]=[label(b['name']),1<<(cid-1),integer(b['order'],0,2),integer(b.get('icon',0))]
        cells=set()
        for n in b['nodes']:
            key=integer(n['id'],1)
            x,y=integer(n['x'],0,3),integer(n['y'],0,8)
            need((x,y) not in cells and str(key) not in layout['nodes'])
            cells.add((x,y))
            ranks=n['ranks']
            need(1<=len(ranks)<=5)
            spells=[]
            for rank,r in enumerate(ranks,1):
                spell=integer(r['spell'],1)
                need(str(spell) not in sheet['talents'])
                spells.append(spell)
                effect=[r.get('text',''),r.get('meta','')]
                need(all(type(v)==str and len(v)<=4096 for v in effect))
                layout['effects'][str(spell)]=effect
                sheet['talents'][str(spell)]=[key,tid,rank,len(ranks),label(n['name']),integer(n.get('icon',0)),effect[0]]
            layout['nodes'][str(key)]=[tid,y,x,integer(n.get('dep',0)),integer(n.get('need',0),0,5),spells]
        need({y for x,y in cells}==set(range(9)))
    sheet['icons']=sorted({v[5] for v in sheet['talents'].values() if v[5]}|{v[3] for v in sheet['trees'].values() if v[3]})
    for key,(tid,y,x,dep,count,_) in layout['nodes'].items():
        if dep:
            parent=layout['nodes'][str(dep)]
            need(parent[0]==tid and parent[1]<=y and 1<=count<=len(parent[-1]))
        else:need(count==0)
    pack=select_rows(sheet['talents'],stream)
    aliases,issue=tp.load(sheet,layout,lambda *_:pack)
    need(not issue and {str(integer(i,1)) for i in doc['trained']}==set(aliases))
    return dict(sheet=sheet,inspect7=layout,talent_chains=pack,talents=tp.calculator(sheet,layout))

def unique(items):
    need(len(dict(items))==len(items))
    return dict(items)

if __name__=='__main__':
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('export','chain','output'):p.add_argument(k,type=Path)
    a=p.parse_args()
    try:
        for path in (a.export,a.chain):
            need(path.is_file() and not path.is_symlink() and path.stat().st_size<=32000000)
        with a.chain.open(encoding='ascii') as f:
            files=build(json.loads(a.export.read_text(),object_pairs_hook=unique),f)
        a.output.mkdir(mode=0o700)
        for name,obj in files.items():
            with (a.output/(name+'.json')).open('x') as f:json.dump(obj,f,separators=(',',':'))
    except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,RecursionError):
        raise SystemExit('Check private paths, 8606 export, dependency ranks and complete trained spell coverage. Discard partial output.') from None
