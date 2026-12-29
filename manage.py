"""Local development deployment. No automatic DBA login or service registration."""
from pathlib import Path
import json, os, re, secrets, subprocess, sys, tomllib

os.umask(0o077)
root=Path(__file__).resolve().parent
roles=['fernweb','fernweb_views','fernweb_gate','fernweb_review','fernweb_security',
       'arm3_fernportal','portrait_fernportal']

def require(cond,msg):
    if not cond:raise SystemExit(msg)

def path_ok(p):
    require(re.fullmatch(r'/[A-Za-z0-9_./-]+',str(p)) and '..' not in p.parts,'Use plain absolute paths')

def config(path):
    cfg=tomllib.loads(path.read_text())
    require(set(cfg)==set('implementation socket auth characters world auth_port world_port address'.split()),'Check example.toml')
    require(cfg['implementation'] in ('one','cmangos'),'Choose one or cmangos')
    names=[cfg[k] for k in ('auth','characters','world')]
    require(all(re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,30}',n) for n in names),'Invalid schema identifier')
    require(len(set(n.lower() for n in names+['fernportal','mysql','information_schema','sys','performance_schema']))==8,'Reserved or repeated schema')
    path_ok(Path(cfg['socket']))
    require(all(type(cfg[k]) is int and 1<=cfg[k]<=65535 for k in ('auth_port','world_port')) and cfg['auth_port']!=cfg['world_port'],'Invalid game ports')
    require(re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,63}',cfg['address']),'Expected a game DNS name')
    return cfg

def sql(cfg,source):
    for var in ('auth','characters','world'):
        source=source.replace('@'+var.upper()+'@','`'+cfg[var]+'`')
    return source

def preflight(cfg,ddl):
    names=','.join("'"+n+"'" for n in roles)
    check=f"""DELIMITER //
BEGIN NOT ATOMIC
 IF EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name='fernportal')
 OR EXISTS(SELECT 1 FROM mysql.user WHERE User IN ({names}))
 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Existing website schema or role'; END IF;
 IF NOT EXISTS(SELECT 1 FROM `{cfg['auth']}`.realmlist WHERE id=1)
 THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Expected realm 1'; END IF;
END//
DELIMITER ;
"""
    for grants,schema,table in re.findall(r'^GRANT (.+?) ON @(AUTH|CHARACTERS|WORLD)@\.`?(\w+)`? TO ',ddl,re.M):
        cols=set()
        for group in re.findall(r'\(([^)]+)\)',grants):
            cols.update(col.strip().strip('`') for col in group.split(','))
        names=','.join('`'+k+'`' for k in sorted(cols)) or '1'
        check+=f'SELECT {names} FROM `{cfg[schema.lower()]}`.`{table}` LIMIT 0;\n'
    return check

def prepare(src,d):
    cfg=config(src)
    path_ok(root)
    path_ok(d)
    require(not d.is_relative_to(root) and len(str(d))<85,'Choose a short runtime path outside the source')
    d.mkdir(mode=0o700)
    for sub in ('state','packs','index','obs'):(d/sub).mkdir()
    (d/'realm.toml').write_bytes(src.read_bytes())
    pwd=secrets.token_hex(32)
    (d/'portal.key').write_text(pwd)
    template=(root/'sql'/(cfg['implementation']+'.sql.in')).read_text()
    checks=preflight(cfg,template)
    optional=(root/'sql/readers.sql.in').read_text()+(root/'sql'/(cfg['implementation']+'-reader.sql.in')).read_text()
    (d/'optional-readers.sql').write_text(sql(cfg,optional))
    (d/'check.sql').write_text(checks)
    (d/'install.sql').write_text(checks+sql(cfg,template).replace('IDENTIFIED VIA unix_socket',"IDENTIFIED BY '"+pwd+"'"))
    (d/'site.toml').write_text(f'''[site]
domain="fernweh.test"
name="Fernweh Realms"
registration=false
[realm]
implementation="{cfg['implementation']}"
id=1
address="{cfg['address']}"
auth_port={cfg['auth_port']}
world_port={cfg['world_port']}
owner_id=0
owner_name=""
owner_date=""
[mail]
enabled=false
identity="Fernweh Preview"
reply="mail@fernweh.test"
[presentation]
organization="Curia Regis"
organization_url="https://fernweh.test"
realm="Fernweh"
headline="The Burning Crusade Reimagined"
subtitle="Classic gameplay. Modern graphics. A living world."
motto="Knowledge. Creation. Preservation."
footer="The Age of Nostalgia"
[database]
user="fernweb"
portal="fernportal"
socket="{cfg['socket']}"
password_file="{d}/portal.key"
''')
    (d/'Caddyfile').write_text((root/'Caddyfile.in').read_text().replace('@RUNTIME@',str(d)).replace('@ROOT@',str(root)))
    subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-nodes','-days','365','-subj','/CN=fernweh.test','-addext','subjectAltName=DNS:fernweh.test','-addext','basicConstraints=critical,CA:FALSE','-addext','extendedKeyUsage=serverAuth','-keyout',d/'server.key','-out',d/'server.crt'],check=True)
    print('Review check.sql and install.sql privately. No database connection was made.')

def main():
    require(os.geteuid()!=0,'Run as the unprivileged preview user.')
    require(len(sys.argv)>=3,'Usage: manage.py prepare CONFIG RUNTIME | init|verify|serve|https RUNTIME')
    mode=sys.argv[1]
    d=Path(sys.argv[-1]).resolve()
    if mode=='prepare' and len(sys.argv)==4:return prepare(Path(sys.argv[2]),d)
    require(d.stat().st_uid==os.geteuid() and not d.stat().st_mode&0o077,'Expected private runtime directory')
    cfg=config(d/'realm.toml')
    pins=tomllib.loads((d/'site.toml').read_text())
    require(pins['database']['socket']==cfg['socket'] and pins['realm']['implementation']==cfg['implementation'] and pins['realm']['id']==1,'Profile mismatch')
    os.environ.update(FERNWEH_CONFIG=str(d/'site.toml'),FERNWEH_SITE=str(root/'community/templates'),
        LIBRARY_INDEX=str(d/'index'),OBS_ROOT=str(d/'obs'),STATE_DIRECTORY=str(d/'state'),
        PYTHONDONTWRITEBYTECODE='1',XDG_DATA_HOME=str(d/'data'),XDG_CONFIG_HOME=str(d/'config'))
    if mode=='https':os.execlp('caddy','caddy','run','--config',str(d/'Caddyfile'))
    os.chdir(root/'community')
    sys.path.insert(0,str(root/'community'))
    if mode=='serve':
        os.execl(sys.executable,sys.executable,'-B','-m','gunicorn','--bind','unix:'+str(d/'portal.sock'),'--umask','0077','--workers','1','--threads','6','--timeout','20','--limit-request-line','2048','portal:application')
    require(mode in ('init','verify'),'Unknown command')
    import portal,post,mailqueue,chronicle,gate,sqlite3
    if mode=='init':
        mailqueue.migrate(post.connect())
        chronicle.migrate()
    for f in (d/'state').rglob('*.sqlite'):
        with sqlite3.connect(f.as_uri()+'?mode=ro',uri=True) as con:
            require(con.execute('pragma quick_check').fetchone()==('ok',),'SQLite quick_check failed')
    for view in ('portal_status','portal_characters','sheet_identity','sheet_talent','asc_gear','forum_roster','sheet_competition','sheet_directory'):
        portal.query('SELECT * FROM '+view+' LIMIT 0')
    require(len(portal.query('SELECT * FROM portal_status'))==1,'Missing status row')
    import pymysql
    for table in ('auth.account','characters.characters','world.item_template'):
        k,t=table.split('.')
        try:portal.query('SELECT * FROM `'+cfg[k]+'`.'+t+' LIMIT 0')
        except pymysql.MySQLError as err:
            if err.args[0] not in (1142,1143):raise
        else:raise SystemExit('Unexpected direct game access')
    if post.OWNER_ID:
        require(post.owner(gate.account(portal.query,pins['realm']['owner_name'],'127.0.0.1',False)),'Owner binding mismatch')
    print(cfg['implementation'],'portal views and database isolation passed. Owner enabled:',bool(post.OWNER_ID))

if __name__=='__main__':main()
