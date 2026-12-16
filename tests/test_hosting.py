"""Check alternate origins and an exact reconstruction of the opening edition."""
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from public_build import build
from publication import render


class HostingTest(unittest.TestCase):
    def test_independent_origin(self):
        site = render("https://realm.example")
        for name, data in site.items():
            self.assertNotIn(b"fernweh.curiaregis.dev", data, name)
            if name.endswith("index.html"):
                self.assertIn(b'rel="canonical" href="https://realm.example/', data)
        self.assertIn(b"https://realm.example/sitemap.xml", site["robots.txt"])
        self.assertEqual(site["sitemap.xml"].count(b"<loc>https://realm.example/"), 61)

    def test_bad_origins(self):
        for origin in ("http://example.org", "https://example.org/", "https://user@localhost",
                       "https://example.org?q", 'https://host"><script>', "https://a..b"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                render(origin)

    def test_opening_archive(self):
        # For an intentional site change, review the content diff before updating this pin.
        data, _ = build("https://fernweh.curiaregis.dev")
        self.assertEqual(hashlib.sha256(data).hexdigest(),
                         "e3c68a0c98db0c726e6c54a5b5994318fbe0e73cd940af9e041ecfa3a686775b")
