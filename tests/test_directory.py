# SPDX-License-Identifier: MPL-2.0
"""Run the actual view SELECT bodies against isolated in-memory fixture tables."""
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"armory"))
import app, directory_export as exporter, snapshot
from demo import sample
from reader import ITEM, SPELL
from test_armory import request
from test_projection import Adapter

IDENTITY=b"I"*32
SIGNING=b"S"*32


def name(index):
    return "Sail"+"".join(chr(97+(index//26**i)%26) for i in range(4))


def setup():
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    db.create_function("UNIX_TIMESTAMP",0,lambda:1000)
    db.create_function("CONCAT",2,lambda a,b:str(a)+b)
    db.create_function("regexp",2,lambda pattern,value:bool(re.search(pattern,value or "")))
    for alias in ["characters","realmd","tbcmangos"]:
        db.execute("ATTACH ':memory:' AS "+alias)
    ddl=(ROOT/"deployment/directory-review.sql.in").read_text("utf-8")
    for columns,source in re.findall(r"GRANT SELECT \(([^)]+)\) ON ([\w.]+) TO",ddl):
        db.execute("CREATE TABLE "+source+" ("+",".join(x+" DEFAULT 0" for x in columns.split(","))+")")
    for field,source in ((ITEM,"item_template"),(SPELL,"spell_template")):
        assert f"SELECT ({field}) ON tbcmangos.{source} " in ddl
    db.executescript("""
      CREATE TABLE policy_control(id,ready,bot_prefix);
      INSERT INTO policy_control VALUES(1,1,'FixtureAI');
      CREATE TABLE account_policy(realm_account,kind);
      CREATE TABLE character_policy(guid,kind);
      ALTER TABLE characters.characters ADD online INTEGER DEFAULT 0;
      CREATE INDEX characters.guid_idx ON characters(guid);
      CREATE INDEX realmd.a_idx ON account(id);
      CREATE INDEX characters.b_idx ON ai_playerbot_random_bots(bot);
      CREATE INDEX characters.i_idx ON item_instance(guid);
      CREATE INDEX characters.inv_idx ON character_inventory(guid);
    """)
    for view in re.findall(r"SQL SECURITY DEFINER VIEW ([^;]+);",ddl):
        db.execute("CREATE TEMP VIEW "+view)
    return db


def populate(db,n):
    db.executemany("INSERT INTO realmd.account(id,gmlevel) VALUES(?,0)",((i,) for i in range(1,n+1)))
    db.executemany("""INSERT INTO characters.characters
        (guid,account,name,race,class,gender,level,health,deleteDate,online)
        VALUES (?,?,?,1,8,0,70,1200,NULL,?)""",((i,i,name(i),i%2) for i in range(1,n+1)))


def fixtures():
    trees=sample()["trees"]["Mage"]
    tabs=[dict(nodes=[dict(id=n["id"],spells=[100+n["id"]*5+i for i in range(len(n["ranks"]))])
                      for n in t["nodes"]]) for t in trees]
    return SimpleNamespace(tabs={8:tabs},trees=lambda *args:trees,references=lambda keys:set(),
        display=SimpleNamespace(label=lambda *args:"test"),enchants=SimpleNamespace(rows={},label=lambda *args:""))


class DirectoryTest(unittest.TestCase):
    def setUp(self):
        self.db=setup()
        self.addCleanup(self.db.close)
        self.sql=self.db.execute
        populate(self.db,3)
        self.now=int(time.time())-5
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        (self.path/"public.hex").write_text(SIGNING.hex())
        (self.path/"excluded.txt").write_text("")
        (self.path/"minimum.txt").write_text("0")
        self.file=self.path/"directory.snapshot"
        self.site=app.public_site(self.path)
        self.key=exporter.public_id(IDENTITY,1)
        self.url="/armory/"+self.key+"/"

    def project(self,blocked=()):
        return exporter.project(Adapter(self.db),fixtures(),IDENTITY,set(blocked),self.now)

    def refresh(self):
        self.now+=1
        snapshot.publish(self.file,self.project(),SIGNING,2)

    def test_lifecycle(self):
        self.refresh()
        self.assertEqual(request(self.site,self.url)[0],200)
        self.assertIn(name(1).encode(),request(self.site,self.url)[1])
        self.sql("UPDATE characters.characters SET name='Autumn' WHERE guid=1")
        self.sql("INSERT INTO characters.characters (guid,account,name,race,class,level,deleteDate) VALUES (4,2,'Winter',1,8,1,NULL)")
        self.refresh()
        self.assertIn(b"Autumn",request(self.site,self.url)[1])
        self.assertIn(b"Winter",request(self.site,query="q=iNt")[1])
        self.assertNotIn(self.key.encode(),request(self.site,query="q="+name(1))[1])
        self.sql("UPDATE characters.characters SET deleteDate=123 WHERE guid=1")
        self.refresh()
        self.assertEqual(request(self.site,self.url)[0],404)
        self.assertNotIn(b"Autumn",request(self.site)[1])

    def test_eligibility(self):
        self.assertEqual(len(self.project()["profiles"]),3)
        self.sql("UPDATE realmd.account SET gmlevel=1 WHERE id=2")
        self.sql("INSERT INTO account_policy VALUES(3,'fixture')")
        self.assertEqual(list(self.project()["profiles"]),[self.key])
        for kind in ("internal","fixture","removed"):
            self.sql("DELETE FROM character_policy")
            self.sql("INSERT INTO character_policy VALUES(1,?)",(kind,))
            self.assertFalse(self.project()["profiles"])
        self.sql("UPDATE policy_control SET ready=0")
        with self.assertRaises(ValueError):
            self.project()

    def test_levels(self):
        for level,expected in [(0,False),(1,True),(70,True),(71,False)]:
            self.sql("UPDATE characters.characters SET level=? WHERE guid=1",(level,))
            self.assertEqual(self.key in self.project()["profiles"],expected)

    def test_unconfigured_bot_policy(self):
        for prefix in (None,"","bad%","bad_"," bad"):
            self.sql("UPDATE policy_control SET bot_prefix=?",(prefix,))
            with self.assertRaises(ValueError):
                self.project()

    def test_prefix_exception_is_not_visibility_override(self):
        self.sql("UPDATE realmd.account SET username='FixtureAIHuman' WHERE id=1")
        self.assertTrue(self.project()["profiles"][self.key]["bot"])
        self.sql("INSERT INTO account_policy VALUES(1,'ordinary')")
        self.assertFalse(self.project()["profiles"][self.key]["bot"])
        self.sql("INSERT INTO character_policy VALUES(1,'playerbot')")
        self.assertTrue(self.project()["profiles"][self.key]["bot"])
        self.sql("UPDATE character_policy SET kind='removed'")
        self.assertNotIn(self.key,self.project()["profiles"])
        self.sql("DELETE FROM character_policy")
        self.sql("UPDATE realmd.account SET gmlevel=1 WHERE id=1")
        self.assertNotIn(self.key,self.project()["profiles"])

    def test_reload_failed_export_preserves_previous_state(self):
        self.refresh()
        self.sql("UPDATE characters.characters SET name='Broken!' WHERE guid=1")
        with self.assertRaises(ValueError):
            self.refresh()
        self.assertIn(name(1).encode(),request(self.site,self.url)[1])
        self.sql("UPDATE characters.characters SET name='Recovered' WHERE guid=1")
        self.refresh()
        self.assertIn(b"Recovered",request(self.site,self.url)[1])

    def test_bots(self):
        self.sql("UPDATE realmd.account SET username='FixtureAI5' WHERE id=2")
        other=exporter.public_id(IDENTITY,2)
        self.assertTrue(self.project()["profiles"][other]["bot"])
        self.assertNotIn(b"FixtureAI",snapshot.encode(self.project(),SIGNING,2))
        self.sql("INSERT INTO characters.ai_playerbot_random_bots(bot,owner,event,value,time,validIn) VALUES(1,0,'add',1,950,51)")
        self.refresh()
        self.assertIn(b"PlayerBot",request(self.site,self.url)[1])
        self.assertIn(b"PlayerBot",request(self.site)[1])
        self.sql("UPDATE characters.ai_playerbot_random_bots SET validIn=50")
        self.assertFalse(self.project()["profiles"][self.key]["bot"])
        self.sql("INSERT INTO account_policy VALUES(1,'playerbot')")
        self.assertTrue(self.project()["profiles"][self.key]["bot"])

    def test_pvp_and_search(self):
        self.sql("INSERT INTO characters.guild_member(guid,guildid,rank) VALUES(1,2,0)")
        self.sql("INSERT INTO characters.guild(guildid,name) VALUES(2,?)",("King's Watch",))
        self.sql("INSERT INTO characters.guild_rank(guildid,rid,rname) VALUES(2,0,'<Chief>')")
        self.sql("INSERT INTO characters.arena_team_member(guid,arenateamid,personal_rating,played_season,wons_season) VALUES(1,7,1480,10,5)")
        self.sql("INSERT INTO characters.arena_team(arenateamid,type) VALUES(7,2)")
        self.sql("INSERT INTO characters.arena_team_stats(arenateamid,rating) VALUES(7,1510)")
        self.sql("UPDATE characters.characters SET totalHonorPoints=945 WHERE guid=1")
        self.sql("INSERT INTO characters.character_stats(guid,stamina) VALUES(1,152)")
        self.refresh()
        query=urlencode({"guild":"KING'S","class":"Mage","race":"Human","min":"70","max":"70","faction":"Alliance","q":"SAIL"})
        status,body,_=request(self.site,query=query)
        self.assertEqual(status,200)
        self.assertIn(self.key.encode(),body)
        self.assertNotIn(name(2).encode(),body)
        for negative in ("class=Warrior","race=Orc","max=69","faction=Horde","guild=absent"):
            self.assertNotIn(self.key.encode(),request(self.site,query=negative)[1])
        text=request(self.site,self.url)[1]
        for value in (b"&lt;Chief&gt;",b"2v2",b"1480",b"1510",b"945",b"152"):
            self.assertIn(value,text)
        self.assertNotIn(b"<Chief>",text)
        for path in ("/start/","/privacy/","/support/"):
            self.assertIn(b"Armory privacy",request(self.site,path)[1])

    def test_paging(self):
        self.sql("DELETE FROM characters.characters")
        self.sql("DELETE FROM realmd.account")
        populate(self.db,131)
        self.refresh()
        text=request(self.site,query="class=Mage&page=21")[1]
        self.assertIn(b"class=Mage&amp;page=22",text)
        self.assertIn(b"Page 21 of 22",text)
        for query in ("class=Admin","max=99","min=50&max=20","q=XX&q=ZZ","page=23","guild=%3Cimg%3E","q=%ZZ","account=4"):
            self.assertEqual(request(self.site,query=query)[0],400)

    def test_equipment_and_talents(self):
        self.sql("INSERT INTO tbcmangos.item_template(entry,name,Quality,description) VALUES(90,'Oak',2,'Wood')")
        self.sql("INSERT INTO characters.item_instance(guid,owner_guid,itemEntry,enchantments) VALUES(91,1,90,'')")
        self.sql("INSERT INTO characters.character_inventory(guid,bag,slot,item,item_template) VALUES(1,0,15,91,90),(1,0,39,91,90),(1,4,1,91,90)")
        self.sql("INSERT INTO characters.character_spell(guid,spell,disabled) VALUES(1,100,0),(1,101,0),(1,102,1)")
        self.refresh()
        body=request(self.site,self.url)[1]
        self.assertIn(b"Oak",body)
        self.assertIn(b"2/5",body)
        self.assertEqual(body.count(b"slot vacant"),18)
        self.sql("UPDATE characters.character_inventory SET slot=22 WHERE slot=15")
        self.sql("DELETE FROM characters.character_spell")
        self.refresh()
        body=request(self.site,self.url)[1]
        self.assertNotIn(b"Oak",body)
        self.assertEqual(body.count(b"slot vacant"),19)
        self.assertNotIn(b"2/5",body)

    def test_immediate_removal(self):
        self.refresh()
        self.site.media["portrait-"+self.key]=self.path/"minimum.txt"
        portrait="/armory/icons/portrait-"+self.key+".webp"
        self.assertEqual(request(self.site,portrait)[0],200)
        (self.path/"excluded.txt").write_text(self.key)
        for path in (portrait,self.url):
            self.assertEqual(request(self.site,path)[0],404)
        self.assertNotIn(self.key.encode(),request(self.site)[1])
        self.assertNotIn(self.key,self.project([self.key])["profiles"])
        (self.path/"excluded.txt").unlink()
        self.assertEqual(request(self.site)[0],503)

    def test_transport(self):
        self.assertEqual(request(self.site)[0],503)
        self.refresh()
        cache=self.site.cache
        self.assertTrue(cache.get(self.now+121)[1])
        original=self.file.read_bytes()
        self.file.write_bytes(b"damaged")
        self.assertTrue(cache.get(self.now+123)[1])
        self.assertIsNone(cache.get(self.now+301)[0])
        self.refresh()
        self.assertEqual(request(self.site)[0],200)
        self.file.write_bytes(original)
        self.assertTrue(cache.get(self.now)[1])
        (self.path/"minimum.txt").write_text(str(self.now))
        self.assertIsNone(app.public_site(self.path).cache.get(self.now)[0])
        self.refresh()
        self.assertEqual(request(self.site)[0],200)
        self.file.write_bytes(snapshot.encode(self.project(),SIGNING,1))
        self.assertEqual(request(app.public_site(self.path))[0],503)

    def test_projection_boundary(self):
        for field in ("account","email","private"):
            data=self.project()
            data["profiles"][self.key][field]="hidden"
            with self.assertRaises(ValueError):
                snapshot.publish(self.file,data,SIGNING,2)
        (self.path/"realm.toml").touch()
        with self.assertRaises(ValueError):
            app.public_site(self.path)

    def test_refresh_and_retry(self):
        waits=[]
        before=self.now
        def sleep(n):
            waits.append(n)
            if len(waits)==3:
                raise StopIteration
        def job():
            if len(waits)==1:
                raise ConnectionError
            self.refresh()
        with self.assertRaises(StopIteration):
            exporter.schedule(job,60,clock=lambda:0,sleep=sleep)
        self.assertEqual(waits,[60]*3)
        self.assertEqual(self.now,before+2)
        self.assertEqual(request(self.site)[0],200)

    def test_import_restart_and_recovery(self):
        from receive import receive
        with tempfile.TemporaryDirectory() as other:
            incoming=Path(other)/"incoming"
            snapshot.publish(incoming,self.project(),SIGNING,2)
            older=incoming.read_bytes()
            receive(incoming,self.path)
            self.assertEqual(request(self.site,self.url)[0],200)
            incoming.write_bytes(b"partial")
            with self.assertRaises(ValueError):
                receive(incoming,self.path)
            self.assertEqual(request(self.site,self.url)[0],200)
            self.now+=1
            self.sql("DELETE FROM characters.characters WHERE guid=1")
            snapshot.publish(incoming,self.project(),SIGNING,2)
            receive(incoming,self.path)
            incoming.write_bytes(older)
            with self.assertRaises(ValueError):
                receive(incoming,self.path)
            self.assertEqual(request(app.public_site(self.path),self.url)[0],404)
