"""Deterministic, read-only public document root. Run as the developer."""
import hashlib
import io
import os
from pathlib import Path
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from publication import ORIGIN, render
from branding import Brand


def build(origin=ORIGIN, brand=None):
    site = render(origin, brand)
    for line in (ROOT / "assets/web.sha256").read_text().splitlines():
        expected, path = line.split()
        if hashlib.sha256(site[path.removeprefix("public/")]).hexdigest() != expected:
            raise ValueError("Asset mismatch")
    if brand is not None:
        reserved = {site["media/crest.webp"], site["media/medal.webp"]}
        if brand.logo in reserved or brand.icon in reserved:
            raise ValueError("Supply independent identity artwork")
        site["media/crest.webp"] = brand.logo
        site["media/medal.webp"] = brand.icon
    stream = io.BytesIO()
    manifest = []
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as bundle:
        for name, data in sorted(site.items()):
            member = tarfile.TarInfo(name)
            member.mode = 0o440
            member.size = len(data)
            bundle.addfile(member, io.BytesIO(data))
            manifest.append(f"{hashlib.sha256(data).hexdigest()}  ./{name}\n")
    return stream.getvalue(), "".join(manifest).encode()


def save(path, data):
    if not path.exists():
        with path.open("xb") as dest:
            dest.write(data)
        path.chmod(0o400)
    if path.is_symlink() or path.read_bytes() != data:
        raise ValueError("Existing artifact mismatch")
    print(hashlib.sha256(data).hexdigest(), path.relative_to(ROOT), len(data), "bytes")


if __name__ == "__main__":
    os.umask(0o077)
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", required=True, help="HTTPS origin, e.g. https://realm.example")
    parser.add_argument("--brand", type=Path, help="Independent identity TOML file")
    args = parser.parse_args()
    data, manifest = build(args.origin, Brand.load(args.brand) if args.brand else None)
    config = (ROOT / "deployment/fernweh.caddy").read_bytes()
    target = ROOT / "dist" / ("fernweh-" + hashlib.sha256(data + config).hexdigest()[:16])
    target.mkdir(parents=True, exist_ok=True)
    save(target / "public.tar", data)
    save(target / "files.sha256", manifest)
    save(target / "fernweh.caddy", config)
