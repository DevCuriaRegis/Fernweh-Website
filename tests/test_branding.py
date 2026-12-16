# SPDX-License-Identifier: MPL-2.0
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from public_build import Brand, build


class BrandingTest(unittest.TestCase):
    def test_fork(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            config = p / "brand.toml"
            config.write_text("""name = "Oak & Ash"
logo = "frame.webp"
icon = "grove.webp"
""", encoding="utf-8")
            for filename in ("frame.webp", "grove.webp", "crest.webp"):
                (p / filename).write_bytes((ROOT / "public/media" / filename).read_bytes())
            brand = Brand.load(config)
            data, manifest = build("https://realm.example", brand)
            self.assertEqual((data, manifest), build("https://realm.example", brand))
            with tarfile.open(fileobj=io.BytesIO(data)) as tar:
                def read(name):
                    return tar.extractfile(name).read()
                self.assertEqual(read("media/crest.webp"), brand.logo)
                self.assertEqual(read("media/medal.webp"), brand.icon)
                self.assertIn(b"CC BY-SA 4.0", read("licenses.txt"))
                self.assertIn(b"/licenses.txt", read("legal/index.html"))
                for name in tar.getnames():
                    if name.endswith(".html"):
                        self.assertIn(b"Oak &amp; Ash</title>", read(name))
                        self.assertNotIn(b"Fernweh Realms home", read(name))
                        self.assertIn(b"Unaffiliated with Curia Regis", read(name))
            with self.assertRaises(ValueError):
                build("https://realm.example", Brand("Test", (p / "crest.webp").read_bytes(), brand.icon))

    def test_invalid_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "brand.toml"
            for name, filename in (("<script>", "logo.webp"), ("Oak", "../logo.webp")):
                p.write_text(f'name="{name}"\nlogo="{filename}"\nicon="icon.webp"\n', encoding="utf-8")
                with self.assertRaises(ValueError):
                    Brand.load(p)

    def test_licenses_and_assets(self):
        import hashlib
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (ROOT / "LICENSES/MPL-2.0.txt").read_bytes())
        for line in (ROOT / "assets/presentation.sha256").read_text().splitlines():
            digest, path = line.split()
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
