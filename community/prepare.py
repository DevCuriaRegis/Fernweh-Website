"""Render the bootstrap migration or build the shared HTML templates and public assets."""
import sys
from settings import HERE, ROOT, ORIGIN, db, realm, site

def migration():
    sql=(HERE/'001.sql.in').read_text()
    for key in ('realmd','characters','world','portal','user'):
        sql=sql.replace('@'+key+'@',db[key])
    print(sql.replace('@realm@',str(int(realm['id']))).replace('@prefix@',realm['bot_prefix']))

def build():
    sys.path.insert(0,str(HERE.parent/'tools'))
    from public_build import build, Brand
    import tarfile, io
    brand=Brand.load(site["brand"]) if site["brand"] else None
    if brand and brand.name!=site["name"]: raise ValueError("Brand and site names must agree")
    archive,_=build(ORIGIN,brand)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        for item in tar:
            path=ROOT/item.name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(tar.extractfile(item).read())
    # Only static resources are served directly. HTML always passes through WSGI.
    print(ROOT)

if __name__=='__main__':
    if sys.argv[1:]==['sql']:migration()
    elif sys.argv[1:]==['site']:build()
    else:sys.exit('Use prepare.py site or prepare.py sql')
