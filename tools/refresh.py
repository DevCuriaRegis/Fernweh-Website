"""Offline local readers. Use a separate account with a reviewed SELECT grant."""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from manage import config,require
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('action',choices=['library','observe'])
for name in ('profile','defaults','output'):p.add_argument(name,type=Path)
for name in ('dbc','maps','packs'):p.add_argument('--'+name,type=Path)
a=p.parse_args()
cfg=config(a.profile)
require(a.defaults.is_file() and not a.defaults.stat().st_mode&0o077,'Use a private MariaDB [client] file')
out=a.output.resolve()
out.mkdir(mode=0o700,exist_ok=True)
require(not out.is_relative_to(root) and not out.stat().st_mode&0o077,'Choose a private directory outside this tree')
cfg.update(output=str(out),index=str(out),defaults=str(a.defaults.resolve()),portal='fernportal',realmd=cfg['auth'],id=1,name='Development realm',client='2.4.3 · 8606',expansion='The Burning Crusade',zone='UTC',bot_prefix='FWBOT',registry=False,awards=False,retention=365)
if a.action=='library':
    require(a.dbc and (a.dbc/'Spell.dbc').is_file(),'Pass --dbc /path/to/dbc')
    cfg.update(dbc=str(a.dbc.resolve()),rules=json.loads((root/'tools/rules.json').read_text()))
    if a.maps:cfg.update(maps=str(a.maps.resolve()))
    if a.packs:
        require((a.packs/'catalog.json').is_file(),'Generate catalogs first')
        cfg.update(catalog=str(a.packs.resolve()/'catalog.json'),icons=str(a.packs.resolve()/'icons'))
with tempfile.NamedTemporaryFile(mode='w',dir=out) as f:
    json.dump(cfg,f)
    f.flush()
    for module in (['observe'] if a.action=='observe' else ['archive_build','ledger_build']):
        subprocess.run([sys.executable,'-B',root/'community'/(module+'.py'),f.name],check=True)
