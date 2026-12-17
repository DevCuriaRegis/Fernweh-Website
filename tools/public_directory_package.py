# SPDX-License-Identifier: MPL-2.0
"""Build a web-only ZIP from a committed source tree. No local state or secrets."""
import argparse
import io
from pathlib import Path
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]
FILES={"public_wsgi.py","LICENSE","LICENSING.md","THIRD_PARTY.md","TRADEMARKS.md",
       "armory/app.py","armory/armory.css","armory/catalog.py","armory/expressions.py",
       "armory/directory_ui.py","armory/directory_policy.py","armory/snapshot.py",
       "armory/ui.py","armory/receive.py","src/branding.py","src/content.py",
       "src/publication.py","src/realm.py","src/views.py","assets/ARTWORK-LICENSE.md",
       "assets/PROVENANCE.md","LICENSES/MPL-2.0.txt","LICENSES/OFL-1.1.txt",
       "LICENSES/CC-BY-SA-4.0.txt","public/cormorant-garamond-OFL.txt",
       "public/dm-sans-OFL.txt","public/icons.svg","public/paper.svg","public/style.css"}
FILES.update("public/media/"+name for name in (
    "cormorant-garamond.woff2","dm-sans.woff2","crest.webp","crossing.webp","frame.webp",
    "grove.webp","medal.webp","seer.webp","spire.webp","warden.webp"))


def build_web():
    raw=subprocess.check_output(["git","archive","--format=zip","HEAD","--",*sorted(FILES)],cwd=ROOT)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if {n for n in archive.namelist() if not n.endswith("/")} != FILES:
            raise ValueError("Unexpected package contents")
    return raw


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    payload=build_web()
    with args.output.open("xb") as stream:
        stream.write(payload)
