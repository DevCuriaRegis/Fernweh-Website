# SPDX-License-Identifier: MPL-2.0
"""Run the actual parameterized read queries against entirely synthetic SQLite rows."""
from pathlib import Path
import sqlite3
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"armory"))
from reader import ITEM, SPELL, project
from permissions import columns


class Adapter:
    def __init__(self, db):
        self.db = db

    def execute(self, query, values):
        assert query.startswith("SELECT ")
        self.current = self.db.execute(query.replace("%s","?"),values)

    def fetchall(self):
        return [dict(r) for r in self.current]


class Projection(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        self.addCleanup(db.close)
        self.sql = db.execute
        self.cursor = Adapter(db)
        self.key = "b"*32
        self.cfg = dict(world="world",characters="main",dualspec=True,stats=True,
                        roster=[dict(guid=12,name="Lantern",key=self.key,kind="player",consent=True)])
        self.sql("ATTACH ':memory:' AS world")
        for schema,table,fields in columns(dict(self.cfg,roster=[dict(consent=True,guild=True)])):
            defs = ",".join(f'"{name}" DEFAULT 0' for name in fields.split(","))
            self.sql(f"CREATE TABLE {schema}.{table} ({defs})")
        self.sql("INSERT INTO characters VALUES (12,'Lantern',1,8,0,70,200,NULL)")
        self.sql("INSERT INTO guild_member VALUES (12,5)")
        self.sql("INSERT INTO guild VALUES (5,'Circle')")
        self.sql("INSERT INTO character_spell VALUES (12,41,0),(12,42,0),(12,43,1)")
        self.sql("INSERT INTO custom_dualspec_characters VALUES (12,2,0)")
        self.sql("INSERT INTO custom_dualspec_talent VALUES (12,43,1)")
        self.sql("INSERT INTO world.item_template(entry,name,description,Quality,socketColor_1,stat_type1,stat_value1) "
                 "VALUES(500,'Sunrise','Sample',4,2,7,9),(600,'Ruby','',2,0,0,0)")
        self.sql("INSERT INTO character_inventory VALUES (12,0,0,1,500),(12,1,2,2,500),(12,0,19,3,500),(12,0,39,4,500)")
        ench = [0]*33
        ench[0], ench[6] = 4,5
        self.sql("INSERT INTO item_instance VALUES(1,12,500,?,0)",(" ".join(map(str,ench)),))
        self.catalog = SimpleNamespace(
            references=lambda ids: set(),
            tabs={8:[dict(nodes=[dict(id=7,spells=[41,42,43])])]},
            trees=lambda cls,world: [],display=SimpleNamespace(label=lambda *args: "sample"),
            enchants=SimpleNamespace(rows={5:[0]*32+[600]},label=lambda key,col:{4:"Warmth",5:"Precision"}.get(key,"")))

    def profiles(self):
        return project(self.cursor,self.catalog,self.cfg)["profiles"]

    def test_gear_change(self):
        c = self.profiles()[self.key]
        self.assertEqual(set(c["gear"]),{"0"})
        item = c["gear"]["0"]
        self.assertEqual(item["name"],"Sunrise")
        self.assertIn("Enchant · Warmth",item["lines"])
        self.assertIn("Red socket · Ruby · Precision",item["lines"])
        self.assertIn("+9 Stamina",item["lines"])
        self.sql("DELETE FROM character_inventory WHERE item=1")
        self.assertEqual(self.profiles()[self.key]["gear"],{})

    def test_fail_closed(self):
        self.sql("UPDATE item_instance SET owner_guid=55")
        with self.assertRaises(ValueError):
            self.profiles()

    def test_spec_and_reset(self):
        c = self.profiles()[self.key]
        self.assertEqual([b["ranks"] for b in c["builds"]],[{"7":2},{"7":3}])
        self.sql("DELETE FROM character_spell")
        self.assertEqual(self.profiles()[self.key]["builds"][0]["ranks"],{})

    def test_no_guild_access(self):
        self.assertFalse({"guild", "guild_member"} & {t for _,t,_ in columns(self.cfg)})
        self.sql("DROP TABLE guild")
        self.sql("DROP TABLE guild_member")
        self.assertIsNone(self.profiles()[self.key]["guild"])

    def test_consent_and_exclusion(self):
        self.assertIsNone(self.profiles()[self.key]["guild"])
        self.cfg["roster"][0]["guild"]=True
        self.assertEqual(self.profiles()[self.key]["guild"],"Circle")
        self.sql("INSERT INTO ai_playerbot_random_bots VALUES(12,0,'add',1)")
        self.assertEqual(self.profiles(),{})
        self.cfg["include_bot"]=True
        self.assertIn(self.key,self.profiles())
        self.sql("UPDATE characters SET deleteDate=123")
        self.assertEqual(self.profiles(),{})

    def test_new_character_and_rename(self):
        self.cfg["roster"].append(dict(guid=18,name="Newborn",key="e"*32,kind="player",consent=True))
        self.assertEqual(len(self.profiles()),1)
        self.sql("INSERT INTO characters VALUES(18,'Newborn',1,8,0,1,10,NULL)")
        self.assertEqual(len(self.profiles()),2)
        self.sql("UPDATE characters SET name='Renamed' WHERE guid=18")
        self.assertEqual(len(self.profiles()),1)
