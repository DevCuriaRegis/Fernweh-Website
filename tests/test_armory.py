# SPDX-License-Identifier: MPL-2.0
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"armory"))
from app import Application, Limit, connected
from catalog import CLASSES, allocate, icon_key
from demo import sample
from reader import enchant_ids, project
from snapshot import Cache, encode, publish, verify


def request(app, path="/armory/", query="", method="GET", **extra):
    env = dict(REQUEST_METHOD=method, PATH_INFO=path, REMOTE_ADDR="127.0.0.1", QUERY_STRING=query)
    env.update(extra)
    info = {}
    def start(status, headers):
        info.update(status=int(status[:3]), headers=dict(headers))
    body = b"".join(app(env, start))
    return info["status"], body, info["headers"]


class Portal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = Application()

    def setUp(self):
        self.app.rate = Limit()

    def test_names(self):
        for q in ("Vaelor", "vAeLoR", "ael"):
            status, text, _ = request(self.app,query="q="+q)
            self.assertEqual(status,200)
            self.assertIn(b"/armory/vaelor/",text)
        self.assertIn(b"No matching",request(self.app,query="q=Unlisted")[1])

    def test_pages(self):
        self.assertIn(b"Next",request(self.app)[1])
        self.assertIn(b"Previous",request(self.app,query="page=2")[1])
        self.assertEqual(request(self.app,query="page=21")[0],400)

    def test_input(self):
        for raw in ("q=x","q=%27OR+1%3D1","q=aa&q=bb","q=%ff","q=%3Cscript%3E","q=abcdefghiabcdef",
                    "account=1","q=%00","page=-1","page=0","q="+"Z"*400):
            status, text, _ = request(self.app,query=raw)
            self.assertEqual(status,400,raw)
            self.assertNotIn(b"<script",text)

    def test_rate_and_methods(self):
        self.assertEqual(request(self.app,method="POST")[0],405)
        self.assertEqual(request(self.app,method="HEAD")[1],b"")
        self.app.rate = Limit(1)
        self.assertEqual(request(self.app)[0],200)
        code,_,headers=request(self.app,HTTP_X_FORWARDED_FOR="other")
        self.assertEqual(code,429)
        self.assertEqual(headers["Cache-Control"],"no-store")
        self.assertIn("form-action 'self'",headers["Content-Security-Policy"])
        self.assertEqual(headers["Retry-After"],"60")

    def test_proxy(self):
        self.app.proxy=True
        try:
            self.assertEqual(request(self.app)[0],503)
            self.assertEqual(request(self.app,HTTP_X_ARMORY_PEER="192.0.2.1")[0],200)
            self.assertEqual(request(self.app,REMOTE_ADDR="192.0.2.1",HTTP_X_ARMORY_PEER="127.0.0.1")[0],503)
        finally:
            self.app.proxy=False

    def test_inspection(self):
        text=request(self.app,"/armory/Vaelor/")[1]
        self.assertIn(b"Demonstration",text)
        self.assertEqual(text.count(b'popover id="i'),19)
        for phrase in (b"Red socket",b"Enchant",b"Build 2",b"5/5",b"0/5",b"Requires 5 points"):
            self.assertIn(phrase,text)
        self.assertEqual(request(self.app,"/armory/valea/")[1].count(b"Empty"),19)

    def test_no_private_files(self):
        for path in ("/armory.snapshot","/armory/../signing.hex","/.git/config","/armory/reader.py",
                     "/armory/1/", "/armory/icons/../realm.toml"):
            self.assertEqual(request(self.app,path)[0],404)
        self.assertNotIn(b"/armory/Vaelor/",request(self.app,"/sitemap.xml")[1])

    def test_rank_mapping(self):
        self.assertEqual(len(CLASSES),9)
        tree=[dict(nodes=[dict(id=50,spells=[1,4,9])])]
        self.assertEqual(allocate(tree,{1,4,9,99}),{"50":3})
        self.assertEqual(allocate(tree,{1}),{"50":1})
        self.assertEqual(allocate(tree,set()),{})

    def test_enchants(self):
        self.assertEqual(enchant_ids("12 900 2 "*11),[12]*11)
        self.assertEqual(enchant_ids(""),[0]*11)
        with self.assertRaises(ValueError):
            enchant_ids("12 45 2")
        self.assertEqual(icon_key(r"Interface\Icons\FooBar.blp"),"foobar")
        self.assertEqual(icon_key("bad?name"),"")

    def test_visibility_default(self):
        config=dict(world="world", roster=[dict(guid=1,key="f"*32,kind="test",consent=True),
                                           dict(guid=2,key="b"*32,kind="bot",consent=True),
                                           dict(guid=3,key="a"*32,kind="player",consent=False)])
        self.assertEqual(project(None,None,config)["profiles"],{})
        with self.assertRaises(ValueError):
            project(None,None,dict(config,world="world;DROP"))
        with self.assertRaises(ValueError):
            project(None,None,dict(config,include_bot="false"))


class Transport(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.key=os.urandom(32)
        (self.base/"signing.hex").write_text(self.key.hex())
        self.path=self.base/"armory.snapshot"
        self.now=int(time.time())
        fixture=sample()
        self.pid="d"*32
        self.char=fixture["profiles"]["vaelor"]
        self.data=dict(version=1, synced=self.now, trees=fixture["trees"], profiles={self.pid:self.char})

    def test_cache(self):
        cache=Cache(self.path,self.key)
        self.assertIsNone(cache.get(self.now)[0])
        publish(self.path,self.data,self.key)
        self.assertFalse(cache.get(self.now)[1])
        self.assertTrue(cache.get(self.now+121)[1])
        self.path.write_bytes(b"bad signature")
        self.assertEqual(cache.get(self.now+150),(self.data,True))
        self.assertIsNone(cache.get(self.now+300)[0])

    def test_signed_boundary(self):
        raw=encode(self.data,self.key)
        for invalid in (raw[:-1],raw+b"x",encode(self.data,os.urandom(32))):
            with self.assertRaises(ValueError):
                verify(invalid,self.key,self.now,300)
        self.char["account"]=0
        with self.assertRaises(ValueError):
            publish(self.path,self.data,self.key)
        self.assertFalse(self.path.exists())

    def test_connected_and_revoke(self):
        app=connected(self.base)
        route="/armory/"+self.pid+"/"
        self.assertEqual(request(app)[0],503)
        self.char["guild"]='<img src=x onerror="alert(1)">'
        publish(self.path,self.data,self.key)
        self.assertEqual(request(app,"/armory/vaelor/")[0],404)
        self.assertNotIn(b"Vaelor",request(app)[1])
        self.assertIn(self.pid.encode(),request(app,query="q=VAE")[1])
        status,text,_=request(app,route)
        self.assertEqual(status,200)
        self.assertIn(b"&lt;img",text)
        self.assertNotIn(b"<img src=x",text)
        self.assertIn(b"Portrait unavailable",text)
        self.assertNotIn(b"Demonstration",text)
        self.char["gear"]={}
        self.char["builds"]=[dict(label="Saved build",ranks={})]
        publish(self.path,self.data,self.key)
        self.assertIn(b"0 / 0 / 0",request(app,route)[1])
        self.data["profiles"].clear()
        publish(self.path,self.data,self.key)
        self.assertEqual(request(app,route)[0],404)
