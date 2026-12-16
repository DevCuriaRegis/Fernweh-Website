# SPDX-License-Identifier: MPL-2.0
"""Optional identity for an independent static edition."""
from dataclasses import dataclass
from html import escape
from pathlib import Path
import re
import tomllib


@dataclass(frozen=True)
class Brand:
    name: str
    logo: bytes
    icon: bytes

    @classmethod
    def load(cls, config):
        config = Path(config)
        settings = tomllib.loads(config.read_text(encoding="utf-8"))
        if set(settings) != {"name", "logo", "icon"}:
            raise ValueError("Specify name, logo and icon in the brand file")
        name = settings["name"]
        if not isinstance(name, str) or not re.fullmatch(r"[\w][\w .&'’-]{0,47}", name):
            raise ValueError("Use a plain site name of 1 to 48 characters")

        def image(key):
            filename = settings[key]
            if not isinstance(filename, str) or not re.fullmatch(r"[\w-]+\.webp", filename):
                raise ValueError("Use a local WebP basename beside the brand file")
            path = config.parent / filename
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
                raise ValueError("Use a regular WebP file under 2 MB")
            data = path.read_bytes()
            if data[:4] != b"RIFF" or data[8:12] != b"WEBP" or data[12:16] not in (b"VP8 ", b"VP8L", b"VP8X"):
                raise ValueError("Invalid WebP header")
            return data

        return cls(escape(name), image("logo"), image("icon"))

    def apply(self, html, path):
        # Keep historical article text and bylines intact. Change the site identity only.
        html = html.replace(" · Fernweh Realms</title>", f" · {self.name}</title>")
        html = html.replace("Fernweh Realms home", f"{self.name} home")
        html = html.replace("Explore Fernweh</summary>", f"Explore {self.name}</summary>")
        html = html.replace("<strong>Fernweh</strong>", f"<strong>{self.name}</strong>")
        html = html.replace("<span>Fernweh</span>Ascension", "<span>Project</span>Ascension")
        html = re.sub(r'<a href="https://curiaregis\.dev" class="curia">.*?</a>',
                      lambda _: f'<a href="/" class="curia">{self.name}</a>', html)
        html = html.replace('<a href="https://curiaregis.dev">Curia Regis</a>',
                            '<a href="/legal/">Credits</a>')
        html = html.replace("Fernweh Realms is an independent, noncommercial Curia Regis project.",
                            f"{self.name} is an independent adaptation of Fernweh Realms. "
                            "Unaffiliated with Curia Regis.")
        if path == "/legal":
            credits = ('<h2>Source and credits</h2><p>Based on Fernweh Realms by Curia Regis and '
                       'contributors. Site identity and presentation changed. Original editorial '
                       'work and eligible illustrations are licensed under CC BY-SA 4.0. '
                       'Software is licensed under MPL-2.0. Original marks are excluded. '
                       'See <a href="/licenses.txt">licenses and attribution</a>.</p>')
            html = html.replace("</main>", credits + "</main>")
        return html
