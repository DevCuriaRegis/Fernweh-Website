# SPDX-License-Identifier: MPL-2.0
"""Synthetic scale, refresh and routing rollback exercises. No game connection."""
from pathlib import Path
import argparse
import hashlib
import io
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
from wsgiref.simple_server import make_server, WSGIRequestHandler

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"tests"),str(ROOT/"tools")]
from test_directory import (Adapter, DirectoryTest, IDENTITY, SIGNING, app, exporter, fixtures,
                            name, populate, request, setup, snapshot)
from public_build import build


def scale(n):
    db=setup()
    populate(db,n)
    db.execute("INSERT INTO tbcmangos.item_template(entry,name,Quality,description) VALUES(90,'Oak',2,'Wood')")
    db.executemany("INSERT INTO characters.item_instance(guid,owner_guid,itemEntry,enchantments) VALUES(?,?,90,'')",
                   ((i*20+s,i) for i in range(1,n+1) for s in range(19)))
    db.executemany("INSERT INTO characters.character_inventory(guid,bag,slot,item,item_template) VALUES(?,0,?,?,90)",
                   ((i,s,i*20+s) for i in range(1,n+1) for s in range(19)))
    db.executemany("INSERT INTO characters.character_spell(guid,spell,disabled) VALUES(?,?,0)",
                   ((i,s) for i in range(1,n+1) for s in range(100,130)))
    start=time.perf_counter()
    data=exporter.project(Adapter(db),fixtures(),IDENTITY,set(),int(time.time()))
    assert len(data['profiles'])==n
    db.close()
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'public.hex').write_text(SIGNING.hex())
        (folder/'minimum.txt').write_text('0')
        (folder/'excluded.txt').write_text('')
        target=folder/'directory.snapshot'
        snapshot.publish(target,data,SIGNING,2)
        print(n,'profiles, bytes',target.stat().st_size,'project and publish seconds',round(time.perf_counter()-start,3))
        site=app.public_site(folder)
        start=time.perf_counter()
        assert request(site)[0]==200
        print('cold ms',round((time.perf_counter()-start)*1000,2))
        for query in ('','q=ail&class=Mage&min=60','q=zzzz'):
            times=[]
            for i in range(60):
                start=time.perf_counter()
                assert request(site,query=query,REMOTE_ADDR=f'127.0.0.{i+1}')[0]==200
                times.append(1000*(time.perf_counter()-start))
            print(query or 'browse','p95 ms',round(sorted(times)[56],2))


def cycles(test):
    times=[]
    completed=[]
    def job():
        times.append(time.monotonic())
        if len(times)==2:
            test.sql("UPDATE characters.characters SET name='Bright' WHERE guid=1")
        if len(times)==3:
            test.sql("UPDATE characters.characters SET deleteDate=1 WHERE guid=1")
        data=test.project()
        data['synced']=int(time.time())
        snapshot.publish(test.file,data,SIGNING,2)
        status,page,_=request(test.site,test.url)
        if len(times)==1:
            assert name(1).encode() in page and status==200
        if len(times)==2:
            assert b'Bright' in page and status==200
        if len(times)==3:
            assert status==404 and b'Bright' not in request(test.site)[1]
        completed.append(status)
    def wait(n):
        if len(times)>=3:
            raise StopIteration
        time.sleep(n)
    try:
        exporter.schedule(job,60,sleep=wait)
    except StopIteration:
        pass
    assert completed==[200,200,404]
    print('Three successful refreshes at seconds', [round(t-times[0],2) for t in times])


def rollback(test):
    archive,_=build()
    assert hashlib.sha256(archive).hexdigest()=="e3c68a0c98db0c726e6c54a5b5994318fbe0e73cd940af9e041ecfa3a686775b"
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        original={path:bundle.extractfile(path[1:]+"index.html").read() for path in ("/","/armory/")}
    def static(env,start):
        start("200 OK",[("Content-Type","text/html")])
        return [original[env["PATH_INFO"]]]
    class Quiet(WSGIRequestHandler):
        def log_message(self,*args):
            pass
    test.refresh()
    with make_server("127.0.0.1",0,static,handler_class=Quiet) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def get(path):
            with client.open("http://127.0.0.1:"+str(server.server_port)+path,timeout=5) as response:
                return response.read()
        try:
            assert all(get(path)==original[path] for path in original)
            server.set_app(test.site)
            assert test.key.encode() in get("/armory/") and b"Saved state" in get(test.url)
            server.set_app(static)
            assert all(get(path)==original[path] for path in original)
            print("PASS local HTTP static to directory to static rollback")
        finally:
            server.shutdown()
            thread.join()


if __name__=="__main__":
    if not __debug__:
        sys.exit("Run with assertions enabled")
    parser=argparse.ArgumentParser()
    parser.add_argument("--cycles",action="store_true")
    args=parser.parse_args()
    test=DirectoryTest()
    test.setUp()
    try:
        rollback(test)
        if args.cycles:
            cycles(test)
    finally:
        test.doCleanups()
    for size in (1000,5000):
        scale(size)
