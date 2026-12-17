# SPDX-License-Identifier: MPL-2.0
"""Windows-only positive trial. No connection parameters for existing services."""
import argparse
from contextlib import contextmanager
import gzip
import hashlib
from html import unescape
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler
from wsgiref.simple_server import make_server, WSGIRequestHandler

import pymysql

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'armory'))
from catalog import Catalog, CLASSES
import directory_export as exporter
from receive import receive
from app import public_site
from snapshot import verify


@contextmanager
def database(base, binaries):
    """Only connect to an ephemeral loopback port authenticated by a fresh secret."""
    data=base/"db"
    admin=secrets.token_hex(32)
    subprocess.run([binaries/"mariadb-install-db.exe","--datadir="+str(data)],
                   check=True,capture_output=True,timeout=120)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    if port in (3306,33306):
        raise RuntimeError("Reserved port")
    init=base/"initialize.sql"
    init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{admin}';\n","ascii")
    server=subprocess.Popen([binaries/"mariadbd.exe","--no-defaults","--basedir="+str(binaries.parent),
        "--datadir="+str(data),"--bind-address=127.0.0.1","--port="+str(port),
        "--init-file="+str(init),"--innodb-buffer-pool-size=48M","--max-allowed-packet=32M",
        "--secure-file-priv="+str(base),"--local-infile=0","--console"],cwd=base,
        creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
    db=None
    verified=False
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError("Isolated server exited")
            try:
                db=pymysql.connect(host="127.0.0.1",port=port,user="root",password=admin,
                                   autocommit=True,charset="utf8mb4",connect_timeout=2,local_infile=False)
                break
            except pymysql.OperationalError:
                time.sleep(.2)
        if not db:
            raise RuntimeError("No disposable instance")
        init.unlink()
        def sql(query,args=None):
            with db.cursor() as cursor:
                cursor.execute(query,args)
                return cursor.fetchall()
        location,listen,bound,version=sql("SELECT @@datadir,@@port,@@bind_address,VERSION()")[0]
        if (Path(location).resolve()!=data.resolve() or listen!=port or bound!="127.0.0.1"
                or not version.startswith("10.11.") or server.poll() is not None):
            raise RuntimeError("Unverified test instance")
        verified=True
        print("Disposable MariaDB verified",version,flush=True)
        for row in sql("SELECT Db FROM mysql.db WHERE User='PUBLIC'"):
            if row[0] not in ("test",r"test\_%"):
                raise RuntimeError("Unexpected PUBLIC grant")
            sql("REVOKE ALL PRIVILEGES ON "+chr(96)+row[0]+chr(96)+".* FROM PUBLIC")
        yield sql,port
    finally:
        if db:
            if verified:
                try:
                    db.cursor().execute("SHUTDOWN")
                except pymysql.MySQLError:
                    pass
            db.close()
        try:
            server.wait(12)
        except subprocess.TimeoutExpired:
            server.terminate()
            server.wait(10)


def schema(sql,args,password):
    sql("SET sql_mode=''")
    for database_name in ("realmd","characters","tbcmangos"):
        sql("CREATE DATABASE "+database_name+" CHARACTER SET utf8")
    def table(name,source):
        prefix='CREATE TABLE '+chr(96)+name+chr(96)
        start=source.index(prefix)
        end=source.index(";",source.index("ENGINE=",start))
        sql(source[start:end])
    sql("USE realmd")
    table("account",(args.core/"sql/base/realmd.sql").read_text("utf8"))
    sql("USE characters")
    source=(args.core/"sql/base/characters.sql").read_text("utf8")
    for name in ("characters","character_inventory","item_instance","character_spell","character_stats",
                 "guild","guild_member","guild_rank","arena_team","arena_team_member","arena_team_stats","gm_tickets"):
        table(name,source)
    table("ai_playerbot_random_bots",(args.core/"src/modules/PlayerBots/sql/characters/ai_playerbot_random_bots.sql").read_text("utf8"))
    sql("USE tbcmangos")
    for name,path in (("item_template",args.world),("spell_template",args.core/"sql/base/dbc/original_data/Spell.sql")):
        contents=gzip.open(path,"rt",encoding="utf8").read() if path.suffix==".gz" else path.read_text("utf8")
        table(name,contents)
        for line in contents.splitlines():
            if line.startswith("INSERT INTO "+chr(96)+name+chr(96)+" VALUES "):
                sql(line)
        count=sql("SELECT COUNT(*) FROM "+name)[0][0]
        assert count>20000
        print(name,count,flush=True)
    sql("CREATE USER 'fw_directory'@'127.0.0.1' IDENTIFIED BY %s WITH MAX_USER_CONNECTIONS 2",(password,))
    def apply_ddl(ddl):
        for statement in re.sub('(?m)^--.*$', '', ddl).split(';'):
            if statement.strip():
                sql(statement)
    if args.previous:
        prior=args.previous.read_text('utf8')
        assert hashlib.sha256(prior.encode()).hexdigest()=='55150683931370ca41521006a4dc8341bbf1f904992c4296355e26cf3670ae6e'
        apply_ddl(prior)
        sql("INSERT INTO character_policy VALUES(999,'fixture')")
        sql("INSERT INTO account_policy VALUES(999,'internal')")
        def protected():
            return tuple(sql("SELECT * FROM "+t) for t in ('character_policy','account_policy','policy_control'))+(
                sql("SHOW GRANTS FOR 'fw_directory'@'127.0.0.1'"),sql("SHOW GRANTS FOR 'fw_dir_views'@'localhost'"))
        before=protected()
        assert before[2]==((1,0,None),)
        apply_ddl((ROOT/"deployment/directory-upgrade-review.sql.in").read_text("utf8"))
        assert protected()==before
        print("PASS upgrade retained policy rows and grants",flush=True)
    else:
        apply_ddl((ROOT/"deployment/directory-review.sql.in").read_text("utf8"))
    assert not sql("SELECT ready FROM policy_ready")
    sql("USE characters")


def seed(sql,cat):
    def player(index,name,account,cls=8,level=70):
        race={1:1,2:1,3:4,4:1,5:1,7:2,8:1,9:1,11:4}[cls]
        sql("INSERT INTO realmd.account (id,username,gmlevel) VALUES(%s,%s,%s)",
            (index,account,int(index==12)))
        sql("INSERT INTO characters(guid,account,name,race,class,level,gender,health,online,totalHonorPoints,arenaPoints,totalKills,todayKills,yesterdayKills) "
            "VALUES(%s,%s,%s,%s,%s,%s,0,900,%s,812,45,30,3,2)",(index,index,name,race,cls,level,index%2))
    for cls in CLASSES:
        player(cls,"Skylark" if cls==8 else "Trial"+chr(97+cls),"Ordinary"+str(cls),cls)
        for tree in cat.tabs[cls]:
            sql("INSERT INTO character_spell(guid,spell,active,disabled) VALUES (%s,%s,1,0)",
                (cls,tree["nodes"][0]["spells"][0]))
    for i,name in enumerate(("Steward","Internal","Fixture","Automaton","Similar","Wanderer","Retired","Former","Override"),12):
        account={15:"TestBotFive",16:"TestBotHuman"}.get(i,"Other"+str(i))
        player(i,name,account)
    sql("UPDATE characters SET deleteDate=10 WHERE guid=18")
    sql("INSERT INTO fernweh_directory.account_policy VALUES(13,'internal'),(20,'playerbot'),(12,'ordinary')")
    sql("INSERT INTO fernweh_directory.character_policy VALUES(14,'fixture')")
    sql("INSERT INTO ai_playerbot_random_bots(owner,bot,time,validIn,event,value) VALUES"
        "(0,17,UNIX_TIMESTAMP(),1000,'add',1),(0,19,UNIX_TIMESTAMP()-60,20,'add',1)")
    sql("INSERT INTO guild(guildid,name) VALUES (1,'Star Guild')")
    sql("INSERT INTO guild_rank(guildid,rid,rname) VALUES(1,0,'Warden')")
    sql("INSERT INTO guild_member(guid,guildid,rank) VALUES(8,1,0)")
    sql("INSERT INTO character_stats(guid,stamina,armor) VALUES(8,245,1500)")
    sql("INSERT INTO arena_team(arenateamid,type) VALUES(7,2)")
    sql("INSERT INTO arena_team_stats(arenateamid,rating) VALUES(7,1520)")
    sql("INSERT INTO arena_team_member(arenateamid,guid,personal_rating,played_season,wons_season) VALUES(7,8,1480,24,14)")
    gem,entry=next((k,r[32]) for k,r in cat.enchants.rows.items() if r[32] and
                   sql("SELECT 1 FROM tbcmangos.item_template WHERE entry=%s AND GemProperties>0",(r[32],)))
    enchantments=[0]*33
    enchantments[0]=next(k for k in cat.enchants.rows if cat.enchants.label(k,13))
    enchantments[6]=gem
    for i,inv in enumerate([1,2,3,4,5,6,7,8,9,10,11,11,12,12,16,21,22,15,19,1,1]):
        item=23519 if not i else sql("SELECT entry FROM tbcmangos.item_template WHERE InventoryType=%s AND name<>'' ORDER BY entry LIMIT 1",(inv,))[0][0]
        sql("INSERT INTO item_instance(guid,owner_guid,itemEntry,enchantments) VALUES(%s,8,%s,%s)",
            (100+i,item,' '.join(map(str,enchantments if not i else [0]*33))))
        sql("INSERT INTO character_inventory(guid,bag,slot,item,item_template) VALUES(8,%s,%s,%s,%s)",
            (44 if i==19 else 0,0 if i==19 else 39 if i==20 else i,100+i,item))
    sql("INSERT INTO gm_tickets(author_guid,author_name,text,created,notes) VALUES(8,'Skylark','Armory privacy test',UNIX_TIMESTAMP(),'')")
    assert sql("SELECT COUNT(*) FROM gm_tickets WHERE state=0 AND author_guid=8")[0][0]==1
    sql("UPDATE gm_tickets SET state=1,closed=UNIX_TIMESTAMP() WHERE author_guid=8")
    assert not sql("SELECT id FROM gm_tickets WHERE state=0")
    # Verify the risk before applying a reviewed ordinary-account exception.
    sql("UPDATE fernweh_directory.policy_control SET ready=1,bot_prefix='Bad%' WHERE id=1")
    assert not sql("SELECT * FROM fernweh_directory.policy_ready")
    sql("UPDATE fernweh_directory.policy_control SET bot_prefix='TestBot' WHERE id=1")
    assert sql("SELECT bot FROM fernweh_directory.members WHERE guid=16")==((1,),)
    sql("INSERT INTO fernweh_directory.account_policy VALUES (16,'ordinary'),(17,'ordinary')")
    assert sql("SELECT bot FROM fernweh_directory.members WHERE guid=16")==((0,),)
    print("PASS prefix collision reproduced and corrected, ticket storage open/close",flush=True)
    return player,sql("SELECT name FROM tbcmangos.item_template WHERE entry=%s",(entry,))[0][0]

class Quiet(WSGIRequestHandler):
    def log_message(self,*args):
        pass


def run(base,sql,port,args):
    password=secrets.token_hex(32)
    schema(sql,args,password)
    export,site,inbox=(base/n for n in ('export','site','inbox'))
    key,identity=secrets.token_bytes(32),secrets.token_bytes(32)
    for folder in (export,site,inbox):
        folder.mkdir()
    for folder in (export,site):
        (folder/'public.hex').write_text(key.hex())
        (folder/'excluded.txt').write_text('')
    (export/'identity.hex').write_text(identity.hex())
    (export/'directory.secret').write_text(password)
    (site/'minimum.txt').write_text('0')
    cfg=dict(port=port,dbc=str(args.dbc.resolve()))
    try:
        exporter.cycle(export,cfg)
        raise AssertionError("Disabled export")
    except ValueError as exc:
        assert str(exc)=='Visibility policy inactive'
    cat=Catalog(args.dbc)
    player,gem=seed(sql,cat)
    with pymysql.connect(host='127.0.0.1',port=port,user='fw_directory',password=password) as conn:
        for table in ('characters.gm_tickets','characters.characters','realmd.account',
                      'characters.character_inventory','fernweh_directory.account_policy'):
            try:
                conn.cursor().execute('SELECT * FROM '+table+' LIMIT 0')
                raise AssertionError("Unexpected grant")
            except pymysql.MySQLError as exc:
                assert exc.args[0] in (1142,1143)
    print("PASS disabled gate and five denied reads",flush=True)
    server=make_server('127.0.0.1',0,public_site(site),handler_class=Quiet)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    client=build_opener(ProxyHandler({}))
    def get(suffix='',code=200):
        try:
            result=client.open(f'http://127.0.0.1:{server.server_port}/armory/'+suffix,timeout=10)
        except HTTPError as exc:
            result=exc
        with result:
            assert result.status==code,(result.status,code)
            return unescape(result.read().decode())
    def pid(i):
        return exporter.public_id(identity,i)
    def profile(i,status=200):
        return get(pid(i)+'/',status)
    starts=[]
    def refresh():
        starts.append(time.monotonic())
        n=len(starts)
        exporter.cycle(export,cfg)
        incoming=inbox/'received'
        shutil.copyfile(export/'directory.snapshot',incoming)
        receive(incoming,site)
        data=verify((site/'directory.snapshot').read_bytes(),key,time.time(),300,2)
        people=data['profiles']
        expected=set(CLASSES)|{16,17,20}
        if n==1:
            expected.update([15,19])
        if n==2:
            expected.add(21)
        assert set(people)==set(map(pid,expected))
        p=people[pid(8)]
        assert sum(p['builds'][0]['ranks'].values())==[3,2,0][n-1]
        assert len(p['gear'])==(19 if n==1 else 18)
        assert p['guild']=='Star Guild' and p['rank']=='Warden'
        assert p['arena']['2']['personal_rating']==1480 and p['arena']['2']['rating']==1520
        assert p['stats']['stamina']==245 and p['pvp']['totalHonorPoints']==812
        page=profile(8)
        assert page.count('class="slot talent learned"')==[3,1,0][n-1]
        assert page.count('<b>1 point</b>')==[3,0,0][n-1]
        assert page.count('<b>2 points</b>')==[0,1,0][n-1]
        assert all(x in page for x in ('Warden','1480','1520','812',gem,p['name']))
        assert pid(8) in get('?q='+('kYl' if n==1 else 'oLs')+
                              '&class=Mage&guild=Star&min=70&max=70&race=Human&faction=Alliance')
        assert 'class="player"' not in get('?q=Missing')
        if n==1:
            assert len(data['trees'])==9 and all(len(t)==3 for t in data['trees'].values())
            for i in CLASSES:
                assert sum(people[pid(i)]['builds'][0]['ranks'].values())==3
                assert profile(i).count('class="slot talent learned"')==3
            assert set(p['gear'])==set(map(str,range(19)))
            lines=' '.join(p['gear']['0']['lines'])
            assert gem in lines and 'Enchant' in lines
            assert {k for k,v in people.items() if v['bot']}==set(map(pid,(15,17,20)))
            assert 'class="bot"' in get('?q=automaton') and 'class="bot"' not in get('?q=similar')
            assert 'Page 2 of 3' in get('?page=2')
            for i in (12,13,14,18):
                profile(i,404)
            (site/'excluded.txt').write_text(pid(19))
            profile(19,404)
            assert pid(19) not in get('?q=former')
            sql("INSERT INTO fernweh_directory.character_policy VALUES(19,'removed')")
            player(21,'Daybreak','NewArrival',1,1)
            sql("UPDATE characters SET name='Solstice' WHERE guid=8")
            sql("UPDATE characters SET deleteDate=10 WHERE guid=15")
            sql("UPDATE character_inventory SET slot=24 WHERE guid=8 AND bag=0 AND slot=3")
            sql("DELETE FROM character_spell WHERE guid=8")
            rank=next(node['spells'][1] for tree in cat.tabs[8] for node in tree['nodes'] if len(node['spells'])>=2)
            sql("INSERT INTO character_spell(guid,spell,active,disabled) VALUES (8,%s,1,0)",(rank,))
        else:
            assert '3' not in p['gear'] and p['name']=='Solstice' and pid(8) not in get('?q=Skylark')
            profile(15,404)
            profile(19,404)
            if n==2:
                assert pid(21) in get('?q=day&max=1') and not people[pid(21)]['gear']
                assert 'Daybreak' in profile(21)
                sql("DELETE FROM characters WHERE guid=21")
                sql("DELETE FROM character_spell WHERE guid=8")
            else:
                profile(21,404)
                assert pid(21) not in get('?q=day')
                for bad in (incoming.read_bytes(),incoming.read_bytes()+b'x'):
                    incoming.write_bytes(bad)
                    try:
                        receive(incoming,site)
                        raise AssertionError("Unsafe import")
                    except ValueError:
                        pass
                profile(8)
        print('PASS cycle',n,data['synced'],len(people),'profiles',round(starts[-1]-starts[0],2),'s',flush=True)
    def job():
        try:
            refresh()
        except Exception as exc:
            raise SystemExit('Trial failed') from exc
    def wait(seconds):
        if len(starts)==3:
            raise StopIteration
        time.sleep(seconds)
    try:
        get('',503)
        exporter.schedule(job,args.interval,sleep=wait)
    except StopIteration:
        assert len(starts)==3
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__=='__main__':
    if not __debug__ or sys.platform!='win32':
        sys.exit('Run with assertions enabled on Windows')
    parser=argparse.ArgumentParser()
    for option in ('bin','core','world','dbc','scratch'):
        parser.add_argument('--'+option,type=Path,required=True)
    parser.add_argument('--interval',type=int,default=60)
    parser.add_argument('--previous',type=Path,help='Optional original II-B directory-review.sql.in for upgrade trial')
    args=parser.parse_args()
    if args.scratch.resolve().is_relative_to(ROOT):
        sys.exit('Use scratch space outside source')
    with tempfile.TemporaryDirectory(dir=args.scratch.resolve()) as tmp:
        with database(Path(tmp),args.bin.resolve()) as (sql,port):
            run(Path(tmp),sql,port,args)
    print('PASS isolated trial cleaned up')
