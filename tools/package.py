"""Rebuild both source archives, using only files from a verified extraction."""
import gzip,io,os,sys,subprocess,tarfile,zipfile
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
os.umask(0o077)
base=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,'-B',base/'tools/verify.py'],check=True)
name='Fernweh-Website-v0.4.0-ONE-preview.1'
stamp=datetime(2026,12,29,tzinfo=timezone.utc)
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(base):raise SystemExit('Use a new output directory outside the source')
out.mkdir(mode=0o700)
files=sorted(p for p in base.rglob('*') if p.is_file())
with (out/(name+'.tar.gz')).open('xb') as raw, gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=9) as gz, tarfile.open(mode='w|',fileobj=gz,format=tarfile.GNU_FORMAT) as tar, zipfile.ZipFile(out/(name+'.zip'),'x') as z:
    for path in files:
        member=name+'/'+path.relative_to(base).as_posix()
        data=path.read_bytes()
        t=tarfile.TarInfo(member)
        t.mode=0o644
        t.size=len(data)
        t.mtime=int(stamp.timestamp())
        tar.addfile(t,io.BytesIO(data))
        info=zipfile.ZipInfo(member,stamp.timetuple()[:6])
        info.create_system=3
        info.external_attr=0o100644<<16
        z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
for p in sorted(out.iterdir()):
    print(sha256(p.read_bytes()).hexdigest()+'  '+p.name)
