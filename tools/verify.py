"""Check inventory coverage, file sizes and hashes without importing the application."""
from pathlib import Path
from hashlib import sha256
import json
base=Path(__file__).resolve().parents[1]
data=json.loads((base/'INVENTORY.json').read_text())
expected={row['path']:row for row in data['files']}
files=set()
for p in base.rglob('*'):
    if p.is_symlink():raise SystemExit('Symlink '+str(p))
    if p.is_dir():continue
    if not p.is_file():raise SystemExit('Special file '+str(p))
    files.add(p.relative_to(base).as_posix())
if files!=set(expected) or len(expected)!=len(data['files']):raise SystemExit('Unexpected or missing files '+str(files.symmetric_difference(expected)))
hashes={}
for line in (base/'SHA256SUMS').read_text().splitlines():
    digest,name=line.split('  ',1)
    if name in hashes:raise SystemExit('Duplicate path '+name)
    hashes[name]=digest
if set(hashes)!=files-{'SHA256SUMS'}:raise SystemExit('Checksum coverage mismatch')
for name,digest in hashes.items():
    raw=(base/name).read_bytes()
    record=expected[name]
    if sha256(raw).hexdigest()!=digest or (name!='INVENTORY.json' and
        (len(raw)!=record['bytes'] or record['sha256']!=digest)):
        raise SystemExit('Changed file '+name)
print(data['version'],len(files),'files verified')
