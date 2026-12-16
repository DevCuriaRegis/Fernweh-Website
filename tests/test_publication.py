"""Black-box content checks on the public tar. Never activate a service."""
import hashlib
import io
from pathlib import Path
import re
import sys
import tarfile
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from public_build import build
from publication import ORIGIN, Audit, render


class PublicTest(unittest.TestCase):
    def test_public_files(self):
        files = render()
        self.assertEqual(build(), build())
        data, manifest = build()
        self.assertLess(len(data), 2 * 1024 * 1024)
        with tarfile.open(fileobj=io.BytesIO(data)) as bundle:
            self.assertEqual(bundle.getnames(), sorted(files))
            for member in bundle:
                self.assertTrue(member.isfile())
                self.assertRegex(member.name, r"^(?:[A-Za-z0-9-]+/)*[A-Za-z0-9-]+\.(html|xml|css|webp|svg|woff2|txt)$")
                self.assertEqual(member.mode, 0o440)
                blob = bundle.extractfile(member).read()
                self.assertEqual(blob, files[member.name])
                self.assertIn(f"{hashlib.sha256(blob).hexdigest()}  ./{member.name}\n".encode(), manifest)

    def test_public_boundary(self):
        site = render()
        for name, data in site.items():
            if name.endswith(".html"):
                self.assertNotRegex(data.decode().lower(),
                    r"(/register|/login|/account|/recover|/report|/logout|csrf|private development edition|"
                    r"private laboratory|/srv/|__host-|temporary test identities|<script|<input|<form|127\.0\.0\.1)")
        self.assertIn(b"Game access closed",site["index.html"])
        self.assertIn(b"Sample profile",site["armory/Aveline/index.html"])
        self.assertEqual(site["armory/Vaelor/index.html"].count(b' popover>'),19)
        for path in ("register","login","account","recover","report","health"):
            self.assertNotIn(path+"/index.html",site)

    def test_no_unpublished_or_external_embeds(self):
        for html in ('<form>', '<a href="/login/">', '<img src="https://example.org/i">',
                     '<img onerror="x">', '<script src="/icons.svg">'):
            with self.assertRaises(ValueError):
                Audit({"/icons.svg"}).feed(html)

    def test_reachability(self):
        site = render()
        urls = {"/"+name.removesuffix("index.html") for name in site if name.endswith("index.html")}
        sitemap = ElementTree.fromstring(site["sitemap.xml"])
        self.assertEqual({entry[0].text for entry in sitemap}, {ORIGIN+u for u in urls})
        seen, pending = set(), {"/"}
        while pending:
            url = pending.pop()
            seen.add(url)
            html = site[url[1:]+"index.html"].decode()
            self.assertIn(f'rel="canonical" href="{ORIGIN}{url}"',html)
            pending.update(set(re.findall(r'href="(/[^"]*/)"',html)) - seen)
        self.assertEqual(seen, urls)
        for url in re.findall(r'url\((/[^)]+)\)',site["style.css"].decode()):
            self.assertIn(url[1:],site)
