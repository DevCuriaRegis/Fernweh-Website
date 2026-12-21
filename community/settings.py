"""Shared by the installer and WSGI worker. Keep configuration outside the web root."""
import json, os, re, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / 'dist/site'
CONFIG = Path(os.getenv('FERNWEH_CONFIG', '/etc/realmweb/site.toml'))
cfg = tomllib.loads(CONFIG.read_text())
site, realm, db, mail = (cfg[k] for k in ('site','realm','database','mail'))
for key in ('realmd','characters','world','portal','user'):
    if not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,30}',db[key]):
        raise ValueError('Invalid database identifier')
if len({db[k] for k in ('realmd','characters','world','portal')})!=4:
    raise ValueError('Use four distinct schemas')
if not re.fullmatch('[A-Z0-9]{1,15}',realm['bot_prefix']) or not 1<=int(realm['id'])<=255:
    raise ValueError('Check bot prefix and realm ID')
for host in (site['domain'],realm['address']):
    if not re.fullmatch('[a-z0-9][a-z0-9.-]*',host): raise ValueError('Invalid hostname')
if not re.fullmatch(r'[\w][\w .’-]{0,47}',site['name']): raise ValueError('Check site name')
if not re.fullmatch(r'[\w.+-]+@[\w.-]+',mail['reply']): raise ValueError('Check reply address')
ORIGIN = 'https://' + site['domain']
STATE = Path(os.getenv('STATE_DIRECTORY','/var/lib/realmweb'))
LIVE = mail['enabled'] is True and (Path(os.getenv('CREDENTIALS_DIRECTORY','/nonexistent'))/'smtp').is_file()

def connection():
    opts = dict(user=db['user'], database=db['portal'])
    if db['socket']: opts['unix_socket']=db['socket']
    else:
        if db['host']!='127.0.0.1': raise ValueError('Use a local database or secure local tunnel')
        opts.update(host=db['host'],port=int(db['port']))
    if db['password_file']: opts['password']=Path(db['password_file']).read_text().rstrip('\n')
    return opts

def metadata(name, default):
    path=CONFIG.parent/(name+'.json')
    return json.loads(path.read_text()) if path.exists() else default
